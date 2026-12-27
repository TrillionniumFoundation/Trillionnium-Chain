"""Independent interval and join checks on the portable ledgers."""
from collections import Counter,defaultdict
import csv
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import unittest
from archive_reader import digest
from ledger import interval,indices,loaded,occupied,B

ROOT=Path(__file__).resolve().parent/"records"


def table(name):
    with (ROOT/name).open() as f:
        return list(csv.DictReader(f,delimiter="\t"))


class TestLedger(unittest.TestCase):
    def setUp(self):
        self.s=json.loads((ROOT/"summary.json").read_bytes())

    def test_artifacts(self):
        self.assertEqual(digest((ROOT/"summary.json").read_bytes()),
                         "123ff56599314c7f39112455bc6719757b42864b24ebf2dc91e49613739ed2e0")
        for path,stamp in self.s["files"].items():
            self.assertEqual(digest((ROOT/path).read_bytes()),stamp)
        self.assertIsNone(self.s["production_rate"])
        self.assertEqual(self.s["new_native_runs"],0)

    def test_transfer_keys(self):
        per_file={}
        slots=set()
        blocks=set()
        for row in table("batches.tsv"):
            height=int(row["height"])
            self.assertTrue(occupied(height))
            self.assertNotIn(row["block"],blocks)
            blocks.add(row["block"])
            self.assertEqual(int(row["confirmed_at"]),height+6)
            start,end=int(row["start"]),int(row["stop"])
            self.assertEqual(interval(height),(start,end))
            self.assertEqual(end-start,B)
            per_file[height]=set()
            for i in range(start,end):
                key=i%4,1+i//4
                self.assertEqual(4*(key[1]-1)+key[0],i)
                self.assertNotIn(key,slots)
                slots.add(key)
                per_file[height].add(key)
        self.assertEqual(len(slots),33280)
        self.assertEqual(set(per_file),set(indices(208)))
        prior=set.union(*(v for h,v in per_file.items() if h<=128))
        short=set.union(*(v for h,v in per_file.items() if 16<h<=32))
        long=set.union(*(v for h,v in per_file.items() if h>128))
        self.assertEqual((len(prior),len(short),len(long)),(20480,2560,12800))
        self.assertTrue(short<=prior and long.isdisjoint(prior))
        self.assertEqual(len(prior|short|long),len(slots))
        for n in range(209):
            self.assertEqual(sum((h-1)%16<10 for h in range(1,n+1)),loaded(n))

    def test_views(self):
        current=set()
        pinned=set()
        deliveries=Counter()
        fields=("timed6","timed8","ordinary6","ordinary8","change0","pinned6","pinned8")
        counts=Counter()
        for row in table("views.tsv"):
            i,h=int(row["inclusion"]),int(row["observed"])
            self.assertGreaterEqual(h,i+6)
            if any(int(row[k]) for k in fields[:5]):
                current.add(row["digest"])
            if int(row["pinned6"])+int(row["pinned8"]):
                pinned.add(row["digest"])
                self.assertEqual(h,i+6)
            for key in fields:
                count=int(row[key])
                counts[key]+=count
                deliveries[i]+=count
        self.assertEqual([counts[k] for k in fields],[450,450,400,400,40,400,400])
        self.assertEqual((len(current),len(pinned),len(current&pinned),len(current|pinned)),(302,50,28,324))
        self.assertEqual(Counter(deliveries.values()),{50:45,58:5})
        self.assertEqual(sum(deliveries.values())*B,650240)

    def test_streams(self):
        records=json.loads((ROOT/"streams.json").read_bytes())
        self.assertEqual(Counter(v["suite"] for v in records),dict(timed=9,change=8,pinned=8,clock=6))
        self.assertEqual(len({v["stdout"] for v in records}),31)
        self.assertEqual(sum(v["logical"] for v in records),355840)
        self.assertEqual(sum(v["final"] for v in records),919040)
        tested=[r for r in records if r["suite"]!="clock"]
        totals=self.s["exposures"]["request_trials"]
        self.assertEqual(sum(z["through_tail_ns"] for z in tested),2383377369844)
        self.assertEqual(sum(z["logical"] for z in tested),320000)
        self.assertEqual(Fraction(*totals["rates"]["invalid_factor"]),Fraction(379,125))
        self.assertEqual(sum(z["deferred_counterfactual"] for z in records if z["suite"]=="clock"),136)
        self.assertIsNone(totals["deferred_counterfactual"])
        self.assertEqual(sum(z["query_steps"]-z["query_by_commit"] for z in tested),179)
        self.assertEqual(sum(z["gate"] for z in tested),11)

    def test_same_identity_join(self):
        rows=table("joined.tsv")
        self.assertEqual(len({(p["suite"],p["turn"],p["origin"]) for p in rows}),1250)
        covered=Counter()
        for row in rows:
            i=int(row["origin"])
            if int(row["commit"]):
                covered[i]+=1
            self.assertEqual(int(row["change"])!=-1,row["suite"]=="change" and (i-1)%16==0)
        self.assertEqual(len(covered),50)
        self.assertEqual(sum(v==25 for v in covered.values()),20)
        self.assertEqual(sum(covered.values()),1068)
        for threshold,expected in enumerate([(479,465,244),(1009,991,529)]):
            basic=[p for p in rows if int(p["commit"]) and
                   max(int(p["delay6"]),int(p["delay8"]))<=threshold]
            all_queries=[p for p in basic if int(p["change"])<=threshold]
            gate=[p for p in all_queries if int(p["gate"])]
            self.assertEqual((len(basic),len(all_queries),len(gate)),expected)
            observed=Counter(x["origin"] for x in all_queries)
            self.assertEqual(len(observed),50)
            self.assertEqual(sum(n==25 for n in observed.values()),(0,12)[threshold])
            v=self.s["joined"]["request_trials"][threshold]
            self.assertEqual((v["joint_regular"],v["joint_all"],v["joint_stream"]),expected)

    def test_marginal_bounds(self):
        # Every binary membership table for up to five observations and three role predicates.
        for n in range(1,6):
            observed=defaultdict(set)
            for rows in product(range(8),repeat=n):
                totals=tuple(sum(bool(k&bit) for k in rows) for bit in (1,2,4))
                observed[totals].add(rows.count(7))
            self.assertEqual(len(observed),(n+1)**3)
            for sizes,entries in observed.items():
                self.assertEqual(entries,set(range(max(0,sum(sizes)-2*n),min(sizes)+1)))


if __name__=="__main__":
    unittest.main(verbosity=2)
