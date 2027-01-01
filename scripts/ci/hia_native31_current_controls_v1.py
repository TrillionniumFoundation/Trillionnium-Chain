#!/usr/bin/env python3
"""Current exact Cargo documents and original sixteen actual metadata controls.

V42 files and historical results remain in their frozen namespace. All original
four-axis native resolve commands and their independent feature assertions run.
"""
from __future__ import annotations
import argparse
import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock
import hia_native31_current_graph_v1 as graph
import hia_native31_current_inputs_v1 as command_inputs
import hia_native31_current_test_support_v1 as support


def metadata_observation(requested, commands):
    """Label retained commands, including a refusal before the first execution."""
    graph.require(type(requested) is bool and type(commands) is dict
                  and (requested or not commands),
                  "metadata observation request/command records disagree")
    return {"actual_cargo_metadata_requested": requested,
            "actual_cargo_metadata_executed": bool(commands),
            "actual_metadata_command_count": len(commands)}


class Documents(unittest.TestCase):
    baseline: dict[str, bytes]
    candidate: dict[str, bytes]

    def setUp(self):
        self.current = copy.deepcopy(self.candidate)

    def reject_replace(self, path, old, new):
        self.assertEqual(self.current[path].count(old), 1)
        self.current[path] = self.current[path].replace(old, new, 1)
        with self.assertRaisesRegex(ValueError, "Current V48 Cargo graph"):
            graph.validate_documents(self.baseline, self.current)

    def test_exact_current_graph_adds_only_the_reviewed_oracle_feature(self):
        result = graph.validate_documents(self.baseline, self.current)
        self.assertEqual(result["workspace_members"], 30)
        self.assertEqual(result["registry_packages"], 162)
        self.assertEqual(len(result["retained_feature_declarations"]), 3)
        expected = {
            "trillionnium/crates/trnm-oracle/Cargo.toml": {
                "oracle-id-candidate": ["dep:sha2"],
                "oracle-policy-candidate": ["dep:sha2"],
                "oracle-snapshot-candidate": ["dep:sha2"],
                "oracle-deviation-candidate": ["dep:sha2"],
            },
            "trillionnium/crates/trnm-protocol/Cargo.toml": {
                "default": [], "hia-confirmation-query-native": ["dep:sha2"],
            },
            "trillionnium/crates/trnm-pon-node/Cargo.toml": {
                "hia-confirmation-query-native": ["trnm-protocol/hia-confirmation-query-native"],
            },
        }
        self.assertEqual(set(result["retained_feature_declarations"]), set(expected))
        self.assertEqual({path: row["added_features"] for path, row in result["retained_feature_declarations"].items()}, expected)
        self.assertTrue(result["retained_generation_feature_definitions_unchanged"])
        self.assertFalse(result["runtime_equivalence_claimed"])

    def test_matching_documents_still_require_complete_authority(self):
        with mock.patch.object(graph.observed, "authority",
                               side_effect=ValueError("complete authority refused")):
            with self.assertRaisesRegex(ValueError, "complete authority refused"):
                graph.validate_documents(self.baseline, self.current)

    def test_changed_frozen_authority_cannot_supply_early_document_admission(self):
        with mock.patch.object(graph.observed, "AUTHORITY_SHA", "0" * 64):
            with self.assertRaisesRegex(ValueError, "unreviewed current authority bytes"):
                graph.validate_documents(self.baseline, self.current)

    def test_metadata_request_without_commands_is_not_reported_as_execution(self):
        for requested in (False, True):
            with self.subTest(requested=requested):
                self.assertEqual(metadata_observation(requested, {}), {
                    "actual_cargo_metadata_requested": requested,
                    "actual_cargo_metadata_executed": False,
                    "actual_metadata_command_count": 0})
        with self.assertRaisesRegex(ValueError, "request/command records disagree"):
            metadata_observation(False, {"unrequested": {}})

    def test_baseline_bytes_cannot_be_relabelled(self):
        baseline = dict(self.baseline)
        baseline[graph.WORKSPACE] += b"\n"
        with self.assertRaisesRegex(ValueError, "genuine V62 manifest/lock roster"):
            graph.validate_documents(baseline, self.current)

    def test_old_snapshot_is_not_a_v42_graph(self):
        with self.assertRaisesRegex(ValueError, "reviewed current manifest/lock"):
            graph.validate_documents(self.baseline, self.baseline)

    def test_lock_bytes_are_frozen(self):
        self.current[graph.LOCK] += b"\n"
        with self.assertRaisesRegex(ValueError, "reviewed current manifest/lock"):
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
        with self.assertRaisesRegex(ValueError, "reviewed current manifest/lock"):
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


    def test_frozen_v39_authority_cannot_relabel_v42_documents(self):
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
        self.assertEqual(result["schema"], graph.METADATA_SCHEMA)
        self.assertEqual((result["packages"], result["workspace_members"],
                          result["active_registry_packages"]), (187, 30, 157))
        self.assertEqual(result["normalized_graph"]["sha256"],
                         self.graph["current_graph_summaries"]["workspace_default"]["sha256"])
        self.assertEqual(result["local_resolved_features"],
                         self.graph["current_graph_summaries"]["workspace_default"]["local_resolved_features"])
        self.assertFalse(result["native_feature_default_enabled"])
        import hia_native31_current_compat_v1 as compat
        self.assertEqual(compat.metadata_profile(self.graph, result), compat.profile(self.graph))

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
    def test_worker_children_is_declared_but_absent_from_actual_default_resolution(self):
        owner = next(row for row in self.metadata["packages"] if row["name"] == "trnm-worker-agent")
        node = next(row for row in self.metadata["resolve"]["nodes"] if row["id"] == owner["id"])
        self.assertEqual(owner["features"][graph.WORKER_FEATURE], [])
        self.assertNotIn(graph.WORKER_FEATURE, node["features"])
        for wrong in (None, ["foreign"]):
            changed = copy.deepcopy(self.metadata)
            package = next(row for row in changed["packages"] if row["name"] == "trnm-worker-agent")
            if wrong is None:
                package["features"].pop(graph.WORKER_FEATURE)
            else:
                package["features"][graph.WORKER_FEATURE] = wrong
            with self.subTest(wrong=wrong):
                self.refused(changed)

    def test_matching_actual_metadata_still_requires_current_source_authority(self):
        with mock.patch.object(graph, "admit", side_effect=ValueError("current source refused")):
            with self.assertRaisesRegex(ValueError, "current source refused"):
                graph.validate_metadata(self.root, self.graph, self.metadata, self.cargo_home)

    def test_foreign_recorded_metadata_roots_are_refused(self):
        with self.assertRaises(ValueError):
            graph.validate_normalized_default(self.root, self.graph, self.metadata,
                self.root / "foreign-workspace", self.cargo_home)
        with self.assertRaises(ValueError):
            graph.validate_normalized_default(self.root, self.graph, self.metadata,
                self.root / "trillionnium", self.cargo_home / "foreign-registry")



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
    parser.add_argument("-v", "--verbose", action="store_true")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--document-fixture", type=Path,
                        help="Retained document-only data; never claims Git or Cargo execution")
    parser.add_argument("--result", type=Path)
    parser.add_argument("--metadata", action="store_true",
                        help="Run all original sixteen actual locked offline metadata commands")
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    authority, _ = graph.observed.authority(root)
    names = sorted(authority["source_maps"]["old"]["documents"])
    if args.document_fixture:
        document = json.loads(args.document_fixture.read_text())
        baseline = {name: raw.encode() for name, raw in document["baseline_documents"].items()}
        provenance = "explicit-retained-document-fixture"
    else:
        def git(*argv):
            return subprocess.check_output(["git", "--no-replace-objects", *argv], cwd=root,
                                           stderr=subprocess.PIPE, timeout=30)
        graph.require(git("cat-file", "-t", graph.BASE_COMMIT) == b"commit\n"
                      and git("rev-parse", graph.BASE_COMMIT + "^{tree}").decode().strip()
                          == graph.observed.OLD_TREE,
                      "the genuine historical V62 source commit/tree is unavailable")
        baseline = {name: git("show", graph.BASE_COMMIT + ":" + name) for name in names}
        provenance = "actual-git-baseline"
    Documents.baseline = baseline
    Documents.candidate = {name: graph.read_regular(root, name) for name in names}
    admitted = graph.validate_documents(Documents.baseline, Documents.candidate)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Documents)
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(MetadataIdentityRows))
    import types
    inputs_controls = root / "scripts/ci/hia_native31_current_input_controls_v1.py"
    control_raw = graph.read_regular(inputs_controls.parent, inputs_controls.name)
    controls = types.ModuleType("trnm_current_v48_actual_input_domain_controls")
    controls.__file__ = str(inputs_controls)
    exec(compile(control_raw, str(inputs_controls), "exec", dont_inherit=True), controls.__dict__)
    suite.addTests(controls.build_suite(root))
    if args.metadata:
        graph.require(not args.document_fixture and args.result is not None,
                      "Actual metadata requires genuine source and a fresh retained result path")
        ActualMetadata.root = root
        ActualMetadata.evidence = args.result.resolve().parent / "actual-cargo-metadata"
        graph.require(not ActualMetadata.evidence.exists() and not ActualMetadata.evidence.is_relative_to(root),
                      "Actual Cargo metadata needs fresh external evidence")
        ActualMetadata.evidence.mkdir(parents=True)
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(ActualMetadata))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    report = {
        "schema": "trnm.native31-complete-current.cargo-document-controls.v1",
        "status": "PASS" if result.wasSuccessful() else "FAIL",
        "tests_run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors),
        "input_provenance": provenance, "baseline_commit": graph.BASE_COMMIT,
        "baseline_document_identities_sha256": admitted["baseline_document_identities_sha256"],
        "workspace_members": admitted["workspace_members"],
        "registry_packages": admitted["registry_packages"],
        "input_domain_controls": graph.identity(control_raw),
        **metadata_observation(args.metadata, ActualMetadata.actual_commands if args.metadata else {}),
        "actual_native_feature_resolves": ActualMetadata.native_profiles if args.metadata else {},
        "actual_metadata_commands": ActualMetadata.actual_commands if args.metadata else {},
        "historical_v42_qualifies_current": False,
        "native_consumer_executed": False, "public_qualified": False,
    }
    if args.result:
        args.result.parent.mkdir(parents=True, exist_ok=True)
        with args.result.open("x") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
    print(json.dumps(report))
    return 0 if result.wasSuccessful() else 1

if __name__ == "__main__":
    with support.interval():
        sys.exit(main())
