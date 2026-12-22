#!/usr/bin/env python3
"""Data controls for the current V49 input domain and retained consumer routes.

The receipt tests stop at the source admission boundary. They never mock a
successful source/Cargo/native qualification or treat fixtures as real metadata.
"""
from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch


INPUT_V1 = "trnm.hia-public-exact-ci-inputs.v1"
PAIRS = {
    "v32": ("trnm.hia-public-exact-ci-inputs.v2", "trnm.generation-streaming-prepare-producer-graph.v32"),
    "v33": ("trnm.hia-public-exact-ci-inputs.v3", "trnm.generation-local-mutation-producer-graph.v33"),
    "v37": ("trnm.hia-public-exact-ci-inputs.v4", "trnm.generation-checked-bulk-fold-producer-graph.v37"),
    "v39": ("trnm.hia-public-exact-ci-inputs.v5", "trnm.generation-verify-producer-graph.v39"),
    "v40": ("trnm.hia-public-exact-ci-inputs.v6", "trnm.generation-dispatch-producer-graph.v40"),
    "v41": ("trnm.hia-public-exact-ci-inputs.v7", "trnm.generation-payment-producer-graph.v41"),
    "v42": ("trnm.hia-public-exact-ci-inputs.v8", "trnm.generation-settlement-producer-graph.v42"),
    "v49": ("trnm.hia-public-exact-ci-inputs.v9", "trnm.worker-decisions-producer-graph.v49"),
}
FROZEN_AUTHORITIES = {
    'hia_exact_ci_graph_v42.py': '0580067ab340239309ea42b10cf0cb8433bdce6c7f79280c79223b532213396c',
    'hia_exact_ci_inputs_v42.py': 'ac111b8b2dfd282d0abb517af51ff3715f3acf8d19201c68805cb9952eb94415',
    'hia_current_graph_compat_v42.py': '3b7aebeb98de480e597f50384fda266171392a0e30ce5a4e8b6ec207492e6584',
    'test_hia_exact_ci_graph_v42.py': 'c0aaed6aa8a3549c88089e55be3f4b8ef075ab0119e1f92a2abd887d9f5265b0',
    'test_hia_exact_ci_inputs_v42.py': '644bea5648fa8b523d29647d1edab42e8f43d8ecd81d23410b3ea708bdd6ad12',

    'hia_current_graph_compat_v41.py': '08cc87d3a579d5f7254be9222c31332ce1c9f91e31a06faf0f4e37cab5ef91ee',
    'hia_exact_ci_inputs_v41.py': '79f2d93498c217c8363337a5da860dcffdc121508757e651fe4ffdcc594e0e35',
    'hia_exact_ci_graph_v41.py': '55b95ad92e2d16de92d53e07601005d66d32412f2633f5d793daceb969b88783',
    'hia_current_graph_compat_v40.py': '4fbdb1e457875e9905d4d49f5c85576dd252d22d655a98924ae22cec2b31284e',
    'hia_exact_ci_inputs_v40.py': '234fbcae1f88234c113eb62fb098c04612977aab4a664be86d9400376f3efd40',
    'hia_exact_ci_graph_v40.py': '6f15e523f0646250b507e4adc300a7f4363c9e78d6c3bae4eb928d350ec51d3a',
    "hia_exact_ci_graph_v39.py": "a3ce724ab46d6e654d2816b84f9bbf761429655ccea17274b68dfad9f69d2e0c",
    "hia_exact_ci_inputs_v32.py": "a305928b0d7f2c780184a541e974ebe2714ddaf91a09cf762c622e7b17eda9f5",
    "hia_current_graph_compat_v37.py": "5209a3da24731ddeb16158096eb06c06e5a3a0217e75d281c2669ccc1090ad71",
    "hia_exact_ci_graph_v37.py": "f1a382bfb508e71b4e5a01adb1427661b528b7b6e527e7546f165c81ff7e4481",
    "hia_exact_ci_inputs.py": "6258dfafe4cb04eff073b6bf374a34d3c66aa69186f56af27c7eb72ce1cdf7bc",
    "hia_exact_ci_graph_v32.py": "d2301f5fc4aef2ce380f4a2c1e3edd9ecf9437b19cd88685a8ec884cec548bf6",
    "hia_exact_ci_graph_v33.py": "5556a67a3f245558ed108dd9c8f38c823da1b8d6b44df67579b8bf8f8284fc9d",
}


class SourceAdmissionReached(RuntimeError):
    """The header was accepted; no later admission was represented as passed."""


def actual_inputs(root):
    path = root / "scripts/ci/hia_exact_ci_inputs_v49.py"
    raw = path.read_bytes()
    module = types.ModuleType("trnm_v49_test_actual_inputs")
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    return module


class ReceiptDomainControls(unittest.TestCase):
    root: Path

    def setUp(self):
        self.inputs = actual_inputs(self.root)
        self.temporary = tempfile.TemporaryDirectory(prefix="v49-receipt-data-")
        self.directory = Path(self.temporary.name).resolve()
        self.source = self.directory / "synthetic-source"
        self.source.mkdir()
        self.receipt = self.directory / "synthetic-receipt.json"
        self.head = "1" * 40
        self.graph = {"schema": PAIRS["v49"][1], "workspace_members": 29,
                      "baseline_commit": "2" * 40,
                      "producer_lock": {"bytes": 1, "sha256": "3" * 64},
                      "producer_manifests": {"synthetic/Cargo.toml": {"bytes": 1, "sha256": "4" * 64}}}
        self.report = {"schema": PAIRS["v49"][0], "producer_graph": copy.deepcopy(self.graph),
                       "workspace_members": 29, "status": "PASS", "expected_head": self.head,
                       "root": str(self.source), "source_unchanged": True, "rust_commit": self.inputs.RUST}

    def tearDown(self):
        self.temporary.cleanup()

    def invoke(self, *, admitted_graph=None, reaches_source=False):
        graph = self.graph if admitted_graph is None else admitted_graph
        self.receipt.write_text(json.dumps(self.report))
        # Supply only the selected graph for this header rejection control. The
        # real source gate raises immediately; no full PASS can be constructed.
        with patch.object(self.inputs, "producer_graph", return_value=(graph, None)), \
             patch.object(self.inputs, "source_snapshot", side_effect=SourceAdmissionReached) as source:
            if reaches_source:
                with self.assertRaises(SourceAdmissionReached):
                    self.inputs.load_inputs(self.receipt, self.source, self.head)
                source.assert_called_once_with(self.source, self.head)
            else:
                with self.assertRaisesRegex(ValueError, "another source or incomplete preparation"):
                    self.inputs.load_inputs(self.receipt, self.source, self.head)
                source.assert_not_called()

    def test_matching_v8_header_reaches_but_does_not_pass_actual_source_gate(self):
        self.invoke(reaches_source=True)

    def test_old_receipts_cannot_relabel_identical_lock_and_member_count(self):
        for version in ("v32", "v33", "v37", "v39", "v40", "v41", "v42"):
            with self.subTest(version=version):
                self.report["schema"] = PAIRS[version][0]
                self.report["producer_graph"]["schema"] = PAIRS[version][1]
                self.invoke()

    def test_schema_label_alone_cannot_relabel_old_producer_graph(self):
        self.report["producer_graph"]["schema"] = PAIRS["v33"][1]
        self.invoke()

    def test_full_graph_observation_must_equal_actual_selected_graph(self):
        for field in ("producer_lock", "producer_manifests"):
            with self.subTest(field=field):
                self.report["producer_graph"] = copy.deepcopy(self.graph)
                self.report["producer_graph"][field] = {"changed": True}
                self.invoke()

    def test_other_head_root_failure_or_member_count_is_rejected(self):
        original = copy.deepcopy(self.report)
        changes = {"expected_head": "5" * 40, "root": str(self.directory),
                   "status": "FAIL", "source_unchanged": False, "workspace_members": 28}
        for field, value in changes.items():
            with self.subTest(field=field):
                self.report = {**copy.deepcopy(original), field: value}
                self.invoke()

    def test_unchanged_older_domains_reach_their_own_source_gate(self):
        for version in ("v32", "v33", "v37", "v39", "v40", "v41", "v42"):
            graph = {**copy.deepcopy(self.graph), "schema": PAIRS[version][1]}
            self.report.update(schema=PAIRS[version][0], producer_graph=graph)
            with self.subTest(version=version):
                self.invoke(admitted_graph=graph, reaches_source=True)

    def test_original_v1_header_still_requires_28_and_no_new_graph(self):
        self.report.update(schema=INPUT_V1, producer_graph=None, workspace_members=28)
        self.receipt.write_text(json.dumps(self.report))
        with patch.object(self.inputs, "producer_graph", return_value=(None, None)), \
             patch.object(self.inputs, "source_snapshot", side_effect=SourceAdmissionReached) as source:
            with self.assertRaises(SourceAdmissionReached):
                self.inputs.load_inputs(self.receipt, self.source, self.head)
            source.assert_called_once()
            self.report["workspace_members"] = 29
            self.receipt.write_text(json.dumps(self.report))
            source.reset_mock()
            with self.assertRaises(ValueError):
                self.inputs.load_inputs(self.receipt, self.source, self.head)
            source.assert_not_called()


class DispatchCompatibilityControls(unittest.TestCase):
    root: Path

    def setUp(self):
        self.inputs = actual_inputs(self.root)

    def test_v49_declaration_selects_its_own_authority_without_enabling_features(self):
        features = {"default": [], "native": ["dep:serde_json"], "local-mutation": ["native"],
                    "checked-bulk-fold": ["native"], "verify": ["native", "checked-bulk-fold"],
                    "dispatch": ["native", "checked-bulk-fold"], "payment": ["native", "checked-bulk-fold"],
                    "settlement": ["native", "checked-bulk-fold"]}
        before = copy.deepcopy(features)
        worker = {"worker-decisions-candidate": ["dep:trnm-worker-task-state-boundary",
                  "trnm-worker-task-state-boundary/decisions-candidate"]}
        self.assertEqual(self.inputs.producer_graph_version(features, worker), "v49")
        self.assertEqual(self.inputs.producer_graph_version(features), "v42")
        self.assertEqual(features, before)
        features.pop("settlement")
        self.assertEqual(self.inputs.producer_graph_version(features), "v41")
        features.pop("payment")
        self.assertEqual(self.inputs.producer_graph_version(features), "v40")
        features.pop("dispatch")
        self.assertEqual(self.inputs.producer_graph_version(features), "v39")
        features.pop("verify")
        self.assertEqual(self.inputs.producer_graph_version(features), "v37")
        features.pop("checked-bulk-fold")
        self.assertEqual(self.inputs.producer_graph_version(features), "v33")
        features.pop("local-mutation")
        self.assertEqual(self.inputs.producer_graph_version(features), "v32")

    def test_exact_schema_dispatch_rejects_unknown_domains(self):
        self.assertEqual(self.inputs.producer_schema(None), INPUT_V1)
        for expected, graph in PAIRS.values():
            self.assertEqual(self.inputs.producer_schema({"schema": graph}), expected)
        for graph in ({"schema": "v37"}, {"schema": "trnm.unreviewed.v7"}, {}):
            with self.subTest(graph=graph), self.assertRaises(ValueError):
                self.inputs.producer_schema(graph)

    def test_three_retained_consumers_accept_only_reviewed_exact_pairs(self):
        names = {"v32": "run_generation_streaming_prepare_v32.py",
                 "v33": "run_generation_streaming_local_mutation_v33.py",
                 "v34": "run_generation_streaming_bulk_fold_v34.py"}
        expected = {"v32": {PAIRS["v32"], PAIRS["v33"], PAIRS["v37"], PAIRS["v39"]},
                    "v33": {PAIRS["v33"], PAIRS["v37"], PAIRS["v39"]},
                    "v34": {PAIRS["v32"], PAIRS["v33"], PAIRS["v37"], PAIRS["v39"]}}
        for version, name in names.items():
            tree = ast.parse((self.root / "scripts/ci" / name).read_bytes())
            scope = tree if version == "v34" else next(
                node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "qualify")
            target = "SCHEMAS" if version == "v34" else "graph_profiles"
            found = [node for node in ast.walk(scope) if isinstance(node, ast.Assign)
                     and any(isinstance(item, ast.Name) and item.id == target for item in node.targets)]
            self.assertEqual(len(found), 1, name)
            mapping = ast.literal_eval(found[0].value)
            with self.subTest(version=version):
                self.assertEqual(set(mapping), expected[version])
                self.assertNotIn((PAIRS["v37"][0], PAIRS["v33"][1]), mapping)
                self.assertNotIn((PAIRS["v33"][0], PAIRS["v37"][1]), mapping)

    def test_v37_consumer_accepts_only_its_reviewed_v4_and_v5_pairs(self):
        path = self.root / "scripts/ci/run_generation_checked_bulk_consumer_v37.py"
        tree = ast.parse(path.read_bytes())
        qualifier = next(node for node in tree.body
                         if isinstance(node, ast.FunctionDef) and node.name == "qualify")
        found = [node for node in ast.walk(qualifier) if isinstance(node, ast.Assign)
                 and any(isinstance(value, ast.Name) and value.id == "graph_profiles"
                         for value in node.targets)]
        self.assertEqual(len(found), 1)
        self.assertEqual(ast.literal_eval(found[0].value),
                         {PAIRS["v37"]: "v37", PAIRS["v39"]: "v39"})

    def test_actual_source_and_receipt_integrity_checks_remain_unchanged(self):
        retained = ast.parse((self.root / "scripts/ci/hia_exact_ci_inputs_v32.py").read_bytes())
        current = ast.parse((self.root / "scripts/ci/hia_exact_ci_inputs_v49.py").read_bytes())
        for name in ("source_snapshot", "hepta_snapshot", "prepare", "load_inputs"):
            before = next(node for node in retained.body
                          if isinstance(node, ast.FunctionDef) and node.name == name)
            after = next(node for node in current.body
                         if isinstance(node, ast.FunctionDef) and node.name == name)
            with self.subTest(function=name):
                self.assertEqual(ast.dump(before), ast.dump(after))

    def test_legacy_and_parent_graph_authorities_are_byte_frozen(self):
        for name, expected in FROZEN_AUTHORITIES.items():
            with self.subTest(name=name):
                raw = (self.root / "scripts/ci" / name).read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(), expected)


class CurrentPairAndReaderControls(unittest.TestCase):
    root: Path

    def setUp(self):
        path = self.root / "scripts/ci/hia_current_graph_compat_v49.py"
        self.compat = types.ModuleType("trnm_v49_test_current_compat")
        self.compat.__file__ = str(path)
        exec(compile(path.read_bytes(), str(path), "exec", dont_inherit=True),
             self.compat.__dict__)

    def graph(self, version):
        return {"schema": PAIRS[version][1], "workspace_members": 29,
                "registry_packages": 162, "fixture_marker": "data-only-not-Cargo",
                **({"worker_feature_declarations": copy.deepcopy(self.compat.WORKER_FEATURE_DECLARATIONS),
                    "worker_candidate_features_enabled": False} if version == "v49" else {})}

    def prepared(self, version):
        return {"schema": PAIRS[version][0], "producer_graph": self.graph(version),
                "workspace_members": 29}

    def test_v49_input_and_metadata_pair_has_its_own_authority(self):
        result = self.compat.input_profile(self.prepared("v49"))
        self.assertEqual(result, {
            "input_schema": PAIRS["v49"][0],
            "metadata_schema": "trnm.worker-decisions-default-metadata.v49",
            "authority": "scripts/ci/hia_exact_ci_graph_v49.py",
            "document_controls": "scripts/ci/test_hia_exact_ci_graph_v49.py",
            "document_arguments": ("-v",),
        })
        observed = {"schema": result["metadata_schema"], "workspace_members": 29,
                    "active_registry_packages": 157, "native_feature_default_enabled": False,
                    "worker_candidate_features_enabled": False,
                    "actual_inactive_feature_declarations": {"v49": copy.deepcopy(self.compat.WORKER_METADATA_DECLARATIONS)}}
        self.assertEqual(self.compat.metadata_profile(self.graph("v49"), observed), result)

    def test_current_worker_fields_cannot_be_omitted_promoted_or_coerced(self):
        for key in ("worker_feature_declarations", "worker_candidate_features_enabled"):
            value = self.prepared("v49")
            del value["producer_graph"][key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                self.compat.input_profile(value)
        for flag in (True, 0, "false", None):
            value = self.prepared("v49")
            value["producer_graph"]["worker_candidate_features_enabled"] = flag
            with self.subTest(flag=flag), self.assertRaises(ValueError):
                self.compat.input_profile(value)
        observed = {"schema": "trnm.worker-decisions-default-metadata.v49", "workspace_members": 29,
                    "active_registry_packages": 157, "native_feature_default_enabled": False,
                    "worker_candidate_features_enabled": False,
                    "actual_inactive_feature_declarations": {"v49": copy.deepcopy(self.compat.WORKER_METADATA_DECLARATIONS)}}
        for key in ("worker_candidate_features_enabled", "actual_inactive_feature_declarations"):
            changed = dict(observed);del changed[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                self.compat.metadata_profile(self.graph("v49"), changed)
        for flag in (True, 0, "false", None):
            with self.subTest(flag=flag), self.assertRaises(ValueError):
                self.compat.metadata_profile(self.graph("v49"), {**observed, "worker_candidate_features_enabled": flag})

    def test_all_cross_version_input_pairs_are_refused(self):
        for source in ("v33", "v37", "v39", "v40", "v41", "v42", "v49"):
            for label in ("v33", "v37", "v39", "v40", "v41", "v42", "v49"):
                if source == label:
                    continue
                value = self.prepared(source)
                value["schema"] = PAIRS[label][0]
                with self.subTest(source=source, label=label), self.assertRaises(ValueError):
                    self.compat.input_profile(value)

    def test_all_cross_version_metadata_pairs_are_refused(self):
        for source in ("v33", "v37", "v39", "v40", "v41", "v42", "v49"):
            for label in ("v33", "v37", "v39", "v40", "v41", "v42", "v49"):
                if source == label:
                    continue
                observed = {"schema": self.compat.PROFILES[PAIRS[label][1]]["metadata_schema"],
                            "workspace_members": 29, "active_registry_packages": 157,
                            "native_feature_default_enabled": False}
                with self.subTest(source=source, label=label), self.assertRaises(ValueError):
                    self.compat.metadata_profile(self.graph(source), observed)

    def test_retained_profile_dictionaries_remain_exactly_unchanged(self):
        path = self.root / "scripts/ci/hia_current_graph_compat_v42.py"
        retained = types.ModuleType("trnm_v49_test_retained_compat")
        retained.__file__ = str(path)
        exec(compile(path.read_bytes(), str(path), "exec", dont_inherit=True), retained.__dict__)
        for version in ("v33", "v37", "v39", "v40", "v41", "v42"):
            with self.subTest(version=version):
                self.assertEqual(self.compat.input_profile(self.prepared(version)),
                                 retained.input_profile(self.prepared(version)))

    def test_exact_v49_reader_bytes_are_required_at_the_new_path(self):
        raw = (self.root / self.compat.CURRENT_INPUTS).read_bytes()
        self.assertEqual(self.compat.verify_reader_bytes(raw), self.compat.V49_READER_IDENTITY)
        for changed in (raw + b"\n", (self.root / "scripts/ci/hia_exact_ci_inputs_v32.py").read_bytes()):
            with self.assertRaises(ValueError):
                self.compat.verify_reader_bytes(changed)

    def test_tracked_reader_requires_exact_blob_path_head_and_mode(self):
        # Structural data controls. The live loader still obtains its own Git records.
        raw = (self.root / self.compat.CURRENT_INPUTS).read_bytes()
        oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw,
                           usedforsecurity=False).hexdigest()
        tree = ("100644 blob " + oid + "\t" + self.compat.CURRENT_INPUTS + "\0").encode()
        head = "a" * 40
        self.assertEqual(self.compat.verify_tracked_reader(raw, 0o644, tree, head, head),
                         self.compat.V49_READER_IDENTITY)
        for mode, record, actual_head in ((0o755, tree, head), (0o644, tree + tree, head),
                                         (0o644, tree, "b" * 40),
                                         (0o644, tree.replace(b"v49.py", b"v32.py"), head)):
            with self.subTest(mode=mode, head=actual_head), self.assertRaises(ValueError):
                self.compat.verify_tracked_reader(raw, mode, record, head, actual_head)


def build_suite(root: Path) -> unittest.TestSuite:
    """Load controls against the caller's complete actual merged candidate."""
    root = Path(root).resolve(strict=True)
    suite = unittest.TestSuite()
    for parent in (ReceiptDomainControls, DispatchCompatibilityControls, CurrentPairAndReaderControls):
        selected = type(parent.__name__, (parent,), {"root": root, "__module__": __name__})
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(selected))
    return suite


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()
    result = unittest.TextTestRunner(verbosity=2 if args.verbose else 1).run(build_suite(args.root))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
