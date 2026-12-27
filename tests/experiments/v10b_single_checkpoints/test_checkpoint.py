"""Small-domain algebra, real SQLite cutover, retained measurements and optional exact oracle."""
from itertools import product
from pathlib import Path
import argparse
import json
import sys
import tempfile
import unittest

from checkpoint import HERE,OLD,PERIODS,STEPS,check,compact,digest,effective,execute,label,project,schedule
from reference import oracle
from verify_cuts import readback

FIXTURE=None


class Invariant(unittest.TestCase):
    def test_variable_intervals(self):
        cases=0
        for widths in product(range(1,5),repeat=3):
            cuts=[]
            step=0
            for j in range(40):
                cuts.append((j,step,widths[j%3]))
                step+=widths[j%3]
            for n in range(1,41):
                expected=[c for c in cuts if c[1]<n]
                self.assertEqual(schedule(widths,n-1),expected[-1][:2])
                tail=[c[1]-p[1] for p,c in zip(expected,expected[1:])]
                self.assertEqual(sum(tail),expected[-1][1])
                self.assertTrue(all(t<=max(widths) for t in tail))
                cases+=1
        self.assertEqual(cases,2560)

    def test_fresh_connections(self):
        zero=[[0]*257 for _ in range(3)]
        def model(s):
            return dict(base=[[s]+[0]*256,[-s]+[0]*256,[0]*257],router=zero,deltas=[zero]*3)
        models=[[model(1),model(-1)]]
        def raw(m,x):
            return [label(project(effective(m),v)) for v in x]
        rows=[[i,t,0,str((i,t)),[1 if (i+t)%4 else -1]+[0]*255+[8]]
              for i,n in enumerate([9,21,1]) for t in range(n)]
        for plan in PERIODS:
            stamps=[]
            for arm in ("scan","fold","boundary"):
                with tempfile.TemporaryDirectory(dir=HERE,prefix="tiny-") as name:
                    result=[]
                    start=0
                    for end in (4,8,10,16,23,29,31,31):
                        sample=execute(Path(name),plan,arm,models,raw,rows,start,end)
                        self.assertEqual(sample["counts"].get("audit_receipts",0),start)
                        self.assertEqual(sample["counts"].get("accepted",0),end-start)
                        result.append(sample["receipt"])
                        start=end
                    stamps.append(result)
            self.assertEqual(stamps,[stamps[0]]*3)


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.observed=json.loads((HERE/"observations.json").read_bytes())
        cls.summary=readback(cls.observed)

    def test_matching(self):
        self.assertEqual(digest((HERE/"observations.json").read_bytes()),
                         "72a93a24df107179c3cdbb8807787a0ba97912f19cc683ea6b63f123a16f049d")
        for schedule_name,max1,max2,saving in (("fixed",88,8,198404),("variable",86,12,86866)):
            table=self.summary[schedule_name]
            self.assertEqual((table["full_max"],table["tail_max"]),(max1,max2))
            self.assertEqual(table["bytes"]["net_saving"],saving)
            self.assertEqual(len(table["passes"]),2)
            stats=self.observed["reference"][schedule_name]
            self.assertEqual(stats["outputs"][-2],stats["outputs"][-1])
            self.assertEqual(sum(row["audit_receipts"] for row in stats["cost"]),5034)
            self.assertEqual(sum(row["audit_progress"] for row in stats["cost"]),715)
        self.assertEqual(self.summary["fixed"]["bytes"]["additional_audits_strictly_positive"],3)
        self.assertEqual(self.summary["variable"]["bytes"]["additional_audits_strictly_positive"],1)

    def test_paired_sensitivity(self):
        for plan,v in self.summary.items():
            for i,run in enumerate(v["passes"]):
                t=run["totals"]
                self.assertLess(t["boundary"]["elapsed"],t["scan"]["elapsed"])
                self.assertEqual(t["boundary"]["elapsed"]<t["fold"]["elapsed"],
                                 not (plan=="fixed" and i==1))
                for a in ("scan","fold"):
                    detail=run["sensitivity"][a]
                    self.assertEqual(sum(detail["by_slice"]),t[a]["elapsed"]-t["boundary"]["elapsed"])
                    self.assertEqual(detail["leave_one_min"]>0,i==1 and a=="scan")

    def test_source(self):
        if FIXTURE is None:
            self.skipTest("--fixture verifies all input decisions and counts")
        raw=FIXTURE.read_bytes()
        self.assertEqual(digest(raw),self.observed["fixture"])
        for key in PERIODS:
            self.assertEqual(oracle(json.loads(raw),key),self.observed["reference"][key])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--fixture",type=Path)
    opts,flags=p.parse_known_args()
    FIXTURE=opts.fixture
    unittest.main(argv=[sys.argv[0],*flags])
