"""Simulate a steady state after repeated readiness checks. No cluster calls."""

from dataclasses import dataclass
from typing import Dict, Tuple


@dataclass
class Pod:
    name: str
    labels: Dict[str, str]
    # Invented HTTP response codes, indexed by (port, path).
    replies: Dict[Tuple[int, str], int]


PODS = [
    Pod("inventory-a", {"app": "inventory"}, {(8080, "/ready"): 200, (8080, "/health"): 404}),
    Pod("inventory-b", {"app": "inventory"}, {(8080, "/ready"): 200, (8080, "/health"): 404}),
]


def inspect(pods, selector, path, port=8080):
    """Assume one running container per Pod, no redirects or other readiness gates."""
    if not selector:
        raise ValueError("This example needs a Service with a selector")
    results = {}
    ready_names = []
    for pod in pods:
        if not all(pod.labels.get(k) == v for k, v in selector.items()):
            continue
        code = pod.replies.get((port, path))
        results[pod.name] = code
        if code is not None and 200 <= code < 400:
            ready_names.append(pod.name)
    return results, ready_names


if __name__ == "__main__":
    for path, label in (("/health", "inventory"), ("/ready", "inventory"), ("/ready", "old")):
        replies, ready = inspect(PODS, {"app": label}, path)
        print(f"path={path} app={label} matched={len(replies)} "
              f"codes={list(replies.values())} ready={len(ready)}")
