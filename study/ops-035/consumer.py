"""Standard SQS queue -> Lambda -> one durable inbox item per shipment event.

The inbox item is the business effect. No email or other external call is made.
"""

import json
import os


def decode(body):
    payload = json.loads(body)
    if not isinstance(payload, dict):
        raise ValueError("expected a JSON object")
    version = payload.get("version")
    if type(version) is not int or version not in (1, 2):
        raise ValueError("unsupported schema")
    key = "shipmentId" if version == 1 else "shipment_id"
    event_id = payload.get("event_id")
    shipment = payload.get(key)
    if not all(isinstance(item, str) and item.strip() for item in (event_id, shipment)):
        raise ValueError("missing event or shipment ID")
    return event_id, shipment


def record_once(client, table, event_id, shipment):
    # event_id is the only primary key. The inbox row is an immutable fact.
    item = {"event_id": {"S": event_id}, "shipment_id": {"S": shipment}}
    try:
        client.put_item(
            TableName=table,
            Item=item,
            ConditionExpression="attribute_not_exists(event_id)",
            ReturnValuesOnConditionCheckFailure="ALL_OLD",
        )
        return "recorded"
    except client.exceptions.ConditionalCheckFailedException as exc:
        existing = exc.response.get("Item", {})
        if existing.get("shipment_id") != item["shipment_id"]:
            # Reusing a key for another shipment is a data error.
            raise ValueError("event ID conflict") from exc
        return "duplicate"


def process(event, client, table):
    failures = []
    for record in event["Records"]:
        message_id = record["messageId"]
        try:
            event_id, shipment = decode(record["body"])
            outcome = record_once(client, table, event_id, shipment)
        except Exception as exc:
            # Retry this record. Do not log private bodies or exception text.
            failures.append({"itemIdentifier": message_id})
            outcome = "retry:" + type(exc).__name__
        print(json.dumps({"message_id": message_id, "outcome": outcome}))
    return {"batchItemFailures": failures}


def handler(event, context):
    # Only the real Lambda entry point uses AWS. The offline demo calls process.
    import boto3

    table = os.environ["INBOX_TABLE"]
    return process(event, boto3.client("dynamodb"), table)
