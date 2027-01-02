"""Compare a misleading old fixture with the actual shape of the new event."""
import json
from pathlib import Path

from order_api import handler


def old_method(event):
    # The single failing line from the old release.
    return event["httpMethod"]


def sample():
    return json.loads(Path(__file__).with_name("order-v2.json").read_text())


if __name__ == "__main__":
    print("Old fixture ->", old_method({"version": "1.0", "httpMethod": "GET"}))
    event = sample()
    try:
        old_method(event)
    except KeyError as exc:
        print("Old code with v2 input -> KeyError:", exc)
    result = handler(event, None)
    print("Fixed handler ->", result["statusCode"], result["body"])
