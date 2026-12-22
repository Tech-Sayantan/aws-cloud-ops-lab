# OPS-015 · Why did SSH fail after Systems Manager recovered?

[Incident #16](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/16) · [Instance role and profile](05-ec2-role-and-profile.md) · [Security group](04-stateful-security-group.md) · [Boto3 check](../../python-automation/ops-015-session-manager/check_node.py)

**Outcome.** We reached a Linux prompt through a standard Session Manager browser session in Mumbai. The server had zero inbound security group rules throughout the successful test. Attaching the instance profile gave the agent credentials. Choosing the right connection method fixed the remaining access problem.

## Reconstruct the incident

The most useful question was *which connection failed, and when?* These times are relative to the launch of the same tagged instance.

| Elapsed time | Evidence | What we learned |
| --- | --- | --- |
| Launch | CloudTrail `RunInstances` had no instance profile. | The VM could start without a role. |
| 10 seconds | EC2 system log showed SSM Agent could not obtain credentials. The default management role was also unavailable. | The agent was installed and trying to run, but it had no usable AWS identity. |
| 12 min 10 sec | CloudTrail recorded `AssociateIamInstanceProfile` for the profile ending in `_two`. | The profile contained the EC2 role with `AmazonSSMManagedInstanceCore`. |
| 27 min 15 sec | First observed successful `UpdateInstanceInformation` from that assumed role. | The agent could report to Systems Manager. The roughly 15-minute gap was observed in this run. Use a fresh status check to decide when to reconnect. |
| 45 min 21 sec | A later `SendSSHPublicKey` call succeeded. The browser reported an SSH connection error. | AWS accepted a temporary key. The security group still allowed no incoming SSH traffic. |
| 55 min 57 sec | `StartSession` succeeded. The browser showed `sh-5.2$` and Session Manager showed a connected session. | A real operator could use the shell. We kept port 22 closed. |

To investigate a node **before** you can log in, select it in EC2 and choose **Actions → Monitor and troubleshoot → Get system log**. Look for the earliest SSM Agent credential error. Compare it with the instance profile association in CloudTrail. Missing lines in a limited boot log are inconclusive.

## Follow a connection from the browser to the shell

1. **The operator** chooses **Connect → In web browser → SSM Session Manager → Connect**. In this console, the first option was EC2 Instance Connect. That option tries SSH. Session Manager was the third option.
2. **The EC2 instance profile** supplies temporary credentials for the role. Our agent used that role to report its status. Some environments also support account-level [Default Host Management Configuration](https://docs.aws.amazon.com/systems-manager/latest/userguide/setup-instance-permissions.html).
3. **SSM Agent** runs as a Linux service. It initiates outbound connections to AWS over TCP 443. A stateful security group allows replies over established connections. DNS, routes and network ACLs still matter. A private instance can use the required interface VPC endpoints with working DNS and endpoint security groups.
4. **The Linux shell** normally opens as `ssm-user` unless the session configuration overrides it. The local OS account, the operator who requested the session and the role supplying the agent’s AWS permissions answer different questions.

See [SSM Agent credentials](https://docs.aws.amazon.com/systems-manager/latest/userguide/ssm-agent-technical-details.html), [Systems Manager endpoint requirements](https://docs.aws.amazon.com/systems-manager/latest/userguide/troubleshooting-ssm-agent.html) and [EC2 Instance Connect prerequisites](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-connect-prerequisites.html).

## How to repeat the checks

**On the Mac**, use the lab profile and Mumbai explicitly. The checker requires exactly one matching instance and looks up the same instance ID in Systems Manager.

```bash
cd ~/Developer/projects/aws-cloud-ops-lab
python-automation/.venv/bin/python python-automation/ops-015-session-manager/check_node.py
```

The live Boto3 run returned a running instance with a public IPv4 address, the expected profile, required IMDSv2 and an online agent. The version at this check was `3.3.5828.0`. This is a useful first check for an on-call engineer. Exit code zero cannot tell us whether a particular person can open a session.

**For the CLI equivalent**, copy the instance ID from the selected EC2 details into the prompt. This keeps the identifier out of the public notes.

```bash
printf 'Lab instance ID > '
read -r instance_id
aws ssm describe-instance-information --profile sandbox --region ap-south-1 \
  --filters "Key=InstanceIds,Values=$instance_id" \
  --query 'InstanceInformationList[].{Ping:PingStatus,LastPing:LastPingDateTime,Agent:AgentVersion}' \
  --output table
aws ssm get-connection-status --profile sandbox --region ap-south-1 \
  --target "$instance_id" --query Status --output text
```

`Online` is the agent’s reported status. Check how recent the last ping is. [`connected`](https://docs.aws.amazon.com/systems-manager/latest/APIReference/API_GetConnectionStatus.html) indicates the node is ready to receive Session Manager connections. A new shell confirms that the operator’s own request worked.

**Inside the session**, interpret each command separately. These are diagnostic instructions. We did not store the learner’s terminal output.

| Command | Question it answers |
| --- | --- |
| `whoami` | Which Linux account owns the interactive shell? |
| `cat /etc/os-release` | Which distribution and version am I operating? |
| `sudo systemctl status amazon-ssm-agent --no-pager` | Is systemd running the agent? What are the recent service messages? |
| `sudo ssm-cli get-diagnostics --output table` | Which credential and endpoint checks pass? Relate each failure to the feature in use. |

An active process can still have expired credentials or unreachable endpoints. A failed optional check for a feature such as logging needs context. [AWS diagnostics guide](https://docs.aws.amazon.com/systems-manager/latest/userguide/ssm-cli.html)

## Interview practice

**EC2 health checks pass. Why is the node absent from Systems Manager?**

I first match account, Region and instance ID. I check whether the agent is installed and running, how it gets credentials, and whether it can reach the required regional endpoints. In our lab the boot log identified missing credentials. I verified the attachment, then tied the successful check-in to that role and opened a fresh session.

**Why did a successful SSH key request still lead to a timeout?**

Sending a temporary key and establishing an SSH connection are separate operations. The group admitted no inbound TCP 22. The requirement was managed shell access, so we used the working SSM path and preserved the inbound restriction.

**Another engineer gets AccessDenied on StartSession while I can connect. What changes?**

I check the denied caller’s effective access to the target instance and session document, including tag conditions and explicit denies. Giving the machine role more permissions would leave the caller's denial unresolved. [Session Manager policy examples](https://docs.aws.amazon.com/systems-manager/latest/userguide/getting-started-restrict-access-quickstart.html)

## Lab status

Access was restored. The instance remained running at verification. Ending a session leaves the EC2 instance running. Track the instance and its storage until reuse or cleanup is verified.
