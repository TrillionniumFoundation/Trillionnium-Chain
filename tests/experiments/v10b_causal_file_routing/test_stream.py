"""Receipt tests with optional exact training and stream replay."""
import argparse
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import sys
import unittest

from fit_stream import HERE,compact,digest
from finite_interleave import signals,sweep,tiny
from replay_stream import compare_rows,outcomes,pooled,run
from stream import Stream

ROOT=None
TRANSFER=False


class Causality(unittest.TestCase):
    def test_all_small_interleavings(self):
        self.assertEqual(sweep(),dict(traces=1536,events=6144,isolated_pairs=16,ties=4,
                                     changed_prior=8,changed_teacher=6))

    def test_prefix_independence(self):
        for a,b,c in product(signals(),repeat=3):
            first=Stream(tiny())
            previous=[first.push(x) for x in (a,b)]
            changed=Stream(tiny())
            seen=[changed.push(x) for x in (a,b,c)]
            self.assertEqual(seen[:2],previous)
            self.assertEqual(changed.count,3)

    def test_cold_boundary(self):
        first=Stream(tiny())
        a,b,*_=signals()
        self.assertEqual(first.push(a)["slots"],(0,0,0))
        self.assertEqual(first.push(b)["slots"],(1,0,1))
        self.assertEqual(Stream(tiny()).push(b)["slots"],(1,1,1))
        with self.assertRaises(ValueError):
            first.push(b[:-1])
        self.assertEqual(first.count,2)

    def test_decisions(self):
        data=json.loads((HERE/"decisions.json").read_bytes())
        self.assertEqual([rec["selection"]["actions"] for rec in data["decisions"]],
                         [[1,-1,-1],[-1,-1,2],[-1,2,-1],[-1,1,2],[1,-1,2],[1,2,-1]])
        for trial in data["decisions"]:
            sel=trial["selection"]
            ways=list(product(range(4),repeat=3))
            direct=[sel["weighted_hits"][0][0]+sum(row[i] for i,row in
                    zip(p,sel["weighted_hits"][1:],strict=True)) for p in ways]
            self.assertEqual(list(ways[direct.index(max(direct))]),[j+1 for j in sel["actions"]])
            self.assertEqual(F(max(direct),sel["den"]),F(*sel["after"]))


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=json.loads((HERE/"readback.json").read_bytes())
        cls.panels=cls.data["folds"]+list(cls.data["historical"].values())+[cls.data["transfer"]]

    def test_every_file(self):
        for t in self.panels:
            files=t["files"]
            self.assertEqual(t["rows"],sum(r[0] for r in files))
            self.assertEqual(t["singletons"],sum(r[0]==1 for r in files))
            self.assertEqual(t["accuracy"],pooled(files))
            self.assertEqual(t["comparisons"],compare_rows(files))
            self.assertEqual(t["gates"],[outcomes(files,j,1) for j in range(2,13)])
            for r in files:
                self.assertEqual(len(r),13)
                self.assertTrue(all(0<=v<=r[0] for v in r[1:]))
                self.assertTrue(all(r[2]>=r[3]>=v for v in r[4:7]))
                if r[0]==1:
                    self.assertEqual(r[4:8],[r[4]]*4)
                    self.assertEqual(r[8],r[12])
                    self.assertEqual(r[1],r[10])
            for edits,c in zip(t["edits"],t["comparisons"],strict=True):
                self.assertEqual(edits[0]-edits[1],c[2])

    def test_paired_results(self):
        self.assertEqual(digest((HERE/"readback.json").read_bytes()),
                         "06e8f8ee0fa082585c0823042b1c130a41bfb9d472a16220321e92ae789470e8")
        held=self.data["held"]
        files=[r for fold in self.data["folds"] for r in fold["files"]]
        self.assertEqual(pooled(files),held["accuracy"])
        self.assertEqual(compare_rows(files),held["comparisons"])
        self.assertEqual(held["comparisons"][1:3],[[4,7,-11],[9,0,47]])
        self.assertEqual(held["edits"][1:3],[[10,21],[51,4]])
        self.assertEqual(sum(r[8]>r[12] for r in files),28)
        self.assertEqual(sum(r[8]<r[12] for r in files),6)
        self.assertTrue(all(not fold["gates"][1][-1] for fold in self.data["folds"]))
        self.assertEqual(self.data["historical"]["evaluation_b"]["gates"][4][-1],86286)
        self.assertFalse(any(t["gates"][2][-1] for t in self.panels))
        self.assertFalse(any(self.data[k] for k in ("activation","blind","stream_accepted")))

    def test_recheck_costs(self):
        combined=lambda k:sum(t[k] for t in self.panels)
        self.assertEqual(sum(len(t["files"]) for t in self.panels),258)
        self.assertEqual(combined("rows"),1962)
        self.assertEqual(combined("measured_stream_calls"),3924)
        self.assertEqual(combined("projection_count"),31392)
        self.assertEqual(combined("constant_and_baseline_checks"),11772)
        self.assertEqual(combined("baseline_model_rows"),20448)
        self.assertEqual(max(t["max_abs"] for t in self.panels),1303255)

    def test_full(self):
        if ROOT is None:
            self.skipTest("supply --repo for full re-training and stream replay")
        expected=dict(self.data)
        if not TRANSFER:
            expected.pop("transfer")
        self.assertEqual(compact(run(ROOT,TRANSFER)),compact(expected))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path)
    p.add_argument("--transfer",action="store_true")
    opts,flags=p.parse_known_args()
    if opts.transfer and not opts.repo:
        p.error("--transfer needs --repo")
    ROOT=opts.repo.resolve() if opts.repo else None
    TRANSFER=opts.transfer
    unittest.main(argv=[sys.argv[0],*flags])
