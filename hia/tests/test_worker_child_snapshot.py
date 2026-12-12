"""Execute complete original child_ids, normal native owner and real same-process races."""
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from hia.platform.worker_child_snapshot import build as native_build, original
from hia.platform.worker_child_snapshot.contract import (
    BORROWED_ENTRY, BORROWED_RELEASE, SCAN_ENTRY, REQUIRED_NATIVE_INPUTS, validate_image,
)
from hia.platform.worker_child_snapshot.qualify import prepared_image, qualify


class WorkerChildSnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("HIA_WORKER_CHILD_SNAPSHOT_EVIDENCE")
        if selected:
            cls.directory = Path(selected)
            if not cls.directory.is_absolute():
                raise ValueError("HIA_WORKER_CHILD_SNAPSHOT_EVIDENCE must be an absolute fresh directory")
            cls.directory.mkdir(parents=True, exist_ok=False)
        else:
            cls.directory = Path(tempfile.mkdtemp(prefix="trnm-worker-child-snapshot-"))
        print("Retained Worker child snapshot evidence: " + str(cls.directory), file=sys.stderr, flush=True)
        selected_build = os.environ.get("HIA_WORKER_CHILD_SNAPSHOT_PREPARED")
        cls.prepared = Path(selected_build) if selected_build else None
        cls.proof = qualify(cls.directory / "qualification", prepared=cls.prepared)
        cls.native = cls.prepared or cls.directory / "qualification/native"

    def test_complete_original_normal_entry_error_precedence_and_fatal_prefixes(self):
        proof = self.proof
        self.assertEqual(proof["status"], "PASS")
        self.assertEqual(proof["observation_count"], 37)
        self.assertEqual(proof["protocol_count"], 16)
        self.assertTrue(proof["normal_elf_executed_separately"])
        self.assertTrue(proof["same_process_full_original_compared"])
        self.assertFalse(proof["ordinary_native_runtime_has_host_language"])
        rows = {row["name"]: row for row in proof["observations"]}
        self.assertEqual(len(rows["normal-repeated"]["frames"]), 16)
        for row in proof["observations"]:
            if "same_original_outcome" in row:
                with self.subTest(name=row["name"]):
                    self.assertTrue(row["same_original_outcome"])
                    self.assertEqual(row["native"]["exit_code"], row["original"]["exit_code"])
                    self.assertEqual(row["native"]["extra_stdout_bytes"], 0)
                    self.assertEqual(row["original"]["extra_stdout_bytes"], 0)
        fatal = [row for row in proof["observations"]
                 if "same_original_outcome" in row and row["native"]["exit_code"] != 0]
        self.assertEqual(len(fatal), 6)
        self.assertEqual(sum(len(row["frames"]) == 4 for row in fatal), 2)
        self.assertEqual({row["native"]["exit_code"] for row in fatal}, {-6, 101})
        self.assertEqual(rows["expired-getdents-5"]["frames"][0]["native"]["native"]["outcome"], 2)
        self.assertEqual(rows["expired-getdents-2"]["frames"][0]["native"]["native"]["outcome"], 0)
        self.assertEqual(rows["expired-directory-open-13"]["frames"][0]["native"]["native"]["detail"], 13)
        selected_libc = proof["build"]["libc_profile"]
        self.assertEqual(selected_libc, proof["original_build"]["libc_profile"])
        self.assertEqual(rows["normal-stat-and-close-13"]["original"]["loaded_libc"], selected_libc)
        expected_detail = selected_libc["failed_construction_detail"]
        construction = rows["normal-stat-and-close-13"]["frames"]
        self.assertEqual(len(construction), 2)
        for frame in construction:
            native = frame["native"]["native"]
            reference = frame["original"]["original"]
            self.assertEqual((native["outcome"], native["stage"], native["detail"]), (1, 1, expected_detail))
            self.assertEqual((reference["outcome"], reference["detail"]), (1, expected_detail))
            self.assertEqual(native["directory_close"], -5)
            self.assertEqual((native["children"], native["changed_tasks"]), ([], False))
            self.assertEqual(native["deadline"], reference["deadline"])

    def test_real_tasks_children_rescan_and_owned_result_lifetimes(self):
        rows = {row["name"]: row for row in self.proof["observations"]}
        owned = rows["same-process-owned-children"]
        self.assertTrue(owned["complete"])
        self.assertEqual(owned["same_process_comparisons"], 19)
        for frame in owned["observations"][:16]:
            self.assertEqual(frame["native"]["tasks"], 4)
            self.assertEqual(len(frame["native"]["children"]), 6)
            self.assertEqual(frame["native"]["children"], frame["original"]["children"])
        lifetime = rows["independent-owned-result-lifetimes"]
        self.assertTrue(lifetime["complete"])
        held = lifetime["observation"]["held"]["native_results"]
        self.assertEqual(len(held), 2)
        self.assertTrue(all(len(item["footprints"]) == 3 and all(size > 0 for _, size in item["footprints"])
                            for item in held))
        race = rows["same-process-actual-task-disappearance"]
        self.assertTrue(race["complete"])
        self.assertEqual(len(race["observation"]["windows"]), 2)
        self.assertTrue(race["observation"]["race"]["native"]["changed_tasks"])
        self.assertTrue(race["observation"]["race"]["original"]["changed_tasks"])
        self.assertFalse(race["observation"]["complete_rescan"]["native"]["changed_tasks"])
        path = self.directory / "qualification/same-process-actual-task-disappearance"
        trace = json.loads((path / "kernel-race.json").read_bytes())
        self.assertFalse(trace["registers_or_memory_modified"])
        for index, window in enumerate(trace["windows"]):
            raw = (path / f"getdents-{index}.bin").read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), window["kernel_bytes_sha256"])
            self.assertIn(str(window["tid"]).encode().hex(), window["names_hex"])
            self.assertLess(window["disappeared_before_resume_ns"], window["absolute_deadline_ns"])

    def test_altered_image_self_reported_hash_entry_and_source_omission_are_refused(self):
        image, proof = prepared_image(self.native)
        directory = self.directory / "mutated-prepared"
        directory.mkdir()
        for offset in (0, 24, SCAN_ENTRY, BORROWED_ENTRY, BORROWED_RELEASE, 8192, 73728, len(image)-1):
            with self.subTest(offset=offset):
                mutated = bytearray(image)
                mutated[offset] ^= 1
                changed = copy.deepcopy(proof)
                changed["artifacts"]["worker-child-snapshot"]["sha256"] = hashlib.sha256(mutated).hexdigest()
                (directory / "worker-child-snapshot.elf").write_bytes(mutated)
                (directory / "build.json").write_text(json.dumps(changed))
                with self.assertRaisesRegex(ValueError, "Reviewed actual snapshot image differs"):
                    prepared_image(directory)
        (directory / "worker-child-snapshot.elf").write_bytes(image)
        for key in ("borrowed_qualification_entry_offset", "borrowed_qualification_release_offset",
                    "normal_and_borrowed_use_same_scan_offset", "normal_and_borrowed_use_same_result_builder_offset"):
            with self.subTest(key=key):
                changed = copy.deepcopy(proof)
                changed[key] += 1
                (directory / "build.json").write_text(json.dumps(changed))
                with self.assertRaisesRegex(ValueError, "Transferred snapshot call contract differs"):
                    prepared_image(directory)
        selected = proof["libc_profile"]["profile"]
        opposite = "construction-errno" if selected == "cleanup-errno" else "cleanup-errno"
        other_image = (self.native / (opposite + ".elf")).read_bytes()
        validate_image(other_image, profile=opposite)
        with self.assertRaisesRegex(ValueError, "Reviewed actual snapshot image differs"):
            validate_image(other_image, profile=selected)
        changed = copy.deepcopy(proof)
        changed["libc_profile"]["profile"] = opposite
        (directory / "build.json").write_text(json.dumps(changed))
        with self.assertRaisesRegex(ValueError, "Directory-construction libc identity changed"):
            prepared_image(directory)
        for name in sorted(REQUIRED_NATIVE_INPUTS):
            with self.subTest(name=name):
                changed = copy.deepcopy(proof)
                del changed["source_inputs"][name]
                (directory / "build.json").write_text(json.dumps(changed))
                with self.assertRaisesRegex(ValueError, "source closure is incomplete or unreviewed"):
                    prepared_image(directory)

    def test_original_and_native_source_guards_and_full_input_fence(self):
        changed = self.directory / "changed-original.rs"
        raw = original.ORIGINAL.read_bytes()
        needle = b"        fn child_ids(deadline: Instant) -> Result<(BTreeSet<u32>, bool)> {"
        self.assertEqual(raw.count(needle), 1)
        changed.write_bytes(raw.replace(needle, needle + b" // altered original"))
        with patch.object(original, "ORIGINAL", changed):
            with self.assertRaisesRegex(ValueError, "Retained complete Worker child_ids source changed"):
                original.fixture_source()
        changed_adapter = self.directory / "changed-adapter"
        changed_adapter.mkdir()
        raw = (native_build.HERE / "adapter_linux_x64.S").read_bytes()
        (changed_adapter / "adapter_linux_x64.S").write_bytes(raw + b"\n# changed source\n")
        with patch.object(native_build, "HERE", changed_adapter):
            with self.assertRaisesRegex(ValueError, "Reviewed snapshot syscall source changed"):
                native_build.reference(changed_adapter)
        inputs = self.proof["source_inputs"]
        for name in ("hia/platform/worker_child_snapshot/abi.json", "hia/platform/worker_child_snapshot/README.md",
                     "hia/platform/worker_subreaper_install/original.py", "hia/tests/test_worker_proc_identity.py",
                     "hia/tests/test_worker_child_snapshot.py", "trillionnium/Cargo.lock", "rust-toolchain.toml"):
            with self.subTest(name=name):
                self.assertIn(name, inputs)
                self.assertEqual(inputs[name], hashlib.sha256((original.ROOT / name).read_bytes()).hexdigest())
        self.assertEqual(set(self.proof["build"]["source_inputs"]), REQUIRED_NATIVE_INPUTS)
        self.assertEqual(self.proof["build"]["emitter_atomic_refusals"], 9)


if __name__ == "__main__":
    unittest.main()
