#!/usr/bin/env python3
"""Adversarial document controls; Cargo metadata is a separate required gate."""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest

import hia_exact_ci_graph_v39 as graph


class Documents(unittest.TestCase):
    baseline: dict[str, bytes]
    candidate: dict[str, bytes]

    def setUp(self):
        self.current = copy.deepcopy(self.candidate)

    def reject_replace(self, path, old, new):
        self.assertEqual(self.current[path].count(old), 1)
        self.current[path] = self.current[path].replace(old, new, 1)
        with self.assertRaisesRegex(ValueError, "V39 producer graph"):
            graph.validate_documents(self.baseline, self.current)

    def test_exact_retained_graph_adds_only_three_features(self):
        result = graph.validate_documents(self.baseline, self.current)
        self.assertEqual(result["workspace_members"], 29)
        self.assertEqual(result["registry_packages"], 162)
        self.assertEqual(len(result["feature_declarations"]), 3)
        self.assertTrue(result["v33_feature_definitions_unchanged"])
        self.assertFalse(result["runtime_equivalence_claimed"])

    def test_baseline_bytes_cannot_be_relabelled(self):
        baseline = dict(self.baseline)
        baseline[graph.WORKSPACE] += b"\n"
        with self.assertRaisesRegex(ValueError, "genuine b77 manifest/lock roster"):
            graph.validate_documents(baseline, self.current)

    def test_old_snapshot_is_not_a_v39_graph(self):
        with self.assertRaisesRegex(ValueError, "reviewed feature"):
            graph.validate_documents(self.baseline, self.baseline)

    def test_lock_bytes_are_frozen(self):
        self.current[graph.LOCK] += b"\n"
        with self.assertRaisesRegex(ValueError, "lock bytes changed"):
            graph.validate_documents(self.baseline, self.current)

    def test_missing_manifest_is_rejected(self):
        self.current.pop(graph.NODE)
        with self.assertRaisesRegex(ValueError, "manifest was added or removed"):
            graph.validate_documents(self.baseline, self.current)

    def test_additional_package_is_rejected(self):
        self.current["trillionnium/crates/new-package/Cargo.toml"] = b'[package]\nname="new-package"\n'
        with self.assertRaisesRegex(ValueError, "manifest was added or removed"):
            graph.validate_documents(self.baseline, self.current)

    def test_unrelated_manifest_reformat_is_rejected(self):
        other = next(name for name in self.baseline
                     if name not in {graph.LOCK, graph.WORKSPACE, *graph.FEATURE_DELTAS})
        self.current[other] += b"\n"
        with self.assertRaisesRegex(ValueError, "unrelated producer bytes changed"):
            graph.validate_documents(self.baseline, self.current)

    def test_default_activation_is_rejected(self):
        self.reject_replace(graph.NODE, b'default = []',
                            b'default = ["' + graph.FEATURE.encode() + b'"]')

    def test_prepare_is_required_by_combined_profile(self):
        self.reject_replace(graph.M12,
            b'hia-generation-checked-bulk-fold-native = ["hia-generation-prepare-native", ',
            b'hia-generation-checked-bulk-fold-native = [')

    def test_local_mutation_is_required_by_combined_profile(self):
        self.reject_replace(graph.M12,
            b'"hia-generation-local-mutation-native", "trnm-generation-prepare-boundary/checked-bulk-fold"',
            b'"trnm-generation-prepare-boundary/checked-bulk-fold"')

    def test_actual_boundary_selection_cannot_be_removed(self):
        self.reject_replace(graph.M12,
            b', "trnm-generation-prepare-boundary/checked-bulk-fold"', b'')

    def test_boundary_native_requirement_is_retained(self):
        self.reject_replace(graph.BOUNDARY, b'checked-bulk-fold = ["native"]',
                            b'checked-bulk-fold = []')

    def test_node_prepare_cfg_is_required_by_combined_profile(self):
        self.reject_replace(graph.NODE,
            b'hia-generation-checked-bulk-fold-native = ["hia-generation-prepare-native", ',
            b'hia-generation-checked-bulk-fold-native = [')

    def test_node_local_mutation_cfg_is_required_by_combined_profile(self):
        self.reject_replace(graph.NODE,
            b'"hia-generation-local-mutation-native", "trnm-service-settlement/hia-generation-checked-bulk-fold-native"',
            b'"trnm-service-settlement/hia-generation-checked-bulk-fold-native"')

    def test_node_cannot_redirect_the_profile(self):
        self.reject_replace(graph.NODE,
            b'"trnm-service-settlement/hia-generation-checked-bulk-fold-native"',
            b'"trnm-service-settlement/hia-generation-prepare-native"')

    def test_original_local_feature_cannot_be_changed(self):
        self.reject_replace(graph.BOUNDARY, b'local-mutation = ["native"]',
                            b'local-mutation = ["native", "checked-bulk-fold"]')

    def test_dependency_version_cannot_be_changed(self):
        self.reject_replace(graph.BOUNDARY, b'fallible-streaming-iterator = "=0.1.9"',
                            b'fallible-streaming-iterator = "=0.1.8"')

    def test_production_metadata_cannot_be_changed(self):
        self.reject_replace(graph.M12, b'production_activation = false',
                            b'production_activation = true')


    def test_verify_requires_actual_boundary_native(self):
        self.reject_replace(graph.BOUNDARY, b'verify = ["native", "checked-bulk-fold"]',
                            b'verify = ["checked-bulk-fold"]')

    def test_verify_requires_boundary_checked_fold(self):
        self.reject_replace(graph.BOUNDARY, b'verify = ["native", "checked-bulk-fold"]',
                            b'verify = ["native"]')

    def test_m12_verify_requires_own_combined_profile(self):
        self.reject_replace(graph.M12,
            b'hia-generation-verify-native = ["hia-generation-checked-bulk-fold-native", ',
            b'hia-generation-verify-native = [')

    def test_m12_verify_requires_actual_verify_boundary(self):
        self.reject_replace(graph.M12,
            b', "trnm-generation-prepare-boundary/verify"', b'')

    def test_node_verify_requires_own_combined_profile(self):
        self.reject_replace(graph.NODE,
            b'hia-generation-verify-native = ["hia-generation-checked-bulk-fold-native", ',
            b'hia-generation-verify-native = [')

    def test_node_verify_requires_original_m12_consumer(self):
        self.reject_replace(graph.NODE,
            b'"trnm-service-settlement/hia-generation-verify-native"',
            b'"trnm-service-settlement/hia-generation-prepare-native"')

    def test_verify_boundary_default_activation_is_rejected(self):
        self.reject_replace(graph.BOUNDARY, b'default = []', b'default = ["verify"]')

    def test_m12_verify_default_activation_is_rejected(self):
        self.reject_replace(graph.M12, b'default = []', b'default = ["hia-generation-verify-native"]')


class MetadataIdentityRows(unittest.TestCase):
    def setUp(self):
        # Structural negative data only, never represented as actual Cargo output.
        self.value = {"packages": [{"id": "a"}, {"id": "b"}],
                      "resolve": {"nodes": [{"id": "a"}, {"id": "b"}]}}

    def test_unique_rows_are_preserved(self):
        before = copy.deepcopy(self.value)
        graph.require_unique_metadata_entries(self.value)
        self.assertEqual(self.value, before)

    def test_duplicate_packages_cannot_be_hidden_by_a_map(self):
        self.value["packages"].append({"id": "a"})
        with self.assertRaisesRegex(ValueError, "duplicate package identities"):
            graph.require_unique_metadata_entries(self.value)

    def test_duplicate_resolve_nodes_cannot_be_hidden_by_a_map(self):
        self.value["resolve"]["nodes"].append({"id": "a"})
        with self.assertRaisesRegex(ValueError, "duplicate resolve node identities"):
            graph.require_unique_metadata_entries(self.value)

    def test_missing_resolve_identity_is_rejected(self):
        self.value["resolve"]["nodes"][0] = {}
        with self.assertRaisesRegex(ValueError, "resolve node identity is absent"):
            graph.require_unique_metadata_entries(self.value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="Accept the existing CI source-control invocation; checks are unchanged")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--document-fixture", type=Path,
                        help="Explicit retained document-only input; never claims Git or Cargo execution")
    parser.add_argument("--result", type=Path)
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    if args.document_fixture:
        document = json.loads(args.document_fixture.read_text())
        baseline = {name: raw.encode() for name, raw in document["baseline_documents"].items()}
        provenance = "explicit-retained-document-fixture"
    else:
        def git(*argv):
            return subprocess.check_output(["git", "--no-replace-objects", *argv], cwd=root,
                                           stderr=subprocess.PIPE, timeout=30)
        graph.require(git("cat-file", "-t", graph.BASE_COMMIT) == b"commit\n",
                      "the actual baseline Git commit is unavailable")
        baseline = {name: git("show", graph.BASE_COMMIT + ":" + name)
                    for name in (graph.WORKSPACE, graph.LOCK)}
        for member in graph.parsed(baseline[graph.WORKSPACE])["workspace"]["members"]:
            name = "trillionnium/" + member + "/Cargo.toml"
            baseline[name] = git("show", graph.BASE_COMMIT + ":" + name)
        provenance = "actual-git-baseline"
    Documents.baseline = baseline
    Documents.candidate = {name: graph.read_regular(root, name) for name in baseline}
    # Pin the complete input before any intentional mutation in a test.
    admitted = graph.validate_documents(Documents.baseline, Documents.candidate)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Documents)
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(MetadataIdentityRows))
    inputs_controls = root / "scripts/ci/test_hia_exact_ci_inputs_v37.py"
    graph.require(inputs_controls.is_file(), "the V37 input-domain controls are missing")
    import types
    controls = types.ModuleType("trnm_v37_actual_input_domain_controls")
    controls.__file__ = str(inputs_controls)
    control_raw = graph.read_regular(inputs_controls.parent, inputs_controls.name)
    exec(compile(control_raw, str(inputs_controls), "exec", dont_inherit=True), controls.__dict__)
    suite.addTests(controls.build_suite(root))
    verify_controls_path = root / "scripts/ci/test_hia_exact_ci_inputs_v39.py"
    verify_controls_raw = graph.read_regular(verify_controls_path.parent, verify_controls_path.name)
    verify_controls = types.ModuleType("trnm_v39_actual_input_domain_controls")
    verify_controls.__file__ = str(verify_controls_path)
    exec(compile(verify_controls_raw, str(verify_controls_path), "exec", dont_inherit=True),
         verify_controls.__dict__)
    suite.addTests(verify_controls.build_suite(root))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    report = {"schema": "trnm.v39.cargo-document-controls.v1",
              "status": "PASS" if result.wasSuccessful() else "FAIL",
              "tests_run": result.testsRun, "failures": len(result.failures),
              "errors": len(result.errors), "input_provenance": provenance,
              "baseline_commit": graph.BASE_COMMIT,
              "baseline_document_identities_sha256": graph.BASE_DOCUMENT_IDENTITIES,
              "workspace_members": admitted["workspace_members"],
              "registry_packages": admitted["registry_packages"],
              "input_domain_controls": graph.identity(control_raw),
              "verify_input_domain_controls": graph.identity(verify_controls_raw),
              "actual_cargo_metadata_executed": False,
              "native_consumer_executed": False, "public_qualified": False}
    if args.result:
        args.result.parent.mkdir(parents=True, exist_ok=True)
        with args.result.open("x") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
    print(json.dumps(report))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
