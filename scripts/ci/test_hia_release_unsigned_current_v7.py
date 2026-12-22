#!/usr/bin/env python3
"""Release V7 source and functional controls; no native qualification occurs."""
from __future__ import annotations

import ast
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts/ci"))

from hia.platform.release_unsigned_current_graph_v6 import contract as previous
from hia.platform.release_unsigned_current_graph_v7 import contract
from scripts.ci import hia_exact_ci_graph_v42 as old_graph
from scripts.ci import hia_exact_ci_graph_v49 as current_graph


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def stages(path):
    return [ast.dump(node, include_attributes=False)
            for node in ast.walk(ast.parse(path.read_bytes()))
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id == "stage"]


def data_only_metadata():
    """Explicit synthetic report; no execution evidence is created here."""
    return {
        "schema": "trnm.worker-decisions-default-metadata.v49",
        "workspace_members": 29, "active_registry_packages": 157,
        "native_feature_default_enabled": False,
        "worker_candidate_features_enabled": False,
        "actual_inactive_feature_declarations": {
            "v49": copy.deepcopy(contract.INACTIVE_WORKER_FEATURE_DECLARATIONS)},
    }


class ReleaseSourceControls(unittest.TestCase):
    def test_complete_v6_and_earlier_sources_remain_byte_frozen(self):
        self.assertEqual(contract.retained_sources(ROOT), {
            **contract.RETAINED_V3, **contract.RETAINED_V4,
            **contract.RETAINED_PUBLIC_V5, **contract.RETAINED_V6})
        for name, expected in contract.RETAINED_V6.items():
            with self.subTest(name=name):
                raw = subprocess.check_output([
                    "git", "--no-replace-objects", "show",
                    contract.RETAINED_V6_HEAD + ":" + name], cwd=ROOT)
                self.assertEqual(identity(raw), expected)
                self.assertEqual((ROOT / name).read_bytes(), raw)

    def test_changed_retained_v6_source_is_refused(self):
        actual = contract.identity
        for name in contract.RETAINED_V6:
            def changed(path):
                return {"bytes": 0, "sha256": "0" * 64} if Path(path) == ROOT / name else actual(path)
            with self.subTest(name=name), patch.object(contract, "identity", side_effect=changed):
                with self.assertRaisesRegex(ValueError, "Unchanged retained Release source differs"):
                    contract.retained_sources(ROOT)

    def test_complete_current_builder_changes_only_receipt_namespaces(self):
        old = (ROOT / previous.NEW_PLATFORM / "current.py").read_text()
        new = (ROOT / contract.NEW_PLATFORM / "current.py").read_text()
        normalized = new.replace("V49-admitted", "V42-admitted").replace(
            "trnm.release-unsigned-actual-current-crate.v7",
            "trnm.release-unsigned-actual-current-crate.v6").replace(
            "trnm.release-unsigned-actual-current-comparison.v7",
            "trnm.release-unsigned-actual-current-comparison.v6")
        self.assertEqual(normalized, old)
        self.assertEqual(stages(ROOT / contract.NEW_PLATFORM / "current.py"),
                         stages(ROOT / previous.NEW_PLATFORM / "current.py"))

    def test_current_outer_native_stages_and_deadlines_are_unchanged(self):
        self.assertEqual(
            stages(ROOT / "scripts/ci/run_current_profile_v49_release_unsigned_current_v7.py"),
            stages(ROOT / "scripts/ci/run_current_profile_v42_release_unsigned_current_v6.py"))

    def test_current_source_relation_binds_the_complete_v7_components(self):
        profiles = contract.current_profile
        relation = profiles.source_relation("release-unsigned-current-v6", ROOT)
        self.assertEqual(relation["current_driver"],
                         "scripts/ci/run_current_profile_v49_release_unsigned_current_v7.py")
        self.assertEqual(relation["current_schema"],
                         "trnm.hia-current-profile.release-unsigned-current-v6.v49")
        mapping = json.loads((ROOT / profiles.RELATIONS).read_bytes())
        for name in (contract.NEW_PLATFORM + "/contract.py", contract.NEW_PLATFORM + "/current.py"):
            with self.subTest(component=name):
                row = mapping["components"][name]
                self.assertEqual(profiles.transform((ROOT / row["retained_driver"]).read_bytes(), row),
                                 (ROOT / name).read_bytes())

    def test_v7_sources_and_retained_domain_are_in_the_interval(self):
        expected = {
            contract.NEW_PLATFORM + "/__init__.py", contract.NEW_PLATFORM + "/contract.py",
            contract.NEW_PLATFORM + "/current.py", contract.NEW_PLATFORM + "/README.md",
            "scripts/ci/hia_current_profile_v49.py", "scripts/ci/hia_current_profiles_v49.json",
            "scripts/ci/hia_current_profile_adapters_v49.json", contract.CURRENT_INPUTS,
            "scripts/ci/hia_current_graph_compat_v49.py", "scripts/ci/hia_exact_ci_graph_v49.py",
            "scripts/ci/test_hia_release_unsigned_current_v7.py",
            "scripts/ci/run_current_profile_v49_release_unsigned_current_v7.py",
        }
        self.assertTrue(expected | set(contract.RETAINED_V6) <= set(contract.OWN_FILES))
        self.assertEqual(len(contract.OWN_FILES), len(set(contract.OWN_FILES)))
        self.assertEqual(contract.SCHEMA, "trnm.release-unsigned-current-graph-domains.v7")
        self.assertEqual(previous.SCHEMA, "trnm.release-unsigned-current-graph-domains.v6")

    def test_new_reader_pin_matches_the_actual_bytes_and_separate_compat(self):
        raw = (ROOT / contract.CURRENT_INPUTS).read_bytes()
        self.assertEqual(identity(raw), contract.CURRENT_INPUTS_IDENTITY)
        self.assertEqual(contract.CURRENT_INPUTS_IDENTITY, contract.compat.V49_READER_IDENTITY)
        self.assertNotEqual(contract.CURRENT_INPUTS_IDENTITY, previous.CURRENT_INPUTS_IDENTITY)

    def test_foreign_compat_or_changed_reader_pin_is_refused_before_loading(self):
        with patch.object(contract.compat, "load_reader") as loader:
            with patch.object(contract, "CURRENT_INPUTS_IDENTITY", {"bytes": 1, "sha256": "0" * 64}):
                with self.assertRaisesRegex(ValueError, "separate V49 reader pin"):
                    contract.current_input_reader(ROOT, "a" * 40)
            with tempfile.TemporaryDirectory(prefix="release-v7-foreign-root-") as directory:
                with self.assertRaisesRegex(ValueError, "another producer"):
                    contract.current_input_reader(Path(directory), "a" * 40)
            loader.assert_not_called()


class ReleaseGraphAndMetadataControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Full actual manifest source admission only. No Cargo command executes.
        cls.admitted = current_graph.admit(ROOT)

    def setUp(self):
        self.graph = copy.deepcopy(self.admitted)
        self.metadata = data_only_metadata()

    def test_actual_complete_graph_has_exact_new_declarations(self):
        self.assertEqual(self.graph["schema"], contract.GRAPH_SCHEMA)
        self.assertEqual((self.graph["workspace_members"], self.graph["registry_packages"]), (29, 162))
        self.assertEqual(len(self.graph["producer_manifests"]), 31)
        self.assertEqual(contract.reviewed_worker_feature_declarations(self.graph),
                         contract.WORKER_FEATURE_DECLARATIONS)
        self.assertIs(self.graph["worker_candidate_features_enabled"], False)
        self.assertIs(self.graph["runtime_equivalence_claimed"], False)

    def test_old_graph_still_refuses_the_current_worker_manifests(self):
        with self.assertRaisesRegex(ValueError, "unrelated producer bytes changed"):
            old_graph.admit(ROOT)

    def test_new_exact_pair_accepts_data_without_execution_claims(self):
        self.assertEqual(contract.validate_current_metadata_report(self.graph, self.metadata)["input_schema"],
                         "trnm.hia-public-exact-ci-inputs.v9")

    def test_old_release_refuses_the_new_graph_and_metadata_pair(self):
        with self.assertRaisesRegex(ValueError, "exact V42 graph"):
            previous.validate_current_metadata_report(self.graph, self.metadata)
        self.assertEqual(previous.INPUT_SCHEMA, "trnm.hia-public-exact-ci-inputs.v8")
        self.assertEqual(previous.GRAPH_SCHEMA, "trnm.generation-settlement-producer-graph.v42")

    def test_consistent_old_pairs_cannot_be_relabelled_as_v7(self):
        for schema, row in contract.compat.PROFILES.items():
            if schema == contract.GRAPH_SCHEMA:
                continue
            with self.subTest(schema=schema), self.assertRaises(ValueError):
                contract.validate_current_metadata_report({**self.graph, "schema": schema},
                    {**self.metadata, "schema": row["metadata_schema"]})

    def test_missing_changed_extra_or_enabled_worker_declarations_are_refused(self):
        for field in ("worker_feature_declarations", "worker_candidate_features_enabled"):
            changed = copy.deepcopy(self.graph)
            del changed[field]
            with self.subTest(field=field), self.assertRaises(ValueError):
                contract.validate_current_metadata_report(changed, self.metadata)
        for value in (True, 0, "false", None):
            with self.subTest(enabled=value), self.assertRaises(ValueError):
                contract.validate_current_metadata_report(
                    {**self.graph, "worker_candidate_features_enabled": value}, self.metadata)
        for owner in contract.WORKER_FEATURE_DECLARATIONS:
            changed = copy.deepcopy(self.graph)
            del changed["worker_feature_declarations"][owner]
            with self.subTest(owner=owner), self.assertRaises(ValueError):
                contract.validate_current_metadata_report(changed, self.metadata)
        changed = copy.deepcopy(self.graph)
        first = next(iter(changed["worker_feature_declarations"].values()))
        first[next(iter(first))] = []
        with self.assertRaises(ValueError):
            contract.validate_current_metadata_report(changed, self.metadata)
        changed = copy.deepcopy(self.graph)
        changed["worker_feature_declarations"]["other/Cargo.toml"] = {"foreign": []}
        with self.assertRaises(ValueError):
            contract.validate_current_metadata_report(changed, self.metadata)

    def test_metadata_must_record_both_exact_inactive_declarations(self):
        for field in ("actual_inactive_feature_declarations", "worker_candidate_features_enabled"):
            changed = copy.deepcopy(self.metadata)
            del changed[field]
            with self.subTest(field=field), self.assertRaises(ValueError):
                contract.validate_current_metadata_report(self.graph, changed)
        for value in (True, 0, "false", None):
            with self.subTest(enabled=value), self.assertRaises(ValueError):
                contract.validate_current_metadata_report(self.graph,
                    {**self.metadata, "worker_candidate_features_enabled": value})
        for package in contract.INACTIVE_WORKER_FEATURE_DECLARATIONS:
            changed = copy.deepcopy(self.metadata)
            del changed["actual_inactive_feature_declarations"]["v49"][package]
            with self.subTest(package=package), self.assertRaises(ValueError):
                contract.validate_current_metadata_report(self.graph, changed)
        changed = copy.deepcopy(self.metadata)
        changed["actual_inactive_feature_declarations"]["v49"]["trnm-worker-agent"][
            "worker-decisions-candidate"] = ["dep:trnm-worker-task-state-boundary"]
        with self.assertRaises(ValueError):
            contract.validate_current_metadata_report(self.graph, changed)

    def test_cross_namespace_missing_and_coerced_metadata_is_refused(self):
        for key, values in (("schema", ("trnm.generation-settlement-default-metadata.v42", None)),
                            ("workspace_members", (28, 29.0, "29", True)),
                            ("active_registry_packages", (162, 157.0, "157", True)),
                            ("native_feature_default_enabled", (True, 0, "false", None))):
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    contract.validate_current_metadata_report(self.graph, {**self.metadata, key: value})
            changed = dict(self.metadata)
            del changed[key]
            with self.assertRaises(ValueError):
                contract.validate_current_metadata_report(self.graph, changed)

    def test_current_input_loader_retains_obligation_key_and_new_exact_pair(self):
        prepared = {"schema": contract.INPUT_SCHEMA, "workspace_members": 29,
                    "producer_graph": self.graph, "producer_metadata": self.metadata}
        reader = SimpleNamespace(__file__=str(ROOT / contract.CURRENT_INPUTS))
        with patch.object(contract.current_profile, "load_inputs", return_value=(prepared, {})) as loader:
            self.assertEqual(contract.load_current_inputs("fixture-only", ROOT, "a" * 40, reader, self.graph),
                             (prepared, {}))
            loader.assert_called_once_with("release-unsigned-current-v6", "fixture-only", ROOT, "a" * 40)
        for field, value in (("schema", previous.INPUT_SCHEMA), ("producer_metadata", None),
                             ("producer_graph", {**self.graph, "schema": previous.GRAPH_SCHEMA})):
            with patch.object(contract.current_profile, "load_inputs",
                              return_value=({**prepared, field: value}, {})):
                with self.subTest(field=field), self.assertRaises(ValueError):
                    contract.load_current_inputs("fixture-only", ROOT, "a" * 40, reader, self.graph)

    def test_old_input_reader_path_is_refused_before_loading(self):
        reader = SimpleNamespace(__file__=str(ROOT / previous.CURRENT_INPUTS))
        with patch.object(contract.current_profile, "load_inputs") as loader:
            with self.assertRaisesRegex(ValueError, "another source"):
                contract.load_current_inputs("fixture-only", ROOT, "a" * 40, reader, self.graph)
            loader.assert_not_called()

    def test_raw_metadata_command_keeps_complete_arguments_and_deadline(self):
        tool = Path(sys.executable).resolve(strict=True)
        metadata = {"fixture_only": True, "packages": [], "workspace_members": []}
        raw = json.dumps(metadata).encode()
        with tempfile.TemporaryDirectory(prefix="release-v7-command-control-") as temporary:
            output = Path(temporary)
            directory = output / "commands/complete-locked-metadata"
            directory.mkdir(parents=True)
            (directory / "stdout.raw").write_bytes(raw)
            (directory / "stderr.raw").write_bytes(b"")
            command = {"argv": [str(tool), "metadata", "--locked", "--offline", "--format-version=1",
                                 "--manifest-path", str(ROOT / "trillionnium/Cargo.toml")],
                       "cwd": str(ROOT / "trillionnium"), "exit_code": 0, "timed_out": False,
                       "timeout_seconds": 60, "tool_before": contract.identity(tool),
                       "tool_after": contract.identity(tool), "stdout": identity(raw), "stderr": identity(b"")}
            contract.save(directory / "command.json", command)
            self.assertEqual(set(contract.metadata_command_snapshot(ROOT, output, tool, metadata)),
                             {"command.json", "stdout.raw", "stderr.raw"})
            for key, value in (("exit_code", False), ("exit_code", 1), ("timed_out", 0),
                               ("timeout_seconds", 61), ("cwd", "/another/source"),
                               ("argv", command["argv"] + ["--features", "worker-decisions-candidate"]),
                               ("stdout", identity(b"changed raw metadata"))):
                contract.save(directory / "command.json", {**command, key: value})
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    contract.metadata_command_snapshot(ROOT, output, tool, metadata)


if __name__ == "__main__":
    unittest.main()
