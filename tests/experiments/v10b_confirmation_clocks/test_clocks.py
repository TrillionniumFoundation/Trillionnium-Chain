"""Independent finite checks and frozen cross-table reconciliation."""
import csv
from itertools import product
from json import loads
from pathlib import Path
import unittest

from confirmation_clocks import classify,elapsed,ordered,S,PRIOR,digest

R=Path(__file__).resolve().parent/"records"


def table(name):
    with (R/name).open() as f:
        return list(csv.DictReader(f,delimiter="\t"))


class Finite(unittest.TestCase):
    def test_duration(self):
        for a,b,c,d in product(range(7),repeat=4):
            if a<=b<=c<=d:
                seen=[t-u for u in range(a,b+1) for t in range(c,d+1)]
                x,y=elapsed(a,b,c,d)
                self.assertEqual((x,y),(min(seen),max(seen)))
                for deadline in range(8):
                    inside=[t<=deadline for t in seen]
                    self.assertEqual(classify(x,y,deadline),0 if all(inside) else 1 if any(inside) else 2)

    def test_ranks(self):
        options=[(a,b) for a in range(3) for b in range(a,3)]
        for n in range(1,5):
            for v in product(options,repeat=n):
                rows=[sorted(r) for r in product(*(range(a,b+1) for a,b in v))]
                want=[]
                for k in [0,(n-1)//2,(95*n-1)//100,n-1]:
                    col=[x[k] for x in rows]
                    want.append([min(col),max(col)])
                self.assertEqual(ordered(v),want)

    def test_split(self):
        for u,v,w,e in product(range(4),repeat=4):
            # Positive in [u,u+v], scheduled at w, actual invocation at max(u+v,w)+e.
            low=max(0,u-w)
            high=max(0,u+v-w)
            start=max(u+v,w)+e
            for mark in range(u,u+v+1):
                self.assertTrue(low<=max(0,mark-w)<=high<=start-w)
                for duration in range(3):
                    self.assertEqual(start+duration-w,(start-w)+duration)


class Records(unittest.TestCase):
    def test_hashes(self):
        for name,h in {
            "cuts.tsv":"610d952df8a0e60f1df59975c6ad9548b28dc421d6cf907a4c719c1bfdcbd13d",
            "pacing.json":"0d307ab46cc8d78230e4bb900b204452ded1b4807a54279bff3307614505e5a8",
            "positions.tsv":"b109adc85314334d1a583cb73a615107c4970c0d0db7a0df7f5433cff37e7d88",
            "requests.json":"4e71a97c2c73b472f614d6c06bee9950e9bef8fd860600339c8feb1fcbf91fbe",
            "trials.json":"1e2a5daf1a1a4c33b6c35321eaef3a64a4ce18fab8738787a17afcb5d2abaaa3"
        }.items():
            self.assertEqual(digest((R/name).read_bytes()),h)

    def test_origin_and_successor(self):
        cases=table("positions.tsv")
        rows=loads((R/"trials.json").read_bytes())["all_requests"]
        joint={(line["study"],line["trial"],line["inclusion"]) for line in cases}
        self.assertEqual(len(joint),1250)
        with (PRIOR/"records/joined.tsv").open() as f:
            known={(r["suite"],r["turn"],r["origin"]):r for r in csv.DictReader(f,delimiter="\t")}
        self.assertEqual(set(known),joint)
        for item in cases:
            k=item["study"],item["trial"],item["inclusion"]
            self.assertEqual(item["sixth"]=="0",known[k]["commit"]=="1")
        for key,label in (("block","own_block"),("sixth","next_block"),("block_ready","own_release"),
                          ("start","batch"),("creation","creation"),("ready","ready"),
                          ("after_sixth","successor"),("ready8","ready")):
            direct=[sum(int(r[key])==j for r in cases) for j in range(3)]
            self.assertEqual(direct,rows[label]["deadlines"]["8" if key=="ready8" else "6"])
        self.assertEqual(sum(r["block_ready"]=="0" and r["ready"]=="2" for r in cases),1107)
        self.assertGreater(rows["creation"]["quantile_ns"][0][0],6*S)

    def test_paced(self):
        data=table("cuts.tsv")
        counts=loads((R/"pacing.json").read_bytes())
        for v in data:
            self.assertTrue(v["reader"]=="0" or int(v["reader"])>=int(v["floor"]))
            if v["unreleased6"]=="1":
                self.assertEqual((v["active6"],v["positive6"]),("2","2"))
        for k in ("6","8"):
            rows=[v for v in data if v["seconds"]==k]
            expected=counts[k]
            self.assertEqual(len({(v["study"],v["trial"]) for v in rows}),16)
            self.assertEqual(len(rows),expected["selected"])
            pending=sum(v["verified"]=="1" and v["positive6"]=="2" for v in rows)
            self.assertEqual(pending,expected["verified_without_answer"])
            self.assertEqual([sum(int(v["positive6"])==j for v in rows) for j in range(3)],expected["answer"])
        ex=next(v for v in data if (v["study"],v["trial"],v["height"],v["seconds"])==("timed","0","129","6"))
        self.assertEqual([ex[k] for k in ("floor","reader","verified","positive6")],["129","134","1","2"])

    def test_requests(self):
        d=loads((R/"requests.json").read_bytes())
        for name in ("from_start","from_due"):
            hits=sum(z[name]["deadlines"]["250"][0] for z in d.values())
            self.assertEqual(hits,2540 if name=="from_start" else 1415)
        self.assertEqual(sum(z["newer_view"] for z in d.values()),1499)
        self.assertEqual(sum(z["verified_by_due"] for z in d.values()),2335)
        self.assertEqual(sum(z["missing"]["deadlines"]["0"][2] for z in d.values()),199)
        self.assertEqual(sum(z["missing"]["deadlines"]["0"][1] for z in d.values()),6)


if __name__=="__main__":
    unittest.main(verbosity=2)
