"""Compare the persistent actual install boundary and reject forged sources."""
from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

from hia.platform.worker_subreaper_install import original
from hia.platform.worker_subreaper_install.build import bridge_reader
from hia.platform.worker_subreaper_install.qualify import qualify


class WorkerSubreaperInstallTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        retained = os.environ.get("HIA_WORKER_SUBREAPER_INSTALL_EVIDENCE")
        if retained:
            cls.directory = Path(retained)
            root = Path(__file__).resolve().parents[2]
            if (not cls.directory.is_absolute() or cls.directory.resolve() != cls.directory
                    or root in cls.directory.parents):
                raise ValueError("Install evidence must use a fresh real external directory")
            cls.directory.mkdir(mode=0o700)
        else:
            cls.directory = Path(tempfile.mkdtemp(prefix="trnm-worker-install-"))
        # Keep both successful and failed raw histories, including setUpClass
        # failures. CI uploads this same explicitly bound directory on always().
        print("Retained Worker install evidence: " + str(cls.directory), file=sys.stderr)
        cls.proof = qualify(cls.directory / "qualification")

    def test_actual_persistent_original_install_and_late_fatal_prefixes(self):
        proof = self.proof
        self.assertEqual(proof["status"], "PASS")
        self.assertEqual(proof["history_count"], 44)
        self.assertEqual(proof["original_matched_install_records"], 232)
        self.assertEqual(proof["protocol_observation_count"], 15)
        self.assertTrue(proof["original_build"]["complete_original_install_executed"])
        self.assertTrue(proof["file_and_pidfd_ebadf_io_safety_abort_observed"])
        self.assertEqual(proof["build"]["qualification_differing_byte_offsets"], [24])
        fatal = [row for row in proof["histories"] if row["terminal_command"] is not None]
        self.assertEqual(len(fatal), 9)
        self.assertEqual(sum(bool(row["records"]) for row in fatal), 3)
        for row in fatal:
            with self.subTest(history=row["name"]):
                self.assertTrue(row["complete_original_match"])
                self.assertEqual(row["native"]["exit_code"], row["original"]["exit_code"])
                self.assertIn(row["native"]["exit_code"], (101, -6))
                self.assertEqual(row["native"]["extra_stdout_bytes"], 0)
                self.assertEqual(row["original"]["extra_stdout_bytes"], 0)
                self.assertIn(len(row["records"]), (0, 4))

    def test_mutated_reader_header_read_close_or_parser_is_refused(self):
        reader = (self.directory / "qualification/native/reader/proc-identity.elf").read_bytes()
        self.assertEqual(len(bridge_reader(reader)), len(reader))
        for offset in (0, 24, 176 + 0x145, 176 + 0x26E, 176 + 0x2AA, 4096, len(reader) - 1):
            with self.subTest(offset=offset):
                changed = bytearray(reader)
                changed[offset] ^= 1
                with self.assertRaisesRegex(ValueError, "Frozen source-bound proc reader differs"):
                    bridge_reader(bytes(changed))
        with self.assertRaisesRegex(ValueError, "Frozen source-bound proc reader differs"):
            bridge_reader(reader[:-1])

    def test_original_install_and_dependency_capture_are_source_bound(self):
        mutated = self.directory / "changed-original.rs"
        raw = original.ORIGINAL.read_bytes()
        needle = b'            fs::read_dir("/proc/self/task")?;'
        self.assertEqual(raw.count(needle), 1)
        mutated.write_bytes(raw.replace(needle, b"            // removed real task directory check"))
        with patch.object(original, "ORIGINAL", mutated):
            with self.assertRaisesRegex(ValueError, "Retained Worker install source changed"):
                original.fixture_source()
        capture = self.directory / "forged-dependencies"
        capture.mkdir()
        (capture / "MANIFEST.json").write_text('{"members": []}\n')
        full_lock, packages = original.locked_packages()
        with self.assertRaisesRegex(ValueError, "Unqualified captured dependency manifest"):
            original.captured_dependencies(capture, full_lock, packages)


if __name__ == "__main__":
    unittest.main()
