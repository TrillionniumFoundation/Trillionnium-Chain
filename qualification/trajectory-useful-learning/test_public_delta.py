"""Delta exactness, scope failures and query-cost controls. Local only."""
from array import array
from fractions import Fraction as F
from itertools import product
import json
from random import Random
import unittest

import public_delta as delta
import public_delta_run as run
from public_delta import policy


class DeltaTests(unittest.TestCase):
    def test_all_binary_intervals(self):
        token = object()
        for x in product((0,1),repeat=4):
            for bounds in product(((0,0),(0,1),(1,1)),repeat=4):
                low,high = zip(*bounds)
                engine = delta.Margins(token,x)
                engine.update(token,x,low,high)
                self.assertEqual(engine.project(),policy.rules.project(x,low,high))
                self.assertEqual([F(engine.weight(i),engine.denominator) for i in range(4)],
                                 policy.weights(x,low,high))

    def test_random_narrowing_and_large_ticks(self):
        rng = Random(3318)
        for m in (2,3,5,7,9):
            n = 1 << m
            t = 10**49
            x = [rng.randint(-10,10)*t for _ in range(n)]
            token = object()
            engine = delta.Margins(token,x)
            lo,hi = [-20*t]*n,[20*t]*n
            for _ in range(10):
                for i in rng.sample(range(n),rng.randint(0,n)):
                    a = rng.randint(lo[i],hi[i])
                    if i%2:
                        lo[i] = a
                    else:
                        hi[i] = a
                engine.update(token,x,lo,hi)
                before = engine.project()
                self.assertEqual(before,policy.rules.project(x,lo,hi))
                self.assertEqual(sum(F(engine.weight(i),engine.denominator) for i in range(n)),
                                 policy.width(before))
                self.assertEqual(engine.update(token,x,lo,hi),0)
                self.assertEqual(before,engine.project())
            engine.update(token,x,lo,lo)
            self.assertEqual(policy.width(engine.project()),0)

    def test_nontransactional_cross_context_refused(self):
        x = [1,2,-2,4]
        key = object()
        engine = delta.Margins(key,x)
        self.assertRaises(ValueError,engine.project)
        engine.update(key,x,[-1]*4,[2]*4)
        before = engine.project()
        for bad in ((object(),x,[0]*4,[1]*4),(key,[1,2,-2,0],[0]*4,[1]*4),
                    (key,x,[0,0,0,-2],[1]*4),(key,x,[-1]*4,[1,1,1,3]),
                    (key,x,[False]*4,[1]*4),(key,x,[1]*4,[1,1,-1,1]),
                    (key,x,[1]*3,[1]*4)):
            self.assertRaises(ValueError,engine.update,*bad)
            self.assertEqual(before,engine.project())

    def test_frozen_ordinal(self):
        x = [1,2,-2,4]
        for method in policy.METHODS:
            a = policy.Prefix.initial(2,[2,1],0)
            c = delta.Controller(3)
            self.assertEqual(c.ordering(a,x,method),policy.ordering(a,x,method))
            self.assertEqual(c.measure(a,x,3),policy.measure(a,x,3))
            a.add([0,1,2,3],0,1,[2,1,0,2])
            self.assertEqual(c.measure(a,x,3),policy.measure(a,x,3))
            self.assertRaises(ValueError,c.measure,a,x,4)
            self.assertRaises(ValueError,c.ordering,a,x,method)

    def test_reordered_fixed_ranking_need_not_improve_signs(self):
        x = [1,0,0,0]
        y = [0,1,0,0]
        signs = []
        for method in policy.METHODS:
            p = policy.Prefix.initial(2,[1],0)
            c = delta.Controller(1)
            order = c.ordering(p,x,method)
            policy.advance(p,lambda ids,l,h:[y[i] for i in ids],1,order,method,2)
            signs.append(c.measure(p,x,1)[1]["signs"]["strict"])
        self.assertEqual(signs,[1,0])

    def test_query_repetition_refuses(self):
        record = run.Record(0,1,"original")
        record.seen = {0,1}
        record.order = (1,)
        states = [policy.Prefix.initial(2,[1],0) for _ in range(2)]
        for d,s in enumerate(states):
            s.add([0],0,1,[0])
            record.log.append((d,0,array("H",[0]).tobytes(),0,1,(0,)))
        work = dict(batches=2,scored=2,coordinates=31,stdout_bytes=6,stdin_bytes=11,pipe_bytes=17)
        record.validate(states,work)
        self.assertRaises(ValueError,record.validate,states,dict(work,pipe_bytes=16))
        record.log.insert(0,record.log[0])
        self.assertRaises(ValueError,record.validate,states,dict(work,batches=3))


class Receipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        src = run.HERE/"public_delta_results.json"
        cls.report = json.loads(src.read_bytes())
        cls.digest = run.cpu.digest(src)

    def test_frozen_inputs(self):
        doc = self.report
        self.assertEqual(self.digest,"2747a914154b91cc844d559fec53a5f0ed70a423c4c9b2d8106d4a300dce718c")
        self.assertEqual(doc["sources"],run.pins())
        self.assertEqual(doc["plan"],delta.PLAN)
        self.assertEqual(doc["previous_decision"],"Aborted")
        self.assertEqual(doc["new_independent_groups"],0)
        self.assertTrue(doc["audit"]["all_checked_aggregates_equal"])
        for k in ("credit","reward","consensus","production","admission"):
            self.assertIs(doc[k],False)

    def test_every_invocation_counted(self):
        d = self.report
        self.assertEqual(len(d["paired"]),8)
        all_cases = {(c["domain"],c["role"],c["policy"]) for c in d["paired"]}
        self.assertEqual(all_cases,set(product(run.bench.DOMAINS,run.bench.ROLES,policy.METHODS)))
        sums = [r for c in d["paired"] for r in c["runs"]]
        self.assertEqual(len(sums),32)
        work = d["work"]
        for k in ("scored","coordinates","batches","pipe_bytes"):
            self.assertEqual(work["paired_experiment"][k],sum(r[k] for r in sums))
        self.assertEqual(work["program"]["model_pipe_bytes"],sum(r.get("pipe_bytes",0) for r in work.values()))
        self.assertEqual(work["legacy_spots"]["direct_heads"],42)
        self.assertEqual(work["paired_validation"]["representative_points"],56)
        self.assertEqual(work["paired_validation"]["local_masks"],56*4096)

    def test_matching_and_paired_costs(self):
        for case in self.report["paired"]:
            measurements = case["runs"]
            self.assertTrue(case["complete_agreement"])
            self.assertEqual(tuple(t["method"] for t in measurements),run.SEQUENCE)
            for k in ("scored","coordinates","batches","pipe_bytes","stdin_bytes","stdout_bytes"):
                self.assertEqual(len({t[k] for t in measurements}),1)
            for t in measurements:
                self.assertEqual(t["stdout_bytes"],t["scored"]+4)
                self.assertEqual(t["ordering_cpu_ns"]+sum(t["projection_cpu_ns"]),t["analysis_cpu_ns"])
                self.assertEqual(t["analyst_ns"]+1000*t["children_us"],t["cpu_ns"])
                self.assertEqual(t["batches"],case["matching_batches"])
                self.assertLess(t["analysis_cpu_ns"],t["cpu_ns"])
                if t["method"]=="delta":
                    self.assertLessEqual(t["changes"]["suffix_entries"],12*4096)
            for values,(i,j) in zip(case["saved"],((0,1),(3,2)),strict=True):
                for k,v in values.items():
                    self.assertEqual(v,measurements[i][k]-measurements[j][k])


if __name__=="__main__":
    unittest.main()
