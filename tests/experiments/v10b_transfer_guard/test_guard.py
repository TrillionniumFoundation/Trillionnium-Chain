"""Independent exhaustive checks and optional replay of the public archive."""
import argparse
from fractions import Fraction as F
from itertools import combinations,product
import json
from pathlib import Path
import sys
import unittest

from fit_guard import HERE,compact,digest,rules
from limits import extrema,paired
from replay_guard import run,strip_labels

ROOT=None


class Exact(unittest.TestCase):
    def test_cell(self):
        for length in range(6):
            for gains in product((F(-1,2),F(0),F(1,3),F(1)),repeat=length):
                primary,positive,_=rules([list(gains)])
                leave_one=all(sum(gains[:j]+gains[j+1:])>0 for j in range(length))
                self.assertEqual(primary,[bool(length and sum(gains)>0 and leave_one)])
                self.assertEqual(positive,[sum(gains)>0])

    def test_tables(self):
        for cells in product((-2,0,1),repeat=6):
            best=max(sum(a*k for a,k in zip(cells,m,strict=True)) for m in product((0,1),repeat=6))
            self.assertEqual(best,sum(max(0,v) for v in cells))

    def test_aggregate_bounds(self):
        rows=[(n,[F(-i,5),F(1,n)],[F(i,3),F(1,n)],
                 [F(1,n),F(-i,2)],[F(1,n),F(i,4)]) for i,n in enumerate((1,2,1,3,2,4,3,5))]
        for k in range(9):
            direct={}
            for group in combinations(range(len(rows)),k):
                total=sum(rows[i][0] for i in group)
                lo=[sum(r[3 if i in group else 1][j] for i,r in enumerate(rows)) for j in range(2)]
                hi=[sum(r[4 if i in group else 2][j] for i,r in enumerate(rows)) for j in range(2)]
                direct.setdefault(total,[]).append([lo,hi])
            for n,choices in direct.items():
                count,values=extrema(rows,k,n)
                self.assertEqual(count,len(choices))
                for j in range(2):
                    self.assertEqual(values[j],(min(c[0][j] for c in choices),max(c[1][j] for c in choices)))

    def test_paired(self):
        files=[[0,1,1],[0,0,0,1],[1,1]]
        hist=[[v.count(0),v.count(1)] for v in files]
        for only in (False,True):
            match=lambda a,b:int(a==b and (not only or a==0))
            inside=sum(F(sum(match(a,b) for i,a in enumerate(v) for j,b in enumerate(v) if i!=j),
                         len(v)*(len(v)-1)) for v in files)/3
            outside=sum(F(sum(match(a,b) for a in u for b in v),len(u)*len(v))
                        for i,u in enumerate(files) for j,v in enumerate(files) if i!=j)/6
            self.assertEqual(paired(hist,first_only=only),(inside,outside))

    def test_no_label(self):
        x=dict(file="source",id="row",x=[0]*256+[8])
        self.assertEqual(strip_labels([x]),strip_labels([dict(x,label=1)]))
        self.assertFalse("label" in strip_labels([dict(x,label=2)])[0])


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=json.loads((HERE/"evidence.json").read_bytes())

    def test_conservation(self):
        for name,trial in self.data["panels"].items():
            raw=F(*trial["raw"])
            run_score=F(*trial["run"])
            self.assertEqual(run_score-raw,F(*trial["gain"]))
            self.assertEqual(sum(F(*v) for _,v in trial["cells"]),F(*trial["gain"]))
            self.assertEqual(sum(F(*r[-1]) for r in trial["conditioned"]),F(*trial["gain"]))
            self.assertEqual(sum(n for n,_ in trial["cells"]),trial["files"])
            for p in trial["policies"]:
                self.assertEqual(run_score+F(*p["avoided"])-F(*p["missed"]),F(*p["value"]))
                self.assertEqual(raw+F(*p["gain"]),F(*p["value"]))
                self.assertLessEqual(p["wins"]+p["losses"],p["used"])
                high=trial["per_fit_oracle"] if name=="held" else trial["best_cell"]
                self.assertLessEqual(F(*p["value"]),F(*high))
            self.assertLessEqual(F(*trial["best_cell"]),F(*trial["best_file"]))

    def test_diagnostic(self):
        self.assertEqual(digest((HERE/"evidence.json").read_bytes()),
                         "9069dc0e01a573057f0e203bad34b72dc499f5ad313e8555c683f8c947793745")
        drift=self.data["accounting"]
        self.assertEqual(drift["possible"],150633)
        self.assertEqual(drift["unknown"],[])
        self.assertEqual(drift["n"],[14,11,125])
        transfer=self.data["panels"]["transfer"]
        primary=transfer["policies"][0]
        self.assertEqual((primary["used"],primary["wins"],primary["losses"]),(6,1,2))
        self.assertLess(F(*primary["gain"]),0)
        self.assertGreater(F(*primary["value"]),F(*transfer["run"]))
        self.assertLess(F(*transfer["best_file"]),F(*transfer["broader"]["average_reference"]))
        self.assertEqual(self.data["panels"]["held"]["policies"][0]["losses"],0)
        self.assertTrue(all(not self.data[k] for k in ("authority","release","blind")))

    def test_full(self):
        if ROOT is None:
            self.skipTest("supply --repo for full public replay")
        self.assertEqual(compact(run(ROOT)),compact(self.data))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path)
    opts,flags=p.parse_known_args()
    ROOT=opts.repo.resolve() if opts.repo else None
    unittest.main(argv=[sys.argv[0],*flags])
