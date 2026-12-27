"""Explicit pilot subsets and exact decision-completion checks."""
import argparse
from fractions import Fraction as F
from itertools import product,combinations
import json
from pathlib import Path
import sys
import unittest

from fit_prefix import HERE,compact,digest,distance
from pilot_order import completion,permutations,apply
from replay_prefix import run

ROOT=None


class Pilot(unittest.TestCase):
    def test_all_small_completions(self):
        q=[2,5,1]
        for size in range(1,6):
            for past in range(size+1):
                for x in range(past+1):
                    prefix=[x,past-x,0]
                    direct=[]
                    for suffix in product(range(len(q)),repeat=size-past):
                        counts=[prefix[i]+suffix.count(i) for i in range(len(q))]
                        direct.append(distance(counts,q))
                    self.assertEqual(completion(prefix,q,size),[min(direct),max(direct)])

    def test_pilot_sets(self):
        for n in range(3,9):
            files=[[i%3,i+1,F(i%4,3),F((i+2)%4,3),F(1,4),F(i,8)] for i in range(n)]
            for k in range(1,n+1):
                for threshold in (F(0),F(1,3),F(1)):
                    limits=permutations(files,[1,1,1],threshold,k)
                    direct=[]
                    for opening in combinations(range(n),k):
                        ordered=[files[i] for i in opening]+[f for i,f in enumerate(files) if i not in opening]
                        direct.append(apply(ordered,[1,1,1],threshold,k))
                    self.assertEqual(limits["sets"],len(direct))
                    self.assertEqual(limits["enabled"],sum(d["enabled"] for d in direct))
                    for j,arm in enumerate(limits["bounds"]):
                        values=[t["actual"][j]["stream"] for t in direct]
                        self.assertEqual((arm["minimum"],arm["maximum"],arm["mean"]),
                                         (min(values),max(values),sum(values)/len(values)))
                        mean=sum(t["actual"][j]["buffered"] for t in direct)/len(direct)
                        self.assertEqual(mean,arm["buffered_mean"])

    def test_short_input(self):
        rows=[[0,9,F(1),F(0),F(0),F(0)]]
        self.assertFalse(apply(rows,[1,0],F(0),2)["enabled"])
        self.assertEqual(permutations(rows,[1,0],F(0),2)["enabled"],0)


class Archived(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=json.loads((HERE/"results.json").read_bytes())

    def test_pilot_hold(self):
        self.assertEqual(digest((HERE/"results.json").read_bytes()),
                         "9464fb07d20ec7413a71899a50eccddbd9d1a51c1ece2a44dae19bc75969633c")
        t=self.data["trials"]["transfer"]
        self.assertEqual(t["whole_counts"][5],6)
        self.assertGreater(F(19,26)-F(6,20),F(141,806))
        self.assertEqual(t["orders"]["enabled"],0)
        self.assertEqual(t["orders"]["sets"],10015005)
        for arm in t["actual"]:
            self.assertEqual(arm["fallback"],arm["stream"])
            self.assertEqual(arm["stream"],arm["buffered"])
        self.assertFalse(self.data["blind"] or self.data["release"])

    def test_bounds(self):
        for trial in self.data["trials"].values():
            self.assertEqual(trial["enabled"],trial["decision"]["enabled"])
            self.assertLessEqual(trial["decision"]["waiting"],trial["waiting"])
            for arm,result in zip(trial["actual"],trial["orders"]["bounds"],strict=True):
                self.assertLessEqual(F(*result["minimum"]),F(*arm["stream"]))
                self.assertGreaterEqual(F(*result["maximum"]),F(*arm["stream"]))
                self.assertEqual(arm["buffered"],trial["running"] if trial["enabled"] else arm["fallback"])

    def test_full(self):
        if ROOT is None:
            self.skipTest("supply --repo for full replay")
        self.assertEqual(compact(run(ROOT)),compact(self.data))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path)
    args,flags=p.parse_known_args()
    ROOT=args.repo.resolve() if args.repo else None
    unittest.main(argv=[sys.argv[0],*flags])
