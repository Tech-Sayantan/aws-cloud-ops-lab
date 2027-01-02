import unittest
from dataclasses import replace

from demo import BROKEN, CLIENT, FIXED, PEER, route, trace


class NetworkTests(unittest.TestCase):
    def test_more_specific_route_wins_regardless_of_order(self):
        routes = (("0.0.0.0/0", "other"), ("10.10.1.0/24", PEER))
        for ordered in (routes, routes[::-1]):
            self.assertEqual(route(CLIENT, ordered), PEER)
            self.assertEqual(route("10.10.2.8", ordered), "other")

    def test_repair_preserves_other_subnet_boundary(self):
        self.assertIsNone(route(CLIENT, BROKEN.reverse))
        self.assertIn("lacks a route back", trace(BROKEN))
        self.assertIn("installed", trace(FIXED))
        self.assertIsNone(route("10.10.2.8", FIXED.reverse))

    def test_wrong_dns_answer_precedes_tcp(self):
        self.assertIn("DNS", trace(replace(BROKEN, answer="10.20.3.9")))

    def test_request_must_reach_the_listener_first(self):
        self.assertIn("Client has no", trace(replace(BROKEN, forward=())))
        self.assertIn("Request blocked", trace(replace(BROKEN, https_permitted=False)))

    def test_reply_port_is_client_source_port(self):
        one_port = replace(FIXED, reply_ports=(51000, 51000))
        self.assertIn("installed", trace(one_port))
        self.assertIn("ACL", trace(replace(one_port, client_port=51001)))
        self.assertIn("ACL", trace(replace(FIXED, reply_ports=(443, 443))))

    def test_certificate_and_signature_are_distinct(self):
        invalid = replace(FIXED, trusted_certificate=False, signed_package_valid=False)
        self.assertIn("TLS", trace(invalid))
        self.assertIn("signature", trace(replace(invalid, trusted_certificate=True)))


if __name__ == "__main__":
    unittest.main()
