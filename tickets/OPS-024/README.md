# OPS-024 · Why could Lambda read only one of two S3 reports?

[Incident #25](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/25) · [Diagnosis and key policy](01-s3-kms-key-policy.md) · [Recovery evidence](02-consumer-recovery.md) · [Interview practice](#interview-practice)

**The producer uploaded both files. The consumer had `s3:GetObject` on both paths. Only the KMS-encrypted file failed.** The missing permission was `kms:Decrypt` on the consumer’s execution role. We proved the fix by downloading both reports through that Lambda and comparing their SHA-256 checksums with the producer’s originals.

## Does changing the bucket default convert 1,000 existing files?

**No. All 1,000 existing SSE-S3 objects keep SSE-S3.** If the next upload leaves encryption unspecified, S3 uses the new SSE-KMS default. In a general purpose bucket, an upload can explicitly choose another permitted setting. A team that requires a particular KMS key should also enforce that requirement in policy. [How S3 chooses encryption for a write](https://docs.aws.amazon.com/AmazonS3/latest/userguide/default-bucket-encryption.html)

Our lab illustrates the difference. The filenames are labels. The producer wrote both files in the same run, with the same data, to a bucket that already had SSE-KMS as its default.

| Object under `reports/inventory/` | What the producer requested | What S3 stored | First read | After the fix |
| --- | --- | --- | --- | --- |
| `yesterday.csv` | Explicit `AES256` | SSE-S3 | OK | OK, 34 bytes |
| `today.csv` | No encryption override | SSE-KMS, shown as `aws:kms` | 403 AccessDenied | OK, 34 bytes |

**What if the business wants all 1,000 converted?** This is an interview scenario. We did not migrate the lab objects.

1. Identify the SSE-S3 objects in scope. In a versioned bucket, decide whether older versions are in scope. Without version IDs the update targets current versions.
2. Check the intended readers’ access to the new key. Test one eligible object and read it back as the application. In this lab, converting `yesterday.csv` to use the same KMS key would break its read because our new permission covers only `today.csv`.
3. For eligible objects in a general purpose bucket, use [S3 Batch Operations with `UpdateObjectEncryption`](https://docs.aws.amazon.com/AmazonS3/latest/userguide/batch-ops-update-encryption.html). Supply the full KMS key ARN. S3 [re-encrypts the data key in place](https://docs.aws.amazon.com/AmazonS3/latest/userguide/update-sse-encryption.html), so the team can avoid downloading and uploading each file.
4. Reconcile the completion report against the selected objects. Check the encryption type and key on a sample, then repeat application reads and checksum comparisons. Track failed items separately.

## Follow one download

The **execution role** is the identity Lambda uses when the code calls AWS. Your console session may have much broader access. That is why downloading the file yourself cannot settle this ticket.

```text
Consumer Lambda  ── GetObject for today.csv ──►  S3
                                                  │
                          Decrypt the data key    │
                          on the consumer’s behalf ▼
                                                 KMS
```

S3 stores an encrypted copy of the data key with the file. For this read, KMS unlocks that data key. S3 uses it to decrypt the CSV and returns the bytes to Lambda. The Lambda code calls S3 once. The request depends on permissions in two services.

| Operation in this lab | S3 permission | Permission on the customer-managed KMS key |
| --- | --- | --- |
| Producer uploads today’s report in one request | `s3:PutObject` | `kms:GenerateDataKey` |
| Consumer downloads today’s report | `s3:GetObject` | `kms:Decrypt` |
| Consumer downloads yesterday’s SSE-S3 report | `s3:GetObject` | None required |

The producer and consumer use separate roles. A multipart SSE-KMS upload can also require `kms:Decrypt`. [S3 and KMS permissions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/UsingKMSEncryption.html)

## How to investigate a 403

### 1. Start in the console

1. **Lambda → consumer → Configuration → Permissions.** Identify the execution role. Check whether its `s3:GetObject` resources include the exact key, including capitalization.
2. **S3 → bucket → Objects → each CSV → Properties.** Compare the actual encryption settings and key. The bucket’s Properties page shows the default for future writes.
3. **CloudTrail → Event history in Mumbai.** Filter by event name `Decrypt` near the failure time. Match the role session, key and error. Our captured event showed `AccessDenied` for the consumer. A missing event alone would be inconclusive.
4. **KMS → Customer managed keys → report key.** Check key state and policy. Our enabled key’s [account statement](01-s3-kms-key-policy.md#how-to-read-the-key-policy) allowed IAM delegation. The consumer’s role policy lacked an allow for `kms:Decrypt`. An applicable explicit deny would still override an allow.

A 403 alone does not identify KMS. The consumer already knew the exact paths and had no `s3:ListBucket`. For a missing key, S3 can return 403 to such a caller. Verify that the file exists before changing permissions. [GetObject error behavior](https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObject.html)

### 2. Compare both files from the CLI

The lab stack has been removed. These read-only commands are for a repeat exercise with the stack deployed. Run them in the same terminal. The first command finds the bucket so there is no ID to paste.

```bash
bucket=$(aws cloudformation describe-stacks \
  --stack-name northstar-ops024 \
  --profile sandbox --region ap-south-1 \
  --query "Stacks[0].Outputs[?OutputKey=='LabBucket'].OutputValue | [0]" \
  --output text)
```

```bash
for day in yesterday today
do
  echo "$day.csv"
  aws s3api head-object \
    --bucket "${bucket:?Get the lab bucket first}" \
    --key "reports/inventory/$day.csv" \
    --profile sandbox --region ap-south-1 \
    --query '{Bytes:ContentLength,Encryption:ServerSideEncryption,BucketKey:BucketKeyEnabled}' \
    --output json
done
```

`head-object` reads metadata with your CLI identity. Expect 34 bytes for each object, `AES256` for yesterday and `aws:kms` for today. A missing Bucket Key field can display as `null`. The consumer test below answers whether the application can read the bytes.

### 3. Read the Python that returned the error

The handler loops over the two dates. Here is its Boto3 read path, with the request setup and error handling shown together.

```python
try:
    response = s3.get_object(Bucket=bucket, Key=key, ExpectedBucketOwner=owner)
    with response["Body"] as stream:
        data = stream.read()
    result["reports"][day] = {
        "status": "OK",
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }
except ClientError as error:
    result["reports"][day] = {
        "status": error.response["Error"]["Code"],
        "http": error.response["ResponseMetadata"]["HTTPStatusCode"],
    }
```

- `get_object` asks for the file. `stream.read()` retrieves its contents, and `with` closes the stream.
- `len(data)` checks the size. The hash lets us detect a wrong file of the same length.
- The `except` block saves the service error for that day. The loop continues. After the loop the handler runs `return result`. It never prints the exception or raises it again.

That explains how a successful [synchronous invocation](https://docs.aws.amazon.com/lambda/latest/api/API_Invoke.html) could contain a failed S3 request. The outer HTTP 200 describes the invocation. The inner 403 describes the file request. Inspect both.

## The smallest permission change

We kept `ReadTwoReports` and added this statement to the consumer’s IAM policy in CloudFormation. The `Fn::` expressions only work in the template. The template obtains the actual key ARN from `ReportKey` and builds the service name and file ARN from stack values.

```json
{
  "Sid": "DecryptTodayViaS3",
  "Effect": "Allow",
  "Action": "kms:Decrypt",
  "Resource": { "Fn::GetAtt": ["ReportKey", "Arn"] },
  "Condition": {
    "StringEquals": {
      "kms:ViaService": { "Fn::Sub": "s3.${AWS::Region}.${AWS::URLSuffix}" },
      "kms:EncryptionContext:aws:s3:arn": {
        "Fn::Sub": "${Reports.Arn}/reports/inventory/today.csv"
      }
    }
  }
}
```

Read the statement as three questions.

- **Which key?** `Resource` points to the KMS key. The S3 file path belongs in the condition.
- **Who calls KMS?** [`kms:ViaService`](https://docs.aws.amazon.com/kms/latest/developerguide/conditions-kms.html#conditions-kms-via-service) requires S3 in Mumbai to call on the role’s behalf. A direct call from the Python code would miss this condition.
- **Which file?** S3 supplies the object ARN as encryption context here, a label identifying the object whose data key it is unlocking. Both conditions must match. With [S3 Bucket Keys](https://docs.aws.amazon.com/AmazonS3/latest/userguide/UsingKMSEncryption.html) enabled, S3 uses the bucket ARN instead. Revisit the KMS condition and keep the individual paths restricted in S3.

**Deployment lesson.** The template describes the resources, the stack is the deployed group, and a change set previews an update. Review resource changes and stack tags before execution. This update also removed two lab tags. A review of just the IAM policy would have missed that side effect.

## Prove recovery

In Lambda, test only the consumer with `{}`. You can repeat the same check from the CLI while the lab exists. The temporary file holds the function’s response. Keep it private because it includes request identifiers.

```bash
response_file=$(mktemp) &&
aws lambda invoke \
  --function-name northstar-ops024-consumer \
  --profile sandbox --region ap-south-1 \
  --cli-binary-format raw-in-base64-out --payload '{}' \
  "$response_file" &&
python3 -m json.tool "$response_file"
```

Check for a function error, inspect `reports.yesterday` and `reports.today`, and compare both hashes with the producer’s records. Our live retest passed for both files. The direct KMS and wrong-object denials were IAM simulator results. The [recovery record](02-consumer-recovery.md) keeps those tests separate.

## Interview practice

**“Walk me through an S3 incident you solved.”**

> In an AWS lab, a Lambda could read one report but received AccessDenied on another. The role allowed GetObject on both paths, so I compared their encryption settings. The failing file used SSE-KMS. CloudTrail showed that KMS denied Decrypt for the reader role. I scoped access to the report key, S3 in the correct Region and the affected object. I retested both downloads through Lambda and matched their checksums against the original uploads.

**“How would you handle one failure in 100 files?”**

Record the outcome per file. Save failed keys durably so you can retry just those files. Retry temporary failures with backoff. Resolve a persistent permission failure before replaying it. Send a summary alert using SNS. A production option is one SQS message per file with [partial batch responses](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-errorhandling.html), a dead-letter queue for repeated failures and a CloudWatch alarm. Make processing safe to repeat. This was a design discussion.

**“The producer now returns 412. Did we break KMS?”**

Check the write condition. Our producer uses `IfNoneMatch="*"` to protect existing reports. An [occupied key can return 412](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html). Preserve that protection and arrange a controlled retest.

## Final result

[Both roles passed the final test](02-consumer-recovery.md#final-retest-and-cleanup). The two original tags were restored. The stack, report bucket, test files, functions and execution roles were removed. The KMS key and alias remain available for later exercises. This lab verified the report pipeline through the consumer read. The downstream dashboard was outside the test.
