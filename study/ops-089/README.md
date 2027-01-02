# Golden AMIs · Why did yesterday’s patch disappear?

[Course index](../../README.md) · [Original incident](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/91) · **Study guide with an optional offline exercise**

[The incident](#1-read-the-incident-like-an-operator) · [Packer and Ansible](#2-make-the-next-server-start-correctly) · [Testing](#3-separate-a-build-from-a-release) · [Rollout and code](#4-replace-the-fleet-without-guessing) · [Interview](#5-interview-practice)

You are on call at Northstar. Yesterday an engineer updated Nginx on two web servers. The package check passed. At 09:00 today the security team reports that the old package is back. Nobody ran a downgrade.

Before opening a terminal, make a prediction. **Did the package change on the same machine, or are we looking at a different machine?** That one question can save you an hour.

The evidence here is simulated. The optional Python example runs without AWS. The remaining code shows how a team could implement this release. No AMI was built, no fleet was refreshed and no vulnerability remediation is claimed.

## 1. Read the incident like an operator

| Time | Instance | Launch template | AMI | Installed Nginx package |
| --- | --- | --- | --- | --- |
| Yesterday 18:00 | A | 7 | image A | Fixed after manual update |
| Yesterday 18:00 | B | 7 | image A | Fixed after manual update |
| Today 09:00 | A | 7 | image A | Fixed |
| Today 09:00 | C | 7 | image A | Old |

B failed a health check overnight. Auto Scaling replaced it with C. The engineer changed B's disk. C got a fresh disk from the same old image.

Think of the four decisions separately.

1. An **Amazon Machine Image (AMI)** supplies the starting contents of the server, including its operating system and installed packages. This example uses EBS snapshots for the disk contents.
2. A **launch template** records how to start EC2. Version 7 points to image A and specifies the instance settings.
3. An **Auto Scaling group (ASG)** tries to keep the requested number of servers running. Here it asks for two servers using version 7.
4. An **Application Load Balancer (ALB)** checks a path before routing normal traffic to each new target. Both package versions might answer that health check successfully.

A golden AMI is an image the team has tested and approved as a common starting point. “Golden” is the team's decision. You still need evidence of what it contains and where it is running.

### Compare the console with the CLI

In **EC2 → Auto Scaling Groups**, open the affected group. Read **Activity** for the reason B left, then **Instance management** for current IDs. In **EC2 → Instances**, compare launch times, AMI IDs and launch template versions. Finally check **EC2 → Launch Templates → Versions** for the image referenced by version 7.

These equivalent read-only commands need an existing authorized sandbox and the correct profile. They are reference material. The first command lists groups so you can select an actual name instead of guessing.

```bash
export AWS_PROFILE=sandbox AWS_REGION=ap-south-1 AWS_PAGER=""
aws autoscaling describe-auto-scaling-groups \
  --query 'AutoScalingGroups[].AutoScalingGroupName' --output table

printf 'Enter the reviewed group name from the list: '
read -r group
aws autoscaling describe-scaling-activities \
  --auto-scaling-group-name "${group:?group name required}" --max-items 5 \
  --query 'Activities[].[StartTime,StatusCode,Description,Cause]' --output table

aws ec2 describe-instances \
  --filters "Name=tag:aws:autoscaling:groupName,Values=$group" \
            "Name=instance-state-name,Values=running" \
  --query 'Reservations[].Instances[].[InstanceId,LaunchTime,ImageId]' --output table

aws autoscaling describe-auto-scaling-groups \
  --auto-scaling-group-names "$group" \
  --query 'AutoScalingGroups[].{GroupTemplate:LaunchTemplate,Members:Instances[].{ID:InstanceId,Version:LaunchTemplate.Version}}'
```

Compare **the same instance IDs** across both outputs. A shared AMI tells you how the machines started. A live package check tells you what is installed now. An authorized Systems Manager session or inventory record can provide that second answer.

## 2. Make the next server start correctly

An engineer suggests running Ansible against every server again. That can buy time during an emergency. To prevent the next replacement from bringing the problem back, put the same configuration into the image build.

```text
Trusted Amazon Linux 2023 parent AMI
         ↓
Packer launches one temporary EC2 builder
         ↓
Ansible installs and checks the exact approved package
         ↓
Packer captures a private candidate AMI
         ↓
Start a fresh test server and verify it
         ↓
Approve the tested AMI ID for launch template version 8
```

### Read the Packer recipe

Open [inventory.pkr.hcl](inventory.pkr.hcl). The [Amazon EBS builder](https://developer.hashicorp.com/packer/integrations/hashicorp/amazon/latest/components/builder/ebs) creates a temporary machine and captures the resulting image. The [Ansible provisioner](https://developer.hashicorp.com/packer/integrations/hashicorp/ansible/latest/components/provisioner/ansible) runs the configuration work on that machine.

- `required_plugins` declares the two integrations. The example allows compatible versions. A release pipeline should lock and record the exact versions it tested.
- `parent_ami` is the reviewed source ID in Mumbai. Check its owner, architecture, root device and release against the trusted catalogue. The example expects an x86-64 Amazon Linux 2023 parent with an EBS root at `/dev/xvda`. A different parent may need a different mapping.
- `build_subnet`, `build_sg` and `ssh_interface` assume a private runner with a route to the builder. Permit SSH only from that runner. The builder needs approved package repository access. If Packer times out before the first task, check those paths before editing the playbook.
- The disk mapping requests an encrypted root. Verify the candidate snapshot is encrypted, the AMI has no public launch permission and the service can use the relevant KMS key. An inaccessible key can break launch even after a good build.
- `tags` records the source, intended package and revision. The playbook independently verifies the actual package. A tag alone could be wrong.
- `extra_arguments` passes the repository release, package version and Git commit together as JSON. These are reviewed inputs. Keep passwords, access tokens and customer data out of both the image and build logs.

### Read the Ansible playbook

Open [configure.yml](configure.yml). Amazon Linux 2023 normally [locks package repositories to a release](https://docs.aws.amazon.com/linux/al2023/ug/deterministic-upgrades.html). Asking an old repository for its latest package can return the very build you are trying to remove.

First read the [Amazon Linux advisory](https://alas.aws.amazon.com/) and identify the fixed package for your distribution. Vendors can backport fixes while keeping the upstream version unchanged. Compare the RPM release as well. Our single-package illustration assumes the same architecture and epoch. A real release check should record the full package identity, dependencies and advisory ID.

1. `assert` rejects malformed inputs. The approved release must actually contain the required package.
2. [`dnf`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/dnf_module.html) selects that repository using `releasever` and asks for a specific Nginx version and release. This is a targeted package example. A full OS upgrade requires a separately tested release process.
3. `rpm -q` asks the installed package database. The second assertion fails the build if the result differs. `changed_when: false` keeps a read-only inspection from looking like a modification.
4. Two `copy` tasks leave a local Git revision and a small `/ready` response in the default Nginx document root. `nginx -t` catches a broken configuration.
5. The play deliberately restarts the temporary builder's service to load the binary and enables it for future boots. `uri` insists on both HTTP 200 and the expected body. This proves only that Nginx works on this builder.

### What can CI check before it spends money?

These checks require Packer and Ansible on the runner. They inspect syntax without starting a builder. The inventory name is fictional.

```bash
packer validate -syntax-only inventory.pkr.hcl
ansible-playbook -i 'builder.example,' --syntax-check configure.yml
```

The comma tells Ansible to read one inventory host from the command line. [Packer's syntax check](https://developer.hashicorp.com/packer/docs/commands/validate) cannot validate plugin settings, permissions or package availability. A real build pipeline should also install reviewed plugins and run full validation with approved inputs before building.

## 3. Separate a build from a release

A candidate AMI can still have a boot problem. Start one disposable instance from the **exact candidate ID** in the intended network and check it after boot. On that test instance the read-only checks would include

```bash
rpm -q nginx
cat /etc/northstar-revision
sudo /usr/sbin/nginx -t
systemctl is-enabled nginx
systemctl is-active nginx
curl -fsS --max-time 3 http://127.0.0.1/ready
```

Compare the package and commit with the release record. Expect a successful configuration check, `enabled`, `active` and `ready`. Then test through the normal client path. A local success cannot establish that the ALB has permission to connect. In the real inventory service also test a known inventory lookup. The example Nginx page checks only the web server.

In GitHub Actions, keep untrusted pull requests away from infrastructure credentials. After review, a protected build job uses [OIDC](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws) to obtain temporary AWS credentials. Restrict the role trust to the intended repository and protected environment. Record the tested AMI ID with the Git commit and test output. Give a separate approved deployment role permission to promote that **same ID**. Rebuilding after approval could produce a different artifact.

## 4. Replace the fleet without guessing

The approved image B is available. **A successful build has changed zero running web servers.** Terraform can prepare launch template version 8 with image B while the group stays pinned to version 7. The release job starts one [Instance Refresh](https://docs.aws.amazon.com/autoscaling/ec2/userguide/instance-refresh-overview.html) with version 8 as its desired configuration. Keep unrelated Terraform applies paused. After success, record version 8 in the Terraform configuration and review the plan for unexpected changes. Avoid letting two automation tools start separate refreshes.

Here is the decision in Terraform. This fragment belongs inside the existing `aws_autoscaling_group` block. It assumes that the group uses a single launch template and that the release job controls the refresh.

```hcl
launch_template {
  id      = aws_launch_template.inventory.id
  version = "7"
}
```

The ID selects the template family. The version picks an exact recipe inside that family. During candidate testing this value stays at `"7"` even after the new template version exists. The release job's desired configuration below explicitly selects version 8 for the refresh. Once it succeeds, reconcile this line to `"8"` before allowing the next apply. Otherwise a later apply can put the group back on version 7. When Terraform owns the entire refresh instead, use that one release path and omit the separate API job.

Run this optional example from the repository root. Python 3.9 or newer is enough. It prints a sample API request and checks four fictional fleets entirely in memory.

```bash
cd study/ops-089
python3 -B review.py
```

Read [review.py](review.py) from the top. `REQUEST` shows what a release job could send. The group, template and alarm names are fictional. The script never submits it.

| Setting | Decision in our two-server example |
| --- | --- |
| `Version = "8"` | Pin the reviewed candidate. Keep version 7 available as a known recovery point. |
| `MinHealthyPercentage = 100` | Aim to keep both servers healthy during replacement. Use ELB health checks on the ASG so application failures count. |
| `MaxHealthyPercentage = 150` | With desired capacity fixed at two, allow room for a third instance. Confirm capacity limits, available addresses and launch quota first. |
| `InstanceWarmup = 120` | Allow startup time from `InService` before moving on. Measure it in your environment. The ASG health check grace period is a separate setting. |
| `CheckpointPercentages = [50, 100]` | After the first of two replacements, inspect the target, errors and a real request. The 300-second pause expires automatically. Manual approval must happen separately. |
| `BakeTime = 180` | Keep watching after replacement before declaring success. These sample times assume the alarm can react inside the observation window. |
| `SkipMatching = false` | Replace the whole small fleet. Budget for each replacement. |
| `AutoRollback = true` | Use a pre-existing, tested error alarm and verify the previous configuration can launch. A broken alarm can undermine this safeguard. |

See the [AWS refresh preferences](https://docs.aws.amazon.com/autoscaling/ec2/APIReference/API_RefreshPreferences.html) for constraints. In **EC2 → Auto Scaling Groups → Instance refresh**, inspect status, progress and failure reason. Under **Target Groups → Targets**, match each ID and health reason to the group. Continue recording real requests during the change. A healthy capacity setting cannot guarantee uninterrupted service.

```bash
aws autoscaling describe-instance-refreshes \
  --auto-scaling-group-name "${group:?select the group in section 1}" \
  --max-items 3 \
  --query 'InstanceRefreshes[].[StartTime,Status,PercentageComplete,StatusReason]' \
  --output table
```

### Predict what the checker flags

The first example in `review.py` has two healthy web servers and both packages are fixed. Would you approve it? Look at the last four lines of output.

```text
manual patch -> west template, west AMI
bad health -> west target
missing host -> unexpected member count
both updated -> member checks pass
```

Each `Member` joins evidence from ASG, EC2, Linux and the target group. `check` counts unique members before comparing each field. Otherwise a report containing only one perfect host could pass. The first fleet still relies on an old image for one member. Even the final result needs a separate check of the group's saved template, a customer request and the next replacement before calling the release durable.

## 5. Interview practice

**A later release uses version 9 and starts returning 503. Would you cancel?**

“First I'd confirm the failing targets and the last known healthy version. A [cancel](https://docs.aws.amazon.com/autoscaling/ec2/userguide/cancel-instance-refresh.html) can leave a mixed fleet. If the refresh is active and eligible, I'd roll back to the working patched version 8. Once the refresh has finished, I'd plan a new controlled refresh to the approved recovery version. I'd verify every target and customer traffic.”

**What could make that rollback fail?**

“[Rollback requires a desired configuration and an eligible previous template](https://docs.aws.amazon.com/autoscaling/ec2/userguide/instance-refresh-rollback.html). I'd check for a numbered previous version, a direct AMI ID, a retained image and working key permissions. A floating `$Latest` or `$Default` reference or an SSM AMI alias can rule out rollback. I'd also check launch capacity. A working old server doesn't prove I can launch another one.”

**What if the old image has a serious vulnerability?**

“I'd involve the incident and security owners. If rollback risks reopening the vulnerability, I'd consider a previously patched version or restrict exposure while preparing a corrected candidate. For urgent containment we can patch a controlled batch through Systems Manager, verify it and then fix the source image so replacement cannot erase that work.”

**EC2 status checks pass. Why does the ALB fail?**

“EC2 can be running while Nginx has a bad configuration. I'd compare target reason, health path and port against the actual listener and local response. A timeout points me toward connectivity or a stalled service. A 404 proves an HTTP server answered that path. I'd compare the new and old revision before changing the health check.”

**What would you keep after the release?**

“The tested parent and child IDs, package evidence, commit, deployment versions, failure counts and rollback decision. I'd retain the recovery image and snapshots while needed. After confirming no live group or recovery plan depends on them, I'd review old AMIs and snapshots separately. I'd also check for forgotten builder instances, disks, temporary keys and security groups.”

**One sentence to remember** — A patch survives replacement when a fresh machine launched from the group's saved configuration starts with the approved package and serves the expected request.
