# AWS Cloud Operations Lab

This interview course follows a fictional operations team at Northstar through **31 tickets**. For each ticket, learn how the service works, investigate the reported problem and explain how you verified recovery. Compare AWS Console and CLI results, then use Python and Boto3 where automation helps.

[Start at step 1](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/2) · [All tickets](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues?q=is%3Aissue) · [Open tickets](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues?q=is%3Aissue+is%3Aopen) · [Closed tickets](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues?q=is%3Aissue+is%3Aclosed) · [Verified work](#verified-work)

## Course order

Follow the **Step** column for the learning sequence. Each row links a permanent OPS ID to its GitHub issue number. Use the issue for the current status, acceptance criteria and evidence. To resume, find the first open ticket in this sequence.

### Access, storage and automation

| Step | Ticket | Services and tools | Exercise |
| ---: | --- | --- | --- |
| 1 | [OPS-001 · #2](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/2) | IAM, STS and S3 | Grant one team read access and prove that an out-of-scope request fails |
| 2 | [OPS-024 · #25](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/25) | S3 and KMS | Find out why a consumer can read yesterday’s report but cannot decrypt today’s |
| 3 | [OPS-015 · #16](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/16) | EC2 and Systems Manager | Restore Session Manager access to an instance that appears offline |
| 4 | [OPS-022 · #23](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/23) | EBS and Linux | Expand a data disk at 95% utilization, grow the filesystem and verify a snapshot restore |
| 5 | [OPS-021 · #22](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/22) | Ansible and Nginx | Fix failed uploads, verify an idempotent rollout and rehearse rollback |
| 6 | [OPS-047 · #48](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/48) | EBS, Lambda, Boto3 and EventBridge | Schedule an idle-volume report, respect retention holds and verify SNS delivery |
| 7 | [OPS-007 · #8](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/8) | VPC and S3 | Restore a private instance’s downloads through an S3 gateway endpoint |

### Traffic, scaling and monitoring

| Step | Ticket | Services and tools | Exercise |
| ---: | --- | --- | --- |
| 8 | [OPS-012 · #13](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/13) | ALB and EC2 | Diagnose unhealthy targets and verify both the health check and a client request |
| 9 | [OPS-017 · #18](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/18) | EC2 Auto Scaling and Linux | Trace slow responses and high CPU when the group fails to add healthy capacity |
| 10 | [OPS-011 · #12](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/12) | Route 53, ACM and ALB | Recover HTTPS after a hostname change and verify the certificate clients receive |
| 11 | [OPS-043 · #44](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/44) | CloudWatch and SNS | Find the missing CPU alert and confirm delivery to the intended subscriber |
| 12 | [OPS-074 · #75](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/75) | CloudFront and WAF | Locate the source of unexpected HTTP 403 responses and test a narrow fix |

### Private connectivity across VPCs

| Step | Ticket | Services and tools | Exercise |
| ---: | --- | --- | --- |
| 13 | [OPS-093 · #95](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/95) | VPC peering, Route 53 and EC2 | Repair the return route so a private instance can install a signed package from an internal repository |
| 14 | [OPS-094 · #96](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/96) | AWS PrivateLink, interface endpoints and NLB | Publish only the package catalog and resolve a client timeout despite an available endpoint |
| 15 | [OPS-095 · #97](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/97) | Transit Gateway and Terraform | Restore production access to shared services while keeping development and production isolated |

### Terraform, CI/CD and EC2 images

| Step | Ticket | Services and tools | Exercise |
| ---: | --- | --- | --- |
| 16 | [OPS-053 · #54](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/54) | Terraform import and refactoring | Adopt an unmanaged resource and move an existing one without unintended replacement |
| 17 | [OPS-054 · #55](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/55) | Terraform state | Investigate a lock after a cancelled deployment and reconcile a partial apply |
| 18 | [OPS-092 · #94](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/94) | Terraform and GitHub Actions | Gate changes with mocked tests, TFLint, Checkov and Gitleaks. Run approved AWS integration tests with Boto3 and pytest, then verify cleanup |
| 19 | [OPS-078 · #79](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/79) | Jenkins, GitHub Actions and IAM | Migrate a pipeline with OIDC, a self-hosted runner and a SonarQube quality gate |
| 20 | [OPS-089 · #91](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/91) | Packer, Ansible and EC2 Auto Scaling | Build and patch a Golden AMI, then use Terraform and GitHub Actions to test Instance Refresh and rollback |

### Containers and Kubernetes

| Step | Ticket | Services and tools | Exercise |
| ---: | --- | --- | --- |
| 21 | [OPS-085 · #86](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/86) | Docker and ECR | Patch a base image, rebuild dependent services and verify deployed image digests |
| 22 | [OPS-038 · #39](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/39) | ECS on Fargate | Recover a task that cannot pull its container image |
| 23 | [OPS-060 · #61](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/61) | EKS, Helm and Argo CD | Diagnose a synced but unhealthy release and verify a Git-based rollback |
| 24 | [OPS-090 · #92](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/92) | EKS and autoscaling | Find out why new Pods stay Pending after the Horizontal Pod Autoscaler requests more replicas |

### Audit, application dependencies and incident response

| Step | Ticket | Services and tools | Exercise |
| ---: | --- | --- | --- |
| 25 | [OPS-044 · #45](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/45) | CloudTrail, EC2 and Boto3 | Trace a security group rule change, check the current rule and design an alert |
| 26 | [OPS-031 · #32](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/32) | RDS and Secrets Manager | Rotate credentials and test both existing and new database connections |
| 27 | [OPS-035 · #36](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/36) | SQS and Lambda | Investigate a growing dead-letter queue and replay a sample without duplicate effects |
| 28 | [OPS-034 · #35](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/35) | API Gateway and Lambda | Trace a failed request across the gateway and function after a deployment |
| 29 | [OPS-091 · #93](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/93) | ALB, CloudWatch and RDS | Investigate slow checkout despite healthy targets, decide whether to roll back and verify customer recovery |

### Data recovery and disaster recovery

| Step | Ticket | Services and tools | Exercise |
| ---: | --- | --- | --- |
| 30 | [OPS-023 · #24](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/24) | S3 Versioning | Recover the requested version of a deleted report and verify its checksum |
| 31 | [OPS-077 · #78](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/78) | Cross-Region disaster recovery | Rehearse failover and failback, then compare downtime and data loss with recovery objectives |

## Verified work

- **IAM and S3** — [Caller identity](tickets/OPS-001/01-caller-identity.md), [object encryption](tickets/OPS-001/02-s3-object-encryption.md), [Boto3 walkthrough](tickets/OPS-001/05-lambda-boto3.md), [Lambda source](python-automation/ops-001-inventory-reader/index.py) and [access test results](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/2#issuecomment-7914966327)
- **KMS** — [Interview questions](tickets/OPS-024/README.md#interview-practice), [key policy diagnosis](tickets/OPS-024/01-s3-kms-key-policy.md) and [consumer recovery](tickets/OPS-024/02-consumer-recovery.md)
- **EC2 and storage** — [Session Manager recovery](tickets/OPS-015/06-session-recovery.md) and [disk expansion, snapshot restore and teardown](tickets/OPS-022/05-expansion-and-teardown.md)
- **Terraform and Ansible** — [Network module tests and Checkov](tickets/OPS-021/02-network-module-tests.md), [Nginx upload fix](tickets/OPS-021/07-nginx-413-recovery.md) and [drift repair](tickets/OPS-021/08-terraform-drift-and-teardown.md)
- **Cost reporting** — [Scheduled Lambda report and alarm verification](tickets/OPS-047/03-scheduled-report-and-alarms.md)
- **Private networking** — [EC2 download timeout](tickets/OPS-007/03-private-ec2-timeout.md) and [S3 gateway endpoint recovery](tickets/OPS-007/04-s3-gateway-recovery.md)
- **S3 recovery** — [Version selection and checksum verification](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/24)

Use fresh evidence for every new incident. Capture only sanitized findings, test both allowed and denied paths, and verify cleanup before closing the issue.

## End-of-course cleanup

The customer-managed KMS key and alias from [OPS-024](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/25) in Mumbai stay available throughout the course. Other lab resources follow their own ticket cleanup plans. Keep access scoped to each exercise.

After the last exercise, check for remaining data and backups that depend on this key, including copies in other Regions. Once those dependencies are retired or re-encrypted, remove the lab alias, schedule the key for deletion with a seven-day waiting period and verify its state. [AWS key deletion guidance](https://docs.aws.amazon.com/kms/latest/developerguide/deleting-keys.html)
