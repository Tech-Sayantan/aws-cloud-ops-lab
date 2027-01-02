# Amazon SQS · Orders are fine. Why are shipment updates missing?

[Course index](../../README.md) · [OPS-035 on GitHub](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/36) · [Consumer code](consumer.py) · [Replay exercise](replay.py)

[The queue](#1-why-put-a-queue-in-the-middle) · [Timing](#2-follow-a-single-message-with-a-stopwatch) · [Diagnosis](#3-diagnose-those-37-messages) · [Batch handling](#4-fix-one-record-without-repeating-nine-good-ones) · [Run the code](#5-step-through-the-python) · [Recovery lab](#6-recover-safely-and-prove-it) · [Interview](#7-interview-practice)

**Hands-on ticket 5 of 5.** Read the incident first. The Python exercise works offline. The AWS portion is still to be performed. All queue counts, timings and identifiers below are teaching examples.

A customer has a tracking number, but the “Your order shipped” entry is missing from their account. Support can see the order. The order API is returning 200. A colleague notices a dead-letter queue with 37 messages and offers to send them all back.

Before you say yes, ask **what if the first attempt already wrote the notification?** The answer affects both the code we write and how we recover the queue.

## 1. Why put a queue in the middle?

Imagine the shipping service had to wait for the customer inbox every time it dispatched a parcel. A slow inbox would hold up dispatch. A queue lets shipping hand off a small message so the inbox can work at its own pace. The trade-off is that “accepted” and “finished” now happen at different moments. We have to monitor both.

```text
Shipping service produces a shipment event
             |
             v
   SQS standard source queue  -- repeated unsuccessful receives --> SQS dead-letter queue
             |
      Lambda's event source mapping polls for messages
             |
             v
        Consumer function  -->  one durable inbox row in DynamoDB
```

The **producer** sends a fact. The **consumer** turns that fact into something useful for the customer. The **event source mapping** is the Lambda component that [polls SQS and invokes the function with a batch](https://docs.aws.amazon.com/lambda/latest/dg/with-sqs.html). A GitHub Actions job could deploy the code. It doesn't have to run for every parcel.

Here, creating the inbox row **is** the completed work. This distinction will matter when an interviewer adds email, payment or another external system.

## 2. Follow a single message with a stopwatch

Say the source queue has a 60-second visibility timeout. Start the clock when the message is received.

| Time | What happens | What another worker normally sees |
| --- | --- | --- |
| 00 seconds | A poller receives the message. | It becomes temporarily hidden. It is still in the queue. |
| 03 seconds | Lambda writes the inbox row. | The message remains in flight. |
| 04 seconds, happy path | The function reports success. The mapping deletes the successful message. | That receipt is finished. |
| 04 seconds, alternative path | The process fails after the write, before success is reported. | The database row exists. The queue still holds the message. |
| Around 60 seconds on the failure path | The visibility period expires. | A poller can receive the message again. The exact retry time depends on polling and backoff. |

The [visibility timeout](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html) gives a worker time to finish. It cannot guarantee a unique delivery. A very short timeout creates overlapping attempts. A very long one slows recovery after a crash.

Three values are easy to confuse.

- **Function timeout** limits one Lambda invocation. In this example it is 10 seconds.
- **Visibility timeout** starts at receive. For a [Lambda SQS integration](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-configure.html), AWS recommends at least six times the function timeout plus the batching window. Ten seconds and a zero-second window give 60 seconds. A five-second window would make that recommendation 65 seconds.
- **Retention** determines how long SQS keeps an unprocessed message. For a standard queue, the original enqueue time still matters after transfer to a DLQ. Give the DLQ a longer retention period and alert early enough to investigate.

The source queue's **redrive policy** chooses a dead-letter queue (DLQ) and a receive limit, `maxReceiveCount`. Start this lab with 5. A persistently failing message can then be set aside instead of circulating indefinitely. The threshold is based on receives. A manual inspection that receives a message can also change its visibility and count. Use synthetic records for practice.

For this trigger, configure the [source queue's DLQ](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html). Lambda's asynchronous invocation DLQ applies to a different delivery mechanism.

## 3. Diagnose those 37 messages

Try to predict the first check. Would doubling concurrency fix a field the code cannot find?

| Evidence in the case | What it suggests | Next check |
| --- | --- | --- |
| New messages still succeed. Failures began with a producer release. | A change may affect a subset of records. | Compare successful and failed schema versions from the same interval. |
| 34 failed records carry `version=2` and a non-empty `shipment_id`. Logs show `KeyError: 'shipmentId'`. | The consumer expects the older spelling. | Run both payloads through the decoder. Confirm they refer to the same business field. |
| Three records have no shipment identifier at all. | The consumer lacks essential information. | Keep these separate. Ask the producer to reconcile against its source of truth. |
| The database already contains a row for one failed event. | An earlier attempt might have completed the side effect. | Compare its stable event ID and shipment value before replay. |

Call the three incomplete records **poison messages** for this version of the consumer. Repeating the same work with the same data cannot supply the missing fact. A short database outage, in contrast, can resolve between attempts. If every version suddenly fails with `AccessDenied`, check the execution role, queue policy and applicable KMS key permissions before changing the decoder.

### Where do I actually look?

In **SQS → Queues**, select the source and inspect visibility, retention and its dead-letter settings. Under **Monitoring** compare visible backlog, in-flight messages and age. Then inspect the DLQ's visible count. On **Lambda → Functions → the consumer → Configuration → Triggers**, check the event source mapping, batch size and failure reporting. Compare function duration, throttles and errors with application logs for individual records.

These optional Bash commands only read configuration in an authorized existing lab. The rehearsed name is `ops035-shipments` in Mumbai. Stop on a missing queue. The commands never poll messages.

```bash
(
  set -eu
  export AWS_PROFILE=sandbox AWS_REGION=ap-south-1 AWS_PAGER=""
  q=$(aws sqs get-queue-url --queue-name ops035-shipments --query QueueUrl --output text)
  aws sqs get-queue-attributes --queue-url "$q" \
    --attribute-names RedrivePolicy VisibilityTimeout MessageRetentionPeriod \
      ApproximateNumberOfMessages ApproximateNumberOfMessagesNotVisible
  arn=$(aws sqs get-queue-attributes --queue-url "$q" \
    --attribute-names QueueArn --query Attributes.QueueArn --output text)
  aws lambda list-event-source-mappings --event-source-arn "$arn" \
    --query 'EventSourceMappings[].{State:State,Batch:BatchSize,Window:MaximumBatchingWindowInSeconds,Report:FunctionResponseTypes}'
)
```

The queue URL identifies the target of SQS calls. The ARN identifies the event source on the Lambda mapping. Check that the source redrive policy names the expected DLQ. The tuple of queue, Region and mapping matters more than a function's friendly name.

[Queue metrics are approximate](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-available-cloudwatch-metrics.html). A rising visible backlog can mean slow consumers. A rising age says users are waiting longer. Many in-flight messages can mean active processing or stalled workers. Alarm on visible DLQ messages. Automatic moves into a DLQ are not counted the same way as direct sends. Always reconcile actual business outcomes by event ID.

## 4. Fix one record without repeating nine good ones

Imagine a batch of ten records. Nine succeed. If the handler throws on the tenth, the entire batch can be delivered again. Instead, enable [partial batch responses](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-errorhandling.html) on the event source mapping and return the IDs of only the failures.

These two lines belong **inside** the Terraform `aws_lambda_event_source_mapping` resource for this standard queue. They illustrate the settings we will use in the live exercise.

```hcl
batch_size              = 3
function_response_types = ["ReportBatchItemFailures"]
```

The first line lets the poller deliver up to three records per invocation. It may deliver fewer. The second tells Lambda how to interpret a successful return that also lists failures. Without it a normal return can acknowledge records you meant to retry. Raising an unhandled exception can still fail the whole batch.

For the code below remember two different IDs.

| ID | Owner | Used for |
| --- | --- | --- |
| `messageId`, e.g. `m2` | SQS | Tell this batch which transport message failed. |
| `event_id`, e.g. `evt-B` | Producer | Recognize the same shipment event across delivery attempts and replays. |

A redrive can assign a new SQS message ID. Keep the producer's original event ID across retries. Two legitimate updates for the same shipment need different event IDs.

## 5. Step through the Python

From the repository root, run this optional exercise. Python 3 alone is enough for the local demonstration.

```bash
cd study/ops-035
python3 -B replay.py
python3 -B -m unittest -v
```

Open [replay.py](replay.py) next to [consumer.py](consumer.py). Before reading further, predict what should happen to C and to the second delivery of B.

```text
A    version 1    shipmentId  = S10    event_id = evt-A
B    version 2    shipment_id = S20    event_id = evt-B
C    version 2    no shipment ID       event_id = evt-C
```

**Step one.** `decode` opens the JSON string in the SQS record's `body`. It checks the version and chooses the agreed spelling. Once decoded, the rest of the code always receives an event ID and a shipment value. Missing IDs and unsupported versions fail explicitly. We do not invent a value for C.

**Step two.** `record_once` uses the producer's event ID as the only primary key in the inbox table. The most important lines are the condition and the request for the old item.

```python
client.put_item(
    TableName=table,
    Item=item,
    ConditionExpression="attribute_not_exists(event_id)",
    ReturnValuesOnConditionCheckFailure="ALL_OLD",
)
```

- `TableName` selects the inbox table. The real entry point reads its name from `INBOX_TABLE`. The example expects a string partition key named `event_id` and no sort key.
- `Item` contains the finished inbox record. With the low-level Boto3 client, `{"S": "S20"}` represents a DynamoDB string.
- The [conditional write](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_PutItem.html) checks and writes together. Two workers performing a separate read followed by an unconditional write could both decide the event was new.
- If the key already exists, `ALL_OLD` lets the handler compare the original shipment. Same content means the effect already exists. Different content means an ID collision that needs review. A database timeout still needs a retry.

**Step three.** `process` loops over `Records`. It catches an exception per message, records the failure and continues with independent items. A complete invocation can return the following.

```json
{"batchItemFailures": [{"itemIdentifier": "m3"}]}
```

The demo returns only C for retry. B comes back as `m4`, still carrying `evt-B`. The outcome is `duplicate` and the inbox still has only `evt-A` and `evt-B`. This is **idempotency**. Repeating the operation leaves the same intended business result. Logs record error types and transport IDs. In production, count per-record failures and alert on unusual rates even when the Lambda invocation itself succeeds.

[The tests](test_consumer.py) also cover bad input, an ID collision, a crash just after the write and a storage outage. The in-memory stand-in simulates one conditional write. It cannot prove IAM access, delivery timing, AWS concurrency or DLQ movement.

## 6. Recover safely and prove it

**What we will do together in AWS.** Use a dedicated standard queue and DLQ, one small Lambda, a disposable DynamoDB inbox and synthetic data. Agree on the cost and teardown before creating anything. The function needs scoped permissions to poll and delete from its source, write the inbox and emit logs. We will keep the producer and replay permissions separate.

1. Put one compatible event and one known, fixable version-2 event through the older consumer. Observe the compatible result and the failed receives. Confirm the one expected event reaches the isolated DLQ. Never introduce a broken consumer into a shared queue.
2. Deploy the corrected consumer and verify a fresh version-2 message. Record the approved event ID in the DLQ. Confirm the actual contents are limited to the synthetic sample before any replay.
3. Redrive the isolated sample at a controlled rate. Stop if failures recur or downstream health deteriorates. Send a duplicate with the same business ID to prove there is still one inbox row for that event.
4. Match input IDs to stored results, outstanding failures and duplicates. Check fresh traffic and DLQ counts. Remove the event mapping, disposable queues, function, log group, table, alarms and lab-only permissions. Verify the scoped resources are gone.

**What changes with 37 mixed records?** A [native SQS redrive](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-configure-dead-letter-queue-redrive.html) does not filter by message contents. A velocity limit controls speed, not which messages are chosen. Do not start a bulk move expecting it to select the 34 valid ones. Use an approved recovery process that isolates eligible records and preserves the event IDs. Confirm the destination accepted the copy before acknowledging the original. Keep a reconciliation ledger because either operation can fail. A single recovered sample would leave 33 eligible records and three incomplete ones to account for.

## 7. Interview practice

**Would a FIFO queue prevent duplicate emails?**

“FIFO preserves ordering within a message group and provides [send deduplication within a five-minute interval](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/FIFO-queues-exactly-once-processing.html). A consumer can still crash after sending an email. I'd use a stable key with a provider that supports idempotency or reconcile delivery through a durable outbox. The inbox demo guarantees a single stored item. It makes no promise about external email.”

**Could this same loop handle a FIFO batch?**

“I'd change it. For ordered processing, stop at the first failure and return that failed item and the remaining unprocessed items. Otherwise a later operation could overtake an earlier one. I'd also review whether moving an item to a DLQ breaks the business sequence.”

**Why is the Lambda Errors graph flat while the DLQ grows?**

“The function can catch record failures and successfully return a partial response. I'd compare per-record outcomes with the mapping configuration, receive counts and DLQ depth. An invocation success tells me the handler returned.”

**Should we increase the retry count?**

“I'd first split intermittent dependency failures from repeatable schema errors. More retries may help a brief outage within a bounded recovery budget. They spend time on the same invalid input if the schema is wrong.”

**Would you double consumer concurrency when the backlog grows?**

“I'd check how quickly events arrive, how quickly workers finish, the age of the oldest work and downstream throttling. If DynamoDB or an external API is already rejecting calls, extra workers can amplify retries. I'd cap concurrency, recover the dependency and raise throughput gradually.”

**What would you report to the incident lead?**

“I'd report which customers are affected, which event IDs were recovered, which were already applied and which still need correction. A DLQ depth of zero alone cannot tell us if anyone actually received the promised update.”

**Memory check.** Which ID goes into `batchItemFailures`? Which survives a redrive? Why can the next worker see the same event after the database write? If you can answer all three with A, B and C, you understand the failure.
