#!/usr/bin/env python3
"""Release V7 source/data controls; native qualification remains a separate run."""
from __future__ import annotations
import ast
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from hia.platform.release_unsigned_current_graph_v7 import contract


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def function_tree(source, name):
    return next(node for node in ast.parse(source).body
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name)


def stages(source):
    return [ast.dump(node, include_attributes=False) for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "stage"]


def metadata_fixture():
    """Self-consistent data only: these values never claim a real Cargo observation."""
    graph_pins = {key: identity(key.encode()) for key in sorted(contract.GRAPH_KEYS)}
    pin = identity(b"data-only-fixture")
    graph = {
        "schema": contract.GRAPH_SCHEMA, "source_root": "/fixture/current",
        "expected_head": "1" * 40, "source_tree": "2" * 40,
        "historical_commit": contract.BASELINE_COMMIT,
        "historical_tree": contract.BASELINE_TREE, "historical_root": "/fixture/c1",
        "authority": pin, "normalized_graph_archive": pin, "full_source_binding": pin,
        "reader_closure": {name: pin for name in
                           (contract.CURRENT_INPUTS, contract.CURRENT_BRIDGE, contract.CURRENT_GRAPH)},
        "default_normalized_graph": graph_pins["current_workspace_default"],
        "producer_lock": pin, "workspace_members": 30, "locked_registry_packages": 162,
        "resolved_registry_packages": 157, "native_execution_qualified": False,
        "whole_chain_native": False, "graph_keys": sorted(contract.GRAPH_KEYS),
        "normalized_graphs": graph_pins, "selected_consumers": {}, "authority_graph_count": 12,
        "metadata_capture_contract": {"metadata_commands": 12, "tool_version_commands": 2, "raw_streams": 28},
    }
    for key, (role, consumer, both) in contract.SELECTED_GRAPHS.items():
        wanted = "local:crates/" + consumer + "@0.1.0"
        graph["selected_consumers"][key] = {
            "role": role, "consumer": consumer, "normalized_graph": graph_pins[key],
            "resolve_root": wanted, "workspace_default_members": [wanted],
            "executor_features": ["hia-profile-native"] + (["hia-schedule-native"] if both else []),
        }
    observed = {
        "schema": contract.METADATA_SCHEMA, "expected_head": graph["expected_head"],
        "source_graph": identity(contract.canonical_value(graph)),
        "normalized_graph": graph["default_normalized_graph"],
        "workspace_members": 30, "resolved_registry_packages": 157, "locked_registry_packages": 162,
        "locked_archives": {"fixture-" + str(i) + "-1.0.0.crate": pin for i in range(162)},
        "metadata_value_verified": True, "raw_command_receipt_required": True,
        "registry_extracted_sources_verified": False, "native_execution_qualified": False,
    }
    return graph, observed


class ReleaseSourceControls(unittest.TestCase):
    def test_all_prior_release_sources_remain_byte_frozen(self):
        self.assertEqual(contract.retained_sources(ROOT), {
            **contract.RETAINED_V3, **contract.RETAINED_V4,
            **contract.RETAINED_PUBLIC_V5, **contract.RETAINED_V6})

    def test_complete_driver_and_current_files_follow_exact_bounded_edits(self):
        relation = json.loads((ROOT / contract.NEW_PLATFORM / "source-transition.json").read_bytes())
        self.assertEqual(relation["schema"], "trnm.release-unsigned-v7-source-transition.v1")
        self.assertEqual(relation["baseline_commit"], contract.BASELINE_COMMIT)
        self.assertEqual(relation["baseline_tree"], contract.BASELINE_TREE)
        self.assertEqual(set(relation["derived_files"]), {
            "scripts/ci/run_current_profile_v63_release_unsigned_current_v7.py",
            contract.NEW_PLATFORM + "/current.py"})
        for target, row in relation["derived_files"].items():
            raw = (ROOT / row["source"]).read_bytes()
            self.assertEqual(identity(raw), row["source_identity"])
            value = raw.decode()
            for edit in row["edits"]:
                self.assertIs(type(edit["count"]), int)
                self.assertGreater(edit["count"], 0)
                self.assertEqual(value.count(edit["old"]), edit["count"])
                value = value.replace(edit["old"], edit["new"])
            self.assertEqual(value.encode(), (ROOT / target).read_bytes())

    def test_every_native_and_current_stage_and_deadline_is_unchanged(self):
        for old, new in (
            ("scripts/ci/run_current_profile_v42_release_unsigned_current_v6.py",
             "scripts/ci/run_current_profile_v63_release_unsigned_current_v7.py"),
            ("hia/platform/release_unsigned_current_graph_v6/current.py",
             contract.NEW_PLATFORM + "/current.py")):
            self.assertEqual(stages((ROOT / old).read_bytes()), stages((ROOT / new).read_bytes()))

    def test_raw_metadata_command_reader_and_legacy_helper_are_unchanged(self):
        old = (ROOT / "hia/platform/release_unsigned_current_graph_v6/contract.py").read_text()
        new = (ROOT / contract.NEW_PLATFORM / "contract.py").read_text()
        for name in ("legacy", "metadata_command_snapshot"):
            self.assertEqual(ast.dump(function_tree(old, name), include_attributes=False),
                             ast.dump(function_tree(new, name), include_attributes=False))

    def test_full_registry_reader_preserves_its_original_checks(self):
        old = (ROOT / "hia/platform/release_unsigned_current_graph_v6/contract.py").read_text()
        new = (ROOT / contract.NEW_PLATFORM / "contract.py").read_text()
        node = function_tree(old, "registry_snapshot")
        fragment = ast.get_source_segment(old, node)
        fragment = fragment.replace(
            "registry_snapshot(root, metadata, directory, env, graph, authority)",
            "registry_snapshot(root, metadata, directory, env, graph)")
        fragment = fragment.replace(
            "validate_current_metadata(root, graph, metadata, env, authority)",
            "validate_current_metadata(root, graph, metadata, env)")
        fragment = fragment.replace("trnm.release-unsigned-current-registry.v6",
                                    "trnm.release-unsigned-current-registry.v7")
        self.assertEqual(ast.dump(ast.parse(fragment).body[0], include_attributes=False),
                         ast.dump(function_tree(new, "registry_snapshot"), include_attributes=False))

    def test_new_namespace_does_not_label_historical_native_passes(self):
        current = (ROOT / contract.NEW_PLATFORM / "current.py").read_text()
        self.assertIn("trnm.release-unsigned-actual-current-crate.v7", current)
        self.assertIn("trnm.release-unsigned-actual-current-comparison.v7", current)
        for version in (3, 4, 5, 6):
            self.assertNotIn("trnm.release-unsigned-actual-current-crate.v" + str(version), current)
        self.assertEqual(contract.SCHEMA, "trnm.release-unsigned-current-graph-domains.v7")
        self.assertEqual(contract.INPUT_SCHEMA, "trnm.hia-public-exact-ci-inputs.v9")


class ReleaseCommittedGraphControls(unittest.TestCase):
    def test_actual_current_graph_has_the_genuine_independent_c1_baseline(self):
        baseline = Path(os.environ[contract.BASELINE_ENV]).resolve(strict=True)
        head = subprocess.check_output(["git", "--no-replace-objects", "rev-parse", "HEAD"],
                                       cwd=ROOT).decode().strip()
        graph = contract.producer_graph(ROOT, head, baseline)
        self.assertEqual(graph["schema"], contract.GRAPH_SCHEMA)
        self.assertEqual(graph["historical_commit"], contract.BASELINE_COMMIT)
        self.assertEqual(graph["historical_tree"], contract.BASELINE_TREE)
        self.assertEqual(graph["historical_root"], str(baseline))
        self.assertEqual(graph["source_root"], str(ROOT))
        self.assertEqual(graph["expected_head"], head)
        self.assertEqual(graph["graph_keys"], sorted(contract.GRAPH_KEYS))
        self.assertIs(graph["native_execution_qualified"], False)
        self.assertEqual(contract.revalidate_current_graph(ROOT, head, graph, baseline), graph)


class ReleaseMetadataControls(unittest.TestCase):
    def setUp(self):
        self.graph, self.observed = metadata_fixture()

    def test_new_exact_pair_is_accepted_as_data_only(self):
        profile = contract.validate_current_metadata_report(self.graph, self.observed)
        self.assertEqual(profile["input_schema"], contract.INPUT_SCHEMA)
        self.assertIs(profile["data_only_readback"], True)

    def test_old_graph_or_metadata_namespace_is_refused(self):
        for old in ("trnm.generation-settlement-producer-graph.v42",
                    "trnm.current-native-input-source-graph.v62"):
            graph = {**self.graph, "schema": old}
            observed = {**self.observed, "source_graph": identity(contract.canonical_value(graph))}
            with self.subTest(old=old), self.assertRaises(ValueError):
                contract.validate_current_metadata_report(graph, observed)
        for old in ("trnm.generation-settlement-default-metadata.v42",
                    "trnm.current-native-input-default-metadata.v62"):
            with self.subTest(old=old), self.assertRaises(ValueError):
                contract.validate_current_metadata_report(self.graph, {**self.observed, "schema": old})

    def test_false_or_coerced_baseline_is_refused(self):
        for key, values in (("historical_commit", ("0" * 40, None, True)),
                            ("historical_tree", ("0" * 40, None)),
                            ("historical_root", (self.graph["source_root"], "/fixture/current/nested", "relative"))):
            for value in values:
                graph = {**self.graph, key: value}
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    contract.validate_graph_descriptor(graph)

    def test_missing_extra_and_coerced_graph_rosters_are_refused(self):
        for key in self.graph:
            graph = copy.deepcopy(self.graph)
            del graph[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                contract.validate_graph_descriptor(graph)
        with self.assertRaises(ValueError):
            contract.validate_graph_descriptor({**self.graph, "unexpected": False})
        for key, expected in (("workspace_members", 30), ("locked_registry_packages", 162),
                              ("resolved_registry_packages", 157), ("authority_graph_count", 12)):
            for value in (expected + 1, float(expected), str(expected), True):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    contract.validate_graph_descriptor({**self.graph, key: value})

    def test_complete_twelve_graph_roles_and_selected_features_are_required(self):
        for key in self.graph["normalized_graphs"]:
            changed = copy.deepcopy(self.graph)
            del changed["normalized_graphs"][key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                contract.validate_graph_descriptor(changed)
        for key in self.graph["selected_consumers"]:
            for field, value in (("consumer", "another"), ("executor_features", []),
                                 ("resolve_root", "another"), ("workspace_default_members", []),
                                 ("normalized_graph", identity(b"changed"))):
                changed = copy.deepcopy(self.graph)
                changed["selected_consumers"][key][field] = value
                with self.subTest(key=key, field=field), self.assertRaises(ValueError):
                    contract.validate_graph_descriptor(changed)

    def test_authority_capture_scope_and_execution_flags_are_exact(self):
        for key in ("native_execution_qualified", "whole_chain_native"):
            for value in (True, 0, "false", None):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    contract.validate_graph_descriptor({**self.graph, key: value})
        for key in self.graph["metadata_capture_contract"]:
            changed = copy.deepcopy(self.graph)
            changed["metadata_capture_contract"][key] = True
            with self.subTest(key=key), self.assertRaises(ValueError):
                contract.validate_graph_descriptor(changed)

    def test_graph_metadata_identities_are_bound(self):
        for key, value in (("source_graph", identity(b"other")),
                           ("normalized_graph", identity(b"other")),
                           ("expected_head", "0" * 40)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                contract.validate_current_metadata_report(self.graph, {**self.observed, key: value})

    def test_missing_extra_coerced_metadata_and_scope_flags_are_refused(self):
        for key in self.observed:
            observed = copy.deepcopy(self.observed)
            del observed[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                contract.validate_current_metadata_report(self.graph, observed)
        with self.assertRaises(ValueError):
            contract.validate_current_metadata_report(self.graph, {**self.observed, "unexpected": True})
        for key in ("workspace_members", "resolved_registry_packages", "locked_registry_packages"):
            for value in (True, float(self.observed[key]), str(self.observed[key])):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    contract.validate_current_metadata_report(self.graph, {**self.observed, key: value})
        for key in ("metadata_value_verified", "raw_command_receipt_required",
                    "registry_extracted_sources_verified", "native_execution_qualified"):
            for value in (not self.observed[key], int(self.observed[key]), "false", None):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    contract.validate_current_metadata_report(self.graph, {**self.observed, key: value})

    def test_locked_archive_roster_pin_shape_and_paths_are_refused_when_changed(self):
        for bad in (True, 1.0, "1", -1):
            observed = copy.deepcopy(self.observed)
            name = next(iter(observed["locked_archives"]))
            observed["locked_archives"][name] = {"bytes": bad, "sha256": "0" * 64}
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                contract.validate_current_metadata_report(self.graph, observed)
        observed = copy.deepcopy(self.observed)
        name = next(iter(observed["locked_archives"]))
        observed["locked_archives"]["../foreign.crate"] = observed["locked_archives"].pop(name)
        with self.assertRaises(ValueError):
            contract.validate_current_metadata_report(self.graph, observed)
        observed = copy.deepcopy(self.observed)
        observed["locked_archives"].pop(name)
        with self.assertRaises(ValueError):
            contract.validate_current_metadata_report(self.graph, observed)

    def test_metadata_readback_binds_actual_command_and_raw_bytes(self):
        tool = Path(sys.executable).resolve(strict=True)
        metadata = {"fixture_only": True, "packages": [], "workspace_members": []}
        raw = json.dumps(metadata).encode()
        with tempfile.TemporaryDirectory(prefix="release-v5-source-control-") as temporary:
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
            for key, value in (("exit_code", 1), ("exit_code", False), ("exit_code", "0"),
                               ("timed_out", 0), ("timed_out", "false"), ("cwd", "/another/source"),
                               ("stdout", identity(b"changed raw metadata"))):
                contract.save(directory / "command.json", {**command, key: value})
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    contract.metadata_command_snapshot(ROOT, output, tool, metadata)


if __name__ == "__main__":
    unittest.main()
