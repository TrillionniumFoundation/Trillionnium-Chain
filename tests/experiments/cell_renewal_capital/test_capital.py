"""Independent rolling cash books for the recurring-term calculations."""
from collections import Counter, defaultdict
from itertools import product
import json
import unittest

import capital as c
import rotate
import verify


def trace(w, groups, batch=None, delay=0, p=324, group=False, table=None, rolling=False):
    """Schedule explicit blocks. No periodic formulas or capital.py events."""
    operators = 4 if table is not None else 1
    flows = defaultdict(Counter)
    commands = Counter()
    live = Counter()
    for term in range(groups):
        base = term*9
        for i, amount in enumerate((p, p, p, 400)):
            flows[base+1][0] -= 419+amount
            flows[base+21][-1] += 419
            commands[base+1] += 1
            live[base+1] += 1
        admit = []
        for t in range(8):
            slot = base+16+t//w
            commands[slot] += 1
            admit.append(slot)
        for i, amount in enumerate((p, p, p, 400)):
            receipt, accept = admit[2*i:2*i+2]
            account = 1 + (table[term % 4].index(i) if table else 0)
            flows[receipt][account] -= 343
            flows[accept][0] -= 343
            ready = admit[-1] if group else accept
            flows[ready+7][account] += amount
            flows[receipt+20][-1] += 343
            flows[accept+20][-1] += 343
            live[accept] -= 1
        if batch and (term+1) % batch == 0:
            h = admit[-1]+7+delay
            commands[h] += 1
            flows[h][-1] -= 4420*batch+299
            flows[h+20][-1] += 299
            flows[h+7][0] += 4420*batch
    balance = Counter()
    opening = Counter()
    outstanding = high = 0
    # In rolling mode stop just before the next cohort would start. There
    # are no later funding fees in a real finite shutdown.
    end = groups*9 if rolling else max(flows)
    for h in range(1, end+1):
        outstanding += live[h]
        high = max(high, outstanding)
        for key, change in flows[h].items():
            balance[key] += change
            opening[key] = max(opening[key], -balance[key])
    if (outstanding and not rolling) or high > 12 or max(commands.values()) > 9:
        raise AssertionError("calendar envelope")
    ids = (0, *range(1, operators+1), -1)
    return tuple(opening[i] for i in ids), tuple(balance[i] for i in ids)


class Renewal(unittest.TestCase):
    def test_manifest_measurements_and_reproduction(self):
        expected = (verify.HERE/"result.json").read_bytes()
        self.assertEqual((json.dumps(verify.run(), sort_keys=True, indent=2)+"\n").encode(), expected)

    def test_no_refill_all_prices(self):
        for w, p in product(c.WIDTHS, (200, 323, 324, 325, 343, 344, 400)):
            opening, final = trace(w, 16, p=p)
            out = c.finite_groups(p, w)
            self.assertEqual(opening, tuple(out["repeated_opening"]))
            self.assertEqual(final, tuple(16*n for n in out["per_term"]))
            limit = out["sponsor_full_terms_without_income"]
            debit = -out["per_term"][0]
            self.assertLessEqual(limit*debit, 10_000_000)
            self.assertGreater((limit+1)*debit, 10_000_000)
            self.assertIsNone(c.periodic_float(c.service(w, price=p)[0], 9))

    def test_nonnegative_surplus_conditions(self):
        self.assertEqual(c.net(324, 4420), (0, 0, 0))
        for trial in (c.net(324, 4420, provider_cost=1), c.net(324, 4420, producer_cost=1),
                      c.net(324, 4420, fees_retained=4419), c.net(323, 4417), c.net(325, 4420)):
            self.assertLess(min(trial), 0)
        self.assertEqual(c.net(343, 4420), (-57, 57, 0))

    def test_finite_minimum_and_steady_state(self):
        # Literal event expansion for varied phases, duplicate heights and nonzero drift.
        for changes in product((-2, -1, 0, 1, 3), repeat=3):
            for step in (1, 3, 9):
                events = list(zip((1, 7, 9), changes))
                for runs in (1, 2, 17):
                    cash = Counter()
                    for t in range(runs):
                        for h, v in events:
                            cash[t*step+h] += v
                    level = low = 0
                    for h in sorted(cash):
                        level += cash[h]
                        low = min(low, level)
                    self.assertEqual(c.periodic_float(events, step, runs), -low)
                # The recurring stream continues beyond the last opening.
                seen = [sum(v for k in range(20) for h, v in events if k*step+h <= t)
                        for t in range(14)]
                bound = None if sum(changes) < 0 else -min(seen)
                self.assertEqual(c.periodic_float(events, step), bound)

    def test_delay_frontier(self):
        for w, b, lifetime in product(c.WIDTHS, c.BATCHES, (None, 24)):
            options = []
            for d in range(25):
                opening, final = trace(w, 24, b, d, rolling=lifetime is None)
                if lifetime is not None:
                    self.assertEqual(final, (0, 0, 0))
                    self.assertEqual(opening[-1], c.terminal(w, b, d, lifetime))
                self.assertEqual(c.vector(w, b, d, lifetime), opening)
                options.append((d, *opening))
            exact = []
            for d, s, p, m in options:
                dominated = any(ss <= s and mm <= m and (ss < s or mm < m or dd < d)
                                for dd, ss, _, mm in options)
                if not dominated:
                    exact.append((d, s, p, m))
            self.assertEqual(c.choices(w, b, lifetime), exact)
            self.assertEqual(exact[-1][-1], (0 if lifetime is None else 299*((19//(9*b))+1)))
            self.assertEqual(c.policy(w, b, lifetime)["min_sum"], min(sum(row[1:]) for row in options))

    def test_finite_stop_is_not_rolling(self):
        self.assertEqual(c.vector(1, 1, 0), (15279, 1429, 3337))
        self.assertEqual(c.vector(1, 1, 0, 24), (15279, 1429, 5013))
        for w, b, d, n in product(c.WIDTHS, c.BATCHES, (0, 3, 12, 13, 21), (1, 2, 4)):
            opened, settled = trace(w, b*n, b, d)
            self.assertEqual(settled, (0, 0, 0))
            self.assertEqual(c.vector(w, b, d, b*n), opened)
            self.assertEqual(c.terminal(w, b, d, b*n), opened[-1])

    def test_credit_order_and_gap(self):
        for w, expected in zip(c.WIDTHS, ((1429, 2401, 20), (1372, 1715, 16),
                                          (1372, 1372, 14), (1372, 1372, 13))):
            facts = c.renewal(w)
            self.assertEqual((facts["provider_individual"], facts["provider_group"],
                              facts["uncovered_heights_if_serial"]), expected)
            for group in (False, True):
                self.assertEqual(trace(w, 16, group=group)[0][1], expected[int(group)])

    def test_four_role_balances(self):
        counts = Counter()
        fair = []
        for table in rotate.table_rows():
            totals = tuple(sum((-19, -19, -19, 57)[x] for x in roles) for roles in zip(*table))
            self.assertEqual(sum(totals), 0)
            counts[min(totals) >= 0] += 1
            if all(sorted(row) == [0, 1, 2, 3] for row in zip(*table)):
                fair.append(table)
        # Once the initial holder is fixed, whole-version assignment has 3!
        # choices. Each later term independently permutes three member roles.
        self.assertEqual((sum(counts.values()), counts[True], len(fair)),
                         (24**3, 6*6**3, 24))
        for table, w, group in product(fair, c.WIDTHS, (False, True)):
            balances, final = trace(w, 16, 1, 0, group=group, table=table)
            self.assertEqual(final, (0,)*6)
            model = tuple(rotate.account(w, roles, group) for roles in zip(*table))
            self.assertEqual(balances[1:-1], model)

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            c.net(324, fees_retained=4421)
        with self.assertRaises(ValueError):
            c.return_schedule(2, 1, -1)
        with self.assertRaises(ValueError):
            c.periodic_float([(1, -3)], 0)
        with self.assertRaises(ValueError):
            c.service(3)


if __name__ == "__main__":
    unittest.main()
