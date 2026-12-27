"""Receipt, formula, menu and optional unmodified evaluator checks."""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import unittest

from fit_menu import (HERE,WIDE,NARROW,compact,digest,isolated,menu,np,predict_grid,xy)
from bounds import minimum_edits
from finite_edits import sweep
from replay_menu import run,union
from replay_coverage import gate

ROOT=None
TRANSFER=False


class Finite(unittest.TestCase):
    def test_bounds(self):
        self.assertEqual(sweep(),dict(cases=9072,edit_subsets=29568,impossible=5076,
                                     need_changes=1788,table_assignments=24576))

    def test_isolation(self):
        row=dict(id="a",file="f",x=[0],source_content_sha256="1")
        other=dict(id="b",file="g",x=[1],source_content_sha256="2")
        isolated([[row],[other]])
        for k in row:
            with self.assertRaises(ValueError):
                isolated([[row],[dict(other,**{k:row[k]})]])

    def test_ties_and_offsets(self):
        eye=np.eye(3,257,dtype=np.int64)
        m=dict(base=eye.tolist(),router=(eye*0).tolist(),deltas=np.stack([eye,-2*eye,eye*0]).tolist())
        rows=[dict(file="a",x=[v,-v,0]+[0]*253+[8],label=1) for v in (-8,0,8)]
        r,votes,routes,out,scores,den=predict_grid(m,rows)
        x,_=xy(rows)
        self.assertEqual(len(r),WIDE)
        self.assertTrue(np.array_equal((r@x.T).argmax(1),routes))
        self.assertEqual(routes[0].tolist(),[0,0,0])
        self.assertEqual(routes[2].tolist(),[2,2,2])
        self.assertEqual(routes[2*9].tolist(),[1,1,1])
        self.assertEqual(routes[2*9+2].tolist(),[1,1,1])
        self.assertEqual(den,3)
        self.assertEqual(scores.tolist(),(out==1).sum(axis=1).tolist())


class Snapshots(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.info=json.loads((HERE/"selection.json").read_bytes())
        cls.report=json.loads((HERE/"readback.json").read_bytes())

    def test_costs(self):
        info=self.info["trials"]
        self.assertEqual(sum(r["held_fit_steps"] for r in info[:-1]),16281000)
        self.assertEqual(sum(r["seed_steps"] for r in info[:-1]),2400)
        self.assertEqual(sum(r["menu_rows"] for r in info[:-1]),3011985)
        for trial in info:
            arms=trial["arms"]
            self.assertEqual(trial["held_fit_steps"],trial["single_steps"])
            self.assertEqual(trial["menu_rows"],WIDE*trial["calibration"])
            self.assertLess(arms[1]["index"],NARROW)
            self.assertLess(arms[2]["index"],WIDE)
            values=[F(*v["calibration"]) for v in arms]
            self.assertEqual(values,sorted(values))
            self.assertLess(max(v["bytes"] for v in arms),65536)

    def test_scores(self):
        report=self.report
        self.assertEqual(union(report["outer"]),report["pooled_outer"])
        self.assertFalse(any(report[k] for k in ("release","blind","public_reward")))
        for trial in report["outer"]+[report["main"],report["transfer"]["diagnostic"]]:
            for panel in trial["panels"].values():
                rows=panel["outcomes"]
                self.assertEqual(len(rows),panel["files"])
                self.assertEqual(sum(v[0] for v in rows),panel["rows"])
                self.assertEqual(sum(F(v[2],v[0]) for v in rows)/len(rows),F(*panel["capacity"]["row"][0]))
                self.assertEqual(sum(F(v[3],v[0]) for v in rows)/len(rows),F(*panel["capacity"]["file"][0]))
                for j,score in enumerate(panel["arms"],4):
                    self.assertEqual(sum(score["occupancy"]),panel["rows"])
                    self.assertEqual(sum(F(v[j],v[0]) for v in rows)/len(rows),F(*score["accuracy"]))
                    gains=[F(v[j]-v[1],v[0]) for v in rows]
                    w=sum(v>0 for v in gains)
                    l=sum(v<0 for v in gains)
                    gain=sum(gains)/len(rows)
                    self.assertEqual(score["primary"],[w,l,[gain.numerator,gain.denominator],
                                                       *gate(w,l,len(rows),gain)])
                    files=[(r[0],r[1],r[j],r[2]) for r in rows]
                    self.assertEqual(score["edits"],[minimum_edits(files,k) for k in (False,True)])
                m=[F(*v) for v in panel["decomposition"]]
                self.assertTrue(all(x>=0 for x in m))
                a,c=[F(*panel["arms"][j]["accuracy"]) for j in (0,2)]
                self.assertEqual(m[0]+m[1]-m[2],c-a)
                self.assertEqual(sum(m[2:]),F(*panel["capacity"]["row"][0])-c)

    def test_results(self):
        self.assertEqual(digest((HERE/"readback.json").read_bytes()),
                         "ed3a46ebfb0699b7287bf48049d26af5a3f3f5477f0adc3a0a3919095aecaa05")
        self.assertEqual(self.report["original_evaluator_rows"],61344)
        self.assertEqual(self.report["main"]["joint"],
                         dict(primary=[0,0],shared=[0,0],selected=[False]*3))
        union_result=self.report["pooled_outer"]
        self.assertEqual((union_result["wins"],union_result["losses"],union_result["raw_change"]),(7,15,-11))
        self.assertEqual(union_result["paired_gain"],[-73058589607,12354273360000])
        for trial in self.report["outer"]+[self.report["main"]]:
            for s in trial["panels"].values():
                self.assertEqual(s["primary_positive"],[0,0])
                self.assertFalse(any(a["primary"][-1] for a in s["arms"]))
        main=self.report["main"]["panels"]
        self.assertEqual(main["evaluation_a"]["arms"][0]["edits"],[1,4])
        self.assertEqual(main["evaluation_b"]["arms"][0]["edits"],[3,4])
        self.assertEqual(main["consumer"]["arms"][0]["edits"],[None,None])
        t=self.report["transfer"]
        self.assertEqual(t["inventory"]["by_class"],[20,0,9])
        self.assertEqual(t["inventory"]["votes"],[267,0,123])
        self.assertEqual(t["diagnostic"]["bundles"],[None]*3)
        self.assertEqual(t["diagnostic"]["panels"]["transfer"]["primary_positive"],[0,18])

    def test_full(self):
        if ROOT is None:
            self.skipTest("--repo enables fresh fitting and scoring")
        restored=run(ROOT,include_transfer=TRANSFER)
        expected=dict(self.report)
        if not TRANSFER:
            expected.pop("transfer")
        self.assertEqual(compact(restored),compact(expected))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path)
    p.add_argument("--transfer",action="store_true")
    args,flags=p.parse_known_args()
    if args.transfer and args.repo is None:
        p.error("--transfer requires --repo")
    ROOT=args.repo.resolve() if args.repo else None
    TRANSFER=args.transfer
    unittest.main(argv=[sys.argv[0],*flags])
