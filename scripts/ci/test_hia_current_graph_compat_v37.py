#!/usr/bin/env python3
"""Data controls and exact existing document-suite selection; no Cargo/native run."""
from __future__ import annotations
import argparse
import ast
import copy
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = ROOT
READER_ROOT = ROOT
helper_path = ROOT / "scripts/ci/hia_current_graph_compat_v37.py"
compat = types.ModuleType("trnm_current_graph_pair_controls")
compat.__file__ = str(helper_path)
exec(compile(helper_path.read_bytes(), str(helper_path), "exec", dont_inherit=True), compat.__dict__)
V33 = "trnm.generation-local-mutation-producer-graph.v33"
V37 = "trnm.generation-checked-bulk-fold-producer-graph.v37"
V39 = "trnm.generation-verify-producer-graph.v39"


def graph(schema):
    return {"schema": schema, "workspace_members": 29, "registry_packages": 162,
            "fixture_marker": "data-only-not-Cargo"}


def prepared(schema):
    actual = graph(schema)
    return {"schema": compat.PROFILES[schema]["input_schema"], "producer_graph": actual,
            "workspace_members": 29}


def metadata(schema):
    return {"schema": compat.PROFILES[schema]["metadata_schema"], "workspace_members": 29,
            "active_registry_packages": 157, "native_feature_default_enabled": False}


def function(path, name, namespace):
    raw = path.read_bytes()
    tree = ast.parse(raw, filename=str(path))
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name]
    if len(nodes) != 1:
        raise ValueError("Actual current consumer function is absent or duplicated")
    module = ast.Module(body=nodes, type_ignores=[])
    exec(compile(module, str(path), "exec", dont_inherit=True), namespace)
    return namespace[name]


class PairControls(unittest.TestCase):
    def test_v39_pair_and_its_exact_document_authority_are_admitted(self):
        observed = compat.input_profile(prepared(V39))
        self.assertEqual(observed, {
            "input_schema": "trnm.hia-public-exact-ci-inputs.v5",
            "metadata_schema": "trnm.generation-verify-default-metadata.v39",
            "authority": "scripts/ci/hia_exact_ci_graph_v39.py",
            "document_controls": "scripts/ci/test_hia_exact_ci_graph_v39.py",
            "document_arguments": ("-v",),
        })

    def test_every_cross_version_input_pair_is_rejected(self):
        for left in (V33, V37, V39):
            for right in (V33, V37, V39):
                if left == right:
                    continue
                row = prepared(left)
                row["schema"] = compat.PROFILES[right]["input_schema"]
                with self.subTest(left=left, right=right), self.assertRaises(ValueError):
                    compat.input_profile(row)

    def test_every_cross_version_metadata_pair_is_rejected(self):
        for left in (V33, V37, V39):
            for right in (V33, V37, V39):
                if left != right:
                    with self.subTest(left=left, right=right), self.assertRaises(ValueError):
                        compat.metadata_profile(graph(left), metadata(right))

    def test_both_older_reader_byte_pins_are_unchanged(self):
        self.assertEqual(compat.V33_READER_IDENTITY, {
            "bytes": 26642,
            "sha256": "5efc111509741359da45d7cac5b1f767e8f55863e49d8f62f8bf157c6957fe97",
        })
        self.assertEqual(compat.V37_READER_IDENTITY, {
            "bytes": 27071,
            "sha256": "69512cd118e7ee2908e171e75062aca131ecd66ccc87b6fb33d51d0c40ab24fc",
        })

    def test_v33_pair_remains_admitted(self):
        self.assertEqual(compat.input_profile(prepared(V33))["input_schema"],
                         "trnm.hia-public-exact-ci-inputs.v3")

    def test_v37_pair_is_distinct(self):
        self.assertEqual(compat.input_profile(prepared(V37))["input_schema"],
                         "trnm.hia-public-exact-ci-inputs.v4")

    def test_old_receipt_cannot_be_relabelled_v4(self):
        row = prepared(V33)
        row["schema"] = compat.PROFILES[V37]["input_schema"]
        with self.assertRaises(ValueError):
            compat.input_profile(row)

    def test_new_graph_cannot_take_old_receipt(self):
        row = prepared(V37)
        row["schema"] = compat.PROFILES[V33]["input_schema"]
        with self.assertRaises(ValueError):
            compat.input_profile(row)

    def test_unknown_v6_and_legacy_domains_are_rejected(self):
        for schema in ("trnm.generation-unreviewed-producer-graph.v40", "foreign", "", None):
            with self.subTest(schema=schema), self.assertRaises(ValueError):
                compat.profile(graph(schema))

    def test_missing_producer_graph_is_rejected(self):
        for value in ({}, {"producer_graph": None}, {"producer_graph": []}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                compat.input_profile(value)

    def test_entire_graph_observation_is_bound(self):
        row = prepared(V37)
        other = copy.deepcopy(row["producer_graph"])
        other["fixture_marker"] = "another-complete-observation"
        with self.assertRaises(ValueError):
            compat.input_profile(row, other)

    def test_workspace_roster_is_not_widened(self):
        for count in (28, 30, True, "29"):
            row = prepared(V37)
            row["producer_graph"]["workspace_members"] = count
            with self.subTest(count=count), self.assertRaises(ValueError):
                compat.input_profile(row)

    def test_registry_roster_is_not_widened(self):
        for count in (161, 163, True, "162"):
            row = graph(V37)
            row["registry_packages"] = count
            with self.subTest(count=count), self.assertRaises(ValueError):
                compat.profile(row)

    def test_prepared_workspace_count_must_match(self):
        row = prepared(V37)
        row["workspace_members"] = 28
        with self.assertRaises(ValueError):
            compat.input_profile(row)

    def test_both_metadata_namespaces_are_retained(self):
        for schema in (V33, V37, V39):
            self.assertEqual(compat.metadata_profile(graph(schema), metadata(schema)),
                             compat.PROFILES[schema])

    def test_metadata_cross_namespace_substitution_is_rejected(self):
        for left, right in ((V33, V37), (V37, V33)):
            with self.subTest(left=left), self.assertRaises(ValueError):
                compat.metadata_profile(graph(left), metadata(right))

    def test_resolved_registry_count_is_not_a_whole_lock_count(self):
        for count in (156, 162, True):
            row = metadata(V37)
            row["active_registry_packages"] = count
            with self.subTest(count=count), self.assertRaises(ValueError):
                compat.metadata_profile(graph(V37), row)

    def test_default_native_activation_is_rejected(self):
        for activation in (True, None, 0):
            row = metadata(V37)
            row["native_feature_default_enabled"] = activation
            with self.subTest(activation=activation), self.assertRaises(ValueError):
                compat.metadata_profile(graph(V37), row)

    def test_selected_original_document_commands_are_exact(self):
        self.assertEqual(compat.PROFILES[V33]["document_controls"],
                         "scripts/ci/test_hia_exact_ci_graph_v33.py")
        self.assertEqual(compat.PROFILES[V33]["document_arguments"], ("V33Documents", "-v"))
        self.assertEqual(compat.PROFILES[V37]["document_controls"],
                         "scripts/ci/test_hia_exact_ci_graph_v37.py")
        self.assertEqual(compat.PROFILES[V37]["document_arguments"], ("-v",))

    def test_actual_current_wrappers_apply_pair_gate(self):
        for path in ("run_generation_witness_owned_transport_current_v1.py",
                     "run_generation_witness_optimized_native_stack_current_v1.py"):
            for schema in (V33, V37, V39):
                value = prepared(schema)
                calls = []
                def actual_load(*args):
                    calls.append(args)
                    return value, {"fixture_only": "no-process"}
                reader_calls = []
                def selected_reader(*args):
                    reader_calls.append(args)
                    return types.SimpleNamespace(load_inputs=actual_load)
                selected = types.SimpleNamespace(load_reader=selected_reader, input_profile=compat.input_profile)
                namespace = {"compat": selected, "ROOT": ROOT,
                             "retained_driver_identity": lambda: None}
                load = function(SOURCE_ROOT / "scripts/ci" / path, "load_current_inputs", namespace)
                observed, _ = load("fixture-receipt", "a" * 40)
                self.assertIs(observed, value)
                self.assertEqual(len(calls), 1)
                self.assertEqual(reader_calls, [(ROOT, "a" * 40)])
                value["schema"] = "trnm.hia-public-exact-ci-inputs.v1"
                with self.assertRaises(ValueError):
                    load("fixture-receipt", "a" * 40)

    def test_release_consumer_applies_pair_gate(self):
        path = SOURCE_ROOT / "hia/platform/release_unsigned_current_graph_v4/contract.py"
        namespace = {"compat": compat}
        load = function(path, "load_current_inputs", namespace)
        for schema in (V33, V37, V39):
            value = prepared(schema)
            reader = types.SimpleNamespace(load_inputs=lambda *args: (value, {}))
            self.assertIs(load("fixture", ROOT, "a" * 40, reader, value["producer_graph"])[0], value)
            value["schema"] = "wrong"
            with self.assertRaises(ValueError):
                load("fixture", ROOT, "a" * 40, reader, value["producer_graph"])

    def test_release_readback_requires_actual_metadata_pair(self):
        path = SOURCE_ROOT / "hia/platform/release_unsigned_current_graph_v4/contract.py"
        check = function(path, "validate_current_metadata_report", {"compat": compat})
        for schema in (V33, V37, V39):
            self.assertEqual(check(graph(schema), metadata(schema)), compat.PROFILES[schema])
            other = V33 if schema == V37 else V37
            with self.assertRaises(ValueError):
                check(graph(schema), metadata(other))
        raw = (SOURCE_ROOT / "hia/platform/release_unsigned_current_graph_v4/current.py").read_text()
        self.assertIn("c.validate_current_metadata_report(", raw)


class ActualReaderByteControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (READER_ROOT / compat.CURRENT_INPUTS).read_bytes()
        cls.oid = hashlib.sha1(b"blob " + str(len(cls.raw)).encode() + b"\0" + cls.raw,
                               usedforsecurity=False).hexdigest()
        cls.tree = ("100644 blob " + cls.oid + "\t" + compat.CURRENT_INPUTS + "\0").encode()

    def check(self, **changes):
        args = {"raw": self.raw, "mode": 0o100644, "tree": self.tree,
                "expected_head": "a" * 40, "actual_head": "a" * 40}
        args.update(changes)
        return compat.verify_tracked_reader(**args)

    def test_actual_reviewed_reader_bytes_are_bound(self):
        self.assertEqual(self.check(), compat.identity(self.raw))

    def test_reader_byte_drift_is_rejected(self):
        with self.assertRaises(ValueError):
            self.check(raw=self.raw + b"\n")

    def test_actual_head_drift_is_rejected(self):
        with self.assertRaises(ValueError):
            self.check(actual_head="b" * 40)

    def test_same_reader_in_another_git_blob_is_rejected(self):
        with self.assertRaises(ValueError):
            self.check(tree=self.tree.replace(self.oid.encode(), b"0" * 40))

    def test_untracked_reader_is_rejected(self):
        with self.assertRaises(ValueError):
            self.check(tree=b"")

    def test_duplicate_tree_rows_are_rejected(self):
        with self.assertRaises(ValueError):
            self.check(tree=self.tree * 2)

    def test_foreign_reader_path_is_rejected(self):
        with self.assertRaises(ValueError):
            self.check(tree=self.tree.replace(compat.CURRENT_INPUTS.encode(), b"scripts/foreign.py"))

    def test_executable_mode_substitution_is_rejected(self):
        with self.assertRaises(ValueError):
            self.check(mode=0o100755)

    def test_nonblob_git_kind_is_rejected(self):
        with self.assertRaises(ValueError):
            self.check(tree=self.tree.replace(b" blob ", b" tree "))


def main():
    global SOURCE_ROOT, READER_ROOT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--reader-root", type=Path,
                        help="Explicit byte-only source control; never changes the production root")
    parser.add_argument("--graph-documents", action="store_true")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()
    SOURCE_ROOT = args.root.resolve(strict=True)
    READER_ROOT = args.reader_root.resolve(strict=True) if args.reader_root else SOURCE_ROOT
    if args.graph_documents:
        compat.require(args.reader_root is None and SOURCE_ROOT == ROOT,
                       "Document admission must run from the actual producer without a fixture root")
        compat.require(not any(key.startswith(("TRNM_V32_GRAPH_TEST_", "TRNM_V33_GRAPH_TEST_",
                                              "TRNM_V37_GRAPH_TEST_", "TRNM_V39_GRAPH_TEST_")) for key in os.environ),
                       "Production document controls reject ambient graph fixtures")
        head = subprocess.check_output(["/usr/bin/git", "--no-replace-objects", "rev-parse", "HEAD"],
                                        cwd=SOURCE_ROOT, stderr=subprocess.PIPE, timeout=60).decode().strip()
        reader = compat.load_reader(SOURCE_ROOT, head)
        admitted, authority = reader.producer_graph(SOURCE_ROOT, head)
        selected = compat.require_authority(SOURCE_ROOT, admitted, authority)
        subprocess.run([sys.executable, "-B", str(SOURCE_ROOT / selected["document_controls"]),
                        *selected["document_arguments"]], cwd=SOURCE_ROOT, check=True)
    suite = unittest.TestSuite([
        unittest.defaultTestLoader.loadTestsFromTestCase(PairControls),
        unittest.defaultTestLoader.loadTestsFromTestCase(ActualReaderByteControls),
    ])
    result = unittest.TextTestRunner(verbosity=2 if args.verbose else 1).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
