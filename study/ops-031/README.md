# OPS-031 · Secrets Manager, RDS and ECS · Why did orders fail fifteen minutes after a successful password rotation?

[Course index](../../README.md) · [OPS-031 on GitHub](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/32) · [Quick revision](../../interview/operations.md#ops-031) · [Worked example](#5-rehearse-the-delayed-failure-in-python) · [Interview practice](#7-interview-practice)

## 1. The first successful order can fool you

At 10:00 UTC the security team rotates the password for Northstar's database user. Secrets Manager reports success. At 10:01 an order goes through. Everyone relaxes. At 10:15 the application starts reporting database authentication failures. No code was deployed during those fifteen minutes.

The most useful question here is **did the 10:01 order actually use a password?**

Imagine you open a database connection at 09:55. The database checks your credentials and gives you a session. Your application runs many queries on that session. When the next order arrives, it can borrow the same session from a collection of open connections called a **connection pool**. The database can execute that order without checking a new password.

In this simulated case, the session expires at 10:15 under the application's pool settings. Now the application must open a new connection and prove its identity again. The delay came from the lifetime of the old connection. Fifteen minutes is an example setting, never a universal AWS rotation delay.

We will rehearse the failure with [a small Python model](demo.py). No login, real secret, database or AWS deployment is needed.

## 2. Keep four pieces of information separate

A secret is a named item in AWS Secrets Manager. For this application it contains a database username and password alongside connection details. We will represent the credentials using labels `v1` and `v2`. They are fictional version identifiers, safe to discuss without exposing any passwords.

| Question | At 09:55 | At 10:01 |
| --- | --- | --- |
| Which version does Secrets Manager present as current? | v1 | v2 |
| Which password will the database accept for a new login? | v1 | v2 |
| Which version did the already-running application load? | v1 | v1 |
| Does the pool still have an authenticated session? | Yes | Yes |

Read the third row twice. That is where the mismatch appears. By 10:15, the last row changes to **No** for the connection being renewed. A password that was already stale becomes visible as an outage.

### What exactly rotates?

Secrets Manager keeps [versions and staging labels](https://docs.aws.amazon.com/secretsmanager/latest/userguide/whats-in-a-secret.html). A version has an ID. A staging label is a movable name that helps a consumer select a version.

- `AWSCURRENT` identifies the version normally returned when you request the secret without specifying a version.
- `AWSPENDING` identifies a candidate during rotation. It can also remain on a completed version. Check the version IDs and rotation history before declaring a failure.
- `AWSPREVIOUS` identifies the previous current version when available. It tells you about stored history. The database decides whether the old password still works.

For [Lambda-based rotation](https://docs.aws.amazon.com/secretsmanager/latest/userguide/rotate-secrets_lambda-functions.html), these four steps explain where problems can arise.

| Step | What the rotation function does | What could go wrong? |
| --- | --- | --- |
| `createSecret` | Prepare a candidate version | The function cannot write the new version. |
| `setSecret` | Apply the candidate to the intended database account | The function cannot reach the database or change that user. |
| `testSecret` | Test the candidate against the database | The password changed but testing fails, leaving a mismatch to investigate. |
| `finishSecret` | Move the current label to the tested version | Consumers still reading the earlier version need a refresh path. |

With [single-user rotation](https://docs.aws.amazon.com/secretsmanager/latest/userguide/rotation-strategy.html), we change one user's password. Existing sessions can continue. Fresh logins with the old value can fail even between changing the database and moving the label. **Alternating users** takes a different approach. Two database identities take turns being current. This can give applications time to refresh, but both identities need appropriate grants and the rotation setup requires additional privileges. A client that caches credentials indefinitely can still break later.

## 3. Find out how the application gets its credential

Northstar runs containers using Amazon Elastic Container Service (ECS). A **task definition** describes how to start the containers. A **task** is a running copy. Read this illustrative fragment as part of a container definition. The ARN is fictional.

```json
{
  "name": "orders",
  "secrets": [
    {
      "name": "DB_PASSWORD",
      "valueFrom": "arn:aws:secretsmanager:ap-south-1:111122223333:secret:northstar/orders-AbCdEf:password::"
    }
  ]
}
```

The outer `name` identifies the container. `secrets` contains references. The inner `name` creates an environment variable called `DB_PASSWORD` inside the container. `valueFrom` tells ECS where to fetch its value. The suffix `:password::` selects the JSON field named `password` and leaves the version stage and ID unspecified. The current version is selected **when the container starts**. Selecting a JSON key requires a supported agent or Fargate platform version, as described in the [ECS injection guide](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/secrets-envvar-secrets-manager.html).

Updating Secrets Manager does nothing to that running process's environment. Reading `DB_PASSWORD` again from the same process still yields the injected value. Starting a replacement task gives ECS another opportunity to retrieve the secret.

| Consumer | Who retrieves the credential? | How could it refresh? |
| --- | --- | --- |
| ECS environment injection | ECS uses the [task execution role](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task_execution_IAM_role.html). | Start replacement tasks using the intended reference. |
| Application calls the [Python SDK](https://docs.aws.amazon.com/secretsmanager/latest/userguide/retrieving-secrets-python.html) inside ECS | Application uses the task role. | Refresh its cache and update the credentials the pool uses for new connections. |
| EC2 worker reads configuration at service startup | Loader may use the instance profile's role. | Inspect the loader and service configuration. A supported reload or rolling restart may be required. |

A code change that refreshes a cache can still leave the pool using a value copied during startup. Ask the application owner to show where new connections obtain their credentials. Never ask them to print an environment dump to prove it.

## 4. Investigate safely in the console and CLI

The following optional, read-only examples assume authorized access to a fictional service in Mumbai. Use the actual names from a private incident record. In **Secrets Manager → Secrets → northstar/orders**, inspect rotation settings and version metadata. Leave the secret value hidden.

```bash
export AWS_PROFILE=sandbox AWS_REGION=ap-south-1 AWS_PAGER=""
aws secretsmanager describe-secret --secret-id northstar/orders \
  --query '{Rotation:RotationEnabled,LastRotation:LastRotatedDate,Versions:VersionIdsToStages}'
```

`VersionIdsToStages` maps each stored version ID to its labels. Record the current ID and timestamp privately. These fields tell us what Secrets Manager believes is current. They cannot tell us which version a running process cached.

Open **ECS → Clusters → northstar → Services → orders**. Check **Deployments** for the active revisions. Under **Tasks**, compare start times with the rotation and note each task definition revision. Read **Task definitions → Container → Environment variables** for its Secrets Manager references. The CLI commands below show the service's desired revision and only the secret references in that revision.

```bash
aws ecs describe-services --cluster northstar --services orders \
  --query 'services[0].deployments[].{Revision:taskDefinition,Running:runningCount,State:status}'
revision=$(aws ecs describe-services --cluster northstar --services orders \
  --query 'services[0].taskDefinition' --output text) &&
aws ecs describe-task-definition --task-definition "$revision" \
  --query 'taskDefinition.containerDefinitions[].{Container:name,References:secrets[].valueFrom}'
```

If more than one revision is running, inspect each affected revision. A revision can explicitly select an old version. Replacing a task with that same pinned definition repeats the failure. Use one affected task's ID from the console to check its actual start time and revision.

```bash
printf 'Affected task ID > '
read -r task
aws ecs describe-tasks --cluster northstar --tasks "$task" \
  --query 'tasks[0].{Started:startedAt,Revision:taskDefinition,State:lastStatus}'
```

In **RDS → Databases → Connectivity & security**, compare endpoint and port with the application's approved configuration. Have the database owner verify the intended database user and grants. Look for sanitized authentication errors in the app's CloudWatch logs. Choose your next branch from the evidence.

| Observation | Next investigation |
| --- | --- |
| Task fails before the app starts with a secret retrieval error | Check the execution role, secret ARN, network access to Secrets Manager and decrypt permissions for a customer-managed key. |
| App starts but opening a socket times out | Check DNS, endpoint, security groups and connectivity before rotating anything again. |
| Old session succeeds, old task's fresh login fails, new task's fresh login succeeds | Compare startup time, loaded version evidence and cache behavior. Stale startup credentials fit all three observations. |
| Both tasks fail a fresh login | Stop replacement. Check for a pinned version, wrong database identity or incomplete rotation. |
| Login succeeds but an insert is denied | Inspect database privileges, especially after switching users. Authentication and permission to write are separate checks. |

## 5. Rehearse the delayed failure in Python

From the repository root, try predicting the third and fourth lines before you run the script.

```bash
cd study/ops-031
python3 -B demo.py
python3 -B -m unittest -v test_demo
```

Read [demo.py](demo.py) from top to bottom.

1. `@dataclass` lets us describe an object using named fields. `Rotation.current` represents the version selected in Secrets Manager. `accepted` represents the one version the database accepts for a fresh login. Keeping them separate lets us model a failed recovery.
2. `rotate("v2")` saves the old version in `previous`, changes `accepted` and promotes `current`. The demo condenses a successful rotation into one method. It skips network calls, intermediate failures and password generation.
3. `Task.start` is a class method. `cls(...)` constructs a new task. It copies the current label once unless a version was explicitly pinned.
4. `checkout` first asks whether the task already has a session. If it does, `return "reused session"` ends the method before the credential comparison. That line explains the misleading 10:01 success.
5. `force_fresh=True` models renewal of that one pool slot. The method compares the task's injected version with the database's accepted version. It records the result in `connected`.
6. The final example moves only `current` back to the previous label. `accepted` stays on `v2`. Even a new task now fails. This is an offline demonstration of a dangerous recovery assumption.

The [tests](test_demo.py) let you check each branch independently. The model uses one slot per task and simple labels. In production, replacing the whole pool just to test authentication can turn a partial outage into a complete one.

## 6. Plan a change that you can recover from

Before the window, the security owner confirms the rotation strategy and recovery permissions. The database owner confirms the test identity, endpoint and required order operations. The application owner records the current release, refresh behavior, pool lifetime and baseline authentication failures. The release manager identifies a way to start **one replacement task** and keep the healthy tasks serving.

A practice record for this case might look like this.

| UTC | Evidence and decision |
| --- | --- |
| 09:55 | Existing release opens a fresh session and completes a synthetic order. |
| 10:00 | Security owner confirms the new current version. |
| 10:01 | Existing request succeeds on a reused session. Record it as a reuse check only. |
| 10:15 | Fresh login from the old task fails. Pause further rotation work. |
| 10:16 | One replacement task opens a new session and completes the test order path. Begin gradual replacement within capacity limits. |
| 10:31 | The replacement reconnects successfully. Check remaining tasks and background workers before closing the change. |

Use a dedicated test identity and a controlled order fixture. Verify a real new login through connection creation telemetry, then check the application's read and write path. Monitor login failures, pool timeouts, order success and unexpected duplicates through a renewal cycle. Keep only sanitized timestamps, task revisions, outcomes and owner decisions.

**If the replacement cannot log in**, pause the rollout and preserve working sessions. The database and secret owners must reconcile what the database accepts with what the application retrieves. They may repair the current version or perform a coordinated credential reset under the approved recovery procedure. A label move alone leaves the database unchanged. Resume only after a clean task establishes a fresh session and passes the business check.

## 7. Interview practice

**Why did the first order after rotation succeed?**

It reused an authenticated connection. The later request needed a new session and exposed the old password still held by the process. I would compare a reused session with a controlled fresh login.

**Would you restart all the tasks immediately?**

No. Those tasks may still have the only working sessions. I would start one replacement, verify fresh authentication and a test order, then replace the rest gradually.

**Would granting the task role access to Secrets Manager solve this?**

I would first identify the retrieval path. Startup injection uses the execution role. Application SDK calls use the task role. A running container with a stale environment value needs a refresh strategy even when permissions are correct.

**Can a successful rotation Lambda prove the customer path works?**

It can test a candidate with its own identity and network path. The application may use a different endpoint, version or pool. I would test from a real application task with its normal configuration.

**What would you change to prevent this incident?**

For startup injection, coordinate rotation with a controlled task rollout and fresh-login checks. For runtime retrieval, bound cache age, refresh credentials for new pool connections and avoid retry storms. Replaying a whole order after a login error requires care if earlier work may already have committed.

**Self-check.** The current version is v2, RDS accepts v2, and a brand-new task explicitly requests v1. Will another identical deployment help? No. Correct the version reference and verify one fresh login before expanding the rollout.
