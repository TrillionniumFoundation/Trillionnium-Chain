"""Source controls for the exact directory-sync journal source projection."""
from pathlib import Path
import os
import tempfile
import unittest

from hia.tests import worker_journal_original_v2 as original

ROOT = Path(__file__).resolve().parents[2]


class WorkerJournalOriginalV2Source(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = original.read_exact_source(ROOT / original.JOURNAL_PATH)
        if original.identity(cls.raw) != original.CANDIDATE:
            raise ValueError("These current controls require the exact qualified journal candidate")
        cls.prior = original.recover_original_worker_journal(cls.raw)

    def refused(self, raw):
        with self.assertRaisesRegex(ValueError, "Unrecognized complete journal source"):
            original.recover_original_worker_journal(raw)

    def test_current_source_has_exact_qualified_identity(self):
        self.assertEqual(original.identity(self.raw), original.CANDIDATE)
        self.assertEqual(original.identity(self.raw[:9343]), original.PREFIX)

    def test_candidate_recovers_historical_bytes_and_prefix(self):
        self.assertEqual(original.identity(self.prior), original.ORIGINAL)
        self.assertEqual(self.raw[:9343], self.prior[:9343])
        self.assertEqual(original.read_original_journal(ROOT / original.JOURNAL_PATH), self.prior)
        self.assertNotIn(b"write_task_identity_snapshot", self.prior)
        self.assertEqual(self.prior.count(b"pub(crate) fn next_task_id("), 1)

    def test_historical_original_passes_through_unchanged(self):
        self.assertIs(original.recover_original_worker_journal(self.prior), self.prior)

    def test_binding_captures_input_original_and_reader(self):
        binding = original.original_journal_binding(ROOT)
        self.assertEqual(binding["schema"], original.SCHEMA)
        self.assertEqual(binding["input"], {"path": original.JOURNAL_PATH, **original.CANDIDATE})
        self.assertEqual(binding["original"], {"path": original.JOURNAL_PATH, **original.ORIGINAL})
        self.assertEqual(binding["reader"], {
            "path": original.READER_PATH,
            **original.identity(original.read_exact_source(Path(original.__file__))),
        })
        self.assertTrue(binding["projection_applied"])
        self.assertTrue(binding["only_declared_complete_source_versions"])
        self.assertEqual(binding["unchanged_prefix"], original.PREFIX)
        self.assertEqual(original.read_exact_source(ROOT / original.JOURNAL_PATH), self.raw)

    def test_prefix_edit_is_refused(self):
        self.refused(bytes([self.raw[0] ^ 1]) + self.raw[1:])
        self.refused(self.raw[:9342] + bytes([self.raw[9342] ^ 1]) + self.raw[9343:])

    def test_writer_block_edit_is_refused(self):
        needle = b"            drop(guard);"
        self.assertEqual(self.raw.count(needle), 1)
        self.refused(self.raw.replace(needle, b"            drop(file);", 1))

    def test_either_state_branch_edit_is_refused(self):
        for after, _ in original.REPLACEMENTS:
            with self.subTest(statement=after):
                self.assertEqual(self.raw.count(after), 1)
                self.refused(self.raw.replace(after, after + b" ", 1))

    def test_added_tests_edit_is_refused(self):
        marker = b'mod task_identity_directory_sync_tests {'
        self.assertEqual(self.raw.count(marker), 1)
        self.refused(self.raw.replace(marker, marker + b"\n", 1))

    def test_appended_or_truncated_bytes_are_refused(self):
        for raw in (self.raw, self.prior):
            for changed in (raw + b"\n", raw + b"// unrelated\n", raw[:-1], raw[:9343]):
                with self.subTest(bytes=len(changed)):
                    self.refused(changed)
        self.refused(self.raw.split(original.TEST_MARKER, 1)[0])

    def test_alternate_format_or_mutable_input_is_refused(self):
        self.refused(self.raw.replace(b"\n", b"\r\n"))
        with self.assertRaisesRegex(ValueError, "immutable bytes"):
            original.recover_original_worker_journal(bytearray(self.raw))

    def test_symlinked_source_is_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source.rs"
            source.write_bytes(self.raw)
            alias = root / "alias.rs"
            alias.symlink_to(source)
            with self.assertRaisesRegex(ValueError, "Aliased journal source path"):
                original.read_original_journal(alias)

    def test_hardlinked_source_is_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source.rs"
            source.write_bytes(self.raw)
            alias = root / "alias.rs"
            os.link(source, alias)
            with self.assertRaisesRegex(ValueError, "unaliased regular file"):
                original.read_original_journal(source)


if __name__ == "__main__":
    unittest.main()
