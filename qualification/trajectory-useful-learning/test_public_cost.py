"""Offline verification of the historical aggregate, accounting and challenge design."""
from dataclasses import asdict
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import public_cost as cost
from public_cost import Meter
import public_observed as observed


HERE = Path(__file__).resolve().parent


class Arithmetic(unittest.TestCase):
    def test_all_small_samples(self):
        for n in range(1, 9):
            for size in range(n+1):
                samples = list(combinations(range(n), size))
                for errors in range(n+1):
                    misses = sum(all(i >= errors for i in sample) for sample in samples)
                    self.assertEqual(cost.miss_probability(n, size, errors), Fraction(misses, len(samples)))
        for args in ((0, 0, 0), (4, 5, 0), (5, 2, -1), (5, True, 0)):
            with self.assertRaises(ValueError):
                cost.miss_probability(*args)

    def test_predictable_challenge(self):
        ref = [b"\0\1"]*cost.N
        for seed in cost.SEEDS:
            order = cost.order(seed)
            self.assertTrue(all(cost.controls(ref, order).values()))
            # All skipped records can be wrong if the challenger publishes its sample first.
            corrupt = [b"\0\1" if i in order[:cost.SAMPLE] else b"\2\1" for i in range(cost.N)]
            self.assertTrue(cost.matches(ref, corrupt, order[:cost.SAMPLE]))
            self.assertFalse(cost.matches(ref, corrupt, order))
        with self.assertRaises(ValueError):
            cost.matches(ref, ref, [0, 0])
        with self.assertRaises(ValueError):
            cost.matches(ref, ref[:-1], [0])

    def test_coverage_needed_for_five_percent_miss(self):
        for errors, need in ((1, 104), (5, 49), (10, 28)):
            self.assertLessEqual(cost.miss_probability(109, need, errors), Fraction(1, 20))
            self.assertGreater(cost.miss_probability(109, need-1, errors), Fraction(1, 20))

    def test_counter_units_and_fail_closed(self):
        a = Meter(analyst_ns=123, children_us=5, wall_ns=4000, stdin_bytes=4, stdout_bytes=3)
        self.assertEqual((a.cpu_ns, a.pipe_bytes), (5123, 7))
        self.assertEqual(a + a - a, a)
        for bad in (-2, False, 1.5):
            with self.assertRaises(ValueError):
                Meter(children_us=bad)
        with self.assertRaises(ValueError):
            cost.quarter_prefix([a, Meter()], a)
        with self.assertRaises(ValueError):
            cost.costs([a]*108, a)
        with self.assertRaises(ValueError):
            cost.summary([])

    def test_both_budgets_and_cold_debit(self):
        prefixes = [Meter(analyst_ns=n, stdout_bytes=3*n) for n in range(1, 6)]
        for cpu, pipe, count in ((16, 60, 4), (20, 36, 3), (20, 60, 5), (19, 59, 4)):
            baseline = Meter(analyst_ns=cpu, stdin_bytes=pipe)
            self.assertEqual(cost.quarter_prefix(prefixes, baseline), count)
            self.assertEqual(cost.quarter_prefix(prefixes, baseline, prefixes[0]), count-1)
            self.assertEqual(cost.quarter_prefix(prefixes, baseline, baseline), 0)

    @unittest.skipUnless(sys.platform == "linux", "benchmark measures Linux child resources")
    def test_pipe_wire_counts_and_rejection(self):
        from public_cost_run import Pipes
        encode = lambda data: json.dumps(data, ensure_ascii=False).encode()
        pipe = Pipes(encode)
        packets = [[{"rows": [1, 2]}, {"rows": [3]}], {"features": ["é"]}]
        response = SimpleNamespace(stdout=b"{}\n", stderr=b"")
        with patch("subprocess.run", return_value=response) as run:
            for name, body in zip(("head_contract_merge", "replay"), packets, strict=True):
                self.assertEqual(pipe(Path(name), body), {})
                self.assertEqual(run.call_args.kwargs["input"], encode(body))
            response.stderr = b"unexpected"
            with self.assertRaises(ValueError):
                pipe(Path("replay"), packets[1])
        m = pipe.now()
        self.assertEqual(m.stdin_bytes, sum(map(len, map(encode, packets))))
        self.assertEqual((m.stdout_bytes, m.stat_rows, m.replay_rows), (6, 3, 1))

    def test_exact_vector_and_route_only(self):
        # Equal feature vectors with different labels still count twice in the denominator.
        rows = [SimpleNamespace(x=x, label=i) for i, x in
                enumerate(((1, 0), (0, 0), (1, 0), (1, 1), (0, 0)))]
        for head, expected, active in (("reference", 3, [0, 1, 2, 3, 4]),
                                       ("after_user", 1, [1, 4]), ("after_tool", 2, [0, 2, 3])):
            distinct, index, inverse = cost.replay_plan(rows, head)
            self.assertEqual((len(distinct), index), (expected, active))
            self.assertEqual([distinct[i].x for i in inverse], [rows[i].x for i in active])
        with self.assertRaises(ValueError):
            cost.replay_plan(rows[1:2], "after_tool")


class SavedExperiment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((HERE / "public_cost_results.json").read_bytes())

    def test_binding_and_no_authority(self):
        data = self.data
        self.assertEqual(set(data["host"]), {"cpu", "available_cpus", "numpy", "python", "binaries", "blas"})
        self.assertEqual(set(data["host"]["binaries"]), {"head_contract_merge", "replay"})
        self.assertTrue(data["host"]["blas"])
        self.assertTrue(all(item["num_threads"] == 1 for item in data["host"]["blas"]))
        self.assertEqual(data["experiment_plan"], cost.PLAN)
        self.assertEqual(data["protocol_sha256"], cost.PROTOCOL)
        self.assertEqual(sha256((HERE / "public_cost_protocol.md").read_bytes()).hexdigest(), cost.PROTOCOL)
        self.assertEqual(data["hepta"], observed.HEPTA)
        self.assertEqual(data["results_sha256"], observed.FILES["attribution/results.json"])
        self.assertEqual(data["panel"], observed.Scope().panel)
        self.assertEqual(data["historical_decision"], "Aborted")
        self.assertEqual(data["known_excluded"], 358)
        self.assertEqual(data["costs"], dict.fromkeys(observed.gate.COST_FIELDS))
        self.assertIsNone(data["individual_values"])
        self.assertIsNone(data["net_value"])
        self.assertTrue(data["local_measurements_only"])
        for field in ("new_independent_groups", "additional_alpha_ppm", "new_trial_attempts"):
            self.assertEqual(data[field], 0)
        for field, value in observed.prior._scope().items():
            if field != "schema":
                self.assertIs(data[field], value)

    def test_raw_work_totals_and_no_per_task_fields(self):
        rounds = self.data["rounds"]
        self.assertEqual(len(rounds), len(cost.SEEDS))
        for i, r in enumerate(rounds):
            self.assertEqual(set(r), {"seed", "order", "prepare", "build_cache", "cache_payload_bytes",
                                      "methods", "equal_heads", "equal_selected_streams",
                                      "models_equal_published", "controls"})
            self.assertEqual(r["order"], list(cost.METHODS[i:] + cost.METHODS[:i]))
            self.assertEqual(r["cache_payload_bytes"], 2*(80*33+81*76)*65*8)
            self.assertEqual((r["equal_heads"], r["equal_selected_streams"]), (327, 218))
            self.assertTrue(r["models_equal_published"])
            self.assertEqual(r["controls"], dict(checked_error_detected=True, skipped_error_missed=True,
                                                 both_detected_by_census=True))
            setup, cache = Meter(**r["prepare"]), Meter(**r["build_cache"])
            self.assertEqual((setup.stat_calls, setup.replay_calls, setup.replay_rows), (8, 8, 4*2530))
            self.assertEqual((cache.stat_calls, cache.stat_rows, cache.replay_calls), (206, 7725, 0))
            self.assertEqual(set(r["methods"]), set(cost.METHODS))
            all_steps = 33*649+76*1881
            for k, value in r["methods"].items():
                self.assertEqual(set(value), {"first_27", "all_109", "cold_prefix", "warm_prefix"})
                sample, full = Meter(**value["first_27"]), Meter(**value["all_109"])
                self.assertEqual(asdict(full), value["all_109"])
                self.assertGreater((full-sample).cpu_ns, 0)
                self.assertGreater((full-sample).pipe_bytes, 0)
                self.assertGreater(sample.children_us, 0)
                self.assertEqual((sample.replay_calls, full.replay_calls), (81, 327))
                self.assertTrue(0 <= value["cold_prefix"] <= value["warm_prefix"] <= cost.N)
                if k == "rebuild":
                    self.assertEqual(full.stat_rows, 2*(32*1583+75*6142))
                    self.assertEqual(full.stat_calls, 327)
                    self.assertEqual(value["warm_prefix"], value["cold_prefix"])
                else:
                    self.assertEqual((full.stat_rows, full.stat_calls), (0, 0))
                if k == "share":
                    self.assertTrue(0 < full.replay_rows < 2*all_steps)
                else:
                    self.assertEqual(full.replay_rows, 3*all_steps)

    def test_reprice_and_resummarize(self):
        data = self.data
        self.assertEqual(data["summary"], cost.summary(data["rounds"]))
        for k in (1, 5, 10):
            self.assertEqual(Fraction(data["independent_uniform_miss"][str(k)]),
                             cost.miss_probability(109, 27, k))
        for r in data["rounds"]:
            budget = Meter(**r["methods"]["rebuild"]["all_109"])
            for k, v in r["methods"].items():
                for use in ("cold", "warm"):
                    fixed = Meter(**r["build_cache"]) if use == "cold" and k != "rebuild" else Meter()
                    for n, count in (("first_27", 27), ("all_109", 109)):
                        charge = fixed + Meter(**v[n])
                        affordable = charge.cpu_ns*4 <= budget.cpu_ns and charge.pipe_bytes*4 <= budget.pipe_bytes
                        self.assertEqual(affordable, v[use+"_prefix"] >= count)


if __name__ == "__main__":
    unittest.main()
