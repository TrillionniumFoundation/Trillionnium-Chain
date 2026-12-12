"""Complete original reaper, actual owned processes and source substitution gates."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from hia.platform.worker_descendant_reap import build as native_build, original
from hia.platform.worker_descendant_reap.contract import (
    BORROWED_ENTRY, BORROWED_RELEASE, FILE_GUARD, IMAGE_SHA256_BY_PROFILE, image_sha256, digest, validate_image,
)
from hia.platform.worker_descendant_reap.qualify import prepared_image, qualify


class WorkerDescendantReapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("HIA_WORKER_DESCENDANT_REAP_EVIDENCE")
        if selected:
            cls.directory = Path(selected)
            if not cls.directory.is_absolute():
                raise ValueError("HIA_WORKER_DESCENDANT_REAP_EVIDENCE must be an absolute fresh directory")
            cls.directory.mkdir(parents=True, exist_ok=False)
        else:
            cls.directory = Path(tempfile.mkdtemp(prefix="trnm-worker-descendant-reap-"))
        print("Retained Worker reaper evidence: " + str(cls.directory), file=sys.stderr, flush=True)
        cls.proof = qualify(cls.directory / "qualification")
        cls.native = cls.directory / "qualification/native"
        cls.rows = {row["name"]: row for row in cls.proof["observations"]}

    def test_complete_original_positive_owned_reaping_leader_pins_and_foreign_exclusion(self):
        proof = self.proof
        self.assertEqual(proof["status"], "PASS")
        self.assertEqual(proof["observation_count"], 24)
        self.assertEqual(proof["protocol_count"], 9)
        self.assertTrue(proof["original_bodies_unchanged"])
        self.assertFalse(proof["whole_worker_native"])
        self.assertFalse(proof["production_activation"])
        self.assertEqual(len(proof["original"]["declarations_sha256"]), 10)
        for name, count in (("leader-only", 0), ("one-adopted", 1), ("four-adopted", 4), ("foreign-child", 3)):
            for backend in ("original", "native"):
                with self.subTest(name=name, backend=backend):
                    actual = self.rows[name][backend]
                    self.assertEqual((actual["category"], actual["detail"]), (0, 0))
                    self.assertEqual(actual["children_reaped"], count)
                    self.assertTrue(actual["leader_waitable"])
                    self.assertTrue(actual["unrelated_waitable"])
                    self.assertEqual(actual["before_fds"], actual["after_fds"])
                    self.assertTrue(actual["released"])
            native = self.rows[name]["native"]["native"]
            self.assertEqual(native["children_reaped"], count)
            self.assertGreaterEqual(native["wait_calls"], count + 1)
            self.assertGreaterEqual(native["pidfd_opens"], count)

    def test_proc_race_retry_is_distinct_from_typed_wait_and_pidfd_failures(self):
        proc = self.rows["proc-read-3"]["native"]
        self.assertEqual((proc["category"], proc["detail"]), (1, 3))
        self.assertGreater(proc["native"]["retries"], 0)
        self.assertGreater(proc["native"]["scans"], 1)
        for code in (3, 4, 13):
            pidfd = self.rows[f"pidfd-{code}"]["native"]
            self.assertEqual((pidfd["category"], pidfd["detail"]), (2, code))
            self.assertEqual(pidfd["native"]["retries"], 0)
            self.assertEqual(pidfd["children_reaped"], 0)
        for label in ("leader-wait-10", "child-wait-10"):
            row = self.rows[label]["native"]
            self.assertEqual((row["category"], row["detail"]), (2, 10))
            self.assertEqual(row["native"]["retries"], 0)
        for label in ("live-leader", "live-adopted", "leader-wait-4", "child-wait-4", "expired"):
            row = self.rows[label]["native"]
            self.assertEqual((row["category"], row["detail"]), (7, 0))
            self.assertEqual(row["children_reaped"], 0)
        for label, expected in (("expired-missing", 16), ("expired-foreign", 17)):
            row = self.rows[label]["native"]
            self.assertEqual((row["category"], row["detail"]), (5, expected))
            self.assertEqual(row["native"]["wait_calls"], 0)
            self.assertEqual(row["native"]["last_clock_ns"], 0)

    def test_actual_normal_elf_protocol_and_persistent_successful_error_prefixes(self):
        rows = {row["name"]: row for row in self.proof["protocol"]}
        self.assertEqual(rows["eof"]["exit_code"], 0)
        self.assertEqual(rows["retained-prefix"]["exit_code"], 64)
        self.assertEqual(rows["retained-prefix"]["stdout_bytes"], 128)
        self.assertEqual(rows["repeated"]["stdout_bytes"], 16*128)
        self.assertEqual(self.proof["build"]["artifact"]["sha256"],
                         image_sha256(self.proof["libc_profile"]["profile"]))
        self.assertEqual(self.proof["build"]["emitter_atomic_refusals"], 9)
        self.assertFalse(self.proof["build"]["runtime_host_language"])
        self.assertFalse(self.proof["build"]["runtime_accepts_proc_bytes_or_child_list"])
        self.assertEqual(self.proof["build"]["borrowed_entry_offset"], BORROWED_ENTRY)
        self.assertEqual(self.proof["build"]["borrowed_release_offset"], BORROWED_RELEASE)

    def test_source_original_body_image_and_call_contract_substitution_are_refused(self):
        image, proof = prepared_image(self.native)
        target = self.directory / "mutated"
        target.mkdir()
        for name in IMAGE_SHA256_BY_PROFILE:
            (target / (name + ".elf")).write_bytes((self.native / (name + ".elf")).read_bytes())
        for offset in (0, 24, 176, BORROWED_ENTRY, BORROWED_RELEASE, FILE_GUARD, 16384, 65536, len(image)-1):
            with self.subTest(offset=offset):
                changed = bytearray(image)
                changed[offset] ^= 1
                modified = copy.deepcopy(proof)
                modified["artifact"]["sha256"] = digest(changed)
                (target / "worker-descendant-reap.elf").write_bytes(changed)
                (target / "build.json").write_text(json.dumps(modified))
                with self.assertRaisesRegex(ValueError, "Reviewed complete descendant reaper image differs"):
                    prepared_image(target)
        (target / "worker-descendant-reap.elf").write_bytes(image)
        for name in ("borrowed_entry_offset", "borrowed_release_offset", "emitter_atomic_refusals"):
            modified = copy.deepcopy(proof)
            modified[name] += 1
            (target / "build.json").write_text(json.dumps(modified))
            with self.assertRaisesRegex(ValueError, "Transferred reaper call contract differs"):
                prepared_image(target)
        for name in proof["source_inputs"]:
            modified = copy.deepcopy(proof)
            del modified["source_inputs"][name]
            (target / "build.json").write_text(json.dumps(modified))
            with self.assertRaisesRegex(ValueError, "Transferred reaper source closure differs"):
                prepared_image(target)
        altered = target / "original.rs"
        altered.write_bytes(original.ORIGINAL.read_bytes() + b"\n// substituted original\n")
        with patch.object(original, "ORIGINAL", altered):
            with self.assertRaisesRegex(ValueError, "Complete retained Worker reaper source changed"):
                original.fixture_source()
        (target / "adapter_linux_x64.S").write_bytes((native_build.HERE / "adapter_linux_x64.S").read_bytes()+b"\n")
        with patch.object(native_build, "HERE", target):
            with self.assertRaisesRegex(ValueError, "Reviewed descendant syscall source changed"):
                native_build.reference(target)
        for name, value in self.proof["source_inputs"].items():
            self.assertEqual(digest((original.ROOT / name).read_bytes()), value, name)

    def test_exact_libc_profile_and_cross_profile_substitution_are_refused(self):
        selected = self.proof["libc_profile"]
        self.assertEqual(self.proof["build"]["libc_profile"], selected)
        self.assertEqual(self.proof["build"]["snapshot"]["libc_profile"], selected)
        self.assertEqual(self.proof["original"]["libc_profile"], selected)
        self.assertEqual(set(self.proof["build"]["profile_images"]), set(IMAGE_SHA256_BY_PROFILE))
        for name, expected in IMAGE_SHA256_BY_PROFILE.items():
            image = (self.native / (name + ".elf")).read_bytes()
            self.assertEqual(digest(image), expected)
            validate_image(image, profile=name)
            other = next(key for key in IMAGE_SHA256_BY_PROFILE if key != name)
            with self.assertRaisesRegex(ValueError, "Reviewed complete descendant reaper image differs"):
                validate_image(image, profile=other)
        with self.assertRaisesRegex(ValueError, "Unknown descendant reaper libc profile"):
            validate_image(image, profile="unreviewed")
        target = self.directory / "profile-substitution"
        target.mkdir()
        for name in IMAGE_SHA256_BY_PROFILE:
            (target / (name + ".elf")).write_bytes((self.native / (name + ".elf")).read_bytes())
        image, proof = prepared_image(self.native)
        (target / "worker-descendant-reap.elf").write_bytes(image)
        changed = copy.deepcopy(proof)
        changed["libc_profile"]["profile"] = next(key for key in IMAGE_SHA256_BY_PROFILE if key != selected["profile"])
        (target / "build.json").write_text(json.dumps(changed))
        with self.assertRaisesRegex(ValueError, "Transferred reaper libc profile differs"):
            prepared_image(target)
        changed = copy.deepcopy(proof)
        changed["profile_images"] = {}
        (target / "build.json").write_text(json.dumps(changed))
        with self.assertRaisesRegex(ValueError, "Transferred reaper profile image roster differs"):
            prepared_image(target)


if __name__ == "__main__":
    unittest.main()
