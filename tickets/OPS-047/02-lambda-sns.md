# OPS-047 · How do we know the EBS report reached someone?

[Ticket 48](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/48) · Checkpoint 2 · Mumbai · [Previous checkpoint](01-ebs-cost-review.md)

A staging team wants to review unattached storage before approving any cleanup. A successful Lambda test alone leaves an important question open. Did the team receive the report from *this* run?

## Follow one report

1. Tan invoked the Lambda function manually. The handler read the topic ARN from its environment and scanned the Mumbai region for available gp3 volumes tagged for this lab.
2. The scanner found **one** candidate. The 1 GiB encrypted disk had an owner and a retention hold. It belongs in the report with a recommendation of **HOLD**. There are zero approved deletions.
3. The handler used the Lambda request ID as the report's `run_id`. It sent the total count and the first ten rows to SNS. With 12 matches, an email would contain a count of 12 and details for ten. A successful empty scan also sends an email.
4. SNS returned a `MessageId`. This tells us SNS accepted the publish request. CloudWatch Logs recorded the count and both identifiers. The successful log's `run_id` matched the Lambda invocation record. Tan confirmed the same run ID in the delivered email. That last check rules out mistaking yesterday's email for today's result.

The deployed Python file matched the local `report.py` byte for byte. The Lambda console uses the filename `lambda_function.py` with the entry point `lambda_function.lambda_handler`. Its Python 3.13 runtime had 128 MB memory and a 30-second timeout. SNS had one confirmed, unfiltered email subscription.

## Four interview questions

**The script runs on my Mac. Why does Lambda get an access error?** Start with the failing API action in CloudWatch Logs. The Mac uses local credentials. The function uses the execution role Lambda assumes. Check the role, action, region, resource and any explicit denies. Here an earlier log contained `UnauthorizedOperation` and a later invocation succeeded. The earlier error by itself cannot tell us exactly which policy changed.

**Why does the role use a wildcard for one action and a specific ARN for another?** [EC2 DescribeVolumes](https://docs.aws.amazon.com/service-authorization/latest/reference/list_amazonec2.html) does not support per-volume resource permissions. The role uses `Resource: "*"` and restricts the requested region to Mumbai. Filters narrow what the code requests. The role could still request other volumes in that region. [SNS Publish](https://docs.aws.amazon.com/service-authorization/latest/reference/list_amazonsns.html) supports a topic ARN. The topic's subscriptions and their filters determine who receives messages.

**SNS returned an ID but nobody received the email. What now?** Verify the topic and region, the recipient's [subscription confirmation](https://docs.aws.amazon.com/sns/latest/dg/sns-email-notifications.html), any message filters and spam folders. Check SNS delivery and failure metrics. Use the run ID to identify the specific email.

**Why use a managed schedule?** For a daily 9 am India-time report, [EventBridge Scheduler](https://docs.aws.amazon.com/scheduler/latest/UserGuide/schedule-types.html) can evaluate a cron expression in Asia/Kolkata. The team can configure retries without maintaining a cron host. If Scheduler cannot invoke Lambda, the handler may never run. A Lambda error alarm alone would miss that failure.

## What the review tested

| Test | Evidence |
| --- | --- |
| Read-only checks in AWS | Active Lambda, correct topic setting, confirmed subscription and matching successful CloudWatch invocation |
| IAM policy simulation | Allowed listing in Mumbai and publishing to the report topic. Implicitly denied listing in Virginia, deleting an example volume and publishing to a different topic. No delete request was made. |
| Offline tests of the handler | Zero results, one held volume, 12 results across two pages, a second-page failure and an SNS authorization failure all behaved as expected. |

A second-page failure stopped publication. A publish error escaped the handler so Lambda can count a failed invocation. Swallowing either error would make a failed report look successful. For a larger inventory, plan how reviewers can retrieve rows beyond the ten in the email. For a production deployment, also set an explicit log retention period.

## Where to resume

Manual delivery is verified. The next exercise is to distinguish a [Scheduler target failure](https://docs.aws.amazon.com/scheduler/latest/UserGuide/monitoring-cloudwatch.html) from a [Lambda execution error](https://docs.aws.amazon.com/lambda/latest/dg/monitoring-metrics-types.html). Neither the schedule nor an alarm was deployed during this checkpoint.
