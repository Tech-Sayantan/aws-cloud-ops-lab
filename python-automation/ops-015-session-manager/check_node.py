"""Read-only check for the OPS-015 EC2 and Session Manager lab."""

import argparse
import sys

import boto3
from botocore.exceptions import BotoCoreError, ClientError


def check_node(ec2, ssm, name, expected_profile):
    # Use both tags to avoid choosing an unrelated machine.
    filters = [
        {"Name": "tag:Lab", "Values": ["OPS-015"]},
        {"Name": "tag:Name", "Values": [name]},
        {"Name": "instance-state-name",
         "Values": ["pending", "running", "stopping", "stopped"]},
    ]
    matches = []
    pages = ec2.get_paginator("describe_instances").paginate(Filters=filters)
    for page in pages:
        for reservation in page["Reservations"]:
            matches.extend(reservation["Instances"])

    if len(matches) != 1:
        print(f"Matching lab instances: {len(matches)}. Check account, Region and tags.")
        print("No instance selected. Do not launch a duplicate.")
        return 2

    vm = matches[0]
    state = vm["State"]["Name"]
    profile_arn = (vm.get("IamInstanceProfile") or {}).get("Arn", "")
    profile = profile_arn.rsplit("/", 1)[-1]
    print("EC2 state:", state)
    print("Public IPv4 assigned:", bool(vm.get("PublicIpAddress")))
    print("Instance profile:", profile or "MISSING")
    print("IMDSv2 required:", vm.get("MetadataOptions", {}).get("HttpTokens") == "required")

    # Match by instance ID, since a similarly named node could be a different VM.
    reply = ssm.describe_instance_information(
        Filters=[{"Key": "InstanceIds", "Values": [vm["InstanceId"]]}]
    )
    nodes = reply["InstanceInformationList"]
    node = next((n for n in nodes if n["InstanceId"] == vm["InstanceId"]), {})
    ping = node.get("PingStatus", "NOT LISTED")
    print("SSM ping:", ping)
    print("Agent version:", node.get("AgentVersion", "unknown"))

    if state != "running":
        print("Wait for the lab instance to be running before testing SSM.")
    elif profile != expected_profile:
        print("Expected profile:", expected_profile)
    elif ping != "Online":
        print("Allow time for registration. Then check the agent, credentials, DNS and HTTPS.")
    else:
        print("Profile matches and the agent is online. Verify by opening a new session.")
        return 0
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="sandbox")
    parser.add_argument("--region", default="ap-south-1")
    parser.add_argument("--name", default="northstar-ops015-01")
    parser.add_argument("--expected-profile", default="northstar-ec2-ssm-role_two")
    args = parser.parse_args()
    try:
        session = boto3.Session(profile_name=args.profile, region_name=args.region)
        return check_node(
            session.client("ec2"), session.client("ssm"), args.name, args.expected_profile
        )
    except ClientError as error:
        print(f"{error.operation_name}: {error.response['Error']['Code']}", file=sys.stderr)
    except BotoCoreError as error:
        print(f"{type(error).__name__}: check the CLI profile and connection.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
