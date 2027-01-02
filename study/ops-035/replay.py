"""A deterministic local example. No queue, credentials, SDK or network required."""
import json

from consumer import process


class ConditionalFailure(Exception):
    def __init__(self, item):
        self.response = {"Item": item}


class MemoryInbox:
    """Imitate just the conditional write used in the example, in one process."""

    class exceptions:
        ConditionalCheckFailedException = ConditionalFailure

    def __init__(self):
        self.rows = {}

    def put_item(self, *, TableName, Item, ConditionExpression,
                 ReturnValuesOnConditionCheckFailure):
        assert TableName == "demo"
        assert ConditionExpression == "attribute_not_exists(event_id)"
        assert ReturnValuesOnConditionCheckFailure == "ALL_OLD"
        key = Item["event_id"]["S"]
        if key in self.rows:
            raise ConditionalFailure(self.rows[key])
        self.rows[key] = Item


def message(message_id, data):
    return {"messageId": message_id, "body": json.dumps(data)}


A = {"version": 1, "event_id": "evt-A", "shipmentId": "S10"}
B = {"version": 2, "event_id": "evt-B", "shipment_id": "S20"}
C = {"version": 2, "event_id": "evt-C"}  # No shipment ID to act on.


if __name__ == "__main__":
    db = MemoryInbox()
    print("Old consumer reading the new payload")
    try:
        print(B["shipmentId"])
    except KeyError as exc:
        print("KeyError:", exc)

    # These are direct calls to the handler logic, not an AWS redrive operation.
    print("Corrected consumer with a mixed batch")
    batch = [message("m1", A), message("m2", B), message("m3", C)]
    print(process({"Records": batch}, db, "demo"))
    print("Deliver B again with a different transport ID")
    print(process({"Records": [message("m4", B)]}, db, "demo"))
    print("Inbox keys:", sorted(db.rows))
