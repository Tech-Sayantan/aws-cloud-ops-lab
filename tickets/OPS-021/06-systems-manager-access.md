# OPS-021 · How did we get a shell with zero inbound rules?

[Ticket 22](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/22) · [Previous checkpoint](05-ec2-plan-review.md)

We opened a shell on the development server. Its only security group had no inbound rules. How did a command typed on a laptop reach Linux?

## Follow one command

AWS Systems Manager (SSM) is the AWS service that helps operators manage machines. Session Manager is its interactive terminal feature. SSM Agent is software running inside the operating system. A machine registered with Systems Manager is called a **managed node**.

1. The agent on this EC2 instance uses the instance role and initiates outbound HTTPS connections to AWS. That is why the subnet route, public IPv4 address and outbound TCP 443 rule mattered in this design.
2. An operator requests a session through the console or CLI. AWS evaluates whether that operator can start a session on this target.
3. The agent opens the session's data channel to AWS. The operator's client connects to AWS too. The instance needs no inbound SSH listener for this path.
4. When the operator types `df -h /`, Linux runs it on the instance. Its output travels back through the session. The laptop's disk usage is irrelevant.

A real operations team might use **Session Manager** to investigate one machine interactively, **Run Command** to collect disk usage on a group of servers, and **Patch Manager** to check missing updates. We also used **Parameter Store** when Terraform looked up the Amazon Linux image. Only the interactive connection was verified in this checkpoint.

## Three questions about identity

| Question | What to inspect | Expected in this lab |
| --- | --- | --- |
| Who asked AWS to open the session? | On the Mac, check the AWS CLI identity used for StartSession. | The operator's authenticated AWS identity. |
| Who runs Linux commands? | Inside the session, run `whoami`. | Usually the local account `ssm-user`, unless the session was configured differently. |
| Which credentials sign an AWS CLI request from the server? | Inside the session, run `aws sts get-caller-identity --query Arn --output text`. | With no credential overrides, temporary credentials for the attached role `ops021-dev-ssm`. |

The session gives access to a shell. It does not automatically forward the laptop's AWS credentials. A local Linux administrator can still receive an AWS AccessDenied response. Inspect the identity that actually signed the failing API call.

## Interview follow-ups

**EC2 health checks pass but the node is offline. Where do you look?** Verify the account, Region and instance first. Then check the role and profile, agent process, DNS, and outbound access to the Systems Manager and messaging endpoints. If the node is Online and StartSession returns AccessDenied, check the operator's session permissions. These symptoms point to different parts of the connection.

**Would removing the HTTPS egress rule instantly disconnect everyone?** This server has one outbound rule. Removing it prevents new outbound TCP 443 connections over this path. Security groups track established connections, so an existing session can survive. A working existing shell does not prove that a fresh session can start.

**Will Terraform repair every console change?** A normal `terraform plan` refreshes managed objects and compares them to the configuration. Deleting the separately managed HTTPS rule should produce a create action. Adding a separate SSH rule outside Terraform can produce no corrective action here. The group omits inline ingress rules and the code does not manage that new rule. Review effective security group rules as well as the plan. No rule was changed to test this scenario.

## Evidence from the live checkpoint

- Terraform state recorded 11 managed resources. The instance, VPC and subnet identifiers matched AWS.
- EC2 reported the t3.micro running with both system and instance checks healthy. The profile contained the expected role with AmazonSSMManagedInstanceCore attached.
- Systems Manager reported Amazon Linux 2023, agent version 3.3.5828.0, PingStatus Online and a connected Session Manager session.
- The attached security group had zero inbound rules and one outbound IPv4 rule for TCP 443.
- The review used read-only APIs. The expected Linux username and STS results above are examples. We did not capture shell output, credentials, resource IDs or session IDs here.

Ending a session closes the shell. It leaves the EC2 server running. Review the lab's Terraform teardown before leaving the environment idle.

### References

[Session Manager](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager.html) · [SSM Agent](https://docs.aws.amazon.com/systems-manager/latest/userguide/ssm-agent.html) · [EC2 role credentials](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-metadata.html) · [Connection tracking](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/security-group-connection-tracking.html) · [Terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan) · [Security group rule behavior in provider 6.74.0](https://github.com/hashicorp/terraform-provider-aws/blob/v6.74.0/website/docs/r/security_group.html.markdown#L97-L105)
