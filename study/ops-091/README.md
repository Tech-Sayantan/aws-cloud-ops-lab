# OPS-091 · ALB, CloudWatch and RDS · Why does checkout take three seconds when every server is healthy?

[Course index](../../README.md) · [OPS-091 on GitHub](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/93) · [Quick revision](../../interview/operations.md#ops-091) · [Worked example](#4-reproduce-the-reasoning-without-touching-production) · [Interview practice](#6-interview-practice)

## 1. Decide what you need to tell support

At 10:00 UTC Northstar starts deploying release `r42`. At 10:10 support reports that people are clicking **Place order** twice. Checkout p95 has climbed from 300 milliseconds to 3 seconds and 5% of attempts fail. Traffic is rising. The Application Load Balancer (ALB) shows every target healthy. Amazon RDS shows database CPU at 24%.

You have two immediate responsibilities. Limit the number of customers affected and find out whether someone who saw a timeout already has an order. If you tell everyone to click again, you might create duplicate orders.

Here is a first update you could send during this **simulated incident**.

> 10:10 UTC. Checkout is slow and 30 of the last 600 attempts returned errors. Some timed-out orders may have completed. Please check order status before advising a retry. The release manager has paused rollout. I am comparing the two versions with the application owner. Next update by 10:20 UTC.

We will use [a local Python case](demo.py) with fictional request and order data. The AWS examples explain how to investigate an existing service. No infrastructure, live transactions or load tests are required.

## 2. Walk one checkout through the system

A load balancer chooses an application server that passed its [health check](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html). Here that check calls `/ready`. The server responds quickly because that path only checks whether the application is ready to accept requests. Checkout has more work to do.

```text
GET  /ready     → process replies 200 in 8 ms
POST /checkout  → validate cart → borrow a connection → run SQL → commit → respond
                                      ↑
                               a queue can form
```

Opening a new database connection for every request costs time. The application maintains a **pool**, a collection of connections it can lend to requests. A request borrows one, performs its work and returns it. If five connections are allowed and five are already in use, request six has to wait. The database might have plenty of capacity because request six has yet to send it any SQL.

Follow one slow successful request, `demo-42`. These durations describe separate parts of the same request.

| What the application measured | Time |
| --- | ---: |
| Waiting to borrow a connection | 2,820 ms |
| Executing the measured SQL | 35 ms |
| Everything else in this request | 145 ms |
| Total | 3,000 ms |

The wait accounts for 94% of this request. Even making that SQL instantaneous saves at most 35 ms here. That is a useful reason to investigate the pool first. We still need to learn **why the five existing borrowers held their connections**. They might be running slow transactions, waiting on locks or failing to return connections on an error path.

A second trap is the word **p95**. Sort the durations from fastest to slowest. In our example with 570 successes, take position 542, rounding 95% of 570 up. That successful request took 3 seconds. The 30 failures are tracked separately. If you silently include failed attempts that time out at four seconds, you change the population. Always say which requests your percentile describes. You also cannot add the p95 of each stage to reconstruct the total p95 because each stage's slowest requests may be different.

## 3. Gather evidence on one timeline

Put every graph on UTC and choose identical one-minute periods. Mark the deployment time, traffic level and release version. A quiet morning compared with a busy lunch hour makes a weak argument about a release. Our exercise uses matched windows of 600 checkout attempts.

Open **EC2 → Target Groups → Health checks** and read the path, port and success codes. Under **Targets**, confirm which registrations are healthy. In **CloudWatch → Metrics → AWS/ApplicationELB**, compare the values below for the same load balancer and target group wherever available.

| Metric | What to learn |
| --- | --- |
| `RequestCount` using Sum | Did traffic change? This may include other routes. Check application logs for checkout counts. |
| `TargetResponseTime` using p95 | Did targets take longer to start sending response headers? ALB reports this in seconds. |
| `HTTPCode_ELB_5XX_Count` and `HTTPCode_Target_5XX_Count` using Sum | Did the ALB produce the failure or did a target return it? Check access logs for the individual attempt. |

The [ALB metric definitions](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-cloudwatch-metrics.html) explain the timing boundary. A browser measures additional time, including network and response download. A client-observed 504 by itself leaves the source uncertain.

In **RDS → Databases → Monitoring**, compare `DatabaseConnections`, `CPUUtilization`, `ReadLatency` and `WriteLatency`. The last two measure storage I/O latency. The application's query timer also includes work such as waiting for locks. A count of [database connections](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-metrics.html) covers clients beyond this one pool. Ask the database administrator (DBA) for connection limits, active sessions, long transactions and wait events.

If an application dashboard already exists in Grafana, compare busy connections, configured maximum, waiting requests and acquisition timeouts by release. A falling database connection count together with a growing application queue is entirely possible when each process is allowed fewer connections.

### Find a slow request and then check the wider pattern

Select the application log group in **CloudWatch → Logs Insights**. Limit the time to the incident. These examples assume sanitized JSON events with one completed request per line and the fields used by our demo. A log entry for a successful checkout can look like this.

```json
{"requestId":"demo-42","route":"/checkout","release":"r42","status":200,"totalMs":3000,"poolWaitMs":2820,"queryMs":35}
```

Run these [Logs Insights queries](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/CWL_QuerySyntax-Stats.html) separately if you have an existing authorized environment. Querying logs can incur charges. Use a small time range and avoid displaying customer data.

```text
fields @timestamp, release, status, poolWaitMs, queryMs, totalMs
| filter requestId = "demo-42" and release = "r42"
| sort @timestamp asc
```

```text
filter route = "/checkout" and status >= 200 and status < 300
| stats count(*) as successes, pct(totalMs, 95) as p95Ms,
        pct(poolWaitMs, 95) as poolP95Ms, pct(queryMs, 95) as sqlP95Ms
  by release, bin(1m)
```

```text
filter route = "/checkout"
| stats count(*) as attempts by release, status, bin(1m)
```

`fields` chooses what to display. `filter` selects matching records. `stats` summarizes them. `bin(1m)` groups events into minute buckets. The third query puts failures back into view. If the ALB timed out before the app finished, its access log and the application's final status can disagree. Reconcile both with a shared trace identifier. Avoid counting multiple logs from the same attempt as multiple customers.

The [CLI equivalent](https://docs.aws.amazon.com/cli/latest/reference/logs/start-query.html) below uses the first query. It looks at the last fifteen minutes, so adjust the time range for a historical incident. The sample names are fictional. The console time picker corresponds to Unix seconds in this command.

```bash
export AWS_PROFILE=sandbox AWS_REGION=ap-south-1 AWS_PAGER=""
end=$(date +%s)
start=$((end - 900))
query='fields @timestamp, release, status, poolWaitMs, queryMs, totalMs
| filter requestId = "demo-42" and release = "r42"
| sort @timestamp asc'
qid=$(aws logs start-query --log-group-name /northstar/checkout \
  --start-time "$start" --end-time "$end" --query-string "$query" \
  --query queryId --output text) &&
aws logs get-query-results --query-id "$qid" --query '{State:status,Rows:results}'
```

`start-query` returns a job ID. If the result says `Running` or `Scheduled`, repeat only the final `get-query-results` command with that ID until it says `Complete`. Early results can be partial.

## 4. Reproduce the reasoning without touching production

From the repository root, run the local example and its [tests](test_demo.py).

```bash
cd study/ops-091
python3 -B demo.py
python3 -B -m unittest -v test_demo
```

Here is what [the program](demo.py) computes. The table uses successful requests for both percentiles.

| Window | Release | Attempts | Errors | p95 | Pool p95 | Unique committed IDs |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Before | r41 | 600 | 0 | 300 ms | 120 ms | 600 |
| Incident | r42 | 600 | 30 | 3,000 ms | 2,820 ms | 576 |
| Recovery | r41 | 600 | 0 | 320 ms | 140 ms | 600 |

Walk through the code with the incident row in mind.

1. `p95` sorts the list. `ceil` rounds up to the desired rank and `- 1` converts it into a Python list position. An empty set returns `None` because we cannot estimate latency without observations.
2. `window` builds a minute of sample attempts. `range(600)` generates 0 to 599. `i >= 570` selects the final thirty for failure during the incident. `i % 10 == 2` gives every tenth request a longer duration, including request 42.
3. `rows.append` records the customer outcome and available timing information. Failed attempts have unknown internal timings. Subtracting 180 from the successful total **creates synthetic values**. A real service measures acquisition time around the pool call.
4. `orders.append` represents a separate order ledger. Attempts 570 through 575 committed even though the caller saw an error. IDs are unique within each window. In a real system you would use a durable business key to connect retries across windows.
5. `summarize` separates successes, counts ledger entries with `Counter`, and compares sets of IDs. The intersection `&` finds attempts with an order. The difference `-` finds the 24 without a recorded commit. Counts above one flag duplicate IDs.

These data explain why support should avoid blind retries. They do not prove the actual cause of a timeout. For a real checkout, reconcile payment authorization, order creation and fulfillment separately. An **idempotency key** is a stable identifier reused across attempts at the same purchase so the service can return an existing result safely.

## 5. Make the release decision

The configuration diff shows that the maximum pool size per process dropped from 20 to 5. The affected processes show all five busy. Many successful requests spend most of their time waiting to borrow one. The measured SQL itself is quick on those traces. A slow SQL statement on `demo-42` cannot explain its three seconds. A leak on other requests is still possible.

For this exercise the team pauses rollout at 2% errors or a successful checkout p95 above one second for a full minute. The incident exceeds both thresholds. Before reverting, ask the owner whether `r41` can read and write the current database schema. Ask the DBA how many connections are safe during deployment overlap. Ten processes with pools of twenty could request 200 connections, plus jobs, administration and any old processes still serving traffic.

If compatible and within budget, restore the known-good configuration on one process first. Send a small controlled share of traffic to it. Compare it with `r42` at similar requests per process. Stop expansion if connection headroom shrinks, errors rise or order reconciliation fails. If the old binary cannot use a new schema, choose a compatible configuration fix or limit incoming work while the owners prepare a safe release.

**Practice incident review.** At 10:00 the new limit shipped. At 10:10 customer impact triggered a rollout pause. At 10:13 a small rollback group showed shorter waits. At 10:18 the matched recovery window met the example target of p95 below 500 ms and errors below 1%, with no missing or duplicated orders in that window. Continue observing through peak traffic. The application owner will add a release test that measures pool waits and completed orders under representative concurrency. Preserve sanitized evidence under the team's retention policy. This exercise creates no AWS resources or logs to remove.

> 10:20 UTC. We restored the previous configuration. The latest 600 checkout attempts all succeeded and p95 is 320 ms. Six earlier timed-out attempts had committed orders. Support and the payments owner are reconciling the affected attempts. Next update by 10:35 UTC.

## 6. Interview practice

**Would you roll back without proving the exact root cause?**

Yes, given continuing impact, a credible release link and a reversible, compatible rollback. I would keep the evidence, test one process, then decide whether to expand. Root cause analysis can continue after recovery.

**Why can the database look idle during an outage?**

Requests can queue inside the application before sending SQL. I would measure acquisition time and inspect what current borrowers are doing. CPU alone also misses waits for locks and I/O.

**Would adding replicas solve this?**

It might spread application demand, but each replica can open another pool. I would calculate the connection budget including overlap and other consumers before scaling.

**How would you distinguish a small pool from a leak?**

After traffic falls, a healthy pool should return borrowed slots. I would check outstanding loans, hold durations and error paths. Persistent borrowed connections after work ends suggest a leak worth tracing.

**Why keep a cheap readiness check?**

It indicates whether the instance can serve its intended traffic under a defined check. Making every health check perform an expensive checkout could increase load during an outage. I would monitor the business path separately with a controlled synthetic transaction.

**Self-check.** Thirty attempts returned errors and 576 orders committed out of 600 attempts. If all 570 successes committed exactly once, how many errors concealed a completed order? Six. That is the number to reconcile before promising anyone a retry.
