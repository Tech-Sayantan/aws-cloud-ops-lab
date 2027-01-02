"""Offline tests for the narrow policy check and its Boto3 page handling."""

import unittest
from unittest.mock import Mock

from check_endpoint import check, read_from_ec2


class EndpointTest(unittest.TestCase):
    def setUp(self):
        self.endpoint = {"VpcEndpointType": "Interface", "State": "available",
                         "Groups": [{"GroupId": "sg-endpoint"}, {"GroupId": "sg-second"}]}
        self.rule = {"GroupId": "sg-second", "IsEgress": False,
                     "IpProtocol": "tcp", "FromPort": 443, "ToPort": 443,
                     "ReferencedGroupInfo": {"GroupId": "sg-build"}}

    def test_connection_first(self):
        self.endpoint["State"] = "pendingAcceptance"
        self.assertEqual(check(self.endpoint, [self.rule], "sg-build"), "CHECK_CONNECTION_STATE")

    def test_reject_gateway_endpoint(self):
        self.endpoint["VpcEndpointType"] = "Gateway"
        with self.assertRaises(ValueError):
            check(self.endpoint, [], "sg-build")

    def test_wrong_scope_and_direction(self):
        for diff in ({"GroupId": "sg-unrelated"}, {"IsEgress": True},
                     {"IpProtocol": "udp"}, {"FromPort": 442},
                     {"ReferencedGroupInfo": {"GroupId": "sg-office"}}):
            with self.subTest(diff=diff):
                rule = {**self.rule, **diff}
                self.assertEqual(check(self.endpoint, [rule], "sg-build"), "EXACT_RULE_MISSING")

    def test_cidr_is_not_a_group_reference(self):
        del self.rule["ReferencedGroupInfo"]
        self.rule["CidrIpv4"] = "10.20.0.0/16"
        self.assertEqual(check(self.endpoint, [self.rule], "sg-build"), "EXACT_RULE_MISSING")

    def test_second_page_second_group(self):
        ec2 = Mock()
        ec2.describe_vpc_endpoints.return_value = {"VpcEndpoints": [self.endpoint]}
        paginator = ec2.get_paginator.return_value
        paginator.paginate.return_value = [
            {"SecurityGroupRules": [{**self.rule, "IsEgress": True}]},
            {"SecurityGroupRules": [self.rule]}]
        self.assertEqual(read_from_ec2(ec2, "vpce-demo", "sg-build"), "EXACT_RULE_FOUND")
        ec2.get_paginator.assert_called_once_with("describe_security_group_rules")
        paginator.paginate.assert_called_once_with(
            Filters=[{"Name": "group-id", "Values": ["sg-endpoint", "sg-second"]}])


if __name__ == "__main__":
    unittest.main()
