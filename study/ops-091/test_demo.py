import unittest

from demo import p95, summarize, window


class CheckoutTests(unittest.TestCase):
    def test_nearest_rank(self):
        self.assertEqual(p95(list(range(20, 0, -1))), 19)
        self.assertIsNone(p95([]))

    def test_incident(self):
        rows, orders = window("incident")
        report = summarize(rows, orders)
        self.assertEqual(report["error_pct"], 5)
        self.assertEqual(report["p95_ms"], 3000)
        self.assertEqual(report["pool_p95_ms"], 2820)
        self.assertEqual(rows[42]["queryMs"], 35)
        self.assertEqual(report["failed_but_committed"], 6)
        self.assertEqual(report["no_commit"], 24)

    def test_before_and_after(self):
        for phase, p in [("before", 300), ("recovery", 320)]:
            report = summarize(*window(phase))
            self.assertEqual(report["p95_ms"], p)
            self.assertEqual(report["committed_ids"], 600)
            self.assertEqual(report["failures"], 0)

    def test_duplicate_order(self):
        rows, orders = window("incident")
        orders.append(orders[0])
        self.assertEqual(summarize(rows, orders)["duplicate_ids"], 1)

    def test_empty_or_duplicated_input(self):
        with self.assertRaises(ValueError):
            summarize([], [])
        rows, orders = window("before")
        with self.assertRaises(ValueError):
            summarize(rows + rows[:1], orders)

    def test_no_success_is_not_zero_latency(self):
        rows, orders = window("incident")
        report = summarize(rows[-30:], orders)
        self.assertEqual(report["error_pct"], 100)
        self.assertIsNone(report["p95_ms"])


if __name__ == "__main__":
    unittest.main()
