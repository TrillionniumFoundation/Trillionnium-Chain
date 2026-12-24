"""Small-game ground truths, confidence arithmetic, stop counterexamples and published summaries."""
from dataclasses import asdict
from fractions import Fraction as F
from itertools import permutations, product
import json
from math import factorial
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import unittest
import subprocess
import sys

import public_budget_run as run
from public_budget_run import bench, exact, sample, prefix
from public_group import shares


def paired_game(a,b):
    return [min(x,y) for y in b for x in a]


def mock_tables():
    values = [[(m.bit_count(),12-m.bit_count()) for m in range(4096)] for _ in range(2)]
    score = run.scorer(values,(0,0))
    result = {}
    for n in (6,24):
        k = n//2
        if n == 6:
            positive = [(2,)*6]*3
        else:
            positive = [(F(1,2),)*24,(1,)*k+(0,)*k,(0,)*k+(1,)*k]
        result[n] = positive+[tuple(-x for x in s) for s in positive]
    return score,result


class Exact(unittest.TestCase):
    def test_400_complete_games(self):
        count = 0
        for p,q in product((1,2),repeat=2):
            for a,b in product(product((0,1),repeat=1<<p),product((0,1),repeat=1<<q)):
                combined = paired_game(a,b)
                self.assertEqual(run.exhaustive.joint(a,b),exact.minimum(a,b))
                self.assertEqual(exact.minimum(a,b),shares(combined)["signed"])
                self.assertEqual(exact.local(combined),shares(combined)["signed"])
                count += 1
        self.assertEqual(count,400)

    def test_signed_thresholds_and_ties(self):
        rng = Random(7)
        for _ in range(25):
            a,b = [[rng.randrange(-5,7) for _ in range(n)] for n in (4,8)]
            self.assertEqual(run.exhaustive.joint(a,b),exact.minimum(a,b))
            self.assertEqual(exact.minimum(a,b),shares(paired_game(a,b))["signed"])
        for x in (-5,0,1,5):
            groups = exact.buckets([0,1,1,3])
            self.assertEqual(list(exact.sums(x, groups)),[min(x,0),2*min(x,1),min(x,3)])

    def test_shared_owner_cannot_be_copied(self):
        # A and B are necessary on the left. A is also required on the right.
        represented_twice = exact.minimum([0,0,0,1],[0,1])
        represented_once = shares([0,0,0,1])["signed"]
        self.assertEqual(represented_once,(F(1,2),F(1,2)))
        self.assertEqual(represented_twice[0]+represented_twice[2], F(2,3))

    def test_grouping_interaction_identity(self):
        # With three positions and the first pair coarsened, only the three-way dividend differs.
        for v in product((0,1),repeat=8):
            fine = exact.local(v)
            coarse = exact.local([v[0],v[3],v[4],v[7]])
            interaction = sum((-1)**(3-m.bit_count())*x for m,x in enumerate(v))
            self.assertEqual(fine[0]+fine[1]-coarse[0],F(interaction,6))

    def test_full_size_symmetric_case(self):
        local = [i.bit_count() for i in range(4096)]
        self.assertEqual(exact.minimum(local,local), (F(1,2),)*24)
        self.assertEqual(exact.minimum(local,[12]*4096), (1,)*12+(0,)*12)

    def test_masks_and_prior_partition(self):
        self.assertEqual({exact.predecessor_mask(i) for i in range(4096)},set(range(4096)))
        for i in range(64):
            physical = sum(3 << (2*j) for j in range(6) if i >> j & 1)
            self.assertEqual(exact.predecessor_mask(physical),i*65)
        for bad in ([],[True,1],[0,1,2],[0]*8192):
            with self.assertRaises(ValueError):
                exact.width(bad)

    def test_reverse_can_help_or_hurt(self):
        parity = [m.bit_count() % 2 for m in range(8)]
        unanimity = [int(m==7) for m in range(8)]
        for game, ratio in ((parity,2),(unanimity,F(1,2))):
            var,rev = exact.permutation_moments(game,exact.local(game))
            self.assertEqual(2*rev/var,ratio)

    def test_affine_offset_and_efficiency(self):
        affine = [-4,1,2,7]
        self.assertEqual(exact.local(affine), (5,6))
        self.assertEqual(exact.permutation_moments(affine,(5,6)), (0,0))
        with self.assertRaises(ValueError):
            exact.permutation_moments(affine,(5,5))
        self.assertEqual(bench.ticks(F(1,7),42),6)
        with self.assertRaises(ValueError):
            bench.ticks(F(1,7),41)


class Sample(unittest.TestCase):
    def test_first_hit_including_reverse(self):
        orders = list(permutations(range(3)))
        for mask in range(256):
            rare = {i for i in range(8) if mask >> i & 1}
            paired = rare | {7-i for i in rare}
            forward = reverse = 0
            for order in orders:
                seen = {0,*exact.paths(order)}
                other = {0,*exact.paths(order[::-1])}
                forward += bool(rare & seen)
                reverse += bool(rare & (seen|other))
            self.assertEqual(run.tail.hits(3,rare), F(forward,6))
            self.assertEqual(run.tail.hits(3,paired), F(reverse,6))

    def test_random_unit_and_full_chain(self):
        f, _ = mock_tables()
        for n,size in ((6,14),(24,26)):
            orders = list(sample.orders(n,0))
            self.assertEqual(len(orders),128)
            self.assertEqual(orders,list(sample.orders(n,0)))
            for order in orders:
                steps,visited = sample.path(order,f)
                self.assertEqual(len(set(visited)),size)
                self.assertEqual([sum(v) for v in zip(*steps)], [12]*3+[-12]*3)
                self.assertEqual(visited[:2], [(0,0),(1,0)])
        with self.assertRaises(ValueError):
            sample.path([0]*6,f)

    def test_confidence_family_and_strictness(self):
        self.assertEqual(sample.FAMILY,1080)
        self.assertGreater(sum(sample.LOG_BOUND**i/factorial(i) for i in range(40)),40*1080)
        target = sample.Target([1,0,-1],1)
        complete = target.evaluate([128,0,-128],128,128)
        self.assertEqual((complete["certified_signs"], complete["certified_pairs"]), (2,3))
        none = target.evaluate([8,0,-8],8,8)
        self.assertEqual((none["certified_signs"], none["certified_pairs"]), (0,0))
        tied = target.evaluate([8,8,-8],8,8)
        self.assertEqual((tied["sign_hits"],tied["pair_hits"]),(2,2))

    def test_symmetric_costs_and_calibration(self):
        score,truth = mock_tables()
        charges = [[10**6]*4096]*2
        for n in (6,24):
            sample_report = sample.summarize(n,truth[n],12,score,charges,repeats=2)
            guarantee = prefix.guaranteed(n,charges)
            for method in sample.METHODS:
                rows = sample_report[method]
                for k,row in rows["fixed"].items():
                    m = int(k)//(2 if method=="reverse" else 1)
                    self.assertEqual(m,row["independent_units"])
                    self.assertEqual(len(row["first"]["metrics"]),6)
                    self.assertEqual(row["first"]["cpu_ns"],row["first"]["evaluations"]*10**6)
                    self.assertEqual(row["calibration"]["repeats"],2)
                    self.assertEqual(row["calibration"]["mean_metrics"][1]["rmse_ppm"],0)
                    self.assertNotIn("certified_pairs",row["calibration"]["mean_metrics"][0])
                for m,g in zip(rows["first_budget"], guarantee[method], strict=True):
                    self.assertGreaterEqual(m["complete_units"],g["guaranteed_independent_units"])
                    self.assertLessEqual(m["evaluations"],m["evaluation_limit"])
                    self.assertNotIn("certified_signs",m["metrics"][0])

    def test_exact_mask_visibility(self):
        for n in (2,3,4):
            orders = list(permutations(range(n)))
            for method in sample.METHODS:
                probability = prefix.visibility(n,2,method)
                pairs = list(product(orders,repeat=2)) if method == "independent" else [(a,a[::-1]) for a in orders]
                seen = [0]*(1<<n)
                for a,b in pairs:
                    for m in {0,*exact.paths(a),*exact.paths(b)}:
                        seen[m] += 1
                for m,count in enumerate(seen):
                    self.assertEqual(F(count,len(pairs)),probability[m.bit_count()])
        for n in (6,24):
            r = prefix.expected_work(n,[[10**6]*4096]*2)
            for length,independent in r["independent"].items():
                self.assertLessEqual(independent["expected_masks"],r["reverse"][length]["expected_masks"])
                self.assertAlmostEqual(independent["expected_masks"]*1e6,
                                       independent["expected_cpu_ns"],delta=.001)

    def test_too_little_cpu(self):
        charges = [[10**12]*4096]*2
        bounds = prefix.guaranteed(24,charges)
        for rows in bounds.values():
            for row in rows:
                self.assertEqual(row["guaranteed_independent_units"],0)
                self.assertIsNone(row["illustrative_radius_ppm"])
        score,truth = mock_tables()
        rows = sample.summarize(24,truth[24],12,score,charges,repeats=1)
        self.assertTrue(all(r["paths"] == 0 for r in rows["reverse"]["first_budget"]))

    def test_symmetric_stopping_by_enumeration(self):
        # Every first pair always fits. Up to four units, all 81 streams for each configuration.
        draws = list(product((-1,0,1),repeat=4))
        for prices in product((1,2,3),repeat=3):
            costs = dict(zip((-1,0,1),prices,strict=True))
            cap = sum(sorted(prices)[-2:])
            stopped = [prefix.prefix_mean(d,costs,cap) for d in draws]
            fixed = [F(sum(d[:2]),2) for d in draws]
            self.assertEqual(sum(stopped),sum(fixed))
            for convex in (abs,lambda x:x*x,lambda x:max(x-F(1,3),0)):
                self.assertLessEqual(sum(map(convex,stopped)),sum(map(convex,fixed)))

    def test_hardware_cost_selection_bias(self):
        # A first positive value makes the second unit affordable. The event is not symmetric.
        sequences = list(product((-1,1),repeat=2))
        stopped = [F(x+y,2) if x==1 else F(x) for x,y in sequences]
        self.assertEqual(sum(stopped)/len(sequences),-F(1,4))
        # The first unit is not guaranteed. Conditioning on any completion biases the outcome.
        prices = {-1:2,1:1}
        eligible = [v for d in sequences if (v := prefix.prefix_mean(d,prices,1)) is not None]
        self.assertEqual(sum(eligible)/len(eligible),1)


class UnseenSensitivity(unittest.TestCase):
    def test_small_subsets_all_unknown_completions(self):
        for a,b in product(product((0,1),repeat=4), repeat=2):
            left = tuple(tuple(a[i] if i%2 else bound for i in range(4)) for bound in (0,1))
            right = tuple(tuple(b[i] if i<2 else bound for i in range(4)) for bound in (0,1))
            ranges = run.envelope.enclose(left,right)+run.envelope.enclose(right,left)
            direct = exact.local(paired_game(a,b))
            self.assertTrue(all(lo <= v <= hi for (lo,hi),v in zip(ranges,direct,strict=True)))

    def test_coarse_mask_coverage(self):
        score,truth = mock_tables()
        layers = [[(v.bit_count(),12-v.bit_count()) for v in range(4096)] for _ in range(2)]
        visible = {(d,65*i) for i in range(64) for d in range(2)}
        for seen,expected in ((set(),0),(visible,6)):
            bands = run.envelope.intervals(6,seen,layers,(0,0),12)
            for b,t in zip(bands,truth[6],strict=True):
                result = run.envelope.audit(b,t,12)
                self.assertEqual(result["strict_signs"],expected)
                self.assertEqual(result["mean_width_ppm"],0 if seen else 2_000_000)
        # A mask value outside the observed set cannot affect the bound.
        visible.remove((0,0))
        a = list(run.envelope.intervals(6,visible,layers,(0,0),12))
        layers[0][0] = (12,0)
        b = list(run.envelope.intervals(6,visible,layers,(0,0),12))
        self.assertEqual(a,b)

    def test_changed_measures_are_rejected(self):
        v = dict(plan=bench.PLAN,schema="private-budget-workspace-v1",
                 implementation=bench.native.cpu.digest(bench.HERE/"public_budget_native.py"),
                 unit=12,controls=[0,0],tables=[[(0,0)]*4096]*2,charges=[[1]*4096]*2,
                 work={d:{"cpu_ns":4096,"replay_calls":12288} for d in bench.DOMAINS})
        run.validate(v)
        for change in ({"plan":"wrong"},{"unit":True},{"controls":[0,13]},
                       {"tables":[[(0,0)]*4095]*2},{"charges":[[1]*4096,[2]*4096]}):
            with self.assertRaises(ValueError):
                run.validate(v|change)


class Recovery(unittest.TestCase):
    def test_scope_corruption_and_interrupted_prefix(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"checkpoint"
            self.assertEqual(bench.restore(path,"bound")[0],[])
            meter = bench.native.cost.Meter(analyst_ns=12800,replay_calls=384)
            item = dict(binding="bound",rows=[[1,2]]*128,costs=[100]*128,meter=asdict(meter))
            bench.store_private(path,item)
            self.assertEqual(bench.restore(path,"bound"),(item["rows"],item["costs"],meter))
            with self.assertRaises(ValueError):
                bench.restore(path,"stale")
            raw = json.loads(path.read_bytes())
            raw["record"]["rows"][0][1] += 1
            path.write_text(json.dumps(raw))
            with self.assertRaises(ValueError):
                bench.restore(path,"bound")
            bench.store_private(path,item|dict(costs=[100]*127))
            with self.assertRaises(ValueError):
                bench.restore(path,"bound")
            bench.store_private(path,item)
            path.chmod(0o644)
            with self.assertRaises(ValueError):
                bench.restore(path,"bound")

    def test_process_loss_before_or_after_snapshot_replace(self):
        child = """
import os,sys
from pathlib import Path
import public_budget_native as b
from dataclasses import asdict
folder = Path(sys.argv[1])
path = folder/"state"
phase = int(sys.argv[2])
original = os.replace
def change(src,dst):
    if phase == 1:
        os._exit(71)
    original(src,dst)
    os._exit(72)
os.replace = change
b.store_private(path,dict(binding="p",rows=[[1,1]]*256,costs=[1]*256,
                          meter=asdict(b.native.cost.Meter(analyst_ns=256,replay_calls=768))))
"""
        with TemporaryDirectory() as folder:
            path = Path(folder)/"state"
            meter = bench.native.cost.Meter(analyst_ns=128,replay_calls=384)
            bench.store_private(path,dict(binding="p",rows=[[1,1]]*128,costs=[1]*128,meter=asdict(meter)))
            for phase in (1,2):
                out = subprocess.run([sys.executable,"-B","-c",child,folder,str(phase)],
                                     cwd=bench.HERE,capture_output=True,timeout=30)
                self.assertEqual(out.returncode,70+phase)
                self.assertEqual(len(bench.restore(path,"p")[0]),128*phase)

    def test_448_mapping_and_independent_build(self):
        tables = [[[i+d,i+1] for i in range(4096)] for d in range(2)]
        values = {str(m):[table[exact.predecessor_mask(m)].copy() for table in tables]
                  for m in bench.previous.design()}
        self.assertEqual(run.rebuild.validate_mapping(values,tables),1792)
        values["0"][0][0] += 1
        with self.assertRaises(ValueError):
            run.rebuild.validate_mapping(values,tables)
        original = bench.validate()["local_measurements"]["binary"]
        self.assertEqual(original["shadow"],run.rebuild.BIN["shadow"])
        for k in bench.native.cpu.BINS:
            self.assertNotEqual(original[k],run.rebuild.BIN[k])


class Published(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((bench.HERE/"public_budget_results.json").read_bytes())

    def test_research_scope(self):
        d = self.data
        old = bench.validate()
        self.assertEqual((d["plan"],d["protocol_sha256"],d["prior"]),(bench.PLAN,bench.PROTOCOL,bench.PRIOR))
        self.assertEqual(set(d["source_pins"]),set(run.INPUTS))
        for k,digest in d["source_pins"].items():
            self.assertEqual(bench.native.cpu.digest(bench.HERE/k),digest)
        self.assertEqual(d["history_excluded"],423)
        self.assertEqual(d["historical_decision"],"Aborted")
        self.assertEqual(d["version_locks"],old["version_locks"])
        self.assertEqual(d["work"]["binary"],old["local_measurements"]["binary"])
        self.assertEqual(d["costs"],dict.fromkeys(bench.native.observed.gate.COST_FIELDS))
        self.assertIs(d["individual_values_published"],False)
        self.assertIs(d["issued_receipt"],False)
        for k in ("real_users","fresh_groups","new_attempts","additional_alpha_ppm"):
            self.assertEqual(d[k],0)
        for k,v in bench.native.observed.prior._scope().items():
            if k != "schema":
                self.assertEqual(d[k],v)

    def test_native_coverage(self):
        d = self.data
        self.assertTrue(d["old_games_448_match"])
        direct = d["supplementary_explicit_audit"]
        self.assertEqual(direct["joint_masks_per_model"],1 << 24)
        self.assertEqual(direct["exact_signed_values_matched"],48)
        self.assertEqual(direct["native_calls"],0)
        self.assertEqual([v["retail"] for v in direct["limiting_domains"]],[3246,0])
        for c in direct["limiting_domains"]:
            self.assertEqual(c["airline"]+c["retail"]+c["tie"],1<<24)
        for item in d["supplementary_sparse_paths"]:
            for method in sample.METHODS:
                data = item[method]
                for k in sample.LENGTHS:
                    self.assertAlmostEqual(data["no_hit_probability"][str(k)],
                                           (1-data["unit_hit_probability"])**(k//(1 if method=="independent" else 2)))
        self.assertEqual([v["nonzero_retail_signs"] for v in d["supplementary_sparse_paths"]],[12,0])
        alternate = d["alternate_build_calibration"]
        self.assertEqual(alternate["binary"],run.rebuild.BIN)
        self.assertEqual(alternate["aggregate_games_checked"],132)
        self.assertEqual(alternate["cross_build_equal_accuracy_values"],1792)
        self.assertEqual(alternate["direct_heads_checked"],2688)
        self.assertFalse(alternate["previous_individual_values_available"])
        self.assertEqual(bench.native.cpu.digest(bench.HERE/"public_budget_rebuild.md"),alternate["note"])
        self.assertEqual((d["regional_masks"],d["regional_direct_masks"],d["orders_enumerated"]),
                         (8192,14,720))
        for k in bench.DOMAINS:
            w = d["work"][k]
            self.assertEqual(w["replay_calls"],4096*3)
            self.assertEqual(w["pipe_bytes"], w["stdin_bytes"]+w["stdout_bytes"])
            self.assertEqual(w["cpu_ns"],w["analyst_ns"]+1000*w["children_us"])
        self.assertEqual(d["work"]["consumer_and_inventory"]["logits"],119493)
        self.assertEqual(d["work"]["shards"]["stat_rows"],7725)

    def test_sampling_and_envelopes(self):
        d = self.data
        self.assertEqual(d["first_family"],1080)
        self.assertEqual(d["calibration_repeats"],256)
        self.assertEqual(d["metric_order"],[a+"_"+b for a,b in run.METRICS])
        for n in (6,24):
            rows = d["estimates"][str(n)]
            envelopes = d["supplementary_unseen_bounds"][str(n)]
            minima = d["supplementary_fixed_tariff_only"][str(n)]
            for t in rows["truth"]:
                self.assertEqual(t["positive"]+t["negative"]+t["zero"],n)
                self.assertEqual(t["pairs"],n*(n-1)//2)
            for method in sample.METHODS:
                batch = 1 if method == "independent" else 2
                fixed = rows[method]["fixed"]
                for length in sample.LENGTHS:
                    row = fixed[str(length)]
                    self.assertEqual(row["independent_units"],length//batch)
                    self.assertEqual(row["calibration"]["repeats"],256)
                    self.assertLessEqual(row["calibration"]["max_evaluations"],row["bound_evaluations"])
                    self.assertEqual(row["first"]["evaluations"],envelopes[method][str(length)]["evaluations"])
                    for i,(point,mean) in enumerate(zip(row["first"]["metrics"],
                                                        row["calibration"]["mean_metrics"],strict=True)):
                        self.assertGreaterEqual(mean["rmse_ppm"]+.000001,mean["mae_ppm"])
                        self.assertLessEqual(mean["sign_hits"],n)
                        self.assertLessEqual(mean["strict_pair_hits"],rows["truth"][i]["strict_pairs"])
                        self.assertEqual(point["certified_errors"],0)
                for worst,current in zip(minima[method],rows[method]["first_budget"],strict=True):
                    self.assertGreaterEqual(current["complete_units"],worst["guaranteed_independent_units"])
                    self.assertLessEqual(current["evaluations"],current["evaluation_limit"])
                    self.assertLessEqual(current["cpu_ns"],current["cpu_seconds_limit"]*10**9)
                if n == 6:
                    self.assertEqual(fixed["128"]["first"]["evaluations"],128)
                    for metric in envelopes[method]["128"]["metrics"]:
                        self.assertEqual(metric["mean_width_ppm"],0)
                else:
                    for i in (1,2,4,5):
                        self.assertGreaterEqual(rows["truth"][i]["zero"],12)
                        self.assertGreaterEqual(envelopes[method]["128"]["metrics"][i]["known_zero"],12)


if __name__ == "__main__":
    unittest.main()
