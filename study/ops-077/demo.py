"""Evaluate a fictional rehearsal. This never controls a database or DNS."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


OUTAGE = datetime(2026, 4, 7, 10, 0, tzinfo=timezone.utc)
BASELINE = OUTAGE - timedelta(minutes=13)
RTO = timedelta(minutes=60)
RPO = timedelta(minutes=15)


@dataclass(frozen=True)
class OrderCheck:
    committed: datetime
    row_present: bool
    receipt_matches: bool


# Complete, ordered source manifest after a previously verified 09:47 baseline.
CHECKS = (
    OrderCheck(OUTAGE - timedelta(minutes=12), True, True),
    OrderCheck(OUTAGE - timedelta(minutes=10), True, False),
    OrderCheck(OUTAGE - timedelta(minutes=7), True, True),
    OrderCheck(OUTAGE - timedelta(minutes=1), False, False),
)


def last_verified(baseline, checks, outage):
    """Stop at the first gap. A later successful order cannot repair it."""
    if baseline > outage:
        raise ValueError("Baseline must precede or equal the outage")
    verified = baseline
    for order in checks:
        if not verified < order.committed <= outage:
            raise ValueError("Expected unique, chronological pre-outage markers")
        if not (order.row_present and order.receipt_matches):
            break
        verified = order.committed
    return verified


def assess(outage, verified, recovered, *, fenced):
    if verified > outage or (recovered is not None and recovered < outage):
        raise ValueError("Inconsistent timestamps")
    if not fenced:
        return "HOLD - previous writer still unconfirmed"
    if recovered is None:
        return "OPEN - no successful public order and receipt check"

    elapsed = recovered - outage
    exposure = outage - verified
    service = "met" if elapsed <= RTO else "missed"
    data = "met" if exposure <= RPO else "missed"
    return (f"Recovery {elapsed.total_seconds() / 60:g} min (RTO {service}), "
            f"exposure {exposure.total_seconds() / 60:g} min (RPO {data})")


if __name__ == "__main__":
    point = last_verified(BASELINE, CHECKS, OUTAGE)
    print(f"Last verified through {point:%H:%M} UTC")
    print(assess(OUTAGE, point, None, fenced=False))
    print(assess(OUTAGE, point, None, fenced=True))
    print(assess(OUTAGE, point, OUTAGE + timedelta(minutes=43), fenced=True))
