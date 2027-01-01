# AWS Cloud Operations Lab

Northstar is a fictional operations team. We practise its incidents in a real AWS sandbox and use case studies for scenarios that call for a design review or a recovery decision.

**[Continue with OPS-017 · Slow responses and high CPU](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/18)** · [Review the ALB investigation](tickets/OPS-012/04-alb-health-incident.md) · [Practice order](#practice-order) · [Open tickets](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues?q=is%3Aissue+is%3Aopen) · [All 31 tickets](#ticket-reference)

## Interview practice

**One full study day per ticket, from morning to evening.** The aim is to understand the service well enough to diagnose an unfamiliar version of the problem and explain the decisions aloud. The main exercise in the table is the day's starting point. The ticket defines the evidence and recovery goals.

| Part of the day | What we do together | What the learner should be able to explain |
| --- | --- | --- |
| Morning · Understand the service | Read the ticket like an on-call engineer. Define unfamiliar terms in plain English, draw the actual architecture, trace a healthy request and identify who makes each decision. Predict what breaks if one component fails. | What each service owns, how the components interact and which symptom a failure would produce. |
| Late morning · Build and inspect | Agree on the cost limit and cleanup scope. Walk through the console fields, map them to CLI output and explain the relevant Terraform, Linux or Python code line by line. The learner types and runs the code. | Why each choice matters, which defaults apply and how to prove the healthy baseline. |
| Afternoon · Investigate and recover | Reproduce the reported failure or work through the supplied evidence. Rank competing explanations, pick a test that separates them and read the actual output. Make a reversible correction. Repeat the same workload and check the user outcome. | What ruled each alternative in or out, why the correction was safe and when to roll back. |
| Late afternoon · Apply it in production | Change one assumption, such as traffic, permissions, release timing or dependency health. Discuss monitoring, failure isolation, cost, security and rollback. Add Boto3 or CI automation where it solves a real recurring task. | How a production response would differ, which decisions need approval and what to automate. |
| Evening · Interview and review | Give an unprompted incident explanation, then answer follow-ups that change the evidence. Review the answers, correct misunderstandings and write study notes from the observed results. Verify teardown and update the issue. | A concise, honest interview story, a deeper technical explanation and a plan for the next variation. |

Use long teaching blocks with room to ask questions. Pause when a result changes the diagnosis, when a decision has consequences or when the learner needs clarification. No need to report after every command. Release paid resources as soon as the practical work ends, even if the interview discussion continues.

### Practice order

The course has 31 tickets. Eight were complete when this 23-day sequence began. Day 1 is complete, bringing the total to **9 closed and 22 remaining** at the OPS-012 review. The linked issues carry live status. Day numbers identify the learning order and do not schedule calendar events.

| Day | Ticket | Format | Main exercise | Evidence of completion | Interview question |
| ---: | --- | --- | --- | --- | --- |
| 1 ✓ | [OPS-012](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/13) · ALB and EC2 | AWS lab | Compare the target reason with the response to the actual health probe. | See a healthy target and the right stock through the ALB. | Why might customers still get 200 while the target is unhealthy? |
| 2 | [OPS-017](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/18) · EC2 Auto Scaling | AWS lab | Reproduce one CPU spike under bounded load. Inspect scaling activity and desired versus healthy capacity. | Compare latency at the same request rate after one correction. | What would convince you that adding instances helps? |
| 3 | [OPS-011](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/12) · Route 53, ACM and HTTPS | Case | Trace the changed hostname through DNS, the listener and the certificate the client received. | Identify the mismatch and show how to verify the corrected hostname. | Why can DNS work while HTTPS fails? |
| 4 | [OPS-043](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/44) · CloudWatch and SNS | AWS lab | Trace one missed CPU notification from the metric dimension through alarm history to the subscriber. | Trigger one controlled transition and confirm delivery. | How do you separate a missing datapoint from a failed notification? |
| 5 | [OPS-074](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/75) · CloudFront and WAF | Case | Trace one legitimate 403 to the edge, WAF or origin. | Choose a narrow correction and specify one allowed and one blocked request. | Which log establishes who returned the 403? |
| 6 | [OPS-093](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/95) · VPC peering | AWS lab | Trace a package request in both directions across two VPCs. Repair one missing route. | Fetch the signed test package privately and confirm the access boundary. | Why can DNS succeed while HTTPS times out? |
| 7 | [OPS-094](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/96) · PrivateLink | AWS lab | Follow one connection from the consumer endpoint to a single provider service. | Reach the catalog over the endpoint and verify the intended restriction. | What does an Available endpoint actually prove? |
| 8 | [OPS-095](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/97) · Transit Gateway | AWS lab | Inspect the route table used by the incoming attachment. Correct one shared-service route. | Test both allowed paths and confirm development and production remain isolated. | How do association and propagation differ? |
| 9 | [OPS-053](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/54) · Terraform import and moves | Code | Compare an unmanaged resource with a tracked resource whose address changed. Use import or a moved block as appropriate. | Keep the same real resource IDs and obtain a clean follow-up plan. | When would import create a duplicate binding? |
| 10 | [OPS-054](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/55) · Terraform state locking | Case | Reconcile a cancelled run with its lock owner and the last completed operation. | Explain a safe recovery sequence without clearing an active lock. | What evidence would justify force-unlock? |
| 11 | [OPS-092](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/94) · Terraform testing | Code | Break one network module test in a PR and compare its result with a policy check. | Show a failing run and a corrected run. | Which IAM failure could a mocked provider miss? |
| 12 | [OPS-078](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/79) · Jenkins to GitHub Actions | Code | Move one build and test stage and compare results for the same revision. | Prove the stage runs and explain the rollback path. | Where do OIDC, runner isolation and a SonarQube gate belong? |
| 13 | [OPS-089](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/91) · Golden AMIs | AWS lab | Build one patched image using Packer and verify the package on a disposable instance. | Compare the running package version with the expected version. | How would you roll back a failed instance refresh? |
| 14 | [OPS-085](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/86) · Docker and ECR | AWS lab | Patch a base image and rebuild one dependent image. | Verify the new digest and compare the relevant scan result. | Why can an application retain a vulnerable package after the base was patched? |
| 15 | [OPS-038](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/39) · ECS and Fargate | AWS lab | Trace a single failed image pull using the stopped task reason. | Start a replacement task and verify the image it runs. | Which role pulls the image, and what else can prevent a pull? |
| 16 | [OPS-060](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/61) · Argo CD and Helm | Case | Compare the desired Git revision with rollout conditions and events for a degraded workload. | Select a recovery revision and the checks for application recovery. | How can Synced and Degraded both be true? |
| 17 | [OPS-090](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/92) · EKS scheduling | Kubernetes lab | Use one small workload to reproduce Pending pods after a scaling decision. Review the scheduler event. | Confirm the requested replicas become Ready and serve traffic. | Why might scheduling fail when average CPU is low? |
| 18 | [OPS-044](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/45) · CloudTrail and Boto3 | Code | Extract the principal and exact security group rule from one event. Compare with the current rule. | Distinguish the recorded action from current access. | How far can you attribute an assumed-role session? |
| 19 | [OPS-031](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/32) · RDS and Secrets Manager | Case | Trace a credential rotation through a connection pool and a fresh login. | Specify a continuity test and rollback condition. | Why might old connections work while new ones fail? |
| 20 | [OPS-035](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/36) · SQS dead-letter queue | AWS lab | Identify one failed message and replay a synthetic example with an idempotency check. | Demonstrate one business effect across a duplicate delivery. | When is bulk replay risky? |
| 21 | [OPS-034](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/35) · API Gateway and Lambda | AWS lab | Follow one failed API request from the route to the function. | Retest the failed route and one control request. | Did the request reach the function? |
| 22 | [OPS-091](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/93) · Slow checkout | Incident drill | Trace one latency spike using a log query and aligned metrics. | Make a rollback decision and compare customer latency and errors. | How could connection waits increase while database CPU stays low? |
| 23 | [OPS-077](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/78) · Regional disaster recovery | Tabletop | Walk through a regional outage, the writer switch and failback using a simulated timeline. | Calculate recovery time and data loss against the stated objectives. | What keeps both regions from accepting conflicting writes? |

For a live lab, review the cost boundary and cleanup plan before applying. A case or tabletop uses supplied evidence. Label the conclusions as simulated. Record where a Kubernetes exercise actually ran. Write study notes after the work is verified.

**Earlier completions** · [OPS-001](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/2) · [OPS-024](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/25) · [OPS-015](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/16) · [OPS-022](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/23) · [OPS-021](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/22) · [OPS-047](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/48) · [OPS-007](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/8) · [OPS-023](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/24). Revisit these through interview questions if a gap comes up.

## Ticket reference

<details>
<summary>All 31 original tickets in course order</summary>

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

</details>

## Verified work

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
