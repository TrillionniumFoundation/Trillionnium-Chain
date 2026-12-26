"""Source, schedule, nested attribution and real retained evidence checks."""
import json
import unittest
from collections import Counter
from itertools import permutations

from shape import classify, compute, prefix_visits, relation, sizes
from verify import (FIELDS, HERE, REPLAY, HISTORIES, generated, interval, load_original, order,
                    summarize, unpack)


class Scope(unittest.TestCase):
    def test_prior_claims_still_present(self):
        old=load_original(REPLAY)
        self.assertEqual(len(FIELDS),72)
        self.assertEqual(len(set(FIELDS)),72)
        original=(REPLAY/"observer.rs").read_text()
        caller=generated(REPLAY).decode()
        for text in ("observe((&a, &b)", "confirmations(&batch.queries", "root(&x.2)", "assert_eq!(all, done)",
                     ".packet(*block)", "stats[\"production_activation\"]","b.admit(&peer", "b.activate_observed"):
            self.assertGreater(original.count(text),0)
            self.assertEqual(original.count(text),caller.count(text))
        self.assertEqual(caller.count("snapshot(&b,probing)"),3)
        for n,h in HISTORIES.items():
            self.assertEqual(old.sha(REPLAY/f"observations/history-{n}.json"),h)

    def test_order(self):
        old=load_original(REPLAY)
        for n in (64,256):
            groups=[g for b,g in (order(old,i) for i in range(8)) if b==n]
            for column in zip(*groups):
                self.assertEqual(sorted(column),list(range(4)))
            links=Counter((a,b) for group in groups for a,b in zip(group,group[1:]))
            self.assertEqual(links,Counter(permutations(range(4),2)))

    def test_disjoint_versus_nested(self):
        # Fabricated counters are only for the structural check. Several legitimate
        # nested intervals can together exceed their outer timer.
        values=dict.fromkeys(FIELDS,0)
        for name in ("admission","admission_persistence","verify_state"):
            values[name+"_calls"]=1
            values[name+"_wall_ns"]=95
        interval(list(values.values()),0,100)
        with self.assertRaises(ValueError):
            interval(list(values.values()),1,100)
        for field in ("delta_rows_observed","decode_calls","complete_hits","execution_parent_full_root"):
            with self.assertRaises(ValueError):
                interval(list(dict(values,**{field:1}).values()),0,100)
        values["admission_persistence_wall_ns"]=96
        with self.assertRaises(ValueError):
            interval(list(values.values()),0,100)


class Usage(unittest.TestCase):
    def test_prefix_identity(self):
        costs=relation([1]*16,4)
        for h in range(1,17):
            self.assertEqual(sum(a+b for a,b in costs[:h]),prefix_visits(h))
        self.assertEqual(prefix_visits(16),531)
        with self.assertRaises(ValueError):
            prefix_visits(0)

    def test_two_sizes(self):
        for n in (64,256):
            big,small=sizes(n)[0],sizes(n)[-1]
            for k in range(65):
                for i in range(k+1):
                    amount=big*i+small*(k-i)
                    self.assertEqual(classify(n,k,amount),[i,k-i])
                    with self.assertRaises(ValueError):
                        classify(n,k,amount+1)
            with self.assertRaises(ValueError):
                classify(n,1,2*big-small)

    def test_shape(self):
        out=compute(HERE/"observations")
        self.assertEqual(out,json.loads((HERE/"shape.json").read_bytes()))
        self.assertEqual(out["intervals"],512)
        for counts in out["within_history"].values():
            for stage in counts.values():
                self.assertEqual(stage["pairs"],8)
                self.assertEqual(stage["later_higher"],8)
        for k,row in out["per_run"].items():
            big,small=sizes(int(k.split("_")[0]))[0],49508
            self.assertEqual(row["loaded_and_empty_visits"],[425,106])
            self.assertEqual(row["observed_bytes"],425*big+106*small)
            self.assertEqual(row["hit_input_byte_bounds"],
                             [409*big+106*small,415*big+100*small])
            self.assertEqual(row["observed_delta_rows"],2690)
            self.assertGreater(row["ratio"],34)


class Native(unittest.TestCase):
    def test_summary(self):
        out=summarize(HERE/"observations")
        self.assertEqual(out,json.loads((HERE/"summary.json").read_bytes()))
        self.assertEqual(out["identical_build_inputs"],{"linked":True,"cargo_json":True})

    def test_restarts(self):
        samples=json.loads((HERE/"observations/group-0.json").read_bytes())
        for s in samples:
            a=s["arm"]
            x=unpack(s,a)
            self.assertEqual(sum(r[0]>0 for r in s["probes"]),15 if a>=2 else 0)
            self.assertEqual(len(x["phase"]),16 if a%2 else 0)
            s["probes"][1][0]=0 if a>=2 else 1
            with self.assertRaises(ValueError):
                unpack(s,a)

    def test_no_counter_on_control(self):
        sample=json.loads((HERE/"observations/group-0.json").read_bytes())[0]
        sample["probes"][0][2]=[0]*len(FIELDS)
        with self.assertRaises(ValueError):
            unpack(sample,0)


if __name__=="__main__":
    unittest.main()
