import unittest

from demo import CASES, Request, replay


class PolicyTests(unittest.TestCase):
    def test_invoice_read_never_matches_post_rule(self):
        for mode in (True, False):
            self.assertEqual(replay(CASES[0], broad=mode), (200, "ALLOW", "invoice viewed"))

    def test_only_narrow_policy_allows_upload_to_reach_app(self):
        self.assertEqual(replay(CASES[1], broad=True), (403, "BLOCK RequireJson", "never reached"))
        self.assertEqual(replay(CASES[1], broad=False), (201, "ALLOW", "invoice saved"))

    def test_same_status_different_source(self):
        self.assertEqual(replay(CASES[2], broad=True), (403, "BLOCK RequireJson", "never reached"))
        self.assertEqual(replay(CASES[2], broad=False), (403, "ALLOW", "permission denied"))

    def test_order_contract_remains_protected(self):
        for media_type in ("", "text/plain", "application/jsonp"):
            with self.subTest(media_type=media_type):
                request = Request("bad order", "POST", "/api/orders", media_type)
                self.assertEqual(replay(request, broad=False), (403, "BLOCK RequireJson", "never reached"))

    def test_json_may_have_parameters_or_different_case(self):
        request = Request("order", "POST", "/api/orders", "Application/JSON ; charset=UTF-8")
        self.assertEqual(replay(request, broad=False), (201, "ALLOW", "order saved"))

    def test_application_still_checks_invoice_type(self):
        request = Request("bad PDF", "POST", "/invoices", "application/json")
        self.assertEqual(replay(request, broad=False), (415, "ALLOW", "unsupported type"))


if __name__ == "__main__":
    unittest.main()
