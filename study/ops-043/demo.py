"""Offline alarm reasoning. Three one-minute averages, one EC2 instance.

Assume no usable earlier points and TreatMissingData=missing. Mixed gaps
are deliberately deferred to AWS. No notification is actually sent.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Alarm:
    instance: str
    threshold: float = 80
    required: int = 2


def evaluate(points, alarm):
    if len(points) != 3 or alarm.required not in (1, 2, 3):
        raise ValueError("Expected three periods and a valid breach count")
    if all(p is None for p in points):
        return "INSUFFICIENT_DATA"
    if any(p is None for p in points):
        return "CHECK_HISTORY"
    count = sum(p > alarm.threshold for p in points)
    return "ALARM" if count >= alarm.required else "OK"


def inspect(alarm, readings, previous="OK", enabled=True, action="unknown", receipt=False):
    points = readings.get(alarm.instance, [None] * 3)
    state = evaluate(points, alarm)
    if state in ("CHECK_HISTORY", "INSUFFICIENT_DATA"):
        return state, "Check metric identity, reporting cadence and gaps"
    if state == "OK":
        return state, "Below required breach count"
    if previous == "ALARM":
        return state, "No new ALARM transition"
    if not enabled:
        return state, "Actions disabled"
    if action != "success":
        return state, "Inspect alarm action history"
    if not receipt:
        return state, "Check topic, subscription and mailbox"
    return state, "Receipt confirmed"


if __name__ == "__main__":
    high = {"replacement": [91, 95, 93]}
    current = Alarm("replacement")
    print("Stale alarm", inspect(Alarm("retired"), high))
    print("Wrong delivery", inspect(current, high, action="success"))
    print("Complete chain", inspect(current, high, action="success", receipt=True))
    print("Still hot", inspect(current, high, previous="ALARM"))
    print("Cooling", inspect(current, {"replacement": [45, 33, 26]}, previous="ALARM"))
    print("Quiet host", evaluate([2, 1, 0], current))
    print("No samples", evaluate([None, None, None], current))
