"""Exact two-stage source controls; no simulated Worker or ARM execution claims."""
import copy
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from hia.platform.mempool_durable_node_v1 import publish as checked
from hia.platform.worker_proc_source_v1 import source_history as legacy, publish as worker
from hia.platform.worker_proc_children_source_v1 import source_history as history
from hia.platform.worker_proc_arm_source_v1 import publish as arm


class WorkerProcChildrenSourceHistory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.value = history.contract()

    def test_actual_two_stage_git_roundtrip_and_exact_hunk_rosters(self):
        self.assertEqual([len(row["hunks"]) for row in self.value["children"]["files"].values()], [1, 2, 4])
        self.assertEqual([len(row["hunks"]) for row in self.value["identity"]["files"].values()], [1, 2, 5])
        self.assertEqual(tuple(self.value["children"]["files"]), legacy.PATHS)
        for name in history.PATHS:
            with self.subTest(path=name):
                physical = checked.read_file(history.ROOT / name)
                intermediate = history.predecessor_blob(history.ROOT, name)
                oldest = legacy.blob(history.ROOT, name)
                self.assertEqual(history.inverse(name, physical, self.value), oldest)
                self.assertEqual(history.forward(name, oldest, self.value), physical)
                self.assertEqual(legacy.project(physical, self.value["children"]["files"][name], reverse=True),
                                 intermediate)
                self.assertEqual(legacy.inverse(name, intermediate, self.value["identity"]), oldest)

    def test_unchanged_legacy_validator_still_refuses_physical_children(self):
        for path in (legacy.CONTRACT, history.LEGACY_VALIDATOR):
            self.assertEqual(checked.read_file(history.ROOT / path),
                             history.predecessor_blob(history.ROOT, path))
        with self.assertRaisesRegex(ValueError, "complete current source identity"):
            legacy.contract(history.ROOT)
        self.assertEqual(len(self.value["identity"]["original_publishers"]), 10)
        for name, expected in self.value["identity"]["original_publishers"].items():
            self.assertEqual(history.identity(legacy.blob(history.ROOT, name)), expected)
            self.assertEqual(history.identity(checked.read_file(history.ROOT / name)), expected)

    def test_temporary_identity_view_keeps_physical_source_and_head_unchanged(self):
        before = {name: (checked.read_file(history.ROOT / name),
                         stat.S_IMODE((history.ROOT / name).stat().st_mode)) for name in history.PATHS}
        head = history.git(history.ROOT, "rev-parse", "HEAD")
        with history.identity_view() as view:
            self.assertNotEqual(view, history.ROOT)
            self.assertEqual(legacy.contract(view), self.value["identity"])
            for name in history.PATHS:
                self.assertEqual(checked.read_file(view / name), history.predecessor_blob(history.ROOT, name))
        self.assertFalse(view.exists())
        self.assertEqual(before, {name: (checked.read_file(history.ROOT / name),
                                        stat.S_IMODE((history.ROOT / name).stat().st_mode))
                                  for name in history.PATHS})
        self.assertEqual(history.git(history.ROOT, "rev-parse", "HEAD"), head)

    def test_unreviewed_current_owner_bytes_refuse(self):
        read = checked.read_file
        for name in history.PATHS:
            raw = read(history.ROOT / name)
            for modified in (raw + b"\n", b" " + raw, raw[:-1]):
                def changed(path, *, selected=name, body=modified):
                    return body if Path(path) == history.ROOT / selected else read(path)
                with self.subTest(path=name, bytes=len(modified)), \
                        patch.object(checked, "read_file", side_effect=changed), \
                        self.assertRaisesRegex(ValueError, "complete current source identity"):
                    history.contract()

    def test_changed_contracts_validator_and_original_publishers_refuse(self):
        read = checked.read_file
        for name in (history.CONTRACT, legacy.CONTRACT, history.LEGACY_VALIDATOR, *legacy.ORIGINALS):
            def changed(path, *, selected=name):
                raw = read(path)
                return raw + b"\n" if Path(path) == history.ROOT / selected else raw
            with self.subTest(path=name), patch.object(checked, "read_file", side_effect=changed), \
                    self.assertRaises(ValueError):
                history.contract()

    def test_actual_predecessor_tree_and_ancestry_are_required(self):
        real_git = history.git
        def wrong_tree(root, *args):
            return b"0" * 40 + b"\n" if args == ("rev-parse", history.PREDECESSOR + "^{tree}") else real_git(root, *args)
        with patch.object(history, "git", side_effect=wrong_tree), \
                self.assertRaisesRegex(ValueError, "actual children predecessor tree"):
            history.contract()
        def unrelated(root, *args):
            if args == ("merge-base", "--is-ancestor", history.PREDECESSOR, "HEAD"):
                raise subprocess.CalledProcessError(1, ["git", *args])
            return real_git(root, *args)
        with patch.object(history, "git", side_effect=unrelated), \
                self.assertRaises(subprocess.CalledProcessError):
            history.contract()

    def test_actual_intermediate_git_blobs_cannot_be_substituted(self):
        original = history.predecessor_blob
        for name in history.PATHS:
            def changed(root, path, *, selected=name):
                raw = original(root, path)
                return raw + b"\n" if path == selected else raw
            with self.subTest(path=name), patch.object(history, "predecessor_blob", side_effect=changed), \
                    self.assertRaisesRegex(ValueError, "exact children source round trip"):
                history.contract()

    def test_co_mutated_chain_or_reordered_stages_cannot_gain_admission(self):
        variants = []
        for stage in ("children", "identity"):
            changed = copy.deepcopy(self.value)
            changed[stage]["files"][history.PATHS[0]]["current"]["sha256"] = "0" * 64
            variants.append(changed)
            changed = copy.deepcopy(self.value)
            changed[stage]["files"][history.PATHS[1]]["hunks"][0]["current_start"] += 1
            variants.append(changed)
        variants.extend(({"identity": self.value["children"], "children": self.value["identity"]},
                         {**self.value, "unreviewed": True}))
        raw = checked.read_file(history.ROOT / history.PATHS[0])
        for index, value in enumerate(variants):
            with self.subTest(mutation=index), self.assertRaises(ValueError):
                history.inverse(history.PATHS[0], raw, value)

    def test_intermediate_source_and_unknown_paths_are_not_current_children(self):
        for name in history.PATHS:
            with self.subTest(path=name), self.assertRaisesRegex(ValueError, "complete current source identity"):
                history.inverse(name, history.predecessor_blob(history.ROOT, name), self.value)
        for function in (history.inverse, history.forward):
            with self.assertRaisesRegex(ValueError, "unreviewed children"):
                function(legacy.PREFIX + "src/main.rs", b"unreviewed", self.value)
        with self.assertRaisesRegex(ValueError, "unreviewed children predecessor"):
            history.predecessor_blob(history.ROOT, "outside.rs")

    def test_owner_mode_changes_and_linked_source_are_refused(self):
        with history.identity_view() as view:
            for name in history.PATHS:
                (view / name).write_bytes(checked.read_file(history.ROOT / name))
            target = view / history.PATHS[0]
            target.chmod(0o600)
            with self.assertRaisesRegex(ValueError, "owner mode"):
                history.contract(view)
            target.chmod(0o644)
            target.unlink()
            target.symlink_to(history.ROOT / history.PATHS[0])
            with self.assertRaises(ValueError):
                history.contract(view)
        with tempfile.TemporaryDirectory() as folder:
            alias = Path(folder) / "source"
            alias.symlink_to(history.ROOT, target_is_directory=True)
            with self.assertRaises(ValueError):
                history.contract(alias)

    def test_physical_source_interval_change_is_refused(self):
        read = checked.read_file
        selected = history.ROOT / history.PATHS[0]
        count = 0
        def changed(path):
            nonlocal count
            raw = read(path)
            if Path(path) == selected:
                count += 1
                if count > 1:
                    return raw + b"\n"
            return raw
        with patch.object(checked, "read_file", side_effect=changed), \
                self.assertRaisesRegex(ValueError, "physical children source interval"):
            history.contract()

    def test_successor_proof_keeps_both_frozen_contracts_and_execution_scope(self):
        value = history.proof(self.value)
        self.assertEqual(value["children_contract"]["sha256"], history.CONTRACT_SHA256)
        self.assertEqual(value["identity_contract"]["sha256"], legacy.CONTRACT_SHA256)
        self.assertEqual(value["children_predecessor_commit"], history.PREDECESSOR)
        self.assertEqual(value["historical_source_parent_commit"], legacy.PARENT)
        self.assertIs(value["original_identity_contract_changed"], False)
        self.assertIs(value["historical_results_used_as_current_qualification"], False)

    def test_x64_new_namespace_preserves_original_identity_proof(self):
        before = {"sources": {"prior.rs": history.identity(b"retained")},
                  worker.LEGACY_FIELD: {"schema": "trnm.worker-proc-current-source.v1", "retained": True}}
        old = copy.deepcopy(before)
        physical = {**before["sources"], worker.SELF: history.identity(b"publisher")}
        value = worker.rebound(before, history.encoded(before), physical, self.value, history.identity(b"receipt"))
        self.assertEqual(before, old)
        self.assertEqual(value[worker.LEGACY_FIELD], old[worker.LEGACY_FIELD])
        proof = value[worker.FIELD]
        self.assertEqual(proof["schema"], "trnm.worker-proc-children-current-source.v1")
        self.assertEqual(proof["source_history"], history.proof(self.value))
        self.assertEqual(proof["predecessor_proc_source_binding"], history.identity(history.encoded(old[worker.LEGACY_FIELD])))
        self.assertIs(proof["ordinary_worker_execution_claimed"], False)
        self.assertIs(proof["aarch64_execution_claimed"], False)
        with self.assertRaisesRegex(ValueError, "unexpectedly claims"):
            worker.rebound(value, history.encoded(value), physical, self.value, history.identity(b"receipt"))

    def test_x64_requires_both_ordinary_publications_before_original_production(self):
        for module in (worker.proc, worker.children):
            with self.subTest(publication=module.__name__), \
                    patch.object(worker.history, "contract", return_value=self.value), \
                    patch.object(worker.proc, "verify_existing", return_value={}), \
                    patch.object(worker.children, "verify_existing", return_value={}), \
                    patch.object(module, "verify_existing", side_effect=ValueError("actual ordinary publication absent")), \
                    patch.object(worker.original, "snapshot") as original, \
                    self.assertRaisesRegex(ValueError, "actual ordinary publication absent"):
                worker.snapshot()
            original.assert_not_called()

    def test_each_arm_addition_set_preserves_all_original_roster_pins(self):
        additions = history.arm_additions(history.ROOT, arm.SOURCE_ROSTERS)
        self.assertEqual(set(additions), set(arm.PROFILES))
        for profile, (prefix, manifest_name, *unused) in arm.PROFILES.items():
            original = arm.decode(checked.read_file(arm.ROOT / (prefix + manifest_name)))
            # A previously emitted successor may already contain the declared additions.
            registry_additions = arm.registry.arm_additions(profile, arm.ROOT)
            names = sorted(set(original["sources"]) - set(additions[profile]) - registry_additions)
            self.assertEqual({**arm.identity(arm.encoded(names)), "count": len(names)}, arm.SOURCE_ROSTERS[profile])
            current = sorted(set(names) | set(additions[profile]) | registry_additions)
            with self.subTest(profile=profile):
                arm.check_source_roster(profile, current)
                for changed in (current[1:], current + ["hia/undeclared-arm-input.hepta"],
                                [name for name in current if name != additions[profile][0]],
                                [name for name in current if name != names[0]]):
                    with self.assertRaises(ValueError):
                        arm.check_source_roster(profile, changed)

    def test_arm_addition_contract_cannot_rebind_old_rosters(self):
        rosters = copy.deepcopy(arm.SOURCE_ROSTERS)
        rosters["process"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "unchanged independent ARM"):
            history.arm_additions(history.ROOT, rosters)
        read = checked.read_file
        def changed(path):
            raw = read(path)
            return raw + b"\n" if Path(path) == history.ROOT / history.ARM_ADDITIONS else raw
        with patch.object(checked, "read_file", side_effect=changed), \
                self.assertRaisesRegex(ValueError, "frozen ARM children source additions"):
            history.arm_additions(history.ROOT, arm.SOURCE_ROSTERS)


if __name__ == "__main__":
    unittest.main()
