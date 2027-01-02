"""A discussion tool. Reads fictional evidence, never a backend or credentials."""

from dataclasses import dataclass, replace
from typing import Optional


@dataclass(frozen=True)
class Evidence:
    expected_path: str
    observed_path: str
    original_lock: str
    current_lock: str
    owner_confirmed: bool
    writer_running: Optional[bool]  # None means nobody has checked.
    others_paused: bool


def lock_decision(e):
    if not e.expected_path or e.expected_path != e.observed_path:
        return "STOP - check the backend and workspace"
    if not e.original_lock or e.current_lock != e.original_lock:
        return "STOP - read the current lock again"
    if not e.owner_confirmed or e.writer_running is None:
        return "HOLD - establish ownership and process status"
    if e.writer_running:
        return "WAIT - an active writer owns the lock"
    if not e.others_paused:
        return "HOLD - pause the other writers"
    return "REVIEW - owner investigates failed release of this exact lock"


def reconcile(aws_id, tracked_id, other_owner):
    if not aws_id:
        return "INVESTIGATE - confirm account, Region and resource history"
    if other_owner is not False:
        return "HOLD - resolve ownership before changing state"
    if tracked_id is None:
        return "REVIEW IMPORT - verify the intended address and plan"
    if tracked_id != aws_id:
        return "STOP - the address refers to another ID"
    return "COMPARE - inspect the plan for attribute differences"


def main():
    path = "example-bucket/staging/network.tfstate"
    first = Evidence(path, path, "L7", "L7", True, None, True)
    stopped = replace(first, writer_running=False)
    print("10:05", lock_decision(first))
    print("10:08", lock_decision(stopped))
    print("If L8 replaces L7:", lock_decision(replace(stopped, current_lock="L8")))
    print("After approved lock recovery, a separate state review")
    print("Before import:", reconcile("sg-demo", None, False))
    print("After import:", reconcile("sg-demo", "sg-demo", False))


if __name__ == "__main__":
    main()
