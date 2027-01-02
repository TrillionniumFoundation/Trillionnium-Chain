"""Six synthetic Stage-1 groups. Authored but not executed at source freeze."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from pft_probability_types_v1 import (
    PROFILE, PROFILE_SHA256, DATA_SCHEMA, PARTITION_SCHEMA, QUERY_SCHEMA,
    BASE_SCHEMA, BASE_FAMILY, BASE_PROFILE, ContractError, canonical, decode, sha,
)
from pft_probability_contract_v1 import validate_task
from pft_probability_task_v1 import execute_task, verify_result


def fixture(kind="FieldUpdate", *, zero_weights=False, zero_mass=False, active_mixture=False,
            reference_budget=2000000):
    centers = [[-1.0], [1.0]] if active_mixture else ([[0.0], [2.0]] if zero_mass else [[0.0]])
    masses = [1.0, 2.0] if active_mixture else ([1.0, 0.0] if zero_mass else [1.0])
    readout = [[0.7, 0.3], [0.25, 0.75]] if active_mixture else [[0.5, 0.5] for _ in centers]
    base = {"schema": BASE_SCHEMA, "family": BASE_FAMILY, "numeric_profile": BASE_PROFILE,
            "centers": centers, "masses": masses, "readout": readout,
            "ell2": 1.0, "sigma": 0.5, "nu": 1.0, "T": 1.0}
    field = {"schema": PROFILE["artifact_schema"], "family": PROFILE["family"],
             "numeric_profile": PROFILE["producer_profile"], "class_ids": ["left", "right"],
             "base_field": base}
    query = {"schema": QUERY_SCHEMA, "t": 0.25, "x": [[0.0], [1.0]]}
    rows = [{"sample_id": "sample-a", "x": [0.0], "label": 0, "weight": 0.0 if zero_weights else 1.0},
            {"sample_id": "sample-b", "x": [1.0], "label": 1, "weight": 0.0 if zero_weights else 9.0}]
    dataset = {"schema": DATA_SCHEMA, "source_id": "synthetic-declared-v1",
               "class_ids": field["class_ids"], "rows": rows}
    partition = {"schema": PARTITION_SCHEMA, "ordered_shards": [
        {"shard_id": "A", "ordered_sample_ids": ["sample-a"]},
        {"shard_id": "B", "ordered_sample_ids": ["sample-b"]}]}
    objects = ({"parent": field, "dataset": dataset, "partition": partition, "query": query}
               if kind == "FieldUpdate" else {"field": field, "query": query})
    manifest = {"schema": PROFILE["manifest_schema"], "profile_sha256": PROFILE_SHA256,
        "task_id": sha(b"synthetic-stage1-task"), "task_kind": kind, "family": PROFILE["family"],
        "numeric_profile": PROFILE["producer_profile"], "reader_profile": PROFILE["reader_profile"],
        "base_code_sha256": PROFILE["base_code_sha256"], "probability_code_sha256": PROFILE["probability_code_sha256"],
        "class_ids_sha256": sha(canonical(field["class_ids"])), "input_semantics": PROFILE["input_semantics"],
        "terminal_semantics": PROFILE["terminal_semantics"], "output_semantics": "raw_probability_u_and_z_at_t_x",
        "objective": PROFILE["update_objective" if kind == "FieldUpdate" else "evaluate_objective"],
        "domain": {"state_dimension": 1, "output_dimension": 2, "time_interval": [0.0, 1.0], "fit_time": 0.0},
        "retention": 0.5 if kind == "FieldUpdate" else None,
        "required_floor": {"numerator": "49", "denominator": "100"} if kind == "FieldUpdate" else None,
        "acceptance_policy": PROFILE["acceptance_policy"], "bindings": {},
        "budget": {"max_rows": 256, "max_parameters": 8192, "max_work_terms": 16777216,
                   "max_result_bytes": 2097152, "max_reference_checkpoints": reference_budget}}
    return manifest, objects


def bind(manifest, objects):
    payloads = {name: canonical(value) for name, value in objects.items()}
    manifest = dict(manifest, bindings={name: sha(raw) for name, raw in payloads.items()})
    raw = canonical(manifest)
    return validate_task(raw, sha(raw), payloads)


class ProbabilityTaskStage1Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base_module = os.environ.get("PFT_BASE_MODULE")
        cls.probability_module = os.environ.get("PFT_PROBABILITY_MODULE")
        if not cls.base_module or not cls.probability_module:
            raise RuntimeError("explicit PFT_BASE_MODULE and PFT_PROBABILITY_MODULE are required; no skip/fallback")

    def produce(self, manifest, objects):
        task = bind(manifest, objects)
        raw = execute_task(task, base_module=self.base_module, probability_module=self.probability_module)
        return task, raw, decode(raw)

    def assert_refused(self, task, result, code=None):
        report = verify_result(task, canonical(result))
        self.assertEqual(report["numerical_task"], "refused")
        if code:
            self.assertEqual(report["failure"]["code"], code)
        self.assertEqual(report["effects"]["additional_consensus_credit"], 0)
        self.assertFalse(report["effects"]["authorizes_native_payment"])
        return report

    def test_01_evaluate_and_independent_cold_reader(self):
        manifest, objects = fixture("FieldEvaluate")
        task, raw, result = self.produce(manifest, objects)
        report = verify_result(task, raw)
        self.assertEqual(report["numerical_task"], "verified")
        self.assertEqual(result["point_values"]["probabilities"], [[0.5, 0.5], [0.5, 0.5]])
        with tempfile.TemporaryDirectory(prefix="pft-probability-cold-") as temp:
            directory = Path(temp)
            (directory/"manifest.json").write_bytes(task.manifest_raw)
            (directory/"result.json").write_bytes(raw)
            for name, payload in task.payloads:
                (directory/(name+".json")).write_bytes(payload)
            child = (
                "import builtins,json,pathlib,sys\n"
                "sys.path.insert(0,sys.argv[1]); root=pathlib.Path(sys.argv[2]); original=builtins.__import__\n"
                "def isolated(name,*args,**kwargs):\n"
                " if name.split('.')[0] in ('numpy','scipy','gaussian_decoupling_field','gaussian_probability_field'):\n"
                "  raise RuntimeError('producer import forbidden in cold reader')\n"
                " return original(name,*args,**kwargs)\n"
                "builtins.__import__=isolated\n"
                "from pft_probability_task_v1 import validate_task,verify_result\n"
                "from pft_probability_types_v1 import sha\n"
                "m=(root/'manifest.json').read_bytes()\n"
                "p={n:(root/(n+'.json')).read_bytes() for n in ('field','query')}\n"
                "r=verify_result(validate_task(m,sha(m),p),(root/'result.json').read_bytes())\n"
                "print(json.dumps(r,sort_keys=True));sys.exit(0 if r['numerical_task']=='verified' else 2)\n")
            run = subprocess.run([sys.executable, "-I", "-B", "-c", child, str(Path(__file__).parent), temp],
                                 capture_output=True, text=True, timeout=30, check=True)
            cold = json.loads(run.stdout)
            self.assertEqual(cold["numerical_task"], "verified")
            self.assertFalse(cold["strict_log_nll_gate_implemented"])

    def test_02_global_raw_counts_and_exact_retention(self):
        task, raw, result = self.produce(*fixture())
        report = verify_result(task, raw)
        self.assertEqual(report["numerical_task"], "verified")
        self.assertEqual(result["global_counts"]["values"], [[1.0, 9.0]])
        self.assertEqual(result["field"]["base_field"]["readout"], [[0.3, 0.7]])
        self.assertEqual(report["metrics"]["count_source_consistency"]["training_rows_recomputed"], 2)
        self.assertEqual(report["metrics"]["reference_training_bound"], "not-implemented-stage1")
        self.assertFalse(report["metrics"]["normalized_decoder_nll_gate_passed"])
        self.assertEqual(report["effects"]["actual_consumer_use"], "not-observed-by-this-verifier")
        mixed_task, mixed_raw, mixed = self.produce(*fixture(active_mixture=True))
        self.assertEqual(verify_result(mixed_task, mixed_raw)["numerical_task"], "verified")
        counts = mixed["global_counts"]["values"]
        self.assertEqual(len(counts), 2)
        self.assertTrue(all(sum(row) > 0 for row in counts))
        self.assertAlmostEqual(sum(row[0] for row in counts), 1.0)
        self.assertAlmostEqual(sum(row[1] for row in counts), 9.0)

    def test_03_contract_partition_parent_and_discriminants(self):
        manifest, objects = fixture()
        variants = []
        missing = copy.deepcopy(objects)
        missing["partition"]["ordered_shards"].pop()
        variants.append((manifest, missing))
        repeat = copy.deepcopy(objects)
        repeat["partition"]["ordered_shards"][1]["ordered_sample_ids"] = ["sample-a"]
        variants.append((manifest, repeat))
        extra = copy.deepcopy(objects)
        extra["partition"]["ordered_shards"][1]["ordered_sample_ids"] = ["unknown"]
        variants.append((manifest, extra))
        wrong_class = copy.deepcopy(objects)
        wrong_class["dataset"]["class_ids"].reverse()
        variants.append((manifest, wrong_class))
        variants += [(dict(manifest, task_kind="FieldSolve"), objects),
                     (dict(manifest, family=BASE_FAMILY), objects),
                     (dict(manifest, paid=True), objects),
                     (dict(manifest, acceptance_policy="strict-nll-passed"), objects)]
        for index, (m, p) in enumerate(variants):
            with self.subTest(variant=index, kind=m.get("task_kind")):
                with self.assertRaises((ContractError, ValueError)):
                    bind(m, p)
        task = bind(manifest, objects)
        changed = dict(task.payloads)
        changed["dataset"] = changed["dataset"].replace(b'"weight":9.0', b'"weight":8.0')
        with self.assertRaises(ContractError):
            validate_task(task.manifest_raw, task.expected_manifest_sha256, changed)

    def test_04_false_local_normalization_and_false_counts(self):
        task, _raw, result = self.produce(*fixture())
        wrong = copy.deepcopy(result)
        wrong["per_shard_counts"][1]["values"] = [[0.0, 1.0]]
        wrong["global_counts"]["values"] = [[1.0, 1.0]]
        wrong["field"]["base_field"]["readout"] = [[0.5, 0.5]]
        wrong["point_values"]["probabilities"] = [[0.5, 0.5], [0.5, 0.5]]
        wrong["update_report"]["row_totals"] = [2.0]
        self.assert_refused(task, wrong, "COUNT_SOURCE_NORMALIZED_ITEM_ERROR")
        forged = copy.deepcopy(result)
        forged["per_shard_counts"][0]["parent_internal_sha256"] = "0"*64
        self.assert_refused(task, forged, "COUNT_PACKET_BINDING")

    def test_05_zero_weight_zero_mass_and_unobserved_column(self):
        task, raw, result = self.produce(*fixture(zero_weights=True))
        report = verify_result(task, raw)
        self.assertEqual(report["numerical_task"], "verified")
        self.assertEqual(report["metrics"]["reference_training_bound"], "noop-undefined-mean")
        self.assertEqual(result["global_counts"]["values"], [[0.0, 0.0]])
        manifest, objects = fixture(zero_mass=True)
        objects["dataset"]["rows"][1]["label"] = 0
        task, raw, result = self.produce(manifest, objects)
        report = verify_result(task, raw)
        self.assertEqual(report["numerical_task"], "verified")
        self.assertEqual(result["field"]["base_field"]["readout"], [[0.75, 0.25], [0.5, 0.5]])
        broken = copy.deepcopy(result)
        broken["field"]["base_field"]["readout"][1] = [0.6, 0.4]
        self.assert_refused(task, broken, "ZERO_COUNT_ROW_NOT_PRESERVED")

    def test_06_rounding_budget_json_and_effect_separation(self):
        task, _raw, result = self.produce(*fixture())
        broken = copy.deepcopy(result)
        broken["field"]["base_field"]["readout"][0] = [0.30000000000001, 0.69999999999999]
        broken["point_values"]["probabilities"] = [broken["field"]["base_field"]["readout"][0]]*2
        self.assert_refused(task, broken, "SAVED_COUNT_UPDATE_OPERATION_ORDER")
        economic = copy.deepcopy(result)
        economic["producer_operation_receipt"]["paid"] = True
        self.assert_refused(task, economic, "OPERATION_RECEIPT_FIELDS")
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":1e-999}'):
            with self.assertRaises(ContractError):
                decode(raw)
        manifest, objects = fixture()
        manifest["budget"]["max_rows"] = 1
        with self.assertRaises(ContractError):
            bind(manifest, objects)
        limited_task, limited_raw, _limited = self.produce(*fixture(reference_budget=1))
        limited = verify_result(limited_task, limited_raw)
        self.assertEqual(limited["numerical_task"], "indeterminate")
        self.assertEqual(limited["failure"]["code"], "REFERENCE_CHECKPOINT_BUDGET")
        self.assertFalse(limited["effects"]["production_activation"])


if __name__ == "__main__":
    unittest.main()
