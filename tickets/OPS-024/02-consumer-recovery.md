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

## Handover

- The stack update also removed the lab and purpose tags. Restore the original values and verify them on the stack and resources.
- The producer uses `IfNoneMatch="*"` to protect existing objects. A repeat upload to an occupied key can return [HTTP 412](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html). Arrange a controlled producer test before closing the incident.
- If the permission must be rolled back, review a change set removing only `DecryptTodayViaS3` while preserving tags and retention settings. Expect the encrypted download to fail again unless another permission covers it.
- Follow the ticket cleanup plan and retain the lab KMS key and alias for later exercises.
