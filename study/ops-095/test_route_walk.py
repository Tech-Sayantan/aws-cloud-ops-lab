import unittest

from route_walk import CIDR, build_tables, check, leg, lookup


class RouteTests(unittest.TestCase):
    def test_both_clients_have_a_round_trip_before_and_after(self):
        for client in ("Dev", "Prod"):
            self.assertEqual(check(client, "Shared", build_tables()), "ROUTED both ways")

    def test_only_prod_reply_breaks(self):
        broken = build_tables(fault=True)
        self.assertTrue(leg("Prod", "Shared", broken)[0])
        self.assertIn("DROP on reply", check("Prod", "Shared", broken))
        self.assertEqual(check("Dev", "Shared", broken), "ROUTED both ways")
        self.assertEqual(lookup(broken["Return"], "10.20.7.11"), ("10.20.7.0/24", None))
        self.assertEqual(lookup(broken["Return"], "10.20.8.11"), ("10.20.0.0/16", "Prod"))

    def test_spoke_to_spoke_traffic_drops_at_source(self):
        for fault in (False, True):
            for client, server in [("Dev", "Prod"), ("Prod", "Dev")]:
                self.assertIn("VPC has no route", check(client, server, build_tables(fault)))

    def test_blackhole_in_apps_does_not_intercept_the_reply(self):
        tables = build_tables()
        tables["Apps"]["10.20.7.0/24"] = None
        self.assertEqual(check("Prod", "Shared", tables), "ROUTED both ways")

    def test_second_boundary_if_someone_adds_a_vpc_route(self):
        for client, server in [("Dev", "Prod"), ("Prod", "Dev")]:
            stray_route = {client: [CIDR[server]]}
            ok, detail = leg(client, server, build_tables(), stray_route)
            self.assertFalse(ok)
            self.assertIn("Apps table -> no matching route", detail)


if __name__ == "__main__":
    unittest.main()
