#!/usr/bin/env python3
"""Current Witness namespace controls; metadata fixtures grant no execution claim."""
from __future__ import annotations

import ast
import copy
import hashlib
from pathlib import Path
import sys
import unittest

CI = Path(__file__).resolve().parent
sys.path.insert(0, str(CI))
import run_generation_witness_owned_transport_current_v2 as current


def metadata_fixture(graph_schema=current.GRAPH_SCHEMA):
    selected = current.compat.PROFILES[graph_schema]
    return {
        "schema": selected["input_schema"],
        "workspace_members": 29,
        "producer_graph": {"schema": graph_schema, "workspace_members": 29, "registry_packages": 162},
        "producer_metadata": {"schema": selected["metadata_schema"], "workspace_members": 29,
                              "active_registry_packages": 157, "native_feature_default_enabled": False},
    }


class CurrentInputNamespace(unittest.TestCase):
    def test_exact_v7_v41_namespace_pair_is_selected(self):
        selected = current.require_current_profile(metadata_fixture())
        self.assertEqual(selected["input_schema"], "trnm.hia-public-exact-ci-inputs.v7")
        self.assertEqual(selected["authority"], "scripts/ci/hia_exact_ci_graph_v41.py")
        self.assertEqual(current.SCHEMA, "trnm.generation-witness-owned-transport-current-public-ci.v2")

    def test_each_valid_historical_pair_stays_outside_the_new_route(self):
        for graph in current.compat.PROFILES:
            if graph != current.GRAPH_SCHEMA:
                with self.subTest(graph=graph), self.assertRaisesRegex(ValueError, "exact V7/V41"):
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
            "scripts/ci/run_generation_witness_owned_transport_current_v2.py",
            "scripts/ci/test_generation_witness_owned_transport_current_v2.py",
            "scripts/ci/hia_exact_ci_inputs_v41.py", "scripts/ci/hia_current_graph_compat_v41.py",
            "scripts/ci/hia_exact_ci_graph_v41.py", current.RETAINED_DRIVER,
            "scripts/ci/run_generation_witness_request_v16.py",
            ".github/workflows/generation-witness-owned-transport-current-v2.yml",
        }
        self.assertTrue(required <= set(current.CI_FILES))
        self.assertEqual(len(current.CI_FILES), len(set(current.CI_FILES)))
        for name in current.CI_FILES:
            with self.subTest(name=name):
                self.assertTrue((current.ROOT / name).is_file())

    def test_new_workflow_preserves_original_source_and_runs_the_new_namespace(self):
        path = current.ROOT / ".github/workflows/generation-witness-owned-transport-current-v2.yml"
        source = path.read_text()
        for required in (
            "44741f8fbd3315f1a2abdc567d715149cbdac898",
            "590c080d68b458b7cfc574ed368bb7bfc271a63c",
            "f33d8da316de8fdf27b504371f1a5310997ff548",
            "scripts/ci/hia_exact_ci_inputs_v41.py prepare",
            "scripts/ci/run_generation_witness_owned_transport_current_v2.py",
            "scripts/ci/test_generation_witness_owned_transport_current_v2.py -v",
            '--expected-head "$EXPECTED_HEAD"', '--original-root "$GITHUB_WORKSPACE/witness-original"',
            "if: always()", "if-no-files-found: error",
        ):
            with self.subTest(required=required):
                self.assertIn(required, source)
        self.assertNotIn("scripts/ci/hia_exact_ci_inputs_v32.py prepare", source)
        self.assertNotIn("scripts/ci/run_generation_witness_owned_transport_current_v1.py \\", source)


if __name__ == "__main__":
    unittest.main()
