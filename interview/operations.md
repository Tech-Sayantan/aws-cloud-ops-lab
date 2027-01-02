# Three incidents where a green signal can mislead you

These are simulated interview cases. In each one, a dashboard tells the truth about a small part of the service. The trick is to work out which part it measured.

## OPS-043

[Full study guide](../study/ops-043/README.md) · [Runnable example](../study/ops-043/demo.py)

### CPU hit 95%. Why did nobody receive an email?

A replacement EC2 instance has minute averages of 91%, 95% and 93%. The on-call alarm requires two of three minutes above 80%. It shows `INSUFFICIENT_DATA`. Someone sends a test email through SNS and it arrives.

**Start with the alarm's graph.** A metric is a series of readings. The dimension tells you whose readings they are. In CloudWatch → Alarms, compare the alarm's Region, `AWS/EC2` namespace, `CPUUtilization` metric and `InstanceId` with the dashboard. Here the alarm still points to the retired instance. The new readings never entered its calculation.

In the real [OPS-017 experiment](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/18), the instance had readings before the group graph did. The symptom looked similar. The stale ID is specific to this simulated case.

**Recovery.** Update the alarm definition with the replacement ID and automate that reference for future replacements. Match the period to the reporting frequency. Follow one controlled breach through [alarm history](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch_Alarms.html), the SNS action and receipt by a [confirmed subscriber](https://docs.aws.amazon.com/sns/latest/dg/sns-email-notifications.html). Check that normal readings bring it back to `OK`.

**Interviewer — Does a successful SNS test clear monitoring?**

“No. The direct test bypasses the alarm. I’d check whether it entered ALARM and whether its notification action succeeded before investigating the inbox.”

**What should silence mean?** A running host should report regularly. Investigate gaps separately. For a counter published only on errors, [treating missing data as healthy](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/alarms-and-missing-data.html) can make sense if a separate signal proves the publisher is alive.

## OPS-091

[Full study guide](../study/ops-091/README.md) · [Runnable example](../study/ops-091/demo.py)

### Checkout slows down while every target stays healthy

Ten minutes after a release, checkout p95 climbs from 300 ms to 3 seconds and 5% of requests fail. The load balancer still gets a quick 200 from `/ready`. RDS CPU is 24%.

A connection pool lets requests borrow an existing database connection and return it afterward. If every connection is busy, the next request waits **before the database sees its query**.

**Follow one slow request.** Suppose the application logs these fields as JSON. A [CloudWatch Logs Insights query](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/CWL_QuerySyntax.html) could show where the time went.

```text
fields @timestamp, release, poolWaitMs, queryMs, totalMs
| filter requestId = "demo-42"
| sort @timestamp asc
```

The trace shows 2,820 ms waiting for a connection and 35 ms running SQL. The release reduced the pool limit from 20 to 5. All five connections are busy. Check more traces across both releases at similar traffic. A leak or longer transactions could also keep connections busy.

**Interviewer — Would you roll back before proving the root cause?**

“Yes, if customer impact is continuing and the previous release is compatible with the current schema. I’d pause rollout, preserve evidence and restore the last known good configuration on one instance first. I’d check [RDS connection counts](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-metrics.html) against the database limit before expanding the pool.”

**Why avoid adding replicas immediately?** Each replica can open another pool. That may exhaust the database's remaining connections. At comparable traffic, verify that pool waits, p95 and errors recover. Reconcile orders by request ID because a timed-out checkout may already have committed.

## OPS-031

[Full study guide](../study/ops-031/README.md) · [Runnable example](../study/ops-031/demo.py)

### Password rotation succeeded. Why did orders fail later?

The order service runs on ECS. Its tasks receive the database password through an environment variable. After rotation, an existing task keeps serving orders. Fifteen minutes later, a pool connection expires. Its replacement fails authentication.

The database checks credentials when a session opens. A [single-user password rotation](https://docs.aws.amazon.com/secretsmanager/latest/userguide/rotation-strategy.html) can leave established sessions working. Meanwhile, [ECS injects the secret at container startup](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/secrets-envvar-secrets-manager.html). The running task still holds the older value.

**Compare two paths.** First confirm the secret reference, database user and endpoint. Check the `AWSCURRENT` version metadata and task start times without printing passwords. Then compare a request using an existing pool connection with a fresh login from one replacement task. Here the new task succeeds. That points to stale credentials in the older tasks.

**Interviewer — Would you restart the entire service?**

“I’d keep the working tasks available. I’d confirm that the new task can open a fresh connection and complete an order, then roll out replacements gradually. I’d watch authentication failures, pool timeouts and order success through a connection renewal.”

**What if the new task also fails?** Pause replacement. Check whether the task retrieved the intended version and whether the database accepts it. Ask the database and secret owners to reconcile the credential on both sides. Moving the `AWSCURRENT` label back alone may leave the password in RDS unchanged. Verify a fresh login before resuming rollout.
