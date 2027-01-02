"""Synthetic checkout observations. No load generator or real orders."""
from collections import Counter
from math import ceil


def p95(values):
    """Nearest rank for teaching. An empty population has no percentile."""
    if not values:
        return None
    return sorted(values)[ceil(0.95 * len(values)) - 1]


def window(phase):
    """One minute of 600 synthetic attempts and a separate ledger of commits."""
    tail_ms = {"before": 300, "incident": 3000, "recovery": 320}[phase]
    rows, orders = [], []
    for i in range(600):
        attempt = "demo-" + str(i)
        failed = phase == "incident" and i >= 570
        slow = i % 10 == 2
        total = 4000 if failed else tail_ms if slow else 200
        rows.append({
            "requestId": attempt,
            "phase": phase,
            "release": "r42" if phase == "incident" else "r41",
            "route": "/checkout",
            "status": 504 if failed else 200,
            "totalMs": total,
            "poolWaitMs": None if failed else total - 180,
            "queryMs": None if failed else 35,
        })
        # Independent ledger evidence. Six requests committed despite timeout.
        if not failed or i < 576:
            orders.append(attempt)
    return rows, orders


def summarize(rows, orders):
    if not rows:
        raise ValueError("No requests in the window")
    successful = [row for row in rows if 200 <= row["status"] < 300]
    counts = Counter(orders)
    observed = {r["requestId"] for r in rows}
    if len(observed) != len(rows):
        raise ValueError("Expected one log per request ID")
    return {
        "attempts": len(rows),
        "failures": len(rows) - len(successful),
        "error_pct": round(100 * (1 - len(successful) / len(rows)), 2),
        "p95_ms": p95([r["totalMs"] for r in successful]),
        "pool_p95_ms": p95([r["poolWaitMs"] for r in successful
                            if r["poolWaitMs"] is not None]),
        "committed_ids": len(observed & set(counts)),
        "no_commit": len(observed - set(counts)),
        "duplicate_ids": sum(counts[k] > 1 for k in observed),
        "failed_but_committed": sum(counts[r["requestId"]] > 0 for r in rows
                                    if not 200 <= r["status"] < 300),
    }


if __name__ == "__main__":
    for phase in ("before", "incident", "recovery"):
        rows, orders = window(phase)
        print(phase, summarize(rows, orders))
        if phase == "incident":
            print("Follow one request", rows[42])
