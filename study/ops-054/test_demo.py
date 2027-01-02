import unittest
from dataclasses import replace

from demo import Evidence, lock_decision, reconcile


class RecoveryTest(unittest.TestCase):
    sample = Evidence("a/key", "a/key", "L7", "L7", True, False, True)

    def test_stopped_is_only_a_review(self):
        self.assertTrue(lock_decision(self.sample).startswith("REVIEW"))

    def test_wrong_backend_or_different_lock(self):
        for field in ({"observed_path": "b/key"}, {"current_lock": "L8"},
                      {"current_lock": ""}, {"original_lock": "", "current_lock": ""}):
            self.assertTrue(lock_decision(replace(self.sample, **field)).startswith("STOP"))

    def test_active_writer(self):
        self.assertTrue(lock_decision(replace(self.sample, writer_running=True)).startswith("WAIT"))

    def test_missing_evidence(self):
        for field in ({"owner_confirmed": False}, {"writer_running": None},
                      {"others_paused": False}):
            self.assertTrue(lock_decision(replace(self.sample, **field)).startswith("HOLD"))

    def test_another_owner_or_unknown(self):
        for owner in (True, None):
            self.assertTrue(reconcile("sg-a", None, owner).startswith("HOLD"))

    def test_identify_the_reconciliation_path(self):
        for aws, tracked, decision in (("sg-a", None, "REVIEW IMPORT"),
                                       ("sg-a", "sg-a", "COMPARE"),
                                       ("sg-a", "sg-b", "STOP"),
                                       (None, "sg-a", "INVESTIGATE")):
            self.assertTrue(reconcile(aws, tracked, False).startswith(decision))


if __name__ == "__main__":
    unittest.main()
