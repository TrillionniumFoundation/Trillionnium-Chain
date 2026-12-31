#!/usr/bin/env python3
"""Current V48/V63 data controls, plus every unchanged V42 input control.

Old V62 reader bytes and the complete original V42 controls remain preserved.
Synthetic headers stop at the actual source gate. They never represent a
successful source, Cargo or native execution.
"""
from __future__ import annotations
import argparse
import ast
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import types
import unittest
from unittest.mock import patch
import hia_exact_ci_inputs_current_v48_v64 as inputs
import hia_current_graph_compat_current_v48_v64 as compat

SCHEMA = "trnm.hia-public-exact-ci-inputs.current-v48-v64"
GRAPH_SCHEMA = "trnm.generation-current-producer-graph.v48-v64"
METADATA_SCHEMA = "trnm.generation-current-default-metadata.v48-v64"
FROZEN = {
    "hia_current_cargo_graph_v48.py": "1065a5e4b23c3dbbcd7048aeb6b28a9aebfcfef6f8c4d8f189f905739468b95c",
    "hia_exact_ci_inputs_current_v48.py": "eaa0a826b5ff03c8dc0837006cfa0c2900e23d077f4098bb4ab74ca76750bccf",
    "hia_current_graph_compat_current_v48.py": "5d86180ea9dadb9ee3c65dd5cafc883e7d147b87f2d4d9840e31ef0b5288c589",
    "hia_current_execution_scope_current_v48.py": "2afd3085dd8980af3a707ee867cf2292c893f7ef4dce8f24ab48b4a22fc91039",
    "hia_registry_source_snapshot_current_v48.py": "a319b1b080405c043f720b86964795a83f82b0165257a1984d4c35137e393b9b",
    "hia_current_inputs_workflow_v48.py": "3b1834b81468fbd423d5102f18b8e40ecb550e82627de05504c2a887c4eb8a94",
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
                     "environment", "git", "hepta_snapshot", "archive"):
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
        with self.assertRaises(ValueError):
            inputs.producer_schema({"schema": "trnm.generation-current-producer-graph.v48-v62"})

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

    def test_entire_old_v62_input_pair_cannot_be_relabelled(self):
        current = copy.deepcopy(self.report)
        self.report["schema"] = "trnm.hia-public-exact-ci-inputs.current-v48-v62"
        self.invoke()
        self.report = current
        self.report["producer_graph"]["schema"] = "trnm.generation-current-producer-graph.v48-v62"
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
        self.assertEqual(row["authority"], "scripts/ci/hia_current_cargo_graph_v48_v64.py")
        self.assertEqual(row["document_controls"], "scripts/ci/test_hia_current_cargo_graph_v48_v64.py")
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
               "active_registry_packages": 157, "local_targets": 481, "native_feature_default_enabled": False,
               "normalized_graph": {"sha256": "a" * 64},
               "local_resolved_features": {"fixture": []}}
        self.assertEqual(compat.metadata_profile(self.graph, row), compat.profile(self.graph))
        for field, wrong in (
            ("schema", "trnm.generation-settlement-default-metadata.v42"), ("workspace_members", 29),
            ("packages", 186), ("active_registry_packages", 162), ("local_targets", 479), ("local_targets", 480), ("native_feature_default_enabled", True),
            ("normalized_graph", {"sha256": "b" * 64}), ("local_resolved_features", {"fixture": ["foreign"]}),
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                compat.metadata_profile(self.graph, {**row, field: wrong})

    def test_unconfigured_reader_and_complete_physical_mode_are_refused(self):
        raw = b"Explicit inert loader record; no source or native qualification.\n"
        expected = compat.identity(raw)
        oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw,
                           usedforsecurity=False).hexdigest()
        tree = ("100644 blob " + oid + "\t" + compat.CURRENT_INPUTS + "\0").encode()
        head = "c" * 40
        with patch.object(compat, "CURRENT_READER_IDENTITY", None):
            with self.assertRaises(ValueError):
                compat.verify_reader_bytes(raw)
        with patch.object(compat, "CURRENT_READER_IDENTITY", expected):
            self.assertEqual(compat.verify_tracked_reader(raw, 0o644, tree, head, head), expected)
            for mode in (0o600, 0o444, 0o664, 0o755, 0o1644, 0o4644):
                with self.subTest(mode=oct(mode)), self.assertRaises(ValueError):
                    compat.verify_tracked_reader(raw, mode, tree, head, head)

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
            (0o600, tree, head), (0o444, tree, head), (0o664, tree, head),
            (0o755, tree, head), (0o644, tree + tree, head), (0o644, tree, "d" * 40),
            (0o644, tree.replace(b"current_v48_v64", b"v42"), head),
        ):
            with self.subTest(mode=mode, actual=actual), self.assertRaises(ValueError):
                compat.verify_tracked_reader(raw, mode, record, head, actual)


class CurrentCaptureFiles(unittest.TestCase):
    """Real temporary Git/file controls; these do not qualify native execution."""
    root: Path

    def git(self, *args):
        result = subprocess.run(["git", *args], cwd=self.fixture, check=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return result.stdout

    def commit(self):
        self.git("add", "--", self.name)
        self.git("-c", "user.name=HIA integrity fixture",
                 "-c", "user.email=hia-fixture@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "-qm", "Synthetic reader integrity fixture")
        return self.git("rev-parse", "HEAD").decode().strip()

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="current-v48-capture-fixture-")
        self.directory = Path(self.temporary.name).resolve()
        self.fixture = self.directory / "source"
        self.fixture.mkdir()
        self.name = "hia/qualification/current-cargo-graph-v63/normalized-graphs.json.gz"
        self.path = self.fixture / self.name
        self.path.parent.mkdir(parents=True)
        # The temporary Git fixture is explicitly inert data, never a graph receipt.
        self.raw = b"V63 capture integrity fixture; no Cargo or native qualification.\n"
        self.binding = {"bytes": len(self.raw), "sha256": hashlib.sha256(self.raw).hexdigest(),
                        "git_blob": hashlib.sha1(b"blob " + str(len(self.raw)).encode() + b"\0" + self.raw,
                                                usedforsecurity=False).hexdigest(),
                        "git_mode": "100644", "physical_mode": "0644"}
        fixture_pin = patch.object(inputs, "CURRENT_CAPTURE_INPUTS", {self.name: self.binding})
        fixture_pin.start()
        self.addCleanup(fixture_pin.stop)
        self.path.write_bytes(self.raw)
        self.path.chmod(0o644)
        self.git("init", "-q")
        self.head = self.commit()

    def tearDown(self):
        self.temporary.cleanup()

    def capture(self, head=None):
        return inputs.capture_current_reader_inputs(self.fixture, self.head if head is None else head)

    def test_one_declared_artifact_has_real_git_bytes_and_physical_mode(self):
        self.assertEqual(set(inputs.CURRENT_CAPTURE_INPUTS), {self.name})
        self.assertEqual(self.capture(), inputs.capture_extension_declaration())
        self.assertEqual(self.capture()["sources"][self.name]["sha256"],
                         hashlib.sha256(self.raw).hexdigest())
        self.assertEqual(self.capture()["physical_modes"], {self.name: "0644"})
        self.assertFalse(self.capture()["retained_snapshot_fields_changed"])

    def test_missing_artifact_is_refused(self):
        self.path.unlink()
        with self.assertRaises((ValueError, OSError)):
            self.capture()

    def test_same_size_changed_bytes_are_refused(self):
        self.path.write_bytes(self.raw[:-1] + bytes([self.raw[-1] ^ 1]))
        with self.assertRaisesRegex(ValueError, "bytes differ"):
            self.capture()

    def test_truncated_or_extended_artifact_is_refused(self):
        for changed in (self.raw[:-1], self.raw + b"\0"):
            self.path.write_bytes(changed)
            with self.subTest(size=len(changed)), self.assertRaises(ValueError):
                self.capture()

    def test_complete_physical_permission_mode_is_required(self):
        for mode in (0o600, 0o444, 0o664, 0o755):
            self.path.chmod(mode)
            with self.subTest(mode=oct(mode)), self.assertRaises(ValueError):
                self.capture()
        self.path.chmod(0o644)

    def test_file_symlink_alias_is_refused(self):
        alias = self.directory / "same-bytes.gz"
        self.path.rename(alias)
        self.path.symlink_to(alias)
        with self.assertRaises(ValueError):
            self.capture()

    def test_parent_directory_alias_is_refused(self):
        parent = self.path.parent
        alias = self.directory / "same-directory"
        parent.rename(alias)
        parent.symlink_to(alias, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.capture()

    def test_hardlink_alias_is_refused(self):
        os.link(self.path, self.directory / "same-inode.gz")
        with self.assertRaises(ValueError):
            self.capture()

    def test_mutable_or_foreign_head_alias_is_refused(self):
        for head in ("HEAD", "refs/heads/master", self.head + "^0", "0" * 40):
            with self.subTest(head=head), self.assertRaises(ValueError):
                self.capture(head)

    def test_same_physical_bytes_with_another_committed_blob_are_refused(self):
        self.path.write_bytes(self.raw[:-1] + bytes([self.raw[-1] ^ 1]))
        self.head = self.commit()
        self.path.write_bytes(self.raw)
        with self.assertRaisesRegex(ValueError, "triggering Git blob or mode"):
            self.capture()

    def test_after_capture_cannot_accept_an_artifact_changed_since_before(self):
        before = self.capture()
        self.path.write_bytes(self.raw[:-1] + bytes([self.raw[-1] ^ 1]))
        with self.assertRaises(ValueError):
            self.capture()
        self.assertEqual(before, inputs.capture_extension_declaration())


    def test_reserved_capture_namespace_or_retained_map_overlap_is_refused(self):
        identity = inputs.capture_extension_declaration()["sources"][self.name]
        old_key = inputs.previous_current.CURRENT_CAPTURE_KEY
        old_capture = inputs.previous_current.capture_extension_declaration()
        for retained_source in (
            {"sources": {self.name: identity}, old_key: old_capture},
            {"sources": {}, old_key: old_capture,
             inputs.CURRENT_CAPTURE_KEY: inputs.capture_extension_declaration()},
        ):
            with self.subTest(source=retained_source), \
                 patch.object(inputs.previous_current, "source_snapshot", return_value=retained_source), \
                 patch.object(inputs, "capture_current_reader_inputs") as capture:
                with self.assertRaisesRegex(ValueError, "replace or alias"):
                    inputs.source_snapshot(self.root, self.head)
                capture.assert_not_called()

    def test_complete_old_capture_is_mandatory_before_any_new_artifact_read(self):
        old = inputs.previous_current
        valid = old.capture_extension_declaration()
        cases = [{"sources": {}}]
        for field in valid:
            changed = copy.deepcopy(valid)
            changed.pop(field)
            cases.append({"sources": {}, old.CURRENT_CAPTURE_KEY: changed})
        for changed in cases:
            with self.subTest(capture=changed), \
                 patch.object(old, "source_snapshot", return_value=changed), \
                 patch.object(inputs, "capture_current_reader_inputs") as new_capture:
                with self.assertRaisesRegex(ValueError, "preceding V48/V62 capture extension changed"):
                    inputs.source_snapshot(self.root, self.head)
                new_capture.assert_not_called()

    def test_unconfigured_or_aliased_new_capture_declaration_is_refused(self):
        for value in ({}, {self.name: None}, {self.name: self.binding, "foreign": self.binding}):
            with self.subTest(value=value), patch.object(inputs, "CURRENT_CAPTURE_INPUTS", value):
                with self.assertRaises(ValueError):
                    inputs.capture_extension_declaration()
        for field, wrong in (("bytes", True), ("sha256", "0"), ("git_blob", "1"),
                             ("git_mode", "100755"), ("physical_mode", "0600")):
            with self.subTest(field=field), patch.object(inputs, "CURRENT_CAPTURE_INPUTS",
                    {self.name: {**self.binding, field: wrong}}):
                with self.assertRaises(ValueError):
                    inputs.capture_extension_declaration()


class ActualCurrentCapture(unittest.TestCase):
    """Explicit committed-source integration; never substitutes a synthetic capture."""
    root: Path

    def test_actual_retained_capture_and_current_scope_preserve_the_full_interval(self):
        import hia_current_execution_scope_current_v48_v63 as scope
        head = inputs.git(self.root, "rev-parse", "HEAD").decode().strip()
        before = inputs.previous_current.source_snapshot(self.root, head)
        self.assertNotIn(inputs.CURRENT_CAPTURE_KEY, before)
        self.assertFalse(set(inputs.CURRENT_CAPTURE_INPUTS).intersection(before["sources"]))
        with self.assertRaises(ValueError):
            scope.capture(before, self.root)
        with patch.object(inputs.previous_current, "source_snapshot",
                          wraps=inputs.previous_current.source_snapshot) as original:
            captured = inputs.source_snapshot(self.root, head)
            original.assert_called_once_with(self.root, head)
        self.assertEqual({key: value for key, value in captured.items()
                          if key != inputs.CURRENT_CAPTURE_KEY}, before)
        self.assertEqual(captured[inputs.CURRENT_CAPTURE_KEY], inputs.capture_extension_declaration())
        observed = scope.capture(captured, self.root)
        self.assertEqual(observed, scope.declared_scope(self.root))
        self.assertEqual((len(observed["source_sha256"]), len(observed["cargo_authority_sha256"]),
                          observed["unique_contexts"], len(observed["feature_axes"])), (69, 8, 31, 4))
        self.assertEqual(inputs.source_snapshot(self.root, head), captured)
        removed = copy.deepcopy(captured)
        removed.pop(inputs.CURRENT_CAPTURE_KEY)
        with self.assertRaises(ValueError):
            scope.capture(removed, self.root)
        for field in ("sources", "git_bindings", "physical_modes"):
            changed = copy.deepcopy(captured)
            changed[inputs.CURRENT_CAPTURE_KEY][field].clear()
            with self.subTest(field=field), self.assertRaises(ValueError):
                scope.capture(changed, self.root)


def build_suite(root, *, actual_capture=False):
    root = Path(root).resolve(strict=True)
    suite = unittest.TestSuite()
    parents = (OriginalOperations, ReceiptDomains, PairAndReader, CurrentCaptureFiles)
    if actual_capture:
        parents += (ActualCurrentCapture,)
    for parent in parents:
        selected = type(parent.__name__, (parent,), {"root": root, "__module__": __name__})
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(selected))
    path = root / "scripts/ci/test_hia_exact_ci_inputs_v42.py"
    original = types.ModuleType("trnm_current_v48_v64_frozen_input_controls")
    original.__file__ = str(path)
    exec(compile(path.read_bytes(), str(path), "exec", dont_inherit=True), original.__dict__)
    suite.addTests(original.build_suite(root))
    return suite

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("-v", "--verbose", action="store_true")
    parser.add_argument("--actual-capture", action="store_true",
                        help="Run the additional real clean committed-source capture-to-scope interval")
    args = parser.parse_args()
    result = unittest.TextTestRunner(verbosity=2 if args.verbose else 1).run(
        build_suite(args.root, actual_capture=args.actual_capture))
    return 0 if result.wasSuccessful() else 1

if __name__ == "__main__":
    raise SystemExit(main())
