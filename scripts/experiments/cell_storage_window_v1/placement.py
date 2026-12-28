"""Matched-storage retrieval with explicitly shared regional downtime.

Python 3 and NumPy. This fixed workload is a sensitivity analysis. It does
not connect to any peer or grant an availability or performance claim.
"""
from itertools import product
from math import comb, fsum

import numpy as np


GROUPS = {
    "shortened": [(10, 2)] * 6 + [(5, 2)],
    "balanced": [(10, 2)] * 2 + [(9, 2)] * 5,
    "narrow": [(5, 1)] * 9 + [(4, 1)] * 5,
    "pooled": [(65, 14)],
}
STATES = np.asarray(list(product((0, 1), repeat=9)), dtype=bool)


def tail(n, k, p):
    return min(1., fsum(comb(n, j)*p**j*(1-p)**(n-j) for j in range(k, n+1)))


def conditional(groups, positions):
    if sum(k for k, a in groups) != 65 or sum(a for k, a in groups) != 14:
        raise ValueError("unmatched data or parity budget")
    u = tail(positions, 4, .98)
    entire, cell, offered = 1., 0., 0.
    for k, a in groups:
        # One uniformly chosen data block. Try it directly, and if unreadable
        # ask for the entire rest of its stripe in parallel, with no retries.
        n = k + a
        entire *= tail(n, k, u)
        cell += k * (u + (1-u) * tail(n-1, k, u))
        offered += k * (1 + (1-u) * (n-1))
    return entire, cell/65, offered/65


def distribution(shared):
    """Three region bits, then two provider bits per region."""
    if not 0 <= shared <= .05:
        raise ValueError("invalid shared outage")
    # Site online probability under an available region. Product is .95.
    up = np.array([1-shared] * 3 + [.95/(1-shared)] * 6)
    initial = np.where(STATES, up, 1-up).prod(axis=1)
    sites = STATES[:, 3:].reshape(512, 3, 2) & STATES[:, :3, None]
    positions = {"three": 2*sites[:, :, 0].sum(axis=1), "six": sites.sum(axis=(1, 2))}
    return up, initial, positions


def advance(mass, up, rho):
    """Advance all column measures through nine independent two-state kernels."""
    if not 0 <= rho <= 1:
        raise ValueError("invalid persistence")
    for bit, p in enumerate(up):
        # The two rows of the reshaped axis correspond to off and on.
        v = mass.reshape(2**bit, 2, -1)
        redraw = (1-rho)*(v[:, 0] + v[:, 1])
        new = np.empty(v.shape, dtype=float)
        new[:, 0] = rho*v[:, 0] + (1-p)*redraw
        new[:, 1] = rho*v[:, 1] + p*redraw
        mass = new.reshape(mass.shape)
    return mass


def outcomes(shared, rho, requests=72):
    if type(requests) is not int or not 1 <= requests <= 10000 or not 0 <= rho <= 1:
        raise ValueError("invalid time window")
    up, initial, positions = distribution(shared)
    labels, cols = [], []
    for layout, counts in positions.items():
        for name, groups in GROUPS.items():
            labels.append((layout, name))
            cols.append(np.array([conditional(groups, j) for j in range(7)])[counts])
    rates = np.stack(cols, axis=1)
    one = (initial[:, None, None] * rates).sum(axis=0)
    success = rates[:, :, 0]
    mass = initial[:, None] * success
    for _ in range(requests - 1):
        mass = advance(mass, up, rho) * success
    complete = mass.sum(axis=0)
    return [dict(shared=shared, persistence=rho, layout=layout, grouping=group,
                 release_single=float(one[i, 0]), release_all=float(complete[i]),
                 demanded_block=float(one[i, 1]), mean_block_attempts=float(one[i, 2]),
                 mean_shard_requests=float(6 * one[i, 2]),
                 useful_blocks_per_1000_shard_requests=float(1000 * one[i, 1]/(6 * one[i, 2])))
            for i, (layout, group) in enumerate(labels)]


def study():
    return dict(schema="cell-storage-placement-sensitivity-v1", numpy=np.__version__,
                scope="Synthetic request counts and conditional probabilities. No live measurements.",
                actual_operator_hours=0, pn5_qualified=False, requests=72, shard_success=.98,
                aggregate_site_loss=.05, data_blocks=65, parity_blocks=14, stored_shards=474,
                groups=GROUPS, rows=[row for q in (0., .015, .03, .045, .05)
                                    for rho in (0., .9, .99) for row in outcomes(q, rho)])


if __name__ == "__main__":
    import json
    from pathlib import Path
    with Path("result.json").open("x") as f:
        json.dump(study(), f, indent=2, allow_nan=False)
        f.write("\n")
