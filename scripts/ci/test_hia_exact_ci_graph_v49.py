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

import hia_exact_ci_graph_v49 as graph
import hia_exact_ci_inputs_v49 as command_inputs


class Documents(unittest.TestCase):
    baseline: dict[str, bytes]
    candidate: dict[str, bytes]

    def setUp(self):
        self.current = copy.deepcopy(self.candidate)

    def reject_replace(self, path, old, new):
        self.assertEqual(self.current[path].count(old), 1)
        self.current[path] = self.current[path].replace(old, new, 1)
        with self.assertRaisesRegex(ValueError, "V49 producer graph"):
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

    def test_old_snapshot_is_not_a_v49_graph(self):
        with self.assertRaisesRegex(ValueError, "reviewed Worker feature"):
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
                     if name not in {graph.LOCK, graph.WORKSPACE, *graph.FEATURE_DELTAS, *graph.WORKER_FEATURE_DELTAS})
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


    def test_frozen_v39_authority_cannot_relabel_v49_documents(self):
        retained = graph.retained_v39_authority()
        with self.assertRaisesRegex(ValueError, "V39 producer graph"):
            retained.validate_documents(self.baseline, self.current)

    def test_dispatch_requires_actual_boundary_native(self):
        self.reject_replace(graph.BOUNDARY, b'dispatch = ["native", "checked-bulk-fold"]',
                            b'dispatch = ["checked-bulk-fold"]')

    def test_dispatch_requires_boundary_checked_fold(self):
        self.reject_replace(graph.BOUNDARY, b'dispatch = ["native", "checked-bulk-fold"]',
                            b'dispatch = ["native"]')

    def test_m12_dispatch_requires_own_combined_profile(self):
        self.reject_replace(graph.M12,
            b'hia-generation-dispatch-native = ["hia-generation-checked-bulk-fold-native", ',
            b'hia-generation-dispatch-native = [')

    def test_m12_dispatch_requires_actual_dispatch_boundary(self):
        self.reject_replace(graph.M12,
            b', "trnm-generation-prepare-boundary/dispatch"', b'')

    def test_node_dispatch_requires_own_combined_profile(self):
        self.reject_replace(graph.NODE,
            b'hia-generation-dispatch-native = ["hia-generation-checked-bulk-fold-native", ',
            b'hia-generation-dispatch-native = [')

    def test_node_dispatch_requires_original_m12_consumer(self):
        self.reject_replace(graph.NODE,
            b'"trnm-service-settlement/hia-generation-dispatch-native"',
            b'"trnm-service-settlement/hia-generation-prepare-native"')

    def test_dispatch_default_activation_is_rejected_everywhere(self):
        for name, feature in ((graph.BOUNDARY, "dispatch"), (graph.M12, graph.DISPATCH),
                              (graph.NODE, graph.DISPATCH)):
            original = self.current[name]
            with self.subTest(manifest=name):
                self.reject_replace(name, b'default = []',
                                    ('default = ["' + feature + '"]').encode())
            self.current[name] = original


    def test_frozen_v40_authority_rejects_actual_payment_documents(self):
        with self.assertRaisesRegex(ValueError, "V40 producer graph"):
            graph.retained_v40_authority().validate_documents(self.baseline, self.current)

    def test_payment_requires_actual_boundary_native(self):
        self.reject_replace(graph.BOUNDARY, b'payment = ["native", "checked-bulk-fold"]',
                            b'payment = ["checked-bulk-fold"]')

    def test_payment_requires_boundary_checked_fold(self):
        self.reject_replace(graph.BOUNDARY, b'payment = ["native", "checked-bulk-fold"]',
                            b'payment = ["native"]')

    def test_m12_payment_requires_own_combined_profile(self):
        self.reject_replace(graph.M12,
            b'hia-generation-payment-native = ["hia-generation-checked-bulk-fold-native", ',
            b'hia-generation-payment-native = [')

    def test_m12_payment_requires_actual_payment_boundary(self):
        self.reject_replace(graph.M12,
            b', "trnm-generation-prepare-boundary/payment"', b'')

    def test_node_payment_requires_own_combined_profile(self):
        self.reject_replace(graph.NODE,
            b'hia-generation-payment-native = ["hia-generation-checked-bulk-fold-native", ',
            b'hia-generation-payment-native = [')

    def test_node_payment_requires_original_m12_consumer(self):
        self.reject_replace(graph.NODE,
            b'"trnm-service-settlement/hia-generation-payment-native"',
            b'"trnm-service-settlement/hia-generation-prepare-native"')

    def test_payment_default_activation_is_rejected_everywhere(self):
        for name, feature in ((graph.BOUNDARY, "payment"), (graph.M12, graph.PAYMENT),
                              (graph.NODE, graph.PAYMENT)):
            original = self.current[name]
            with self.subTest(manifest=name):
                self.reject_replace(name, b'default = []',
                                    ('default = ["' + feature + '"]').encode())
            self.current[name] = original


    def test_frozen_v41_authority_rejects_actual_settlement_documents(self):
        with self.assertRaisesRegex(ValueError, "V41 producer graph"):
            graph.retained_v41_authority().validate_documents(self.baseline, self.current)

    def test_settlement_requires_actual_boundary_native(self):
        self.reject_replace(graph.BOUNDARY, b'settlement = ["native", "checked-bulk-fold"]',
                            b'settlement = ["checked-bulk-fold"]')

    def test_settlement_requires_boundary_checked_fold(self):
        self.reject_replace(graph.BOUNDARY, b'settlement = ["native", "checked-bulk-fold"]',
                            b'settlement = ["native"]')

    def test_m12_settlement_requires_own_combined_profile(self):
        self.reject_replace(graph.M12,
            b'hia-generation-settlement-native = ["hia-generation-checked-bulk-fold-native", ',
            b'hia-generation-settlement-native = [')

    def test_m12_settlement_requires_actual_settlement_boundary(self):
        self.reject_replace(graph.M12,
            b', "trnm-generation-prepare-boundary/settlement"', b'')

    def test_node_settlement_requires_own_combined_profile(self):
        self.reject_replace(graph.NODE,
            b'hia-generation-settlement-native = ["hia-generation-checked-bulk-fold-native", ',
            b'hia-generation-settlement-native = [')

    def test_node_settlement_requires_original_m12_consumer(self):
        self.reject_replace(graph.NODE,
            b'"trnm-service-settlement/hia-generation-settlement-native"',
            b'"trnm-service-settlement/hia-generation-prepare-native"')

    def test_settlement_default_activation_is_rejected_everywhere(self):
        for name, feature in ((graph.BOUNDARY, "settlement"), (graph.M12, graph.FEATURE),
                              (graph.NODE, graph.FEATURE)):
            original = self.current[name]
            with self.subTest(manifest=name):
                self.reject_replace(name, b'default = []',
                                    ('default = ["' + feature + '"]').encode())
            self.current[name] = original


    def test_frozen_v42_still_refuses_the_actual_two_worker_extensions(self):
        with self.assertRaisesRegex(ValueError, "V42 producer graph: unrelated producer bytes"):
            graph.retained_v42_authority().validate_documents(self.baseline, self.current)

    def test_exact_two_worker_declarations_are_recorded_without_native_qualification(self):
        observed = graph.validate_documents(self.baseline, self.current)
        self.assertEqual(observed["worker_feature_declarations"], {
            name: {feature: dependencies} for name, (feature, dependencies)
            in graph.WORKER_FEATURE_DELTAS.items()})
        self.assertEqual(len(observed["worker_feature_declarations"]), 2)
        self.assertIs(observed["worker_candidate_features_enabled"], False)
        self.assertIs(observed["runtime_equivalence_claimed"], False)
        self.assertIs(observed["v42_feature_definitions_unchanged"], True)

    def test_worker_decisions_requires_the_exact_boundary_dependency(self):
        self.reject_replace(graph.WORKER,
            b'"trnm-worker-task-state-boundary/decisions-candidate"',
            b'"trnm-worker-task-state-boundary/task-lock-candidate"')

    def test_worker_decisions_requires_the_explicit_optional_dependency(self):
        self.reject_replace(graph.WORKER,
            b'worker-decisions-candidate = [\n    "dep:trnm-worker-task-state-boundary",',
            b'worker-decisions-candidate = [')

    def test_worker_declarations_cannot_be_one_sided_or_reorder_their_dependencies(self):
        original = dict(self.current)
        for name in graph.WORKER_FEATURE_DELTAS:
            self.current = dict(original);self.current[name] = self.baseline[name]
            with self.subTest(missing=name), self.assertRaisesRegex(ValueError, "reviewed Worker feature"):
                graph.validate_documents(self.baseline, self.current)
        self.current = dict(original)
        self.reject_replace(graph.WORKER,
            b'"dep:trnm-worker-task-state-boundary",\n    "trnm-worker-task-state-boundary/decisions-candidate"',
            b'"trnm-worker-task-state-boundary/decisions-candidate",\n    "dep:trnm-worker-task-state-boundary"')
        self.current = dict(original)
        self.reject_replace(graph.WORKER, b'worker-decisions-candidate = [',
                            b'worker-decisions-candidate = ["trnm-worker-task-state-boundary/task-lock-candidate", ')

    def test_worker_decisions_boundary_must_remain_empty(self):
        self.reject_replace(graph.WORKER_BOUNDARY, b'decisions-candidate = []',
                            b'decisions-candidate = ["task-lock-candidate"]')

    def test_worker_decisions_must_not_become_default_or_acquire_a_third_feature(self):
        for name, feature in ((graph.WORKER, "worker-decisions-candidate"),
                              (graph.WORKER_BOUNDARY, "decisions-candidate")):
            original = self.current[name]
            for addition in (('default = ["' + feature + '"]\n').encode(), b'unreviewed = []\n'):
                with self.subTest(manifest=name, addition=addition):
                    self.current[name] = original.replace(b'[features]\n', b'[features]\n' + addition)
                    with self.assertRaisesRegex(ValueError, "reviewed Worker feature"):
                        graph.validate_documents(self.baseline, self.current)
            self.current[name] = original


class ActualMetadata(unittest.TestCase):
    root: Path
    evidence: Path
    native_profiles = {}
    actual_commands = {}

    @classmethod
    def run_metadata(cls, label, arguments):
        process = command_inputs.run(cls.evidence, label, arguments,
            cwd=cls.root / "trillionnium", env=command_inputs.environment(), timeout=60)
        directory = cls.evidence / "commands" / label
        cls.actual_commands[label] = {leaf: command_inputs.identity(directory / leaf)
                                     for leaf in ("command.json", "stdout.raw", "stderr.raw")}
        return process.stdout

    @classmethod
    def setUpClass(cls):
        import os
        cls.graph = graph.admit(cls.root)
        cls.metadata = json.loads(cls.run_metadata("default", [
            "cargo", "metadata", "--locked", "--offline", "--format-version=1",
            "--manifest-path", str(cls.root / "trillionnium/Cargo.toml")]))
        cls.cargo_home = Path(os.environ.get("CARGO_HOME", str(Path.home() / ".cargo")))

    def refused(self, metadata):
        with self.assertRaises(ValueError):
            graph.validate_metadata(self.root, self.graph, metadata, self.cargo_home)

    def test_all_fifteen_actual_native_resolves_keep_exact_independent_features(self):
        import itertools
        for count in (1, 2, 3, 4):
            for roles in itertools.combinations(("verify", "dispatch", "payment", "settlement"), count):
                features = ["hia-generation-" + role + "-native" for role in roles]
                label = "native-" + "-".join(roles)
                raw = self.run_metadata(label, ["cargo", "metadata", "--locked", "--offline",
                    "--format-version=1", "--no-default-features", "--manifest-path",
                    str(self.root / "trillionnium/Cargo.toml"), "--features",
                    ",".join("trnm-pon-node/" + feature for feature in features)])
                actual = json.loads(raw)
                graph.require_unique_metadata_entries(actual)
                nodes = {node["id"]: node for node in actual["resolve"]["nodes"]}
                observed = {}
                for package in ("trnm-pon-node", "trnm-service-settlement", graph.PACKAGE):
                    owner = next(row for row in actual["packages"] if row["name"] == package)
                    observed[package] = sorted(name for name in nodes[owner["id"]]["features"] if name != "default")
                    expected = (["native", "local-mutation", "checked-bulk-fold", *roles]
                                if package == graph.PACKAGE else ["hia-generation-prepare-native",
                                    "hia-generation-local-mutation-native", graph.BULK, *features])
                    with self.subTest(roles=roles, package=package):
                        self.assertEqual(observed[package], sorted(expected))
                self.assertEqual(sorted(row["id"] for row in actual["packages"]),
                                 sorted(row["id"] for row in self.metadata["packages"]))
                self.native_profiles["-".join(roles)] = {"metadata": graph.identity(raw),
                    "features": observed, "actual_command": label}

    def test_actual_full_default_metadata_preserves_complete_resolve(self):
        before = copy.deepcopy(self.metadata)
        result = graph.validate_metadata(self.root, self.graph, self.metadata, self.cargo_home)
        self.assertEqual(self.metadata, before)
        self.assertEqual(result["schema"], "trnm.worker-decisions-default-metadata.v49")
        self.assertEqual((result["packages"], result["workspace_members"],
                          result["active_registry_packages"]), (186, 29, 157))
        self.assertEqual(set(result["actual_inactive_feature_declarations"]),
                         {"v33", "v37", "v39", "v40", "v41", "v42", "v49"})
        self.assertFalse(result["native_feature_default_enabled"])

    def test_an_extra_resolved_dispatch_feature_is_refused(self):
        changed = copy.deepcopy(self.metadata)
        package = next(row for row in changed["packages"] if row["name"] == graph.PACKAGE)
        node = next(row for row in changed["resolve"]["nodes"] if row["id"] == package["id"])
        node["features"].append("dispatch")
        self.refused(changed)

    def test_dispatch_declaration_cannot_be_missing_weakened_or_redirected(self):
        for wrong in (None, [], ["native"], ["native", "foreign"]):
            changed = copy.deepcopy(self.metadata)
            package = next(row for row in changed["packages"] if row["name"] == graph.PACKAGE)
            if wrong is None:
                del package["features"]["dispatch"]
            else:
                package["features"]["dispatch"] = wrong
            with self.subTest(wrong=wrong):
                self.refused(changed)

    def test_an_extra_resolved_payment_feature_is_refused(self):
        changed = copy.deepcopy(self.metadata)
        package = next(row for row in changed["packages"] if row["name"] == graph.PACKAGE)
        node = next(row for row in changed["resolve"]["nodes"] if row["id"] == package["id"])
        node["features"].append("payment")
        self.refused(changed)

    def test_payment_declaration_cannot_be_missing_weakened_or_redirected(self):
        for wrong in (None, [], ["native"], ["native", "foreign"]):
            changed = copy.deepcopy(self.metadata)
            package = next(row for row in changed["packages"] if row["name"] == graph.PACKAGE)
            if wrong is None:
                del package["features"]["payment"]
            else:
                package["features"]["payment"] = wrong
            with self.subTest(wrong=wrong):
                self.refused(changed)

    def test_retained_verify_metadata_cannot_be_changed(self):
        changed = copy.deepcopy(self.metadata)
        package = next(row for row in changed["packages"] if row["name"] == graph.PACKAGE)
        package["features"]["verify"] = ["dispatch"]
        self.refused(changed)

    def test_registry_and_target_fields_remain_bound(self):
        changed = copy.deepcopy(self.metadata)
        package = next(row for row in changed["packages"] if row["source"] is not None)
        package["features"]["foreign"] = []
        self.refused(changed)
        changed = copy.deepcopy(self.metadata)
        package = next(row for row in changed["packages"] if row["name"] == graph.PACKAGE)
        package["targets"][0]["src_path"] += ".foreign"
        self.refused(changed)

    def test_duplicate_package_and_resolve_identities_are_refused(self):
        changed = copy.deepcopy(self.metadata)
        changed["packages"].append(copy.deepcopy(changed["packages"][0]))
        self.refused(changed)
        changed = copy.deepcopy(self.metadata)
        changed["resolve"]["nodes"].append(copy.deepcopy(changed["resolve"]["nodes"][0]))
        self.refused(changed)

    def test_foreign_metadata_graph_domain_is_refused(self):
        changed = {**self.graph, "schema": "trnm.generation-verify-producer-graph.v39"}
        with self.assertRaisesRegex(ValueError, "another producer graph"):
            graph.validate_metadata(self.root, changed, self.metadata, self.cargo_home)


    def test_an_extra_resolved_settlement_feature_is_refused(self):
        changed = copy.deepcopy(self.metadata)
        package = next(row for row in changed["packages"] if row["name"] == graph.PACKAGE)
        node = next(row for row in changed["resolve"]["nodes"] if row["id"] == package["id"])
        node["features"].append("settlement")
        self.refused(changed)


    def test_settlement_declaration_cannot_be_missing_weakened_or_redirected(self):
        for wrong in (None, [], ["native"], ["native", "foreign"]):
            changed = copy.deepcopy(self.metadata)
            package = next(row for row in changed["packages"] if row["name"] == graph.PACKAGE)
            if wrong is None:
                del package["features"]["settlement"]
            else:
                package["features"]["settlement"] = wrong
            with self.subTest(wrong=wrong):
                self.refused(changed)





class WorkerDefaultResolve(unittest.TestCase):
    def fixture(self):
        # This is a labelled structural record, not a Cargo observation.
        names = ["trnm-worker-agent", "trnm-worker-task-state-boundary"]
        return {"fixture_only_not_cargo": True,
            "packages": [{"id": name, "name": name, "source": None} for name in names],
            "resolve": {"nodes": [{"id": name, "features": []} for name in names]}}

    def test_each_actual_resolve_node_refuses_its_inactive_candidate_feature(self):
        for name, feature in (("trnm-worker-agent", "worker-decisions-candidate"),
                              ("trnm-worker-task-state-boundary", "decisions-candidate")):
            value = self.fixture()
            next(row for row in value["resolve"]["nodes"] if row["id"] == name)["features"] = [feature]
            with self.subTest(package=name), self.assertRaisesRegex(ValueError,
                    "Worker candidate feature is active in actual default resolve: " + name + "/" + feature):
                graph.require_worker_features_inactive(value)

    def test_resolve_pair_missing_duplicate_and_coerced_feature_lists_are_refused(self):
        for value in (None, True, "decisions-candidate", [False], ["retained", "retained"]):
            metadata = self.fixture();metadata["resolve"]["nodes"][0]["features"] = value
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "Malformed actual Worker resolve features"):
                graph.require_worker_features_inactive(metadata)
        metadata = self.fixture();metadata["resolve"]["nodes"].pop()
        with self.assertRaisesRegex(ValueError, "lacks its unique package/resolve pair"):
            graph.require_worker_features_inactive(metadata)

    def test_default_metadata_validator_calls_resolve_guard_before_any_projection(self):
        import inspect
        source = inspect.getsource(graph.validate_metadata)
        self.assertLess(source.index("require_worker_features_inactive(metadata)"), source.index("projected = copy.deepcopy(metadata)"))
        self.assertIsNone(graph.require_worker_features_inactive(self.fixture()))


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
    parser.add_argument("--metadata", action="store_true",
                        help="Also run actual offline Cargo metadata and mutation controls")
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
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(WorkerDefaultResolve))
    import types
    inputs_controls = root / "scripts/ci/test_hia_exact_ci_inputs_v49.py"
    control_raw = graph.read_regular(inputs_controls.parent, inputs_controls.name)
    controls = types.ModuleType("trnm_v49_actual_input_domain_controls")
    controls.__file__ = str(inputs_controls)
    exec(compile(control_raw, str(inputs_controls), "exec", dont_inherit=True), controls.__dict__)
    suite.addTests(controls.build_suite(root))
    if args.metadata:
        graph.require(not args.document_fixture and args.result is not None,
                      "Actual metadata requires the genuine producer and a fresh retained result path")
        ActualMetadata.root = root
        ActualMetadata.evidence = args.result.resolve().parent / "actual-cargo-metadata"
        graph.require(not ActualMetadata.evidence.exists() and not ActualMetadata.evidence.is_relative_to(root),
                      "Actual Cargo metadata needs fresh external evidence")
        ActualMetadata.evidence.mkdir(parents=True)
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(ActualMetadata))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    report = {"schema": "trnm.v49.cargo-document-controls.v1",
              "status": "PASS" if result.wasSuccessful() else "FAIL",
              "tests_run": result.testsRun, "failures": len(result.failures),
              "errors": len(result.errors), "input_provenance": provenance,
              "baseline_commit": graph.BASE_COMMIT,
              "baseline_document_identities_sha256": graph.BASE_DOCUMENT_IDENTITIES,
              "workspace_members": admitted["workspace_members"],
              "registry_packages": admitted["registry_packages"],
              "input_domain_controls": graph.identity(control_raw),
              "actual_cargo_metadata_executed": args.metadata,
              "actual_native_feature_resolves": ActualMetadata.native_profiles if args.metadata else {},
              "actual_metadata_commands": ActualMetadata.actual_commands if args.metadata else {},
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
