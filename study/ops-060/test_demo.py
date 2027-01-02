import unittest

from demo import PODS, Pod, inspect


class ReadinessTests(unittest.TestCase):
    def setUp(self):
        self.selector = {"app": "inventory"}

    def test_broken_probe_still_selects_pods(self):
        replies, ready = inspect(PODS, self.selector, "/health")
        self.assertEqual(list(replies.values()), [404, 404])
        self.assertEqual(ready, [])

    def test_correct_probe(self):
        _, ready = inspect(PODS, self.selector, "/ready")
        self.assertEqual(ready, ["inventory-a", "inventory-b"])

    def test_every_selector_label_must_match(self):
        self.assertEqual(inspect(PODS, {**self.selector, "env": "old"}, "/ready"), ({}, []))

    def test_wrong_port_has_no_http_response(self):
        replies, ready = inspect(PODS, self.selector, "/ready", port=80)
        self.assertEqual(list(replies.values()), [None, None])
        self.assertEqual(ready, [])

    def test_only_one_available_backend(self):
        unavailable = Pod("maintenance", self.selector, {(8080, "/ready"): 503})
        _, ready = inspect([PODS[0], unavailable], self.selector, "/ready")
        self.assertEqual(ready, ["inventory-a"])

    def test_manual_endpoints_out_of_scope(self):
        with self.assertRaises(ValueError):
            inspect(PODS, {}, "/ready")


if __name__ == "__main__":
    unittest.main()
