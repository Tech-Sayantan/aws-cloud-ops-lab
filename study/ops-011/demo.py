"""Trace a fictional listener. This DNS name exercise is not a TLS verifier."""

OLD = "inventory.northstar.example"
NEW = "inventory.staging.northstar.example"
WILDCARD = "*.northstar.example"


def covers(pattern, name):
    """Match one ASCII DNS name or one leading wildcard label in this exercise."""
    labels = name.lower().split(".")
    allowed = pattern.lower().split(".")
    if not all(labels) or "*" in name or len(labels) != len(allowed):
        return False
    if allowed[0] == "*":
        return labels[1:] == allowed[1:]
    return labels == allowed


def receive(name, additional=(), send_sni=True):
    """Our two certificates cover disjoint names. There is no tie to break."""
    presented = WILDCARD  # The default certificate.
    if send_sni:
        for candidate in additional:
            if covers(candidate, name):
                presented = candidate
                break
    if not covers(presented, name):
        return presented, "STOP before HTTP"
    return presented, "name matches"


if __name__ == "__main__":
    for phase, extra in [("before", ()), ("after", (NEW,))]:
        for host in (OLD, NEW):
            certificate, result = receive(host, extra)
            print(f"{phase} | {host} | {certificate} | {result}")
