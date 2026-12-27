"""Conditional household phase extension. No assumption of independence."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
from math import ceil, floor
from pathlib import Path

from client_calendar import Pattern, PATH, LAG, cells, check, compact, span


def bound(p, r, homes, full):
    check(0 < r <= p.capacity and homes > 0, "positive stable total")
    extra = (p.batch - 2 + homes) if full and p.batch > 1 else 0
    return (p.empty+1)*p.tick + F(homes-1+extra, r)


def synchronous(p, homes, theta, full):
    """Backlog at one period and peak wait in the second period's transmissions."""
    total = p.k * p.batch
    check(total % homes == 0, "integer household period")
    unit = p.capacity / homes
    deficit = 0
    for j in range(1, p.k+1):
        available = homes * floor(j * p.tick * unit + theta)
        deficit = max(deficit, j*p.batch - available)
    q = p.batch * ceil(F(deficit, p.batch)) if full else deficit
    # All gates from the next period onward serve p.batch regardless of phase.
    def oldest(j):
        rank = total - q + (j-1)*p.batch + 1
        return (ceil(F(rank, homes)) - theta) / unit
    peak = max(p.period + j*p.tick - oldest(j) for j in range(1, p.k+1))
    return q, peak


def swept(p, homes, full):
    r = p.capacity / homes
    waits = []
    carry = []
    for a, b in cells(p, r, p.slots):
        q, peak = synchronous(p, homes, a, full)
        waits.append((peak, peak + (b-a)/r))
        carry.append(q)
    lo, hi = span(waits)
    check(0 <= lo < hi <= bound(p, p.capacity, homes, full), "phase bound")
    return dict(carry=[min(carry), max(carry)], max_cut_wait_s=[str(lo), str(hi)],
                positive_supremum_s=str(hi+p.depth*p.tick+LAG),
                general_cut_bound_s=str(bound(p, p.capacity, homes, full)))


def collect():
    check(sha256((PATH/"HOUSEHOLDS.md").read_bytes()).hexdigest() ==
          "750c82d9a1e41f8e7fb09e1269484280f084dc113b7db9279aeab8539aa84948", "scope")
    return {
        name: {str(n): {label: swept(p, n, whole) for label, whole
                        in [("partial", False), ("full", True)]} for n in (1, 16, 256, 512)}
        for name, p in [("sparse", Pattern(10, 6)), ("interior", Pattern(74, 6)),
                        ("repeat", Pattern(80, 6)), ("open", Pattern(80, 0))]
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    opt = parser.parse_args()
    result = compact(collect())
    if opt.out:
        with opt.out.open("xb") as f:
            f.write(result)
    else:
        check(result == (PATH/"households.json").read_bytes(), "household result")
        print("checked synchronized households and conditional bounds")
