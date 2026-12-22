#!/usr/bin/env python3
"""Current Witness namespace controls; metadata fixtures grant no execution claim."""
from __future__ import annotations

import ast
import copy
import hashlib
import json
from pathlib import Path
import sys
import unittest

CI = Path(__file__).resolve().parent
sys.path.insert(0, str(CI))
import run_generation_witness_owned_transport_current_v4 as current

HISTORICAL_HEAD = "b84fd5dd5900bd563c07e77cd8cc80a9c752bd04"
HISTORICAL_WORKFLOW = ".github/workflows/generation-witness-owned-transport-current-v2.yml"


def metadata_fixture(graph_schema=current.GRAPH_SCHEMA):
    selected = current.compat.PROFILES[graph_schema]
    return {
        "schema": selected["input_schema"],
        "workspace_members": 29,
        "producer_graph": {"schema": graph_schema, "workspace_members": 29, "registry_packages": 162,
            **({"worker_candidate_features_enabled": False,
                "worker_feature_declarations": copy.deepcopy(current.compat.WORKER_FEATURE_DECLARATIONS)}
               if graph_schema == current.GRAPH_SCHEMA else {})},
        "producer_metadata": {"schema": selected["metadata_schema"], "workspace_members": 29,
                              "active_registry_packages": 157, "native_feature_default_enabled": False,
            **({"worker_candidate_features_enabled": False,
                "actual_inactive_feature_declarations": {"v49": copy.deepcopy(current.compat.WORKER_METADATA_DECLARATIONS)}}
               if graph_schema == current.GRAPH_SCHEMA else {})},
    }


class CurrentInputNamespace(unittest.TestCase):
    def test_exact_v9_v49_namespace_pair_is_selected(self):
        selected = current.require_current_profile(metadata_fixture())
        self.assertEqual(selected["input_schema"], "trnm.hia-public-exact-ci-inputs.v9")
        self.assertEqual(selected["authority"], "scripts/ci/hia_exact_ci_graph_v49.py")
        self.assertEqual(current.SCHEMA, "trnm.generation-witness-owned-transport-current-public-ci.v4")

    def test_each_valid_historical_pair_stays_outside_the_new_route(self):
        for graph in current.compat.PROFILES:
            if graph != current.GRAPH_SCHEMA:
                with self.subTest(graph=graph), self.assertRaisesRegex(ValueError, "exact V9/V49"):
                    current.require_current_profile(metadata_fixture(graph))

    def test_relabelled_input_or_metadata_does_not_become_current(self):
        for key, value in (("schema", "trnm.hia-public-exact-ci-inputs.v6"),
                           ("producer_metadata", metadata_fixture(
                               "trnm.generation-dispatch-producer-graph.v40")["producer_metadata"])):
            candidate = metadata_fixture()
            candidate[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                current.require_current_profile(candidate)

    def test_current_pair_requires_complete_typed_graph_and_metadata_fields(self):
        fixture = metadata_fixture()
        paths = (("workspace_members",), ("producer_graph", "workspace_members"),
                 ("producer_graph", "registry_packages"), ("producer_metadata", "workspace_members"),
                 ("producer_metadata", "active_registry_packages"))
        for path in paths:
            for value in (None, False, True, "29", 29.0, 0, -1):
                candidate = copy.deepcopy(fixture)
                target = candidate if len(path) == 1 else candidate[path[0]]
                target[path[-1]] = value
                with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                    current.require_current_profile(candidate)

    def test_default_activation_is_not_admitted_by_integer_or_truthy_values(self):
        for value in (None, True, 0, 1, "false", [], {}):
            candidate = metadata_fixture()
            candidate["producer_metadata"]["native_feature_default_enabled"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                current.require_current_profile(candidate)


class OriginalExecutionPreservation(unittest.TestCase):
    def test_complete_original_driver_is_loaded_from_unchanged_exact_bytes(self):
        retained = current.retained_driver()
        original = (current.ROOT / current.RETAINED_DRIVER).read_bytes()
        self.assertEqual(len(original), 10017)
        self.assertEqual(hashlib.sha256(original).hexdigest(), current.RETAINED_DRIVER_SHA256)
        self.assertEqual(Path(retained.__file__), current.ROOT / current.RETAINED_DRIVER)
        self.assertTrue(callable(retained.validate_observation))
        self.assertTrue(callable(retained.validate_receipt_rejections))

    def test_complete_execution_and_original_reader_functions_keep_the_prior_asts(self):
        prior = current.ROOT / "scripts/ci/run_generation_witness_owned_transport_current_v1.py"
        raw = prior.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         "5600ca171cd95714437fe0533f953ad73841f344cd415be475428300bd840e7f")
        old = {node.name: node for node in ast.parse(raw).body if isinstance(node, ast.FunctionDef)}
        new = {node.name: node for node in ast.parse(Path(current.__file__).read_bytes()).body
               if isinstance(node, ast.FunctionDef)}
        for name in ("retained_driver", "qualify", "main"):
            with self.subTest(name=name):
                self.assertEqual(ast.dump(old[name], include_attributes=False),
                                 ast.dump(new[name], include_attributes=False))

    def test_new_admission_sources_and_original_lineage_are_in_the_execution_roster(self):
        required = {
            "scripts/ci/run_generation_witness_owned_transport_current_v4.py",
            "scripts/ci/test_generation_witness_owned_transport_current_v4.py",
            "scripts/ci/hia_exact_ci_inputs_v49.py", "scripts/ci/hia_current_graph_compat_v49.py",
            "scripts/ci/hia_exact_ci_graph_v49.py", current.RETAINED_DRIVER,
            "scripts/ci/run_generation_witness_request_v16.py",
            ".github/workflows/hia-current-profiles-v42.yml",
        }
        self.assertTrue(required <= set(current.CI_FILES))
        self.assertEqual(len(current.CI_FILES), len(set(current.CI_FILES)))
        for name in current.CI_FILES:
            with self.subTest(name=name):
                self.assertTrue((current.ROOT / name).is_file())

    def test_new_workflow_preserves_original_source_and_runs_the_new_namespace(self):
        path = current.ROOT / ".github/workflows/hia-current-profiles-v42.yml"
        import hia_workflow_source_scope_v42 as historical
        source = historical.jobs(path.read_bytes())[1]["current-owned-typed-witness-v2"]
        for required in (
            "44741f8fbd3315f1a2abdc567d715149cbdac898",
            "590c080d68b458b7cfc574ed368bb7bfc271a63c",
            "f33d8da316de8fdf27b504371f1a5310997ff548",
            "scripts/ci/hia_exact_ci_inputs_v49.py prepare",
            "scripts/ci/run_generation_witness_owned_transport_current_v4.py",
            "scripts/ci/test_generation_witness_owned_transport_current_v4.py -v",
            '--expected-head "$EXPECTED_HEAD"', '--original-root "$GITHUB_WORKSPACE/witness-original"',
            "if: always()", "if-no-files-found: error",
        ):
            with self.subTest(required=required):
                self.assertIn(required, source)
        self.assertNotIn("scripts/ci/hia_exact_ci_inputs_v32.py prepare", source)
        self.assertNotIn("scripts/ci/run_generation_witness_owned_transport_current_v1.py \\", source)


class CompleteHistoricalAndCurrentScope(unittest.TestCase):
    def test_b84_workflow_driver_and_tests_keep_their_genuine_original_bytes(self):
        import hia_workflow_source_scope_v42 as historical
        archive = current.ROOT / (historical.ARCHIVE_ROOT + Path(HISTORICAL_WORKFLOW).name)
        raw = historical.git(current.ROOT, "show", HISTORICAL_HEAD + ":" + HISTORICAL_WORKFLOW)
        self.assertEqual(archive.read_bytes(), raw)
        self.assertEqual(historical.blob(raw), "9d160bae552a27388fe30b8fb1f27f96b1a58ed8")
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         "bd28846608ec6fc18939b7c14fa2b40441126919768aa6a9ec4749dafc390ef5")
        for name in ("scripts/ci/run_generation_witness_owned_transport_current_v2.py",
                     "scripts/ci/test_generation_witness_owned_transport_current_v2.py"):
            with self.subTest(name=name):
                self.assertEqual((current.ROOT / name).read_bytes(),
                                 historical.git(current.ROOT, "show", HISTORICAL_HEAD + ":" + name))

    def test_actual_b84_documents_belong_to_v41_and_current_documents_require_v42(self):
        import hia_exact_ci_graph_v41 as previous
        import hia_exact_ci_graph_v49 as graph
        import hia_workflow_source_scope_v42 as historical
        def git_document(head, name):
            return historical.git(current.ROOT, "show", head + ":" + name)
        baseline = {name: git_document(graph.BASE_COMMIT, name) for name in (graph.WORKSPACE, graph.LOCK)}
        members = graph.parsed(baseline[graph.WORKSPACE])["workspace"]["members"]
        for member in members:
            name = "trillionnium/" + member + "/Cargo.toml"
            baseline[name] = git_document(graph.BASE_COMMIT, name)
        old = {name: git_document(HISTORICAL_HEAD, name) for name in baseline}
        actual = {name: (current.ROOT / name).read_bytes() for name in baseline}
        self.assertEqual(previous.validate_documents(baseline, old)["schema"], previous.SCHEMA)
        self.assertEqual(graph.validate_documents(baseline, actual)["schema"], current.GRAPH_SCHEMA)
        with self.assertRaisesRegex(ValueError, "V41 producer graph: unrelated producer bytes changed: trillionnium/crates/trnm-worker-agent/Cargo.toml"):
            previous.validate_documents(baseline, actual)
        with self.assertRaisesRegex(ValueError, "V49 producer graph: change extends beyond the reviewed Worker feature: trillionnium/crates/trnm-worker-agent/Cargo.toml"):
            graph.validate_documents(baseline, old)

    def test_new_scope_is_additive_to_all_twenty_six_prior_rows_and_native_jobs(self):
        import hia_current_workflow_v42 as routing
        import hia_workflow_source_scope_v42 as historical
        catalog = routing.reviewed_catalog(current.ROOT)
        def digest(value):
            return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        self.assertEqual(len(catalog["workflows"]), 29)
        prior_rows = copy.deepcopy(catalog["workflows"][:26])
        for row in prior_rows:
            row["current_profiles"] = [name.replace("release-unsigned-current-v6", "release-unsigned-current-v5")
                                       for name in row["current_profiles"]]
        self.assertEqual(digest(prior_rows),
                         "a1a6a4fedecd85b0b54cff53f15c3cc1efa2320215837965be18f932a7f5eb76")
        jobs = historical.jobs((current.ROOT / routing.WORKFLOW).read_bytes())[1]
        previous_routes = historical.jobs((current.ROOT / ".github/workflow-history/current-routing-v49/.github/workflows/hia-current-profiles-v42.yml").read_bytes())[1]
        current_catalog = json.loads((current.ROOT / "scripts/ci/hia_current_profiles_v49.json").read_bytes())
        previous_catalog = json.loads((current.ROOT / "scripts/ci/hia_current_profiles_v42.json").read_bytes())
        reversals = [(row["current_driver"], previous_catalog["profiles"][name]["current_driver"])
                     for name, row in current_catalog["profiles"].items() if name != "current-consumers-v42"]
        reversals += [("scripts/ci/hia_exact_ci_inputs_v49.py", "scripts/ci/hia_exact_ci_inputs_v42.py"),
            ("scripts/ci/test_hia_exact_ci_graph_v49.py", "scripts/ci/test_hia_exact_ci_graph_v42.py"),
            ("test_generation_witness_optimized_native_stack_current_v49.py", "test_generation_witness_optimized_native_stack_current_v42.py"),
            ("test_hia_original_observer_inputs_current_v49.py", "test_hia_original_observer_inputs_current_v42.py"),
            ("test_generation_witness_owned_transport_current_v4.py", "test_generation_witness_owned_transport_current_v3.py"),
            ("test_worker_current_graph_v13.py", "test_worker_current_graph_v12.py"),
            ("test_hia_release_unsigned_current_v7.py", "test_hia_release_unsigned_current_v6.py"),
            ("TRNM_V49_GRAPH_TEST_BASELINE", "TRNM_V42_GRAPH_TEST_BASELINE"),
            ("Verify exact V49 graph", "Verify exact V42 graph"),
            ("Check the V49 documents and V13 Worker source relation", "Check the V42 documents and V12 Worker source relation")]
        for name, body in jobs.items():
            if name == routing.SOURCE_JOB:
                continue
            for new, previous in reversals:
                body = body.replace(new, previous)
            self.assertEqual(body, previous_routes[name], name)
            jobs[name] = body
        # V12 retains the exact earlier current Worker driver separately. Its
        # sole reviewed workflow adaptation is that new driver's explicit path.
        worker_name = "complete-worker-current-graph-v10"
        selected_driver = "scripts/ci/run_current_profile_v42_worker_current_v12.py"
        previous_driver = "scripts/ci/run_current_profile_v42_worker_current_v42.py"
        self.assertEqual(jobs[worker_name].count(selected_driver), 1)
        jobs[worker_name] = jobs[worker_name].replace(selected_driver, previous_driver, 1)
        # The explicit V6 namespace move keeps the two earlier Release jobs
        # identical after reversing only their driver/control entry names.
        for name in ("current-release-unsigned-current-graph-v4", "complete-release-unsigned-v2"):
            jobs[name] = jobs[name].replace("release_unsigned_current_v6.py", "release_unsigned_current_v5.py")
        # V48 adds the current G47 source domain while retaining the full V45
        # adapters. Reverse exactly one new route before the original reversal.
        for name in ("native-generation-checked-bulk-v37", "native-generation-verify-v39"):
            self.assertEqual(jobs[name].count("scripts/ci/run_current_profile_v48_"), 1)
            jobs[name] = jobs[name].replace("scripts/ci/run_current_profile_v48_", "scripts/ci/run_current_profile_v45_", 1)
        # Both new V45 adapters keep the complete prior current V44 source.
        # Reverse only their explicitly selected script paths for this digest.
        for name in ("native-generation-checked-bulk-v37", "native-generation-verify-v39"):
            self.assertEqual(jobs[name].count("scripts/ci/run_current_profile_v45_"), 1)
            jobs[name] = jobs[name].replace("scripts/ci/run_current_profile_v45_", "scripts/ci/run_current_profile_v42_", 1)
        retained = [(name, hashlib.sha256(body.encode()).hexdigest()) for name, body in jobs.items()
                    if name not in (routing.SOURCE_JOB, "current-owned-typed-witness-v2",
                                    "complete-worker-current-v41", "current-release-unsigned-current-graph-v5")]
        self.assertEqual(len(retained), 24)
        self.assertEqual(digest(retained), "664b692d172ae6f1a9586478aff68f5491d6782c5f933d3b8382d11f80358e2e")
        row = next(row for row in catalog["workflows"] if row["path"] == HISTORICAL_WORKFLOW)
        self.assertEqual(row["historical_head"], HISTORICAL_HEAD)
        self.assertEqual(row["current_profiles"], ["generation-witness-owned-transport-current-v3"])
        self.assertIn("    needs: " + routing.SOURCE_JOB + "\n", jobs["current-owned-typed-witness-v2"])

    def test_historical_wrapper_uses_fixed_b84_while_current_job_uses_actual_v8_inputs(self):
        import hia_current_workflow_v42 as routing
        import hia_workflow_source_scope_v42 as historical
        header, old = historical.jobs((current.ROOT / HISTORICAL_WORKFLOW).read_bytes())
        self.assertIn("on:\n  workflow_dispatch:\n", header)
        self.assertNotIn("  push:", header)
        self.assertEqual(set(old), {"historical-current-owned-typed-witness-v2"})
        self.assertIn("      EXPECTED_HEAD: " + HISTORICAL_HEAD + "\n", next(iter(old.values())))
        current_job = historical.jobs((current.ROOT / routing.WORKFLOW).read_bytes())[1]["current-owned-typed-witness-v2"]
        self.assertIn("      EXPECTED_HEAD: ${{ github.sha }}\n", current_job)
        for operation in ("prepare", "archive"):
            self.assertIn("scripts/ci/hia_exact_ci_inputs_v49.py " + operation, current_job)
        self.assertNotIn("hia_exact_ci_inputs_v41.py", current_job)
        self.assertEqual(current_job.count("--phase before"), 1)
        self.assertEqual(current_job.count("--phase after"), 1)

    def test_actual_current_loader_binds_source_relation_before_accepting_namespace(self):
        node = next(node for node in ast.parse(Path(current.__file__).read_bytes()).body
                    if isinstance(node, ast.FunctionDef) and node.name == "load_current_inputs")
        calls = [node for node in ast.walk(node) if isinstance(node, ast.Call)]
        reader = [node for node in calls if ast.unparse(node.func) == "current_profile.load_inputs"]
        admission = [node for node in calls if ast.unparse(node.func) == "require_current_profile"]
        self.assertEqual(len(reader), 1)
        self.assertEqual(len(admission), 1)
        self.assertLess(reader[0].lineno, admission[0].lineno)
        self.assertEqual([ast.unparse(arg) for arg in reader[0].args],
                         ["'generation-witness-owned-transport-current-v3'", "path", "ROOT", "expected_head"])

    def test_witness_scope_cannot_select_current_tree_or_drop_its_complete_current_profile(self):
        from unittest.mock import patch
        import hia_current_profile_v49 as source
        import hia_current_workflow_v42 as routing
        original = routing.reviewed_catalog(current.ROOT)
        variations = []
        for key, value in (("historical_head", "416a308ee2f3af9fec801149482d5cf94b29522c"),
                           ("current_profiles", ["generation-witness-owned-transport-v25"]),
                           ("historical_blob", "0" * 40)):
            changed = copy.deepcopy(original)
            next(row for row in changed["workflows"] if row["path"] == HISTORICAL_WORKFLOW)[key] = value
            variations.append(changed)
        changed = copy.deepcopy(original)
        changed["workflows"] = [row for row in changed["workflows"] if row["path"] != HISTORICAL_WORKFLOW]
        variations.append(changed)
        for value in (False, 1, "true", None):
            changed = copy.deepcopy(original)
            changed["profiles"][routing.WITNESS_V3_PROFILE]["require_original_native_profile_and_commands"] = value
            variations.append(changed)
        regular = source.regular
        for index, changed in enumerate(variations):
            def read(root, name):
                raw, mode = regular(root, name)
                return (json.dumps(changed).encode(), mode) if name == source.CATALOG else (raw, mode)
            with self.subTest(variation=index), patch.object(source, "regular", side_effect=read), self.assertRaises(ValueError):
                routing.reviewed_catalog(current.ROOT)


if __name__ == "__main__":
    unittest.main()
