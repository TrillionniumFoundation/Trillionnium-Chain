#!/usr/bin/env python3
"""Finite V4 contract controls; never a current native or cryptographic run."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
import w1_qrom_current_provider_v4 as v3

ROOT = Path(__file__).resolve().parents[2]

class CurrentProviderV4Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (ROOT / v3.PROFILE).read_bytes()
        cls.profile = v3.strict_json(cls.raw)
        cls.historical_raw = (ROOT / v3.V2_CONTRACT).read_bytes()
        cls.historical = v3.strict_json(cls.historical_raw)
        cls.baseline = deepcopy(cls.profile["baseline_inputs"])
        cls.current = deepcopy(cls.baseline)
        cls.current.update(cls.profile["current_deltas"])

    def refusal(self, function, *args):
        with self.assertRaises((v3.StructuralError, OSError)):
            function(*args)

    def test_actual_profile_and_historical_contract_have_exact_digests(self):
        self.assertEqual(v3.sha(self.raw), v3.PROFILE_SHA256)
        self.assertEqual(v3.sha(self.historical_raw), v3.V2_CONTRACT_SHA256)
        self.assertEqual(len(v3.validate_profile(self.profile, self.historical)), 156)
        previous = v3.strict_json(v3.read_regular(ROOT, v3.PRESERVED_CURRENT_V3["profile"]))
        v3.validate_previous_v3(self.profile, previous)
        self.assertIsNone(self.profile["dependency_update_candidate"]["source_commit"])
        self.assertFalse(self.profile["dependency_update_candidate"]["metadata_or_native_qualification_transferred"])

    def test_v1_and_v2_orchestration_are_separate_from_156_inputs(self):
        paths = set(v3.HISTORICAL_ORCHESTRATION)
        self.assertEqual(len(paths), 4)
        self.assertIn("scripts/w1_qrom_implementation_audit.py", paths)
        self.assertIn("config/pon/w1-qrom-implementation-v1.json", paths)
        self.assertTrue(paths.isdisjoint(self.baseline))
        raw = {p: v3.read_regular(ROOT, p) for p in paths}
        v3.validate_preserved_orchestration(raw, raw, raw)

    def test_historical_orchestration_current_baseline_and_worktree_drift_is_refused(self):
        raw = {p: v3.read_regular(ROOT, p) for p in v3.HISTORICAL_ORCHESTRATION}
        for domain in range(3):
            for path in ("scripts/w1_qrom_implementation_audit.py", "config/pon/w1-qrom-implementation-v1.json"):
                copies = [deepcopy(raw), deepcopy(raw), deepcopy(raw)]
                copies[domain][path] += b"\n"
                self.refusal(v3.validate_preserved_orchestration, *copies)

    def test_executed_reader_is_read_at_exact_bounded_regular_path(self):
        self.assertEqual(v3.read_executed_self(ROOT), (ROOT / v3.SELF).read_bytes())
        self.refusal(v3.read_executed_self, ROOT.parent)

    def test_explicit_new_schema_cannot_be_relabelled_v2_or_qualified(self):
        for key, value in (("schema", "TRNM-W1-QROM-IMPLEMENTATION-CONTRACT2"),
                           ("status", "PASS"), ("scope", "full-quantum-proof")):
            changed = deepcopy(self.profile); changed[key] = value
            self.refusal(v3.validate_profile, changed, self.historical)

    def test_unknown_fifth_or_missing_fourth_delta_is_refused(self):
        added = deepcopy(self.profile)
        path = next(p for p in self.baseline if p not in v3.DELTA_PATHS)
        added["current_deltas"][path] = deepcopy(self.baseline[path])
        self.refusal(v3.validate_profile, added, self.historical)
        removed = deepcopy(self.profile); removed["current_deltas"].pop("trillionnium/Cargo.lock")
        self.refusal(v3.validate_profile, removed, self.historical)

    def test_changed_historical_contract_or_mathematical_budget_is_refused(self):
        changed = deepcopy(self.historical); changed["lifetime_budget"]["policy_adopted"] = True
        self.refusal(v3.validate_profile, self.profile, changed)
        changed = deepcopy(self.historical); changed["proof_obligations"].pop()
        self.refusal(v3.derive_structural_view, changed, self.profile)
        changed = deepcopy(self.profile); changed["historical_v2_contract"]["sha256"] = "0" * 64
        self.refusal(v3.validate_profile, changed, self.historical)

    def test_all_qualification_flags_and_null_are_strict(self):
        for key, value in self.profile["qualification"].items():
            for replacement in (True, 0, "false"):
                changed = deepcopy(self.profile); changed["qualification"][key] = replacement
                self.refusal(v3.validate_profile, changed, self.historical)
        changed = deepcopy(self.profile)
        changed["reviewed_input_observation"]["is_runtime_tested_commit_claim"] = 0
        self.refusal(v3.validate_profile, changed, self.historical)

    def test_baseline_commit_tree_and_provider_labels_are_fixed(self):
        for key, value in (("baseline_commit", "0"*40), ("baseline_tree", "1"*40),
                           ("historical_provider", "RustCrypto/ml-dsa-0.1.3"),
                           ("current_provider", "RustCrypto/ml-dsa-0.1.1")):
            changed = deepcopy(self.profile); changed[key] = value
            self.refusal(v3.validate_profile, changed, self.historical)

    def test_original_refusals_cannot_be_removed_or_relabelled(self):
        changed = deepcopy(self.profile)
        changed["preserved_current_v3"]["expected_source_map_refusal"] = "PASS"
        self.refusal(v3.validate_profile, changed, self.historical)
        previous = v3.strict_json(v3.read_regular(ROOT, v3.PRESERVED_CURRENT_V3["profile"]))
        changed = deepcopy(self.profile)
        changed["current_deltas"]["trillionnium/Cargo.toml"]["sha256"] = "0" * 64
        self.refusal(v3.validate_previous_v3, changed, previous)
        for key in ("historical_v1_refusal", "historical_v2_refusal"):
            changed = deepcopy(self.profile); changed[key] = "PASS"
            self.refusal(v3.validate_profile, changed, self.historical)

    def test_view_changes_only_four_local_source_rows_and_new_schema(self):
        before = v3.canonical(self.historical)
        view = v3.derive_structural_view(self.historical, self.profile)
        self.assertEqual(view["schema"], v3.VIEW_SCHEMA)
        old = {r["path"]: r for r in self.historical["local_path_closure"]["files"]}
        new = {r["path"]: r for r in view["local_path_closure"]["files"]}
        self.assertEqual(set(old), set(new))
        self.assertEqual({p for p in old if old[p] != new[p]}, v3.DELTA_PATHS)
        for key in self.historical:
            if key not in ("schema", "local_path_closure"):
                self.assertEqual(view[key], self.historical[key])
        for key in self.historical["local_path_closure"]:
            if key != "files":
                self.assertEqual(view["local_path_closure"][key], self.historical["local_path_closure"][key])
        self.assertEqual(v3.canonical(self.historical), before)

    def test_view_is_a_private_copy_and_never_mutates_original_module_data(self):
        before = v3.canonical(self.historical)
        view = v3.derive_structural_view(self.historical, self.profile)
        view["local_path_closure"]["files"][0]["bytes"] += 1
        self.assertEqual(v3.canonical(self.historical), before)

    def test_actual_map_requires_152_equal_and_exact_four_differences(self):
        v3.validate_actual_inputs(self.profile, self.baseline, self.current)
        self.assertEqual(sum(self.current[p] == self.baseline[p] for p in self.baseline), 152)
        changed = deepcopy(self.current)
        path = next(p for p in changed if p not in v3.DELTA_PATHS)
        changed[path]["sha256"] = "0"*64
        self.refusal(v3.validate_actual_inputs, self.profile, self.baseline, changed)

    def test_wrong_actual_current_oid_size_digest_or_mode_is_refused(self):
        for key, value in (("git_blob", "0"*40), ("sha256", "0"*64),
                           ("bytes", 42127), ("mode", "120000")):
            changed = deepcopy(self.current); changed["trillionnium/Cargo.lock"][key] = value
            self.refusal(v3.validate_actual_inputs, self.profile, self.baseline, changed)

    def test_wrong_actual_baseline_and_incomplete_rosters_are_refused(self):
        changed = deepcopy(self.baseline); changed["trillionnium/Cargo.lock"]["sha256"] = "0"*64
        self.refusal(v3.validate_actual_inputs, self.profile, changed, self.current)
        changed = deepcopy(self.current); changed.pop("trillionnium/Cargo.lock")
        self.refusal(v3.validate_actual_inputs, self.profile, self.baseline, changed)

    def test_current_execution_requires_exact_actual_head(self):
        commit = self.profile["reviewed_input_observation"]["commit"]
        tree = self.profile["reviewed_input_observation"]["tree"]
        v3.validate_execution_identity(commit, tree, commit)
        for wanted in ("HEAD", commit[:12], None, "0"*40):
            self.refusal(v3.validate_execution_identity, commit, tree, wanted)
        self.refusal(v3.validate_execution_identity, commit, "wrong-tree", commit)

    def test_committed_local_rust_inventory_includes_sparse_omissions(self):
        entries = {p: {"kind": "blob", "mode": row["mode"]} for p, row in self.current.items()}
        v3.validate_committed_local_inventory(self.historical, entries)
        path = self.historical["local_path_closure"]["crate_roots"][0] + "/src/extra_observation.rs"
        entries[path] = {"kind": "blob", "mode": "100644"}
        self.refusal(v3.validate_committed_local_inventory, self.historical, entries)

    def test_committed_build_inputs_and_nonregular_rust_are_refused(self):
        entries = {p: {"kind": "blob", "mode": row["mode"]} for p, row in self.current.items()}
        changed = deepcopy(entries)
        changed[self.historical["local_path_closure"]["absent_build_inputs"][0]] = {"kind": "blob", "mode": "100644"}
        self.refusal(v3.validate_committed_local_inventory, self.historical, changed)
        changed = deepcopy(entries)
        path = next(p for p in changed if p.endswith(".rs"))
        changed[path]["mode"] = "120000"
        self.refusal(v3.validate_committed_local_inventory, self.historical, changed)

    def test_all_committed_local_source_leaves_and_directory_roots_are_regular(self):
        entries = {p: {"kind": "blob", "mode": row["mode"]} for p, row in self.current.items()}
        directory = self.historical["local_path_closure"]["crate_roots"][0] + "/src"
        for path in (directory, directory + "/ordinary_reference"):
            changed = deepcopy(entries); changed[path] = {"kind": "blob", "mode": "120000"}
            self.refusal(v3.validate_committed_local_inventory, self.historical, changed)

    def test_absent_build_input_committed_leaf_ancestor_is_refused(self):
        entries = {p: {"kind": "blob", "mode": row["mode"]} for p, row in self.current.items()}
        self.assertNotIn(".cargo", entries)
        for mode in ("120000", "100644", "160000"):
            changed = deepcopy(entries); changed[".cargo"] = {"kind": "blob", "mode": mode}
            self.refusal(v3.validate_committed_local_inventory, self.historical, changed)

    def test_provider_report_identity_status_and_qualification_are_checked(self):
        provider = SimpleNamespace(QUALIFICATION={"qualified": False, "bound": None})
        commit = self.profile["reviewed_input_observation"]["commit"]
        tree = self.profile["reviewed_input_observation"]["tree"]
        record = {"schema": "trnm-pq-source-provider-candidate-result-v4", "result": "PASS",
                  "status": "HOLD", "source_commit": commit, "source_tree": tree,
                  "qualification": deepcopy(provider.QUALIFICATION)}
        v3.validate_provider_observation(record, provider, commit, tree)
        for key, value in (("source_commit", "0"*40), ("source_tree", "0"*40),
                           ("result", "FAIL"), ("status", "QUALIFIED"),
                           ("qualification", {"qualified": 0, "bound": None}),
                           ("qualification", {"qualified": True, "bound": None})):
            changed = deepcopy(record); changed[key] = value
            self.refusal(v3.validate_provider_observation, changed, provider, commit, tree)

    def test_duplicate_and_nonfinite_json_are_refused(self):
        self.refusal(v3.strict_json, b'{"x":1,"x":2}')
        self.refusal(v3.strict_json, b'{"x":NaN}')

    def test_regular_file_budget_is_bounded_without_raising_original_ceiling(self):
        self.assertEqual(v3.MAX_BYTES, 2*1024*1024)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "ordinary").write_bytes(b"ordinary-source-bytes")
            self.assertEqual(v3.read_regular(root, "ordinary", 32), b"ordinary-source-bytes")
            for limit in (3, True, 0, v3.MAX_BYTES + 1):
                self.refusal(v3.read_regular, root, "ordinary", limit)

    def test_regular_file_and_ancestor_symlink_guards_remain(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "actual").mkdir(); (root / "actual" / "source").write_bytes(b"normal")
            (root / "file-alias").symlink_to(root / "actual" / "source")
            (root / "dir-alias").symlink_to(root / "actual", target_is_directory=True)
            self.refusal(v3.read_regular, root, "file-alias")
            self.refusal(v3.read_regular, root, "dir-alias/source")
            for path in ("", "../ordinary", "/ordinary", "actual/../source"):
                self.refusal(v3.read_regular, root, path)

    def test_full_actual_selected_source_bytes_match_reviewed_v3_inputs(self):
        # Source identity only. This finite check executes no target code or Git.
        for path, identity in self.current.items():
            raw = v3.read_regular(ROOT, path)
            self.assertEqual(len(raw), identity["bytes"], path)
            self.assertEqual(v3.sha(raw), identity["sha256"], path)
            self.assertEqual(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest(),
                             identity["git_blob"], path)

if __name__ == "__main__":
    unittest.main(verbosity=2)
