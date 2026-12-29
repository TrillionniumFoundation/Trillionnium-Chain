#!/usr/bin/env python3
"""Current V48/V62 data controls, plus every unchanged V42 input control.

Synthetic headers stop at the actual source gate. They never represent a
successful source, Cargo or native execution.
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
import hia_exact_ci_inputs_current_v48 as inputs
import hia_current_graph_compat_current_v48 as compat

SCHEMA = "trnm.hia-public-exact-ci-inputs.current-v48-v62"
GRAPH_SCHEMA = "trnm.generation-current-producer-graph.v48-v62"
METADATA_SCHEMA = "trnm.generation-current-default-metadata.v48-v62"
FROZEN = {
    "hia_exact_ci_inputs_v42.py": "ac111b8b2dfd282d0abb517af51ff3715f3acf8d19201c68805cb9952eb94415",
    "hia_exact_ci_graph_v42.py": "0580067ab340239309ea42b10cf0cb8433bdce6c7f79280c79223b532213396c",
    "hia_current_graph_compat_v42.py": "3b7aebeb98de480e597f50384fda266171392a0e30ce5a4e8b6ec207492e6584",
    "hia_exact_ci_graph_v58.py": "4e3c0876ff2500654ce4da77c02729e4c58e5558541f3118cbb36b3e0a622d9f",
    "hia_exact_ci_graph_v61.py": "e1b04c5973f27aff6ea5b325790a22822e1127f2018aed189bf18b635a7368f0",
    "test_hia_exact_ci_graph_v42.py": "c0aaed6aa8a3549c88089e55be3f4b8ef075ab0119e1f92a2abd887d9f5265b0",
}

class SourceAdmissionReached(RuntimeError):
    """The data header passed; actual source admission has not passed."""

class OriginalOperations(unittest.TestCase):
    root: Path

    def test_original_authorities_and_controls_are_byte_frozen(self):
        for name, digest in FROZEN.items():
            with self.subTest(source=name):
                self.assertEqual(hashlib.sha256((self.root / "scripts/ci" / name).read_bytes()).hexdigest(), digest)

    def test_original_complete_prepare_load_cli_ast_is_preserved(self):
        before = ast.parse((self.root / inputs.RETAINED).read_bytes())
        after = ast.parse((self.root / inputs.SELF).read_bytes())
        for name in ("prepare", "load_inputs", "main"):
            a = next(n for n in before.body if isinstance(n, ast.FunctionDef) and n.name == name)
            b = next(n for n in after.body if isinstance(n, ast.FunctionDef) and n.name == name)
            with self.subTest(function=name):
                self.assertEqual(ast.dump(a), ast.dump(b))

    def test_original_tool_anchors_source_and_command_helpers_are_reused(self):
        for name in ("HEPTA", "COMPILER", "RUST", "ANCHORS", "require", "identity", "save", "run",
                     "environment", "git", "source_snapshot", "hepta_snapshot", "archive"):
            with self.subTest(name=name):
                self.assertEqual(getattr(inputs, name), getattr(inputs.retained, name))
        inputs.verify_retained_reader(self.root)

    def test_foreign_original_reader_is_refused(self):
        with patch.object(inputs.retained, "__file__", str(self.root / "scripts/ci/hia_exact_ci_inputs_v41.py")):
            with self.assertRaises(ValueError):
                inputs.verify_retained_reader(self.root)

    def test_legacy_or_absent_graph_domains_cannot_be_dispatched(self):
        self.assertEqual(inputs.producer_schema({"schema": GRAPH_SCHEMA}), SCHEMA)
        for value in (None, {}, {"schema": "trnm.generation-settlement-producer-graph.v42"},
                      {"schema": "trnm.generation-current-producer-graph.v48"}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                inputs.producer_schema(value)

class ReceiptDomains(unittest.TestCase):
    root: Path

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="current-v48-header-data-")
        self.directory = Path(self.temporary.name).resolve()
        self.source = self.directory / "synthetic-source"
        self.source.mkdir()
        self.receipt = self.directory / "synthetic-receipt.json"
        self.head = "1" * 40
        self.graph = {"schema": GRAPH_SCHEMA, "workspace_members": 30, "registry_packages": 162,
                      "fixture_marker": "data-only-not-actual-Cargo"}
        self.report = {"schema": SCHEMA, "producer_graph": copy.deepcopy(self.graph),
                       "workspace_members": 30, "status": "PASS", "expected_head": self.head,
                       "root": str(self.source), "source_unchanged": True, "rust_commit": inputs.RUST}

    def tearDown(self):
        self.temporary.cleanup()

    def invoke(self, reaches_source=False):
        self.receipt.write_text(json.dumps(self.report))
        with patch.object(inputs, "producer_graph", return_value=(self.graph, None)), \
             patch.object(inputs, "source_snapshot", side_effect=SourceAdmissionReached) as source:
            if reaches_source:
                with self.assertRaises(SourceAdmissionReached):
                    inputs.load_inputs(self.receipt, self.source, self.head)
                source.assert_called_once_with(self.source, self.head)
            else:
                with self.assertRaisesRegex(ValueError, "another source or incomplete preparation"):
                    inputs.load_inputs(self.receipt, self.source, self.head)
                source.assert_not_called()

    def test_matching_header_reaches_but_does_not_pass_source_gate(self):
        self.invoke(True)

    def test_all_original_receipt_namespaces_are_refused(self):
        for version in range(1, 9):
            self.report["schema"] = "trnm.hia-public-exact-ci-inputs.v" + str(version)
            with self.subTest(version=version):
                self.invoke()

    def test_new_label_cannot_relabel_legacy_graph(self):
        self.report["producer_graph"]["schema"] = "trnm.generation-settlement-producer-graph.v42"
        self.invoke()

    def test_source_head_root_status_count_and_interval_are_required(self):
        original = copy.deepcopy(self.report)
        for field, wrong in (("expected_head", "2" * 40), ("root", str(self.directory)),
                             ("status", "FAIL"), ("workspace_members", 29),
                             ("source_unchanged", False), ("rust_commit", "3" * 40)):
            self.report = {**copy.deepcopy(original), field: wrong}
            with self.subTest(field=field):
                self.invoke()

    def test_equal_counts_cannot_replace_full_graph_identity(self):
        for field in ("authority", "source_maps", "normalized_graph_archive", "producer_head"):
            self.report["producer_graph"] = {**copy.deepcopy(self.graph), field: {"changed": True}}
            with self.subTest(field=field):
                self.invoke()

class PairAndReader(unittest.TestCase):
    root: Path

    def setUp(self):
        self.graph = {"schema": GRAPH_SCHEMA, "workspace_members": 30, "registry_packages": 162,
                      "current_graph_summaries": {"workspace_default": {
                          "sha256": "a" * 64, "local_resolved_features": {"fixture": []}}},
                      "fixture_marker": "data-only-not-Cargo"}
        self.prepared = {"schema": SCHEMA, "producer_graph": self.graph, "workspace_members": 30}

    def test_only_the_current_pair_and_authority_are_selected(self):
        row = compat.input_profile(self.prepared)
        self.assertEqual(row["input_schema"], SCHEMA)
        self.assertEqual(row["authority"], "scripts/ci/hia_current_cargo_graph_v48.py")
        self.assertEqual(row["document_controls"], "scripts/ci/test_hia_current_cargo_graph_v48.py")
        self.assertEqual(set(compat.PROFILES), {GRAPH_SCHEMA})
        self.assertEqual(row["document_arguments"], ("-v",))

    def test_legacy_pairs_and_wrong_counts_are_refused(self):
        for value in (
            {**self.prepared, "schema": "trnm.hia-public-exact-ci-inputs.v8"},
            {**self.prepared, "producer_graph": {**self.graph, "schema": "trnm.generation-settlement-producer-graph.v42"}},
            {**self.prepared, "workspace_members": 29},
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                compat.input_profile(value)

    def test_metadata_domain_and_complete_normalized_identity_are_required(self):
        row = {"schema": METADATA_SCHEMA, "workspace_members": 30, "packages": 187,
               "active_registry_packages": 157, "native_feature_default_enabled": False,
               "normalized_graph": {"sha256": "a" * 64},
               "local_resolved_features": {"fixture": []}}
        self.assertEqual(compat.metadata_profile(self.graph, row), compat.profile(self.graph))
        for field, wrong in (
            ("schema", "trnm.generation-settlement-default-metadata.v42"), ("workspace_members", 29),
            ("packages", 186), ("active_registry_packages", 162), ("native_feature_default_enabled", True),
            ("normalized_graph", {"sha256": "b" * 64}), ("local_resolved_features", {"fixture": ["foreign"]}),
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                compat.metadata_profile(self.graph, {**row, field: wrong})

    def test_current_reader_requires_exact_bytes(self):
        raw = (self.root / compat.CURRENT_INPUTS).read_bytes()
        self.assertEqual(compat.verify_reader_bytes(raw), compat.CURRENT_READER_IDENTITY)
        for wrong in (raw + b"\n", (self.root / inputs.RETAINED).read_bytes()):
            with self.assertRaises(ValueError):
                compat.verify_reader_bytes(wrong)

    def test_tracked_reader_requires_exact_path_blob_mode_and_head(self):
        raw = (self.root / compat.CURRENT_INPUTS).read_bytes()
        oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw, usedforsecurity=False).hexdigest()
        tree = ("100644 blob " + oid + "\t" + compat.CURRENT_INPUTS + "\0").encode()
        head = "c" * 40
        self.assertEqual(compat.verify_tracked_reader(raw, 0o644, tree, head, head), compat.CURRENT_READER_IDENTITY)
        for mode, record, actual in (
            (0o755, tree, head), (0o644, tree + tree, head), (0o644, tree, "d" * 40),
            (0o644, tree.replace(b"current_v48", b"v42"), head),
        ):
            with self.subTest(mode=mode, actual=actual), self.assertRaises(ValueError):
                compat.verify_tracked_reader(raw, mode, record, head, actual)

def build_suite(root):
    root = Path(root).resolve(strict=True)
    suite = unittest.TestSuite()
    for parent in (OriginalOperations, ReceiptDomains, PairAndReader):
        selected = type(parent.__name__, (parent,), {"root": root, "__module__": __name__})
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(selected))
    path = root / "scripts/ci/test_hia_exact_ci_inputs_v42.py"
    original = types.ModuleType("trnm_current_v48_frozen_input_controls")
    original.__file__ = str(path)
    exec(compile(path.read_bytes(), str(path), "exec", dont_inherit=True), original.__dict__)
    suite.addTests(original.build_suite(root))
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
