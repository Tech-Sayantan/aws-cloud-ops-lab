"""Read-only check for one specific security group policy. The demo needs no AWS account."""


def check(endpoint, rules, client_group):
    """Look for the exact approved inbound TCP/443 reference, not full reachability."""
    if endpoint["VpcEndpointType"] != "Interface":
        raise ValueError("This check expects an interface endpoint")
    if endpoint["State"] != "available":
        return "CHECK_CONNECTION_STATE"

    attached = {group["GroupId"] for group in endpoint["Groups"]}
    for rule in rules:
        if rule["GroupId"] not in attached or rule["IsEgress"]:
            continue
        source = rule.get("ReferencedGroupInfo", {}).get("GroupId")
        if (source == client_group
                and rule["IpProtocol"] == "tcp"
                and rule.get("FromPort") == rule.get("ToPort") == 443):
            return "EXACT_RULE_FOUND"
    return "EXACT_RULE_MISSING"


def read_from_ec2(ec2, endpoint_id, client_group):
    """Optional adapter for an authorized Boto3 EC2 client. Never called by the demo."""
    response = ec2.describe_vpc_endpoints(VpcEndpointIds=[endpoint_id])
    endpoint, = response["VpcEndpoints"]  # Require exactly one result.
    if endpoint["State"] != "available" or endpoint["VpcEndpointType"] != "Interface":
        return check(endpoint, [], client_group)
    group_ids = [group["GroupId"] for group in endpoint["Groups"]]
    if not group_ids:
        raise ValueError("No endpoint security groups returned. Check the endpoint ID.")
    paginator = ec2.get_paginator("describe_security_group_rules")
    pages = paginator.paginate(Filters=[{"Name": "group-id", "Values": group_ids}])
    rules = (rule for page in pages for rule in page["SecurityGroupRules"])
    return check(endpoint, rules, client_group)


def demo():
    # Short labels make these simulated AWS responses easier to follow.
    endpoint = {"VpcEndpointType": "Interface", "State": "available",
                "Groups": [{"GroupId": "sg-endpoint"}]}
    allow = {"GroupId": "sg-endpoint", "IsEgress": False,
             "IpProtocol": "tcp", "FromPort": 443, "ToPort": 443,
             "ReferencedGroupInfo": {"GroupId": "sg-build"}}

    print("Before change   ", check(endpoint, [], "sg-build"))
    print("After change    ", check(endpoint, [allow], "sg-build"))
    print("Unapproved host ", check(endpoint, [allow], "sg-office"))


if __name__ == "__main__":
    demo()
