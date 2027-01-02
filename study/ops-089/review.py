"""Offline review of a simulated rollout. No SDK, credentials or network."""

import json
from dataclasses import dataclass

REQUEST = {
    "AutoScalingGroupName": "northstar-example",
    "Strategy": "Rolling",
    "DesiredConfiguration": {
        "LaunchTemplate": {
            "LaunchTemplateName": "northstar-example",
            "Version": "8",
        }
    },
    "Preferences": {
        "MinHealthyPercentage": 100,
        "MaxHealthyPercentage": 150,
        "InstanceWarmup": 120,
        "CheckpointPercentages": [50, 100],
        "CheckpointDelay": 300,
        "BakeTime": 180,
        "SkipMatching": False,
        "AutoRollback": True,
        "AlarmSpecification": {"Alarms": ["northstar-example-http-errors"]},
    },
}


@dataclass(frozen=True)
class Member:
    name: str
    template_version: str
    image_id: str
    package: str
    target: str


def check(members, desired, version, image, package):
    problems = []
    if len(members) != desired or len({m.name for m in members}) != desired:
        problems.append("unexpected member count")
    for member in members:
        if member.template_version != version:
            problems.append(f"{member.name} template")
        if member.image_id != image:
            problems.append(f"{member.name} AMI")
        if member.package != package:
            problems.append(f"{member.name} package")
        if member.target != "healthy":
            problems.append(f"{member.name} target")
    return problems


if __name__ == "__main__":
    print(json.dumps(REQUEST, indent=2))
    wanted = (2, REQUEST["DesiredConfiguration"]["LaunchTemplate"]["Version"],
              "image-B", "fixed")
    new = Member("east", "8", "image-B", "fixed", "healthy")
    old = Member("west", "7", "image-A", "fixed", "healthy")
    bad = Member("west", "8", "image-B", "fixed", "unhealthy")
    good = Member("west", "8", "image-B", "fixed", "healthy")
    examples = [
        ("manual patch", [new, old], ["west template", "west AMI"]),
        ("bad health", [new, bad], ["west target"]),
        ("missing host", [new], ["unexpected member count"]),
        ("both updated", [new, good], []),
    ]
    for case, members, expected in examples:
        issues = check(members, *wanted)
        if issues != expected:
            raise AssertionError((case, issues, expected))
        print(f"{case} -> {', '.join(issues) if issues else 'member checks pass'}")
