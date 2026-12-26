"""Independent batch, prefix, finite cost and funding-slot checks."""
from functools import lru_cache
from itertools import product
import json
import unittest

import accounting as a
import terms


@lru_cache(None)
def batches(width):
    """Choose any subset of the seven gaps as block boundaries."""
    groups = []
    for mask in range(128):
        cuts = [0] + [i+1 for i in range(7) if mask & (1 << i)] + [8]
        blocks = tuple(zip(cuts, cuts[1:]))
        if all(y-x <= width for x, y in blocks):
            groups.append(blocks)
    return groups


def batch_oracle(owners, price, width, opening, delay):
    # Find the index of the last earlier acceptance each fee depends on.
    # A batch cannot borrow against an acceptance in that same batch.
    deps = {}
    for i, j in enumerate(owners):
        need = owners[:i+1].count(j) * 343 - opening[j]
        if need <= 0:
            continue
        for k in range(i):
            if owners[k] == j:
                need -= price  # The final whole-version payment cannot precede a fee.
                if need <= 0:
                    deps[2*i] = 2*k + 1
                    break
        if need > 0:
            return None
    best = None
    for grouping in batches(width):
        times = []
        for start, stop in grouping:
            height = times[-1] + 1 if times else 16
            for t in range(start, stop):
                dep = deps.get(t)
                if dep is not None:
                    if dep >= start:
                        break
                    height = max(height, times[dep] + 7 + delay)
            else:
                times.extend([height] * (stop-start))
                continue
            break
        if len(times) == 8 and (best is None or times[-1] < best):
            best = times[-1]
    return best


def literal(owners, p, width, policy, d):
    """Step through signed order with independent book balances."""
    balances = [0]*(max(owners)+1)
    low = balances.copy()
    held = []
    for t in range(8):
        h = 16 + t//width
        for available, j, amount in held:
            if available <= h:
                balances[j] += amount
        held = [v for v in held if v[0] > h]
        j = owners[t//2]
        if t % 2:
            wait = {"ordered": 0, "prior_block": 1, "confirmed": 7+d}[policy]
            held.append((h+wait, j, 400 if t == 7 else p))
        else:
            balances[j] -= 343
            low[j] = min(low[j], balances[j])
    return tuple(-v for v in low)


class ProviderTerms(unittest.TestCase):
    def test_all_observations_and_snapshots(self):
        data = json.dumps(terms.run(), sort_keys=True, indent=2) + "\n"
        self.assertEqual(data.encode(), (terms.HERE / "result.json").read_bytes())
        output = json.loads(data)
        self.assertEqual(output["native_payment_records"]["counts"]["post_service_block_end_snapshots"], 366)
        self.assertEqual(output["funding_only_records"]["admitted_by_height"]["7"], 8)
        demo = output["synthetic_evaluation_without_external_payment"]
        self.assertEqual(demo["no-update"]["conditional_base"], 7)
        self.assertEqual(demo["unknown"]["decision"], None)
        self.assertTrue(demo["unknown"]["reserved"])

    def test_all_partitions_and_joint_floor(self):
        groups = list(a.partitions())
        self.assertEqual(len(set(groups)), 15)
        self.assertEqual([sum(max(x)==j for x in groups) for j in range(4)], [1, 7, 6, 1])
        self.assertEqual([sum(min(a.net(x, p)) >= 0 for x in groups) for p in a.PRICES],
                         [0, 0, 1, 1, 15, 15, 15])
        self.assertEqual(a.floor(a.SINGLE, (0,)), 324)
        self.assertEqual(a.floor(a.SINGLE, (1,)), 325)
        self.assertEqual(a.floor(a.SPLIT, (0, 0, 0, 57)), 343)
        self.assertIsNone(a.floor(a.SPLIT, (0, 0, 0, 58)))

    def test_integer_cost_edges(self):
        for owners in a.partitions():
            for costs in product((0, 1, 57, 58), repeat=max(owners)+1):
                value = a.floor(owners, costs)
                # Revenue is monotone in the member denomination for each account.
                def covers(p):
                    return all(v >= cost for v, cost in zip(a.net(owners, p), costs))
                if value is None:
                    self.assertFalse(covers(10**9))
                    self.assertNotIn(owners[-1], owners[:3])
                    self.assertGreater(costs[owners[-1]], 57)
                else:
                    self.assertTrue(covers(value))
                    self.assertFalse(covers(value-1))

    def test_all_prefix_policies_and_no_topup(self):
        for owners, p, w, d in product(a.partitions(), a.PRICES, a.WIDTHS, a.DELAYS):
            for policy in ("ordered", "prior_block", "confirmed"):
                self.assertEqual(a.required(owners, p, a.packed(w), policy, d),
                                 literal(owners, p, w, policy, d))
            low = literal(owners, p, w, "ordered", d)
            for owner in range(len(low)):
                below = tuple(m - int(j == owner) for j, m in enumerate(low))
                self.assertIsNone(a.earliest(owners, p, w, below, d))

    def test_all_batch_splits(self):
        checks = 0
        for owners, p, w, d in product(a.partitions(), a.PRICES, a.WIDTHS, a.DELAYS):
            for policy in ("ordered", "confirmed"):
                funds = literal(owners, p, w, policy, d)
                target = batch_oracle(owners, p, w, funds, d)
                self.assertEqual(a.earliest(owners, p, w, funds, d)[-1], target)
                checks += 1
        self.assertEqual(checks, 3360)

    def test_integer_frontier(self):
        # Scan every possible pooled opening for the neutral denomination.
        for w, d in product(a.WIDTHS, a.DELAYS):
            exact = []
            for cash in range(1373):
                observed = a.earliest(a.SINGLE, 324, w, (cash,), d)
                if observed is None or observed[-1] >= 50:
                    continue
                end = observed[-1]+6+d
                if not exact or end < exact[-1][1]:
                    exact.append([cash, end])
                    for opening in (cash, cash-1):
                        oracle = batch_oracle(a.SINGLE, 324, w, (opening,), d)
                        selected = a.earliest(a.SINGLE, 324, w, (opening,), d)
                        self.assertEqual(oracle, selected and selected[-1])
            self.assertEqual(a.frontier(324, w, d), exact)
            if d == 0:
                self.assertEqual(next(c for c, t in exact if t <= 35), 724)
                self.assertEqual(exact[-1], [1372, 15+8//w+6])

    def test_funding_slots_and_delay(self):
        by14, by7 = [], []
        for d in range(9):
            times = []
            for q, s, m in product(range(1, 5), range(4), range(4)):
                # Realize discrete inclusion slots, then apply observation lag independently.
                slots = [h for h in range(1, 41) for _ in range(q)]
                initial = slots[:4+s]
                reveal = initial[3] + 6 + d
                extras = [h for h in slots if h > reveal][:max(0, m-s)]
                times.append((initial+extras)[3+m] + 6 + d)
                self.assertEqual(a.funded_height(q, s, m, d), times[-1])
            by14.append(2*sum(t <= 14 for t in times))
            by7.append(2*sum(t <= 7 for t in times))
        self.assertEqual(by14, [92, 80, 78, 74, 68, 58, 46, 8, 0])
        self.assertEqual(by7, [8]+[0]*8)

    def test_costs_are_nonnegative_and_explicit(self):
        for bad in ((-1,), (False,), (), (None,)):
            with self.assertRaises(ValueError):
                a.floor(a.SINGLE, bad)
        with self.assertRaises(ValueError):
            a.earliest(a.SINGLE, 324, 8, (400,), -1)


if __name__ == "__main__":
    unittest.main()
