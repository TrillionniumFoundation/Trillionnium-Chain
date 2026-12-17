#!/usr/bin/env python3
"""Data controls for the current V39 input domain and retained consumer routes.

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
}
FROZEN_AUTHORITIES = {
    "hia_exact_ci_graph_v37.py": "f1a382bfb508e71b4e5a01adb1427661b528b7b6e527e7546f165c81ff7e4481",
    "hia_exact_ci_inputs.py": "6258dfafe4cb04eff073b6bf374a34d3c66aa69186f56af27c7eb72ce1cdf7bc",
    "hia_exact_ci_graph_v32.py": "d2301f5fc4aef2ce380f4a2c1e3edd9ecf9437b19cd88685a8ec884cec548bf6",
    "hia_exact_ci_graph_v33.py": "5556a67a3f245558ed108dd9c8f38c823da1b8d6b44df67579b8bf8f8284fc9d",
}


class SourceAdmissionReached(RuntimeError):
    """The header was accepted; no later admission was represented as passed."""


def actual_inputs(root):
    path = root / "scripts/ci/hia_exact_ci_inputs_v32.py"
    raw = path.read_bytes()
    module = types.ModuleType("trnm_v39_test_actual_inputs")
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    return module


class ReceiptDomainControls(unittest.TestCase):
    root: Path

    def setUp(self):
        self.inputs = actual_inputs(self.root)
        self.temporary = tempfile.TemporaryDirectory(prefix="v39-receipt-data-")
        self.directory = Path(self.temporary.name).resolve()
        self.source = self.directory / "synthetic-source"
        self.source.mkdir()
        self.receipt = self.directory / "synthetic-receipt.json"
        self.head = "1" * 40
        self.graph = {"schema": PAIRS["v39"][1], "workspace_members": 29,
                      "baseline_commit": "2" * 40,
                      "producer_lock": {"bytes": 1, "sha256": "3" * 64},
                      "producer_manifests": {"synthetic/Cargo.toml": {"bytes": 1, "sha256": "4" * 64}}}
        self.report = {"schema": PAIRS["v39"][0], "producer_graph": copy.deepcopy(self.graph),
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

    def test_matching_v5_header_reaches_but_does_not_pass_actual_source_gate(self):
        self.invoke(reaches_source=True)

    def test_old_receipts_cannot_relabel_identical_lock_and_member_count(self):
        for version in ("v32", "v33", "v37"):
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
        for version in ("v32", "v33", "v37"):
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

    def test_v39_declaration_selects_its_own_authority_without_enabling_features(self):
        features = {"default": [], "native": ["dep:serde_json"], "local-mutation": ["native"],
                    "checked-bulk-fold": ["native"], "verify": ["native", "checked-bulk-fold"]}
        before = copy.deepcopy(features)
        self.assertEqual(self.inputs.producer_graph_version(features), "v39")
        self.assertEqual(features, before)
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
        for graph in ({"schema": "v37"}, {"schema": "trnm.unreviewed.v6"}, {}):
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

    def test_legacy_and_parent_graph_authorities_are_byte_frozen(self):
        for name, expected in FROZEN_AUTHORITIES.items():
            with self.subTest(name=name):
                raw = (self.root / "scripts/ci" / name).read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(), expected)


def build_suite(root: Path) -> unittest.TestSuite:
    """Load controls against the caller's complete actual merged candidate."""
    root = Path(root).resolve(strict=True)
    suite = unittest.TestSuite()
    for parent in (ReceiptDomainControls, DispatchCompatibilityControls):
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
