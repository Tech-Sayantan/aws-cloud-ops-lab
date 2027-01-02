import unittest

from demo import Rotation, Task


class RotationTests(unittest.TestCase):
    def setUp(self):
        self.db = Rotation()
        self.old = Task.start(self.db)
        self.assertEqual(self.old.checkout(self.db), "new login OK")
        self.db.rotate("v2")

    def test_old_pool_obscures_failure(self):
        self.assertEqual(self.old.checkout(self.db), "reused session")
        self.assertEqual(self.old.checkout(self.db, force_fresh=True),
                         "authentication failed")
        self.assertFalse(self.old.connected)

    def test_new_task_reads_current(self):
        new = Task.start(self.db)
        self.assertEqual(new.injected, "v2")
        self.assertEqual(new.checkout(self.db), "new login OK")
        self.assertEqual(new.checkout(self.db, force_fresh=True), "new login OK")
        self.assertEqual(self.old.injected, "v1")

    def test_pinned_version(self):
        pinned = Task.start(self.db, pinned="v1")
        self.assertEqual(pinned.checkout(self.db), "authentication failed")

    def test_inconsistent_metadata(self):
        self.db.current = self.db.previous
        self.assertEqual(Task.start(self.db).checkout(self.db), "authentication failed")

    def test_database_and_label_reconciled(self):
        self.db.current = self.db.previous
        self.db.accepted = self.db.previous
        self.assertEqual(Task.start(self.db).checkout(self.db), "new login OK")

    def test_bad_rotation(self):
        with self.assertRaises(ValueError):
            self.db.rotate("v2")


if __name__ == "__main__":
    unittest.main()
