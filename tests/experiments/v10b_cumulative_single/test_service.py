"""Independent algebra, SQLite lifecycle, receipts and optional full source replay."""
import argparse
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import sys
import tempfile
import unittest

from service import (ARMS,add,campaign,compact,digest,effective,label,project,FEATURE,SCORE,CARRY)
from verify import HERE,compare

ROOT=None


class Algebra(unittest.TestCase):
    def test_switch_equivalence(self):
        matrices=[((2,-1),(-1,1),(1,0)),((-1,1),(1,1),(1,-2))]
        choices=[(i,1) for i in (-1,0,1)]
        cases=ties=switches=0
        for stream in product(choices,repeat=5):
            for route in product((0,1),repeat=5):
                total=(0,0)
                for i,(x,k) in enumerate(zip(stream,route,strict=True)):
                    w=matrices[k]
                    total=add(total,x)
                    direct=tuple(sum(sum(a*b for a,b in zip(item,row,strict=True))
                                     for item in stream[:i+1]) for row in w)
                    fast=project(w,total)
                    self.assertEqual(fast,direct)
                    self.assertEqual(label(fast),direct.index(max(direct)))
                    ties+=fast.count(max(fast))>1
                    switches+=i>0 and route[i-1]!=k
                    cases+=1
        self.assertEqual((cases,switches),(38880,15552))
        self.assertGreater(ties,0)

    def test_storage_ranges(self):
        maximum=32768*8
        self.assertEqual(CARRY.unpack(CARRY.pack(*([maximum]*257))),(maximum,)*257)
        bound=maximum*257*2*32767
        self.assertEqual(SCORE.unpack(SCORE.pack(bound,-bound,0)),(bound,-bound,0))
        self.assertEqual((FEATURE.size,CARRY.size,SCORE.size),(257,1028,24))

    def test_persistent_pair(self):
        def static(sign):
            zero=[[0]*257 for _ in range(3)]
            w=[[sign]+[0]*256,[-sign]+[0]*256,[0]*257]
            return dict(router=zero,deltas=[zero]*3,base=w)
        def ordinary(m,items):
            return [label(project(effective(m),x)) for x in items]
        models=[[static(1),static(-1)]]
        rows=[[0,j,0,str(j),[1 if j%3 else -1]+[0]*255+[8]] for j in range(18)]
        seen={}
        for arm in ARMS:
            with tempfile.TemporaryDirectory(dir=HERE,prefix="tiny-") as fresh:
                seen[arm]=campaign(Path(fresh),arm,models,ordinary,rows,interval=8)
            t=seen[arm]["counts"]
            self.assertEqual((t["accepted"],t["duplicates"],t["audit_receipts"]),(18,8,42))
        self.assertEqual(seen["scan"]["receipt"],seen["sum"]["receipt"])
        self.assertEqual(seen["run"]["receipt"],seen["carry"]["receipt"])
        self.assertEqual(seen["scan"]["counts"]["migration_reads"],24)
        self.assertEqual(seen["sum"]["counts"]["migration_projections"],2)
        self.assertNotEqual(seen["sum"]["receipt"],seen["reset"]["receipt"])


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=json.loads((HERE/"outcomes.json").read_bytes())
        cls.measured=json.loads((HERE/"observations.json").read_bytes())

    def test_readback(self):
        self.assertEqual(digest((HERE/"outcomes.json").read_bytes()),
                         "611f3ac6f1848ef8d44b08f437225d4eb8de30db44ad494c091e2bde15ce293f")
        self.assertEqual(digest((HERE/"observations.json").read_bytes()),
                         "5f4865dbb88f432ac76d267ac3c821c1d55b2e6223e4a2cac2bd7c6aecee59e4")
        review=compare(self.measured,self.data)
        self.assertEqual(review["scan_input_bytes"],3664*257)
        self.assertEqual(self.data["outcomes"][1],self.data["outcomes"][2])
        self.assertEqual(self.data["outcomes"][5],self.data["outcomes"][6])

    def test_metrics(self):
        from collect import metrics
        held=[]
        for name,files in self.data["files"].items():
            self.assertEqual(metrics(files),self.data["metrics"][name])
            if name.startswith("outer-"):
                held.extend(files)
            for row in files:
                self.assertEqual(row[3],row[4])
                self.assertEqual(row[7],row[8])
                self.assertTrue(all(0<=v<=row[0] for v in row[1:]))
                if row[0]==1:
                    self.assertEqual(set(row[1:]),{row[1]})
        self.assertEqual(metrics(held),self.data["metrics"]["held"])
        self.assertEqual(sum(r[1] for r in held),128)
        self.assertEqual(sum(r[3]>r[2] for r in held),28)
        self.assertEqual(sum(r[3]<r[2] for r in held),6)
        self.assertEqual(sum(r[3]-r[2] for r in held),178)
        self.assertEqual(sum(r[7]-r[6] for r in held),70)

    def test_full(self):
        if ROOT is None:
            self.skipTest("--repo restores the full original training and integer reference")
        from collect import build
        fixture,observed=build(ROOT)
        self.assertEqual(compact(observed),compact(self.data))
        self.assertEqual(digest(compact(fixture)),self.measured["source"])
        raw=fixture["history"]
        self.assertEqual(len(raw),1962)
        self.assertEqual([len({r[0] for r in raw[:n]}) for n in (512,1024,1536,1962)][-1],258)
        self.assertEqual(sum(len({r[0] for r in raw[:n]}) for n in (512,1024,1536,1962)),
                         self.measured["trials"][0]["counts"]["audit_progress"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path)
    args,flags=p.parse_known_args()
    ROOT=args.repo.resolve() if args.repo else None
    unittest.main(argv=[sys.argv[0],*flags])
