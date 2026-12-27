"""Independently count split inventories, measured response times and final clocks."""
import json
import unittest
from collections import Counter
import backlog as b
from backlog import c,HERE,S


class Endpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=c.collect(HERE/"observations")
        cls.full=b.report(cls.rows)
        cls.results=cls.full["trials"]

    def test_identity(self):
        self.assertEqual(self.full,json.loads((HERE/"summary.json").read_bytes()))
        self.assertEqual(len(self.rows),8)
        self.assertFalse(self.full["production"])
        self.assertEqual([x["heights"]for x in self.results],[80]+[160]*6+[80])
        self.assertEqual(sum(r["heights"] for r in self.results),1120)
        self.assertEqual(sum(r["handoffs"]for r in self.results),70)

    def test_active(self):
        for row,v in zip(self.rows,self.results,strict=True):
            x=row[4]
            t=x["tail"]
            blocks=t["trace"]
            p=x["cadence"]
            boundary=10*S+80*p
            split=v["split"]
            self.assertEqual(split["previous_pending"],80-sum(r[14]<=boundary for r in blocks[:80]))
            self.assertEqual(split["previous_unsent"],80-sum(r[8]<=boundary for r in blocks[:80]))
            self.assertEqual(split["previous_pending"],split["previous_unsent"]+
                             sum(r[8]<=boundary<r[14]for r in blocks[:80]))
            pending=t["requests"]
            first=[r for r in pending if r[-1][1]<=208]
            self.assertEqual(len(first),100)
            self.assertEqual(split["future_demand"]+split["outstanding_due"]+
                             sum(r[5]<=boundary for r in first),100)
            self.assertEqual(v["post_blocks_ns"],t["served"]-blocks[-1][14])
            self.assertEqual(v["total_live_ns"],t["served"]-10*S)

    def test_bounds(self):
        for entry,v in zip(self.rows,self.results,strict=True):
            x=entry[4]
            t=x["tail"]
            due=10*S
            planned=[]
            for row in t["trace"]:
                planned.append(row[14]-due)
                due+=x["cadence"]
            m=v["overall"]
            self.assertEqual(m["peak"],max(planned))
            self.assertEqual(m["late"],len([d for d in planned if d>6*S]))
            self.assertEqual(v["combined"],v["startup"]<=6*S and all(
                d<=6*S and r[8]<=r[7]+S for r,d in zip(t["trace"],planned,strict=True)))
            self.assertEqual(v["first"]["late"]+(v["second"]or{"late":0})["late"],m["late"])
            self.assertEqual(v["unique_confirmations"],
                             sum(z[4]for r in t["trace"]for z in r[16] if z[3]))

    def test_requests(self):
        for entry,v in zip(self.rows,self.results,strict=True):
            t=entry[4]["tail"]
            issues=t["requests"]
            by_origin=Counter(r[-1][0]for r in issues)
            self.assertEqual(set(by_origin.values()),{2})
            self.assertEqual(sum(by_origin.values()),20*v["handoffs"])
            times=sorted(r[5]-r[0]for r in issues)
            s=v["queries"]["total"]
            self.assertEqual((times[-1],len(times),times[len(times)*19//20-1]),
                             (s["worst"],s["n"],s["p95"]))
            self.assertEqual(s["within250"],sum(a<=S//4 for a in times))
            self.assertEqual(s["within1000"],sum(a<=S for a in times))
            self.assertEqual(sum(r[-1][5]for r in issues),v["delivered_bytes"])
            self.assertEqual(v["packets"],sum(range(7,v["heights"],16)))
            self.assertEqual(v["parent_bytes"],sum(sum(a[2]for a in t["trace"][:i])
                                                   for i in range(7,v["heights"],16)))


if __name__=="__main__":
    unittest.main()
