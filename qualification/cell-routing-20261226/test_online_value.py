from copy import deepcopy
from fractions import Fraction as F
from itertools import combinations,permutations,product
from math import factorial
import os
from pathlib import Path
import tempfile
import unittest

import online_value as ov


def exhaustive(v,n,m):
    roles = [1]*n+[2]*m
    total = [0,0]
    for order in permutations(range(n+m)):
        mask = 0
        for j in order:
            after = mask|roles[j]
            total[roles[j]-1] += v[after]-v[mask]
            mask = after
    return [F(x,factorial(n+m)) for x in total]


def every_line(v,n,m):
    # All 2^(n+m) labelled subsets before collapsing duplicate linear forms.
    forms = set()
    for members in product((0,1),repeat=n+m):
        p,q = sum(members[:n]),sum(members[n:])
        role = int(p>0)+2*int(q>0)
        forms.add((F(q,m)-F(p,n),v[role]-v[3]*F(q,m)))
    return forms


def min_max(v,n,m):
    lines = every_line(v,n,m)
    cuts = {F(0),F(v[3])}
    for (a,b),(c,d) in combinations(lines,2):
        if a!=c and 0<=(x:=(b-d)/(c-a))<=v[3]:
            cuts.add(x)
    return min(max(a*x+b for a,b in lines) for x in cuts)


class Allocation(unittest.TestCase):
    def test_permutations_and_subsets(self):
        for n,m in product(range(1,4),repeat=2):
            for v in ((0,0,149,256),(0,53,43,101),(0,6,5,8),(0,0,0,0)):
                self.assertEqual(exhaustive(v,n,m),ov.allocation(v,n,m)["random"])
                self.assertEqual(min_max(v,n,m),ov.radius(v,n,m)[0])

    def test_symmetry_of_roles(self):
        for n,m in ((10,14),(13,3),(1,6),(2,2)):
            x = ov.price((0,0,149,256),n,m)
            y = ov.price((0,149,0,256),m,n)
            for key in ("random","grouped","exit"):
                self.assertEqual(x[key],y[key][::-1])
            for key in ("min_gap","random_gap","grouped_gap","half_loss_scenario"):
                self.assertEqual(x[key],y[key])

    def test_same_services_at_risk(self):
        v = (0,0,149,256)
        for n,m in product((1,2,3),repeat=2):
            values = []
            for flags in product((0,1),repeat=n+m):
                k = int(any(flags[:n]))+2*int(any(flags[n:]))
                values.append(v[k])
            self.assertEqual(ov.survive(v,n,m),(
                F(values.count(256),len(values)),F(sum(values),len(values))))

    def test_limits(self):
        for v,n,m in (((0,1,2,-1),1,1),((1,2,3,4),1,1),((0,1,2,3),0,2)):
            with self.assertRaises(ValueError):
                ov.radius(v,n,m)


class Source(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = Path(os.environ["TICKETS"])
        cls.docs = ov.source(cls.folder)

    def test_published_receipt(self):
        result = ov.analyze(self.docs)
        self.assertEqual(len(result["streams"]),32)
        for x in result["panels"].values():
            for j,h in enumerate(x["full_price_ceiling"]):
                if h is not None:
                    cost = [0,0]
                    cost[j] = h
                    values = ov.gains(x["rates"],*cost)
                    self.assertEqual(values[3],max(values))
                    cost[j] += F(1,10**9)
                    values = ov.gains(x["rates"],*cost)
                    self.assertLess(values[3],max(values))
        path = Path(__file__).with_name("online_value.json")
        self.assertEqual((ov.render(result)+"\n").encode(),path.read_bytes())

    def test_source_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            for f in ov.PINS:
                (dest/f).write_bytes((self.folder/f).read_bytes())
            for f in ov.PINS:
                raw = (dest/f).read_bytes()
                (dest/f).write_bytes(raw+b" ")
                with self.assertRaisesRegex(ValueError,"upstream bytes"):
                    ov.source(dest)
                (dest/f).write_bytes(raw)

    def test_changed_replay_after_parsing(self):
        for what in ("counts","bits","trace","pairing","missing"):
            d = deepcopy(self.docs)
            z = d["online_lattice"]["tests"]["long"]
            row = next(iter(z["summary"].values()))
            if what=="counts":
                row[0][6] += 1
            elif what=="bits":
                row[1] = "0"+row[1]
            elif what=="trace":
                row[2] = "unreadable"
            elif what=="pairing":
                z["ids"] = "0"*64
            else:
                z["summary"].popitem()
            with self.assertRaises(ValueError):
                ov.lattice(d)

    def test_semantic_rejections(self):
        known,_ = ov.lattice(self.docs)
        for which in ("multiple","level","missing","slot","unbound"):
            d = deepcopy(self.docs)
            rows = d["online_sources"]["541_1_0"]
            one = next(x for x in rows if x)
            if which=="multiple":
                one.extend(one)
            elif which=="level":
                one[0][1] -= 1
            elif which=="missing":
                one.clear()
            elif which=="slot":
                rows.reverse()
            else:
                d["online_sources"]["541_1_8"] = rows
            with self.assertRaises(ValueError):
                ov.counts(d,known)


if __name__=="__main__":
    unittest.main()
