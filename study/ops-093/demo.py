"""Trace a synthetic client request. No sockets, DNS queries or cloud calls."""

from dataclasses import dataclass, replace
from ipaddress import ip_address, ip_network


CLIENT = "10.10.1.8"
SERVER = "10.20.2.9"
PEER = "pcx-demo"


@dataclass(frozen=True)
class Case:
    answer: str = SERVER
    forward: tuple = (("10.20.2.0/24", PEER),)
    reverse: tuple = (("10.20.0.0/16", "local"),)
    https_permitted: bool = True
    client_port: int = 51000
    reply_ports: tuple = (1024, 65535)
    trusted_certificate: bool = True
    signed_package_valid: bool = True


def route(address, routes):
    """Choose the most specific matching prefix from these simple static routes."""
    destination = ip_address(address)
    matches = []
    for cidr, target in routes:
        network = ip_network(cidr)
        if destination in network:
            matches.append((network.prefixlen, target))
    return max(matches, key=lambda item: item[0])[1] if matches else None


def trace(case):
    if case.answer != SERVER:
        return "DNS did not give the expected private address"
    if route(case.answer, case.forward) != PEER:
        return "Client has no usable route to the repository"
    if not case.https_permitted:
        return "Request blocked before reaching the HTTPS listener"
    if route(CLIENT, case.reverse) != PEER:
        return "Repository receives SYN but lacks a route back to the client"
    low, high = case.reply_ports
    if not low <= case.client_port <= high:
        return "Reply blocked by the client subnet ACL"
    if not case.trusted_certificate:
        return "TCP works but TLS certificate verification failed"
    if not case.signed_package_valid:
        return "Download works but package signature verification failed"
    return "Signed inventory-agent 1.4.2 installed from the internal repository"


BROKEN = Case()
FIXED = replace(BROKEN, reverse=BROKEN.reverse + (("10.10.1.0/24", PEER),))


if __name__ == "__main__":
    for name, case in (
        ("Before", BROKEN),
        ("After route", FIXED),
        ("Only port 443 back", replace(FIXED, reply_ports=(443, 443))),
        ("Missing CA", replace(FIXED, trusted_certificate=False)),
        ("Bad signature", replace(FIXED, signed_package_valid=False)),
    ):
        print(f"{name:20} {trace(case)}")
