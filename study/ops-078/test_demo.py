import unittest
from dataclasses import replace

from demo import Report, compare, release


class MigrationTest(unittest.TestCase):
    good = Report("r43", ("login", "pay"), 0, "OK", True)
    digest = "sha256:" + "a" * 64

    def assess(self, **changes):
        values = dict(report=self.good, tested=self.digest, candidate=self.digest,
                      approved=True, trusted=True, writers=("actions",))
        return release(**{**values, **changes})

    def test_two_passes_but_different_tests(self):
        other = replace(self.good, passed_tests=("login", "logout"))
        self.assertTrue(compare(self.good, other).startswith("HOLD"))

    def test_same_revision_required(self):
        self.assertTrue(compare(self.good, replace(self.good, revision="r44")).startswith("INCONCLUSIVE"))

    def test_rejected_or_missing_gate(self):
        for value in ("ERROR", "PENDING", "TIMEOUT", ""):
            blocked = replace(self.good, verdict=value, asks_for_approval=False)
            broken = replace(blocked, asks_for_approval=True)
            self.assertTrue(compare(blocked, broken).startswith("DEFECT"))
            self.assertTrue(compare(blocked, blocked).startswith("EXPECTED BLOCK"))
            self.assertTrue(self.assess(report=broken).startswith("BLOCK"))

    def test_failed_or_empty_suite(self):
        for bad in (replace(self.good, failed=1), replace(self.good, passed_tests=())):
            self.assertTrue(compare(bad, bad).startswith("HOLD"))
            self.assertTrue(self.assess(report=bad).startswith("BLOCK"))

    def test_ownership_and_trust(self):
        for changes in (dict(trusted=False), dict(approved=False),
                        dict(writers=("jenkins", "actions")), dict(writers=())):
            self.assertTrue(self.assess(**changes).startswith("BLOCK"))

    def test_changed_or_empty_digest(self):
        self.assertTrue(self.assess(candidate="sha256:" + "b" * 64).startswith("BLOCK"))
        self.assertTrue(self.assess(tested="", candidate="").startswith("BLOCK"))

    def test_ready_for_review_and_authorized_release(self):
        self.assertTrue(compare(self.good, self.good).startswith("PARITY"))
        self.assertTrue(self.assess().startswith("ELIGIBLE"))


if __name__ == "__main__":
    unittest.main()
