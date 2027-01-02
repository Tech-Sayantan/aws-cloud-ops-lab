import unittest
from demo import OLD, NEW, WILDCARD, covers, receive


class NameTests(unittest.TestCase):
    def test_original(self):
        self.assertEqual(receive(OLD), (WILDCARD, "name matches"))

    def test_extra_level(self):
        self.assertEqual(receive(NEW), (WILDCARD, "STOP before HTTP"))

    def test_both_after_change(self):
        self.assertEqual(receive(NEW, (NEW,)), (NEW, "name matches"))
        self.assertEqual(receive(OLD, (NEW,)), (WILDCARD, "name matches"))

    def test_old_client_no_sni(self):
        self.assertEqual(receive(NEW, (NEW,), send_sni=False)[0], WILDCARD)

    def test_wildcard_boundaries(self):
        self.assertFalse(covers(WILDCARD, "northstar.example"))
        self.assertFalse(covers(WILDCARD, ".northstar.example"))
        self.assertTrue(covers("*.staging.northstar.example", NEW.upper()))
        self.assertFalse(covers(NEW, OLD))
        self.assertFalse(covers(WILDCARD, "inventory.northstar.example.net"))


if __name__ == "__main__":
    unittest.main()
