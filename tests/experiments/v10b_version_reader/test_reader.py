"""Offline adjudication plus optional fresh materialization of the public fixtures."""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import tempfile
import unittest

from check_reader import read,compare
from reader_plan import HERE,CASES,encode,expected,schedule

REPO=None


class Offline(unittest.TestCase):
    def test_trace_totals(self):
        counts=[]
        for mode in ("row","full","initial","batch1"):
            shapes=expected(mode)
            self.assertEqual(len(shapes),29)
            self.assertEqual(sum(sum(q[0]) for q in shapes),390)
            self.assertTrue(all(sum(b)<=sum(a) for a,b in shapes))
            counts.append([sum(len(b) for a,b in shapes),sum(sum(b) for a,b in shapes)])
        self.assertEqual(counts,[[390,390],[29,390],[22,375],[79,331]])

    def test_order(self):
        for case in range(8):
            slots=[]
            orders=[]
            for block in range(8):
                for index,(k,labels) in enumerate(schedule(block)):
                    if case==k:
                        slots.append(index)
                        orders.append(labels)
                        self.assertEqual(sum(j for j,c in enumerate(labels) if c=="B"),3)
            self.assertEqual(sorted(slots),list(range(8)))
            self.assertEqual(orders.count("ABBA"),4)
            self.assertEqual(orders.count("BAAB"),4)
        flat=[(s,[[101+3*i] for i in range(4)]) for s in ("ABBA","BAAB")]
        self.assertEqual(compare(flat,0)["ppm"],[1000000]*4)

    def test_all_pairs(self):
        source=HERE/"sample"
        result=read(source)
        self.assertEqual(encode(result),(HERE/"summary.json").read_bytes())
        self.assertEqual(sha256(encode(result)).hexdigest(),
                         "f2fb67a4f5555e94e0ebe6c29c5f008b900739e3fcdc9c2e74bc1e946a3a8ad6")
        data=[json.loads((source/("rotation-"+str(i)+".json")).read_bytes()) for i in range(8)]
        for index,panel in enumerate(result["cases"]):
            for metric,position in (("wall",0),("cpu",1),("service",5)):
                ratios=[]
                for block in data:
                    case,order,values=next(z for z in block if z[0]==index)
                    outside=values[0][position]+values[3][position]
                    inside=values[1][position]+values[2][position]
                    r=Fraction(inside,outside)
                    ratios.append(r if order=="ABBA" else 1/r)
                t=panel["paired"][metric]
                self.assertEqual(t["ppm"][1],round(median(ratios)*1000000))
                self.assertEqual(t["faster"],sum(v<1 for v in ratios))
                self.assertEqual(t["blocks"],8)
        for key,n in (("predictions",193536),("calls",42528),("openings",2240)):
            self.assertEqual(32*sum(row[key] for row in result["cases"]),n)

    def test_reopening_and_masks(self):
        source=HERE/"sample"
        profile=json.loads((source/"profile.json").read_bytes())
        masks=json.loads((HERE/"masks.json").read_bytes())
        self.assertNotEqual(masks["network"],profile["network"])
        self.assertEqual(masks["body"],profile["body"])
        self.assertEqual(masks["slots"],[[i for i in range(3) if mask & (1<<i)] for mask in masks["masks"]])
        self.assertEqual(masks["masks"],[7,2])
        a,b=masks["observations"]
        self.assertEqual(a["returned"],b["returned"])
        self.assertEqual([a["counts"],b["counts"]],[[2,2,0,1170]]*2)
        self.assertEqual([a["calls"],b["calls"]],[87,420])
        self.assertEqual(profile["counters"][-2],[[58,58,58,0],[58,58,0,780]])


class Public(unittest.TestCase):
    def test_source_replay(self):
        if REPO is None:
            self.skipTest("use --repo for original oracle and both public histories")
        from measure_reader import Replay
        from mask_reopen import run
        with tempfile.TemporaryDirectory(prefix="reader-check-") as temp:
            instance=Replay(REPO,Path(temp))
            observed=json.loads(encode(instance.startup()))
            saved=json.loads((HERE/"sample"/"profile.json").read_bytes())
            for v in (saved,observed):
                v.pop("python")
            self.assertEqual(observed,saved)
        self.assertEqual(encode(run(REPO)),(HERE/"masks.json").read_bytes())


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--repo",type=Path)
    opts=parser.parse_args()
    if opts.repo is not None:
        REPO=opts.repo.resolve()
    unittest.main(argv=["test_reader.py"],verbosity=2)
