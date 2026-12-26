import copy
from itertools import product
from pathlib import Path
import unittest

from analyze import (SHAPES, check, formula, load, objects, observed,
                     predict, schedule, unique)


class Updates(unittest.TestCase):
    def setUp(self):
        self.rows = load(Path(__file__).with_name("observed.jsonl"))

    def test_all_arms(self):
        check(self.rows)
        for args, row in zip(schedule(), self.rows, strict=True):
            self.assertEqual(observed(row)["combined"], formula(*args[:3]))

    def test_cache_identity_and_assignment(self):
        for k, d in product((1,4,16),(1,2)):
            groups, cells, stripes = [predict(s,k,d,0,p) for p,s in enumerate(SHAPES)]
            self.assertEqual(len({r["target"] for r in (groups,cells,stripes)}), 1)
            extra = [r["cache"][0]-groups["cache"][0] for r in (cells,stripes)]
            self.assertEqual(extra, [1358*k, 1028*k + 330*min(3,k)])
            for n in range(3):
                # Deterministic cyclic placement and every possible single omission.
                ranges = [list(range(i,k,3)) for i in range(min(3,k))]
                live = [j for i,chunk in enumerate(ranges)
                        if {i,(i+1)%3} - {n} for j in chunk]
                self.assertEqual(sorted(live), list(range(k)))
                if k >= 3:
                    owned = [j for i,chunk in enumerate(ranges)
                             if n in {i,(i+1)%3} for j in chunk]
                    self.assertLess(len(owned),k)
                    self.assertLessEqual(len(owned),(2*k+2)//3)
            self.assertEqual(sum(map(len,objects("Stripe",k))), 1028*k)

    def test_constrained_minimum(self):
        # One missing provider per object. To exclude a single complete
        # holder the omissions must collectively hit all three providers.
        self.assertEqual([sum(len(set(seq)) == 3 for seq in product(range(3),repeat=n))
                          for n in (1,2,3)], [0,0,6])
        for k,d in product(range(3,17),(1,2)):
            self.assertEqual(formula("Stripe",k,d), 1028*k+3*(358+42908*d))
            self.assertLessEqual(max(map(len,objects("Stripe",k))),16384)
            self.assertLessEqual(formula("Stripe",k,d), formula("Component",k,d))

    def test_suite_readbacks(self):
        def without_clocks(rows):
            check(rows)
            result = copy.deepcopy(rows)
            for row in result:
                del row["announce_ns"]
                for r in row["reads"]:
                    del r["ns"]
            return result

        initial = without_clocks(self.rows)
        for file in ("first_suite.jsonl", "repeat.jsonl"):
            self.assertEqual(without_clocks(load(Path(__file__).with_name(file))),initial)

    def test_order_and_cost_boundaries(self):
        for d in (1,2):
            for k, winner in [(4,"Group"),(16,"Stripe")]:
                order = sorted(SHAPES, key=lambda s:formula(s,k,d))
                self.assertEqual(order[0],winner)
            self.assertEqual(formula("Stripe",1,d),formula("Component",1,d))
        self.assertEqual(formula("Stripe",16,1),146246)
        self.assertEqual(formula("Component",16,2),1395232)

    def test_consistency(self):
        with self.assertRaises(ValueError):
            unique([("d",1),("d",1)])
        for key in ("shape","k","d","target","image","announce","reads","service","cache","announce_ns"):
            rows = copy.deepcopy(self.rows)
            value = rows[0][key]
            if isinstance(value,list):
                value.pop()
            else:
                rows[0][key] = False
            with self.subTest(key=key), self.assertRaises(ValueError):
                check(rows)
        for offset in (1,2):
            rows = copy.deepcopy(self.rows)
            rows[1]["reads"][0]["calls"][0][offset][1] += 1
            with self.assertRaises(ValueError):
                check(rows)
        for bad in (self.rows[:-1], self.rows[1:]+self.rows[:1]):
            with self.assertRaises(ValueError):
                check(bad)


if __name__ == "__main__":
    unittest.main()
