"""Reassemble exact point deliveries and recompute the lifetime bounds independently."""
import copy
import json
import unittest
import retained as a
from retained import HERE,S,c


class Delivery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.all=c.collect(HERE/"observations")
        cls.rows=cls.all[2:]
        cls.original=json.loads((HERE/"summary.json").read_bytes())
        cls.result=a.report(cls.all)

    def test_summary(self):
        full=copy.deepcopy(self.original)
        self.assertEqual(full["qualification"],"HOLD_NO_GO")
        self.assertFalse(full["production"])
        for trial in full["trials"]:
            for d,f in trial["deadlines"]:
                if trial["binding"]>S:
                    self.assertTrue(f["gamma_exceeded"])
                    self.assertNotIn("checker",f)
                else:
                    ok,n,b,violations,digest=f.pop("checker")
                    self.assertEqual((n,b,len(digest)),(6,5,64))
                    self.assertEqual(ok,not violations)
                self.assertEqual(f["after_end"],[])
                self.assertEqual(f["gap"],[])
        self.assertEqual(full,self.result)

    def test_independent_lifetime_sums(self):
        for trial,row in zip(self.result["trials"],self.rows,strict=True):
            tape=row[4]["tail"]
            queries=tape["requests"]
            retained=[]
            for r in tape["trace"]:
                h=r[0]-6
                if h<=128 or (h-1)%16>=10:
                    continue
                q=sorted([z for z in queries if z[6][0]==h],key=lambda z:z[1])
                self.assertEqual([z[1]for z in q],[6,8])
                ref=next(y for y in r[16]if y[0]==h)
                for z in q:
                    self.assertEqual(z[6],ref)
                    self.assertEqual(z[3],r[1])
                retained.append((q[0][2],max(z[5]for z in q),ref[5]))
            self.assertEqual(len(retained),50)
            self.assertEqual(trial["delivered_bytes"],25811700)
            self.assertEqual(trial["peak_retained_bytes"],
                max(sum(n for a,b,n in retained if a<=t<b)for t,_,_ in retained))
            self.assertEqual(trial["peak_groups"],
                max(sum(a<=t<b for a,b,n in retained)for t,_,_ in retained))
            self.assertEqual(trial["byte_ns"],sum(n*(b-a)for a,b,n in retained))

    def test_delivery_charges(self):
        for trial,row in zip(self.result["trials"],self.rows,strict=True):
            queries=row[4]["tail"]["requests"]
            totals=[z[5]-z[0]for z in queries]
            q=trial["queries"]
            self.assertEqual(q["total"]["sum"],sum(totals))
            self.assertEqual(q["total"]["p95"],sorted(totals)[94])
            self.assertEqual(sum(q[v]["sum"]for v in ("dispatch","copy_and_compare","ready_delay")),
                             sum(totals))
            self.assertEqual(q["released_after_due"],sum(z[2]>z[0]for z in queries))
            self.assertEqual(q["total"]["within250"],sum(t<=S//4 for t in totals))

    def test_matched_assignments(self):
        trials=self.result["trials"]
        self.assertEqual(len(trials),8)
        for t,u in zip(trials[::2],trials[1::2],strict=True):
            self.assertEqual({t["mode"],u["mode"]},{"inline","worker"})
            self.assertEqual(t["period_ms"],u["period_ms"])
        for t in trials:
            self.assertLessEqual(t["peak"],2**31)
            self.assertEqual(t["copy_bytes"],79654912)
            self.assertEqual(t["combined"],t["binding"]<=S and t["startup"]<=6*S and not t["misses"])
        self.assertEqual(sorted(r["total"]["n"]for r in self.result["pooled"].values()),[200]*4)


if __name__=="__main__":
    unittest.main()
