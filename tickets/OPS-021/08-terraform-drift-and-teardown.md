# OPS-021 · How we proved Terraform repaired drift and removed the lab

[Ticket #22](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/22) · [Nginx 413 incident](07-nginx-413-recovery.md) · [Ansible playbook](../../ansible/ops-021/fix.yml)

## The short interview story

We changed one EC2 Name tag outside Terraform. The saved plan proposed restoring the name in place. We checked the actual diff before applying it because this configuration also looks up a current Amazon Linux image. An unrelated image change could have proposed replacing the server. CloudTrail confirmed the name was restored before termination. We checked Terraform state and the original AWS resource IDs independently after destroying the disposable environment.

## Follow the evidence

| Order | What we observed | What it proves |
| --- | --- | --- |
| 1 | Before the exercise, Terraform reported a clean plan even while the Nginx upload limit had been rolled back. | Ansible owned the configuration file on disk. This Terraform root managed infrastructure. |
| 2 | CloudTrail recorded a console-session `CreateTags` event changing `Name` to `ops021-dev-web-manual`. | The cloud value changed after provisioning. |
| 3 | The saved plan proposed only an update to `aws_instance.web`, restoring `ops021-dev-web` with zero additions or deletions. | The EC2 instance could be kept. A plan alone does not establish that the update ran. |
| 4 | A second `CreateTags` event from Terraform restored the intended name 93 seconds after the first event. The pre-destroy state also showed that name. | The planned correction actually reached AWS. |
| 5 | CloudTrail recorded `TerminateInstances` after the correction. The learner reported 11 resources destroyed. | The deletion request was sent. We still needed to check the result. |

The plan contained refresh details for other objects. Only the EC2 tag required a corrective action. When reviewing plan JSON, distinguish observations in `resource_drift` from proposed operations in `resource_changes`.

## Verified teardown

We checked the development root's default workspace, the original resources in Mumbai and the associated global IAM objects. The AWS checks were read-only.

| Area | Evidence |
| --- | --- |
| Terraform | `terraform state list` succeeded with no entries. The current state had zero resources and zero outputs. The backup identified 11 managed resources and one data source. |
| Compute and storage | EC2 returned `terminated`. The encrypted root volume and primary network interface were absent. No owned snapshots for that volume, attached volumes or associated Elastic IPs were found. |
| Network | The VPC, subnet, internet gateway, route table, association, security group and standalone HTTPS rule were absent. No network interfaces remained in the VPC. |
| Identity and access | The lab role and instance profile were absent, leaving no policy attachment on that role. The AWS-managed policy itself is shared. No active SSM session or managed-node registration was found for the instance. |

A terminated EC2 record can still appear in search results. The remaining matching tag belonged to that terminated record. The check covered OPS-021. The shared course KMS key is outside this Terraform root. No state, backup, credentials or binary plans were published.

## Three questions to practise

**If someone deletes a managed EC2 instance, what happens?** A normal plan refreshes the resource. If its declaration still calls for one instance and nothing else prevents creation, Terraform proposes a new instance. The replacement has a new identity. Recreating compute cannot recover the contents of a deleted disk.

**How do destroy and state removal differ?** `terraform destroy` requests deletion of managed infrastructure in the selected state. `terraform state rm` forgets a binding and leaves the real resource running. The next plan may propose another instance if the declaration remains. The old one can continue to cost money. Check the address, state and owner before removing any binding.

**Would you import an emergency console fix?** First check whether Terraform already tracks the object. If it does, inspect the incident record and CloudTrail, confirm whether the change should stay, and review the plan. For an approved permanent fix, update the configuration through a pull request and confirm the new plan preserves it. For a temporary fix, coordinate reversal after the incident. Import is for an existing object that is not bound in the intended state. Confirm no other state owns it first.

## How a team automates drift checks

A scheduled GitHub Actions or Jenkins job can check active environments. HCP Terraform also offers workspace health assessments. Give the job the deployed revision, matching variables and provider versions, the correct account and workspace, and access to the same remote state as deployment. Use a short-lived role with resource read access and the required backend and locking permissions. Keep deployment privileges separate.

Example shell step for a CI job that already selected the right environment and credentials. It only plans. The job should route each exit code to the corresponding outcome below.

```bash
set -eu
terraform init -input=false -lockfile=readonly
rc=0
terraform plan -input=false -no-color -detailed-exitcode -lock-timeout=60s || rc=$?
case "$rc" in
  0) echo "No proposed changes" ;;
  2) echo "Review differences and notify the owner" ;;
  *) echo "Drift check failed" >&2 ;;
esac
exit "$rc"
```

| Code | Meaning | Response |
| --- | --- | --- |
| 0 | No proposed changes | Record a successful check. |
| 1 | The check failed | Investigate credentials, backend locks, provider or configuration errors. Drift status is unknown. |
| 2 | The plan contains changes | Send a sanitized alert. Check for external edits, newer inputs, code changes and data sources. Require review before applying. |

The `|| rc=$?` preserves Terraform's result even when the shell exits on errors. CI systems commonly treat any nonzero exit code as a failed step. Branch on the captured code before exiting, or explicitly handle code 2 in the CI wrapper. The snippet shows classification only. It does not send an alert or install a schedule.

A normal plan asks what Terraform would change to reach the desired configuration. A `-refresh-only` plan previews how recorded state and outputs would change to reflect live objects. Applying refresh-only will not repair the remote object or edit the configuration.

Use only active deployments in the schedule. This lab used local state and was intentionally destroyed. Running a normal plan again with the original files would propose provisioning the lab again. Never let a scheduled job automatically apply that proposal.

### References

[Terraform plan and exit codes](https://developer.hashicorp.com/terraform/cli/commands/plan) · [Destroy](https://developer.hashicorp.com/terraform/cli/commands/destroy) · [State removal](https://developer.hashicorp.com/terraform/cli/commands/state/rm) · [Import](https://developer.hashicorp.com/terraform/cli/commands/import) · [HCP Terraform health](https://developer.hashicorp.com/terraform/cloud-docs/workspaces/health) · [GitHub scheduled workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)
