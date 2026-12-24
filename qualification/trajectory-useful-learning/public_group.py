"""Six fixed simulation groups. Exact table arithmetic, no account or settlement path."""
from fractions import Fraction as F
from itertools import combinations, permutations
from math import factorial

import public_attribution as previous
from public_split import check, normalized, ppm


PLAN = "13a7d78c9ce115c9cd7386e192c4301ad1dee0bd"
PROTOCOL = "a62a98aced6eaae3e2ac828a53fae3efdc72a2e834ffdc199d72d4145c79b031"
N = 6
FULL = (1 << (2*N))-1
GROUPS = tuple(3 << (2*i) for i in range(N))
PAIRS = tuple(combinations(range(N), 2))


def partition(*, split=None, merge=None):
    """Each bit marks one physical shard. Positions may change only in counterfactual games."""
    if split is not None:
        check(type(split) is int and 0 <= split < N and merge is None, "split index")
        return tuple(x for i, x in enumerate(GROUPS) if i != split)+(1 << (2*split), 2 << (2*split))
    if merge is not None:
        check(type(merge) is tuple and merge in PAIRS and all(type(x) is int for x in merge), "pair")
        return tuple(x for i, x in enumerate(GROUPS) if i not in merge)+(GROUPS[merge[0]] | GROUPS[merge[1]],)
    return GROUPS


def masks(parts):
    check(1 <= len(parts) <= N+1 and all(type(x) is int and 0 < x <= FULL for x in parts),
          "unbounded partition")
    result = [0]
    for p in parts:
        check(result[-1] & p == 0, "overlap")
        result.extend([x | p for x in result])
    check(result[-1] == FULL, "missing shard")
    return tuple(result)


def design():
    main = masks(GROUPS)
    extra = set().union(*(masks(partition(split=i)) for i in range(N)))-set(main)
    check(len(extra) == N*(1 << N) and all(set(masks(partition(merge=p))) <= set(main)
                                          for p in PAIRS), "unplanned coalition")
    return main+tuple(sorted(extra))


def shares(values):
    """Invert the subset sums. Divide each nonempty interaction equally among its owners."""
    n = len(values).bit_length()-1
    check(1 <= n <= N+1 and len(values) == 1 << n and all(type(v) in (F, int) for v in values),
          "finite exact game required")
    v = list(map(F, values))
    increments = v.copy()
    for i in range(n):
        for mask in range(len(v)):
            if mask >> i & 1:
                increments[mask] -= increments[mask ^ (1 << i)]
    signed = [sum((z/m.bit_count() for m, z in enumerate(increments) if m >> i & 1), F())
              for i in range(n)]
    check(signed == previous.adopted._restricted_shapley(v, len(v)-1), "Shapley mismatch")
    gain = v[-1]-v[0]
    check(sum(signed) == gain, "signed sum")
    out = dict(signed=tuple(signed))
    for key, cap in (("unit", F(1)), ("bounded", max(F(), gain))):
        parts, reserved = normalized(signed, cap)
        check(all(0 <= x <= cap for x in parts) and sum(parts)+reserved == cap
              and (reserved == 0 or reserved == cap and max(signed) <= 0), "cap discrepancy")
        out[key] = parts
    return out


def summary(values):
    check(len(values) > 0, "empty comparison")
    return dict(higher=sum(x > 0 for x in values), same=values.count(0), lower=sum(x < 0 for x in values),
                mean_ppm=ppm(sum(values, F())/len(values)),
                mean_absolute_ppm=ppm(sum(map(abs, values), F())/len(values)))


def order_test(v, signed):
    n = len(signed)
    check(n == N and len(v) == 1 << n, "wrong order test")
    observations = [[] for _ in range(n)]
    for order in permutations(range(n)):
        mask, gain = 0, F()
        for i in order:
            new = mask | (1 << i)
            change = v[new]-v[mask]
            observations[i].append(change)
            gain += change
            mask = new
        check(gain == v[-1]-v[0], "non-telescoping contributions")
    check(all(len(row) == factorial(n) and F(sum(row), len(row)) == s
              for row, s in zip(observations, signed, strict=True)), "order average")
    interactions = []
    for i, j in PAIRS:
        a, b = 1 << i, 1 << j
        interactions.extend(v[m | a | b]-v[m | a]-v[m | b]+v[m]
                            for m in range(len(v)) if not m & (a | b))
    removed = [v[-1]-v[(len(v)-1) ^ (1 << i)] for i in range(n)]
    return dict(orders=factorial(n), varying=sum(min(row) != max(row) for row in observations),
                both_signs=sum(min(row) < 0 < max(row) for row in observations),
                second_differences=summary(interactions), sum_deleted_ppm=ppm(sum(removed)),
                deletion_excess_ppm=ppm(sum(removed)-sum(signed)))


def compare(table):
    check(set(table) == set(design()) and all(type(k) is int for k in table), "incomplete table")

    def game(parts):
        v = [table[m] for m in masks(parts)]
        indices = shares(v)
        return v, indices

    v, original = game(GROUPS)
    signed = original["signed"]
    gain = v[-1]-v[0]
    # The rightmost positions represent the altered owner(s) in each alternative partition.
    changes = {kind: {k: [] for k in original} for kind in ("split", "merge")}
    for i in range(N):
        _, alternative = game(partition(split=i))
        for k in original:
            changes["split"][k].append(sum(alternative[k][-2:])-original[k][i])
    for i, j in PAIRS:
        _, alternative = game(partition(merge=(i,j)))
        for k in original:
            changes["merge"][k].append(alternative[k][-1]-original[k][i]-original[k][j])
    return dict(base_ppm=ppm(v[0]), full_ppm=ppm(v[-1]), gain_ppm=ppm(gain),
                signed=summary(signed), positive_total_ppm=ppm(sum(max(F(), x) for x in signed)),
                unit_assigned_ppm=ppm(sum(original["unit"])), bounded_assigned_ppm=ppm(sum(original["bounded"])),
                exact_games=1+N+len(PAIRS), **order_test(v, signed),
                **{kind: {k: summary(samples) for k, samples in d.items()} for kind, d in changes.items()})
