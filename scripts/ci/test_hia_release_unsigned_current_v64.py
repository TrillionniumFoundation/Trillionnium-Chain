#!/usr/bin/env python3
"""Current Release source and readback controls; native qualification is separate."""
from __future__ import annotations
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts/ci"))
import hia_current_profiles_current_v48_v64 as profiles
from hia.platform.release_unsigned_current_graph_v6 import contract as previous
from hia.platform.release_unsigned_current_graph_v64 import contract
PROFILE = "release-unsigned-current-v6"
DRIVER = "scripts/ci/run_current_profile_v48_v64_release_unsigned_current_v6.py"
OLD_DRIVER = "scripts/ci/run_current_profile_v42_release_unsigned_current_v6.py"
CONTROL = "scripts/ci/test_hia_release_unsigned_current_v64.py"

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def git(*args):
    env = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
               GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    return subprocess.check_output(["git", "--no-replace-objects", *args],
        cwd=ROOT, env=env, stderr=subprocess.PIPE, timeout=60)

def stages(name):
    return [ast.dump(n, include_attributes=False) for n in ast.walk(ast.parse((ROOT / name).read_bytes()))
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "stage"]

class CurrentReleaseSourceControls(unittest.TestCase):
    def test_complete_retained_v3_v4_v5_v6_bytes_are_unchanged(self):
        self.assertEqual(contract.retained_sources(ROOT), {
            **contract.RETAINED_V3, **contract.RETAINED_V4,
            **contract.RETAINED_PUBLIC_V5, **contract.RETAINED_V6})
        self.assertEqual(contract.DONOR, previous.DONOR)
        self.assertEqual(contract.ORIGINAL, previous.ORIGINAL)

    def test_full_source_relations_restore_each_original_file(self):
        row = profiles.source_relation(PROFILE, ROOT)
        self.assertEqual(row["retained_driver"], OLD_DRIVER)
        self.assertEqual(row["current_driver"], DRIVER)
        self.assertEqual(row["current_schema"], "trnm.hia-current-profile.release-unsigned-current-v6.v48-v64")
        mapping = profiles.reviewed_relations(ROOT)
        self.assertEqual(set(row["component_relations"]), {
            contract.NEW_PLATFORM + "/contract.py", contract.NEW_PLATFORM + "/current.py"})
        for relation in (row, *(mapping["components"][name] for name in row["component_relations"])):
            with self.subTest(path=relation["current_driver"]):
                original = (ROOT / relation["retained_driver"]).read_bytes()
                actual = (ROOT / relation["current_driver"]).read_bytes()
                self.assertEqual(profiles.transform(original, relation), actual)
                inverse = actual.decode()
                for change in reversed(relation["edits"]):
                    self.assertEqual(inverse.count(change["new"]), change["occurrences"])
                    inverse = inverse.replace(change["new"], change["old"])
                self.assertEqual(inverse.encode(), original)

    def test_all_original_native_commands_and_deadlines_remain_exact(self):
        for current, old in ((DRIVER, OLD_DRIVER),
                             (contract.NEW_PLATFORM + "/current.py", previous.NEW_PLATFORM + "/current.py")):
            with self.subTest(path=current):
                self.assertEqual(stages(current), stages(old))
        self.assertEqual(stages(DRIVER), stages("scripts/ci/hia_release_unsigned_full_v4.py"))
        self.assertEqual(stages(contract.NEW_PLATFORM + "/current.py"),
                         stages("hia/platform/release_unsigned_current_graph_v4/current.py"))

    def test_old_domain_roster_is_preserved_and_current_files_are_added(self):
        self.assertTrue(set(previous.OWN_FILES) <= set(contract.OWN_FILES))
        self.assertTrue(set(contract.RETAINED_V6) <= set(contract.OWN_FILES))
        self.assertTrue(set(profiles.COMMON_SOURCES) <= set(contract.OWN_FILES))
        self.assertTrue({DRIVER, CONTROL, contract.NEW_PLATFORM + "/contract.py",
                         contract.NEW_PLATFORM + "/current.py"} <= set(contract.OWN_FILES))
        self.assertEqual(len(contract.OWN_FILES), len(set(contract.OWN_FILES)))

    def test_current_reports_have_distinct_namespaces(self):
        text = (ROOT / contract.NEW_PLATFORM / "current.py").read_text()
        self.assertIn("trnm.release-unsigned-actual-current-crate.v48-v64", text)
        self.assertIn("trnm.release-unsigned-actual-current-comparison.v48-v64", text)
        for version in (3, 4, 5, 6):
            self.assertNotIn("trnm.release-unsigned-actual-current-crate.v" + str(version) + '"', text)
        self.assertEqual(contract.SCHEMA, "trnm.release-unsigned-current-graph-domains.v48-v64")
        self.assertEqual(contract.INPUT_SCHEMA, profiles.INPUT_SCHEMA)
        self.assertEqual(contract.GRAPH_SCHEMA, profiles.GRAPH_SCHEMA)

    def test_actual_tracked_current_reader_and_complete_graph(self):
        head = git("rev-parse", "HEAD").decode().strip()
        reader = contract.current_input_reader(ROOT, head)
        graph, authority = contract.producer_graph(ROOT, head, reader)
        self.assertEqual(graph["schema"], contract.GRAPH_SCHEMA)
        self.assertEqual((graph["workspace_members"], graph["registry_packages"]), (30, 162))
        self.assertEqual(Path(authority.__file__).resolve(), ROOT / "scripts/ci/hia_current_cargo_graph_v48_v64.py")
        self.assertIs(graph["runtime_equivalence_claimed"], False)

    def test_public_v5_remains_genuine_historical_source(self):
        self.assertEqual(contract.PUBLIC_V5_HEAD, previous.PUBLIC_V5_HEAD)
        self.assertEqual(contract.RETAINED_PUBLIC_V5, previous.RETAINED_PUBLIC_V5)
        for name, expected in contract.RETAINED_PUBLIC_V5.items():
            original = name.replace(".github/workflow-history/exact-source-v1/", ".github/workflows/")
            with self.subTest(path=name):
                raw = git("show", contract.PUBLIC_V5_HEAD + ":" + original)
                self.assertEqual(identity(raw), expected)
                self.assertEqual((ROOT / name).read_bytes(), raw)

    def test_changed_retained_current_v6_source_is_refused(self):
        actual = contract.identity
        for name in contract.RETAINED_V6:
            def changed(path):
                return {"bytes": 0, "sha256": "0" * 64} if Path(path) == ROOT / name else actual(path)
            with self.subTest(path=name), patch.object(contract, "identity", side_effect=changed):
                with self.assertRaisesRegex(ValueError, "Unchanged retained Release source differs"):
                    contract.retained_sources(ROOT)

    def test_current_profile_closure_retains_original_sources(self):
        sources = profiles.source_files(PROFILE, ROOT)
        self.assertEqual(len(sources), len(set(sources)))
        self.assertTrue(set(profiles.previous.source_files(PROFILE, ROOT)) <= set(sources))
        self.assertTrue(set(profiles.COMMON_SOURCES) <= set(sources))
        self.assertTrue({DRIVER, CONTROL, contract.NEW_PLATFORM + "/contract.py",
                         contract.NEW_PLATFORM + "/current.py"} <= set(sources))

class CurrentReleaseMetadataControls(unittest.TestCase):
    def setUp(self):
        # Strict readback-boundary fixtures, never native execution receipts.
        self.digest = "a" * 64
        self.features = {"readback_fixture_only": []}
        self.graph = {"schema": contract.GRAPH_SCHEMA, "workspace_members": 30,
            "registry_packages": 162, "current_graph_summaries": {
                "workspace_default": {"sha256": self.digest, "local_resolved_features": self.features}}}
        self.observation = {"schema": "trnm.generation-current-default-metadata.v48-v64",
            "workspace_members": 30, "active_registry_packages": 157, "packages": 187,
            "local_targets": 481, "native_feature_default_enabled": False,
            "normalized_graph": {"sha256": self.digest}, "local_resolved_features": self.features}

    def test_exact_current_metadata_pair_is_accepted_as_data_only(self):
        actual = contract.validate_current_metadata_report(self.graph, self.observation)
        self.assertEqual(actual["input_schema"], contract.INPUT_SCHEMA)

    def test_even_consistent_historical_pairs_are_refused(self):
        for graph_schema, metadata_schema, count in (
            ("trnm.generation-settlement-producer-graph.v42", "trnm.generation-settlement-default-metadata.v42", 29),
            ("trnm.generation-payment-producer-graph.v41", "trnm.generation-payment-default-metadata.v41", 28),
            ("trnm.generation-current-producer-graph.v48-v63", "trnm.generation-current-default-metadata.v48-v63", 30)):
            with self.subTest(schema=graph_schema), self.assertRaises(ValueError):
                contract.validate_current_metadata_report({**self.graph, "schema": graph_schema, "workspace_members": count},
                    {**self.observation, "schema": metadata_schema, "workspace_members": count})

    def test_missing_coerced_or_wrong_counts_are_refused(self):
        for key, count in (("workspace_members", 30), ("active_registry_packages", 157),
                           ("packages", 187), ("local_targets", 481)):
            for value in (float(count), str(count), True, False, None, count - 1, count + 1):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    contract.validate_current_metadata_report(self.graph, {**self.observation, key: value})
            changed = dict(self.observation)
            del changed[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                contract.validate_current_metadata_report(self.graph, changed)
        for value in (True, 0, "false", None):
            with self.subTest(native_default=value), self.assertRaises(ValueError):
                contract.validate_current_metadata_report(self.graph,
                    {**self.observation, "native_feature_default_enabled": value})

    def test_graph_summary_or_feature_substitution_is_refused(self):
        for key, value in (("normalized_graph", {"sha256": "b" * 64}),
                           ("normalized_graph", {}), ("local_resolved_features", {}),
                           ("schema", "trnm.generation-settlement-default-metadata.v42")):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                contract.validate_current_metadata_report(self.graph, {**self.observation, key: value})

    def command_fixture(self, output):
        tool = Path(sys.executable).resolve(strict=True)
        metadata = {"fixture_only": True, "packages": [], "workspace_members": []}
        directory = output / "commands/complete-locked-metadata"
        directory.mkdir(parents=True)
        raw = json.dumps(metadata).encode()
        (directory / "stdout.raw").write_bytes(raw)
        (directory / "stderr.raw").write_bytes(b"")
        command = {"argv": [str(tool), "metadata", "--locked", "--offline", "--format-version=1",
                             "--manifest-path", str(ROOT / "trillionnium/Cargo.toml")],
            "cwd": str(ROOT / "trillionnium"), "exit_code": 0, "timed_out": False,
            "timeout_seconds": 60, "tool_before": contract.identity(tool),
            "tool_after": contract.identity(tool), "stdout": identity(raw), "stderr": identity(b"")}
        contract.save(directory / "command.json", command)
        return tool, metadata, directory, command

    def test_metadata_snapshot_binds_complete_original_raw_bytes(self):
        with tempfile.TemporaryDirectory(prefix="release-current-v64-readback-") as temporary:
            output = Path(temporary)
            tool, metadata, directory, command = self.command_fixture(output)
            self.assertEqual(set(contract.metadata_command_snapshot(ROOT, output, tool, metadata)),
                             {"command.json", "stdout.raw", "stderr.raw"})
            (directory / "stdout.raw").write_bytes(b"{}")
            with self.assertRaises(ValueError):
                contract.metadata_command_snapshot(ROOT, output, tool, metadata)

    def test_command_coercions_context_and_budget_changes_are_refused(self):
        with tempfile.TemporaryDirectory(prefix="release-current-v64-command-") as temporary:
            output = Path(temporary)
            tool, metadata, directory, command = self.command_fixture(output)
            for key, value in (("exit_code", 1), ("exit_code", False), ("exit_code", "0"),
                               ("timed_out", 0), ("timed_out", "false"), ("timeout_seconds", 600),
                               ("cwd", "/another/source"), ("stdout", identity(b"changed")),
                               ("tool_after", {"bytes": 0, "sha256": "0" * 64})):
                contract.save(directory / "command.json", {**command, key: value})
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    contract.metadata_command_snapshot(ROOT, output, tool, metadata)

if __name__ == "__main__":
    unittest.main()
