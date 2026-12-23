#!/usr/bin/env python3
"""V14 source and complete metadata refusal controls; no native qualification."""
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
from hia.platform.worker_ingress_current_graph_v14 import contract as c, graph, source_bridge as bridge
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
        self.assertIn(b"from hia.platform.worker_ingress_current_graph_v14 import checkout",
                      c.derived_source("qualify"))
        for name in ("run_worker_current_graph_v14.py", "run_current_profile_v49_worker_current_v14.py"):
            self.assertIn('and observed["current_v49_checkout_intervals_verified"] is True',
                          (ROOT / "scripts/ci" / name).read_text())

    def test_frozen_v10_v11_and_current_v49_sources_keep_exact_bytes(self):
        self.assertEqual(len(c.retained_context()), 41)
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
        actual = c.derived_source("qualify").replace(b"worker_ingress_current_graph_v14",
                                                    b"worker_ingress_graph_v10")
        self.assertEqual(calls(c.retained_bytes("qualify")), calls(actual))
        self.assertIn(b"feature/chain-worker-current-graph-v14-qualified", c.derived_source("qualify"))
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
        with tempfile.TemporaryDirectory(prefix="worker-v14-old-lock-") as directory:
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
        self.assertIn('commands.run("current-v14-default-workspace-admission", default_argv,', source)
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
                  "scripts/ci/run_current_profile_v49_worker_current_v14.py", "worker_ingress_graph_v10"),
                 ("scripts/ci/run_worker_current_graph_v11.py",
                  "scripts/ci/run_worker_current_graph_v14.py", "worker_ingress_graph_v11"))
        counts = []
        for old, new, module in paths:
            actual = (ROOT / new).read_bytes().replace(b"worker_ingress_current_graph_v14", module.encode())
            before = calls((ROOT / old).read_bytes(), "inputs")
            self.assertEqual(before, calls(actual, "inputs"))
            counts.append(len(before))
        self.assertEqual(counts, [1, 2])


class WorkflowScopeControls(unittest.TestCase):
    HEAD = "8eafe632e77abc78cd74b3a7b92bc56de27a3c82"
    WORKFLOW = ".github/workflows/worker-current-graph-v11.yml"

    def test_v11_archive_and_all_previous_component_files_equal_genuine_git_bytes(self):
        import hia_workflow_source_scope_v42 as historical
        archive = ROOT / historical.ARCHIVE_ROOT / Path(self.WORKFLOW).name
        raw = historical.git(ROOT, "show", self.HEAD + ":" + self.WORKFLOW)
        self.assertEqual(archive.read_bytes(), raw)
        self.assertEqual(historical.blob(raw), "50dcfea9ebc40391a8757ac47bd0d4c1da08055e")
        for name in c.RETAINED_CONTEXT_FILES:
            if "worker_ingress_graph_v11/" in name or name.endswith("worker_current_graph_v11.py"):
                with self.subTest(source=name):
                    self.assertEqual((ROOT / name).read_bytes(),
                                     historical.git(ROOT, "show", self.HEAD + ":" + name))

    def test_v11_historical_wrapper_uses_real_8eafe_and_does_not_trigger_on_current_push(self):
        import hia_workflow_source_scope_v42 as historical
        header, jobs = historical.jobs((ROOT / self.WORKFLOW).read_bytes())
        self.assertIn("on:\n  workflow_dispatch:\n", header)
        self.assertNotIn("  push:", header)
        self.assertEqual(set(jobs), {"historical-complete-worker-current-v41"})
        body = next(iter(jobs.values()))
        self.assertIn("      EXPECTED_HEAD: " + self.HEAD + "\n", body)
        self.assertIn("scripts/ci/run_worker_current_graph_v11.py", body)
        self.assertIn("scripts/ci/hia_exact_ci_inputs_v41.py prepare", body)
        self.assertEqual(body.count("--phase before"), 1)
        self.assertEqual(body.count("--phase after"), 1)

    def test_both_current_jobs_keep_separate_native_commands_and_actual_v42_inputs(self):
        import hia_current_workflow_v50 as routing
        import hia_workflow_source_scope_v42 as historical
        jobs = historical.jobs((ROOT / routing.WORKFLOW).read_bytes())[1]
        for name, driver in (("v50-complete-worker-current-graph-v10", "run_current_profile_v49_worker_current_v14.py"),
                             ("v50-complete-worker-current-v41", "run_worker_current_graph_v14.py")):
            with self.subTest(job=name):
                body = jobs[name]
                self.assertIn("scripts/ci/" + driver, body)
                self.assertIn("scripts/ci/hia_exact_ci_inputs_v49.py prepare", body)
                self.assertIn("scripts/ci/hia_exact_ci_inputs_v49.py archive", body)
                self.assertIn("    needs: " + routing.SOURCE_JOB + "\n", body)
                self.assertIn("      EXPECTED_HEAD: ${{ github.sha }}\n", body)
                self.assertIn("timeout-minutes: 240", body)
                self.assertIn("ref: " + c.DONOR, body)
                self.assertIn("ref: f33d8da316de8fdf27b504371f1a5310997ff548", body)
                self.assertEqual(body.count("--phase before"), 1)
                self.assertEqual(body.count("--phase after"), 1)

    def test_current_v12_loader_binds_the_complete_current_source_relation(self):
        path = ROOT / "scripts/ci/run_worker_current_graph_v14.py"
        function = next(node for node in ast.parse(path.read_bytes()).body
                        if isinstance(node, ast.FunctionDef) and node.name == "load_inputs")
        selected = [node for node in ast.walk(function) if isinstance(node, ast.Call)
                    and ast.unparse(node.func) == "current_profile.load_inputs"]
        self.assertEqual(len(selected), 1)
        self.assertEqual([ast.unparse(arg) for arg in selected[0].args],
                         ["'worker-current-v12'", "path", "ROOT", "expected_head"])

    def test_missing_current_job_or_new_source_cannot_hide_outside_the_catalog(self):
        import hia_current_profile_v50 as source
        import hia_current_workflow_v50 as routing
        original = routing.reviewed_catalog(ROOT)
        variations = []
        for key in ("v50-complete-worker-current-graph-v10", "v50-complete-worker-current-v41"):
            changed = copy.deepcopy(original)
            del changed["jobs"][key]
            variations.append(changed)
            changed = copy.deepcopy(original)
            changed["jobs"][key]["retained_job"] = "unreviewed-native-command"
            variations.append(changed)
        for key in ("worker-current-v12", "worker-current-v42"):
            changed = copy.deepcopy(original)
            del changed["profiles"][key]
            variations.append(changed)
            changed = copy.deepcopy(original)
            changed["profiles"][key]["extra_source_files"] = []
            variations.append(changed)
            files = source.source_files(key, ROOT)
            self.assertIn(c.PLATFORM + "source_roles.py", files)
            self.assertIn(c.PLATFORM + "source_migration.json", files)
            self.assertIn("scripts/ci/hia_current_profile_v50.py", files)
            self.assertIn(routing.WORKFLOW, files)
        regular = source.regular
        for index, changed in enumerate(variations):
            def read(root, name):
                raw, mode = regular(root, name)
                return (json.dumps(changed).encode(), mode) if name == source.CATALOG else (raw, mode)
            with self.subTest(variation=index), patch.object(source, "regular", side_effect=read), self.assertRaises(ValueError):
                routing.reviewed_catalog(ROOT)


class IntervalControls(unittest.TestCase):
    def report(self, role):
        return {"suites": {name: {"roster": bridge.required_roster(role, name)} for name in c.SUITES},
                "actual_context": {"head": "actual-" + role}, "current_v49_metadata": {
            "schema": graph.SCHEMA, "role": role, "through_end_verified": True,
            "workspace_members": 29, "actual_phase_context": {"head": "actual-" + role},
            "candidate_metadata_relabelled_as_default": False,
            "selected_comparison": None if role == "reference" else {"actual": "paired"}}}

    def test_only_closed_both_role_intervals_enter_original_runtime_comparison(self):
        with patch.object(c, "compare_current_rosters", return_value={}) as compare:
            result = c.compare(self.report("reference"), self.report("candidate"),
                               bridge.document("test_names.json")["legacy_candidate_additions"])
            self.assertIs(result["current_v49_metadata_intervals_verified"], True)
            compare.assert_called_once()

    def test_missing_failed_string_numeric_or_swapped_metadata_never_enters_runtime_compare(self):
        for role in ("reference", "candidate"):
            for key, values in (
                ("through_end_verified", (False, None, "true", 1)),
                ("workspace_members", (True, "29", 29.0)),
                ("candidate_metadata_relabelled_as_default", (True, None, 0, "false")),
                ("schema", (None, "trnm.worker-current-v42-metadata-pair.v42")),
                ("role", (None, "candidate" if role == "reference" else "reference")),
                ("actual_phase_context", ({"head": "foreign"},)),
            ):
                for value in values:
                    phases = {name: self.report(name) for name in ("reference", "candidate")}
                    phases[role]["current_v49_metadata"][key] = value
                    with self.subTest(role=role, key=key, value=value), patch.object(c, "compare_current_rosters") as compare:
                        with self.assertRaises(ValueError):
                            c.compare(phases["reference"], phases["candidate"], [])
                        compare.assert_not_called()
        with patch.object(c, "compare_current_rosters") as compare:
            with self.assertRaises(ValueError):
                c.compare({}, {}, [])
            compare.assert_not_called()

    def test_false_default_or_missing_selected_comparison_refuses(self):
        for role, value in (("reference", {}), ("candidate", None)):
            phases = {name: self.report(name) for name in ("reference", "candidate")}
            phases[role]["current_v49_metadata"]["selected_comparison"] = value
            with self.subTest(role=role), self.assertRaises(ValueError):
                c.compare(phases["reference"], phases["candidate"], [])


class MetadataPairControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="worker-v14-metadata-")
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

    def test_complete_pair_checks_two_markers_library_and_both_build_edges_without_projection(self):
        before = copy.deepcopy((self.default, self.selected))
        observed = graph.compare_metadata(self.default, self.selected, self.producer, self.candidate)
        self.assertIs(observed["complete_json_equal_after_checked_worker_and_path_differences"], True)
        self.assertIs(observed["candidate_metadata_relabelled_as_default"], False)
        self.assertIs(observed["candidate_metadata_passed_to_default_reader"], False)
        self.assertEqual(observed["empty_declared_features"], sorted((graph.FEATURE, graph.PRIVATE_FEATURE)))
        self.assertEqual(observed["added_build_dependencies"], ["hex", "sha2"])
        self.assertEqual(before, (self.default, self.selected))

    def test_missing_or_forwarding_either_candidate_feature_refuses(self):
        for name in (graph.FEATURE, graph.PRIVATE_FEATURE):
            for value in (None, ["retained-inactive-feature"], False, {}):
                self.selected = self.fixture(self.candidate, selected=True)
                if value is None:
                    self.selected["packages"][0]["features"].pop(name)
                else:
                    self.selected["packages"][0]["features"][name] = value
                with self.subTest(name=name, value=value):
                    self.reject()

    def test_default_cannot_already_declare_any_selected_marker(self):
        for name in (graph.FEATURE, graph.PRIVATE_FEATURE):
            self.default = self.fixture(self.producer, selected=False)
            self.default["packages"][0]["features"][name] = []
            with self.subTest(name=name):
                self.reject()

    def test_target_missing_extra_field_foreign_path_duplicate_and_boolean_coercion_refuse(self):
        variations = [lambda w: w["targets"].pop(0),
                      lambda w: w["targets"].append(copy.deepcopy(w["targets"][0])),
                      lambda w: w["targets"][0].update(extra="unreviewed"),
                      lambda w: w["targets"][0].update(src_path=str(self.producer / "escape.rs"))]
        for key, values in (("doc", (1, False, None)), ("doctest", (0, True, None)),
                            ("test", (0, True, None)), ("edition", (2021, "2024"))):
            for value in values:
                variations.append(lambda w, key=key, value=value: w["targets"][0].update({key: value}))
        for index, change in enumerate(variations):
            self.selected = self.fixture(self.candidate, selected=True)
            change(self.selected["packages"][0])
            with self.subTest(variation=index):
                self.reject()

    def test_missing_altered_duplicate_or_extra_build_dependency_refuses(self):
        variations = [lambda w: w["dependencies"].pop(),
            lambda w: w["dependencies"].append(copy.deepcopy(w["dependencies"][-1])),
            lambda w: w["dependencies"][-1].update(req="^9"),
            lambda w: w["dependencies"][-1].update(optional=0),
            lambda w: w["dependencies"][-1].update(target="cfg(unix)"),
            lambda w: w["dependencies"].append({**w["dependencies"][0], "name": "new"})]
        for index, change in enumerate(variations):
            self.selected = self.fixture(self.candidate, selected=True)
            change(self.selected["packages"][0])
            with self.subTest(variation=index):
                self.reject()

    def test_resolved_build_edges_cannot_be_missing_duplicated_conditional_or_repointed(self):
        variations = [lambda n: n["deps"][0]["dep_kinds"].pop(),
            lambda n: n["deps"][0]["dep_kinds"].append({"kind": "build", "target": None}),
            lambda n: n["deps"][0]["dep_kinds"][-1].update(target="cfg(unix)"),
            lambda n: n["deps"][0].update(pkg=n["deps"][1]["pkg"]),
            lambda n: n["deps"].append(copy.deepcopy(n["deps"][0]))]
        for index, change in enumerate(variations):
            self.selected = self.fixture(self.candidate, selected=True)
            change(self.selected["resolve"]["nodes"][0])
            with self.subTest(variation=index):
                self.reject()

    def test_exact_resolved_selection_cannot_omit_or_activate_another_feature(self):
        for value in ([], [graph.PRIVATE_FEATURE], [graph.FEATURE, graph.FEATURE],
                      [graph.FEATURE, graph.PRIVATE_FEATURE], [graph.FEATURE, "unreviewed"]):
            self.selected["resolve"]["nodes"][0]["features"] = value
            with self.subTest(value=value):
                self.reject()

    def test_entire_other_metadata_rosters_unknown_fields_paths_and_types_are_compared(self):
        variations = [lambda d: d.update(new_unchecked_field=True),
            lambda d: d.update(version=True),
            lambda d: d.update(target_directory=str(self.base / "different")),
            lambda d: d["packages"][1]["metadata"].update(production_activation=0),
            lambda d: d["packages"][1]["features"].update(new=[]),
            lambda d: d["resolve"]["nodes"][1]["features"].append("retained-inactive-feature"),
            lambda d: d["packages"].append(copy.deepcopy(d["packages"][0])),
            lambda d: d["resolve"]["nodes"].append(copy.deepcopy(d["resolve"]["nodes"][0])),
            lambda d: d["resolve"]["nodes"].pop(),
            lambda d: d["packages"][0].update(id=self.default["packages"][0]["id"]),
            lambda d: d["packages"][1]["targets"][0].pop("test")]
        for index, change in enumerate(variations):
            self.selected = self.fixture(self.candidate, selected=True)
            change(self.selected)
            with self.subTest(variation=index):
                self.reject()


class ManifestPairControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="worker-v14-documents-")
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

    def reject(self, expected=None):
        with self.assertRaises(ValueError):
            graph.document_pair(self.producer, self.candidate, self.graph,
                                self.selected if expected is None else expected)

    def test_real_manifest_shape_with_exact_candidate_delta_binds_every_document(self):
        self.assertEqual(len(self.documents), 31)
        self.assertIn(graph.LOCK, self.graph["producer_manifests"])
        observed = graph.document_pair(self.producer, self.candidate, self.graph, self.selected)
        self.assertEqual(set(observed), set(self.documents))
        self.assertEqual(observed[graph.LOCK], self.graph["producer_lock"])

    def test_every_candidate_manifest_and_lock_must_match_actual_admitted_bytes(self):
        for name in self.documents:
            path = self.candidate / name
            before = path.read_bytes()
            path.write_bytes(before + b"# unrelated change\n")
            with self.subTest(path=name):
                self.reject()
            path.write_bytes(before)

    def test_actual_producer_manifest_interval_cannot_change(self):
        (self.producer / graph.MANIFEST).write_bytes(self.documents[graph.MANIFEST] + b"#changed\n")
        self.reject()

    def test_manifest_requires_both_empty_markers_lib_target_and_exact_build_dependencies(self):
        variants = [self.selected.replace((graph.PRIVATE_FEATURE + " = []\n").encode(), b""),
            self.selected.replace((graph.FEATURE + " = []").encode(),
                                 (graph.FEATURE + ' = ["other"]').encode()),
            self.selected.replace(b"test = false", b"test = 0"),
            self.selected.replace(b"test = false", b"test = true"),
            self.selected.replace(b'sha2 = "0.10"', b'sha2 = "9.0"'),
            self.selected + b'unreviewed = "1"\n']
        for index, raw in enumerate(variants):
            (self.candidate / graph.MANIFEST).write_bytes(raw)
            with self.subTest(variation=index):
                self.reject(raw)

    def test_missing_lock_or_worker_and_escaped_source_paths_refuse(self):
        original = copy.deepcopy(self.graph)
        for change in (lambda g: g.pop("producer_lock"),
                       lambda g: g["producer_manifests"].pop(graph.LOCK),
                       lambda g: g.update(producer_lock=graph.identity(b"foreign lock")),
                       lambda g: g["producer_manifests"].pop(graph.MANIFEST),
                       lambda g: g["producer_manifests"].update({"../escaped": graph.identity(b"")})):
            self.graph = copy.deepcopy(original)
            change(self.graph)
            self.reject()

    def test_candidate_symlink_is_refused_before_content_admission(self):
        path = self.candidate / graph.MANIFEST
        path.unlink()
        path.symlink_to(self.producer / graph.MANIFEST)
        self.reject()


class SourceMigrationControls(unittest.TestCase):
    """Captured source bytes exercise relations; no native execution is inferred."""

    @classmethod
    def setUpClass(cls):
        import lzma
        raw = (ROOT / c.PLATFORM / "legacy_payload.json.xz").read_bytes()
        size, digest = bridge.PINS["legacy_payload.json.xz"]
        if bridge.identity(raw) != {"bytes": size, "sha256": digest}:
            raise ValueError("Genuine donor fixture changed")
        cls.fixture = json.loads(lzma.decompress(raw))
        cls.payload = {n: bytes.fromhex(v) for n, v in cls.fixture["payload_hex"].items()}
        cls.pins = bridge.document("source_migration.json")
        cls.temporary = tempfile.TemporaryDirectory(prefix="v14-source-fixture-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.donor = Path(cls.temporary.name)
        for n, v in cls.fixture["inverse_inputs_hex"].items():
            p = cls.donor / n
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(bytes.fromhex(v))
        for n in cls.pins["originals"]:
            raw = bridge.splice((ROOT / n).read_bytes(), cls.pins["original_edits"][n], inverse=True)
            p = cls.donor / n
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(raw)
        cls.selected = bridge.migrate(cls.payload, cls.donor, ROOT)

    def test_complete_current_source_and_fourteen_changes_are_bound(self):
        self.assertEqual(len(bridge.source_binding(ROOT, "current")), 306)
        self.assertEqual(len(self.pins["changed"]), 14)
        self.assertEqual(sum(v["donor"] is None for v in self.pins["changed"].values()), 5)
        self.assertFalse(self.pins["native_execution_qualified"])
        self.assertFalse(self.fixture["native_execution_qualified"])
        self.assertEqual(self.fixture["source_commit"], c.DONOR)

    def test_23_source_roundtrip_recovers_both_seven_original_domains(self):
        self.assertEqual(len(self.selected), 23)
        self.assertEqual(bridge.inverse(self.selected, self.donor, ROOT),
                         {n: (ROOT / n).read_bytes() for n in c.transform.ORIGINALS})
        legacy = {n: bridge.splice(v, self.pins["selected_edits"].get(n, []), inverse=True)
                  for n, v in self.selected.items()}
        self.assertEqual(legacy, self.payload)
        self.assertEqual(c.transform.inverse(legacy, self.donor),
                         {n: (self.donor / n).read_bytes() for n in c.transform.ORIGINALS})
        with self.assertRaises(ValueError):
            c.transform.inverse(self.selected, self.donor)


    def test_each_selected_file_mutation_missing_or_extra_path_refuses(self):
        for name in self.selected:
            altered = dict(self.selected)
            altered[name] += b"\n"
            with self.subTest(source=name), self.assertRaises(ValueError):
                bridge.inverse(altered, self.donor, ROOT)
        for altered in ({}, {**self.selected, "unreviewed": b""}):
            with self.assertRaises(ValueError):
                bridge.inverse(altered, self.donor, ROOT)

    def test_changed_donor_original_cannot_hide_behind_current_pins(self):
        path = self.donor / c.transform.ORIGINALS[0]
        original = path.read_bytes()
        try:
            path.write_bytes(original + b"\n")
            with self.assertRaises(ValueError):
                bridge.inverse(self.selected, self.donor, ROOT)
        finally:
            path.write_bytes(original)

    def test_exact_splices_reject_wrong_bytes_offsets_and_types(self):
        for offset, before in ((True, "a"), (3, ""), (0, "z")):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                bridge.splice(b"a", [{"before_offset": offset, "after_offset": 0,
                                      "before": before, "after": "b"}])

    def test_fresh_package_binds_distinct_complete_payload_domains(self):
        old, current = (self.pins[n + "_candidate_sources"] for n in ("legacy", "current"))
        self.assertTrue(bridge.package_relation(current, old))
        self.assertNotEqual(current, old)
        for left, right in ((old, old), (current, current), ({}, old)):
            with self.assertRaises(ValueError):
                bridge.package_relation(left, right)


    def test_exact_complete_test_names_are_required_beyond_counts(self):
        data = bridge.document("test_names.json")
        self.assertEqual(len(data["historical_original"]["trnm-worker-agent"]), 390)
        self.assertEqual(len(data["shared_current_additions"]), 17)
        self.assertEqual(len(data["legacy_candidate_additions"]), 68)
        for role, total in (("reference", 407), ("candidate", 475)):
            actual = bridge.required_roster(role, "trnm-worker-agent")
            self.assertEqual(len(actual), total)
            self.assertTrue(set(data["historical_original"]["trnm-worker-agent"]) <= set(actual))
            self.assertTrue(set(data["shared_current_additions"]) <= set(actual))
            self.assertFalse(set(data["decisions_only_excluded"]) & set(actual))
            self.assertTrue(bridge.require_roster(actual, role, "trnm-worker-agent"))
            for changed in (actual[:-1], actual + [actual[-1]], list(reversed(actual)),
                            sorted(actual[:-1] + ["unreviewed::same_count"])):
                with self.subTest(role=role), self.assertRaises(ValueError):
                    bridge.require_roster(changed, role, "trnm-worker-agent")

    def test_complete_getter_catalogue_and_ten_helper_deltas_are_explicit(self):
        cat = self.pins["genuine_donor_catalogue"]
        self.assertEqual((len(cat["native_sources"]), len(cat["transform_sources"])), (756, 250))
        self.assertEqual(len(self.pins["retained_helper_deltas"]), 10)
        for name, row in self.pins["retained_helper_deltas"].items():
            self.assertEqual(bridge.identity((ROOT / name).read_bytes()), row["current"])
            self.assertNotEqual(row["donor"], row["current"])
        self.assertFalse(cat["native_execution_qualified"])

    def test_production_preview_always_uses_genuine_subprocess_not_fixture(self):
        raw = (ROOT / c.PLATFORM / "contract.py").read_text()
        node = next(n for n in ast.parse(raw).body
                    if isinstance(n, ast.FunctionDef) and n.name == "preview_from_donor")
        observed = ast.get_source_segment(raw, node)
        self.assertNotIn("legacy_payload", observed)
        self.assertIn("subprocess.run", observed)


    def test_selected_journal_is_whole_current_source_with_only_four_native_cfg_edits(self):
        current = (ROOT / bridge.JOURNAL_CURRENT).read_bytes()
        selected = self.selected[bridge.JOURNAL_SELECTED]
        cfg = b"#[cfg(any(test, not(worker_ingress_replace_v2_hia)))]\n"
        edits = (
            (b"use serde::{de::DeserializeOwned, Serialize};\n",
             b"use serde::de::DeserializeOwned;\n" + cfg + b"use serde::Serialize;\n"),
            (b"fn encode<T: Serialize>(records: &[T]) -> Result<Vec<u8>> {\n",
             cfg + b"fn encode<T: Serialize>(records: &[T]) -> Result<Vec<u8>> {\n"),
            (b"pub(crate) fn replace<T: Serialize>(\n",
             cfg + b"pub(crate) fn replace<T: Serialize>(\n"),
            (b"fn atomic_write(path: &Path, bytes: &[u8]) -> Result<()> {\n",
             cfg + b"fn atomic_write(path: &Path, bytes: &[u8]) -> Result<()> {\n"),
        )
        expected = current
        for before, after in edits:
            self.assertEqual(expected.count(before), 1)
            expected = expected.replace(before, after, 1)
        self.assertEqual(selected, expected)
        for before, after in reversed(edits):
            self.assertEqual(expected.count(after), 1)
            expected = expected.replace(after, before, 1)
        self.assertEqual(expected, current)
        marker = b"// Only task identities use this split."
        self.assertEqual(selected[selected.index(marker):], current[current.index(marker):])
        self.assertEqual(bridge.bind_current_journal(self.selected, ROOT), {
            "schema": "trnm.worker-current-journal-native-cfg-binding.v1",
            "current": bridge.identity(current), "selected": bridge.identity(selected),
            "whole_current_source_preserved": True, "native_execution_qualified": False,
        })

    def test_selected_runtime_route_carries_all_three_original_directory_sync_tests(self):
        selected_main = self.selected[c.transform.WORKER + "src/main.rs"]
        route = (b"#[cfg(not(worker_ingress_replace_v2_hia))]\nmod worker_journal;\n"
                 b"#[cfg(worker_ingress_replace_v2_hia)]\n"
                 b'#[path = "worker_journal_cas_v2.rs"]\nmod worker_journal;\n')
        self.assertEqual(selected_main.count(route), 1)
        self.assertEqual(selected_main.count(
            b"pub(crate) fn next_task_id(state: &Path) -> Result<u64> {\n"
            b"    worker_journal::next_task_id(state)\n}\n"), 1)
        current = (ROOT / bridge.JOURNAL_CURRENT).read_bytes()
        selected = self.selected[bridge.JOURNAL_SELECTED]
        test_marker = b"#[cfg(test)]\nmod task_identity_directory_sync_tests {\n"
        self.assertEqual(selected[selected.index(test_marker):], current[current.index(test_marker):])
        names = (
            "later_identity_finishes_while_prior_directory_sync_is_pending",
            "prior_directory_sync_error_propagates_after_later_success",
            "rename_error_keeps_the_original_target_and_releases_the_guard",
        )
        for name in names:
            self.assertEqual(selected.count(("    #[test]\n    fn " + name + "() {").encode()), 1)
            full = "worker_journal::task_identity_directory_sync_tests::" + name
            for role in ("reference", "candidate"):
                self.assertIn(full, bridge.required_roster(role, "trnm-worker-agent"))

    def journal_regressions(self):
        raw = self.selected[bridge.JOURNAL_SELECTED]
        start = raw.index(b"// Only task identities use this split.")
        end = raw.index(b"pub(crate) fn next_task_id(", start)
        changes = {"legacy_selected": self.payload[bridge.JOURNAL_SELECTED],
                   "missing_production_helper": raw[:start] + raw[end:]}
        cfg = b"#[cfg(any(test, not(worker_ingress_replace_v2_hia)))]\n"
        helper = b"fn atomic_write(path: &Path, bytes: &[u8]) -> Result<()> {\n"
        self.assertEqual(raw.count(cfg + helper), 1)
        changes["missing_atomic_write_cfg"] = raw.replace(cfg + helper, helper, 1)
        changes["atomic_write_removed_from_test_build"] = raw.replace(
            cfg + helper, b"#[cfg(not(worker_ingress_replace_v2_hia))]\n" + helper, 1)
        changes["atomic_write_lint_exception"] = raw.replace(
            cfg + helper, cfg + b"#[allow(dead_code)]\n" + helper, 1)
        for name, before, after in (
            ("native_task_state_atomic_write",
             b"write_task_identity_snapshot(path, advanced.json(), guard, sync_directory)?;",
             b"atomic_write(path, advanced.json())?;"),
            ("rust_task_state_atomic_write",
             b"write_task_identity_snapshot(path, &bytes, guard, sync_directory)?;",
             b"atomic_write(path, &bytes)?;"),
            ("lock_held_during_directory_sync",
             b"            drop(guard);\n            sync_directory(&directory).map_err(anyhow::Error::from)",
             b"            let result = sync_directory(&directory).map_err(anyhow::Error::from);\n"
             b"            drop(guard);\n            result"),
        ):
            self.assertEqual(raw.count(before), 1)
            changes[name] = raw.replace(before, after, 1)
        names = (
            "later_identity_finishes_while_prior_directory_sync_is_pending",
            "prior_directory_sync_error_propagates_after_later_success",
            "rename_error_keeps_the_original_target_and_releases_the_guard",
        )
        for name in names:
            marker = ("    #[test]\n    fn " + name + "() {").encode()
            start = raw.index(marker)
            end = raw.find(b"    #[test]\n", start + len(marker))
            if end == -1:
                end = raw.rindex(b"\n}")
            changes["missing_" + name] = raw[:start] + raw[end:]
        return changes

    def test_selected_journal_regressions_refuse_even_if_payload_identity_is_rebound(self):
        document = bridge.document
        for fault, raw in self.journal_regressions().items():
            altered = {**self.selected, bridge.JOURNAL_SELECTED: raw}
            with self.subTest(fault=fault), self.assertRaisesRegex(ValueError, "selected journal"):
                bridge.bind_current_journal(altered, ROOT)
            forged = copy.deepcopy(self.pins)
            forged["current_candidate_sources"][bridge.JOURNAL_SELECTED] = bridge.identity(raw)

            def read(name):
                return forged if name == "source_migration.json" else document(name)

            with self.subTest(fault=fault, digest_rebound=True), patch.object(bridge, "document", side_effect=read):
                # The existing payload-digest predicate accepts this negative
                # fixture; the independent complete-current relation must refuse.
                bridge.payload_binding(altered, "current")
                with self.assertRaisesRegex(ValueError, "selected journal"):
                    bridge.inverse(altered, self.donor, ROOT)

    def test_migration_refuses_a_legacy_journal_even_with_matching_legacy_digest(self):
        forged = copy.deepcopy(self.pins)
        forged["selected_edits"][bridge.JOURNAL_SELECTED] = []
        forged["current_candidate_sources"][bridge.JOURNAL_SELECTED] = bridge.identity(
            self.payload[bridge.JOURNAL_SELECTED])
        document = bridge.document

        def read(name):
            return forged if name == "source_migration.json" else document(name)

        with patch.object(bridge, "document", side_effect=read):
            with self.assertRaisesRegex(ValueError, "selected journal"):
                bridge.migrate(self.payload, self.donor, ROOT)

    def test_current_journal_binding_refuses_donor_or_modified_current_bytes(self):
        current = (ROOT / bridge.JOURNAL_CURRENT).read_bytes()
        old = self.payload[bridge.JOURNAL_SELECTED]
        for before, after in reversed(bridge.JOURNAL_RETAINED_NATIVE_EDITS):
            self.assertEqual(old.count(after), 1)
            old = old.replace(after, before, 1)
        self.assertNotEqual(bridge.identity(old), bridge.identity(current))
        read_source = bridge.read_source
        for bad in (old, current + b"\n"):
            def read(root, name):
                return bad if name == bridge.JOURNAL_CURRENT else read_source(root, name)

            with self.subTest(source=bridge.identity(bad)), patch.object(bridge, "read_source", side_effect=read):
                with self.assertRaisesRegex(ValueError, "actual current journal source differs"):
                    bridge.bind_current_journal(self.selected, ROOT)


class OriginalSourceRoleControls(unittest.TestCase):
    """Source fixtures test admission and rendering, never native acceptance."""

    def setUp(self):
        self.roles = c.source_roles
        self.names, self.expected = self.roles.expected_sources()
        donor = {"root": "/source-fixture/donor", "head": c.DONOR, "role": "donor"}
        producer = {"root": "/source-fixture/producer", "head": "1" * 40, "role": "reference"}
        self.admission = {
            "donor_context": donor, "actual_context": producer,
            "donor_snapshot": {"context": donor, "sources": copy.deepcopy(self.expected["donor"])},
            "current_snapshot": {"context": producer, "sources": copy.deepcopy(self.expected["current"])},
            "frozen_private_admission": {"fixture": "source-controls-only"},
        }
        self.frozen = {"schema": self.roles.FROZEN_PACKAGE_SCHEMA,
                       "sources": copy.deepcopy(self.expected["donor"]),
                       "frozen_private_admission": copy.deepcopy(self.admission["frozen_private_admission"])}
        self.manifest = {
            "schema": self.roles.PACKAGE_SCHEMA,
            "original_source_roles": self.roles.admit(self.admission, self.frozen),
            "historical_sources": copy.deepcopy(self.expected["donor"]),
            "sources": copy.deepcopy(self.expected["current"]),
            "overwritten_reference_sources": copy.deepcopy(self.expected["current"]),
            "donor": copy.deepcopy(donor), "producer": copy.deepcopy(producer),
        }

    def renderer_fixture(self):
        from hia.platform.worker_ingress_consumer_v9 import package as retained_package
        result = copy.deepcopy(self.manifest)
        ident = {"bytes": 0, "sha256": "0" * 64}
        result.update(compiler_sha256="0" * 64, toolchain_commit="0" * 40,
            candidate_sources=bridge.document("source_migration.json")["current_candidate_sources"],
            native={"native_object_count": 49, "defined_globals": [],
                    "components": {role: {"defined_globals": []} for role in retained_package.ROLES}},
            native_members={role: [] for role in retained_package.ROLES},
            archives={role: {"path": role + ".hex", "hex": ident, "decoded": ident}
                      for role in retained_package.ROLES},
            scripts={role: {"path": role + ".ld", **ident} for role in retained_package.ROLES})
        return result

    def test_valid_roles_keep_unique_current_sources_and_the_exact_legacy_renderer_prefix(self):
        from hia.platform.worker_ingress_consumer_v9 import package as retained_package
        manifest = self.renderer_fixture()
        raw = json.dumps(manifest, sort_keys=True).encode()
        prefix = retained_package.binding(manifest, raw)
        result = self.roles.binding(manifest, raw)
        self.assertEqual(result[:len(prefix)], prefix)
        self.assertEqual(result.count(b"pub const SOURCES:"), 1)
        self.assertEqual(result.count(b"pub const FROZEN_ORIGINAL_SOURCES_V9:"), 1)
        suffix = result[len(prefix):].decode()
        for name in self.names:
            row = self.expected["donor"][name]
            self.assertIn("(" + json.dumps(name) + ", " + str(row["bytes"]) + ", "
                          + json.dumps(row["sha256"]) + "),", suffix)
        self.assertEqual(self.roles.validate(manifest), manifest["original_source_roles"])

    def test_every_role_requires_exactly_seven_complete_unmodified_identities(self):
        for field in (self.roles.FROZEN_FIELD, self.roles.CURRENT_FIELD):
            for name in self.names:
                for fault in ("missing", "bytes", "digest", "boolean"):
                    changed = copy.deepcopy(self.manifest)
                    table = changed["original_source_roles"][field]
                    if fault == "missing":
                        del table[name]
                    elif fault == "bytes":
                        table[name]["bytes"] += 1
                    elif fault == "digest":
                        table[name]["sha256"] = "f" * 64
                    else:
                        table[name]["bytes"] = True
                    with self.subTest(field=field, name=name, fault=fault), self.assertRaises(ValueError):
                        self.roles.validate(changed)
            changed = copy.deepcopy(self.manifest)
            changed["original_source_roles"][field]["extra/path"] = dict(self.expected["donor"][self.names[0]])
            with self.subTest(field=field, fault="extra"), self.assertRaises(ValueError):
                self.roles.validate(changed)

    def test_historical_and_current_maps_cannot_substitute_for_each_other(self):
        variations = []
        for key, wrong in (("historical_sources", "current"), ("sources", "donor"),
                           ("overwritten_reference_sources", "donor")):
            changed = copy.deepcopy(self.manifest)
            changed[key] = copy.deepcopy(self.expected[wrong])
            variations.append(changed)
        changed = copy.deepcopy(self.manifest)
        roles = changed["original_source_roles"]
        roles[self.roles.FROZEN_FIELD], roles[self.roles.CURRENT_FIELD] = (
            roles[self.roles.CURRENT_FIELD], roles[self.roles.FROZEN_FIELD])
        variations.append(changed)
        for index, changed in enumerate(variations):
            with self.subTest(variation=index), self.assertRaises(ValueError):
                self.roles.validate(changed)
        changed_names = [n for n in self.names if self.expected["donor"][n] != self.expected["current"][n]]
        self.assertEqual(len(changed_names), 4)
        for name in changed_names:
            changed = copy.deepcopy(self.manifest)
            changed["sources"][name] = dict(self.expected["donor"][name])
            with self.subTest(mixed_current_path=name), self.assertRaises(ValueError):
                self.roles.validate(changed)

    def test_donor_and_producer_contexts_cannot_be_swapped_or_relabelled(self):
        for field in ("donor", "producer"):
            changed = copy.deepcopy(self.manifest)
            changed["original_source_roles"][field] = copy.deepcopy(
                changed["producer" if field == "donor" else "donor"])
            with self.subTest(context=field), self.assertRaises(ValueError):
                self.roles.validate(changed)
        changed = copy.deepcopy(self.manifest)
        changed["donor"], changed["producer"] = changed["producer"], changed["donor"]
        changed["original_source_roles"]["donor"] = changed["donor"]
        changed["original_source_roles"]["producer"] = changed["producer"]
        with self.assertRaises(ValueError):
            self.roles.validate(changed)

    def test_fresh_donor_capture_private_admission_and_schema_are_required(self):
        for fault in ("donor_context", "current_context", "private", "schema", "frozen_sources"):
            admission, frozen = copy.deepcopy(self.admission), copy.deepcopy(self.frozen)
            if fault == "donor_context":
                admission["donor_context"] = admission["actual_context"]
            elif fault == "current_context":
                admission["actual_context"] = admission["donor_context"]
            elif fault == "private":
                frozen["frozen_private_admission"] = {"fixture": "another-donor"}
            elif fault == "schema":
                frozen["schema"] = self.roles.PACKAGE_SCHEMA
            else:
                frozen["sources"] = copy.deepcopy(self.expected["current"])
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                self.roles.admit(admission, frozen)

    def test_raw_manifest_and_old_or_interchangeable_domains_refuse(self):
        manifest = self.renderer_fixture()
        other = copy.deepcopy(manifest)
        other["producer"]["head"] = "2" * 40
        with self.assertRaises(ValueError):
            self.roles.binding(manifest, json.dumps(other).encode())
        for fault in ("old_schema", "missing_roles", "interchangeable", "missing_role"):
            changed = copy.deepcopy(self.manifest)
            if fault == "old_schema":
                changed["schema"] = "trnm.worker-current-v49-package.v13"
            elif fault == "missing_roles":
                del changed["original_source_roles"]
            elif fault == "interchangeable":
                changed["original_source_roles"]["roles_interchangeable"] = True
            else:
                del changed["original_source_roles"][self.roles.FROZEN_FIELD]
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                self.roles.validate(changed)

    def test_actual_candidate_admission_reads_canonical_generated_artifact_paths(self):
        manifest = self.renderer_fixture()
        manifest["current_producer_graph"] = {"schema": c.GRAPH_SCHEMA, "source_fixture_only": True}
        manifest["current_portability_relation"] = {"source_fixture_only": True}
        raw_manifest = json.dumps(manifest, sort_keys=True).encode()
        raw_binding = self.roles.binding(manifest, raw_manifest)
        actual_read, observed = c.read, []

        def read(root, name):
            c.graph.canonical(name)
            observed.append(name)
            return actual_read(root, name)

        with tempfile.TemporaryDirectory(prefix="v14-candidate-artifact-paths-") as directory:
            root = Path(directory)
            artifacts = root / c.transform.ARTIFACT_ROOT
            artifacts.mkdir(parents=True)
            (artifacts / "manifest.json").write_bytes(raw_manifest)
            (artifacts / "binding.rs").write_bytes(raw_binding)
            # Isolate this new path/binding check; original source admission and
            # Cargo graph checks have their own retained controls and native gate.
            with patch.object(c, "_retained_candidate_admission", return_value={}), \
                    patch.object(c, "current_graph", return_value=(manifest["current_producer_graph"], {})), \
                    patch.object(c, "portability_relation", return_value=manifest["current_portability_relation"]), \
                    patch.object(c, "selected_worker_manifest", return_value=b"source-fixture-only"), \
                    patch.object(c.cargo_graph, "document_pair") as documents, \
                    patch.object(c, "read", side_effect=read):
                result = c.candidate_admission(root, Path(manifest["donor"]["root"]))
            documents.assert_called_once()
            self.assertEqual(result["current_v49_producer"], manifest["producer"])
            self.assertEqual(observed, [
                (Path(c.transform.ARTIFACT_ROOT) / "binding.rs").as_posix(),
                (Path(c.transform.ARTIFACT_ROOT) / "manifest.json").as_posix(),
            ])
        for name in ("binding.rs", "manifest.json"):
            with self.assertRaisesRegex(ValueError, "Noncanonical source path"):
                c.graph.canonical(c.transform.ARTIFACT_ROOT + "/" + name)

    def test_selected_validator_retains_the_historical_constant_and_both_current_checks(self):
        import lzma
        fixture = json.loads(lzma.decompress((ROOT / c.PLATFORM / "legacy_payload.json.xz").read_bytes()))
        name = "trillionnium/crates/trnm-worker-agent/composed_native_v9_build.rs"
        old = bytes.fromhex(fixture["payload_hex"][name])
        edits = bridge.document("source_migration.json")["selected_edits"][name]
        selected = bridge.splice(old, edits)
        self.assertEqual(bridge.splice(selected, edits, inverse=True), old)
        old_constant = old.split(b"const ORIGINALS:", 1)[1].split(b"\n];", 1)[0]
        self.assertEqual(selected.split(b"const ORIGINALS:", 1)[1].split(b"\n];", 1)[0], old_constant)
        self.assertIn(b"ORIGINALS.as_slice()", selected)
        self.assertIn(b"binding::FROZEN_ORIGINAL_SOURCES_V9, binding::SOURCES", selected)
        self.assertIn(b"CURRENT_REFERENCE_ORIGINALS_V14.contains(&(name, bytes, digest))", selected)
        self.assertIn(b"CURRENT_REFERENCE_ORIGINALS_V14.len()", selected)
        self.assertNotIn(b"                ORIGINALS.contains(&(name, bytes, digest))", selected)


class CheckoutControls(unittest.TestCase):
    """Source-graph and clone-transport controls; no native executable is built."""

    @classmethod
    def setUpClass(cls):
        from hia.platform.worker_ingress_current_graph_v14 import checkout
        cls.checkout = checkout
        cls.head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip()
        cls.actual = checkout.graph_snapshot(ROOT, cls.head)

    def test_complete_original_clone_commands_and_exact_inverse_are_retained(self):
        module = self.checkout
        original, derived = module.retained_clone_source(), module.derived_source()
        self.assertEqual(calls(original), calls(derived))
        text = derived.decode()
        for old, new in reversed(module.DERIVATIONS):
            self.assertEqual(text.count(new), 1)
            text = text.replace(new, old, 1)
        self.assertEqual(text.encode(), original)
        self.assertIn(b'parsed["packages"] == 28', module.retained_bytes())
        self.assertEqual(module.retained_bytes(), (ROOT / module.RETAINED_PATH).read_bytes())

    def test_real_current_graph_has_all_manifest_lock_inputs(self):
        row = self.actual
        self.assertEqual(row["head"], self.head)
        self.assertEqual(row["producer_graph"], c.current_graph(ROOT)[0])
        self.assertEqual(row["producer_graph"]["workspace_members"], 29)
        self.assertEqual(len(row["producer_graph"]["producer_manifests"]), 31)
        self.assertEqual(row["producer_graph"]["producer_lock"],
                         row["producer_graph"]["producer_manifests"]["trillionnium/Cargo.lock"])

    def test_every_missing_manifest_or_lock_refuses_even_with_count_29(self):
        admitted = self.actual["producer_graph"]
        for name in admitted["producer_manifests"]:
            changed = copy.deepcopy(admitted)
            del changed["producer_manifests"][name]
            with self.subTest(missing=name), patch.object(c, "current_graph", return_value=(changed, object())):
                with self.assertRaisesRegex(ValueError, "complete exact V49"):
                    self.checkout.graph_snapshot(ROOT, self.head)

    def test_changed_schema_count_roster_or_duplicate_lock_refuses(self):
        admitted = self.actual["producer_graph"]
        variations = []
        for count in (28, 30, True, 29.0, "29"):
            changed = copy.deepcopy(admitted)
            changed["workspace_members"] = count
            variations.append(changed)
        changed = copy.deepcopy(admitted)
        changed["schema"] = "trnm.generation-settlement-producer-graph.v42"
        variations.append(changed)
        changed = copy.deepcopy(admitted)
        changed["producer_lock"]["sha256"] = "0" * 64
        variations.append(changed)
        changed = copy.deepcopy(admitted)
        changed["workspace_roster"][-1] = changed["workspace_roster"][0]
        variations.append(changed)
        for index, changed in enumerate(variations):
            with self.subTest(variation=index), patch.object(c, "current_graph", return_value=(changed, object())):
                with self.assertRaises(ValueError):
                    self.checkout.graph_snapshot(ROOT, self.head)

    def test_wrong_commit_branch_and_changed_original_clone_refuse(self):
        with self.assertRaisesRegex(ValueError, "source head differs"):
            self.checkout.graph_snapshot(ROOT, "0" * 40)
        for branch in ("feature/other", "HEAD", "", True):
            with self.subTest(branch=branch), patch.object(self.checkout, "graph_snapshot") as graph_read:
                with self.assertRaisesRegex(ValueError, "exact V14"):
                    self.checkout.begin_graph(ROOT, self.head, branch)
                graph_read.assert_not_called()
        with patch.object(c, "read", return_value=self.checkout.retained_bytes() + b"\n"):
            with self.assertRaisesRegex(ValueError, "frozen original checkout"):
                self.checkout.retained_bytes()

    def test_unadmitted_graph_never_starts_a_git_clone(self):
        with tempfile.TemporaryDirectory(prefix="worker-v14-unadmitted-") as directory:
            destination = Path(directory) / "never-created"
            commands = type("NoGitCommands", (), {"run": lambda *args, **kwargs: self.fail("Git started")})()
            with patch.object(self.checkout, "begin_graph", side_effect=ValueError("unadmitted graph")):
                with self.assertRaisesRegex(ValueError, "unadmitted graph"):
                    self.checkout.clone(commands, ROOT, destination, self.head)
            self.assertFalse(destination.exists())

    def run_clone_transport(self, proof, *, branch=None, stderr=b"", closed=None, clone_function=None):
        """Use actual graph input with an explicitly fake Git command transport."""
        module = self.checkout
        with tempfile.TemporaryDirectory(prefix="worker-v14-checkout-controls-") as temporary:
            directory = Path(temporary)
            destination = directory / "actual-test-destination"

            class FakeCommands:
                output = directory

                def __init__(self):
                    self.records = []

                def run(self, name, argv, **kwargs):
                    self.records.append((name, list(argv), kwargs))
                    if name.endswith("-init"):
                        (destination / ".git/objects/info").mkdir(parents=True)
                    if name.endswith("-source-promisor"):
                        return subprocess.CompletedProcess(argv, 1, b"", b"")
                    if name.endswith("-preflight"):
                        return subprocess.CompletedProcess(argv, 0, json.dumps(proof).encode(), stderr)
                    return subprocess.CompletedProcess(argv, 0, b"", b"")

            commands = FakeCommands()
            stores = ([str(ROOT / ".git/objects")], {"explicit": "transport fixture"})
            sentinel = {"transport_control_only": True}
            with patch.object(module, "begin_graph", return_value=copy.deepcopy(self.actual)), \
                    patch.object(module, "object_stores", return_value=stores), \
                    patch.object(module, "close_graph", return_value=sentinel) as close:
                clone = module.clone if clone_function is None else clone_function
                result = clone(commands, ROOT, destination, self.head, branch=branch)
                self.assertIs(result, sentinel)
                close.assert_called_once()
                self.assertEqual((destination / ".git/info/sparse-checkout").read_text(), c.original.SPARSE)
                if closed is not None:
                    closed.extend(commands.records)

    def test_complete_clone_transport_uses_graph_count_and_preserves_branch_commands(self):
        for branch in (None, self.checkout.BRANCH):
            records = []
            proof = {"result": "PASS", "mode": "--dev" if branch else "--audit",
                     "packages": 29, "remote_policy_mutated": False}
            self.run_clone_transport(proof, branch=branch, closed=records)
            checkout = next(row for row in records if row[0].endswith("-checkout"))
            wanted = ["-b", branch, self.head] if branch else ["--detach", self.head]
            self.assertEqual(checkout[1][-len(wanted):], wanted)
            preflight = next(row for row in records if row[0].endswith("-preflight"))
            self.assertEqual(preflight[2]["timeout"], 30)

    def test_original_preflight_refusals_and_non_integer_counts_remain(self):
        good = {"result": "PASS", "mode": "--audit", "packages": 29, "remote_policy_mutated": False}
        for key, values in (("result", ("FAIL",)), ("mode", ("--dev",)),
                            ("packages", (28, 30, True, 29.0, "29")),
                            ("remote_policy_mutated", (True, 0))):
            for value in values:
                changed = {**good, key: value}
                with self.subTest(field=key, value=value), self.assertRaisesRegex(ValueError, "preflight differs"):
                    self.run_clone_transport(changed)
        with self.assertRaisesRegex(ValueError, "preflight differs"):
            self.run_clone_transport(good, stderr=b"unexpected preflight diagnostics")

    def test_frozen_clone_still_refuses_current_29_package_preflight(self):
        from hia.platform.worker_private_consumer_v3_qualification import checkout as frozen
        proof = {"result": "PASS", "mode": "--audit", "packages": 29, "remote_policy_mutated": False}
        stores = ([str(ROOT / ".git/objects")], {"explicit": "transport fixture"})
        with patch.object(frozen, "object_stores", return_value=stores):
            with self.assertRaisesRegex(ValueError, "Actual new checkout preflight differs"):
                self.run_clone_transport(proof, clone_function=frozen.clone)

    def close_fixture(self, *, source_change=None, destination_change=None, branch=None):
        before = copy.deepcopy(self.actual)
        after = copy.deepcopy(before)
        copied = copy.deepcopy(before)
        copied.update(root="/complete/checkout/fixture", branch=branch or "HEAD")
        if source_change:
            source_change(after)
        if destination_change:
            destination_change(copied)
        with tempfile.TemporaryDirectory(prefix="worker-v14-checkout-close-") as directory:
            commands = type("RecordedOutput", (), {"output": Path(directory)})()
            with patch.object(self.checkout, "graph_snapshot", side_effect=(after, copied)):
                report = self.checkout.close_graph(commands, ROOT, Path(copied["root"]),
                                                   self.head, branch, before)
            written = json.loads((Path(directory) / "fixture-current-graph.json").read_text())
            self.assertEqual(written, report)
            return report

    def test_closed_graph_receipt_is_explicitly_source_only(self):
        for branch in (None, self.checkout.BRANCH):
            report = self.close_fixture(branch=branch)
            self.assertTrue(report["through_end_verified"])
            self.assertTrue(report["complete_manifest_lock_graph_verified"])
            self.assertFalse(report["metadata_execution_claimed"])
            self.assertFalse(report["native_execution_claimed"])
            self.assertEqual(report["source"]["head"], self.head)

    def test_changed_source_or_copied_graph_tree_and_branch_never_close(self):
        changes = (
            lambda row: row.update(tree="0" * 40),
            lambda row: row.update(branch="feature/other"),
            lambda row: row["producer_graph"]["producer_manifests"].pop("trillionnium/Cargo.lock"),
            lambda row: row["retained_checkout"].update(sha256="0" * 64),
        )
        for index, change in enumerate(changes):
            with self.subTest(side="source", variation=index), self.assertRaises(ValueError):
                self.close_fixture(source_change=change)
            with self.subTest(side="destination", variation=index), self.assertRaises(ValueError):
                self.close_fixture(destination_change=change)



class FinalComparisonControls(unittest.TestCase):
    """Complete frozen rosters exercise the real comparator; fixtures are not native evidence."""

    def phase(self, role):
        value = IntervalControls.report(self, role)
        value["status"] = "PASS"
        for suite in value["suites"].values():
            suite["execution"] = {
                "status": "PASS", "exit_code": 0, "timed_out": False,
                "complete_roster_executed": True, "passed": len(suite["roster"]),
                "failed": 0, "failed_names": [],
            }
        return value

    def pair(self):
        return {role: self.phase(role) for role in ("reference", "candidate")}

    def added(self):
        return bridge.document("test_names.json")["legacy_candidate_additions"]

    def test_final_compare_accepts_complete_frozen_current_control_rosters(self):
        phases = self.pair()
        self.assertIs(c.retained, retained.retained)
        self.assertEqual(len(c.retained.RETAINED_LOG_TESTS), 7)
        result = c.compare(phases["reference"], phases["candidate"], self.added())
        self.assertIs(result["full_worker_accepted"], True)
        self.assertIs(result["complete_current_test_names_verified"], True)
        self.assertIs(result["current_v49_metadata_intervals_verified"], True)
        self.assertEqual(result["current_required_counts"], {
            "reference": dict(zip(c.SUITES, (407, 5, 5))),
            "candidate": dict(zip(c.SUITES, (475, 5, 5))),
        })
        self.assertFalse(result["equal_failures_are_acceptance"])
        self.assertFalse(result["older_source_pair_results_reused"])
        for name, left, right in zip(c.SUITES, (407, 5, 5), (475, 5, 5)):
            self.assertEqual(result["suites"][name]["original_count"], left)
            self.assertEqual(result["suites"][name]["candidate_count"], right)
            self.assertIs(result["suites"][name]["both_complete_suites_passed"], True)

    def test_final_compare_rejects_missing_duplicate_extra_and_same_count_wrong_names(self):
        for role in ("reference", "candidate"):
            for suite in c.SUITES:
                roster = bridge.required_roster(role, suite)
                for wrong in (roster[:-1], roster + [roster[-1]],
                              sorted(roster + ["unreviewed::extra"]),
                              sorted(roster[:-1] + ["unreviewed::same_count"])):
                    phases = self.pair()
                    phases[role]["suites"][suite]["roster"] = wrong
                    with self.subTest(role=role, suite=suite, roster=wrong[-2:]):
                        with self.assertRaises(ValueError):
                            c.compare(phases["reference"], phases["candidate"], self.added())

    def test_retained_log_guard_rejects_same_size_common_substitution(self):
        original = tuple(c.retained.RETAINED_LOG_TESTS)
        for missing in original:
            phases = self.pair()
            for role in ("reference", "candidate"):
                row = phases[role]["suites"]["trnm-worker-agent"]
                self.assertIn(missing, row["roster"])
                row["roster"] = sorted("unreviewed::retained_log_substitute"
                                       if name == missing else name for name in row["roster"])
            with self.subTest(missing=missing), self.assertRaisesRegex(ValueError, "seven original Log"):
                c.compare_current_rosters(phases["reference"], phases["candidate"], self.added())
        self.assertEqual(tuple(c.retained.RETAINED_LOG_TESTS), original)

    def test_final_compare_preserves_phase_failure_and_incomplete_or_failed_execution(self):
        # In the observed failure, all 902 tests passed but selected strict Clippy
        # failed. The unchanged phase FAIL must remain a failed qualification.
        for role in ("reference", "candidate"):
            phases = self.pair()
            phases[role]["status"] = "FAIL"
            result = c.compare(phases["reference"], phases["candidate"], self.added())
            with self.subTest(phase_failed=role):
                self.assertIs(result["full_worker_accepted"], False)
        for role in ("reference", "candidate"):
            for suite in c.SUITES:
                for changes in ({"exit_code": 1}, {"timed_out": True},
                                {"complete_roster_executed": False}, {"passed": 0},
                                {"status": "FAIL", "failed": 1,
                                 "failed_names": [bridge.required_roster(role, suite)[0]]}):
                    phases = self.pair()
                    phases[role]["suites"][suite]["execution"].update(changes)
                    result = c.compare(phases["reference"], phases["candidate"], self.added())
                    with self.subTest(role=role, suite=suite, changed=changes):
                        self.assertIs(result["full_worker_accepted"], False)
        phases = self.pair()
        shared = phases["reference"]["suites"]["trnm-worker-agent"]["roster"][0]
        for role in ("reference", "candidate"):
            execution = phases[role]["suites"]["trnm-worker-agent"]["execution"]
            execution.update(status="FAIL", failed=1, failed_names=[shared],
                             passed=execution["passed"] - 1)
        result = c.compare(phases["reference"], phases["candidate"], self.added())
        self.assertIs(result["suites"]["trnm-worker-agent"]["original_outcomes_equal"], True)
        self.assertIs(result["full_worker_accepted"], False)


if __name__ == "__main__":
    unittest.main()
