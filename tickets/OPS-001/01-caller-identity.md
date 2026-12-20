# OPS-001 · Checkpoint 1 · Whose permissions are we testing?

[Northstar Commerce access request](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/2) · Identity check completed · Developer access tests pending

## The request

An Inventory developer needs to read the team's daily reports for one sprint. The same S3 bucket holds Finance reports. An operator who can download a file might still be unable to answer the developer's question, “Can I download it with my own sign-in?”

Before changing permissions, identify the caller that made the request. This also helps avoid changing the wrong account when a browser and terminal have different sessions.

## What we ran

```bash
aws sts get-caller-identity \
  --profile sandbox \
  --region ap-south-1
```

The command succeeded. The returned ARN ended in `:root`. The account ID and the full identifier are omitted from this public note.

| Clue | What it tells us |
| --- | --- |
| `--profile sandbox` | The CLI selected a named configuration on this machine. The name alone says nothing about the caller's permissions. |
| `--region ap-south-1` | This command selected Mumbai. The terminal prompt showed a different default Region. An identity check alone says nothing about the location of a bucket. |
| `Account` | Compare this number privately with the intended lab account. |
| `Arn` | The Amazon Resource Name identifies the caller. An ARN ending in `:root` identifies the account root user. An IAM user ARN contains `:user/`. A role session ARN contains `:assumed-role/`. |
| `UserId` | AWS's identifier for the caller. The format depends on the type of identity. |

## Why the result matters

**Authentication** establishes who made a signed request. **Authorization** decides whether that caller can perform a particular action on a particular resource under the applicable conditions.

STS stands for Security Token Service. Its `GetCallerIdentity` operation tells us which credentials AWS accepted. A successful STS check proves that the credentials worked for this request. Testing S3 permissions requires actual S3 requests made as the intended reader.

The account root user has extensive privileges. AWS recommends using a separate identity for daily work. A root session cannot directly assume an IAM role. For this exercise, operator checks establish a baseline. The developer's own restricted session must provide the evidence for closing the access ticket.

## Interview drill

**The administrator can download a report. The developer receives AccessDenied. Is the ticket fixed?**

No. First, compare the account, caller ARN, exact object key and operation used in each test. Reproduce the developer's failure with the intended identity. After a scoped correction, test both an approved read and a request outside the approved scope. Record the results and the access review date.

**Follow-up** — Why can two terminals on the same laptop return different results?

Each shell can select a different profile or credential source. Check the effective caller in each shell before comparing policies. If the caller matches, compare the resource, action and request context.

## Evidence status

The operator identity check passed. The access decision for the developer is still open.

[AWS CLI caller identity reference](https://docs.aws.amazon.com/cli/latest/reference/sts/get-caller-identity.html) · [Root user guidance](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_root-user.html) · [Switching roles from the CLI](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_switch-role-cli.html)
