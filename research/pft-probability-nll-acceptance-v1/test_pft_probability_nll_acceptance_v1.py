"""Six newly frozen synthetic NLL groups; authored for root review, not yet executed."""
import copy
from fractions import Fraction
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from pft_probability_nll_runtime_v1 import (
    AcceptanceBudgetError, canonical, isolated_reference, sha, verify_own_source, verify_stage1_source,
)
from pft_probability_nll_exact_v1 import Exact, LogBounds, evaluate_bound
from pft_probability_nll_acceptance_v1 import accept_conditional_nll, acceptance_from_bound, measured


def fraction(record):
    return Fraction(int(record["numerator"]), int(record["denominator"]))


class ProbabilityNllAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        names = ("PFT_STAGE1_ROOT", "PFT_INTERVAL_MODULE", "PFT_ACCEPTANCE_FREEZE_SHA256",
                 "PFT_BASE_MODULE", "PFT_PROBABILITY_MODULE")
        cls.environment = {name: os.environ.get(name) for name in names}
        if not all(cls.environment.values()):
            raise RuntimeError("all five explicit source/freeze environment variables are required; no fallback")
        verify_own_source(cls.environment["PFT_ACCEPTANCE_FREEZE_SHA256"])
        root, _sources = verify_stage1_source(cls.environment["PFT_STAGE1_ROOT"])
        cls.root = root
        sys.path.insert(0, str(root/"scripts"))
        cls.fixtures = importlib.import_module("test_pft_probability_task_v1")
        cls.task_api = importlib.import_module("pft_probability_task_v1")
        cls.types_api = importlib.import_module("pft_probability_types_v1")
        for module in (cls.fixtures, cls.task_api, cls.types_api):
            if Path(module.__file__).resolve().parent != (root/"scripts").resolve():
                raise RuntimeError("preloaded Stage1 module is not the pinned source directory")

    def produce(self, manifest=None, objects=None, **fixture_options):
        if manifest is None:
            manifest, objects = self.fixtures.fixture(**fixture_options)
        task = self.fixtures.bind(manifest, objects)
        raw = self.task_api.execute_task(task,
            base_module=self.environment["PFT_BASE_MODULE"],
            probability_module=self.environment["PFT_PROBABILITY_MODULE"])
        return task, raw, self.types_api.decode(raw)

    def accept(self, task, raw, **overrides):
        options = {"stage1_root": self.root, "interval_module": self.environment["PFT_INTERVAL_MODULE"],
                   "expected_acceptance_freeze_sha256": self.environment["PFT_ACCEPTANCE_FREEZE_SHA256"]}
        options.update(overrides)
        return accept_conditional_nll(task.manifest_raw, task.expected_manifest_sha256,
                                      dict(task.payloads), raw, **options)

    def assert_no_economic_effect(self, report):
        self.assertEqual(report["effects"]["additional_consensus_credit"], 0)
        self.assertFalse(report["effects"]["authorizes_native_payment"])
        self.assertFalse(report["effects"]["authorizes_native_adoption"])
        self.assertFalse(report["stage1_profile_promoted_or_modified"])
        self.assertFalse(report["ideal_gaussian_exp_interval_proof"])

    def test_01_full_source_nonincrease_certificate(self):
        for mixture in (False, True):
            with self.subTest(active_mixture=mixture):
                task, raw, _result = self.produce(active_mixture=mixture)
                report = self.accept(task, raw)
                self.assertEqual(report["acceptance"], "certified")
                self.assertTrue(report["reference_conditional_nll_nonincrease_certified"])
                self.assertTrue(report["strict_reference_improvement_certified"])
                self.assertEqual(report["trusted_count_error"]["complete_source_rows"], 2)
                self.assertEqual(report["stage1_readback"]["numerical_task"], "verified")
                self.assertFalse(report["stage1_readback"]["strict_log_nll_gate_implemented"])
                self.assertEqual(report["bindings"]["result_sha256"], sha(raw))
                self.assertEqual(report["stage1_readback_sha256"], sha(canonical(report["stage1_readback"])))
                self.assert_no_economic_effect(report)

    def test_02_identity_and_failed_sufficient_gate(self):
        manifest, objects = self.fixtures.fixture()
        objects["dataset"]["rows"][1]["weight"] = 1.0
        task, raw, _result = self.produce(manifest, objects)
        report = self.accept(task, raw)
        self.assertEqual(report["acceptance"], "certified")
        self.assertEqual(report["reason"], "exact-coefficient-identity")
        self.assertFalse(report["strict_reference_improvement_certified"])
        phases = {}
        with isolated_reference(self.root, self.environment["PFT_INTERVAL_MODULE"], phases, measured) as (_modules, engine):
            exact = Exact()
            bound = evaluate_bound([[0.5, 0.5]], [[0.9, 0.1]],
                [[Fraction(1, 2), Fraction(1, 2)]], [[Fraction(), Fraction()]],
                LogBounds(engine, exact), exact)
            status, reason = acceptance_from_bound(bound)
        self.assertLess(bound["upper"], 0)
        self.assertEqual(status, "inconclusive")
        self.assertIn("does-not-prove-actual-NLL-increase", reason)
        # The arbitrary bad-coefficient helper case above is not an accepted Stage1 task.

    def test_03_zero_total_weight_and_evaluate(self):
        task, raw, _result = self.produce(zero_weights=True)
        report = self.accept(task, raw)
        self.assertEqual(report["acceptance"], "not-applicable")
        self.assertEqual(report["reason"], "zero-total-weight-mean-undefined")
        self.assertTrue(report["coefficient_identity_verified"])
        self.assertFalse(report["reference_conditional_nll_nonincrease_certified"])
        self.assertIsNone(report["operation_observation"]["outward_log"])
        self.assert_no_economic_effect(report)
        task, raw, _result = self.produce(kind="FieldEvaluate")
        report = self.accept(task, raw)
        self.assertEqual(report["acceptance"], "not-applicable")
        self.assertEqual(report["reason"], "FieldEvaluate-has-no-training-objective")

    def test_04_forged_counts_and_saved_operation_order(self):
        task, raw, result = self.produce()
        forged = copy.deepcopy(result)
        forged["per_shard_counts"][1]["values"] = [[0.0, 1.0]]
        forged["global_counts"]["values"] = [[1.0, 1.0]]
        report = self.accept(task, canonical(forged))
        self.assertEqual(report["acceptance"], "refused")
        self.assertEqual(report["stage1_readback"]["failure"]["code"], "COUNT_SOURCE_NORMALIZED_ITEM_ERROR")
        self.assertNotIn("proof", report)
        wrong = copy.deepcopy(result)
        wrong["field"]["base_field"]["readout"][0] = [0.30000000000001, 0.69999999999999]
        wrong["point_values"]["probabilities"] = [wrong["field"]["base_field"]["readout"][0]]*2
        report = self.accept(task, canonical(wrong))
        self.assertEqual(report["acceptance"], "refused")
        self.assertEqual(report["stage1_readback"]["failure"]["code"], "SAVED_COUNT_UPDATE_OPERATION_ORDER")
        payloads = dict(task.payloads)
        payloads["dataset"] += b" "
        report = accept_conditional_nll(task.manifest_raw, task.expected_manifest_sha256, payloads, raw,
            stage1_root=self.root, interval_module=self.environment["PFT_INTERVAL_MODULE"],
            expected_acceptance_freeze_sha256=self.environment["PFT_ACCEPTANCE_FREEZE_SHA256"])
        self.assertEqual(report["acceptance"], "refused")
        self.assertEqual(report["failure"]["code"], "PAYLOAD_PIN")
        with self.assertRaises(TypeError):
            self.accept(task, raw, count_l1_error=0)

    def test_05_quantized_row_mass_and_near_zero_interval(self):
        manifest, objects = self.fixtures.fixture()
        epsilon = float.fromhex("0x1.0000000000000p-30")
        rare_weight = float.fromhex("0x1.0000000000002p-30")
        objects["parent"]["base_field"]["readout"] = [[epsilon, 1.0-epsilon]]
        objects["dataset"]["rows"][0]["weight"] = rare_weight
        objects["dataset"]["rows"][1]["weight"] = 1.0-epsilon
        task, raw, result = self.produce(manifest, objects)
        new = result["field"]["base_field"]["readout"][0]
        self.assertEqual(new[0], float.fromhex("0x1.0000000000001p-30"))
        self.assertGreater(sum((Fraction(x) for x in new), Fraction()), 1)
        report = self.accept(task, raw)
        self.assertEqual(report["stage1_readback"]["numerical_task"], "verified")
        self.assertEqual(report["acceptance"], "inconclusive")
        self.assertEqual(report["reason"], "sufficient-bound-interval-crosses-zero")
        proof = report["proof"]
        self.assertGreater(fraction(proof["surrogate_gain_interval"][0]), 0)
        self.assertLess(fraction(proof["row_mass_log_correction"][1]), 0)
        self.assertLess(fraction(proof["reference_nll_gain_lower_bound"]), 0)
        self.assertGreaterEqual(fraction(proof["sufficient_bound_interval_upper"]), 0)
        self.assertFalse(report["reference_conditional_nll_nonincrease_certified"])

    def test_06_budget_source_identity_and_cold_independence(self):
        task, raw, _result = self.produce(reference_budget=1)
        limited = self.accept(task, raw)
        self.assertEqual(limited["acceptance"], "inconclusive")
        self.assertEqual(limited["stage1_readback"]["failure"]["code"], "REFERENCE_CHECKPOINT_BUDGET")
        task, raw, _result = self.produce()
        bad = self.accept(task, raw, expected_acceptance_freeze_sha256="0"*64)
        self.assertEqual(bad["acceptance"], "refused")
        self.assertEqual(bad["failure"]["code"], "ACCEPTANCE_SOURCE_IDENTITY")
        with self.assertRaises(AcceptanceBudgetError):
            Exact().check(Fraction(1 << 8192))
        with tempfile.TemporaryDirectory(prefix="pft-nll-cold-") as temp:
            directory = Path(temp)
            bad_interval = directory/"changed_interval.py"
            bad_interval.write_bytes(Path(self.environment["PFT_INTERVAL_MODULE"]).read_bytes()+b"\n# changed\n")
            bad = self.accept(task, raw, interval_module=bad_interval)
            self.assertEqual(bad["failure"]["code"], "ACCEPTANCE_SOURCE_IDENTITY")
            (directory/"manifest.json").write_bytes(task.manifest_raw)
            (directory/"result.json").write_bytes(raw)
            for name, payload in task.payloads:
                (directory/(name+".json")).write_bytes(payload)
            program = (
                "import builtins,json,pathlib,sys\n"
                "sys.path.insert(0,sys.argv[1]); original=builtins.__import__\n"
                "def isolated(name,*args,**kwargs):\n"
                " if name.split('.')[0] in ('numpy','scipy','gaussian_decoupling_field','gaussian_probability_field'):\n"
                "  raise RuntimeError('producer import forbidden')\n"
                " return original(name,*args,**kwargs)\n"
                "builtins.__import__=isolated\n"
                "from pft_probability_nll_acceptance_v1 import accept_conditional_nll\n"
                "from pft_probability_nll_runtime_v1 import sha\n"
                "d=pathlib.Path(sys.argv[2]); m=(d/'manifest.json').read_bytes()\n"
                "p={n:(d/(n+'.json')).read_bytes() for n in ('parent','dataset','partition','query')}\n"
                "r=accept_conditional_nll(m,sha(m),p,(d/'result.json').read_bytes(),stage1_root=sys.argv[3],\n"
                " interval_module=sys.argv[4],expected_acceptance_freeze_sha256=sys.argv[5])\n"
                "assert not any(n.split('.')[0] in ('numpy','scipy') for n in sys.modules)\n"
                "print(json.dumps(r,sort_keys=True));sys.exit(0 if r['acceptance']=='certified' else 2)\n")
            run = subprocess.run([sys.executable, "-I", "-B", "-c", program, str(Path(__file__).parent),
                temp, str(self.root), self.environment["PFT_INTERVAL_MODULE"],
                self.environment["PFT_ACCEPTANCE_FREEZE_SHA256"]],
                capture_output=True, text=True, timeout=30, check=True)
            cold = json.loads(run.stdout)
            self.assertEqual(cold["acceptance"], "certified")
            self.assertEqual(cold["operation_observation"]["producer_calls"], 0)


if __name__ == "__main__":
    unittest.main()
