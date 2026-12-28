# OPS-021 · Review an EC2 plan before launch

[Ticket 22](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/22) · [Previous checkpoint](04-subnet-routing.md)

The plan for the development server says **11 to add, 0 to change, 0 to destroy**. An interviewer might ask what you checked before approving it. Start with the actual resources and the access they grant. Two plans can show identical numbers and expose very different services.

## What the saved plan contains

| Count | Component | What to check |
| ---: | --- | --- |
| 5 | VPC, subnet, internet gateway, route table, association | The web subnet uses the table with the IPv4 default route to the gateway. |
| 3 | Role, permissions attachment, instance profile | EC2 can assume the role. The role has AmazonSSMManagedInstanceCore. The instance receives that role via the profile. |
| 2 | Security group and egress rule | There are no inbound rules. Outbound TCP 443 is allowed to any IPv4 destination, including public Systems Manager endpoints. |
| 1 | EC2 instance | One Amazon Linux 2023 x86-64 t3.micro in Mumbai, a public IPv4 address, IMDSv2 required and an encrypted 8 GiB gp3 root disk that is deleted on termination. |

The AMI lookup reads a public parameter. It creates no AWS resource. The root disk is defined inside the instance block. That is why the plan counts one compute resource even though there is a disk to pay for.

## How to explain the design in an interview

**Why is SSH closed?** The agent on the server initiates an outbound HTTPS connection to AWS. The operator starts a session through Systems Manager. Session Manager carries the shell traffic over the agent's connection, and the stateful security group permits replies. There is no need to open inbound port 22.

**What does the instance profile do?** The trust policy allows EC2 to assume the role. The permissions policy describes what the role may do. EC2 receives the role through an instance profile and makes rotating credentials available to the agent. The person running Terraform needs separate permissions to launch the instance and pass that role to EC2.

**What if the node is offline?** First confirm the account, Region, instance ID and EC2 health. Then check the instance profile and role, the agent process and logs, DNS and outbound HTTPS reachability to the regional Systems Manager endpoints. In this lab that network path requires the public IP and associated gateway route. If SSM already reports Online but StartSession returns AccessDenied, examine the operator's permissions and the allowed session document.

**Why use depends_on?** A reference to the instance profile name tells Terraform that the profile must exist before EC2 uses it. The instance never reads any attribute from the policy attachment, yet its agent needs that policy at startup. An explicit dependency gives Terraform that ordering. It cannot guarantee that IAM has propagated or the agent has registered. The whole-network dependency also waits for routing and is deliberately broad for this small module.

**How could a later plan replace the instance with no code change?** The lookup uses a public parameter for the latest Linux image. When the parameter changes, a fresh plan may select a different AMI. The reviewed plan already contains a specific AMI. A production release can pin a tested version and promote the next image after validation.

## Verification boundary

The local checks included `terraform fmt -check -recursive`, `terraform validate` in both directories, the three mocked network tests and inspection of the saved plan using `terraform show -json ops021.tfplan`. The plan's nine Terraform source files matched the working files. The selected Amazon-owned AMI was available in Mumbai during the review.

The plan file and state stay out of Git. A saved plan can contain sensitive values and applying it proceeds without a second approval prompt. The review covers the plan only. EC2 launch, SSM registration, interactive access and application behavior still require live evidence.

See [AWS SSM Agent troubleshooting](https://docs.aws.amazon.com/systems-manager/latest/userguide/troubleshooting-ssm-agent.html), [Terraform dependencies](https://developer.hashicorp.com/terraform/language/meta-arguments/depends_on) and [applying a saved plan](https://developer.hashicorp.com/terraform/cli/commands/apply).
