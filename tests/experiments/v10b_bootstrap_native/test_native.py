"""Recheck the independently opened store, retained evidence and two timing conventions."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
from statistics import median
import unittest

import timing as t
import verify_native as v
from native_observer import bootstrap as b

ROOT=None
DATA=v.HERE/"observations"


class Catchup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=t.records(DATA)

    def test_matching_receipts(self):
        self.assertEqual(len(self.data),6)
        self.assertEqual(len(v.read(DATA)),7)
        self.assertEqual(t.report(DATA),(v.HERE/"summary.json").read_bytes())
        for _,batch,x,p in self.data:
            self.assertEqual(x["distinct"],80*batch)
            self.assertEqual(len(x["responses"]),240)
            self.assertEqual(sum(not r[3] for r in x["responses"]),80)
            self.assertEqual(x["responses"][159],x["responses"][-1])

    def test_timing_partition(self):
        for i,batch,x,p in self.data:
            metrics=t.comparison(i,batch,x,p)
            service=t.measured_load(x)
            self.assertEqual(x["opened"]+sum(service)+metrics["idle_at_gate_ns"]+metrics["recovery_ns"],
                             x["checked"])
            self.assertEqual(metrics["actual_backlog_ns"],x["opened"]+sum(service[:127]))
            self.assertEqual(metrics["profile_backlog_ns"],p.setup+sum(p.service[:127]))
            self.assertEqual(service[-1]+metrics["wake_after_spacing_ns"],
                             metrics["successor_work_since_nominal_ns"])

    def test_eligibility(self):
        for _,batch,x,p in self.data:
            for delta in b.BUDGETS:
                jobs,times,q=t.clocks(x,p,delta,True)
                self.assertEqual(q,max([t.J+x["opened"]]+[end for j,(_,_,end) in zip(jobs,times,strict=True)
                                                          if end>j.due]))
                for policy in (False,True):
                    for nominal in (True,False):
                        doc,first=t.document(x,p,delta,policy,nominal)
                        events=doc["events"]
                        entered=next(r["time"] for r in events if r["kind"]=="qualify")
                        views=[r["time"] for r in events if r["kind"]=="view" and r["node"]=="follower"]
                        self.assertEqual(views,[t.J+r[-1] for r in x["rows"]])
                        self.assertEqual(entered,views[126] if policy else q)
                        self.assertEqual(first,127 if entered<=t.J+delta else 128)
                        self.assertLessEqual(views[-1],doc["window"]["end"])
                        self.assertEqual(doc["window"]["end"]-t.J-delta,b.SPACING if nominal else x["release"])

    def test_discrepancies(self):
        _,batch,x,_=self.data[0]
        hist=v.v.prior.history(128,batch)
        for key in ("release","opened","responses","probes"):
            other=deepcopy(x)
            if key=="responses":
                other[key][0][2]+=1
            elif key=="probes":
                other[key][0][1][6]+=1
            else:
                other[key]=other["checked"]
            with self.subTest(key=key),self.assertRaises(ValueError):
                v.joining(other,hist,batch,128)

    def test_source_bridge(self):
        if ROOT is None:
            self.skipTest("pass --source with the pinned V10b checkout")
        result=t.bridge(DATA,ROOT)
        self.assertEqual(result,(v.HERE/"cohort.json").read_bytes())
        rows=json.loads(result)["records"]
        self.assertEqual(len(rows),48)
        self.assertEqual(len({r[-2] for r in rows}),42)
        # Reproduce the first post-processing discrepancy. The previous model
        # assumes release at exactly 10 seconds, never the recorded wake time.
        audit=t.cohort.load(ROOT)
        for i,batch,x,p in self.data:
            doc,first=t.document(x,p,6*b.SECOND,True)
            obs=audit(doc)
            self.assertGreater(x["release"],b.SPACING)
            with self.assertRaisesRegex(ValueError,"all original deadlines"):
                t.cohort.validate(obs,doc,first)
            t.measured_check(obs,doc,first,x["release"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    args,tail=p.parse_known_args()
    ROOT=args.source.resolve() if args.source else None
    unittest.main(argv=[__file__,*tail])
