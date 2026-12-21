# OPS-024 · Checkpoint 1 · Why can the same reader open only one report?

[Incident #25](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/25) · Diagnosis recorded · [Consumer retest results](02-consumer-recovery.md) · [Study guide](README.md)

## What changed between the reports?

The producer uploaded two synthetic files with identical checksums. The operator compared their S3 properties in Mumbai. The two application reads ran under a separate consumer role.

| File under `reports/inventory/` | Size | S3 encryption field | Consumer download |
| --- | ---: | --- | --- |
| `yesterday.csv` | 34 bytes | `AES256` (SSE-S3) | Succeeded |
| `today.csv` | 34 bytes | `aws:kms` (SSE-KMS) | HTTP 403 AccessDenied |

The operator's successful `head-object` requests tell us which encryption each object uses. They say nothing about the consumer's ability to read the bytes. The encryption difference gave us a reason to investigate KMS. The role policies and CloudTrail supplied the evidence.

## How to read the key policy

The statement named `EnableAccountIAM` lets the owning account use IAM policies to grant permissions on this key.

| Field | Meaning in this statement |
| --- | --- |
| `Version` | The language version AWS uses to interpret the policy. |
| `Sid` | A name chosen for the statement. The name itself grants no permissions. |
| `Effect` | `Allow` gives the principal the authority described by the statement. |
| `Principal` | The account ARN ending in `:root` represents the AWS account here. Individual roles still need authorization. |
| `Action` | `kms:*` lets the account delegate all applicable KMS actions for this key through IAM. |
| `Resource` | In this key policy, `*` means the specific key carrying the policy. An IAM role policy can use a key ARN to select the intended key. |

A useful distinction from [OPS-001](../OPS-001/01-caller-identity.md) is where the ARN appears. The ARN in an STS caller identity response describes the credentials in use. The ARN under `Principal` in this key policy tells us who can delegate access.

[AWS default key policy](https://docs.aws.amazon.com/kms/latest/developerguide/key-policy-default.html) · [Elements of a key policy](https://docs.aws.amazon.com/kms/latest/developerguide/key-policy-overview.html)

## What happened during the download?

1. The producer role could put both objects. For today's single upload it could also request a data key through S3 using `kms:GenerateDataKey`.
2. The consumer's only role policy allowed `s3:GetObject` for both object keys. The customer-managed key was enabled. No KMS grants were present.
3. To return today's file, S3 needed KMS to decrypt the encrypted data key on the consumer's behalf. The role lacked `kms:Decrypt`. A captured CloudTrail event showed a denied `Decrypt` request by the consumer for this key.

**Interview question** — Why didn't upload success prove the download would succeed?

The two requests used different roles and needed different actions. I would check the identity making the failed request, compare the actual object encryption settings and verify the denied action in CloudTrail before changing access. [AWS guidance on SSE-KMS permissions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/UsingKMSEncryption.html)

No permissions were changed during this checkpoint. [Checkpoint 2](02-consumer-recovery.md) records the later permission change and successful checksum comparison.
