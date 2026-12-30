#!/usr/bin/env python3
"""Finite V66 admission controls; no native execution is performed here."""
from __future__ import annotations
import ast
import copy
import hashlib
import json
import os
from pathlib import Path
import types
import unittest
CI = Path(__file__).resolve().parent
ROOT = CI.parents[1]
SOURCE = Path(os.environ.get("HIA_GENERATION_SOURCE_ROOT", str(ROOT))).resolve(strict=True)
BASELINE = Path(os.environ["TRNM_HIA_CURRENT_GRAPH_BASELINE_ROOT"]).resolve(strict=True)
def load(name):
    path = CI / name
    raw = path.read_bytes()
    module = types.ModuleType(name.removesuffix(".py"))
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    return module
compat = load("hia_current_graph_compat_v66.py")
scope = load("hia_current_execution_scope_v66.py")
def sample_graph():
    record = {"bytes": 1, "sha256": "a" * 64}
    roots = {row[0]: "/explicit-history-" + row[0] for row in compat.ROOT_PARAMETERS}
    return {"schema": compat.GRAPH_SCHEMA, "expected_head": "1" * 40,
        "source_root": "/explicit-current-fixture", "source_tree": "2" * 40,
        "historical_root": roots["baseline"], "historical_roots": roots,
        "historical_commit": compat.ROOTS["baseline"][0], "historical_tree": compat.ROOTS["baseline"][1],
        "workspace_members": 30, "locked_registry_packages": 162, "resolved_registry_packages": 157,
        **{key: dict(record) for key in ("authority", "normalized_graph_archive", "full_source_binding",
              "default_normalized_graph", "producer_lock", "main_source_epoch", "current_product_inputs")},
        "reader_closure": {"scripts/ci/fixture.py": dict(record)},
        "historical_domains": {role: {"head": head, "tree": tree, "artifacts": {"fixture": {**record, "git_blob": "3" * 40}},
              "source_maps": dict(record), "normalized_payload": dict(record)}
              for role, (head, tree) in compat.ROOTS.items()},
        "phase2_commit": "56eb81595334cead1980e5efc7a1370cd2175728",
        "phase2_tree": "1f4d01978d61d4f7d442bcbb8dd5e57d4aea6ab6",
        "native_execution_qualified": False, "whole_chain_native": False,
        "graph_keys": sorted(compat.GRAPH_KEYS),
        "normalized_graphs": {name: dict(record) for name in compat.GRAPH_KEYS},
        "selected_consumers": {name: {} for name in ("current_executor_profile_only", "current_executor_native_both",
                                                   "current_bench_profile_only", "current_bench_native_both")},
        "authority_graph_count": 12,
        "metadata_capture_contract": {"metadata_commands": 12, "tool_version_commands": 2, "raw_streams": 28}}
def sample_metadata(graph):
    return {"schema": compat.METADATA_SCHEMA, "expected_head": graph["expected_head"],
        **{key: graph[key] for key in ("workspace_members", "locked_registry_packages", "resolved_registry_packages")},
        "source_graph": compat.identity(compat.encoded(graph)), "normalized_graph": graph["default_normalized_graph"],
        "historical_domains": compat.identity(compat.encoded(graph["historical_domains"])),
        "main_source_epoch": copy.deepcopy(graph["main_source_epoch"]),
        "current_product_inputs": copy.deepcopy(graph["current_product_inputs"]),
        "metadata_value_verified": True, "raw_command_receipt_required": True,
        "registry_extracted_sources_verified": False, "native_execution_qualified": False,
        "locked_archives": {str(index): {"bytes": 1, "sha256": "b" * 64} for index in range(162)}}
class AdmissionControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prior = (BASELINE / "hia/components.json").read_bytes()
        cls.current = (SOURCE / "hia/components.json").read_bytes()
        cls.origin = (SOURCE / scope.COMPONENTS_ORIGIN).read_bytes()
        cls.inputs_raw = (Path(os.environ.get("HIA_GENERATION_GRAPH_CANDIDATE_ROOT", str(ROOT))) /
                          "scripts/ci/hia_exact_ci_inputs_v66.py").read_bytes()
    def test_actual_single_profile_transition_is_complete(self):
        value = scope.components_relation(self.prior, self.current, self.origin)
        self.assertTrue(value["inverse_equal"])
        self.assertFalse(value["native_execution_qualified"])
        self.assertEqual(value["added_entry"], "src/executor/profile.hepta")
    def test_changed_current_bytes_are_rejected(self):
        with self.assertRaises(ValueError):
            scope.components_relation(self.prior, self.current + b" ", self.origin)
    def test_old_components_cannot_be_relabelled_current(self):
        with self.assertRaises(ValueError):
            scope.components_relation(self.prior, self.prior, self.origin)
    def test_an_additional_component_entry_is_rejected(self):
        value = json.loads(self.current)
        value["includes"]["src/foreign.hepta"] = []
        with self.assertRaises(ValueError):
            scope.components_relation(self.prior, scope.encoded(value), self.origin)
    def test_removing_an_unrelated_source_is_rejected(self):
        value = json.loads(self.current)
        value["includes"].pop(next(name for name in value["includes"] if name != "src/executor/profile.hepta"))
        with self.assertRaises(ValueError):
            scope.components_relation(self.prior, scope.encoded(value), self.origin)
    def test_origin_boolean_is_not_an_integer_permission(self):
        value = json.loads(self.origin)
        value["semantic_inverse_equal"] = 1
        with self.assertRaises(ValueError):
            scope.components_relation(self.prior, self.current, scope.encoded(value))
    def test_duplicate_source_keys_are_rejected(self):
        with self.assertRaises(ValueError):
            scope.strict_json(b'{"sources":{},"sources":{}}')
    def test_new_graph_namespace_stays_explicit(self):
        self.assertEqual(compat.profile(sample_graph())["input_schema"], compat.INPUT_SCHEMA)
    def test_retained_v42_namespace_is_not_current_v65(self):
        graph = sample_graph()
        graph["schema"] = "trnm.generation-settlement-producer-graph.v42"
        with self.assertRaises(ValueError):
            compat.profile(graph)
    def test_each_genuine_history_domain_is_required(self):
        for role in compat.ROOTS:
            for key in ("head", "tree"):
                graph = sample_graph()
                graph["historical_domains"][role][key] = "0" * 40
                with self.subTest(role=role, key=key), self.assertRaises(ValueError):
                    compat.profile(graph)
    def test_bool_cannot_satisfy_a_graph_denominator(self):
        for key in ("workspace_members", "locked_registry_packages", "resolved_registry_packages"):
            graph = sample_graph()
            graph[key] = True
            with self.subTest(key=key), self.assertRaises(ValueError):
                compat.profile(graph)
    def test_metadata_flags_cannot_be_integer_aliases(self):
        graph = sample_graph()
        for key in ("metadata_value_verified", "raw_command_receipt_required",
                    "registry_extracted_sources_verified", "native_execution_qualified"):
            row = sample_metadata(graph)
            row[key] = int(row[key])
            with self.subTest(key=key), self.assertRaises(ValueError):
                compat.metadata_profile(graph, row)
    def test_complete_typed_metadata_pair_is_structurally_admitted(self):
        graph = sample_graph()
        self.assertEqual(compat.metadata_profile(graph, sample_metadata(graph))["metadata_schema"], compat.METADATA_SCHEMA)
    def test_changed_metadata_graph_identity_is_rejected(self):
        graph = sample_graph()
        row = sample_metadata(graph)
        row["source_graph"]["bytes"] += 1
        with self.assertRaises(ValueError):
            compat.metadata_profile(graph, row)
    def test_input_graph_comparison_is_type_sensitive(self):
        graph = sample_graph()
        prepared = {"schema": compat.INPUT_SCHEMA, "workspace_members": 30, "producer_graph": graph}
        other = copy.deepcopy(graph)
        other["native_execution_qualified"] = 0
        with self.assertRaises(ValueError):
            compat.input_profile(prepared, other)
    def test_input_reader_requires_exact_current_bytes(self):
        raw = self.inputs_raw
        oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw, usedforsecurity=False).hexdigest()
        row = ("100644 blob " + oid + "\t" + compat.CURRENT_INPUTS).encode() + b"\0"
        self.assertEqual(compat.verify_tracked_reader(raw, 0o644, row, "1"*40, "1"*40), compat.READER_IDENTITY)
        with self.assertRaises(ValueError):
            compat.verify_tracked_reader(raw+b"\n", 0o644, row, "1"*40, "1"*40)
    def test_reader_record_cannot_change_exec_class_or_head(self):
        raw = self.inputs_raw
        oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw, usedforsecurity=False).hexdigest()
        row = ("100644 blob " + oid + "\t" + compat.CURRENT_INPUTS).encode() + b"\0"
        with self.assertRaises(ValueError):
            compat.verify_tracked_reader(raw, 0o755, row, "1"*40, "1"*40)
        with self.assertRaises(ValueError):
            compat.verify_tracked_reader(raw, 0o644, row, "1"*40, "2"*40)
    def test_missing_locked_archive_is_not_complete_metadata(self):
        graph = sample_graph()
        row = sample_metadata(graph)
        row["locked_archives"].pop("0")
        with self.assertRaises(ValueError):
            compat.metadata_profile(graph, row)
    def test_original_native_helper_asts_are_preserved(self):
        for original, current, changed in (
            ("run_generation_current_consumers_v48.py", "run_generation_current_consumers_v66.py", {"qualify", "main"}),
            ("join_generation_current_consumers_v48.py", "join_generation_current_consumers_v66.py",
             {"qualify", "main", "admit_prepared", "metadata_controls", "validate_group"})):
            def definitions(raw):
                return {n.name: ast.dump(n, include_attributes=False) for n in ast.parse(raw).body
                        if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
            old = definitions((SOURCE / "scripts/ci" / original).read_bytes())
            new = definitions((CI / current).read_bytes())
            for name in set(old) - changed:
                with self.subTest(file=original, function=name):
                    self.assertEqual(old[name], new[name])
    def test_all_original_actual_metadata_methods_remain(self):
        before = ast.parse((SOURCE / "scripts/ci/test_hia_exact_ci_graph_v42.py").read_bytes())
        after = ast.parse((CI / "test_hia_generation_feature_metadata_v66.py").read_bytes())
        old = next(n for n in before.body if isinstance(n, ast.ClassDef) and n.name == "ActualMetadata")
        new = next(n for n in after.body if isinstance(n, ast.ClassDef) and n.name == "ActualMetadata")
        old_methods = {n.name: n for n in old.body if isinstance(n, ast.FunctionDef)}
        new_methods = {n.name: n for n in new.body if isinstance(n, ast.FunctionDef)}
        self.assertEqual(set(old_methods), set(new_methods))
        self.assertEqual(len([name for name in old_methods if name.startswith("test_")]), 12)
        changes = {"test_actual_full_default_metadata_preserves_complete_resolve",
                   "test_foreign_metadata_graph_domain_is_refused"}
        for name in set(old_methods) - changes:
            with self.subTest(method=name):
                self.assertEqual(ast.dump(old_methods[name], include_attributes=False),
                                 ast.dump(new_methods[name], include_attributes=False))

class CombinedAdmissionControls(unittest.TestCase):
    def test_all_ten_historical_roles_are_explicit(self):
        graph = sample_graph()
        self.assertEqual(len(compat.ROOT_PARAMETERS), 11)
        for role, _, _ in compat.ROOT_PARAMETERS:
            changed = copy.deepcopy(graph)
            del changed["historical_roots"][role]
            with self.subTest(role=role), self.assertRaises(ValueError):
                compat.profile(changed)

    def test_unknown_descriptor_and_metadata_fields_are_refused(self):
        graph = sample_graph()
        for value, call in ((copy.deepcopy(graph), compat.profile),
                            (sample_metadata(graph), lambda row: compat.metadata_profile(graph, row))):
            value["unbound"] = 0
            with self.assertRaises(ValueError):
                call(value)

    def test_epoch_and_product_identities_are_required_and_typed(self):
        for name in ("main_source_epoch", "current_product_inputs"):
            for value in (None, {}, {"bytes": True, "sha256": "a"*64},
                          {"bytes": 1, "sha256": "a"*64, "extra": 0}):
                graph = sample_graph()
                graph[name] = value
                with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                    compat.profile(graph)

    def test_current_epoch_and_product_metadata_cannot_drift(self):
        graph = sample_graph()
        for name in ("main_source_epoch", "current_product_inputs"):
            row = sample_metadata(graph)
            row[name]["sha256"] = "f" * 64
            with self.subTest(name=name), self.assertRaises(ValueError):
                compat.metadata_profile(graph, row)

    def test_ten_history_paths_cannot_alias_the_current_source(self):
        for value in ("/explicit-current-fixture", "/explicit-current-fixture/sub", "/one/../two", "relative", True):
            graph = sample_graph()
            graph["historical_roots"]["N"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                compat.profile(graph)

    def test_complete_node_parent_domain_is_required(self):
        graph = sample_graph()
        self.assertEqual(graph["historical_domains"]["node_parent"]["head"],
                         "825a83e79108ec509cdd21e20d318c9f91711945")
        for name in ("artifacts", "source_maps", "normalized_payload"):
            changed = copy.deepcopy(graph)
            del changed["historical_domains"]["node_parent"][name]
            with self.subTest(name=name), self.assertRaises(ValueError):
                compat.profile(changed)

    def test_twelve_graph_and_raw_stream_denominators_are_exact(self):
        for name, value in (("authority_graph_count", True),
                            ("metadata_capture_contract", {"metadata_commands": 12, "tool_version_commands": 2, "raw_streams": True}),
                            ("normalized_graphs", {})):
            graph = sample_graph()
            graph[name] = value
            with self.subTest(name=name), self.assertRaises(ValueError):
                compat.profile(graph)

    def test_legacy_v64_graph_and_metadata_remain_historical(self):
        graph = sample_graph()
        prior = copy.deepcopy(graph)
        prior["schema"] = "trnm.current-native-input-source-graph.v64"
        with self.assertRaises(ValueError):
            compat.profile(prior)
        row = sample_metadata(graph)
        row["schema"] = "trnm.current-native-input-default-metadata.v64"
        with self.assertRaises(ValueError):
            compat.metadata_profile(graph, row)


class MainSuccessorAdmissionControls(unittest.TestCase):
    def test_every_generation_cli_explicitly_accepts_predecessor(self):
        expected = {argument.replace("_", "-") for _, argument, _ in compat.ROOT_PARAMETERS}
        for name in ("hia_current_execution_scope_v66.py",
                     "run_generation_current_consumers_v66.py",
                     "join_generation_current_consumers_v66.py"):
            tree = ast.parse((CI / name).read_bytes())
            choices = [set(ast.literal_eval(node.iter)) for node in ast.walk(tree)
                       if isinstance(node, ast.For) and isinstance(node.target, ast.Name)
                       and node.target.id == "name" and isinstance(node.iter, ast.Tuple)
                       and all(isinstance(item, ast.Constant) and isinstance(item.value, str)
                               for item in node.iter.elts)]
            self.assertIn(expected, choices, name)

    def test_v65_receipts_and_aliased_predecessor_are_refused(self):
        prior = sample_graph()
        prior["schema"] = "trnm.current-native-input-source-graph.v65"
        with self.assertRaises(ValueError):
            compat.profile(prior)
        for other in ("N", "phase2", "baseline"):
            graph = sample_graph()
            graph["historical_roots"]["predecessor"] = graph["historical_roots"][other]
            with self.subTest(other=other), self.assertRaises(ValueError):
                compat.profile(graph)

if __name__ == "__main__":
    unittest.main(verbosity=2)
