# AWS Cloud Operations Lab

A 24-ticket interview course for a fictional Northstar operations team. Each exercise starts with a service concept and a real support question. Use the AWS console, reproduce the result with the CLI, then automate repeatable work with Python where it helps.

[Start EC2 and Session Manager](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/16) · [Study the S3 and KMS lab](tickets/OPS-024/README.md) · [OPS-001 results](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/2#issuecomment-7914966327) · [Current issues](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues)

## Course order

Follow the step column. The original GitHub issue numbers and OPS identifiers stay in place so existing links keep working. Each row defines the scope for this course, including any follow-up to an older exercise.

| Step | Issue | Services | Exercise |
| ---: | --- | --- | --- |
| 1 | [#2](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/2) | IAM and S3 | Grant read access to one team and verify the boundary |
| 2 | [#25](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/25) | S3 and KMS | Find out why today’s encrypted report cannot be read |
| 3 | [#16](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/16) | EC2 and Systems Manager | Restore access to a server missing from Session Manager |
| 4 | [#23](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/23) | EBS and Linux | Expand a data disk at 95% utilization and verify the filesystem |
| 5 | [#22](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/22) | Ansible and Systems Manager | Recover Nginx after a bad configuration rollout |
| 6 | [#48](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/48) | Lambda, Boto3 and EventBridge | Report unattached EBS volumes and their estimated cost |
| 7 | [#8](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/8) | VPC and S3 | Restore private downloads through an S3 gateway endpoint |
| 8 | [#13](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/13) | ALB and EC2 | Diagnose unhealthy targets when direct requests succeed |
| 9 | [#18](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/18) | EC2 Auto Scaling | Investigate a CPU spike and a group that fails to scale |
| 10 | [#12](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/12) | Route 53 and ACM | Recover HTTPS after a DNS and certificate change |
| 11 | [#44](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/44) | CloudWatch and SNS | Find the missing CPU alert and prove notification delivery |
| 12 | [#75](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/75) | CloudFront and WAF | Trace unexpected 403 responses for legitimate traffic |
| 13 | [#54](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/54) | Terraform import | Adopt an existing resource and prevent unwanted replacement |
| 14 | [#55](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/55) | Terraform state | Recover a cancelled deployment and reconcile drift |
| 15 | [#79](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/79) | GitHub Actions and IAM | Migrate Jenkins with OIDC, a self-hosted runner and a SonarQube gate |
| 16 | [#86](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/86) | Docker and ECR | Patch a vulnerable base image and rebuild affected services |
| 17 | [#39](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/39) | ECS on Fargate | Recover a task that cannot pull its image |
| 18 | [#61](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/61) | EKS, Helm and Argo CD | Recover an unhealthy release and verify the rollback |
| 19 | [#45](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/45) | CloudTrail and EC2 | Identify an exposed admin port and alert on rule changes |
| 20 | [#32](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/32) | RDS and Secrets Manager | Restore connections after a credential rotation |
| 21 | [#36](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/36) | SQS and Lambda | Trace duplicate processing and safely replay failed messages |
| 22 | [#35](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/35) | API Gateway and Lambda | Repair an API route after a deployment |
| 23 | [#24](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/24) | S3 Versioning | Recover an overwritten report and define retention |
| 24 | [#78](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/78) | Cross-Region recovery | Rehearse a failover and measure data loss and downtime |

## Verified work

- [Diagnose an Nginx 413 with Ansible](tickets/OPS-021/07-nginx-413-recovery.md) and [verify Terraform drift repair and teardown](tickets/OPS-021/08-terraform-drift-and-teardown.md)
- [Check the caller identity](tickets/OPS-001/01-caller-identity.md)
- [Explain the encryption on an S3 report](tickets/OPS-001/02-s3-object-encryption.md)
- [Follow the Boto3 checks line by line](tickets/OPS-001/05-lambda-boto3.md) with the [Lambda source](python-automation/ops-001-inventory-reader/index.py)
- [Review the S3 and KMS interview questions](tickets/OPS-024/README.md#interview-practice), [diagnose the encrypted report failure](tickets/OPS-024/01-s3-kms-key-policy.md) and [verify the consumer recovered](tickets/OPS-024/02-consumer-recovery.md)

Use fresh evidence for every new incident. Capture only sanitized findings, test both allowed and denied paths, and verify cleanup before closing the issue.

## End-of-course cleanup

The customer-managed KMS key and alias from [OPS-024](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/25) in Mumbai stay available for all 24 exercises. Other lab resources follow their own ticket cleanup plans. Keep access scoped to each exercise.

After the last exercise, check for remaining data and backups that depend on this key, including copies in other Regions. Once those dependencies are retired or re-encrypted, remove the lab alias, schedule the key for deletion with a seven-day waiting period and verify its state. [AWS key deletion guidance](https://docs.aws.amazon.com/kms/latest/developerguide/deleting-keys.html)
