# AWS Cloud Operations Lab

**Next exercise · [OPS-053 — Save a resource from an unexpected Terraform replacement](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/54)**

[Four practical tickets](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues?q=is%3Aissue+is%3Aopen) · [Interview cases](#interview-cases) · [Previous work](#verified-work)

Northstar is a fictional operations team. Our goal is to diagnose an incident, make one safe change and prove that the customer’s problem is fixed. The live labs use an AWS sandbox. The interview cases use supplied evidence and require no deployment.

## Practice order

Only four exercises remain in this repository. Each adds a skill that is hard to demonstrate by talking alone. Stop when the evidence in the last column is clear.

| Order | Ticket | What went wrong? | What to demonstrate |
| ---: | --- | --- | --- |
| 1 | [OPS-053](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/54) · Terraform state | A refactor wants to replace a live object. | Move one binding and import a separate unmanaged object. Both IDs survive and the next plan is clean. |
| 2 | [OPS-092](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/94) · Terraform CI | A valid network change breaks an application assumption. | Extend the existing module test in a GitHub Actions PR. Show a failing check and the corrected run, plus what Checkov caught. |
| 3 | [OPS-044](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/45) · CloudTrail and Python | An inbound security group rule changed. | Read the event with Boto3, identify the rule and compare it with current access. Handle failure and duplicate events. |
| 4 | [OPS-085](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/86) · Docker and ECR | The base was patched but the service still runs the old package. | Rebuild one dependent image. Verify its digest, package version, scan result, health and rollback path. |

**Why these four?** The first two turn previous Terraform experience into a safe state change and a working PR check. The third turns an audit event into a reliable Python finding. The fourth proves which image actually shipped. The separate EKS project covers live Kubernetes scaling and GitOps. Keep that practice in one place.

**How we work.** Tan writes and runs the infrastructure and operations code. Trunks supplies the application, explains the symptom, demonstrates the reasoning and reviews one set of results. Use the console and CLI together where they help. Agree on the cost boundary and teardown before any deployment. Write the lab report only after checking the actual result and cleanup. Keep secrets, state and account details out of Git.

## Interview cases

These twelve conversations can be read in any order. Pick one related to the job description or the lab in front of you. Each includes the clue, the reason for the next check, a recovery decision and a follow-up question. There is no separate build or completion checklist.

### Traffic, DNS and recovery

- [OPS-011 · A new hostname fails TLS validation](interview/network.md#ops-011) — Which certificate did the ALB actually present?
- [OPS-074 · CloudFront and WAF return 403](interview/network.md#ops-074) — Did the edge block the request or did the origin return the error?
- [OPS-093 · VPC peering and private DNS](interview/network.md#ops-093) — If the name resolves, where can the reply still get lost?
- [OPS-077 · Regional disaster recovery](interview/network.md#ops-077) — Can you meet the recovery targets while keeping one writer?

### Monitoring and databases

- [OPS-043 · CloudWatch and SNS](interview/operations.md#ops-043) — Did the alarm see the same data as the dashboard?
- [OPS-091 · Slow checkout after a release](interview/operations.md#ops-091) — Where did the request spend its time?
- [OPS-031 · RDS and Secrets Manager](interview/operations.md#ops-031) — Why would old connections work and new ones fail?

### Delivery and containers

- [OPS-054 · A Terraform workflow was cancelled](interview/delivery.md#ops-054) — What would prove the lock is stale?
- [OPS-078 · Jenkins to GitHub Actions](interview/delivery.md#ops-078) — How can you prove the same release can be built and rolled back safely?
- [OPS-038 · ECS cannot pull an image](interview/delivery.md#ops-038) — Did the task fail before the app started?
- [OPS-060 · Argo CD and Helm](interview/delivery.md#ops-060) — How can Git match while the service is down?
- [OPS-090 · EKS Pods stay Pending](interview/delivery.md#ops-090) — Why can the scheduler reject a Pod when measured CPU is low?

## Ticket reference

The original 31 issues break down into 10 previously completed tickets, 4 open labs, 12 interview cases and 5 retired projects. Only the four open labs require practical work here. Closing a build as *not planned* records a scope decision. It does not certify that a lab was performed or an interview case mastered.

<details>
<summary>Previous work and retired projects</summary>

**Previously completed** · [OPS-001](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/2) · [OPS-024](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/25) · [OPS-015](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/16) · [OPS-022](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/23) · [OPS-021](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/22) · [OPS-047](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/48) · [OPS-007](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/8) · [OPS-023](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/24) · [OPS-012](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/13) · [OPS-017](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/18)

The following builds are outside the current AWS DevOps track. Reconsider one if a target role specifically requires it.

- [OPS-089](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/91) · Golden AMI rollout with Packer — Keep the Ansible rollout and Auto Scaling evidence already available. A separate image factory is useful for a fleet engineering role.
- [OPS-094](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/96) · PrivateLink endpoint service — The current course covers private connectivity through the S3 endpoint lab and the peering case. Publishing an endpoint service can wait for a role that owns one.
- [OPS-095](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/97) · Transit Gateway segmentation — Building a routing hub has a high setup cost for this track. Return routing is covered in the peering case.
- [OPS-034](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/35) · API Gateway route recovery — The existing Lambda and ALB exercises already practise separating invocation problems from application errors. A dedicated API Gateway drill can wait for a serverless role.
- [OPS-035](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/36) · SQS dead-letter queue replay — A safe replay exercise needs message ownership and duplicate handling. Save that work for a role that operates queues.

</details>

## Verified work

- **EC2 Auto Scaling and Linux** — [Why reports slowed down, how to prove the fix and what to say in an interview](tickets/OPS-017/01-scaling-incident.md)
- **ALB and EC2** — [Target groups](tickets/OPS-012/01-inventory-target-group.md), [networking](tickets/OPS-012/02-network-and-security-groups.md), [private service](tickets/OPS-012/03-private-inventory.md) and [the live 301 incident, recovery and interview guide](tickets/OPS-012/04-alb-health-incident.md)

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
