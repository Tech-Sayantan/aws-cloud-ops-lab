# OPS-024 · Checkpoint 2 · Did the consumer get the right file?

[Incident #25](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/25) · [How we found the missing permission](01-s3-kms-key-policy.md)

## What the test proved

The consumer downloaded both original reports in Mumbai under its own execution role. Each SHA-256 checksum matched the checksum the producer recorded when it uploaded that file. The two files deliberately contain identical synthetic data.

| Object under `reports/inventory/` | Encryption | Before | After | Bytes | Matches original |
| --- | --- | --- | --- | ---: | --- |
| `yesterday.csv` | SSE-S3 | OK | OK | 34 | Yes |
| `today.csv` | SSE-KMS | 403 AccessDenied | OK | 34 | Yes |

Yesterday’s file is the control. Reading it again tells us the existing download still works. Today’s file is the one that previously failed. Its successful read establishes recovery for this consumer. The dashboard refresh is outside this test.

## Why did changing one permission work?

The consumer already had `s3:GetObject` on both paths. For today’s report, S3 also needed KMS to decrypt the data key on behalf of the consumer. The earlier CloudTrail denial identified that missing action. The existing key policy allowed this account to delegate access through IAM.

The deployed change adds `kms:Decrypt` to the consumer role. Three details limit that permission.

| What to check | How this lab restricts it |
| --- | --- |
| Which key? | The IAM statement specifies the report key ARN. |
| Which service? | `kms:ViaService` requires S3 in Mumbai. |
| Which file? | `kms:EncryptionContext:aws:s3:arn` must equal the ARN of today’s report. |

Both conditions must match. The IAM simulator returned implicit deny for a direct KMS call and for a different object. The two successful downloads above were live tests. [AWS explains why S3 Bucket Keys change the encryption context](https://docs.aws.amazon.com/AmazonS3/latest/userguide/UsingKMSEncryption.html). Bucket Keys were off for this object.

## Interview exercise

**“The Lambda invocation returned HTTP 200. Can we close the ticket?”**

The [Invoke API](https://docs.aws.amazon.com/lambda/latest/api/API_Invoke.html) accepted the synchronous request. Our Python handler catches an S3 error for each file and records it in the result. That lets the handler finish even if one file failed.

Start with the response from the actual consumer. Check for a function error, then inspect both report statuses. Compare each byte count and checksum with the producer’s record. A file with the right length can still contain the wrong numbers.

## Final retest and cleanup

**Can the producer still write without overwriting a report?** Its `IfNoneMatch="*"` condition [rejects a write to an occupied key](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html). We kept that safeguard enabled throughout the retest.

1. Restored both original tags through a CloudFormation change set that reused the deployed template. Verified the tags on the stack, bucket, key, both functions and both roles.
2. Confirmed that the unversioned bucket held only the two expected synthetic reports. Checked their sizes, encryption settings and original SHA-256 values. Used [conditional deletes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-deletes.html) with the observed ETags so a changed object would stop the test.
3. Ran the producer under its own role, then the consumer under its separate role. Confirmed the fresh objects’ encryption settings independently in S3.

| Fresh file | S3 encryption | Producer | Consumer | SHA-256 vs original |
| --- | --- | --- | --- | --- |
| `yesterday.csv` | SSE-S3 | OK, 34 bytes | OK, 34 bytes | Match |
| `today.csv` | SSE-KMS with the lab key | OK, 34 bytes | OK, 34 bytes | Match |

**Recovery option during the incident.** A reviewed stack update could remove only `DecryptTodayViaS3`, preserving the original S3 access, tags and retention settings. That rollback would bring back the encrypted read failure unless another authorization covered it.

**Cleanup verification.** We removed the two new reports and confirmed the bucket was empty. CloudFormation reached `DELETE_COMPLETE`. Its [retention settings](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-attribute-deletionpolicy.html) kept the key, alias and bucket during stack deletion. We then checked the empty bucket again and deleted it separately.

Independent lookups confirmed that the bucket, both Lambda functions and both IAM roles were gone. No matching Lambda log groups remained. The alias still resolved to the original enabled KMS key, with both tags and automatic rotation intact. No key deletion was scheduled.

[Next exercise · EC2 and Session Manager](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/16)
