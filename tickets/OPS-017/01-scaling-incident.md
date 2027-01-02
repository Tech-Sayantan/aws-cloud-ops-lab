# OPS-017 · The server is healthy. Why is my report so slow?

[Incident #18](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/18) · Northstar is fictional. These measurements came from a disposable AWS deployment in Mumbai. Trunks ran the experiment on Tan's behalf.

**The short answer** — One worker was near its limit. Allowing a second server changed nothing for users until that server actually started taking requests. At the same load, p95 fell from 1,410 ms to 476 ms after a manual scale-out.

An inventory user can open the site. Clicking **Generate report** makes them wait. A colleague says, “But the load balancer says everything is healthy.” Both observations can be true.

Try following a single request. The Application Load Balancer (ALB) accepts it on port 80. The ALB forwards it to a private EC2 instance on port 8080. From there, the path matters.

- `/ready` returns a small success message. This is the question the ALB asks every 15 seconds.
- `/inventory` returns the stock record. We saw the expected item and quantity of 12.
- `/report` does roughly 100 milliseconds of CPU work for every successful request. At most eight reports can work at once. Extra reports can receive HTTP 503.

**A healthy probe answers a smaller question than the customer asked.** We saw the probe succeed while report requests timed out. The first useful move was to measure the exact operation users were waiting for.

## Why the CPU graph looked half empty

We sent five reports together every half second. Ten reports per second, each needing 0.1 seconds of CPU, consume about one full CPU-second every second. That leaves almost no spare time for a single busy worker to catch up after a burst.

The app ran one standard CPython process on a `t3.micro`. Several threads could accept work, but the Python interpreter's global interpreter lock lets only one thread execute this Python calculation at a time. Each thread counts only the CPU time it gets. A request can spend 100 ms doing its calculation and hundreds of milliseconds waiting for its next turn. Some additional delay can occur before the handler starts and on the network.

At 06:49:32 UTC we recorded this sample on the original server.

| Observation | What I took from it |
|---|---|
| `top` showed Python at 101% | About one logical CPU was busy with the app. Small sampling differences can put the reading just above 100%. |
| EC2 reported one core with two hardware threads. CloudWatch instance CPU averaged 51.32% in the 06:49 minute. | CloudWatch averages across both vCPUs. A process using one can look like about half a machine. |
| One-minute load average 1.01, `vmstat` runnable 1, blocked 0 | There was no large OS run queue in that sample. Waiting for the interpreter or in a socket queue can still delay users. |
| `MemAvailable` 657,496 kB, idle 49%, I/O wait 0% | The sample gave little support for memory exhaustion or a disk bottleneck. A short sample cannot exclude every transient stall. |

A good alternative theory was a slow database. We inspected the report code and it makes no database or network call. Both runs used the same launch template and app code. That lets us test capacity without quietly changing the workload. We did not compare two releases, so this exercise cannot establish that a release caused the original complaint.

## What actually stopped the scale-out?

Our Terraform group began with minimum 1, desired 1 and maximum 1. That is a hard ceiling. A CPU target of 35% cannot override it. We also found a separate issue in the evidence.

1. **The server was working hard.** With detailed monitoring enabled, the original instance averaged 50.59%, 51.00% and 51.32% CPU across the three minutes starting at 06:47 UTC.
2. **The alarm was looking at a different graph.** The target tracking policy watched `AWS/EC2` → `CPUUtilization`, statistic `Average`, with the dimension `AutoScalingGroupName=ops017-inventory`. Its high alarm evaluated three 60-second periods against 35%. Our query by `InstanceId` returned the values above. The group query returned no points during the decision window. The alarm said `INSUFFICIENT_DATA`. Missing points do not mean 0% CPU.
3. **We let the group grow.** At 06:52 UTC a reviewed Terraform plan changed only `max_size` from 1 to 2. Desired remained 1, the alarm still lacked data and Activity had no second launch. Removing the ceiling gave the policy room to act. It didn't ask for another server during that interval.
4. **We requested two explicitly.** At 06:53:07 we set desired capacity to 2. Activity recorded a user request. The second instance went from `Pending` to `InService` while its ALB target was still registering. We waited for both targets to pass the check and looked for two distinct worker IDs in successful reports.

That last step matters in an interview. **We demonstrated a manual capacity recovery.** The evidence does not show an automatic scale-out, a rejected launch, or exactly why the group metric was missing then. A responsible follow-up would compare timestamps and dimensions again after data arrives, check the alarm history and run a separate policy test before relying on unattended scaling. An alarm state forced by hand would bypass the very signal we need to test.

For a supervised manual recovery, the console equivalent is **Auto Scaling Groups → Details → Edit**. Confirm maximum capacity first. Change desired capacity only after checking cost, quotas and the downstream service. This is the equivalent of the manual decision in the lab.

```bash
# Changes a live group and can incur charges. Requires a reviewed maximum of 2.
aws autoscaling set-desired-capacity --auto-scaling-group-name ops017-inventory \
  --desired-capacity 2 --profile sandbox --region ap-south-1
```

## Did customers actually get faster reports?

We kept the same load generator, endpoint and code. Each row covers one full UTC minute on 2 January 2027, with exactly 600 attempted reports, five arriving together every half second. Each request had a three-second client timeout. Each row shows one comparison window from the longer run.

| UTC minute | Desired / max | Healthy workers serving reports | HTTP 200 | Timeouts | Median | p95 |
|---|---|---:|---:|---:|---:|---:|
| 06:49 | 1 / 1 | 1 | 597 | 3 | 815 ms | 1,410 ms |
| 06:52, ceiling raised at the start of the minute | 1 / 2 | 1 | 598 | 2 | 879 ms | 1,531 ms |
| 06:54, second worker serving | 2 / 2 | 2 | 600 | 0 | 340 ms | 476 ms |

Imagine sorting the successful requests from fastest to slowest. **p95** is the time by which at least 95% finished. With 600 successes that is the 570th fastest result. Timeouts are listed separately because computing latency only from successful responses can hide failures.

The p95 of successful requests fell by about **66%** compared with the first row. The last minute split 301 and 299 successful reports across the two workers. Median CPU work per report stayed at 100 ms. The calculation stayed the same and users spent less time waiting for a turn.

CloudWatch measured 29.06% and 22.30% CPU on the individual instances in that last minute. Group readings eventually appeared for 06:53 and 06:54. The high alarm subsequently showed `OK`. Nothing in Activity attributed the extra instance to that alarm.

The test was bounded and synthetic. It included bursts, occasional 503 responses outside the comparison windows and a client concurrency cap. We verified all 600 attempts in each selected window. These samples support a capacity decision for this workload. They cannot predict a production service level.

## Where would you look if the second server never appeared?

Imagine the on-call handover says “one target is serving traffic and the queue is growing.” You still need to know how many servers AWS was asked to run. Start on **EC2 → Auto Scaling Groups → ops017-inventory**. Read **Details**, **Activity** and **Instance management**. Then open **EC2 → Target Groups → ops017-inventory → Targets**.

| Desired | InService | Healthy targets | Where I would look first |
|---:|---:|---:|---|
| 1 | 1 | 1 | Did the alarm fire? Is the maximum already 1? A launch failure is a weak explanation if nobody asked for a second machine. |
| 2 | 1 | 1 | The group wants two. Read Activity. A launch might be pending or failing. Check the exact error before changing a quota, subnet or launch template. |
| 2 | 2 | 1 | EC2 capacity arrived. Check target registration, health reason, enabled zones, app startup, port 8080, security groups and the response to `/ready`. |
| 2 | 2 | 2 | Try the slow request again. Check whether both workers serve it and whether latency and errors improve. A shared database can still delay both. |

Take the readings together and repeat after startup. We actually saw one instance marked `InService` while its ALB target was still `initial`. A few seconds later the target was healthy. A snapshot taken during startup can look like an incident.

### How to get the same clues from the CLI

These are read-only commands for a **running** copy of the lab in Mumbai. The original group has been removed. The group lookup returns an empty list after teardown. Run the remaining commands only while the group exists.

```bash
export AWS_PROFILE=sandbox AWS_REGION=ap-south-1 AWS_PAGER=""
group=ops017-inventory

aws autoscaling describe-auto-scaling-groups \
  --auto-scaling-group-names "$group" \
  --query 'AutoScalingGroups[].{Min:MinSize,Desired:DesiredCapacity,Max:MaxSize,States:Instances[].LifecycleState,Warmup:DefaultInstanceWarmup,Grace:HealthCheckGracePeriod}' \
  --output json

aws autoscaling describe-scaling-activities \
  --auto-scaling-group-name "$group" --max-items 5 \
  --query 'Activities[].{When:StartTime,Result:StatusCode,Why:Cause,Error:StatusMessage}'

tg=$(aws elbv2 describe-target-groups --names "$group" \
  --query 'TargetGroups[0].TargetGroupArn' --output text)
aws elbv2 describe-target-health --target-group-arn "$tg" \
  --query 'TargetHealthDescriptions[].{Target:Target.Id,State:TargetHealth.State,Reason:TargetHealth.Reason}'
```

The first command shows intent and lifecycle. The second tells you who requested the change and why it succeeded or failed. The last command asks the load balancer which targets passed its checks. You need all three to locate a missing server.

On **EC2 → Auto Scaling Groups → Automatic scaling**, read the target metric and value. In **CloudWatch → Alarms**, open the generated high alarm. Check its dimension, statistic, period, recent datapoints and history. A red alarm records a condition. The activity history tells you whether capacity actually changed.

```bash
aws autoscaling describe-policies --auto-scaling-group-name "$group" \
  --query 'ScalingPolicies[].{Enabled:Enabled,Target:TargetTrackingConfiguration,Alarms:Alarms[].AlarmName}'

aws cloudwatch describe-alarms --alarm-name-prefix "TargetTracking-${group}-" \
  --query 'MetricAlarms[].{State:StateValue,Metric:MetricName,Scope:Dimensions,Stat:Statistic,Period:Period,Periods:EvaluationPeriods,Threshold:Threshold,Reason:StateReason}'
```

For Linux evidence, open **EC2 → Instances → Actions → Monitor and troubleshoot → Get system log**. The lab prints selected `OPS017` samples to the console because the private instance has no management access. The log can lag. The matching CLI read on this Nitro instance is below.

```bash
instance=$(aws autoscaling describe-auto-scaling-groups \
  --auto-scaling-group-names "$group" \
  --query 'AutoScalingGroups[0].Instances[0].InstanceId' --output text)
aws ec2 get-console-output --instance-id "$instance" --latest \
  --query Output --output text | grep OPS017
```

With two instances, repeat for each instance ID. Look at the timestamps before comparing a new server with one that has been busy for several minutes.

## Interview practice

Try saying your answer out loud before you read mine.

**1. A customer says “reports take forever.” Would you switch to a larger instance?**

First I would put numbers on “forever.” Which request is slow, how many arrive per second, how many fail and what changed? I would compare latency with process CPU, waits, memory and deployment timing. Here each report needs a fixed amount of CPU and different workers can serve independent requests. Adding another worker makes sense. Buying more vCPUs for one process might leave that same process busy on just one. A larger machine can help with memory pressure or a different workload. Measure again either way.

**2. If one instance dies, does Auto Scaling always bring it back?**

The group tries to restore desired capacity. Replacement can fail if the instance type is unavailable, the subnet runs out of IPs or a launch configuration is invalid. If the *process* dies while EC2 is healthy, the result depends on the health checks. In this lab systemd tries to restart the process. The group also uses ELB health checks. A sustained unhealthy target can lead to replacement after the grace period. An application can still be slow enough to upset customers while passing a cheap probe.

**3. Desired is two, yet I only have one usable server. Is it a quota problem?**

Possibly. I would first read the newest scaling activity. If it says the launch hit a regional vCPU quota, I would confirm the quota for that instance family. A subnet IP shortage needs a different fix. If the launch succeeded, I would move to registration and target health. Asking for more quota cannot fix an application listening on the wrong port.

**4. Why did we have a 90-second warmup and a 180-second grace period?**

They answer different questions. Warmup tells the scaling policy how long to give a new instance before relying on its contribution to aggregated scaling metrics. It also affects further scaling decisions, especially scale-in. Grace gives a newly InService instance time to start before Auto Scaling acts on failed health checks. The ALB runs its own checks throughout. A target can pass them and serve requests before either timer expires. These values belong to the lab. In production I would measure startup and readiness over many launches.

**5. What if the real bottleneck is a database?**

A new app server opens more connections to the same database. If requests are waiting for locks or an exhausted connection pool, extra servers may make things worse. I would compare request traces with pool wait time, connection count, slow queries and database waits. This report handler had no database call, so that explanation was easy to exclude here. A real service needs evidence.

**6. Why did Terraform start at one and then ignore changes to desired capacity?**

Terraform supplied the starting value. While the service was running, the scaling policy could adjust the live count. With `ignore_changes = [desired_capacity]`, an unrelated Terraform apply would leave that runtime decision alone. Terraform still manages the permitted minimum and maximum. Ignoring every field would also hide configuration mistakes such as an accidental ceiling of one.

**7. Does adding a second server make this highly available?**

Both application instances used the same Availability Zone. That can improve throughput and tolerate a single process failure while the other server has headroom. A zone failure could take out both. A production availability plan would distribute app capacity across zones and test what happens if one disappears. Even two ALB subnets cannot do that for the application.

### A 30-second answer to rehearse

> I compared the slow report with the health check. The app was spending about 100 ms of CPU on each report and one worker was close to its limit. I checked desired capacity, the maximum, the scaling activity and the target list. The group was capped at one and the alarm had insufficient group data. I raised the limit and then explicitly requested a second instance. With the same 600 requests a minute, p95 fell from 1.41 seconds to 476 milliseconds. I verified both workers served traffic. I would still test the automatic trigger separately.

The common trap is to say “CPU was high, so Auto Scaling added a server.” Read the cause in Activity before making that claim. If you observed the lab through a mentor's run, describe it that way.

## How we left the sandbox

We stopped the generator, manually returned desired capacity to one and restored the maximum to one in Terraform. We waited for a successful scale-in activity, a single InService instance and one healthy target. The experiment did not measure automatic scale-in.

We reviewed an isolated destroy plan with 22 deletions. The short 15-second target draining interval suited these small lab requests. In production I would size draining around real in-flight requests and keep enough capacity for the remaining traffic.

Terraform reported 22 destroyed and an empty state. We separately checked AWS. Both instance IDs showed terminated. The two root volumes, snapshots for those volumes, launch template, scaling group, scaling policy, both target tracking alarms, ALB, target group and lab VPC were absent. The first check still saw network interfaces. A second check confirmed that the interfaces, subnets, security groups, route tables and internet gateway were gone. No lab Elastic IP remained. The shared OPS-024 key belongs to a separate exercise and was left alone.

### Sources for the parts that generalize

- [AWS scaling limits](https://docs.aws.amazon.com/autoscaling/ec2/userguide/asg-capacity-limits.html) and [target tracking](https://docs.aws.amazon.com/autoscaling/ec2/userguide/as-scaling-target-tracking.html) explain why a CPU target and an upper limit can coexist.
- [AWS scaling activities](https://docs.aws.amazon.com/autoscaling/ec2/userguide/as-verify-scaling-activity.html), [instance warmup](https://docs.aws.amazon.com/autoscaling/ec2/userguide/ec2-auto-scaling-default-instance-warmup.html) and [health check grace](https://docs.aws.amazon.com/autoscaling/ec2/userguide/health-check-grace-period.html) explain the startup timeline.
- [Python threading](https://docs.python.org/3/library/threading.html) and [Linux vmstat](https://man7.org/linux/man-pages/man8/vmstat.8.html) explain the process and system readings.
- [Terraform lifecycle](https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle) explains how to share control of an attribute with an external system.
