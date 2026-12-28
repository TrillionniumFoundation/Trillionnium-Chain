"""Two complete replicas per distinct chunk, spread across three local stores."""
from dataclasses import dataclass
from cell_transition import _project, require


@dataclass(frozen=True)
class Allocation:
    # missing[i] names the sole store without key i. Labels are interchangeable.
    missing: tuple[int, ...]
    used: tuple[int, ...]
    withheld: tuple[tuple[int, ...], ...]
    optimal: bool


def _summary(sizes, groups, missing, optimal):
    used = [0, 0, 0]
    for i, size in enumerate(sizes):
        for store in range(3):
            if store != missing[i]:
                used[store] += size
    withheld = tuple(tuple(sum(sizes[i] for i in group if missing[i] == store)
                           for store in range(3)) for group in groups)
    require(all(min(row) > 0 for row in withheld), "one absent chunk per release and store")
    require(sum(used) == 2 * sum(sizes), "two copies per identity")
    return Allocation(tuple(missing), tuple(used), withheld, optimal)


def allocate(sizes, first, second, *, exact=False):
    """Assign the union of two approved releases. Use exact only on tiny inputs.

    Sizes are in bytes. Both releases are iterables of zero-based indices
    into the same content table. Repeated positions have no further cost.
    """
    sizes = tuple(sizes)
    require(all(type(x) is int and x > 0 for x in sizes), "positive chunk lengths")
    a, b = set(first), set(second)
    require(all(type(i) is int for i in a | b) and a | b == set(range(len(sizes))),
            "indices cover the distinct identity table")
    require(min(len(a), len(b)) >= 3, "each release needs three distinct chunks")
    order = sorted(range(len(sizes)), key=lambda i: (-sizes[i], i))
    common = [i for i in order if i in a and i in b]
    need = max(0, 3 - len(common))
    absent = [-1] * len(order)
    saved = [0, 0, 0]

    def assign(i, store):
        absent[i] = store
        saved[store] += sizes[i]

    for store, i in enumerate(common[:3]):
        assign(i, store)
    for single in (a - b, b - a):
        choices = list(range(3 - need, 3))
        for i in (j for j in order if j in single):
            if not choices:
                break
            store = min(choices, key=saved.__getitem__)
            assign(i, store)
            choices.remove(store)
    for i in order:
        if absent[i] < 0:
            assign(i, min(range(3), key=saved.__getitem__))

    total = sum(sizes)
    best = min(saved)
    answer = tuple(absent)
    if not exact or best == total // 3:
        return _summary(sizes, (a, b), answer, best == total // 3)

    # Maximize the smallest omission. Each store uses total minus its omission.
    # Break permutation symmetry by introducing new labels in first-use order.
    partial = [0, 0, 0]

    def visit(depth, labels, remaining, seen_a, seen_b):
        nonlocal best, answer
        # For a strict improvement every omission must reach best + 1.
        if sum(max(0, best + 1 - x) for x in partial) > remaining:
            return
        if depth == len(order):
            if seen_a == seen_b == 7:
                best = min(partial)
                answer = tuple(absent)
            return
        i = order[depth]
        for store in range(min(3, labels + 1)):
            absent[i] = store
            partial[store] += sizes[i]
            bit = 1 << store
            visit(depth + 1, max(labels, store + 1), remaining - sizes[i],
                  seen_a | (bit if i in a else 0), seen_b | (bit if i in b else 0))
            partial[store] -= sizes[i]

    visit(0, 0, total, 0, 0)
    return _summary(sizes, (a, b), answer, True)


def release_pair(first, second, *, exact=False):
    """Return the ordered content keys and placement for two (wire, pin) pairs."""
    table = {}

    def ids(source):
        return [table.setdefault(key, len(table)) for member in _project(*source)
                for key in member.chunks]

    a, b = ids(first), ids(second)
    keys = tuple(table)
    return keys, allocate([key.size for key in keys], a, b, exact=exact)
