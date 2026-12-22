# OPS-015 · How does the server get its permissions?

[Incident #16](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/16) · [Security group checkpoint](04-stateful-security-group.md) · [Read-only Boto3 check](../../python-automation/ops-015-session-manager/check_node.py)

## What we verified before launching EC2

Both lab role names existed at the time of the check. The role ending in `_two` is the one selected for this exercise. Each role trusted the EC2 service, had the AWS-managed `AmazonSSMManagedInstanceCore` policy, and was contained in a matching instance profile. Neither had an inline policy or a permissions boundary. We left both in place.

| Question | Evidence for the selected role |
| --- | --- |
| Who can assume the role? | The trust policy allows `ec2.amazonaws.com` to call `sts:AssumeRole`. |
| What can the agent do? | The attached policy allows the agent to report to Systems Manager and use its messaging channels. |
| What do we select on the instance? | The instance profile named `northstar-ec2-ssm-role_two`. It contains the selected role. |
| Who can start a session? | The operator needs separate session permissions. The agent and the operator have different jobs. |

The IAM simulator allowed `ssm:UpdateInstanceInformation` and the four tested control and data channel actions for the selected role. It returned implicit deny for `ssm:StartSession`. This is expected for the machine role. Simulation cannot prove that an instance has the profile attached, that the agent is running or that a person can open a shell.

## Interview question

**What if the trust policy named Lambda while the permission policy still allowed Systems Manager actions?**

EC2 could no longer assume that role to get fresh credentials. Adding more SSM actions to the permissions policy would leave the trust problem in place. Check the trust relationship, the role in the instance profile and the profile actually attached to the instance. Existing temporary credentials can remain valid until they expire.

## Repeat the role checks

In **IAM → Roles**, select the role ending in `_two`. Compare **Trust relationships** with **Permissions**. The first command below reads the trust policy. The second lists attached policies. The third lists instance profiles containing this role.

```bash
role=northstar-ec2-ssm-role_two
aws iam get-role --profile sandbox --role-name "$role" \
  --query 'Role.AssumeRolePolicyDocument.Statement' --output json
aws iam list-attached-role-policies --profile sandbox --role-name "$role" \
  --query 'AttachedPolicies[].PolicyName' --output table
aws iam list-instance-profiles-for-role --profile sandbox --role-name "$role" \
  --query 'InstanceProfiles[].InstanceProfileName' --output table
```

The [IAM console creates a matching profile for an EC2 role](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_switch-role-ec2_instance-profiles.html). CLI and API workflows can give them different names. The profile lets EC2 supply rotating temporary credentials to the agent. [SSM permissions reference](https://docs.aws.amazon.com/aws-managed-policy/latest/reference/AmazonSSMManagedInstanceCore.html)

## Check the actual machine

The Python check uses two read-only calls. It finds a single EC2 instance by tags, then looks up that exact instance ID in Systems Manager. The defaults are `Lab=OPS-015`, `Name=northstar-ops015-01` and Mumbai. It reports the public address as a yes/no value and omits account and instance IDs.

```bash
python3 python-automation/ops-015-session-manager/check_node.py
```

Use a Python environment with Boto3 and an authenticated lab profile. Run `--help` to see overrides. Exit code 0 means the expected profile is attached and the node is online. Code 1 means a selected instance needs attention or more time. Code 2 means selection or the AWS request could not be completed.

At this checkpoint the live inventory contained zero matching instances. The missing-profile and online examples were tested with simulated responses. A live Session Manager connection is still pending.
