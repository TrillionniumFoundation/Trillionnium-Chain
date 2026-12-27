"""Separate service at the handoff from scheduled repeats and per-block deadlines."""
import copy
import json
import unittest
import outcome as o
from outcome import c,HERE,S


class Queries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.all=c.collect(HERE/"observations")
        cls.rows=cls.all[2:]
        cls.original=json.loads((HERE/"summary.json").read_bytes())
        cls.result=o.report(cls.all)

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

    def test_change_demand(self):
        for trial,row in zip(self.result["trials"],self.rows,strict=True):
            tape=row[4]["tail"]
            changes=[r for r in tape["requests"]if r[1]==0]
            self.assertEqual(len(changes),5)
            self.assertEqual(len(tape["requests"]),105)
            for j,(r,q) in enumerate(zip(changes,trial["changes"],strict=True)):
                due,tag,epoch,old,start,end,reply=r
                i=6+16*j
                h=129+i
                self.assertEqual(tape["trace"][i][13],due)
                self.assertEqual(reply[:2],[h-6,h])
                self.assertEqual(reply,next(x for x in tape["trace"][i][16]if x[0]==h-6))
                self.assertEqual(q["elapsed"],end-due)
                self.assertEqual(q["elapsed"],q["carry"]+q["dispatch"]+q["service"])
                self.assertEqual(q["completed_before_new"],end<=tape["switches"][j]["times"][4])
                if trial["mode"]=="copy":
                    self.assertFalse(old)
                    self.assertFalse(q["completed_before_new"])
                self.assertEqual(epoch,j+(1 if old else 2))

    def test_clock_accounting(self):
        for trial,row in zip(self.result["trials"],self.rows,strict=True):
            t=row[4]["tail"]
            self.assertEqual(trial["copy_bytes"],79654912)
            self.assertEqual(trial["combined"],trial["binding"]<=S and trial["startup"]<=6*S
                             and trial["worst"]<=6*S)
            self.assertEqual(trial["misses"],sum(r[14]>(16*S+i*row[2]*10**6)
                for i,r in enumerate(t["trace"])))
            q=sorted(r[5]-r[0]for r in t["requests"]if r[1])
            self.assertEqual(trial["ordinary"]["total"]["p95"],q[94])
            self.assertEqual(trial["ordinary"]["total"]["total"],sum(q))

    def test_grouping(self):
        self.assertEqual(len(self.rows),8)
        self.assertEqual(len(self.result["pooled"]),4)
        for group in self.result["pooled"].values():
            self.assertEqual(group["handoff"]["n"],10)
            self.assertEqual(group["ordinary"]["n"],200)
        for pair in self.result["pairs"]:
            self.assertEqual(len(pair["deltas"]),5)
        self.assertEqual([x["first"]for x in self.result["pairs"]],["copy","serve","copy","serve"])


if __name__=="__main__":
    unittest.main()
