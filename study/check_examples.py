"""Run one or more offline examples. With no ticket numbers, run the entire set."""

import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
EXAMPLES = [
    ("034", "replay.py"),
    ("035", "replay.py"),
    ("089", "review.py"),  # Includes four checked scenarios.
    ("094", "check_endpoint.py"),
    ("095", "route_walk.py"),
    ("011", "demo.py"),
    ("074", "demo.py"),
    ("093", "demo.py"),
    ("077", "demo.py"),
    ("043", "demo.py"),
    ("091", "demo.py"),
    ("031", "demo.py"),
    ("054", "demo.py"),
    ("078", "demo.py"),
    ("038", "demo.py"),
    ("060", "demo.py"),
    ("090", "demo.py"),
]


def run(topic, script):
    directory = ROOT / ("ops-" + topic)
    print(f"\n=== OPS-{topic} ===", flush=True)
    # Each lesson has its own small fixtures and imports.
    python = [sys.executable, "-B"]
    subprocess.run(python + [script], cwd=directory, check=True)
    if topic != "089":
        tests = sorted(p.stem for p in directory.glob("test_*.py"))
        if not tests:
            raise RuntimeError(f"Missing tests for OPS-{topic}")
        subprocess.run(python + ["-m", "unittest", *tests], cwd=directory, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tickets", nargs="*", help="Ticket numbers, e.g. 011 054 OPS-078")
    args = parser.parse_args()
    scripts = dict(EXAMPLES)
    selected = [t.upper().removeprefix("OPS-").zfill(3) for t in args.tickets]
    for number in selected:
        if number not in scripts:
            parser.error(f"Unknown topic {number}. Choose from {', '.join(sorted(scripts))}.")
    topics = list(dict.fromkeys(selected)) or list(scripts)
    for topic in topics:
        run(topic, scripts[topic])
    print(f"\nOffline examples passed: {len(topics)}. AWS behavior still needs live evidence.")
