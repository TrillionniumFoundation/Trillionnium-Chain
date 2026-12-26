"""Recheck public workload controls, timers and interpretation of the retained measurements."""
from collections import Counter
import csv
from hashlib import sha256
from itertools import permutations
import json
import unittest

from run import HERE, LABELS, ORDER, compact, plan, sources
from verify import BATCHES, history, load, occurrence, sample, serial_budget, verify

OBS=HERE/"observations"


class Design(unittest.TestCase):
    def test_original_fixture(self):
        pins=sources()
        base=HERE.parent/"two_node_replay"
        code=(base/"replay.rs").read_bytes()
        self.assertEqual(code[code.index(b"fn transfers("):code.index(b"fn run(size:")],
                         (HERE/"transfers.rs").read_bytes())
        source=base/"observations/run-1.csv"
        rows=list(csv.DictReader(source.read_text().splitlines()))
        for n in BATCHES:
            target=[[r["tip"],int(r["packet_bytes"]),int(r["attempts"])] for r in rows if int(r["batch"])==n]
            self.assertEqual(pins["historical"][str(n)],target)
            earlier=json.loads((HERE.parent/f"receiver_costs/trace-{n}-1.json").read_bytes())
            self.assertEqual([t[0] for t in target],earlier["ids"])
            self.assertEqual([t[1] for t in target],earlier["sizes"])

    def test_dev_parameters(self):
        f=HERE.parents[2]/"config/pon/devnet-v1.json"
        for label in LABELS:
            self.assertEqual(sha256(f.read_bytes()).hexdigest(),sources()[label]["inputs"]["config/pon/devnet-v1.json"])
        cfg=json.loads(f.read_bytes())
        self.assertTrue(cfg["not_mainnet"])
        self.assertEqual([cfg[k] for k in ("target_spacing_seconds","confirmation_depth",
                            "confirmation_work_multiplier","retarget_interval","max_transactions")],
                         [10,6,6,16,256])

    def test_counterbalance(self):
        for col in zip(*ORDER):
            self.assertEqual(sorted(col),[0,1,2,3])
        self.assertEqual(Counter((a,b) for row in ORDER for a,b in zip(row,row[1:])),
                         Counter(permutations(range(4),2)))
        groups=[plan(i) for i in range(8)]
        for n in BATCHES:
            fixed=[g for g in groups if g[0][1]==n]
            for col in zip(*fixed):
                self.assertEqual(sorted((r[0],r[2]) for r in col),
                                 sorted((a,w) for a in LABELS for w in (1,8)))
            self.assertEqual([g[0][3] for g in fixed],["legacy","authenticated","authenticated","legacy"])

    def test_serial_bound(self):
        rows=[dict(online=100,persistence_pair=60,make=20),dict(online=100,persistence_pair=40,make=30)]
        x=serial_budget(rows)
        self.assertEqual(x["online_over_half_admit_activate"],1)
        self.assertEqual(x["unchanged_admit_activate_ceiling"],[1.66667,2.5])
        self.assertEqual(x["only_make_ceiling"],[1.25,1.42857])


class Records(unittest.TestCase):
    def test_report(self):
        report=verify(OBS)
        self.assertEqual(report,json.loads((HERE/"summary.json").read_bytes()))
        for batch in BATCHES:
            scope=report["history"][str(batch)]
            self.assertEqual(scope["ancestry_per_store"],380)
            self.assertEqual(scope["distinct_tx"],10*batch)
            self.assertEqual(scope["logical_including_tail_per_s"],batch/16)

    def test_retained_paired_effects(self):
        data=verify(OBS)
        contrasts=[z["contrasts"] for z in data["workloads"].values()]
        candidate=[c[f"main_over_candidate_{w}"] for c in contrasts for w in (1,8)]
        threads=[c[f"{name}_1_over_8"] for c in contrasts for name in LABELS]
        self.assertEqual(sum(k["process"]["faster"] for k in candidate),3)
        self.assertEqual(sum(k["process"]["faster"] for k in threads),16)
        self.assertTrue(all(0<x<1 for k in threads for x in k["process_cpu"]["pairs"]))
        totals=[arm["bounds"] for z in data["workloads"].values() for arm in z["timings"].values()]
        self.assertEqual(sum(v["online_over_half_admit_activate"] for v in totals),32)
        self.assertEqual(max(x for v in totals for x in v["only_make_ceiling"]),1.19772)
        self.assertEqual(max(x for v in totals for x in v["unchanged_admit_activate_ceiling"]),1.90515)

    def test_authenticated_counts(self):
        c=verify(OBS)["authenticated_parent_counters"]
        for name in LABELS:
            self.assertEqual(c[name+"_authenticated_producer"],[256,0,256,0,0])
            self.assertEqual(c[name+"_legacy_producer"],[128,0,128,0,0])

    def test_observation_horizon(self):
        for n in BATCHES:
            x=load(OBS,f"history-{n}.json")
            pending=x["blocks"][5][-1][0]
            complete=x["blocks"][6][-1][-1]
            self.assertEqual(pending[:6],[1,5,10,12,False,n])
            self.assertEqual(complete[:6],[1,6,12,12,True,n])
            self.assertEqual(x["final"][0][:6],[1,15,30,12,True,n])
            for j in range(7):
                row=complete.copy()
                row[j]="bad"
                with self.assertRaises(ValueError):
                    occurrence(row,1,7,n)

    def test_incomplete_coverage(self):
        for change in (lambda x:x["blocks"].pop(),lambda x:x["blocks"][6][-1].pop(),
                       lambda x:x["final"].pop(),lambda x:x["blocks"][0].__setitem__(2,"0"*64),
                       lambda x:x["blocks"][12].__setitem__(5,0)):
            x=load(OBS,"history-64.json")
            change(x)
            with self.assertRaises(ValueError):
                history(x,64,sources())

    def test_sample_validation(self):
        first=load(OBS,"receipt.json")["runs"][0]
        hist=load(OBS,"history-64.json")
        for change in (lambda s:s["rows"].pop(),lambda s:s.update(confirmed=1280),
                       lambda s:s["rows"][5].__setitem__(8,0),lambda s:s.update(online=1),
                       lambda s:s["rows"][9].__setitem__(0,10**15),
                       lambda s:s.update(requery=[0,0])):
            s=load(OBS,"group-0.json")[0]
            change(s)
            record=dict(first,stdout=sha256(compact(dict(history=hist,sample=s))).hexdigest())
            with self.assertRaises(ValueError):
                sample(s,record,hist)

    def test_raw_binding(self):
        record=load(OBS,"receipt.json")["runs"][0]
        s=load(OBS,"group-0.json")[0]
        s["rows"][0][0]+=1
        with self.assertRaisesRegex(ValueError,"stdout"):
            sample(s,record,load(OBS,"history-64.json"))


if __name__=="__main__":
    unittest.main()
