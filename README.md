# AWS Cloud Operations Lab

**Next exercise · [OPS-053 — Save a resource from an unexpected Terraform replacement](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/54)**

[Five practical tickets](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues?q=is%3Aissue+is%3Aopen) · [17 study guides](#study-guides) · [12 incident walkthroughs](#interview-cases) · [Previous work](#verified-work)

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

Choose a question you find hard to explain. For a first pass, read the incident, stop at the first clue and say which check you would run and why. Then follow the code and compare your answer with the example. For a second pass, use **Quick revision** and explain the fix without looking.

[Infrastructure and APIs](#infrastructure-and-apis) · [Traffic, DNS and recovery](#traffic-dns-and-recovery) · [Monitoring and databases](#monitoring-and-databases) · [Delivery and containers](#delivery-and-containers)

### Infrastructure and APIs

These five guides connect common AWS design choices to incidents you may see on call.

| Guide | Question to take into the interview | Reference code | Mode |
| --- | --- | --- | --- |
| [OPS-089 · Golden AMIs](study/ops-089/README.md) | Why did the patch disappear when Auto Scaling replaced a server? | [Packer](study/ops-089/inventory.pkr.hcl) · [Ansible](study/ops-089/configure.yml) · [fleet check](study/ops-089/review.py) | Study |
| [OPS-094 · AWS PrivateLink](study/ops-094/README.md) | How can an available endpoint still time out? | [Rule checker](study/ops-094/check_endpoint.py) · [Terraform](study/ops-094/consumer-rule.tf.example) | Study |
| [OPS-095 · Transit Gateway](study/ops-095/README.md) | The server got the packet. Where did the reply go? | [Route simulator](study/ops-095/route_walk.py) | Study |
| [OPS-034 · API Gateway](study/ops-034/README.md) | How can Lambda pass its test while customers get 502? | [Event](study/ops-034/order-v2.json) · [handler](study/ops-034/order_api.py) · [replay](study/ops-034/replay.py) | Study |
| [OPS-035 · SQS and DLQ recovery](study/ops-035/README.md) | Can we replay a shipment safely when the first write may already have succeeded? | [Consumer](study/ops-035/consumer.py) · [replay](study/ops-035/replay.py) | Lab 5 |

**Quick review before an interview.** Read PrivateLink and Transit Gateway together if the question is about connecting networks. Read API Gateway and SQS together if the question is about when a request really finished. Pair Golden AMIs with the [Auto Scaling investigation](tickets/OPS-017/01-scaling-incident.md) if the role involves patching a fleet.

### Try an example offline

From the repository root, run **one** command below with Python 3.9 or newer. The first replays the cancelled Terraform apply. The second runs all 17 examples and their checks. Both use only the Python standard library. They need no AWS credentials and make no cloud calls.

```bash
python3 -B study/check_examples.py 054
python3 -B study/check_examples.py
```

The optional [real TLS handshake](study/ops-011/handshake.py) and [Helm rendering exercise](study/ops-060/README.md) have separate instructions in their guides. Commands for inspecting an existing AWS environment are for reference.

## Interview cases

Each of these twelve incidents has a full guide, a Python example with tests and a shorter revision sheet. No deployment is required. If you're preparing for the [next Terraform lab](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/54), start with [the cancelled apply](study/ops-054/README.md).

### Traffic, DNS and recovery

| Full guide | Interview question | Code | Quick revision |
| --- | --- | --- | --- |
| [OPS-011 · A new hostname fails TLS validation](study/ops-011/README.md) | Which certificate did the ALB actually present? | [Python](study/ops-011/demo.py) · [TLS](study/ops-011/handshake.py) | [Review](interview/network.md#ops-011) |
| [OPS-074 · CloudFront and WAF return 403](study/ops-074/README.md) | Did the edge block the request or did the origin return the error? | [Python](study/ops-074/demo.py) | [Review](interview/network.md#ops-074) |
| [OPS-093 · VPC peering and private DNS](study/ops-093/README.md) | If the name resolves, where can the reply still get lost? | [Python](study/ops-093/demo.py) | [Review](interview/network.md#ops-093) |
| [OPS-077 · Regional disaster recovery](study/ops-077/README.md) | Can you meet the recovery targets while keeping one writer? | [Python](study/ops-077/demo.py) | [Review](interview/network.md#ops-077) |

### Monitoring and databases

| Full guide | Interview question | Code | Quick revision |
| --- | --- | --- | --- |
| [OPS-043 · CloudWatch and SNS](study/ops-043/README.md) | Did the alarm see the same data as the dashboard? | [Python](study/ops-043/demo.py) | [Review](interview/operations.md#ops-043) |
| [OPS-091 · Slow checkout after a release](study/ops-091/README.md) | Where did the request spend its time? | [Python](study/ops-091/demo.py) | [Review](interview/operations.md#ops-091) |
| [OPS-031 · RDS and Secrets Manager](study/ops-031/README.md) | Why would old connections work and new ones fail? | [Python](study/ops-031/demo.py) | [Review](interview/operations.md#ops-031) |

### Delivery and containers

| Full guide | Interview question | Code | Quick revision |
| --- | --- | --- | --- |
| [OPS-054 · A Terraform workflow was cancelled](study/ops-054/README.md) | What would prove the lock is stale? | [Python](study/ops-054/demo.py) | [Review](interview/delivery.md#ops-054) |
| [OPS-078 · Jenkins to GitHub Actions](study/ops-078/README.md) | How can you prove the same release can be built and rolled back safely? | [Python](study/ops-078/demo.py) · [Workflow](study/ops-078/parity.yml.example) | [Review](interview/delivery.md#ops-078) |
| [OPS-038 · ECS cannot pull an image](study/ops-038/README.md) | Did the task fail before the app started? | [Python](study/ops-038/demo.py) | [Review](interview/delivery.md#ops-038) |
| [OPS-060 · Argo CD and Helm](study/ops-060/README.md) | How can Git match while the service is down? | [Python](study/ops-060/demo.py) · [Helm](study/ops-060/chart/) | [Review](interview/delivery.md#ops-060) |
| [OPS-090 · EKS Pods stay Pending](study/ops-090/README.md) | Why can the scheduler reject a Pod when measured CPU is low? | [Python](study/ops-090/demo.py) | [Review](interview/delivery.md#ops-090) |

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
