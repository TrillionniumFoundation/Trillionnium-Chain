"""Small finite schedules independent of the greedy implementation."""
from itertools import combinations_with_replacement, product
from service import check, dominates, fixture, send, serve

H = 3
DEMAND = ((1, 1), (1, 3), (2, 2))
RELEASE = ((0, 0), (1, 2), (3, 4))


def paths(n):
    return list(combinations_with_replacement(range(n+1), H))


def volume(g, plan):
    """Reconstruct actual demands from group intervals directly."""
    return [tuple(sum(x[i] for x in g[start:end]) for i in (0, 1))
            for start, end in zip((0,)+plan, plan)]


def fits(demand, cap):
    return demand[0] <= cap[0] and demand[1] <= cap[1]


def legal(costs, hard, income, width, limit):
    for i, item in enumerate(costs):
        if not fits(item, hard[i]):
            return False
        for k in (0, 1):
            if sum(c[k] for c in costs[:i+1]) > sum(c[k] for c in income[:i+1]):
                return False
            if sum(c[k] for c in costs[max(i+1-width, 0):i+1]) > limit[k]:
                return False
    return True


def finite():
    cases = alternatives = sender_cases = sender_alternatives = 0
    for g in product(DEMAND, repeat=3):
        records = [(path, volume(g, path)) for path in paths(3)]
        # Every sender order is nondecreasing. Readiness is an upper bound,
        # and may be empty for any number of initial heights.
        for ready, requests in product(paths(3), (1, 2)):
            best = send(g, ready, requests, (3, 4))
            valid = [plan for plan, usage in records if dominates(ready, plan)
                     and all(e-s <= requests for s, e in zip((0,)+plan, plan))
                     and all(fits(x, (3, 4)) for x in usage)]
            check(tuple(best) in valid and all(dominates(best, p) for p in valid), "sender")
            sender_cases += 1
            sender_alternatives += len(valid)
        for income in product(RELEASE, repeat=H):
            for width, limit in ((1, (2, 3)), (2, (3, 4)), (3, (4, 6))):
                for hard in ([(3, 4)]*H, [(2, 4), (3, 3), (3, 4)]):
                    legal_plans = [plan for plan, usage in records
                                   if legal(usage, hard, income, width, limit)]
                    for available in ((3, 3, 3), (1, 1, 3), (0, 2, 3)):
                        valid = [p for p in legal_plans if dominates(available, p)]
                        actual = serve(g, available, hard, income, width, limit)
                        best = tuple(row[0] for row in actual)
                        check(best in valid and all(dominates(best, p) for p in valid), "service")
                        alternatives += len(valid)
                        cases += 1
    return {"service_cases": cases, "feasible_service_plans": alternatives,
            "sender_cases": sender_cases, "feasible_sender_plans": sender_alternatives}


def partitions(left=8, maximum=4):
    if not left:
        yield ()
    else:
        for group in range(1, min(left, maximum)+1):
            for tail in partitions(left-group, maximum):
                yield (group,)+tail


def compare_partitions():
    """All ordered groupings of eight equal-size transfers under the given caps."""
    result = dict(total=0, flat_cannot_fit=0, flat_dominates_strict=0, flat_ties=0,
                  flat_later_somewhere=0, carry_strict=0, carry_finishes_earlier=0,
                  sender_eligible=0, sender_strict=0, sender_finishes_earlier=0)
    def progress(label, groups):
        return [r[0] for r in fixture(label, groups)[1]]

    for groups in partitions():
        n = len(groups)
        result["total"] += 1
        original = progress("hard", groups)
        saved = progress("carry", groups)
        check(dominates(saved, original) and original[-1] == n, "carry regression")
        result["carry_strict"] += int(saved != original)
        result["carry_finishes_earlier"] += int(saved.index(n) < original.index(n))
        if max(groups) > 3:
            result["flat_cannot_fit"] += 1
            continue
        flat = progress("flat", groups)
        check(dominates(saved, flat), "carry versus flat")
        if original == flat:
            result["flat_ties"] += 1
        elif dominates(flat, original):
            result["flat_dominates_strict"] += 1
        else:
            result["flat_later_somewhere"] += 1
        one, fill = progress("one", groups), progress("fill", groups)
        check(dominates(fill, one) and one[-1] == n, "sender regression")
        result["sender_eligible"] += 1
        result["sender_strict"] += int(fill != one)
        result["sender_finishes_earlier"] += int(fill.index(n) < one.index(n))
    return result


if __name__ == "__main__":
    print(finite())
    print(compare_partitions())
