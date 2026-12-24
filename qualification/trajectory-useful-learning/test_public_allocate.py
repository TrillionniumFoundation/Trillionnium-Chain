"""Exact allocation checks, queue invariants and aggregate historical measurements."""
from dataclasses import replace
from fractions import Fraction as F
import public_allocate_panel as future
from itertools import combinations, product
import json
from random import Random
import unittest

import public_allocate as a
import public_allocate_controls as examples
import public_allocate_run as runner


class Sharpness(unittest.TestCase):
    def test_per_mask_sum_and_all_subsets(self):
        rng = Random(371412)
        for _ in range(12):
            x = [rng.randint(-7,5) for _ in range(8)]
            intervals = [sorted(rng.choices(range(-6,9),k=2)) for _ in x]
            low,high = map(list,zip(*intervals))
            shares = a.weights(x,low,high)
            initial = a.width(a.rules.project(x,low,high))
            self.assertEqual(initial,sum(shares))
            for k in range(9):
                best = min(initial-sum(shares[i] for i in ids) for ids in combinations(range(8),k))
                order = sorted(range(8),key=lambda i:-shares[i])
                self.assertEqual(sum(shares[i] for i in order[k:]),best)
                done = [rng.randint(low[i],high[i]) if i in order[:k] else None for i in range(8)]
                lo = [low[i] if z is None else z for i,z in enumerate(done)]
                hi = [high[i] if z is None else z for i,z in enumerate(done)]
                self.assertEqual(a.width(a.rules.project(x,lo,hi)),best)

    def test_less_width_can_decide_fewer_signs(self):
        x = [1,0,0,0]
        values = [[0],[1],[0],[0]]
        left,right = [examples.trial(x,values,m,2) for m in a.METHODS]
        self.assertEqual((a.width(left[0]),a.width(right[0])),(F(7,12),F(1,3)))
        self.assertEqual((left[1]["signs"]["strict"],right[1]["signs"]["strict"]),(1,0))

    def test_saturation_breaks_global_width_optimality(self):
        x = [1]*4
        panel = [[v]*17 for v in (1,1,0,0)]
        early,greedy = [examples.trial(x,panel,m,17) for m in a.METHODS]
        self.assertEqual((a.width(early[0]),a.width(greedy[0])),(2,F(5,2)))

    def test_binary_and_synthetic_receipt(self):
        path = runner.HERE/"public_allocate_synthetic.json"
        self.assertEqual(runner.cpu.digest(path),"e1852c63b18e58cdb4315bdfd315e65ed9a4978e68088c86ca571e34c361db0a")
        truth = json.loads(path.read_bytes())
        self.assertEqual(examples.binary(),truth["binary"])
        self.assertEqual(examples.varied(),truth["varied"])
        self.assertEqual(truth["binary"]["total"],720)
        self.assertGreater(truth["binary"]["reverse_changed_signs"],0)

    def test_exact_zero_width_requires_all_endpoints_equal(self):
        for values in product((0,1),repeat=4):
            projected = a.rules.project((0,1,1,0),values,values)
            self.assertEqual(a.width(projected),0)
        self.assertRaises(ValueError,a.weights,[0,1],[0,0],[1,1])
        self.assertRaises(ValueError,a.weights,[0]*4,[1]*4,[0]*4)


class Queue(unittest.TestCase):
    def test_caps_and_tails(self):
        rng = Random(1321)
        for height in (1,16,17,19,33,65,114):
            pivot = a.pivot(height)
            self.assertTrue(pivot%16 == 0 and pivot <= 7*height/8 < pivot+16)
            for method in a.METHODS:
                m = 3
                n = 1 << m
                x = [rng.randint(0,height//2) for _ in range(n)]
                values = [[rng.randrange(2) for _ in range(height)] for _ in range(n)]
                state = a.Prefix.initial(m,[1]*height,0)
                read = set()
                def block(ids,l,h):
                    self.assertTrue(l < h <= height and h-l <= 16)
                    for i in ids:
                        for j in range(l,h):
                            self.assertNotIn((i,j),read)
                            read.add((i,j))
                    return [sum(values[i][l:h]) for i in ids]
                runner.harness.advance(state,lambda _,ids,l,h:block(ids,l,h),0,pivot,max(x))
                order = a.ordering(state,x,method)
                caps = a.schedule(state,max(x))
                caps = sorted(set(caps) | set(range(state.rows,max(caps),13)))
                portion = sorted(a.weights(x,state.lower,state.upper),reverse=True)
                start = state.rows
                for cap in caps:
                    a.advance(state,block,max(x),order,method,cap)
                    bounds,_ = a.measure(state,x,height)
                    self.assertEqual(state.rows,len(read))
                    self.assertLessEqual(len(read),cap)
                    if method=="width":
                        k = (cap-start)//(height-pivot)
                        self.assertLessEqual(a.width(bounds),sum(portion[k:]))
                self.assertEqual(a.width(bounds),0)
                truth = a.rules.oracle.minimum(x,list(map(sum,values)))[m:]
                a.rules.audit(bounds,truth,height)

    def test_partial_queue_invalid(self):
        s = a.Prefix.initial(2,[1]*16,0)
        for bad in ([1,2,3],[0,1,2,2,3],[0,1,2,3,4],[False,1,2,3]):
            self.assertRaises(ValueError,a.advance,s,None,1,bad,"width",10)
        self.assertRaises(ValueError,a.advance,s,None,1,list(range(4)),"width",-1)
        self.assertRaises(ValueError,a.ordering,s,[1]*4,"adaptive")
        s.add([0],0,1,[1])
        self.assertRaises(ValueError,a.schedule,s,2)

    def test_budget_scale(self):
        self.assertEqual(a.pivot(923),800)
        self.assertEqual(a.pivot(433),368)
        self.assertRaises(ValueError,a.pivot,0)
        rows = [dict(cpu_ns=2_000_000_000,cap=1),dict(cpu_ns=3_000_000_001,cap=2)]
        table = a.classify_cpu(rows)
        self.assertIsNone(table["1"])
        self.assertEqual((table["2"],table["3"],table["4"]),(1,1,2))
        self.assertRaises(ValueError,a.classify_cpu,rows[::-1])


class Prospective(unittest.TestCase):
    def setUp(self):
        self.panel = future.Panel("opaque", (0,2), (1,3), 17, 0, (1,)*17,
                                  (1,1,1,1), F(1,4))

    def test_public_rule_without_history(self):
        def score(panel,ids,l,h):
            return tuple((h-l)*int(i<2) for i in ids)
        for method,expected in zip(a.METHODS,(2,F(5,2))):
            result = future.observe(replace(self.panel,method=method),lambda p: True,score)
            self.assertEqual(result["rows"],17)
            self.assertEqual(result["width_ppm"],round(float(expected*10**6/17),9))
            self.assertNotIn("revision",result)
            self.assertFalse(result["reward"])
        self.assertRaises(ValueError,future.observe,self.panel,lambda p:False,score)

    def test_withdrawal_discards_partial_read(self):
        valid = [True]
        def score(panel,ids,l,h):
            valid[0] = False
            return tuple(0 for i in ids)
        self.assertRaises(ValueError,future.observe,self.panel,lambda p:valid[0],score)

    def test_malformed_profile(self):
        for update in (dict(revision=""),dict(target_slots=(0,1)),dict(fraction=0.5),
                       dict(input_maxima=(1,3)),dict(unit=16),dict(opposite_values=(1,2))):
            self.assertRaises(ValueError,replace(self.panel,**update).verify)


class Receipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = runner.HERE/"public_allocate_results.json"
        cls.record = json.loads(path.read_bytes())
        cls.digest = runner.cpu.digest(path)

    def test_versions_and_limits(self):
        r = self.record
        self.assertEqual(self.digest,"cb11e0feb4f394676c829a25a07d2a988ec4acd409aa9ac3efcc04ba94d86653")
        self.assertEqual(r["sources"],runner.pins())
        self.assertEqual(r["plan"],a.PLAN)
        self.assertEqual(r["previous_decision"],"Aborted")
        self.assertEqual(r["new_independent_groups"],0)
        for key in ("admission","credit","reward","consensus","production"):
            self.assertIs(r[key],False)
        self.assertEqual(r["work"]["shared_fit"]["regional_masks"],8192)
        self.assertEqual(r["work"]["legacy_spots"]["expanded_winners"],35420)

    def test_primary_and_historical_separated(self):
        for d in self.record["allocation"].values():
            for performances in d.values():
                for name,s in performances.items():
                    self.assertEqual([t["levels"] for t in s["trace"]],[[str(v)] for v in a.LEVELS])
                    self.assertEqual(s["last_complete_cap_by_cpu_second"],a.classify_cpu(s["trace"]))
                    self.assertEqual(s["trace"][-1]["remaining"],0)
                    self.assertEqual(s["trace"][-1]["width_ppm"],0)
                    self.assertEqual(s["trace"][-1]["pipe_bytes_if_stopped"],s["work"]["pipe_bytes"])
                    self.assertTrue(all(t["cap"]>=t["rows"] for t in s["trace"]))
        for name,record in self.record["retrospective"].items():
            by_cap = {r["cap"]:r for r in record["trace"]}
            self.assertTrue(set(runner.HISTORICAL)<=by_cap.keys())
            target = by_cap[3657856]
            expected = (2,19) if name=="rounds" else (10,52)
            self.assertEqual((target["signs"]["strict"],target["order"]["strict"]),expected)

    def test_meter_and_full_coverage(self):
        r = self.record
        all_runs = [m for domain in r["allocation"].values() for m in domain.values()]
        all_runs.append(r["retrospective"])
        profiles = [row for task in all_runs for row in task.values()]
        self.assertEqual(len(profiles),10)
        n = sum(len(p["trace"]) for p in profiles)
        checks = r["work"]["checks"]
        self.assertEqual((checks["local_bounds"],checks["directions"],checks["pair_bounds"]),
                         (n*4096,n*12,n*66))
        for k in ("pipe_bytes","scored","coordinates"):
            self.assertEqual(sum(p["work"][k] for p in profiles),r["work"]["policies"][k])
        self.assertEqual(sum(v.get("pipe_bytes",0) for v in r["work"].values()),
                         r["work"]["program"]["model_pipe_bytes"])


if __name__ == "__main__":
    unittest.main()
