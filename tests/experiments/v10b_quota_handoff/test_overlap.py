"""Cross-check finite FIFO admission with simultaneous starts and inherited work."""
import itertools
from pathlib import Path
import sys
import unittest
import overlap as o
import receipt as r
source=None


class Schedule(unittest.TestCase):
    def test_integer_cuts(self):
        cases=0
        for R in itertools.combinations_with_replacement(range(4),3):
            for W in itertools.product(range(1,4),repeat=3):
                for D in range(7):
                    boundary=R[0]+D+1
                    seen=[]
                    for B in range(boundary+1):
                        z=o.bounds(B,R,W,D)
                        time=0
                        count=0
                        j=0
                        while j<3:
                            if time>=R[j] and time>=B:
                                time+=W[j]
                                count+=time>R[j]+D
                                j+=1
                            else:
                                time+=1
                        if count==0:
                            seen.append(B)
                        self.assertEqual(z["observed_late"],count)
                        cases+=1
                    self.assertEqual(z["latest_start_for_live_ns"],max(seen,default=None))
                    self.assertEqual(z["latest_start_for_both_ns"],max((s for s in seen if s<=D),default=None))
        self.assertEqual(cases,sum((r0+q+2)*27 for r0,b,c in itertools.combinations_with_replacement(range(4),3)
                                    for q in range(7)))

    def test_late_prefix(self):
        self.assertEqual(o.finish(5,[0,3,7],[1,1,1]),[6,7,8])
        self.assertEqual(o.bounds(5,[0,3,7],[1,1,1],2)["latest_start_for_live_ns"],1)
        self.assertIsNone(o.bounds(0,[0,1],[2,2],2)["latest_start_for_live_ns"])

    def test_unordered(self):
        with self.assertRaises(ValueError):
            o.finish(0,[2,1],[1,1])


class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=r.load()

    def test_summary(self):
        expected=r.read(r.D/"summary.json")
        self.assertEqual(o.summarize(self.rows),expected)
        for t,(_,stage,pct,res,x) in zip(expected["samples"],self.rows[1:],strict=True):
            same=x["tail"]["trace"]
            B=x["rows"][-1][-1]
            for w in t["per_budget"]:
                self.assertEqual(w["observed_late"],sum(q[14]>q[8]+w["budget_ns"]for q in same))
            if B<same[0][8]:
                earlier=o.service.measures(x)
                self.assertEqual(earlier["max_elapsed_ns"],t["max_elapsed_ns"])
                self.assertEqual(earlier["peak_held_packets"],t["peak_held"])
                self.assertEqual(earlier["peak_held_bytes"],t["peak_payload_bytes"])

    def test_cohort(self):
        data=r.read(r.D/"cohort.json")
        self.assertEqual(len(data["projections"]),96)
        self.assertEqual(data["sources"],o.membership.cohort.SOURCES)
        self.assertEqual(data["qualification"],"HOLD_NO_GO")
        for *_,record in data["projections"]:
            if not record.get("gamma_exceeded"):
                self.assertEqual(record["held"],not record["reasons"])
        if source:
            self.assertEqual(o.project(self.rows,source),data)


if __name__=="__main__":
    if sys.argv[1:2]==["--source"]:
        source=Path(sys.argv[2])
        del sys.argv[1:3]
    unittest.main()
