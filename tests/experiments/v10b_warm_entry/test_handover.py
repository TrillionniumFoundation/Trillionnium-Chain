"""Cross-check paired stores, view completion cuts and live cohort inputs."""
import itertools
from pathlib import Path
import sys
import unittest
import handover as h
import records as r
source=None


class Proof(unittest.TestCase):
    def test_offsets(self):
        for n in (16,128):
            jobs=list(r.orig.v.intervals(n))
            for k in range(n):
                observed=sum(not phase and v<=k for phase,o,v in jobs)
                self.assertEqual(observed,r.offset(k))

    def test_residual(self):
        for a,b,w,q in itertools.product(range(6),repeat=4):
            last=max(h.d.S,a)+b
            slack=h.slack(a,last,w)
            self.assertEqual(q<=slack,a+q<=w and last+q<=h.d.S+w)

    def test_margin_when_already_late(self):
        for a,b,w,q in itertools.product(range(6),repeat=4):
            backlog=h.d.S+a
            last=backlog+b
            slack=h.slack(backlog,last,w)
            self.assertLess(slack,0)
            self.assertNotEqual(slack>=q,True)


class Receipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs=r.collect(r.D/"observations")
        cls.summary=h.describe(cls.jobs)

    def test_data(self):
        self.assertEqual(len(self.jobs),25)
        self.assertEqual(sum(len(x[-1])for x in self.jobs),46)
        self.assertEqual(self.summary,r.read(r.D/"summary.json"))
        for row in self.summary["rows"]:
            self.assertEqual(row["store_ns"]+row["evidence_ns"]+row["suffix_ns"],row["backlog_ns"])
            self.assertEqual(row["prior_ns"]>0,row["k"]>0)
            self.assertEqual(row["prior_ns"]+row["reader_ns"],row["total_process_ns"])
            self.assertGreaterEqual(row["reader_ns"],row["file_ns"]+row["all_checked_ns"])

    def test_windows(self):
        expected=[]
        for row in self.summary["rows"]:
            for extra in (0,row["file_ns"]):
                for w in row["windows"]:
                    pred=w["with_fixture"] if extra else w["on_time"]
                    expected.append([row["job"],extra,w["budget"],"earliest",w["first_ns"]+extra,True])
                    expected.append([row["job"],extra,w["budget"],"deadline",w["budget"],pred])
        # Moving the origin can cause a previously timely view to become late.
        # Compare actual dates via a direct calculation for both variants.
        for i in range(0,len(expected),2):
            name,extra,budget,*_=expected[i]
            k=int(name[1:])+1
            row=self.jobs[k]
            op,done,times=h.clock(row[-1][-1],row[3],extra)
            dates=[t+budget for t in times]
            first=next(t for t in sorted(set([op]+done))if h.d.present(t,op,done,dates))
            if not extra:
                self.assertEqual(expected[i][4],first)
            expected[i][4]=first
            self.assertEqual(expected[i+1][-1],first<=budget)
        checks=r.read(r.D/"formal.json")
        self.assertEqual([x[:6]for x in checks["results"]],expected)
        self.assertFalse(checks["qualified"])
        if source:
            self.assertEqual(h.formal(self.jobs,source),checks)


if __name__=="__main__":
    if sys.argv[1:2]==["--source"]:
        source=Path(sys.argv[2])
        del sys.argv[1:3]
    unittest.main()
