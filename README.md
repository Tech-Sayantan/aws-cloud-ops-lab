# AWS Cloud Operations Lab

**Next exercise · [OPS-053 — Save a resource from an unexpected Terraform replacement](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/54)**

[Five practical tickets](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues?q=is%3Aissue+is%3Aopen) · [Five study guides](#study-guides) · [Interview cases](#interview-cases) · [Previous work](#verified-work)

Northstar is a fictional operations team. Our goal is to diagnose an incident, make one safe change and prove that the customer’s problem is fixed. The live labs use an AWS sandbox. The interview cases use supplied evidence and require no deployment.

## Practice order

Five hands-on exercises remain in this repository. Each adds a skill that is hard to demonstrate by talking alone. Stop when the evidence in the last column is clear.

| Order | Ticket | What went wrong? | What to demonstrate |
| ---: | --- | --- | --- |
| 1 | [OPS-053](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/54) · Terraform state | A refactor wants to replace a live object. | Move one binding and import a separate unmanaged object. Both IDs survive and the next plan is clean. |
| 2 | [OPS-092](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/94) · Terraform CI | A valid network change breaks an application assumption. | Extend the existing module test in a GitHub Actions PR. Show a failing check and the corrected run, plus what Checkov caught. |
| 3 | [OPS-044](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/45) · CloudTrail and Python | An inbound security group rule changed. | Read the event with Boto3, identify the rule and compare it with current access. Handle failure and duplicate events. |
| 4 | [OPS-085](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/86) · Docker and ECR | The base was patched but the service still runs the old package. | Rebuild one dependent image. Verify its digest, package version, scan result, health and rollback path. |
| 5 | [OPS-035](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/36) · SQS and Lambda | A consumer fails on a new shipment format. | Recover one isolated DLQ event. Deliver it twice with the same event ID and prove that the inbox contains one row. |

**Why these five?** The first two turn previous Terraform experience into a safe state change and a working PR check. The third turns an audit event into a reliable Python finding. The fourth proves which image actually shipped. The fifth tests a recovery decision where a careless retry could do the work twice. The separate EKS project covers live Kubernetes scaling and GitOps. Keep that practice in one place.

**How we work.** Tan writes and runs the infrastructure and operations code. Trunks supplies the application, explains the symptom, demonstrates the reasoning and reviews one set of results. Use the console and CLI together where they help. Agree on the cost boundary and teardown before any deployment. Write the lab report only after checking the actual result and cleanup. A study guide can be read beforehand. It never counts as execution evidence. Keep secrets, state and account details out of Git.

## Study guides

Start with the symptom closest to your interview. Follow the example, predict the next observation, then try the interview questions aloud before reading the answers. Each guide includes a worked failure, a recovery decision and code you can inspect without an AWS account.

| Guide | Question to take into the interview | Reference code | Mode |
| --- | --- | --- | --- |
| [OPS-089 · Golden AMIs](study/ops-089/README.md) | Why did the patch disappear when Auto Scaling replaced a server? | [Packer](study/ops-089/inventory.pkr.hcl) · [Ansible](study/ops-089/configure.yml) · [fleet check](study/ops-089/review.py) | Study |
| [OPS-094 · AWS PrivateLink](study/ops-094/README.md) | How can an available endpoint still time out? | [Rule checker](study/ops-094/check_endpoint.py) · [Terraform](study/ops-094/consumer-rule.tf.example) | Study |
| [OPS-095 · Transit Gateway](study/ops-095/README.md) | The server got the packet. Where did the reply go? | [Route simulator](study/ops-095/route_walk.py) | Study |
| [OPS-034 · API Gateway](study/ops-034/README.md) | How can Lambda pass its test while customers get 502? | [Event](study/ops-034/order-v2.json) · [handler](study/ops-034/order_api.py) · [replay](study/ops-034/replay.py) | Study |
| [OPS-035 · SQS and DLQ recovery](study/ops-035/README.md) | Can we replay a shipment safely when the first write may already have succeeded? | [Consumer](study/ops-035/consumer.py) · [replay](study/ops-035/replay.py) | Lab 5 |

**Quick review before an interview.** Read PrivateLink and Transit Gateway together if the question is about connecting networks. Read API Gateway and SQS together if the question is about when a request really finished. Pair Golden AMIs with the [Auto Scaling investigation](tickets/OPS-017/01-scaling-incident.md) if the role involves patching a fleet.

From the repository root, the optional command below runs the five Python demonstrations and their checks locally. It uses Python 3.9 or newer and makes no cloud calls. It does not run Packer, Ansible or Terraform.

```bash
python3 -B study/check_examples.py
```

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

The 31 issues now fall into **10 previously completed tickets, 5 open labs and 16 study-only topics**. The 16 comprise the first four guides above and the twelve interview cases. OPS-035 has a guide and counts once, as a lab. The closed build requests marked *not planned* are study material. They are separate from verified completions.

<details>
<summary>Previously completed tickets</summary>

**Previously completed** · [OPS-001](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/2) · [OPS-024](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/25) · [OPS-015](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/16) · [OPS-022](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/23) · [OPS-021](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/22) · [OPS-047](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/48) · [OPS-007](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/8) · [OPS-023](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/24) · [OPS-012](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/13) · [OPS-017](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/18)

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
