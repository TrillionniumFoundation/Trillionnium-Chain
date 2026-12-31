#!/usr/bin/env python3
"""Fail-closed V65 controls over the real complete observed graph fixtures."""
from __future__ import annotations

import copy
import gzip
from pathlib import Path
import tempfile
import unittest

import hia_exact_ci_graph_v65 as v65

ROOT = Path(__file__).resolve().parents[2]


class V65GraphControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document = v65.strict_json(v65._read(ROOT, v65.AUTHORITY)[0])
        cls.graphs = v65._read_graphs(ROOT, cls.document)
        cls.baseline = v65.source64.source_maps(
            v65.strict_json(v65._read(ROOT, v65.retained.AUTHORITY)[0]),
            v65.source64.load_relation(ROOT),
            *v65.source64.anchor_bytes(ROOT, v65.source64.load_relation(ROOT)))

    def test_complete_real_eight_graphs_have_only_two_feature_additions(self):
        actual = v65.graph_transition(self.graphs)
        self.assertEqual(actual, self.document["graph_transition"])
        self.assertEqual(len(self.graphs), 8)
        self.assertEqual(v65.target_paths(self.graphs), sorted(self.document["source_maps"]["current"]["targets"]))
        for key in ("workspace_default", "workspace_all", "fuzz_default", "fuzz_all"):
            for kind in ("packages", "nodes"):
                self.assertEqual(actual[key][kind]["added"], [])
                self.assertEqual(actual[key][kind]["removed"], [])

    def test_default_candidate_activation_is_refused(self):
        value = copy.deepcopy(self.graphs)
        row = next(row for row in value["current_workspace_default"]["resolve"]["nodes"]
                   if row["id"] == "local:crates/trnm-mempool@0.1.0")
        row["features"].append("hia-mempool-typed-metadata-native")
        with self.assertRaisesRegex(ValueError, "complete graph differs"):
            v65.graph_transition(value)

    def test_fuzz_resolved_candidate_activation_is_refused(self):
        value = copy.deepcopy(self.graphs)
        row = next(row for row in value["current_fuzz_all"]["resolve"]["nodes"]
                   if row["id"] == "local:trillionnium/crates/trnm-mempool@0.1.0")
        row["features"].append("hia-mempool-typed-metadata-native")
        with self.assertRaisesRegex(ValueError, "complete graph differs"):
            v65.graph_transition(value)

    def test_candidate_feature_dependency_change_is_refused(self):
        value = copy.deepcopy(self.graphs)
        row = next(row for row in value["current_workspace_all"]["packages"] if row["name"] == "trnm-mempool")
        row["features"]["hia-mempool-typed-metadata-native"] = []
        with self.assertRaisesRegex(ValueError, "complete graph differs"):
            v65.graph_transition(value)

    def test_unrelated_package_dependency_mutation_is_refused(self):
        value = copy.deepcopy(self.graphs)
        row = next(row for row in value["current_workspace_default"]["packages"]
                   if row["name"] not in v65.FEATURES and row["dependencies"])
        row["dependencies"].pop()
        with self.assertRaisesRegex(ValueError, "complete graph differs"):
            v65.graph_transition(value)

    def test_target_omission_and_fabricated_denominator_are_refused(self):
        value = copy.deepcopy(self.graphs)
        row = next(row for row in value["current_workspace_default"]["packages"] if row["name"] == "trnm-mempool")
        row["targets"].pop()
        with self.assertRaisesRegex(ValueError, "complete graph differs"):
            v65.graph_transition(value)

    def test_graph_key_omission_is_refused(self):
        value = dict(self.graphs)
        del value["old_fuzz_all"]
        with self.assertRaisesRegex(ValueError, "eight normalized graph keys"):
            v65.graph_transition(value)

    def test_historical_graph_cannot_be_replaced_by_current(self):
        value = copy.deepcopy(self.graphs)
        value["old_workspace_default"] = value["current_workspace_default"]
        retained = v65.retained._read_graphs(ROOT, v65.strict_json(v65._read(ROOT, v65.retained.AUTHORITY)[0]))
        with self.assertRaisesRegex(ValueError, "frozen complete V63 graph"):
            v65.baseline_graphs(value, retained)

    def test_all_841_source_bindings_preserve_real_historical_presence(self):
        transition = v65.source_delta(self.document["source_maps"], self.baseline)
        self.assertEqual(transition, self.document["source_transition"])
        self.assertEqual(len(transition["newly_bound_entries"]), 153)
        self.assertGreater(transition["newly_bound_preexisting_count"], 0)
        self.assertGreater(transition["newly_bound_historically_absent_count"], 0)
        self.assertEqual(transition["newly_bound_preexisting_count"] +
                         transition["newly_bound_historically_absent_count"], 153)

    def test_unadmitted_retained_source_change_is_refused(self):
        value = copy.deepcopy(self.document["source_maps"])
        name = next(iter(value["current"]["readmes"]))
        value["current"]["readmes"][name]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "unadmitted retained source delta"):
            v65.source_delta(value, self.baseline)

    def test_known_changed_leaf_with_another_hash_is_refused(self):
        value = copy.deepcopy(self.document["source_maps"])
        value["current"]["documents"]["trillionnium/crates/trnm-mempool/Cargo.toml"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "finite retained source identity"):
            v65.source_delta(value, self.baseline)

    def test_missing_native_input_is_not_accepted_by_a_smaller_roster(self):
        value = copy.deepcopy(self.document["source_maps"])
        name = next(iter(self.document["source_transition"]["newly_bound_entries"]))
        del value["current"]["extra"][name]
        with self.assertRaisesRegex(ValueError, "complete expanded source counts"):
            v65.source_delta(value, self.baseline)

    def test_cross_field_duplicate_is_refused(self):
        value = copy.deepcopy(self.document["source_maps"]["current"])
        name = next(iter(value["targets"]))
        value["extra"][name] = value["targets"][name]
        with self.assertRaisesRegex(ValueError, "multiple fields"):
            v65.flatten(value)

    def test_full_unchanged_historical_authorities_replay(self):
        baseline, retained, binding = v65.frozen(ROOT)
        self.assertEqual(baseline, self.baseline)
        self.assertEqual(binding, self.document["frozen_authority_binding"])
        self.assertTrue(binding["complete_historical_replay_performed"])
        self.assertEqual(binding["historical_physical_source_count"], 81)
        self.assertEqual(len(binding["historical_git"]["entries"]), 69)
        self.assertEqual(v65.baseline_graphs(self.graphs, retained), self.document["baseline_graph_binding"])

    def test_full_current_native_rosters_are_exact_and_present(self):
        names, binding = v65.native_roster(ROOT)
        self.assertEqual(binding, self.document["native_input_roster"])
        self.assertEqual(len(binding["mempool_typed_current_v2"]), 96)
        self.assertEqual(len(binding["worker_subreaper_current_v2"]), 102)
        self.assertEqual(len(binding["worker_subreaper_publications"]), 2)
        self.assertLessEqual(names, set(v65.flatten(self.document["source_maps"]["current"])))

    def _documents(self):
        names = self.document["source_maps"]["old"]["documents"]
        old = {name: v65.git(ROOT, "show", v65.OLD + ":" + name, raw=True) for name in names}
        current = {name: v65._read(ROOT, name)[0] for name in names}
        return old, current

    def test_actual_manifests_admit_only_the_two_candidate_declarations(self):
        self.assertEqual(v65.manifest_transition(*self._documents()), self.document["manifest_transition"])

    def test_manifest_default_activation_is_refused(self):
        old, current = self._documents()
        path = "trillionnium/crates/trnm-mempool/Cargo.toml"
        self.assertEqual(current[path].count(b"default = []"), 1)
        current[path] = current[path].replace(b"default = []", b'default = ["hia-mempool-typed-metadata-native"]')
        with self.assertRaisesRegex(ValueError, "two explicit candidate features"):
            v65.manifest_transition(old, current)

    def test_manifest_candidate_dependency_change_is_refused(self):
        old, current = self._documents()
        path = "trillionnium/crates/trnm-worker-agent/Cargo.toml"
        self.assertEqual(current[path].count(b"worker-subreaper-candidate = []"), 1)
        current[path] = current[path].replace(b"worker-subreaper-candidate = []",
                                             b'worker-subreaper-candidate = ["worker-clock-candidate"]')
        with self.assertRaisesRegex(ValueError, "two explicit candidate features"):
            v65.manifest_transition(old, current)

    def test_lock_byte_changes_are_refused_even_with_identical_parsed_toml(self):
        old, current = self._documents()
        current[v65.LOCK] += b"\n"
        with self.assertRaisesRegex(ValueError, "registry lock changed"):
            v65.manifest_transition(old, current)

    def test_another_head_cannot_obtain_current_admission(self):
        with self.assertRaisesRegex(ValueError, "literal current head required"):
            v65.admit(ROOT, "0" * 40)


class V65PhysicalControls(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="trnm-v65-physical-")
        self.root = Path(self.temp.name).resolve()
        self.path = self.root / "source.rs"
        self.path.write_bytes(b"ordinary source\n")
        self.path.chmod(0o644)
        self.record = {"source.rs": v65.source_identity(self.path.read_bytes())}

    def tearDown(self):
        self.temp.cleanup()

    def test_unchanged_source_and_mode_have_a_stable_interval(self):
        first = v65._snapshot(self.root, self.record, {"source.rs": 0o644})
        self.assertEqual(v65._snapshot(self.root, self.record, {"source.rs": 0o644}), first)

    def test_source_byte_and_mode_changes_are_refused(self):
        self.path.write_bytes(b"different source\n")
        with self.assertRaisesRegex(ValueError, "source identity differs"):
            v65._snapshot(self.root, self.record)
        self.path.write_bytes(b"ordinary source\n")
        self.path.chmod(0o755)
        with self.assertRaisesRegex(ValueError, "full physical mode differs"):
            v65._snapshot(self.root, self.record, {"source.rs": 0o644})

    def test_hard_link_and_symbolic_link_are_refused(self):
        alias = self.root / "alias.rs"
        alias.hardlink_to(self.path)
        with self.assertRaises(ValueError):
            v65._snapshot(self.root, self.record)
        alias.unlink()
        self.path.rename(alias)
        self.path.symlink_to(alias)
        with self.assertRaises(ValueError):
            v65._snapshot(self.root, self.record)

    def test_historical_absence_and_dangling_alias_are_distinct(self):
        self.path.unlink()
        self.assertEqual(v65._snapshot(self.root, {"source.rs": None}, {"source.rs": None}), {"source.rs": None})
        self.path.symlink_to(self.root / "absent.rs")
        with self.assertRaisesRegex(ValueError, "absent source exists or aliases"):
            v65._snapshot(self.root, {"source.rs": None}, {"source.rs": None})

    def test_changed_archive_and_changed_payload_are_refused(self):
        document = v65.strict_json(v65._read(ROOT, v65.AUTHORITY)[0])
        archive = self.root / v65.GRAPHS
        archive.parent.mkdir(parents=True)
        original = v65._read(ROOT, v65.GRAPHS)[0]
        archive.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
        archive.chmod(0o644)
        with self.assertRaisesRegex(ValueError, "graph archive differs"):
            v65._read_graphs(self.root, document)
        changed = gzip.compress(b"{}", mtime=0)
        archive.write_bytes(changed)
        document["normalized_graph_archive"] = v65.identity(changed)
        with self.assertRaisesRegex(ValueError, "graph payload differs"):
            v65._read_graphs(self.root, document)

    def test_unreviewed_authority_bytes_are_refused_before_admission(self):
        authority = self.root / v65.AUTHORITY
        authority.parent.mkdir(parents=True)
        authority.write_bytes(v65._read(ROOT, v65.AUTHORITY)[0] + b"\n")
        authority.chmod(0o644)
        with self.assertRaisesRegex(ValueError, "unreviewed V65 authority bytes"):
            v65.authority(self.root)


if __name__ == "__main__":
    unittest.main(verbosity=2)
