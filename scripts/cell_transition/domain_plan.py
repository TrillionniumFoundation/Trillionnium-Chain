"""Minimum CRS1 copy counts under the static domain model of fault_domains."""
from cell_transition import require
from fault_domains import HEADER, MAX_DOMAINS, ChunkKey, Layout, _roster


def rows_per_chunk(domains: int, losses: int) -> tuple[tuple[int, ...], ...]:
    """All six indices initially present. Any surviving union has rank >= 4."""
    require(type(domains) is int and 1 <= domains <= MAX_DOMAINS, "domain count")
    require(type(losses) is int and 0 <= losses <= 2 and losses < domains,
            "loss budget")
    if losses == 1 and domains == 2:
        return ((0, 1, 2, 3), (0, 1, 4, 5))
    if losses == 2:
        if domains == 3:
            return ((0, 1, 2, 3), (0, 1, 4, 5), (2, 3, 4, 5))
        if domains == 4:
            return ((0, 2, 4), (0, 1), (2, 3), (4, 5))
        if domains == 5:
            return ((4, 5), (0, 4), (1, 5), (2,), (3,))
    return tuple(tuple(range(i, 6, domains)) for i in range(domains))


def plan_release(wire: bytes, pin: bytes, names: tuple[str, ...],
                 losses: int) -> dict[ChunkKey, Layout]:
    """Assign heavier groups to lighter domains first, with stable tie breaks.

    The caller supplies already grouped, independent failure domains.
    Run fault_domains.audit_release with actual budgets before using a plan.
    This function neither verifies independence nor performs storage I/O.
    """
    require(type(names) is tuple and all(type(d) is str and d for d in names),
            "domain names")
    groups = rows_per_chunk(len(names), losses)
    require(len(set(names)) == len(names), "duplicate domain")
    load = dict.fromkeys(names, 0)
    placements = {}
    for key, size in sorted(_roster(wire, pin).items(), key=lambda x: (-x[1], x[0])):
        ordered = sorted(names, key=lambda d: (load[d], d))
        layout = {}
        for d, rows in zip(ordered, groups, strict=True):
            if rows:
                layout[d] = rows
                load[d] += len(rows) * (HEADER + (size + 3) // 4)
        placements[key] = layout
    return placements
