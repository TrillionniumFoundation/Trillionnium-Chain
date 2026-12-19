#!/usr/bin/env python3
"""Source and synthetic metadata refusal controls; no native runtime acceptance."""
from __future__ import annotations

import ast
import copy
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from hia.platform.worker_ingress_current_graph_v42 import contract, graph, relations


def call_nodes(path):
    tree = ast.parse(path.read_bytes())
    return [ast.dump(node, include_attributes=False) for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name) and node.func.value.id == "commands"
            and node.func.attr == "run"]


class SourceControls(unittest.TestCase):
    def test_all_retained_v10_files_are_byte_frozen(self):
        self.assertEqual(set(relations.retained_sources(ROOT)), set(relations.RETAINED))

    def test_new_phase_is_only_the_declared_source_relation(self):
        self.assertTrue(relations.verify_sources(ROOT))

    def test_worker_runtime_command_asts_are_identical(self):
        self.assertEqual(call_nodes(ROOT / relations.OLD / "worker.py"),
                         call_nodes(ROOT / relations.NEW / "worker.py"))

    def test_native_package_command_asts_are_identical(self):
        self.assertEqual(call_nodes(ROOT / relations.OLD / "package.py"),
                         call_nodes(ROOT / relations.NEW / "package.py"))

    def test_qualifier_commands_only_select_the_new_entry_namespace(self):
        old = call_nodes(ROOT / relations.OLD / "qualify.py")
        new = call_nodes(ROOT / relations.NEW / "qualify.py")
        self.assertEqual(old, [row.replace("worker_ingress_current_graph_v42", "worker_ingress_graph_v10")
                               for row in new])

    def test_native_argument_and_clippy_helpers_remain_identical(self):
        for name in ("cargo_arguments", "built_artifacts", "inspect", "command_gate"):
            functions = []
            for prefix in (relations.OLD, relations.NEW):
                tree = ast.parse((ROOT / prefix / "worker.py").read_bytes())
                functions.append(ast.dump(next(row for row in tree.body
                                               if isinstance(row, ast.FunctionDef) and row.name == name),
                                          include_attributes=False))
            self.assertEqual(*functions)

    def test_counts_and_deadlines_are_the_retained_complete_rosters(self):
        self.assertEqual(contract.COUNTS, {"reference": {"trnm-worker-agent": 390,
            "flush_bounded_runtime": 5, "private_submit_stdio": 5}, "candidate": {
            "trnm-worker-agent": 458, "flush_bounded_runtime": 5, "private_submit_stdio": 5}})
        self.assertEqual(contract.DEADLINES, {"trnm-worker-agent": 1200,
            "flush_bounded_runtime": 60, "private_submit_stdio": 60})

    def test_missing_current_metadata_cannot_enter_runtime_comparison(self):
        with self.assertRaises(ValueError):
            contract.compare({}, {}, [])

    def test_unclosed_current_metadata_cannot_enter_runtime_comparison(self):
        fixture = {"current_v42_metadata": {"schema": graph.SCHEMA, "role": "reference",
                   "workspace_members": 29, "through_end_verified": False}}
        with self.assertRaises(ValueError):
            contract.compare(fixture, {}, [])

    def test_declared_source_edits_refuse_an_ambiguous_template(self):
        before, after = relations.WORKER_EDITS[0]
        with self.assertRaises(ValueError):
            relations.derive((before + before).encode(), ((before, after),))

    def test_no_retained_module_global_is_written(self):
        tree = ast.parse((ROOT / relations.NEW / "contract.py").read_bytes())
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):
                self.assertNotIsInstance(node.value, ast.Name)


class MetadataPairControls(unittest.TestCase):
    """Small synthetic JSON fixtures exercise refusal, not genuine graph admission."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="worker-v42-metadata-")
        self.addCleanup(self.directory.cleanup)
        self.base = Path(self.directory.name)
        self.producer, self.candidate = self.base / "producer", self.base / "candidate"
        self.producer.mkdir()
        self.candidate.mkdir()
        self.default = self.fixture(self.producer, selected=False)
        self.selected = self.fixture(self.candidate, selected=True)

    def fixture(self, root, *, selected):
        packages = []
        for name in (graph.WORKER, "fixture-local-dependency"):
            directory = root / "trillionnium/crates" / name
            features = {"retained-inactive-feature": []}
            if selected and name == graph.WORKER:
                features[graph.FEATURE] = []
            packages.append({"name": name, "version": "0.1.0", "source": None,
                "id": "path+" + directory.as_uri() + "#0.1.0",
                "manifest_path": str(directory / "Cargo.toml"), "features": features,
                "dependencies": [], "targets": [{"name": name, "kind": ["bin"],
                    "src_path": str(directory / "src/main.rs"), "test": True}],
                "metadata": {"fixture_only": True, "production_activation": False}})
        return {"version": 1, "workspace_root": str(root / "trillionnium"),
                "target_directory": str(self.base / "shared-target"),
                "workspace_members": [row["id"] for row in packages],
                "workspace_default_members": [row["id"] for row in packages],
                "packages": packages, "metadata": None,
                "resolve": {"root": None, "nodes": [{"id": row["id"], "dependencies": [],
                    "deps": [], "features": [graph.FEATURE] if selected and row["name"] == graph.WORKER
                    else []} for row in packages]}}

    def reject(self):
        with self.assertRaises(ValueError):
            graph.compare_metadata(self.default, self.selected, self.producer, self.candidate)

    def test_exact_synthetic_pair_keeps_default_and_selected_roles_separate(self):
        before = copy.deepcopy((self.default, self.selected))
        observed = graph.compare_metadata(self.default, self.selected, self.producer, self.candidate)
        self.assertTrue(observed["complete_json_equal_after_checked_marker_and_path_differences"])
        self.assertFalse(observed["candidate_metadata_relabelled_as_default"])
        self.assertFalse(observed["candidate_metadata_passed_to_default_reader"])
        self.assertEqual(before, (self.default, self.selected))

    def test_reference_cannot_already_declare_selected_marker(self):
        self.default["packages"][0]["features"][graph.FEATURE] = []
        self.reject()

    def test_marker_cannot_forward_to_another_feature(self):
        self.selected["packages"][0]["features"][graph.FEATURE] = ["retained-inactive-feature"]
        self.reject()

    def test_candidate_must_actually_resolve_the_marker(self):
        self.selected["resolve"]["nodes"][0]["features"] = []
        self.reject()

    def test_candidate_cannot_resolve_another_feature(self):
        self.selected["resolve"]["nodes"][1]["features"] = ["retained-inactive-feature"]
        self.reject()

    def test_other_manifest_feature_cannot_change(self):
        self.selected["packages"][1]["features"]["new-inactive-feature"] = []
        self.reject()

    def test_candidate_cannot_activate_a_default_feature(self):
        self.selected["packages"][0]["features"]["default"] = [graph.FEATURE]
        self.reject()

    def test_target_fields_cannot_be_dropped(self):
        self.selected["packages"][0]["targets"][0].pop("test")
        self.reject()

    def test_boolean_numeric_substitution_is_rejected(self):
        self.selected["packages"][0]["metadata"]["production_activation"] = 0
        self.reject()

    def test_metadata_version_boolean_is_rejected(self):
        self.selected["version"] = True
        self.reject()

    def test_duplicate_package_is_rejected(self):
        self.selected["packages"].append(copy.deepcopy(self.selected["packages"][0]))
        self.reject()

    def test_duplicate_resolve_node_is_rejected(self):
        self.selected["resolve"]["nodes"].append(copy.deepcopy(self.selected["resolve"]["nodes"][0]))
        self.reject()

    def test_duplicate_selected_feature_is_rejected(self):
        self.selected["resolve"]["nodes"][0]["features"].append(graph.FEATURE)
        self.reject()

    def test_missing_resolve_node_is_rejected(self):
        self.selected["resolve"]["nodes"].pop()
        self.reject()

    def test_target_path_must_belong_to_its_actual_package(self):
        self.selected["packages"][0]["targets"][0]["src_path"] = str(self.producer / "outside.rs")
        self.reject()

    def test_candidate_cannot_use_reference_package_identity(self):
        self.selected["packages"][0]["id"] = self.default["packages"][0]["id"]
        self.reject()

    def test_unknown_json_fields_are_not_discarded(self):
        self.selected["new_unchecked_field"] = "must remain observable"
        self.reject()

    def test_build_target_directory_cannot_be_relabelled(self):
        self.selected["target_directory"] = str(self.base / "another-target")
        self.reject()


class ManifestPairControls(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="worker-v42-documents-")
        self.addCleanup(self.directory.cleanup)
        self.base = Path(self.directory.name)
        self.producer, self.candidate = self.base / "producer", self.base / "candidate"
        self.documents = {graph.MANIFEST: b'[package]\nname="trnm-worker-agent"\n[features]\n',
                          "trillionnium/Cargo.lock": b'version=4\n'}
        self.selected = self.documents[graph.MANIFEST].replace(
            b'[features]\n', ('[features]\n' + graph.FEATURE + ' = []\n').encode())
        for root in (self.producer, self.candidate):
            for name, raw in self.documents.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(self.selected if root == self.candidate and name == graph.MANIFEST else raw)
        self.graph = {"producer_manifests": {name: graph.identity(raw)
                                            for name, raw in self.documents.items()}}

    def reject(self, selected=None):
        with self.assertRaises(ValueError):
            graph.document_pair(self.producer, self.candidate, self.graph,
                                self.selected if selected is None else selected)

    def test_exact_synthetic_document_pair_preserves_each_input(self):
        observed = graph.document_pair(self.producer, self.candidate, self.graph, self.selected)
        self.assertEqual(set(observed), set(self.documents))
        self.assertNotEqual(observed[graph.MANIFEST], self.graph["producer_manifests"][graph.MANIFEST])

    def test_lock_bytes_cannot_change(self):
        (self.candidate / "trillionnium/Cargo.lock").write_bytes(b'version=3\n')
        self.reject()

    def test_original_manifest_interval_cannot_change(self):
        (self.producer / graph.MANIFEST).write_bytes(self.documents[graph.MANIFEST] + b'other=[]\n')
        self.reject()

    def test_candidate_cannot_add_an_unselected_second_feature(self):
        (self.candidate / graph.MANIFEST).write_bytes(self.selected + b'other=[]\n')
        self.reject()

    def test_marker_cannot_have_dependencies(self):
        selected = self.selected.replace(b' = []', b' = ["other"]')
        (self.candidate / graph.MANIFEST).write_bytes(selected)
        self.reject(selected)

    def test_complete_roster_must_contain_worker_manifest(self):
        self.graph["producer_manifests"].pop(graph.MANIFEST)
        self.reject()

    def test_candidate_symlink_is_refused_before_content_admission(self):
        path = self.candidate / graph.MANIFEST
        path.unlink()
        path.symlink_to(self.producer / graph.MANIFEST)
        self.reject()


if __name__ == "__main__":
    unittest.main()
