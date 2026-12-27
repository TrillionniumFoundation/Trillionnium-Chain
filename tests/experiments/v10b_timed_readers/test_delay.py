"""Verify the full plan, release-order deviations, costs and real observed endpoints."""
import copy
import json
import unittest
import delay as m
from delay import c,HERE,S


class Requests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.all=c.collect(HERE/"observations")
        cls.rows=cls.all[3:]
        cls.original=json.loads((HERE/"summary.json").read_bytes())
        cls.result=m.report(cls.all)

    def test_summary(self):
        full=copy.deepcopy(self.original)
        self.assertEqual(full["qualification"],"HOLD_NO_GO")
        self.assertFalse(full["production"])
        for trial in full["trials"]:
            for d,tail,f in trial["deadlines"]:
                if trial["binding"]>S:
                    self.assertTrue(f["gamma_exceeded"])
                    self.assertNotIn("checker",f)
                else:
                    ok,a,b,violations,digest=f.pop("checker")
                    self.assertEqual((a,b,len(digest)),(6,5,64))
                    self.assertEqual(ok,not violations)
                if tail:
                    self.assertEqual(f["after_end"],[])
        self.assertEqual(full,self.result)

    def test_point_identity_and_deadlines(self):
        self.assertEqual(len(self.rows),9)
        for row in self.rows:
            t=row[4]["tail"]
            trace=t["trace"]
            use=t["requests"]
            plan=sorted((r[8]+d*S,d,r[0]-6)for r in trace for d in (6,8)
                        if 129<=r[0]-6 and (r[0]-7)%16<10)
            delivered=[(x[0],x[1],x[6][0])for x in use]
            self.assertEqual(sorted(delivered),plan)
            self.assertEqual(len(set(plan)),100)
            self.assertEqual(t["served"]>plan[-1][0],True)
            for i,r in enumerate(use):
                self.assertEqual(r[6][4],256)
                earlier=[z for z in delivered[i+1:]if z<delivered[i]]
                self.assertTrue(all(z[2]+6>r[6][1] for z in earlier))
            self.assertEqual(sum(p["walked"]for p in t["switches"]),195)

    def test_delay_order_and_ages(self):
        for trial,row in zip(self.result["trials"],self.rows,strict=True):
            tape=row[4]["tail"]
            items=tape["requests"]
            q=trial["queries"]
            horizon=[x[5]-x[0]for x in items]
            self.assertEqual(q["total"]["p95"],sorted(horizon)[94])
            self.assertEqual(q["total"]["total"],sum(horizon))
            self.assertEqual(q["total"]["total"],sum(q[k]["total"]for k in ("carry","dispatch","service")))
            self.assertEqual(q["inversions"],sum(a[0]>b[0] for i,a in enumerate(items)for b in items[i+1:]))
            self.assertEqual(q["depth"],max(sum(z[0]<=r[0]<z[5]for z in items)for r in items)-1)
            self.assertEqual(sum((q[k]or {"n":0})["n"]for k in ("fresh","absent","behind")),100)
        control=self.result["trials"][0]["queries"]
        self.assertEqual((control["inversions"],control["displaced"]),(3,6))
        self.assertEqual(control["total"]["worst"],2105225670)

    def test_three_rotations(self):
        trials=self.result["trials"]
        for pos in range(3):
            self.assertEqual(sorted(t["mode"]for t in trials[pos::3]),["copy","serial","serve"])
        for mode,group in self.result["pooled"].items():
            subset=[t for t in trials if t["mode"]==mode]
            self.assertEqual(group["total"]["n"],300)
            self.assertEqual(group["total"]["within250"],sum(
                t["queries"]["total"]["within250"]for t in subset))
            self.assertTrue(all(t["copy_bytes"]==79654912*(mode!="serial") for t in subset))
            self.assertTrue(all(t["peak"]<=2**31 for t in subset))
            if mode!="serve":
                self.assertIsNone(group["old"])


if __name__=="__main__":
    unittest.main()
