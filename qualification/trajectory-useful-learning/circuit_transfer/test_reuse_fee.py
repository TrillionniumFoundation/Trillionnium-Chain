from fractions import Fraction as Q
from itertools import product
import json
import os
from pathlib import Path
import unittest

import reuse_fee as f


def naive(edges):
    choices = {Q(0)}
    for b,m,_ in edges:
        for a,n,_ in edges:
            if m!=n and (a-b)/(m-n)>=0:
                choices.add((a-b)/(m-n))
    return max(min(b+m*x for b,m,_ in edges) for x in choices)


class Fee(unittest.TestCase):
    def test_uncertainty(self):
        for tv in f.WORST:
            prob = [p for p in product(range(5),repeat=4)
                    if sum(p)==4 and sum(abs(v-1) for v in p)<=2*tv]
            for vals in product((Q(-2),Q(-1),Q(3)),repeat=4):
                score,w = f.moved(vals,tv)
                self.assertEqual(score,min(sum(a*b for a,b in zip(vals,v))/4 for v in prob))
                self.assertIn(tuple(w),prob)

    def test_envelopes(self):
        for terms in product((Q(-1),Q(0),Q(1)),repeat=3):
            for slopes in product((Q(-2),Q(0),Q(2)),repeat=2):
                a = [(v,m,[i,0,0,[],0]) for i,(v,m) in enumerate(zip(terms,slopes+(Q(-1),)))]
                got = f.envelope(a)
                self.assertEqual(f.verify(a,got),naive(a))

    def test_invalid(self):
        a = [(Q(1),Q(1),["i","k","b",[],0]),(Q(3),Q(-1),["j","l","c",[],1])]
        r = f.envelope(a)
        self.assertEqual(r["interval"],["0",True,"3"])
        for k,v in (("rate","0"),("fee","1"),("support",r["support"][:1]),
                    ("interval",["1",True,"3"])):
            with self.assertRaises(ValueError):
                f.verify(a,dict(r,**{k:v}))

    def test_record(self):
        data = json.loads(Path(__file__).with_name("reuse_fee.json").read_bytes())
        self.assertEqual(data["total"],1134)
        self.assertFalse(data["payment"] or data["production"])
        self.assertEqual(len(data["summary"]),27)
        self.assertEqual([data["summary"]["128/1/1"][m][0] for m in f.PATHS],[0,0,1,0,1,0])
        positives = [(case,k) for case,row in data["summary"].items()
                     for k,v in row.items() if Q(v[1])>0]
        self.assertEqual(len(positives),11)
        self.assertTrue(all(case.endswith("/0") for case,_ in positives))

    @unittest.skipUnless(os.getenv("REUSE"),"public source files")
    def test_sources(self):
        folder = Path(os.environ["REUSE"])
        all_data = f.load(folder)
        record = f.run(folder)
        self.assertEqual(record,json.loads(Path(__file__).with_name("reuse_fee.json").read_bytes()))
        for n in f.SIZES:
            for k in f.PATHS:
                edges = sum([f.lines(g,k,1,1) for g in all_data[n]],[])
                self.assertEqual(naive(edges),Q(record["summary"][f"{n}/1/1"][k][1]))


if __name__=="__main__":
    unittest.main()
