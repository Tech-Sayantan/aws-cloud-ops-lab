import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from consumer import decode, process, record_once
from replay import A, B, C, MemoryInbox, message


class ConsumerTests(unittest.TestCase):
    def setUp(self):
        self.db = MemoryInbox()
        self.log = io.StringIO()

    def deliver(self, *records):
        with redirect_stdout(self.log):
            return process({"Records": records}, self.db, "demo")["batchItemFailures"]

    def test_two_schema_versions(self):
        self.assertEqual(decode(json.dumps(A)), ("evt-A", "S10"))
        self.assertEqual(decode(json.dumps(B)), ("evt-B", "S20"))

    def test_bad_input(self):
        for body in ("{", "[]", json.dumps(C), json.dumps(dict(A, version=3)),
                     json.dumps(dict(B, event_id="  ")), json.dumps(dict(A, version=True))):
            with self.subTest(body=body), self.assertRaises(ValueError):
                decode(body)

    def test_partial_failure_keeps_later_success(self):
        self.assertEqual(self.deliver(message("m1", A), message("m3", C), message("m2", B)),
                         [{"itemIdentifier": "m3"}])
        self.assertEqual(sorted(self.db.rows), ["evt-A", "evt-B"])

    def test_new_message_id_same_effect(self):
        self.assertEqual(self.deliver(message("m2", B), message("m4", B)), [])
        self.assertEqual(len(self.db.rows), 1)
        self.assertIn("duplicate", self.log.getvalue())

    def test_conflicting_key(self):
        self.deliver(message("m1", A))
        wrong = dict(A, shipmentId="DIFFERENT")
        self.assertEqual(self.deliver(message("m5", wrong)), [{"itemIdentifier": "m5"}])
        self.assertEqual(self.db.rows["evt-A"]["shipment_id"]["S"], "S10")

    def test_retry_after_write_and_crash(self):
        record_once(self.db, "demo", "evt-A", "S10")
        self.assertEqual(self.deliver(message("m1", A)), [])
        self.assertEqual(len(self.db.rows), 1)

    def test_storage_outage(self):
        with patch.object(self.db, "put_item", side_effect=TimeoutError("secret-text")):
            self.assertEqual(self.deliver(message("m7", A)), [{"itemIdentifier": "m7"}])
        self.assertNotIn("secret-text", self.log.getvalue())
        self.assertEqual(self.db.rows, {})
        self.assertEqual(self.deliver(message("m7", A)), [])
        self.assertEqual(len(self.db.rows), 1)


if __name__ == "__main__":
    unittest.main()
