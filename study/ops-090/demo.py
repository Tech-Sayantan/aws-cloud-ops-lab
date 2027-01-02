"""A single scaling decision and CPU placement arithmetic on fictional EKS nodes."""

from math import ceil


def desired(current, utilization, target, minimum, maximum):
    """Idealized HPA calculation for complete metrics away from tolerance bands."""
    if current < 1 or utilization < 0 or target <= 0 or not 1 <= minimum <= maximum:
        raise ValueError("Check replica counts, CPU utilization and target")
    recommendation = ceil(current * utilization / target)
    return min(maximum, max(minimum, recommendation))


def place(nodes, request, copies):
    """Greedy CPU-only fit for identical Pods. All supplied nodes are eligible."""
    if request <= 0 or copies < 0:
        raise ValueError("Check the Pod request and number of copies")
    free = {}
    for name, (allocatable, reserved) in nodes.items():
        if not 0 <= reserved <= allocatable:
            raise ValueError(f"Check CPU values for {name}")
        free[name] = allocatable - reserved

    placements = []
    for _ in range(copies):
        for name, remaining in free.items():
            if remaining >= request:
                placements.append(name)
                free[name] -= request
                break
    return placements, copies - len(placements), free


if __name__ == "__main__":
    wanted = desired(current=2, utilization=80, target=45, minimum=2, maximum=4)
    print(f"HPA recommendation: {wanted} replicas")
    nodes = {"a": (2000, 1600), "b": (2000, 1600)}
    for scenario in ("before", "after"):
        if scenario == "after":
            nodes["c"] = (2000, 200)
        assigned, pending, free = place(nodes, request=600, copies=wanted - 2)
        print(f"{scenario}: placed={assigned} pending={pending} spare_m={free}")
