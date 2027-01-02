import unittest
from dataclasses import replace
from datetime import timedelta

from demo import BASELINE, CHECKS, OUTAGE, RPO, RTO, assess, last_verified


class RehearsalTests(unittest.TestCase):
    def test_later_success_cannot_hide_earlier_missing_receipt(self):
        self.assertEqual(last_verified(BASELINE, CHECKS, OUTAGE), CHECKS[0].committed)
        repaired = (CHECKS[0], replace(CHECKS[1], receipt_matches=True), *CHECKS[2:])
        self.assertEqual(last_verified(BASELINE, repaired, OUTAGE), CHECKS[2].committed)

    def test_missing_row_stops_progress_even_if_object_exists(self):
        first = replace(CHECKS[0], row_present=False)
        self.assertEqual(last_verified(BASELINE, (first,), OUTAGE), BASELINE)

    def test_exact_objectives_and_one_second_over(self):
        verified, recovered = OUTAGE - RPO, OUTAGE + RTO
        self.assertEqual(assess(OUTAGE, verified, recovered, fenced=True),
                         "Recovery 60 min (RTO met), exposure 15 min (RPO met)")
        one_second = timedelta(seconds=1)
        late = assess(OUTAGE, verified, recovered + one_second, fenced=True)
        self.assertIn("RTO missed", late)
        self.assertIn("RPO met", late)
        stale = assess(OUTAGE, verified - one_second, recovered, fenced=True)
        self.assertIn("RTO met", stale)
        self.assertIn("RPO missed", stale)

    def test_no_fencing_blocks_even_a_successful_external_probe(self):
        result = assess(OUTAGE, BASELINE, OUTAGE + timedelta(minutes=2), fenced=False)
        self.assertTrue(result.startswith("HOLD"))

    def test_no_public_verification_means_open(self):
        self.assertTrue(assess(OUTAGE, BASELINE, None, fenced=True).startswith("OPEN"))

    def test_impossible_timestamps_are_rejected(self):
        with self.assertRaises(ValueError):
            assess(OUTAGE, BASELINE, BASELINE, fenced=True)
        with self.assertRaises(ValueError):
            last_verified(BASELINE, (CHECKS[0], CHECKS[0]), OUTAGE)


if __name__ == "__main__":
    unittest.main()
