# OPS-047 · The alarm went green. Did the report run?

[Ticket 48](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/48) · [EBS decisions](01-ebs-cost-review.md) · [Manual delivery](02-lambda-sns.md)

The operations team wants a daily inventory of unattached disks. Our most useful result came at **12:02:59 IST**, when the error alarm returned to OK. The scheduled report was still more than 17 minutes away. If someone had asked whether the scheduled report had arrived, a green alarm would have been the wrong evidence.

We tested a one-time schedule in Mumbai, using one encrypted 1 GiB gp3 demo volume. We deliberately kept the reporting function read-only for EBS. It found one candidate and the retention tag gave it a **HOLD** recommendation.

## Reconstruct the incident

All times are India Standard Time on 30 December 2026. The sequence comes from Lambda logs, CloudWatch alarm history and metrics, CloudTrail, and Tan's inbox check. Times are rounded down to the second.

| Time | Evidence | What it tells us |
| --- | --- | --- |
| 11:53:59 | The new alarm moved from INSUFFICIENT_DATA to OK. | Alarm evaluation had started. |
| 12:00:55 | The console test raised `KeyError: 'SNS_TOPIC_ARN'` on line 57. Lambda recorded one error. | Python failed before scanning EBS or calling SNS. |
| 12:01:23 | A second invocation started. At 12:01:28 it logged a count of one and an SNS message ID. | The application could publish again after the configuration was restored. |
| 12:01:59 | CloudWatch moved from OK to ALARM and its SNS action succeeded. Tan received the alert. | The previous minute's failure could still trigger an alert after a successful rerun. |
| 12:02:59 | CloudWatch returned to OK. | The recent error threshold had cleared. |
| 12:12:55–12:13:05 | Scheduler's role was created at 12:12:55. Two create requests reported a role assumption error before the third succeeded. | Check the trust policy first. The timing is consistent with an IAM propagation delay, though it does not establish the cause. Only one scheduled execution followed. |
| 12:20:18 | The scheduled invocation started. At 12:20:23 the handler logged one match and a message ID. | The run ID matched the Lambda request ID and Tan confirmed the same ID in the report email. |

The 12:20 minute had one Scheduler invocation attempt in the default group, one Lambda invocation, one SNS publish and one delivered notification. We saw no Scheduler target errors or dropped invocations in that window. Schedule-group metrics can include other schedules, so we checked the specific target and time in CloudTrail as well. The one-time schedule was configured for automatic deletion and was already absent at review.

## Why did the alert work while the application was broken?

The handler starts with this lookup.

```python
topic_arn = os.environ["SNS_TOPIC_ARN"]
report = scan_volumes()
```

Renaming the key made the first line fail. A missing Python dictionary key raises `KeyError`. Changing IAM permissions would have left that error untouched. Restoring the original key and value fixed the application configuration.

The alarm already held its own copy of the SNS topic ARN. CloudWatch could publish an alert without reading the function's environment. That explains why the failure email could arrive even when the handler could not publish a report. A failure of the shared SNS topic itself could affect both paths. In production, consider a separate operations channel and monitor notification failures.

The console test was synchronous. It exposed one exception directly. We restored the key before scheduling the real report, so the deliberate error did not enter Lambda's asynchronous retry path.

## Read the alarm like an operator

| Setting | Reason |
| --- | --- |
| `AWS/Lambda` → `Errors` → `FunctionName` | Watch execution failures for this function. |
| `Sum` over 60 seconds, threshold ≥ 1, one breaching period out of one | A single failed execution deserves investigation for a once-daily report. |
| `notBreaching` for missing data | A quiet minute is normal for a daily job. Silence alone cannot tell us whether a scheduled run was missed. |
| SNS action on entering ALARM | A notification follows a state change. Several errors during the same alarm state may produce just one alert. |

For a daily requirement, use `cron(0 9 * * ? *)` with `Asia/Kolkata` for 09:00 India time. The lab used a one-time schedule at 12:20 IST with Scheduler retries set to zero. No recurring schedule was deployed.

## Four interview questions

**1. Why use two roles?** First check trust. Our Lambda role trusted `lambda.amazonaws.com`. Scheduler needs a role that trusts `scheduler.amazonaws.com`. Then check permissions. The Scheduler role could invoke this function and its qualified versions. The Lambda role could read volume metadata in Mumbai, publish to the report topic and write logs. The Scheduler role had no reason to inspect disks. The console-created Scheduler trust checked the source account. For tighter access, restrict the source ARN to the intended [schedule group](https://docs.aws.amazon.com/scheduler/latest/UserGuide/cross-service-confused-deputy-prevention.html).

**2. Can Scheduler succeed and Python fail?** Yes. [Scheduler invokes Lambda asynchronously](https://docs.aws.amazon.com/lambda/latest/dg/with-eventbridge-scheduler.html). Lambda can accept an event and then encounter a missing setting, a denied API call or a timeout. Start with Scheduler attempts and target errors, then check Lambda invocations, errors and logs. If the code catches an exception and returns normally, an application failure can go unreported in the Errors metric.

**3. How could the report disappear for three days while the alarm stays green?** Disable the schedule and the function may never start. No invocation means no execution error. Add a deadline check independent of the report schedule. For example, record a dated success marker only after the scan and SNS publish succeed. At 09:15 IST, alert if today's marker is missing. A publish marker proves acceptance by SNS. Use delivery metrics and recipient confirmation for an inbox requirement.

**4. Can duplicates occur with Scheduler retries disabled?** Yes. Scheduler retries delivery to Lambda. Lambda separately handles an accepted event. The default for an asynchronous function error is [up to two additional attempts](https://docs.aws.amazon.com/lambda/latest/dg/invocation-async-error-handling.html). A failure after publishing can produce another email. Use a stable business key such as report date plus region to track work, and keep the request ID for tracing. A crash between sending and saving a success marker still needs reconciliation.

## How to investigate the next missing report

1. Check the expected business date, time zone, schedule state, target and execution role. For a one-time schedule that automatically disappeared, look for the successful `CreateSchedule` record in CloudTrail.
2. Check [Scheduler metrics](https://docs.aws.amazon.com/scheduler/latest/UserGuide/monitoring-cloudwatch.html) for attempted and failed delivery. Inspect Lambda invocations, throttles, errors, and the specific log stream for that minute.
3. Compare the log's run ID with the email. A result with zero volumes is a valid scan. A failed scan means the inventory is unknown.
4. Review alarm history for both the state change and the notification action. Check the subscription and SNS delivery failures if an action succeeded but no email arrived.

These read-only commands are for an active lab, before teardown. They use the sandbox profile and Mumbai region.

```bash
aws cloudwatch describe-alarm-history \
  --profile sandbox --region ap-south-1 \
  --alarm-name ops047-ebs-report-errors \
  --query 'AlarmHistoryItems[:8].[Timestamp,HistoryItemType,HistorySummary]' \
  --output table

aws logs tail /aws/lambda/ops047-ebs-report \
  --profile sandbox --region ap-south-1 --since 1h --format short
```

## Recommendation and rollback

The owner was `inventory-team`. The retention hold took precedence over a savings estimate. For a live workload, retain the disk until the owner clears the hold, confirms the recovery requirement, and approves a change. Verify the backup and test a restore before an approved deletion. Recovery would require creating a new volume from the verified snapshot in the appropriate Availability Zone, attaching it and validating the data with the owner. A configuration export cannot restore disk contents.

This disposable disk was created for the exercise. CloudTrail showed creation and tagging with no attachment event in the available history, and the volume had no attachments or snapshots at review. Lab teardown is separate from the application's recommendation. Check for the original volume ID after cleanup and review later billing data before claiming actual savings. No stopped-instance or Compute Optimizer assessment was performed.

## Verified teardown

After preserving the evidence, we removed the dedicated alarm, function, log group, SNS topic, and demo disk. The schedule had already deleted itself. We checked the two generated execution roles for other uses and removed both roles, their two dedicated managed policies and the reporting role's inline policy. The shared course KMS key and the default Scheduler group stayed outside the cleanup scope.

**One detail worth remembering for interviews.** SNS reported that the topic no longer existed while the original email subscription was still queryable. We matched the subscription to the saved lab ARN, explicitly unsubscribed it and verified that the subscription lookup then returned `NotFound`. A final inventory also found no matching subscription. This is why we verify each resource after deletion.

Fresh reads found no matching function, log group, alarm, schedule, topic, roles or managed policies. The original volume ID and lab tag returned no volumes. No owned snapshots or Recycle Bin volume remained for this disk. This verifies resource cleanup. We did not measure a change in the account's bill.
