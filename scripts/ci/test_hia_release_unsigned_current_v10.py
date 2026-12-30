#!/usr/bin/env python3
"""Release V10 source/data controls; native qualification remains a separate run."""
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
from hia.platform.release_unsigned_current_graph_v10 import contract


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
        "main_source_epoch": pin, "current_product_inputs": pin,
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

    graph["historical_roots"] = {role: "/fixture/" + role for role in contract.ROOT_ENVS}
    graph["historical_root"] = graph["historical_roots"]["baseline"]
    graph["phase2_commit"], graph["phase2_tree"] = contract.PHASE2_COMMIT, contract.PHASE2_TREE
    graph["historical_domains"] = {
        role: {"head": spec["head"], "tree": spec["tree"],
               "artifacts": {name: {"bytes": value[0], "sha256": value[1], "git_blob": "3" * 40}
                             for name, value in spec["artifacts"].items()},
               "source_maps": pin, "normalized_payload": pin}
        for role, spec in contract.HISTORICAL_DOMAINS.items()}

    observed = {
        "schema": contract.METADATA_SCHEMA, "expected_head": graph["expected_head"],
        "source_graph": identity(contract.canonical_value(graph)),
        "historical_domains": identity(contract.canonical_value(graph["historical_domains"])),
        "main_source_epoch": graph["main_source_epoch"], "current_product_inputs": graph["current_product_inputs"],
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
            **contract.RETAINED_PUBLIC_V5, **contract.RETAINED_V6, **contract.RETAINED_V7, **contract.RETAINED_V8, **contract.RETAINED_V9})

    def test_complete_driver_and_current_files_follow_exact_bounded_edits(self):
        relation = json.loads((ROOT / contract.NEW_PLATFORM / "source-transition.json").read_bytes())
        self.assertEqual(relation["schema"], "trnm.release-unsigned-v10-source-transition.v1")
        self.assertEqual(relation["baseline_commit"], contract.BASELINE_COMMIT)
        self.assertEqual(relation["baseline_tree"], contract.BASELINE_TREE)
        self.assertEqual(set(relation["derived_files"]), {
            "scripts/ci/run_current_profile_v66_release_unsigned_current_v10.py",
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
            ("scripts/ci/run_current_profile_v64_release_unsigned_current_v8.py",
             "scripts/ci/run_current_profile_v66_release_unsigned_current_v10.py"),
            ("hia/platform/release_unsigned_current_graph_v8/current.py",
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
                                    "trnm.release-unsigned-current-registry.v10")
        self.assertEqual(ast.dump(ast.parse(fragment).body[0], include_attributes=False),
                         ast.dump(function_tree(new, "registry_snapshot"), include_attributes=False))

    def test_new_namespace_does_not_label_historical_native_passes(self):
        current = (ROOT / contract.NEW_PLATFORM / "current.py").read_text()
        self.assertIn("trnm.release-unsigned-actual-current-crate.v10", current)
        self.assertIn("trnm.release-unsigned-actual-current-comparison.v10", current)
        for version in (3, 4, 5, 6, 7, 8):
            self.assertNotIn("trnm.release-unsigned-actual-current-crate.v" + str(version), current)
        self.assertEqual(contract.SCHEMA, "trnm.release-unsigned-current-graph-domains.v10")
        self.assertEqual(contract.INPUT_SCHEMA, "trnm.hia-public-exact-ci-inputs.v12")


class ReleaseCommittedGraphControls(unittest.TestCase):
    def test_actual_current_graph_has_the_genuine_independent_c1_baseline(self):
        baseline = Path(os.environ[contract.BASELINE_ENV]).resolve(strict=True)
        head = subprocess.check_output(["git", "--no-replace-objects", "rev-parse", "HEAD"],
                                       cwd=ROOT).decode().strip()
        source_parent = Path(os.environ[contract.SOURCE_PARENT_ENV]).resolve(strict=True)
        incoming = Path(os.environ[contract.INCOMING_ENV]).resolve(strict=True)
        publication_parent = Path(os.environ["TRNM_HIA_CURRENT_GRAPH_PUBLICATION_PARENT_ROOT"]).resolve(strict=True)
        subreaper = Path(os.environ["TRNM_HIA_CURRENT_GRAPH_SUBREAPER_ROOT"]).resolve(strict=True)
        bounded = Path(os.environ["TRNM_HIA_CURRENT_GRAPH_BOUNDED_ROOT"]).resolve(strict=True)
        arm_child = Path(os.environ["TRNM_HIA_CURRENT_GRAPH_ARM_CHILD_ROOT"]).resolve(strict=True)
        subreaper_parent = Path(os.environ["TRNM_HIA_CURRENT_GRAPH_SUBREAPER_PARENT_ROOT"]).resolve(strict=True)
        node_parent = Path(os.environ["TRNM_HIA_CURRENT_GRAPH_NODE_PARENT_ROOT"]).resolve(strict=True)
        phase2 = Path(os.environ["TRNM_HIA_CURRENT_GRAPH_PHASE2_ROOT"]).resolve(strict=True)
        predecessor = Path(os.environ["TRNM_HIA_CURRENT_GRAPH_PREDECESSOR_ROOT"]).resolve(strict=True)
        graph = contract.producer_graph(ROOT, head, baseline, source_parent, incoming, publication_parent, subreaper, bounded, arm_child, subreaper_parent, node_parent, phase2, predecessor)
        self.assertEqual(graph["schema"], contract.GRAPH_SCHEMA)
        self.assertEqual(graph["historical_commit"], contract.BASELINE_COMMIT)
        self.assertEqual(graph["historical_tree"], contract.BASELINE_TREE)
        self.assertEqual(graph["historical_root"], str(baseline))
        self.assertEqual(graph["historical_roots"], dict(zip(contract.ROOT_ENVS, map(str, (baseline, source_parent, incoming, publication_parent, subreaper, bounded, arm_child, subreaper_parent, node_parent, phase2, predecessor)))))
        self.assertEqual(graph["source_root"], str(ROOT))
        self.assertEqual(graph["expected_head"], head)
        self.assertEqual(graph["graph_keys"], sorted(contract.GRAPH_KEYS))
        self.assertIs(graph["native_execution_qualified"], False)
        self.assertEqual(contract.revalidate_current_graph(ROOT, head, graph, baseline, source_parent, incoming, publication_parent, subreaper, bounded, arm_child, subreaper_parent, node_parent, phase2, predecessor), graph)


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



class ReleaseHistoricalDomainControls(unittest.TestCase):
    def setUp(self):
        self.graph, self.observed = metadata_fixture()

    def test_previous_v63_descriptor_and_receipt_are_refused(self):
        graph = {**self.graph, "schema": "trnm.current-native-input-source-graph.v63"}
        with self.assertRaises(ValueError):
            contract.validate_graph_descriptor(graph)
        with self.assertRaises(ValueError):
            contract.validate_current_metadata_report(self.graph, {
                **self.observed, "schema": "trnm.current-native-input-default-metadata.v63"})

    def test_all_four_roots_are_exact_and_independent(self):
        for role in contract.ROOT_ENVS:
            for value in (None, False, 1, "relative", "/fixture/../other",
                          self.graph["source_root"], self.graph["source_root"] + "/nested"):
                changed = copy.deepcopy(self.graph)
                changed["historical_roots"][role] = value
                with self.subTest(role=role, value=value), self.assertRaises(ValueError):
                    contract.validate_graph_descriptor(changed)
            for other in contract.ROOT_ENVS:
                if role == other:
                    continue
                changed = copy.deepcopy(self.graph)
                changed["historical_roots"][role] = changed["historical_roots"][other]
                with self.subTest(role=role, other=other), self.assertRaises(ValueError):
                    contract.validate_graph_descriptor(changed)
            changed = copy.deepcopy(self.graph)
            del changed["historical_roots"][role]
            with self.subTest(missing=role), self.assertRaises(ValueError):
                contract.validate_graph_descriptor(changed)
        changed = copy.deepcopy(self.graph)
        changed["historical_roots"]["extra"] = "/fixture/extra"
        with self.assertRaises(ValueError):
            contract.validate_graph_descriptor(changed)

    def test_three_graph_domains_and_every_field_are_required(self):
        for role in contract.HISTORICAL_DOMAINS:
            changed = copy.deepcopy(self.graph)
            del changed["historical_domains"][role]
            with self.subTest(missing=role), self.assertRaises(ValueError):
                contract.validate_graph_descriptor(changed)
            for field in self.graph["historical_domains"][role]:
                changed = copy.deepcopy(self.graph)
                del changed["historical_domains"][role][field]
                with self.subTest(role=role, field=field), self.assertRaises(ValueError):
                    contract.validate_graph_descriptor(changed)
            changed = copy.deepcopy(self.graph)
            changed["historical_domains"][role]["extra"] = False
            with self.assertRaises(ValueError):
                contract.validate_graph_descriptor(changed)
        changed = copy.deepcopy(self.graph)
        changed["historical_domains"]["phase2"] = {}
        with self.assertRaises(ValueError):
            contract.validate_graph_descriptor(changed)

    def test_frozen_four_commit_and_tree_identities_are_exact(self):
        for role in contract.HISTORICAL_DOMAINS:
            for key in ("head", "tree"):
                for value in ("0" * 40, None, True):
                    changed = copy.deepcopy(self.graph)
                    changed["historical_domains"][role][key] = value
                    with self.subTest(role=role, key=key, value=value), self.assertRaises(ValueError):
                        contract.validate_graph_descriptor(changed)
        for key in ("phase2_commit", "phase2_tree"):
            for value in ("0" * 40, None, True):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    contract.validate_graph_descriptor({**self.graph, key: value})

    def test_historical_artifact_roster_and_git_pin_are_complete(self):
        for role, spec in contract.HISTORICAL_DOMAINS.items():
            for name in spec["artifacts"]:
                changed = copy.deepcopy(self.graph)
                del changed["historical_domains"][role]["artifacts"][name]
                with self.subTest(role=role, missing=name), self.assertRaises(ValueError):
                    contract.validate_graph_descriptor(changed)
                for field, value in (("bytes", True), ("bytes", -1), ("bytes", 1.0),
                                     ("sha256", "0" * 64), ("git_blob", None),
                                     ("git_blob", "G" * 40), ("git_blob", "0" * 39)):
                    changed = copy.deepcopy(self.graph)
                    changed["historical_domains"][role]["artifacts"][name][field] = value
                    with self.subTest(role=role, name=name, field=field), self.assertRaises(ValueError):
                        contract.validate_graph_descriptor(changed)
                changed = copy.deepcopy(self.graph)
                changed["historical_domains"][role]["artifacts"][name]["extra"] = 0
                with self.assertRaises(ValueError):
                    contract.validate_graph_descriptor(changed)
            changed = copy.deepcopy(self.graph)
            changed["historical_domains"][role]["artifacts"]["foreign.py"] = {}
            with self.assertRaises(ValueError):
                contract.validate_graph_descriptor(changed)

    def test_historical_complete_map_and_payload_identities_are_typed(self):
        for role in contract.HISTORICAL_DOMAINS:
            for name in ("source_maps", "normalized_payload"):
                for value in ({}, {"bytes": True, "sha256": "0" * 64},
                              {"bytes": 1, "sha256": "G" * 64},
                              {"bytes": 1, "sha256": "0" * 64, "extra": False}):
                    changed = copy.deepcopy(self.graph)
                    changed["historical_domains"][role][name] = value
                    with self.subTest(role=role, name=name, value=value), self.assertRaises(ValueError):
                        contract.validate_graph_descriptor(changed)

    def test_metadata_binds_all_historical_records_and_canonical_order(self):
        changed = copy.deepcopy(self.graph)
        changed["historical_domains"] = dict(reversed(list(changed["historical_domains"].items())))
        self.assertEqual(contract.validate_current_metadata_report(changed, self.observed),
                         contract.validate_current_metadata_report(self.graph, self.observed))
        for value in (None, {}, identity(b"another complete historical map"),
                      {"bytes": True, "sha256": "0" * 64}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                contract.validate_current_metadata_report(
                    self.graph, {**self.observed, "historical_domains": value})

    def test_entire_qualifier_is_inside_committed_fresh_import_scope(self):
        raw = (ROOT / "scripts/ci/run_current_profile_v66_release_unsigned_current_v10.py").read_text()
        module = ast.parse(raw)
        for node in module.body:
            if isinstance(node, ast.ImportFrom):
                self.assertFalse((node.module or "").startswith(("hia.", "scripts.ci.")))
        outer = function_tree(raw, "qualify")
        scopes = [node for node in ast.walk(outer) if isinstance(node, ast.With)
                  and any(isinstance(item.context_expr, ast.Call)
                          and isinstance(item.context_expr.func, ast.Attribute)
                          and item.context_expr.func.attr == "verified_imports" for item in node.items)]
        self.assertEqual(len(scopes), 1)
        calls = [node for node in ast.walk(scopes[0]) if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Name) and node.func.id == "_qualify"]
        self.assertEqual(len(calls), 1)
        self.assertIn('_committed_module("hia_current_graph_compat_v66")', raw)
        self.assertIn("graph_compat.load_reader(ROOT, args.expected_head)", raw)
        self.assertIn('result["verified_import_interval"] = True', raw)



class ReleaseWorkflowEnvironmentControls(unittest.TestCase):
    """Execute only environment lookups from the actual Graph tests, never their suites."""
    ALIASES = {'baseline': 'HIA_V66_BASELINE_ROOT', 'source_parent': 'HIA_V66_SOURCE_PARENT_ROOT', 'incoming': 'HIA_V66_INCOMING_ROOT', 'publication_parent': 'HIA_V66_PUBLICATION_PARENT_ROOT', 'subreaper': 'HIA_V66_SUBREAPER_ROOT', 'T': 'HIA_V66_BOUNDED_ROOT', 'S': 'HIA_V66_ARM_CHILD_ROOT', 'D': 'HIA_V66_SUBREAPER_PARENT_ROOT', 'N': 'HIA_V66_NODE_PARENT_ROOT', 'phase2': 'HIA_V66_PHASE2_ROOT', 'predecessor': 'HIA_V66_PREDECESSOR_ROOT'}

    def workflow_program(self):
        lines = (ROOT / ".github/workflows/hia-release-unsigned-current-graph-v10.yml").read_text().splitlines()
        label = next(i for i, line in enumerate(lines)
                     if line.strip() == "- name: Run genuine source controls and committed V66 graph controls")
        begin = next(i for i in range(label + 1, len(lines))
                     if lines[i].strip() == "python3 -B - <<'PY'")
        end = next(i for i in range(begin + 1, len(lines)) if lines[i].strip() == "PY")
        self.assertTrue(all(not line or line.startswith("          ") for line in lines[begin + 1:end]))
        return ast.parse("\n".join(line[10:] for line in lines[begin + 1:end]) + "\n")

    def alias_fragment(self):
        tree = self.workflow_program()
        wanted = set(self.ALIASES.values()) | {"HIA_V66_CARGO_HOME"}
        assignments = []
        found = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Assign) or len(node.targets) != 1:
                continue
            target = node.targets[0]
            if (isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name)
                    and target.value.id == "environment" and isinstance(target.slice, ast.Constant)
                    and target.slice.value in wanted):
                assignments.append(node)
                found.append(target.slice.value)
        self.assertEqual(set(found), wanted)
        self.assertEqual(len(found), len(wanted))
        return ast.fix_missing_locations(ast.Module(body=sorted(assignments, key=lambda n: n.lineno), type_ignores=[]))

    def actual_lookup_program(self):
        domains_path = ROOT / "scripts/ci/test_hia_genuine_graph_domains_v66.py"
        domains_tree = ast.parse(domains_path.read_text())
        roots = next(node for node in domains_tree.body
                     if isinstance(node, ast.Assign) and any(
                         isinstance(target, ast.Name) and target.id == "ALL_ROOTS" for target in node.targets))
        main_roots = next(node for node in domains_tree.body
                          if isinstance(node, ast.Assign) and any(
                              isinstance(target, ast.Name) and target.id == "MAIN_ROOTS" for target in node.targets))
        self.assertIn("HIA_V66_PREDECESSOR_ROOT", ast.unparse(main_roots))
        graph_tree = ast.parse((ROOT / "scripts/ci/test_hia_exact_ci_graph_v66.py").read_text())
        owner = next(node for node in graph_tree.body
                     if isinstance(node, ast.ClassDef) and node.name == "ActualOfficialArchives")
        archive_calls = [node for node in ast.walk(owner) if isinstance(node, ast.Call)
                         and isinstance(node.func, ast.Attribute) and node.func.attr == "_archives"]
        self.assertEqual(len(archive_calls), 1)
        self.assertEqual(len(archive_calls[0].args), 2)
        cargo = archive_calls[0].args[1]
        self.assertIn("HIA_V66_CARGO_HOME", ast.unparse(cargo))
        prefix = ast.parse("import json,os,pathlib\nP=pathlib.Path\n")
        output = ast.parse("print(json.dumps({'roots':{k:str(v) for k,v in MAIN_ROOTS.items()},'cargo_home':str(CARGO_HOME)},sort_keys=True))\n")
        tree = ast.Module(body=[
            *prefix.body, copy.deepcopy(roots), copy.deepcopy(main_roots),
            ast.Assign(targets=[ast.Name(id="CARGO_HOME", ctx=ast.Store())], value=copy.deepcopy(cargo)),
            *output.body], type_ignores=[])
        return ast.unparse(ast.fix_missing_locations(tree))

    def prepared_environment(self, temporary):
        directory = Path(temporary).resolve(strict=True)
        roots = {}
        for role in self.ALIASES:
            roots[role] = directory / role
            roots[role].mkdir()
        cargo = directory / "prepared-cargo-home"
        cargo.mkdir()
        environment = {"CARGO_HOME": str(cargo), "PATH": os.environ.get("PATH", "/usr/bin:/bin")}
        environment.update({name: str(directory / "stale-alias")
                            for name in (*self.ALIASES.values(), "HIA_V66_CARGO_HOME")})
        namespace = {"environment": environment, "roots": roots}
        exec(compile(self.alias_fragment(), "<actual-workflow-environment>", "exec"), namespace)
        return roots, cargo, environment

    def test_actual_graph_lookups_receive_all_five_prepared_aliases(self):
        with tempfile.TemporaryDirectory(prefix="release-v10-real-env-") as temporary:
            roots, cargo, environment = self.prepared_environment(temporary)
            result = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", self.actual_lookup_program()],
                                    cwd=temporary, env=environment, capture_output=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr.decode())
            self.assertEqual(json.loads(result.stdout), {
                "roots": {role: str(path) for role, path in roots.items()},
                "cargo_home": str(cargo)})
            self.assertEqual(environment["HIA_V66_CARGO_HOME"], environment["CARGO_HOME"])

    def test_each_missing_alias_is_refused_by_the_original_graph_lookup(self):
        with tempfile.TemporaryDirectory(prefix="release-v10-missing-env-") as temporary:
            _, _, environment = self.prepared_environment(temporary)
            program = self.actual_lookup_program()
            for name in (*self.ALIASES.values(), "HIA_V66_CARGO_HOME"):
                candidate = dict(environment)
                del candidate[name]
                result = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", program],
                                        cwd=temporary, env=candidate, capture_output=True, timeout=30)
                with self.subTest(missing=name):
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(("KeyError: " + repr(name)).encode(), result.stderr)

    def test_five_aliases_precede_and_reach_every_current_control_command(self):
        tree = self.workflow_program()
        commands = next(node for node in ast.walk(tree)
                        if isinstance(node, ast.Assign) and any(
                            isinstance(target, ast.Name) and target.id == "commands" for target in node.targets))
        self.assertIsInstance(commands.value, ast.List)
        rows = {}
        for row in commands.value.elts:
            self.assertIsInstance(row, ast.Tuple)
            self.assertEqual(len(row.elts), 4)
            rows[ast.literal_eval(row.elts[0])] = row
        self.assertEqual(set(rows), {"original-v4", "canonical-python", "v66-complete-graph",
                                    "v66-sixty-three", "v42-four-identities", "release-v10"})
        for label, row in rows.items():
            self.assertEqual(ast.dump(row.elts[3], include_attributes=False),
                             ast.dump(ast.Name(id="original_environment" if label == "original-v4"
                                               else "environment", ctx=ast.Load()), include_attributes=False))
        aliases = self.alias_fragment()
        self.assertLess(max(node.lineno for node in aliases.body), commands.lineno)
        children = [node.value.value for node in ast.walk(tree)
                    if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
                    and isinstance(node.value.value, str)
                    and any(isinstance(target, ast.Name) and target.id == "child" for target in node.targets)]
        self.assertEqual(len(children), 1)
        child = ast.parse(children[0])
        self.assertIn('inputs.verified_imports(ROOT,head)', children[0])
        for name in ("test_hia_genuine_graph_domains_v66", "test_hia_exact_ci_graph_v66",
                     "test_hia_exact_ci_inputs_v66"):
            self.assertIn(name, children[0])
        self.assertTrue(any(isinstance(node, ast.With) for node in ast.walk(child)))



class ReleaseCombinedGraphControls(unittest.TestCase):
    def test_combined_epoch_and_product_pins_are_exact_and_receipt_bound(self):
        graph, observed = metadata_fixture()
        self.assertEqual(len(graph), 29)
        self.assertEqual(len(observed), 15)
        for key in ("main_source_epoch", "current_product_inputs"):
            for value in (None, {}, {"bytes": True, "sha256": "0" * 64},
                          {"bytes": 1.0, "sha256": "0" * 64},
                          {"bytes": -1, "sha256": "0" * 64},
                          {"bytes": 1, "sha256": "G" * 64},
                          {"bytes": 1, "sha256": "0" * 64, "extra": False}):
                changed = copy.deepcopy(graph)
                changed[key] = value
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    contract.validate_graph_descriptor(changed)
            with self.subTest(mismatch=key), self.assertRaises(ValueError):
                contract.validate_current_metadata_report(
                    graph, {**observed, key: identity(b"another real source domain")})
            changed = copy.deepcopy(graph)
            changed[key] = identity(b"another complete current source")
            receipt = {**observed, "source_graph": identity(contract.canonical_value(changed))}
            with self.subTest(rebound_graph=key), self.assertRaises(ValueError):
                contract.validate_current_metadata_report(changed, receipt)

    def test_old_v64_pair_cannot_be_relabelled_as_combined(self):
        graph, observed = metadata_fixture()
        with self.assertRaises(ValueError):
            contract.validate_graph_descriptor({**graph, "schema": "trnm.current-native-input-source-graph.v64"})
        with self.assertRaises(ValueError):
            contract.validate_current_metadata_report(
                graph, {**observed, "schema": "trnm.current-native-input-default-metadata.v64"})
        old_shape = {key: value for key, value in graph.items()
                     if key not in ("main_source_epoch", "current_product_inputs")}
        with self.assertRaises(ValueError):
            contract.validate_graph_descriptor(old_shape)
        self.assertIs(contract.validate_current_metadata_report(graph, observed)["data_only_readback"], True)

    def test_ten_root_interface_and_frozen_N_artifacts_match_actual_reader(self):
        def assignment(path, name):
            tree = ast.parse(path.read_bytes())
            node = next(node for node in tree.body if isinstance(node, ast.Assign)
                        and any(isinstance(target, ast.Name) and target.id == name
                                for target in node.targets))
            return ast.literal_eval(node.value)
        parameters = assignment(ROOT / contract.CURRENT_INPUTS, "ROOT_PARAMETERS")
        history = ROOT / "scripts/ci/hia_genuine_graph_domains_v66.py"
        self.assertEqual(contract.ROOT_PARAMETERS, parameters)
        self.assertEqual(contract.HISTORICAL_COMMITS, {**assignment(history, "ROOT_SPECS"),
                         "predecessor": assignment(history, "PREDECESSOR")})
        actual = assignment(history, "NODE_PARENT")
        expected = contract.HISTORICAL_DOMAINS["node_parent"]
        for key in ("head", "tree", "artifacts"):
            self.assertEqual(expected[key], actual[key])
        self.assertEqual(len(parameters), 11)
        self.assertEqual(set(contract.HISTORICAL_DOMAINS),
                         {"baseline", "source_parent", "incoming", "node_parent"})

    def test_prepared_roots_bind_parameter_names_and_exact_environment(self):
        paths = {role: Path("/fixture/" + role) for role in contract.ROOT_ENVS}
        prepared = {"graph_" + argument: str(paths[role])
                    for role, argument, variable in contract.ROOT_PARAMETERS}
        environment = {variable: str(paths[role])
                       for role, argument, variable in contract.ROOT_PARAMETERS}
        self.assertTrue(contract.prepared_history_matches(prepared, environment, paths))
        for role, argument, variable in contract.ROOT_PARAMETERS:
            for key in ("prepared", "environment"):
                left, right = dict(prepared), dict(environment)
                if key == "prepared":
                    del left["graph_" + argument]
                else:
                    del right[variable]
                with self.subTest(missing=role, field=key):
                    self.assertFalse(contract.prepared_history_matches(left, right, paths))
            for value in (True, str(paths[role]) + "/.", "/fixture/another"):
                with self.subTest(role=role, value=value):
                    self.assertFalse(contract.prepared_history_matches(
                        {**prepared, "graph_" + argument: value}, environment, paths))
                    self.assertFalse(contract.prepared_history_matches(
                        prepared, {**environment, variable: value}, paths))
        self.assertNotIn("graph_T_root", prepared)
        self.assertIn("graph_bounded_root", prepared)
        self.assertFalse(contract.prepared_history_matches(
            prepared, environment, {**paths, "foreign": Path("/fixture/foreign")}))

    def test_all_ten_driver_arguments_are_required_and_forwarded_in_order(self):
        text = (ROOT / "scripts/ci/run_current_profile_v66_release_unsigned_current_v10.py").read_text()
        tree = ast.parse(text)
        main = function_tree(text, "main")
        options = {node.args[0].value: node for node in ast.walk(main)
                   if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                   and node.func.attr == "add_argument" and node.args
                   and isinstance(node.args[0], ast.Constant)}
        for role, argument, variable in contract.ROOT_PARAMETERS:
            option = "--" + argument.replace("_", "-")
            self.assertIn(option, options)
            self.assertTrue(any(keyword.arg == "required" and ast.literal_eval(keyword.value) is True
                                for keyword in options[option].keywords))
        wanted = ("baseline", "source_parent", "incoming", "publication_parent", "subreaper",
                  "bounded", "arm_child", "subreaper_parent", "node_parent", "phase2", "predecessor")
        for name in ("producer_graph", "revalidate_current_graph"):
            calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                     and isinstance(node.func, ast.Attribute) and node.func.attr == name]
            self.assertEqual(len(calls), 1)
            self.assertEqual(tuple(node.id for node in calls[0].args[-11:]), wanted)

    def test_workflow_restores_all_ten_roles_and_binds_current_control_environment(self):
        path = ROOT / ".github/workflows/hia-release-unsigned-current-graph-v10.yml"
        text = path.read_text()
        for role, argument, variable in contract.ROOT_PARAMETERS:
            head, tree = contract.HISTORICAL_COMMITS[role]
            self.assertGreaterEqual(text.count(role + " " + head + " " + tree), 2)
            self.assertIn("--" + argument.replace("_", "-"), text)
            self.assertIn('environment["HIA_V66_' + argument.upper() + '"]=str(roots["' + role + '"])', text)
        self.assertIn('--historical-role "$role" --historical-root', text)
        self.assertIn("scripts/ci/checkout_source_permissions_v5.py", text)
        self.assertIn("scripts/ci/verify_checked_checkout_publications_v5.py", text)
        self.assertIn("$c1/scripts/ci/checkout_source_permissions_v1.py", text)
        self.assertIn("$source_parent/scripts/ci/checkout_source_permissions_v2.py", text)
        self.assertIn('environment["HIA_V66_CURRENT_ROOT"]=str(ROOT)', text)
        self.assertIn('environment["HIA_V66_EXPECTED_HEAD"]=environment["EXPECTED_HEAD"]', text)
        self.assertIn("historical/node_parent/original/historical/source_parent/original/report.json.commands", text)
        self.assertIn("result.testsRun==63", text)
        self.assertIn("permissions:\n  contents: read", text)
        self.assertIn("timeout-minutes: 240", text)
        self.assertIn("d7624f818394c5d365f5d610dbd125396aa3cf7d", text)
        self.assertIn("61e9e73113653c23fc53e6dba5e8bd68a1a08577", text)
        self.assertIn("f33d8da316de8fdf27b504371f1a5310997ff548", text)




class ReleaseRetainedObserverControls(unittest.TestCase):
    """Real temporary Git imports; no historical/product success is synthesized."""

    def setUp(self):
        import types
        self.temp = tempfile.TemporaryDirectory(prefix="release-v10-bound-observer-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve(strict=True)
        for name, pin in contract.RETAINED_OBSERVER_SOURCES.items():
            raw = (ROOT / name).read_bytes()
            self.assertEqual(identity(raw), pin)
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            path.chmod(0o644)
        self.environment = {
            "PATH": "/usr/bin:/bin", "LC_ALL": "C", "LANG": "C",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
            "GIT_TERMINAL_PROMPT": "0", "GIT_OPTIONAL_LOCKS": "0"}
        self.git("init", "--quiet")
        self.commit()
        path = ROOT / "scripts/ci/hia_verified_imports_v66.py"
        raw = path.read_bytes()
        self.assertEqual(identity(raw), {
            "bytes": 10529,
            "sha256": "80ca5580fd1aa0f89fe4a1cbd67778fb3b455fc769605c2941ff2be0ff0887be"})
        module = types.ModuleType("release_v10_test_actual_importer")
        module.__file__ = str(path)
        exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
        self.importer = module

    def git(self, *args):
        result = subprocess.run(
            ["/usr/bin/git", "-C", str(self.root), *args], env=self.environment,
            capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        return result.stdout

    def commit(self):
        self.git("add", "hia")
        self.git("-c", "user.name=Release V10 import fixture",
                 "-c", "user.email=release-v10-fixture@example.invalid",
                 "commit", "--quiet", "--allow-empty", "-m", "Explicit import-only test source")
        self.head = self.git("rev-parse", "HEAD").decode().strip()

    def test_actual_two_sources_import_inside_unchanged_verified_scope(self):
        with self.importer.VerifiedImports(self.root, self.head) as scope:
            with contract.retained_observer(self.root, self.head) as (observer, fixture):
                self.assertEqual(observer.__file__, str(self.root / contract.PLATFORM / "observe.py"))
                self.assertEqual(fixture.__file__, str(self.root / contract.PLATFORM / "fixtures.py"))
                self.assertIs(observer.Case, fixture.Case)
                for name in contract.RETAINED_FIXTURE_IMPORTS:
                    self.assertIs(getattr(observer, name), getattr(fixture, name))
                self.assertEqual(len(observer.small_cases() + observer.full_cases()), 12)
                self.assertNotIn("fixtures", sys.modules)
                with self.assertRaises(ModuleNotFoundError):
                    scope.find_spec("fixtures")
            self.assertNotIn(contract.RETAINED_FIXTURE_MODULE, sys.modules)
            scope.check()

    def test_ambient_fixtures_and_matching_stale_bytecode_are_not_executed(self):
        import importlib.util
        import importlib._bootstrap_external
        import types
        paths = {}
        for name in contract.RETAINED_OBSERVER_SOURCES:
            source = self.root / name
            path = Path(importlib.util.cache_from_source(str(source)))
            path.parent.mkdir(exist_ok=True)
            raw = bytes(importlib._bootstrap_external._code_to_timestamp_pyc(
                compile("raise RuntimeError('stale repository bytecode executed')",
                        str(source), "exec"),
                int(source.stat().st_mtime), source.stat().st_size))
            path.write_bytes(raw)
            paths[path] = raw
        foreign = types.ModuleType("fixtures")
        foreign.Case = object()
        absent = object()
        with self.importer.VerifiedImports(self.root, self.head):
            previous = sys.modules.get("fixtures", absent)
            sys.modules["fixtures"] = foreign
            try:
                with contract.retained_observer(self.root, self.head) as (observer, fixture):
                    self.assertIsNot(observer.Case, foreign.Case)
                    self.assertIs(observer.Case, fixture.Case)
                    self.assertIs(sys.modules["fixtures"], foreign)
                self.assertIs(sys.modules["fixtures"], foreign)
            finally:
                if previous is absent:
                    del sys.modules["fixtures"]
                else:
                    sys.modules["fixtures"] = previous
        self.assertEqual({path: path.read_bytes() for path in paths}, paths)

    def test_uncommitted_and_different_committed_original_sources_are_refused(self):
        for name in contract.RETAINED_OBSERVER_SOURCES:
            path = self.root / name
            original = path.read_bytes()
            path.write_bytes(original + b"\n")
            with self.subTest(path=name, kind="uncommitted"), self.assertRaises(ValueError):
                with contract.retained_observer(self.root, self.head):
                    self.fail("changed uncommitted source executed")
            self.commit()
            with self.subTest(path=name, kind="different-real-commit"), self.assertRaises(ValueError):
                with contract.retained_observer(self.root, self.head):
                    self.fail("changed frozen source executed")
            path.write_bytes(original)
            self.commit()

    def test_head_mode_and_aliased_source_are_refused(self):
        with self.assertRaises(ValueError):
            with contract.retained_observer(self.root, "0" * 40):
                self.fail("false head executed")
        path = self.root / contract.PLATFORM / "fixtures.py"
        path.chmod(0o755)
        try:
            with self.assertRaises(ValueError):
                with contract.retained_observer(self.root, self.head):
                    self.fail("wrong executable class executed")
        finally:
            path.chmod(0o644)
        original = path.with_suffix(".held")
        path.rename(original)
        path.symlink_to(original.name)
        try:
            with self.assertRaises(ValueError):
                with contract.retained_observer(self.root, self.head):
                    self.fail("aliased source executed")
        finally:
            path.unlink()
            original.rename(path)

    def test_only_the_original_five_name_import_edge_is_admitted(self):
        with self.importer.VerifiedImports(self.root, self.head) as scope:
            with contract.retained_observer(self.root, self.head) as (observer, fixture):
                route = observer.__builtins__["__import__"]
                args = ("fixtures", observer.__dict__, observer.__dict__,
                        contract.RETAINED_FIXTURE_IMPORTS, 0)
                self.assertIs(route(*args), fixture)
                for index, value in ((1, {}), (2, {}), (3, ("Case",)),
                                     (3, list(contract.RETAINED_FIXTURE_IMPORTS)),
                                     (4, 1), (4, False)):
                    changed = list(args)
                    changed[index] = value
                    with self.subTest(index=index, value=value), self.assertRaises(ValueError):
                        route(*changed)
                with self.assertRaises(ModuleNotFoundError):
                    route("fixtures_unregistered", observer.__dict__, observer.__dict__, (), 0)
                with self.assertRaises(ValueError):
                    with contract.retained_observer(self.root, self.head):
                        self.fail("private module collision accepted")
                self.assertIs(sys.modules[contract.RETAINED_FIXTURE_MODULE], fixture)
                scope.check()

    def test_source_restore_conflict_and_body_failure_close_the_private_lifetime(self):
        import types
        path = self.root / contract.PLATFORM / "fixtures.py"
        original = path.read_bytes()
        with self.assertRaisesRegex(ValueError, "interval changed"):
            with contract.retained_observer(self.root, self.head):
                path.write_bytes(original + b"\n")
                path.write_bytes(original)
        self.assertNotIn(contract.RETAINED_FIXTURE_MODULE, sys.modules)
        foreign = types.ModuleType("owned-by-another-caller")
        try:
            with self.assertRaisesRegex(ValueError, "another owner"):
                with contract.retained_observer(self.root, self.head):
                    sys.modules[contract.RETAINED_FIXTURE_MODULE] = foreign
            self.assertIs(sys.modules[contract.RETAINED_FIXTURE_MODULE], foreign)
        finally:
            if sys.modules.get(contract.RETAINED_FIXTURE_MODULE) is foreign:
                del sys.modules[contract.RETAINED_FIXTURE_MODULE]
        with self.assertRaisesRegex(RuntimeError, "original body failure"):
            with contract.retained_observer(self.root, self.head):
                raise RuntimeError("original body failure")
        self.assertNotIn(contract.RETAINED_FIXTURE_MODULE, sys.modules)

class ReleaseMainSuccessorControls(unittest.TestCase):
    def test_genuine_predecessor_and_current_namespace_remain_distinct(self):
        self.assertEqual(contract.HISTORICAL_COMMITS["predecessor"],
                         ("059d803645cc4d5c5c185d654ce031dcdb662e48",
                          "487a13061c8cecfd96cdad5b86c4937c5debf906"))
        graph, _ = metadata_fixture()
        graph["schema"] = "trnm.current-native-input-source-graph.v65"
        with self.assertRaises(ValueError):
            contract.validate_graph_descriptor(graph)

    def test_complete_v9_source_roster_is_still_a_retained_input(self):
        self.assertEqual(len(contract.RETAINED_V9), 8)
        self.assertTrue(set(contract.RETAINED_V9).issubset(contract.OWN_FILES))
        self.assertIn("hia/platform/release_unsigned_current_graph_v9/source-transition.json",
                      contract.RETAINED_V9)
        self.assertTrue(all("v10" not in name for name in contract.RETAINED_V9))

if __name__ == "__main__":
    unittest.main()
