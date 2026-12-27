"""Check both lifetimes and independent opening, ready and scheduled deadlines."""
import json
from pathlib import Path
import sys
import unittest
import joint as j
from joint import t,HERE,read
source=None


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=t.collect(HERE/"observations")

    def test_pilot_record(self):
        old=read(HERE/"pilot_setup.json")
        self.assertEqual(old["exit"],101)
        raw=t.v.generate()
        self.assertEqual(t.digest(raw),old["test_after"])
        self.assertTrue(old["binary_before"]!=t.ID)
        changed=old["changed_lines"]
        self.assertEqual(len(changed),4)
        for before,after in zip(changed[::2],changed[1::2],strict=True):
            self.assertTrue(before.startswith("- ") and after.startswith("+ "))
            self.assertEqual(raw.count(after[2:].encode()),1)
            raw=raw.replace(after[2:].encode(),before[2:].encode())
        self.assertEqual(t.digest(raw),old["test_before"])
        self.assertIn("left: [9, 0, 9, 0, 0]",old["diagnostic"])
        self.assertIn("right: [9, 0, 16, 0, 0]",old["diagnostic"])

    def test_orders(self):
        for name,k,ms,cost,x,change in self.rows[1:]:
            old=t.compact(x)
            y=j.view_clock(x)
            self.assertEqual(t.compact(x),old)
            self.assertEqual([q[-1]for q in y["rows"][:k]],[x["opened"]]*k)
            self.assertEqual(y["rows"][k:],x["rows"][k:])
            self.assertEqual(x["prior"][0],k)
            self.assertEqual(x["cadence"],ms*10**6)
            self.assertEqual(len(x["tail"]["trace"]),80)
            self.assertTrue(all(u>0 and u<=128-k for u,v in change.values()))

    def test_costs(self):
        computed=j.report(self.rows)
        self.assertEqual(computed,read(HERE/"summary.json"))
        for row,new in zip(self.rows[1:],computed["rows"],strict=True):
            name,k,ms,cost,x,change=row
            b=x["rows"][-1][-1]
            self.assertEqual(b,x["prior"][-1]+new["recheck_ns"]+new["remaining_ns"])
            tail=x["tail"]["trace"]
            for observed,plan in zip(new["combined"],new["plan"]["budgets"],strict=True):
                d=observed["budget"]
                late=sum(u[14]>10**10+i*ms*10**6+d for i,u in enumerate(tail))
                ready=sum(u[14]>u[8]+d for u in tail)
                self.assertEqual((late,ready),(plan["misses"],plan["from_ready_misses"]))
                self.assertEqual(observed["observed"],b<=d and late==0)
                self.assertEqual(observed["binding_model"],all(u[8]-u[7]<=10**9 for u in tail))

    def test_membership(self):
        saved=read(HERE/"projections.json")
        if source:
            self.assertEqual(j.projections(self.rows,source),saved)
        standard=saved["standard"]
        self.assertEqual(standard["qualification"],"HOLD_NO_GO")
        self.assertEqual(standard["sources"],j.overlap.membership.cohort.SOURCES)
        self.assertEqual(len(standard["projections"]),96)
        self.assertEqual(len(saved["boundaries"]["results"]),48)
        reasons={}
        examples={name:j.view_clock(x)for name,_,_,_,x,_ in self.rows[1:]}
        for name,d,gap,extra,rec in standard["projections"]:
            y=examples[name]
            expected=any(q[8]-q[7]>10**9 for q in y["tail"]["trace"])
            self.assertEqual(expected,rec.get("gamma_exceeded",False))
            if expected:
                continue
            doc,paced,stop=j.overlap.membership.document(y,d,gap,extra)
            self.assertEqual(t.digest(json.dumps(doc,sort_keys=True,separators=(",",":"),allow_nan=False).encode()),rec["input"])
            self.assertEqual(len(paced),rec["total_paced"])
            self.assertEqual(not rec["reasons"],rec["held"])
            self.assertEqual(doc["window"]["end"]-stop,rec["add_ns"])
            reasons[(name,d,gap,extra)]=rec["reasons"]
        for name,d,gap,rec in saved["boundaries"]["results"]:
            if rec.get("gamma_exceeded"):
                self.assertNotIn((name,d,gap,True),reasons)
                continue
            self.assertEqual(rec["checks"][0][-1],[])
            self.assertTrue(all(row[-1]for row in rec["checks"][1:]))
            rec["checks"]=[]
            self.assertEqual(j.entry.project(examples[name],d,gap),rec)


if __name__=="__main__":
    if sys.argv[1:2]==["--source"]:
        source=Path(sys.argv[2])
        del sys.argv[1:3]
    unittest.main()
