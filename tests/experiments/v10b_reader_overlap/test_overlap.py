"""Independently count deadline coverage, accounting and finite projections."""
import copy
import json
import unittest
import exposure as e
from exposure import HERE, S


class TestChange(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=e.c.collect(HERE/"observations")
        cls.original=json.loads((HERE/"summary.json").read_bytes())
        cls.result=e.report(cls.rows)

    def test_summary(self):
        full=copy.deepcopy(self.original)
        n=0
        for t in full["trials"]:
            for d,extend,row in t["deadlines"]:
                if t["binding"]>S:
                    self.assertTrue(row["gamma_exceeded"])
                    self.assertNotIn("checker",row)
                    continue
                ok,a,b,violations,digest=row.pop("checker")
                self.assertEqual((a,b,len(digest)),(6,5,64))
                self.assertEqual(ok,extend or d==6*S)
                self.assertEqual([x["code"]for x in violations],
                                 []if ok else ["DELIVERY_DEADLINE_CENSORED"])
                self.assertEqual(row["below_floor"],[])
                self.assertEqual(row["missing_paced"],[177]if t["mode"]=="serial"and d==8*S else[])
                n+=1
        self.assertEqual(n,20)
        self.assertEqual(full,self.result)
        self.assertFalse(full["production"])
        self.assertEqual(full["qualification"],"HOLD_NO_GO")

    def test_direct_coverage(self):
        for trial,row in zip(self.result["trials"],self.rows[2:],strict=True):
            tape=row[4]["tail"]
            trace=tape["trace"]
            cuts=tape["switches"]
            serial=tape["mode"]=="serial"
            self.assertEqual([x["height"]for x in cuts],[135,151,167,183,199])
            for d,extend,facts in trial["deadlines"]:
                maturities=[(x[0],x[8]+d)for x in trace]
                absent=[h for h,t in maturities if serial and any(
                    q["times"][1]<=t<q["times"][4]for q in cuts)]
                late=[]if extend else [h for h,t in maturities if t>trace[-1][14]]
                self.assertEqual(facts["after_end"],late)
                self.assertEqual(facts["gap"],absent)
                self.assertEqual(len(absent),(4 if d==6*S else 3)if serial else 0)
                self.assertEqual(facts["behind"],[])
                self.assertEqual(facts["one"]+len(facts["multiple_fresh"])+len(absent)+len(late),80)

    def test_resource_and_clocks(self):
        rows=self.result["trials"]
        self.assertEqual([i for i,t in enumerate(rows)if not t["combined"]],[2,6,7])
        for r,record in zip(rows,self.rows[2:],strict=True):
            cuts=record[4]["tail"]["switches"]
            self.assertEqual(sum(p["walked"]for p in cuts),195)
            self.assertEqual(sum(p["read_total"]for p in cuts),16600620)
            self.assertEqual(sum(p["bytes"]for p in cuts),20189005)
            copy=r["mode"]=="copy"
            self.assertEqual(r["copy_bytes"],79654912*copy)
            self.assertTrue(all((n>0)==copy for n in r["signed_overlaps"]))
            self.assertLessEqual(max(r["startup"],r["worst"]),6*S)
            self.assertEqual(r["late"],0)
            self.assertLessEqual(r["peak"],2**31)


if __name__=="__main__":
    unittest.main()
