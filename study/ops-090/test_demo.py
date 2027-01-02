import unittest

from demo import desired, place


class ScalingTests(unittest.TestCase):
    def setUp(self):
        self.nodes = {"a": (2000, 1600), "b": (2000, 1600)}

    def test_round_up(self):
        self.assertEqual(desired(2, 80, 45, 2, 6), 4)

    def test_respect_replica_bounds(self):
        self.assertEqual(desired(2, 140, 45, 2, 4), 4)
        self.assertEqual(desired(4, 0, 45, 2, 4), 2)

    def test_spare_cpu_cannot_be_pooled(self):
        placed, pending, free = place(self.nodes, 600, 2)
        self.assertEqual((placed, pending), ([], 2))
        self.assertEqual(sum(free.values()), 800)

    def test_exact_fit_on_each_node(self):
        self.assertEqual(place(self.nodes, 400, 2), (["a", "b"], 0, {"a": 0, "b": 0}))

    def test_new_node_with_daemonset_requests(self):
        self.nodes["c"] = (2000, 200)
        self.assertEqual(place(self.nodes, 600, 2), (["c", "c"], 0, {"a": 400, "b": 400, "c": 600}))

    def test_one_fits_and_one_still_pending(self):
        self.nodes["c"] = (2000, 1000)
        self.assertEqual(place(self.nodes, 600, 2)[1], 1)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            desired(2, 80, 0, 2, 4)
        with self.assertRaises(ValueError):
            place(self.nodes, 0, 2)


if __name__ == "__main__":
    unittest.main()
