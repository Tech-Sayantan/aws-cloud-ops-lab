# OPS-054 · Terraform state · An apply was cancelled. Can I release the lock?

[Course index](../../README.md) · [OPS-054 on GitHub](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/55) · [Quick revision](../../interview/delivery.md#ops-054) · [Worked example](#3-decide-whether-any-writer-is-alive) · [Interview practice](#6-interview-practice)

**Study only.** The timeline and IDs are fictional. All you need is the evidence below. The optional Python exercise makes no AWS calls and never runs Terraform.

At 10:05 a teammate messages you. “I cancelled the staging deployment. It was stuck. Can you remove the lock so I can rerun it? The release is waiting.”

You have two minutes before the release lead calls. Here is what you know.

| Time | Evidence |
| --- | --- |
| 10:02 | Run 381 logs `aws_security_group.inventory: Creation complete ... [id=sg-demo]` |
| 10:03 | A user cancels run 381. The workflow page says **Cancelled**. |
| 10:05 | Run 382 fails to acquire lock L7. Its owner looks like the runner for 381. |
| 10:06 | The EC2 console shows the group. The latest saved state you were shown has no entry for it. |

**What would you say on that call?** “Please pause staging applies, including retries. I'm checking who can still write this state. AWS may already have created a resource, so even after the lock clears we need to check what the next run would do.”

There are two problems here. Solve them in order. Can somebody still change the infrastructure? Once that's settled, does Terraform remember what actually got created?

## 1. Follow one resource through an apply

Imagine you wrote this in your network module. The example assumes an existing VPC variable.

```hcl
resource "aws_security_group" "inventory" {
  name        = "inventory-staging"
  description = "Inventory application"
  vpc_id      = var.vpc_id
}
```

The two quoted labels give Terraform a local address, `aws_security_group.inventory`. The `name` is the label the EC2 API receives. AWS generates a third identifier, the group ID. The human-readable name can repeat in a different VPC.

If the caller uses `module "network"`, the complete address starts with `module.network.`. If the caller creates one group per service using `for_each`, an address could end with `["inventory"]`. That detail matters when you repair state.

Think of the three things you can open in three different windows.

| Window | Question it answers | In this case |
| --- | --- | --- |
| Git, at the exact commit for run 381 | What do we want? | A group for staging |
| Terraform state in the shared backend | Which real object does this address manage? | Mapping missing |
| AWS in the intended account, Region and VPC | What exists right now? | `sg-demo` |

Terraform calls the provider, AWS creates a group and the provider returns its ID. Terraform records bindings in state and persists state as it works. The AWS operation and the write to the backend are separate operations. An interruption between them can leave a real group without a saved binding. Sometimes everything was saved before cancellation. The timestamps alone cannot tell us which happened.

Now suppose two writers both read a state with no group. Both decide to create it. One may get a duplicate-name error. With unique generated names, both might create resources and only one ends up managed. A backend that supports [state locking](https://developer.hashicorp.com/terraform/language/state/locking) lets a cooperating writer claim exclusive access while it works. That protection covers one state. Someone editing AWS in the console can still change the group.

## 2. Find the exact state before touching anything

This is an example of what to **read** in the repository. Keep the lab offline. The bucket here is fictional.

```hcl
terraform {
  required_version = ">= 1.10.0"
  backend "s3" {
    bucket       = "example-bucket"
    key          = "staging/network.tfstate"
    region       = "ap-south-1"
    use_lockfile = true
  }
}
```

- `required_version` sets a minimum CLI version for this example. Use the team's pinned version during recovery.
- `bucket` and `key` tell you where the default workspace saves the state. The backend Region locates the bucket. A provider could still manage resources in a different Region or account.
- `use_lockfile` opts into S3 native locking. For this example the lock object ends in `network.tfstate.tflock`. Older projects may use DynamoDB locking, which HashiCorp now marks deprecated. Identify the mechanism the failed job actually used.
- A workspace named `blue` normally stores this state at `env:/blue/staging/network.tfstate` with the default workspace prefix. Same code and bucket, different object. Two folders with different names can also point to one identical object.

Read the actual workflow. An initialization step can supply `-backend-config`, set `TF_WORKSPACE`, or change the working directory. Verify the account used for state access separately from the deployment role. See [S3 paths, permissions and versioning](https://developer.hashicorp.com/terraform/language/backend/s3).

In **GitHub → Actions**, open both runs. Compare commit, job, working directory, runner and the timing of the last Terraform output. Locate the lock error. It usually gives a path, lock ID, operation, owner and creation time. A runner username shared by every job is a lead. Match it to a specific run using timestamps and runner records.

In **S3 → Buckets → the backend bucket → Objects**, check the exact state key and **Show versions**. Record the latest version ID and timestamp privately. Confirm that a protected recovery copy exists through the team's backup process. State can contain secrets, even when an output says `sensitive`. Keep the state, plan files and raw logs out of public tickets.

## 3. Decide whether any writer is alive

The important word in “cancelled workflow” is *workflow*. A child process on a self-hosted runner or a remote operation it submitted might still be running.

1. Ask the owner of run 381 to establish whether its Terraform process or remote operation exited. Check runner or remote job records. A disappeared browser tab tells you nothing.
2. Check other pipelines, scheduled jobs and engineers who can use this same state. Pause new writers. If a writer is active, let its owner finish or arrange a controlled stop. If you cannot establish ownership, keep the hold.
3. Recheck the current lock. If it disappeared, there is nothing to unlock. If it changed from L7 to L8, start again with L8's owner.
4. Only when the owner has confirmed their own writer exited, automatic release failed, competing writers are paused and the same lock remains should they review recovery. In the correct initialized directory and workspace, the command form is `terraform force-unlock LOCK_ID`. The argument is the **current lock ID**. It is different from a workflow number and from the S3 object version ID. Leave the confirmation prompt enabled. Read [what force-unlock actually changes](https://developer.hashicorp.com/terraform/cli/commands/force-unlock).

Unlocking removes coordination for that state. It cannot kill an old process, undo a security group or rebuild a missing record. Skipping locking with `-lock=false` would let another writer proceed while the original risk still exists.

### Run the decision in Python

From the repository root, if you want to see how one clue changes the answer, run these commands.

```bash
cd study/ops-054
python3 -B demo.py
python3 -B -m unittest -v test_demo
```

Read [demo.py](demo.py) alongside the [six tests](test_demo.py). Here is the part I want you to remember.

```python
if not e.owner_confirmed or e.writer_running is None:
    return "HOLD - establish ownership and process status"
if e.writer_running:
    return "WAIT - an active writer owns the lock"
```

`e` is a small bundle of evidence. `None` means “we haven't checked yet.” `False` means “we checked and the process stopped.” A simple `if not e.writer_running` would accept both values. That's how an automation script can accidentally give permission when the monitoring API failed.

The first replay prints `HOLD`. At 10:08 `replace(first, writer_running=False)` makes a copy with just that fact changed. Now you get `REVIEW`. Change the ID and you get `STOP` even though the original process is dead. The example never authorizes an unlock. It shows which conversation the evidence supports.

## 4. The lock cleared. Why does the plan want another group?

Now use an approved, initialized working directory at the correct revision. In a real review these inspection commands help confirm the account and mapping. The profile passed to the AWS CLI only applies to those AWS commands. Check Terraform’s own backend credentials and provider role separately. Use a read-only AWS profile authorized for the target account. The example prompts you for real values so a sample ID cannot accidentally look like evidence.

```bash
printf 'AWS profile: '
read -r PROFILE
printf 'Group ID from the creation log: '
read -r SG
aws sts get-caller-identity --profile "$PROFILE" --query Account
aws ec2 describe-security-groups --profile "$PROFILE" --region ap-south-1 \
  --group-ids "$SG" \
  --query 'SecurityGroups[].{Id:GroupId,Vpc:VpcId,Name:GroupName,Owner:OwnerId}' \
  --output table
terraform workspace show
terraform state list -id="$SG"
```

In **EC2 → Security Groups**, compare the same four fields. Match the group with the creation log, VPC, expected tags and audit history. An empty state listing means the selected state has no matching ID. Check other possible state owners before concluding the object is unowned.

A normal `terraform plan -lock-timeout=2m` lets Terraform wait up to two minutes to acquire a lock. This timeout never declares an existing lock stale. Read every proposed action. In this case the plan proposes `+ create` because the mapping is missing. Stop before apply.

| New finding | What I would review |
| --- | --- |
| Correct ID already tracked at this address | Inspect attribute differences, including rules and tags. |
| Same ID under an old address in this state after a rename | A `moved` block can preserve the binding. |
| Group belongs to a different team or state | Coordinate ownership. Two states must never both manage this group. |
| Intended group is genuinely untracked, ownership established | Review an import to the precise address. |
| ID differs or AWS lookup fails | Recheck scope, permissions and deletion history. Hold off on import. |

For Terraform 1.5 or newer this is how I'd propose the import in a reviewed change. Assume the group is declared at the **root** as in our first example and the verified group ID is provided separately.

```hcl
variable "verified_group_id" {
  type = string
}

import {
  to = aws_security_group.inventory
  id = var.verified_group_id
}
```

`to` says which resource block should own the group. `id` says which AWS object to associate with it. For the isolated example I want to see **1 to import, 0 to add, 0 to change, 0 to destroy**. Import can also bring proposed changes. Check any difference in rules, descriptions, tags or replacement requirements before approving an apply. Review [import behavior](https://developer.hashicorp.com/terraform/language/import) and [plan modes](https://developer.hashicorp.com/terraform/cli/commands/plan).

After an approved reconciliation, the same ID should appear exactly once at the intended address. Verify the real group's rules, check application connectivity and run a fresh normal plan. Discard the pre-incident plan. If a change looks wrong, halt further applies and compare with the protected version. Restoring old state blindly can forget resources created after that version. It cannot rewind AWS.

## 5. Prevent a repeat without hiding real drift

A GitHub Actions workflow targeting this one shared state could use a fixed group.

```yaml
concurrency:
  group: staging-network-state
  cancel-in-progress: false
```

Every job writing this state in the same repository must agree on that name. A branch-specific group would allow two branches to write the same state. Under the [default concurrency behavior](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency) a newer pending run can replace an older pending run. Decide how to queue required releases. Keep backend locking for other repositories and local operators.

For scheduled drift detection use a review-only plan with `-detailed-exitcode`. Exit 0 means no diff, 1 means error, 2 means a proposed change. A diff can come from a Git change too. Compare with the last deployed revision before calling it drift. Preserve errors as failures and send differences for review.

## 6. Interview practice

**“Production is blocked. Would you unlock after five minutes?”**

“I'd identify the state and lock owner first. A long-running apply can be healthy. I'd pause other writers and verify the owner's process and any remote operation have stopped. If the same lock remains after failed cleanup, the owner can recover it under review. Then I'd reconcile the partial run before resuming.”

**“Why can't a refresh-only plan find my new group?”**

“Refresh checks objects Terraform already knows about. It has no binding telling it that this particular group belongs to that address. I'd prove ownership, review an import and check a normal plan afterward.”

**“Can I fix this with state rm?”**

“That forgets a binding while leaving the AWS object in place. Here we already lack the binding. If the resource block remains, a future plan can propose creating a duplicate.”

**“Two jobs show different workspace names. Are we safe?”**

“I'd compare the effective backend and object keys. Separate keys can prevent contention yet still allow both states to manage the same physical group. I'd check resource ownership too.”

**“What evidence would you put in the closure note?”**

“The affected state scope, confirmation the old writer exited, the recovery decision, proof of one binding to the intended group, the reviewed plan result and application check. I'd link restricted logs privately.”

**Try it aloud.** At 10:09 L7 disappears and the next plan shows `+ create`. Explain why you would skip unlocking and still pause the deployment. If your answer mentions both the missing state binding and the existing AWS ID, you've separated the two problems.
