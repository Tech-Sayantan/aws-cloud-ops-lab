"""Offline tests for the Lambda boundary. No AWS account or third-party modules."""
import io
import json
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace

from order_api import handler
from replay import old_method, sample


class OrderTests(unittest.TestCase):
    def setUp(self):
        self.event = sample()
        self.output = io.StringIO()

    def invoke(self, status):
        with redirect_stdout(self.output):
            result = handler(self.event, SimpleNamespace(aws_request_id="lambda-demo"))
        self.assertEqual(result["statusCode"], status)
        self.assertIsInstance(result["body"], str)
        return json.loads(result["body"])

    def test_old_fixture_hid_the_issue(self):
        self.assertEqual(old_method({"httpMethod": "GET"}), "GET")
        with self.assertRaises(KeyError):
            old_method(self.event)

    def test_known_order(self):
        self.event["headers"] = {"authorization": "REDACTION_TEST"}
        self.assertEqual(self.invoke(200), {"id": "A17", "status": "shipped"})
        log = json.loads(self.output.getvalue())
        self.assertEqual((log["gateway_id"], log["lambda_id"]), ("gw-7f", "lambda-demo"))
        self.assertNotIn("REDACTION_TEST", self.output.getvalue())

    def test_control(self):
        self.event.update(routeKey="GET /health", rawPath="/health", pathParameters=None)
        self.event["requestContext"]["http"]["path"] = "/health"
        self.assertTrue(self.invoke(200)["ready"])

    def test_missing_id(self):
        self.event["pathParameters"] = None
        self.invoke(400)

    def test_unknown_order(self):
        self.event["pathParameters"]["id"] = "MISSING"
        self.invoke(404)

    def test_wrong_method(self):
        self.event["requestContext"]["http"]["method"] = "POST"
        self.invoke(405)

    def test_unexpected_contract(self):
        self.event["version"] = "1.0"
        with self.assertRaisesRegex(ValueError, "2.0"):
            self.invoke(200)


if __name__ == "__main__":
    unittest.main()
