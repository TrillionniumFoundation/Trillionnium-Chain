"""Optimize bounded parallel requests for one data block given a fixed failure domain state."""
from functools import lru_cache
from math import comb, fsum, isfinite

from placement import GROUPS, distribution, tail


def prior(shared, layout):
    _, initial, positions = distribution(shared)
    counts = positions[layout]
    # Conditional on the number of readable positions, peer reads are iid.
    return tuple((float(initial[counts == j].sum()), tail(j, 4, .98)) for j in range(7))


def optimize(k, a, law, waves, cost=0.):
    """Optimal backup policy for exchangeable blocks, exact availability preserved.

    Success after a failed primary needs k readable blocks among k+a-1 peers.
    a failures among these peers are terminal. One wave asks for a chosen
    number of previously unrequested blocks, all at once. The primary is
    always attempted first. No cost of fewer than six shard requests per
    attempted block is claimed.
    """
    if (type(k) is not int or type(a) is not int or type(waves) is not int
            or k < 1 or a < 1 or k + a > 79 or waves not in (1, 2, 3, 4)
            or not isfinite(cost) or cost < 0):
        raise ValueError("invalid stripe, round budget or price")
    law = tuple(law)
    if (any(not 0 <= p <= 1 or not 0 <= u <= 1 for p, u in law)
            or abs(fsum(p for p, _ in law)-1.) > 1.e-12):
        raise ValueError("invalid prior")
    policy = {}

    @lru_cache(None)
    def history(s, f):
        # Unnormalized probability of one ordered history, including
        # the unsuccessful direct attempt. No posterior division is needed.
        return fsum(p * u**s * (1-u)**(1+f) for p, u in law)

    @lru_cache(None)
    def decide(s, f, h):
        if s >= k:
            return 0., 0., history(s, f)
        if f >= a:
            return 0., 0., 0.
        left = k+a-1-s-f
        if h == 1:
            # Every remaining outcome may still change the decision.
            widths = [left]
        else:
            widths = range(1, left+1)
        best = None
        for b in widths:
            if h == 1:
                q = fsum(p*u**s*(1-u)**(1+f)*tail(left, k-s, u) for p, u in law)
                work, rounds = b*history(s, f), history(s, f)
            else:
                futures = [(comb(b, j), decide(s+j, f+b-j, h-1)) for j in range(b+1)]
                work = b*history(s, f) + fsum(w*r[0] for w, r in futures)
                rounds = history(s, f) + fsum(w*r[1] for w, r in futures)
                q = fsum(w*r[2] for w, r in futures)
            candidate = (work+cost*rounds, rounds, b, work, q)
            if best is None or candidate[:3] < best[:3]:
                best = candidate
        _, rounds, b, work, q = best
        policy[s, f, h] = b
        return work, rounds, q

    work, rounds, extra = decide(0, 0, waves)
    direct = fsum(p*u for p, u in law)
    reference = fsum(p*(u+(1-u)*tail(k+a-1, k, u)) for p, u in law)
    if abs(reference - direct - extra) > 5.e-12:
        raise ArithmeticError("decision tree disagrees with full fallback")
    return dict(success=direct + extra, block_attempts=1+work, backup_waves=rounds,
                first_backup=policy[0, 0, waves]), policy


def experiment():
    rows = []
    for shared in (0., .03, .05):
        law = prior(shared, "six")
        for group, stripes in GROUPS.items():
            for waves, price in ((1, 0.), (2, 0.), (3, 0.), (3, 4.)):
                results = {spec: optimize(*spec, law, waves, price)[0] for spec in sorted(set(stripes))}
                def avg(key):
                    return fsum(spec[0]*results[spec][key] for spec in stripes)/65
                rows.append(dict(shared=shared, grouping=group, backup_budget=waves, wave_price=price,
                                 first_backup={str(k): r["first_backup"] for (k, _), r in results.items()},
                                 mean_backup_waves=avg("backup_waves"), success=avg("success"),
                                 mean_shard_requests=6 * avg("block_attempts"),
                                 useful_blocks_per_1000_shard_requests=1000*avg("success")/(6*avg("block_attempts"))))
    return dict(schema="cell-demand-batches-v1", rows=rows, stored_shards=474, actual_operator_hours=0,
                pn5_qualified=False, scope="Analytic decision model. No live latency or transport evidence.")


if __name__ == "__main__":
    import json
    from pathlib import Path
    with Path("result.json").open("x") as f:
        json.dump(experiment(), f, indent=2, allow_nan=False)
        f.write("\n")
