"""Run the five study examples locally with no packages, AWS credentials or API calls."""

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
    for topic, script in EXAMPLES:
        run(topic, script)
    print("\nAll five offline examples passed. AWS behavior still needs live evidence.")
