"""Independent explicit checks for length-aware audits and arbitrary pass rules."""
from fractions import Fraction as F
from itertools import product,combinations
from pathlib import Path
import json
import os
import unittest
import order_remainder as r

SAVED = json.loads(Path(__file__).with_name("order_remainder.json").read_bytes())


def enumerate_flags(entries):
    n = len(entries)
    totals = {d:[F(0)]*6 for d in r.a.DENOMS}
    lengths = [l for l,b in entries]
    for flags in product((0,1),repeat=n):
        k = sum(flags)
        h = sum(f*b for f,(_,b) in zip(flags,entries,strict=True))
        rest = [x for f,x in zip(flags,entries,strict=True) if not f]
        actual = sum(l if b else -2 for l,b in rest)
        floor = r.residual([l for l,_ in rest],k,h)
        old = r.a.bound(lengths,k,h)
        if floor<old:
            raise AssertionError("lower bound decreased")
        for d,z in totals.items():
            p = F((d-1)**(n-k),d**n)
            for j,t in enumerate([floor>0,floor>0 and actual<=0,actual<floor,
                                  actual if floor>0 else 0,floor>old,floor-old]):
                z[j] += p*t
    return totals


class Remainder(unittest.TestCase):
    def test_power(self):
        for n in range(7):
            for bits in product((0,1),repeat=n):
                entries = [(1+i%3,b) for i,b in enumerate(bits)]
                hist = [[w,entries.count((w,0)),entries.count((w,1))] for w in sorted(set(z[0] for z in entries))]
                actual = r.evaluate(hist)
                for d,sums in enumerate_flags(entries).items():
                    row = actual["rates"][str(d)]
                    self.assertEqual([F(row[z]) for z in ("pass_rate","false_pass","noncoverage",
                                                          "admitted_value","strict","expected_bound_gain")],sums)

    def test_all_rules_on_two_items(self):
        # -1 is unexamined. A nonempty support is any collection of passing transcripts.
        records = list(product((-1,0,1),repeat=2))
        for mask in range(1,1<<len(records)):
            gate = [obs for j,obs in enumerate(records) if mask>>j&1]
            example = min(gate,key=lambda obs:obs.count(1))
            labels = tuple(int(z==1) for z in example)
            compatible = [obs for obs in gate if all(z<0 or z==y for z,y in zip(obs,labels,strict=True))]
            self.assertIn(example,compatible)
            for obs in compatible:
                self.assertFalse(any(z<0 and y==1 for z,y in zip(obs,labels,strict=True)))

    def test_direct_receipts(self):
        for n in range(8):
            universe = [i%4+1 for i in range(n)]
            for num in range(n+1):
                good = universe[:num]
                a,b = r.needed(n,good)
                success = [[r.known(n,subset)>0 for subset in combinations(good,j)] for j in range(num+1)]
                self.assertEqual(a,next((j for j,g in enumerate(success) if any(g)),None))
                self.assertEqual(b,next((j for j,g in enumerate(success) if all(g)),None))
        with self.assertRaises(ValueError):
            r.known(1,[2,3])
        with self.assertRaises(ValueError):
            r.residual([0],1,0)

    def test_hypothetical(self):
        lengths = [2]*4+[3]*8+[4]*41+[6]*2
        self.assertEqual(r.witness_for_actual_lengths(lengths),SAVED["hypothetical"])
        self.assertEqual(SAVED["hypothetical"],dict(checked=4,observed_hits=4,lower=28,remaining_failure=-102))
        self.assertEqual(SAVED["direct_limits"],[19,21])
        self.assertEqual(SAVED["population"],2**55)
        self.assertFalse(SAVED["target_met"])
        self.assertGreater(F(SAVED["rates"]["2"]["admitted_value"]),0)

    @unittest.skipUnless(os.getenv("HANDOFF_DIR"),"Hepta receipts")
    def test_inputs(self):
        self.assertEqual(r.report(os.environ["HANDOFF_DIR"]),SAVED)


if __name__=="__main__":
    unittest.main()
