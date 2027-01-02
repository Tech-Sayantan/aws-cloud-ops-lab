# OPS-043 · CloudWatch and SNS · CPU reached 95%. Why did nobody get an email?

[Course index](../../README.md) · [OPS-043 on GitHub](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/44) · [Quick revision](../../interview/operations.md#ops-043) · [Worked example](#5-practise-the-diagnosis-in-python) · [Interview practice](#7-interview-practice)

## 1. Start with what the engineer actually saw

Imagine you have just taken over the on-call shift at Northstar. A teammate shares a dashboard showing EC2 CPU at **91%, 95%, 93%** in three consecutive minutes. The alarm should notify the team when CPU exceeds 80% in two of three minutes. The inbox is empty. A teammate publishes a test message directly to Amazon Simple Notification Service (SNS). The email arrives.

Before changing anything, open the alarm itself. Its state is `INSUFFICIENT_DATA`. That detail changes the first question you should ask. **Which three numbers did the alarm actually receive?**

This is a simulated incident. You can solve it offline with [demo.py](demo.py) and [test_demo.py](test_demo.py). The console and CLI sections show how you would collect evidence if this happened at work. There is no AWS deployment or email test required.

## 2. Follow the signal from the host to the inbox

An EC2 instance reports measurements. CloudWatch keeps a history for each metric. An alarm reads one or more of those histories and decides whether to change state. When this alarm enters `ALARM`, CloudWatch tries to send a message to an SNS topic. Think of a topic as a named distribution channel. Each subscription tells SNS where to deliver a copy.

```text
EC2 → CPU readings → CloudWatch alarm → SNS topic → email subscription → inbox
                                           ↑
                            direct SNS test starts here
```

That successful email tested the right-hand side for one sender and recipient. CloudWatch still has to detect the breach, choose the correct topic and have permission to publish. Your teammate's identity and the CloudWatch service can have different permissions.

How can two people open CloudWatch, both select CPU, and see different graphs? In a given account and Region, these fields identify a [CloudWatch metric](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/cloudwatch_concepts.html).

| Field | Example | Question it answers |
| --- | --- | --- |
| Namespace | `AWS/EC2` | Which service reported it? |
| Metric name | `CPUUtilization` | What was measured? |
| Complete set of dimensions | `InstanceId = replacement` | Whose readings are these? |

The words `retired` and `replacement` stand in for two different EC2 IDs. Giving the new machine the old machine's Name tag does nothing to its instance ID. The dashboard team updated their graph after a replacement. The alarm still followed the retired ID. Enough time passed for all of that host's earlier readings to fall outside the evaluation range.

In [OPS-017](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/18), readings for an individual instance appeared before readings for the group. A similar empty graph can have a different explanation. Verify the dimensions in front of you before carrying over a diagnosis from another ticket.

## 3. Work through the alarm by hand

A **period** is the length of one bucket of time. A **statistic** turns the measurements in that bucket into a single number. A one-minute Average asks how busy the CPU was on average during that minute. A graph showing a five-minute Maximum can look frightening even when one-minute averages stay comfortably low.

Our alarm evaluates three one-minute averages. It needs at least two above 80. The comparison is strictly greater than, so exactly 80 does not count. Cover the last column and try each row.

| Oldest to newest, in percent | Breaches | Result |
| --- | --- | --- |
| 91, 95, 93 | 3 | `ALARM` |
| 91, 34, 93 | 2 | `ALARM` even with a quiet minute in between |
| 80, 95, 78 | 1 | `OK` |
| 2, 1, 0 | 0 | `OK` with evidence the host reported |
| No readings anywhere in the evaluation range | Unknown | `INSUFFICIENT_DATA` under our missing-data policy |

The [M out of N rule](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/alarm-evaluation.html) lets one short burst pass. Why pick 80? Suppose normal batch work peaks near 65%, one-minute spikes are harmless, and at sustained 85% the request queue starts growing. A warning at 80% for two minutes gives the operator some room. Those are example workload observations. Before adopting this setting, the service owner should compare historical CPU with queue length, customer latency and past incidents.

Also check how often EC2 reports. [EC2 basic monitoring](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-cloudwatch.html) normally sends these measurements every five minutes. Detailed monitoring gives one-minute readings and can cost extra. Specifying a 60-second period in an alarm cannot make EC2 publish more often. For a five-minute source, three five-minute periods cover fifteen minutes. Ask whether that delay is acceptable.

**What happens if the middle minute is absent?** CloudWatch can retrieve earlier real readings beyond the last three periods. If enough real data exists, it uses those readings. The [missing-data setting](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/alarms-and-missing-data.html) applies when it still needs values.

- `missing` allows the alarm to show insufficient data when the whole range is empty.
- `notBreaching` treats needed missing points as healthy. This can suit an error counter that only emits when something goes wrong, provided you monitor the publisher separately.
- `breaching` counts needed missing points as bad. Consider it for a heartbeat that must arrive on schedule.
- `ignore` retains the current state when there is insufficient evidence to evaluate normally. A stale green state can hide a reporting failure.

For a running host, a quiet interval should still produce low readings. Investigate silence separately. For a host intentionally stopped overnight, agree when reporting is expected before waking anyone.

## 4. Find the first broken link in AWS

These optional read-only examples assume the same account, Mumbai Region and a fictional alarm named `northstar-inventory-cpu`. Use an authorized profile and the actual alarm name from the incident. Keep identifiers and subscription details out of public tickets.

In **CloudWatch → Alarms → All alarms**, select the alarm. Compare **Details** with the dashboard widget's **Graphed metrics** and the ID under **EC2 → Instances**. Use the same UTC interval. Check **Monitoring** on the instance to confirm cadence.

```bash
export AWS_PROFILE=sandbox AWS_REGION=ap-south-1 AWS_PAGER=""
alarm=northstar-inventory-cpu
aws cloudwatch describe-alarms --alarm-names "$alarm" \
  --query 'MetricAlarms[0].{State:StateValue,Why:StateReason,Namespace:Namespace,Metric:MetricName,Who:Dimensions,Statistic:Statistic,Seconds:Period,M:DatapointsToAlarm,N:EvaluationPeriods,Threshold:Threshold,Compare:ComparisonOperator,Gaps:TreatMissingData,Enabled:ActionsEnabled,Topics:AlarmActions}'
```

`MetricAlarms[0]` selects the first matching metric alarm. The names on the left make the output easier to read. If the whole result is `null`, check your account, Region and name. A metric math alarm may instead carry its inputs under `Metrics`. Here we expect one simple metric. Copy its instance ID into the next prompt and then compare it with the dashboard ID.

```bash
printf 'Instance ID from the alarm > '
read -r instance
aws ec2 describe-instances --instance-ids "$instance" \
  --query 'Reservations[].Instances[].[InstanceId,State.Name,Monitoring.State]'
aws cloudwatch describe-alarm-history --alarm-name "$alarm" \
  --max-items 20 --query 'AlarmHistoryItems[].[Timestamp,HistoryItemType,HistorySummary]' \
  --output table
```

An old terminated ID may no longer resolve. Verify it against deployment history. The second command matches the alarm's **History** tab. Look for a state update near the incident and then an action entry. Select the incident interval in the console if twenty entries are too few.

| Evidence | Next move |
| --- | --- |
| No usable points | Recheck the instance ID, Region, period and publishing cadence. |
| Valid readings, state stayed `OK` | Recalculate the statistic and breach count for those periods. |
| Already in `ALARM` before the spike | Find the earlier state transition. Ordinary SNS alarm actions fire on transitions. |
| Entered `ALARM` with no successful action | Check enabled actions, the destination under **In alarm**, and any failure reason in History. Inspect topic policy and encryption permissions if indicated. |
| Publish succeeded but nobody received it | Follow that exact topic to its subscribers. |

In **SNS → Topics → Subscriptions**, check the intended address privately and whether the subscriber [confirmed the subscription](https://docs.aws.amazon.com/sns/latest/dg/sns-email-notifications.html). This CLI view deliberately omits addresses.

```bash
printf 'SNS topic ARN from the alarm action > '
read -r topic
aws sns list-subscriptions-by-topic --topic-arn "$topic" \
  --query 'Subscriptions[].[Protocol,SubscriptionArn]' --output table
```

A pending confirmation, delivery filter or mail quarantine can explain a later failure. None explains the retired instance's empty metric.

## 5. Practise the diagnosis in Python

From the repository root, run the following locally.

```bash
cd study/ops-043
python3 -B demo.py
python3 -B -m unittest -v test_demo
```

Read [the short program](demo.py) in this order.

1. `@dataclass(frozen=True)` groups the alarm's settings together and prevents accidental edits. `Alarm("replacement")` uses the default threshold of 80 and required count of two.
2. `evaluate` checks the window length. `None` means no measurement. Zero is a real measurement. `all` checks whether every point is missing. `any` then catches a partial gap. `CHECK_HISTORY` is our teaching reminder to inspect a wider range, never an AWS alarm state.
3. `sum(p > alarm.threshold for p in points)` compares each point with 80. Python counts each true comparison as one. The return line asks if that count reached two.
4. `inspect` looks up readings **by instance ID**. `readings.get` supplies three empty slots when the ID is absent. This one line reproduces our failure even though the replacement has excellent telemetry.
5. The remaining conditions follow the delivery chain. `previous` distinguishes a new breach from an ongoing one. `enabled`, `action` and `receipt` are separate pieces of evidence you supply. The script never contacts SNS.

Compare `Stale alarm` with `Wrong delivery`. Both leave you with an empty inbox. Only the second reaches `ALARM`. The `Cooling` example returns to `OK`. The model covers one SNS action and three readings. AWS handles wider evaluation ranges and other action types, including [repeated Auto Scaling actions](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch_Alarms.html).

## 6. Correct the alarm and prove recovery

For a single Terraform-managed instance with detailed monitoring, this is the relevant configuration. It assumes the existing instance and SNS resources shown by name. Read it as a review example.

```hcl
resource "aws_cloudwatch_metric_alarm" "inventory_cpu" {
  alarm_name          = "northstar-inventory-cpu"
  namespace           = "AWS/EC2"
  metric_name         = "CPUUtilization"
  dimensions          = { InstanceId = aws_instance.inventory.id }
  statistic           = "Average"
  period              = 60
  evaluation_periods  = 3
  datapoints_to_alarm = 2
  comparison_operator = "GreaterThanThreshold"
  threshold           = 80
  treat_missing_data  = "missing"
  alarm_actions       = [aws_sns_topic.on_call.arn]
}
```

The resource reference lets Terraform update the ID when it manages a replacement. Review the plan for the exact ID and topic. A fleet that replaces its own instances needs a deliberate fleet or per-host strategy. A fleet average can conceal one overloaded host.

Have the monitoring owner preserve the previous definition and validate a parallel alarm against a test recipient. A sample verification record might read as follows. These times illustrate the evidence to collect.

| UTC | Evidence to capture |
| --- | --- |
| 10:00–10:02 | Low but present samples, state `OK` |
| 10:03–10:05 | Controlled test averages 91, 95, 93 on the intended ID |
| 10:05 | History records entry into `ALARM` and a successful SNS action |
| 10:06 | Test recipient confirms the same alarm name, Region and transition time |
| 10:07–10:09 | Low readings return and History records `OK` |

Record actual timestamps independently because delivery and evaluation can lag. If the new alarm is noisy or points at the wrong topic, keep existing coverage, withdraw the test action and restore the last verified routing. A retired ID cannot provide fallback coverage. Assign a temporary manual watch until the corrected alarm passes.

## 7. Interview practice

**A direct SNS test arrived. What does that prove?**

That sender could publish and that subscriber received a message. I would match the alarm's own transition, action result and destination before claiming alerting works.

**Why did 95% fail to trigger an 80% alarm?**

I would ask whether 95 was a maximum or a minute average, and whether both graphs refer to the same host. A single high minute also fails a two-of-three rule. In this case the ID mismatch explains the missing evidence.

**Would you make all missing data count as healthy?**

I would ask what the publisher promises. Silence from a sparse error counter may be normal. Silence from a running host could indicate lost visibility. I would monitor reporting health independently.

**Can I lower the threshold to repair this alarm?**

A lower threshold changes how existing numbers are evaluated. It cannot recover missing readings. First restore the correct input, then tune against service impact.

**Why did the team receive only one email during a twenty-minute breach?**

An SNS alarm action normally runs when the state changes. I would check the start of the breach and use the on-call system's escalation policy if unacknowledged incidents need reminders.

**Self-check.** A replacement reports 81, 80 and 82. The correct alarm was already in `ALARM`. Predict the state and the number of new SNS actions. Two points exceed 80, so it stays in `ALARM` and there is no new transition to notify.
