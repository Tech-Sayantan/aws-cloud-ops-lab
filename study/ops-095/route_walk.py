"""Offline IPv4 model. No AWS credentials, API calls, sockets or third-party packages."""

from ipaddress import ip_address, ip_network


HOST = {"Dev": "10.10.7.11", "Prod": "10.20.7.11", "Shared": "10.30.4.50"}
CIDR = {"Dev": "10.10.0.0/16", "Prod": "10.20.0.0/16", "Shared": "10.30.0.0/16"}

# Only the source subnet's routes targeting the TGW are included.
VPC_TO_TGW = {
    "Dev": [CIDR["Shared"]],
    "Prod": [CIDR["Shared"]],
    "Shared": [CIDR["Dev"], CIDR["Prod"]],
}
ASSOCIATED = {"Dev": "Apps", "Prod": "Apps", "Shared": "Return"}


def build_tables(fault=False):
    # Each name represents its VPC attachment. A None target means a blackhole.
    tables = {
        "Apps": {CIDR["Shared"]: "Shared"},
        "Return": {CIDR["Dev"]: "Dev", CIDR["Prod"]: "Prod"},
    }
    if fault:
        tables["Return"]["10.20.7.0/24"] = None
    return tables


def lookup(table, address):
    matches = [p for p in table if ip_address(address) in ip_network(p)]
    if not matches:
        return "no matching route", None
    winner = max(matches, key=lambda p: ip_network(p).prefixlen)
    return winner, table[winner]


def leg(source, destination, tables, vpc_routes=VPC_TO_TGW):
    address = HOST[destination]
    if not any(ip_address(address) in ip_network(p) for p in vpc_routes[source]):
        return False, f"{source} VPC has no route to {address} via TGW"
    name = ASSOCIATED[source]
    prefix, target = lookup(tables[name], address)
    if target is None:
        reason = "no matching route" if prefix == "no matching route" else f"{prefix} blackhole"
        return False, f"{name} table -> {reason}"
    return target == destination, f"{name} table -> {prefix} -> {target}"


def check(client, server, tables):
    for label, source, destination in [
        ("request", client, server),
        ("reply", server, client),
    ]:
        ok, detail = leg(source, destination, tables)
        if not ok:
            return f"DROP on {label} ({detail})"
    return "ROUTED both ways"


if __name__ == "__main__":
    for phase, fault in [("Before", False), ("Fault", True), ("Restored", False)]:
        print(phase)
        for source, target in [
            ("Dev", "Shared"), ("Prod", "Shared"), ("Dev", "Prod"), ("Prod", "Dev")
        ]:
            print(f"  {source} -> {target}: {check(source, target, build_tables(fault))}")
