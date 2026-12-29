"""Transactions and actual-current source controls for the M06 ARM successor.

TransactionControls run before publication. CurrentPublicationControls require
a real, accepted current three-carrier publication and never skip that gate.
"""
from __future__ import annotations
import copy
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from hia.platform.executor_schedule_arm_source_v1 import publish as p

arm = p.arm


class TransactionControls(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="trnm-m06-arm-transaction-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.baseline = {}
        for name in arm.OUTPUTS:
            raw = ("prior:" + name).encode()
            arm.put(self.root / name, raw, 0o644)
            self.baseline[name] = (raw, 0o644)
        self.captured = {name: arm.pin(self.root / name) for name in arm.OUTPUTS}
        self.files = {name: (("current:" + name).encode() if name in p.CHANGED_FILES else row[0])
                      for name, row in self.baseline.items()}
        self.preserved = {name: (self.root / name).stat().st_ino for name in p.PRESERVED_FILES}

    def intact_preserved(self):
        for name, inode in self.preserved.items():
            self.assertEqual(arm.read(self.root / name), self.baseline[name])
            self.assertEqual((self.root / name).stat().st_ino, inode)

    def no_temporary(self):
        self.assertEqual(list(self.root.rglob(".m06-arm-*")), [])

    def test_exact_ten_replace_and_twenty_inodes_preserved(self):
        called = []
        def validate():
            called.append(True)
            self.assertTrue(all(arm.read(self.root / n) == (self.files[n], 0o644) for n in arm.OUTPUTS))
        p.install_changed(self.root, self.files, self.baseline, self.captured, validate)
        self.assertEqual(called, [True])
        self.intact_preserved()
        self.no_temporary()

    def test_final_verification_failure_rolls_back_all_ten(self):
        def refuse():
            raise ValueError("actual final verification refusal")
        with self.assertRaisesRegex(ValueError, "actual final verification"):
            p.install_changed(self.root, self.files, self.baseline, self.captured, refuse)
        self.assertTrue(all(arm.read(self.root / n) == row for n, row in self.baseline.items()))
        self.intact_preserved()
        self.no_temporary()

    def test_third_replace_failure_restores_earlier_outputs(self):
        original = p.os.replace
        count = 0
        def fail_third(source, destination):
            nonlocal count
            count += 1
            if count == 3:
                raise OSError("third replacement failed")
            return original(source, destination)
        with mock.patch.object(p.os, "replace", side_effect=fail_third), self.assertRaisesRegex(OSError, "third"):
            p.install_changed(self.root, self.files, self.baseline, self.captured, lambda: None)
        self.assertTrue(all(arm.read(self.root / n) == row for n, row in self.baseline.items()))
        self.intact_preserved()
        self.no_temporary()

    def conflict(self, kind):
        changed = p.CHANGED_FILES[-1]
        def refuse():
            path = self.root / changed
            if kind == "delete":
                path.unlink()
            elif kind == "replace":
                path.unlink()
                arm.put(path, b"independent replacement", 0o644)
            elif kind == "mode":
                path.chmod(0o600)
            else:
                raise AssertionError("control kind")
            raise ValueError("final verifier failed after concurrent conflict")
        with self.assertRaisesRegex(ValueError, "final verifier failed") as caught:
            p.install_changed(self.root, self.files, self.baseline, self.captured, refuse)
        self.assertTrue(any("rollback conflicts preserved" in note for note in caught.exception.__notes__))
        for name, row in self.baseline.items():
            if name != changed:
                self.assertEqual(arm.read(self.root / name), row)
        path = self.root / changed
        if kind == "delete":
            self.assertFalse(path.exists())
        elif kind == "replace":
            self.assertEqual(arm.read(path), (b"independent replacement", 0o644))
        else:
            self.assertEqual(arm.read(path), (self.files[changed], 0o600))
        self.intact_preserved()
        self.no_temporary()

    def test_concurrent_delete_preserves_conflict_and_restores_others(self):
        self.conflict("delete")

    def test_concurrent_replacement_preserves_conflict_and_restores_others(self):
        self.conflict("replace")

    def test_concurrent_mode_change_preserves_conflict_and_restores_others(self):
        self.conflict("mode")

    def test_preexisting_change_refuses_without_overwriting(self):
        name = p.CHANGED_FILES[0]
        (self.root / name).write_bytes(b"independent current bytes")
        before = {n: arm.read(self.root / n) for n in arm.OUTPUTS}
        with self.assertRaises(ValueError):
            p.install_changed(self.root, self.files, self.baseline, self.captured, lambda: None)
        self.assertEqual({n: arm.read(self.root / n) for n in arm.OUTPUTS}, before)
        self.intact_preserved()
        self.no_temporary()

    def test_unrelated_twenty_output_mutation_refuses(self):
        files = dict(self.files)
        files[p.PRESERVED_FILES[0]] += b"x"
        with self.assertRaisesRegex(ValueError, "twenty unrelated"):
            p.install_changed(self.root, files, self.baseline, self.captured, lambda: None)
        self.assertTrue(all(arm.read(self.root / n) == row for n, row in self.baseline.items()))
        self.intact_preserved()
        self.no_temporary()


class CurrentPublicationControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # A missing or stale real publication is a failure, never a skip.
        cls.verified = p.verify_existing(p.ROOT)
        history, schedule, _, value, worker = p.admitted(p.ROOT)
        cls.value, cls.worker = value, worker
        cls.historical, cls.records, cls.prior = p.predecessor(p.ROOT, value)
        cls.captured = arm.materialized_sources(p.ROOT)
        cls.extra = p.physical_inputs(p.ROOT, cls.captured, schedule)
        cls.files = {name: arm.read(p.ROOT / name)[0] for name in arm.OUTPUTS}
        history.authorized(value)

    def validate(self, files):
        return p.validate_current(p.ROOT, files, self.captured, self.extra, self.value,
                                  self.worker, self.historical, self.records, self.prior)

    def mutate_manifest(self, profile, action):
        files = dict(self.files)
        prefix, name, _, binding, *_ = arm.PROFILES[profile]
        value = arm.decode(files[prefix + name])
        action(value)
        value[p.FIELD]["physical_current_source_map"] = arm.identity(arm.encoded(value["sources"]))
        raw = arm.encoded(value)
        files[prefix + name] = raw
        files[prefix + binding] = arm.typed(profile, value, raw, files)
        return files

    def test_real_complete_nine_carrier_verifier(self):
        self.assertEqual(self.validate(self.files), self.verified)
        self.assertEqual(self.verified["regenerated_file_count"], 10)
        self.assertEqual(self.verified["preserved_file_count"], 20)
        self.assertFalse(self.verified["execution_repeated_by_this_verification"])

    def test_source_row_deletion_and_consistent_renderer_reject(self):
        for profile in p.AFFECTED:
            def remove(value):
                name = next(name for name in sorted(value["sources"]) if name.endswith(".hepta"))
                del value["sources"][name]
            with self.subTest(profile=profile), self.assertRaisesRegex(ValueError, "source-name roster"):
                self.validate(self.mutate_manifest(profile, remove))

    def test_source_row_identity_and_consistent_renderer_reject(self):
        for profile in p.AFFECTED:
            def change(value):
                name = next(name for name in sorted(value["sources"]) if name.endswith(".hepta"))
                row = value["sources"][name]
                if "identity" in row:
                    row = row["identity"]
                row["sha256"] = "0" * 64
            with self.subTest(profile=profile), self.assertRaisesRegex(ValueError, "current ARM source bytes"):
                self.validate(self.mutate_manifest(profile, change))

    def test_unrelated_six_carriers_cannot_be_refreshed(self):
        for name in p.PRESERVED_FILES:
            files = dict(self.files)
            files[name] += b"\n"
            with self.subTest(path=name), self.assertRaisesRegex(ValueError, "six unrelated"):
                self.validate(files)

    def test_fixed_parent_and_transition_identity_reject(self):
        for key in ("parent_commit", "parent_tree"):
            def change(value):
                value[p.FIELD][key] = "0" * 40
            with self.subTest(field=key), self.assertRaisesRegex(ValueError, "transition proof"):
                self.validate(self.mutate_manifest("ack", change))

    def test_execution_claim_escalation_rejects(self):
        for key in ("ordinary_current_arm_worker_executed", "executor_schedule_arm_implementation_qualified"):
            def change(value):
                value[p.FIELD][key] = True
            with self.subTest(field=key), self.assertRaisesRegex(ValueError, "transition proof"):
                self.validate(self.mutate_manifest("flush", change))

    def test_old_worker_binding_cannot_be_rewritten(self):
        def change(value):
            value[arm.FIELD] = {}
        with self.assertRaises((ValueError, KeyError)):
            self.validate(self.mutate_manifest("log", change))

    def test_all_native_hex_encodings_remain_canonical(self):
        for profile in p.AFFECTED:
            prefix, _, name, *_ = arm.PROFILES[profile]
            for raw in (self.files[prefix + name].upper(), self.files[prefix + name] + b"\n"):
                if raw == self.files[prefix + name]:
                    continue
                files = dict(self.files)
                files[prefix + name] = raw
                with self.subTest(profile=profile), self.assertRaises(ValueError):
                    self.validate(files)

    def test_log_cannot_omit_its_generated_ack_dependency(self):
        prefix, manifest, *_ = arm.PROFILES["ack"]
        def change(value):
            del value["sources"][prefix + manifest]
        with self.assertRaisesRegex(ValueError, "source-name roster"):
            self.validate(self.mutate_manifest("log", change))

    def test_missing_output_cannot_shrink_publication(self):
        files = dict(self.files)
        del files[arm.OUTPUTS[-1]]
        with self.assertRaisesRegex(ValueError, "nine-carrier byte roster"):
            self.validate(files)


if __name__ == "__main__":
    unittest.main()
