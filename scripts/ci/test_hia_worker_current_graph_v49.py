#!/usr/bin/env python3
"""V49 current-adapter retained control semantics and complete metadata refusals; no native qualification."""
from __future__ import annotations

import ast
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
for entry in (ROOT, ROOT / "scripts/ci"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))
from hia.platform.worker_ingress_graph_v10 import contract as retained
from hia.platform.worker_ingress_graph_v11 import contract as previous
from hia.platform.worker_ingress_current_graph_v13 import contract as c, graph, source_bridge as bridge
from hia.platform.worker_private_consumer_v3 import transform as private


def calls(raw, owner="commands", method="run"):
    return [ast.dump(node, include_attributes=False) for node in ast.walk(ast.parse(raw))
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name) and node.func.value.id == owner
            and node.func.attr == method]


def selected_manifest(raw):
    return raw.replace(b"[features]\n", ("[features]\n" + graph.FEATURE + " = []\n"
        + graph.PRIVATE_FEATURE + " = []\n").encode(), 1) + private.CARGO_SUFFIX


class SourceControls(unittest.TestCase):
    def test_both_outer_gates_require_the_exact_new_checkout_interval(self):
        self.assertIn(c.PLATFORM + "checkout.py", c.OWN_FILES)
        self.assertIn(b"from hia.platform.worker_ingress_current_graph_v13 import checkout",
                      c.derived_source("qualify"))
        for name in ("run_worker_current_graph_v13.py", "run_current_profile_v49_worker_current_v13.py"):
            self.assertIn('and observed["current_v49_checkout_intervals_verified"] is True',
                          (ROOT / "scripts/ci" / name).read_text())

    def test_frozen_v10_v11_and_current_v49_sources_keep_exact_bytes(self):
        self.assertEqual(len(c.retained_context()), 27)
        for name in c.RETAINED_FILES:
            self.assertEqual(c.retained_bytes(name), previous.retained_bytes(name))
        self.assertEqual(c.retained_bytes("worker"), retained.phase_source(ROOT))
        self.assertEqual(previous.SCHEMA, "trnm.worker-current-v41-source-pair-qualification.v11")
        self.assertEqual(retained.SCHEMA, "trnm.worker-current-component-graph-source-pair-qualification.v10")

    def test_each_new_derivation_is_fully_reversible_and_unique(self):
        for name in c.RETAINED_FILES:
            text = c.derived_source(name).decode()
            ast.parse(text)
            for before, after in reversed(c.DERIVATIONS[name]):
                self.assertEqual(text.count(after), 1, (name, after))
                text = text.replace(after, before, 1)
            self.assertEqual(text.encode(), c.retained_bytes(name))

    def test_actual_new_launchers_bind_the_complete_derivation(self):
        for name in ("worker", "package", "qualify"):
            self.assertEqual((ROOT / c.PLATFORM / (name + ".py")).read_bytes(), c.launcher(name))

    def test_native_worker_and_package_command_asts_remain_exact(self):
        for name in ("worker", "package"):
            self.assertEqual(calls(c.retained_bytes(name)), calls(c.derived_source(name)))

    def test_qualifier_commands_only_select_the_new_namespace(self):
        actual = c.derived_source("qualify").replace(b"worker_ingress_current_graph_v13",
                                                    b"worker_ingress_graph_v10")
        self.assertEqual(calls(c.retained_bytes("qualify")), calls(actual))
        self.assertIn(b"feature/chain-worker-current-graph-v13-qualified", c.derived_source("qualify"))
        self.assertNotIn(b"feature/chain-worker-current-graph-v11-qualified", c.derived_source("qualify"))

    def test_original_native_helpers_counts_and_deadlines_remain_exact(self):
        def functions(raw):
            return {n.name: ast.dump(n, include_attributes=False) for n in ast.parse(raw).body
                    if isinstance(n, ast.FunctionDef)}
        old, new = functions(c.retained_bytes("worker")), functions(c.derived_source("worker"))
        for name in ("cargo_arguments", "built_artifacts", "inspect", "command_gate", "main"):
            self.assertEqual(old[name], new[name])
        self.assertEqual(c.COUNTS, {"reference": dict(zip(c.SUITES, (390, 5, 5))),
                                   "candidate": dict(zip(c.SUITES, (458, 5, 5)))})
        self.assertEqual(c.DEADLINES, dict(zip(c.SUITES, (1200, 60, 60))))
        self.assertIs(c._retained_compare, retained.compare)
        self.assertEqual(c.DONOR, "d7624f818394c5d365f5d610dbd125396aa3cf7d")

    def test_actual_current_old_worker_and_lock_refusals_are_preserved(self):
        with self.assertRaisesRegex(ValueError, "Complete original Worker or its retained tests changed"):
            c.original.bind_original_worker(ROOT)
        with self.assertRaisesRegex(ValueError, "Original Worker source changed"):
            c.transform.preview(ROOT)
        with tempfile.TemporaryDirectory(prefix="worker-v13-old-lock-") as directory:
            donor = Path(directory)
            for name in private.ORIGINALS:
                raw = subprocess.check_output(["git", "show", c.DONOR + ":" + name], cwd=ROOT)
                path = donor / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            (donor / "trillionnium/Cargo.lock").write_bytes((ROOT / "trillionnium/Cargo.lock").read_bytes())
            with self.assertRaisesRegex(ValueError, "Original Cargo lock changed"):
                private._admit_originals(donor)

    def test_current_actual_cargo_graph_uses_the_distinct_v49_authority(self):
        admitted = graph.admit_reference(ROOT)
        self.assertEqual(admitted["schema"], c.GRAPH_SCHEMA)
        self.assertEqual(admitted["workspace_members"], 29)
        self.assertFalse(admitted["worker_candidate_features_enabled"])
        from scripts.ci import hia_exact_ci_graph_v42 as old_graph
        with self.assertRaises(ValueError):
            old_graph.admit(ROOT)
        # This working-tree control does not invent clean tracked-reader admission.
        tracked = subprocess.check_output(["git", "ls-tree", "HEAD", "--", c.compat.CURRENT_INPUTS], cwd=ROOT)
        if tracked:
            self.assertEqual(c.current_graph(ROOT)[0], admitted)
        else:
            with self.assertRaisesRegex(ValueError, "unique tracked Git blob"):
                c.current_graph(ROOT)

    def test_exact_v8_v42_pair_rejects_all_earlier_graphs(self):
        for graph_schema, profile in c.compat.PROFILES.items():
            prepared = {"schema": profile["input_schema"], "workspace_members": 29,
                "producer_graph": {"schema": graph_schema, "workspace_members": 29, "registry_packages": 162},
                "producer_metadata": {"schema": profile["metadata_schema"], "workspace_members": 29,
                    "active_registry_packages": 157, "native_feature_default_enabled": False}}
            if graph_schema == c.GRAPH_SCHEMA:
                prepared["producer_graph"].update(worker_candidate_features_enabled=False,
                    worker_feature_declarations=c.compat.WORKER_FEATURE_DECLARATIONS)
                prepared["producer_metadata"].update(worker_candidate_features_enabled=False,
                    actual_inactive_feature_declarations={"v49": c.compat.WORKER_METADATA_DECLARATIONS})
                self.assertEqual(c.require_current_inputs(prepared)["input_schema"], c.INPUT_SCHEMA)
            else:
                with self.assertRaises(ValueError):
                    c.require_current_inputs(prepared)

    def test_selected_metadata_has_no_default_projection_entry(self):
        self.assertFalse(hasattr(c, "project_worker_selection"))
        self.assertFalse(hasattr(c, "rebase_metadata"))
        self.assertFalse(hasattr(c, "validate_worker_metadata"))
        source = (ROOT / c.PLATFORM / "graph.py").read_text()
        self.assertIn('commands.run("current-v13-default-workspace-admission", default_argv,', source)
        self.assertIn('env=env, cwd=producer / "trillionnium", timeout=60)', source)
        self.assertIn('validate_metadata(producer, current, default, env["CARGO_HOME"])', source)
        self.assertNotIn("transform.preview", source)

    def test_original_transform_program_executes_only_in_its_genuine_donor(self):
        self.assertEqual(c.DONOR_TRANSFORM_PROGRAM, previous.DONOR_TRANSFORM_PROGRAM)
        self.assertIn("transform.preview(root)", c.DONOR_TRANSFORM_PROGRAM)
        self.assertIn("transform.inverse(selected, root)", c.DONOR_TRANSFORM_PROGRAM)
        self.assertIn("transform.ROOT != root", c.DONOR_TRANSFORM_PROGRAM)
        source = c.derived_source("package")
        self.assertIn(b"c.preview_from_donor(c.ROOT, donor, output", source)
        self.assertNotIn(b"transform.preview(c.ROOT)", source)

    def test_no_original_module_globals_are_patched(self):
        tree = ast.parse((ROOT / c.PLATFORM / "contract.py").read_bytes())
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):
                self.fail("New contract writes an imported attribute: " + ast.unparse(node))

    def test_complete_worker_and_type_git_rosters_match_both_explicit_source_domains(self):
        def entries(head):
            raw = subprocess.check_output(["git", "--no-replace-objects", "ls-tree", "-r", "-z",
                head, "--", "trillionnium/crates/trnm-worker-agent", "trillionnium/crates/trnm-types"],
                cwd=ROOT, timeout=60)
            result = {}
            for row in raw.split(b"\0"):
                if row:
                    header, name = row.split(b"\t", 1)
                    mode, kind, blob = header.decode().split()
                    self.assertEqual(kind, "blob")
                    result[name.decode()] = {"mode": mode, "blob": blob}
            return result
        old, actual = entries(c.DONOR), entries("HEAD")
        self.assertEqual(c.worker_entry_binding(old, actual), {"donor": old, "current": actual})
        self.assertEqual((len(old), len(actual)), (301, 306))
        from hia.platform.worker_ingress_current_graph_v12 import contract as v12
        with self.assertRaises(ValueError):
            v12.worker_entry_binding(old, actual)
        for name in ("trillionnium/crates/trnm-worker-agent/src/main.rs",
                     "trillionnium/crates/trnm-types/src/lib.rs"):
            changed = copy.deepcopy(actual)
            changed[name]["blob"] = "0" * 40
            with self.subTest(source=name), self.assertRaises(ValueError):
                c.worker_entry_binding(old, changed)
        for name in (next(iter(old)), "trillionnium/crates/trnm-worker-agent/unreviewed.rs"):
            changed = dict(actual)
            if name in changed:
                del changed[name]
            else:
                changed[name] = {"mode": "100644", "blob": "0" * 40}
            with self.subTest(roster=name), self.assertRaises(ValueError):
                c.worker_entry_binding(old, changed)

    def test_incomplete_or_numeric_worker_git_rosters_refuse(self):
        values = {"trillionnium/crates/trnm-worker-agent/a": {"mode": "100644", "blob": "a", "size": 1},
                  "trillionnium/crates/trnm-types/a": {"mode": "100644", "blob": "b", "size": 0}}
        for altered in ({}, {next(iter(values)): next(iter(values.values()))},
                        {**values, "trillionnium/crates/trnm-types/a": {"mode": "100644", "blob": "b", "size": False}},
                        {**values, 1: "bad"}):
            with self.subTest(altered=altered), self.assertRaises(ValueError):
                c.worker_entry_binding(values, altered)

    def test_both_outer_native_command_rosters_remain_distinct_and_exact(self):
        paths = (("scripts/ci/run_worker_current_graph_v10.py",
                  "scripts/ci/run_current_profile_v49_worker_current_v13.py", "worker_ingress_graph_v10"),
                 ("scripts/ci/run_worker_current_graph_v11.py",
                  "scripts/ci/run_worker_current_graph_v13.py", "worker_ingress_graph_v11"))
        counts = []
        for old, new, module in paths:
            actual = (ROOT / new).read_bytes().replace(b"worker_ingress_current_graph_v13", module.encode())
            before = calls((ROOT / old).read_bytes(), "inputs")
            self.assertEqual(before, calls(actual, "inputs"))
            counts.append(len(before))
        self.assertEqual(counts, [1, 2])


class MetadataPairControls(unittest.TestCase):
    """Small synthetic JSON fixtures exercise refusal, not genuine graph admission."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="worker-v13-metadata-")
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.producer, self.candidate = self.base / "producer", self.base / "candidate"
        self.producer.mkdir()
        self.candidate.mkdir()
        self.default = self.fixture(self.producer, selected=False)
        self.selected = self.fixture(self.candidate, selected=True)

    def fixture(self, root, *, selected):
        regular = [{"name": name, "kind": None, "source": "declared-registry",
                    "req": requirement, "features": [], "optional": False,
                    "uses_default_features": True, "target": None, "rename": None, "registry": None}
                   for name, requirement in (("hex", "^0.4"), ("sha2", "^0.10"))]
        packages = []
        for name in (graph.WORKER, "fixture-local-dependency", "hex", "sha2"):
            local = name not in ("hex", "sha2")
            directory = root / "trillionnium/crates" / name if local else self.base / "registry" / name
            identifier = "path+" + directory.as_uri() + "#0.1.0" if local else "registry+fixture#" + name + "@0.1.0"
            packages.append({"name": name, "version": "0.1.0", "source": None if local else "registry+fixture",
                "id": identifier, "manifest_path": str(directory / "Cargo.toml"),
                "features": {"retained-inactive-feature": []},
                "dependencies": copy.deepcopy(regular) if name == graph.WORKER else [],
                "targets": [{"name": name, "kind": ["bin"], "crate_types": ["bin"],
                    "src_path": str(directory / "src/main.rs"), "test": True}],
                "metadata": {"fixture_only": True, "production_activation": False}})
        ids = {row["name"]: row["id"] for row in packages}
        nodes = [{"id": row["id"], "dependencies": [ids["hex"], ids["sha2"]] if row["name"] == graph.WORKER else [],
            "deps": [{"name": name, "pkg": ids[name], "dep_kinds": [{"kind": None, "target": None}]}
                     for name in ("hex", "sha2")] if row["name"] == graph.WORKER else [],
            "features": []} for row in packages]
        if selected:
            worker = packages[0]
            worker["features"].update({graph.FEATURE: [], graph.PRIVATE_FEATURE: []})
            worker["targets"].insert(0, {"kind": ["lib"], "crate_types": ["lib"],
                "name": "trnm_worker_private_submission_v6",
                "src_path": str(root / c.transform.WORKER / "src/private_submission_v6.rs"),
                "edition": "2021", "doc": True, "doctest": False, "test": False})
            worker["dependencies"] += [{**row, "kind": "build"} for row in copy.deepcopy(regular)]
            nodes[0]["features"] = [graph.FEATURE]
            for edge in nodes[0]["deps"]:
                edge["dep_kinds"].append({"kind": "build", "target": None})
        return {"version": 1, "workspace_root": str(root / "trillionnium"),
            "target_directory": str(self.base / "shared-target"),
            "workspace_members": [row["id"] for row in packages[:2]],
            "workspace_default_members": [row["id"] for row in packages[:2]],
            "packages": packages, "metadata": None, "resolve": {"root": None, "nodes": nodes}}

    def reject(self):
        with self.assertRaises(ValueError):
            graph.compare_metadata(self.default, self.selected, self.producer, self.candidate)

    def test_exact_synthetic_pair_keeps_default_and_selected_roles_separate(self):
        before = copy.deepcopy((self.default, self.selected))
        observed = graph.compare_metadata(self.default, self.selected, self.producer, self.candidate)
        self.assertTrue(observed["complete_json_equal_after_checked_worker_and_path_differences"])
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
        self.temporary = tempfile.TemporaryDirectory(prefix="worker-v13-documents-")
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.producer, self.candidate = self.base / "producer", self.base / "candidate"
        self.graph = graph.admit_reference(ROOT)
        self.documents = {name: (ROOT / name).read_bytes() for name in self.graph["producer_manifests"]}
        self.selected = selected_manifest(self.documents[graph.MANIFEST])
        for root in (self.producer, self.candidate):
            for name, raw in self.documents.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(self.selected if root == self.candidate and name == graph.MANIFEST else raw)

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
