#!/usr/bin/env python3
"""Source/namespace controls for V11; these do not execute the Worker suites."""
from __future__ import annotations

import ast
import copy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
for entry in (ROOT, ROOT / "scripts/ci"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))
from hia.platform.worker_ingress_graph_v10 import contract as retained
from hia.platform.worker_ingress_graph_v11 import contract as c


def metadata_fixture():
    root = Path("/declared-current-root")
    dependencies = [{"name": name, "kind": None, "source": "declared-registry",
                     "req": requirement, "features": [], "optional": False,
                     "uses_default_features": True, "target": None, "rename": None, "registry": None}
                    for name, requirement in (("hex", "^0.4"), ("sha2", "^0.10"))]
    worker = {"name": "trnm-worker-agent", "id": "worker-id", "source": None,
              "features": {"retained-feature": []}, "dependencies": dependencies,
              "targets": [{"name": "original-bin", "kind": ["bin"]}]}
    node = {"id": "worker-id", "features": [], "dependencies": ["hex-id", "sha2-id"],
            "deps": [{"name": name, "pkg": name + "-id", "dep_kinds": [{"kind": None, "target": None}]}
                     for name in ("hex", "sha2")]}
    baseline = {"packages": [worker, {"name": "unrelated", "source": None}],
                "resolve": {"nodes": [node]}, "unchanged": {"other-fields": [1, 2, 3]}}
    selected = copy.deepcopy(baseline)
    worker, node = selected["packages"][0], selected["resolve"]["nodes"][0]
    worker["features"].update({"worker-private-submission-candidate": [], c.transform.FEATURE: []})
    worker["targets"].insert(0, {"kind": ["lib"], "crate_types": ["lib"],
        "name": "trnm_worker_private_submission_v6",
        "src_path": str(root / c.transform.WORKER / "src/private_submission_v6.rs"),
        "edition": "2021", "doc": True, "doctest": False, "test": False})
    worker["dependencies"] += [{**row, "kind": "build"} for row in copy.deepcopy(dependencies)]
    node["features"] = [c.transform.FEATURE]
    for edge in node["deps"]:
        edge["dep_kinds"].append({"kind": "build", "target": None})
    return root, baseline, selected


class CurrentWorkerV11Controls(unittest.TestCase):
    def test_frozen_sources_and_original_phase_derivation_are_unchanged(self):
        for name, (size, digest) in c.RETAINED_FILES.items():
            self.assertEqual(c.identity(c.retained_bytes(name)), {"bytes": size, "sha256": digest})
        self.assertEqual(c.retained_bytes("worker"), retained.phase_source(ROOT))
        self.assertEqual(retained.PHASE_SHA256, "acddaf591875af648806c10f933e9a9d96e6c2ee3ffa492bbf84e2717f147be4")
        self.assertEqual(retained.SCHEMA, "trnm.worker-current-component-graph-source-pair-qualification.v10")

    def test_each_derivation_is_fully_reversible_and_has_unique_splices(self):
        for name in c.RETAINED_FILES:
            text = c.derived_source(name).decode()
            ast.parse(text)
            for before, after in reversed(c.DERIVATIONS[name]):
                self.assertEqual(text.count(after), 1, (name, after))
                text = text.replace(after, before, 1)
            self.assertEqual(text.encode(), c.retained_bytes(name))

    def test_actual_launchers_bind_the_declared_derivation(self):
        for name in ("worker", "package", "qualify"):
            self.assertEqual((ROOT / c.PLATFORM / (name + ".py")).read_bytes(), c.launcher(name))

    def test_runtime_commands_original_suites_and_deadlines_are_retained(self):
        def functions(raw):
            return {n.name: ast.dump(n, include_attributes=False) for n in ast.parse(raw).body
                    if isinstance(n, ast.FunctionDef)}
        old, new = functions(c.retained_bytes("worker")), functions(c.derived_source("worker"))
        for name in ("cargo_arguments", "built_artifacts", "inspect", "command_gate", "main"):
            self.assertEqual(old[name], new[name])
        self.assertEqual(c.COUNTS, {"reference": dict(zip(c.SUITES, (390, 5, 5))),
                                   "candidate": dict(zip(c.SUITES, (458, 5, 5)))})
        self.assertEqual(c.DEADLINES, dict(zip(c.SUITES, (1200, 60, 60))))
        self.assertIs(c.compare, retained.compare)
        self.assertEqual(c.DONOR, "d7624f818394c5d365f5d610dbd125396aa3cf7d")

    def test_only_v7_v41_input_and_metadata_pair_is_admitted(self):
        for graph_schema, profile in c.compat.PROFILES.items():
            prepared = {"schema": profile["input_schema"], "workspace_members": 29,
                "producer_graph": {"schema": graph_schema, "workspace_members": 29, "registry_packages": 162},
                "producer_metadata": {"schema": profile["metadata_schema"], "workspace_members": 29,
                    "active_registry_packages": 157, "native_feature_default_enabled": False}}
            if graph_schema == c.GRAPH_SCHEMA:
                self.assertEqual(c.require_current_inputs(prepared)["input_schema"], c.INPUT_SCHEMA)
            else:
                with self.assertRaises(ValueError):
                    c.require_current_inputs(prepared)

    def test_mismatched_metadata_does_not_inherit_an_input_pair(self):
        prepared = {"schema": c.INPUT_SCHEMA, "workspace_members": 29,
            "producer_graph": {"schema": c.GRAPH_SCHEMA, "workspace_members": 29, "registry_packages": 162},
            "producer_metadata": {"schema": "trnm.generation-dispatch-default-metadata.v40",
                "workspace_members": 29, "active_registry_packages": 157, "native_feature_default_enabled": False}}
        with self.assertRaises(ValueError):
            c.require_current_inputs(prepared)

    def test_worker_projection_changes_only_the_explicit_selected_delta(self):
        root, baseline, selected = metadata_fixture()
        before = copy.deepcopy(selected)
        self.assertEqual(c.project_worker_selection(selected, root, "candidate"), baseline)
        self.assertEqual(selected, before)
        self.assertEqual(c.project_worker_selection(baseline, root, "reference"), baseline)

    def test_missing_or_altered_selected_metadata_is_refused(self):
        root, _, selected = metadata_fixture()
        for change in (
            lambda d: d["packages"][0]["features"].pop(c.transform.FEATURE),
            lambda d: d["packages"][0]["targets"][0].update(test=True),
            lambda d: d["packages"][0]["dependencies"].pop(),
            lambda d: d["resolve"]["nodes"][0]["features"].append("unselected-owner"),
            lambda d: d["resolve"]["nodes"][0]["deps"][0]["dep_kinds"].append({"kind": "dev", "target": None}),
        ):
            value = copy.deepcopy(selected)
            change(value)
            with self.assertRaises(ValueError):
                c.project_worker_selection(value, root, "candidate")

    def test_rebasing_preserves_foreign_paths_and_directory_boundaries(self):
        old, new = Path("/declared-old"), Path("/declared-new")
        value = ["/declared-old/sub", "path+file:///declared-old/crate#0.1.0",
                 "/declared-old-other", "registry+https://example.invalid/index#x@1"]
        self.assertEqual(c.rebase_metadata(value, old, new),
            ["/declared-new/sub", "path+file:///declared-new/crate#0.1.0", *value[2:]])

    def test_workflow_preserves_real_donor_original_controls_and_current_entry(self):
        raw = (ROOT / c.CI_FILES[2]).read_text()
        self.assertIn("ref: d7624f818394c5d365f5d610dbd125396aa3cf7d", raw)
        self.assertIn("ref: f33d8da316de8fdf27b504371f1a5310997ff548", raw)
        self.assertIn("hia_exact_ci_inputs_v41.py prepare", raw)
        self.assertIn("run_worker_current_graph_v11.py", raw)
        self.assertIn("if: always()", raw)
        driver = (ROOT / c.CI_FILES[0]).read_text()
        self.assertIn('"hia.tests.test_worker_ingress_consumer_v9"', driver)
        self.assertIn('"hia.tests.test_worker_private_consumer_v3_qualification_contract"', driver)
        self.assertIn("cwd=donor, env=env", driver)


if __name__ == "__main__":
    unittest.main()
