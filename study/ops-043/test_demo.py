import unittest

from demo import Alarm, evaluate, inspect


class AlarmTests(unittest.TestCase):
    def setUp(self):
        self.rule = Alarm("new")
        self.high = {"new": [91, 95, 93]}

    def test_old_id(self):
        self.assertEqual(inspect(Alarm("old"), self.high)[0], "INSUFFICIENT_DATA")

    def test_two_separate_breaches_and_strict_threshold(self):
        self.assertEqual(evaluate([81, 30, 90], self.rule), "ALARM")
        self.assertEqual(evaluate([80, 80, 99], self.rule), "OK")

    def test_gaps(self):
        self.assertEqual(evaluate([0, 0, 0], self.rule), "OK")
        self.assertEqual(evaluate([None, 95, None], self.rule), "CHECK_HISTORY")
        self.assertEqual(evaluate([None] * 3, self.rule), "INSUFFICIENT_DATA")

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            evaluate([98], self.rule)

    def test_notification_forks(self):
        self.assertEqual(inspect(self.rule, self.high, enabled=False)[1], "Actions disabled")
        self.assertIn("history", inspect(self.rule, self.high, action="failed")[1])
        self.assertIn("mailbox", inspect(self.rule, self.high, action="success")[1])
        self.assertEqual(inspect(self.rule, self.high, action="success", receipt=True)[1],
                         "Receipt confirmed")

    def test_still_high_and_recovery(self):
        self.assertIn("No new", inspect(self.rule, self.high, previous="ALARM")[1])
        self.assertEqual(inspect(self.rule, {"new": [5, 9, 8]}, previous="ALARM")[0], "OK")


if __name__ == "__main__":
    unittest.main()
