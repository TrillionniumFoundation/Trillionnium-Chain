"""Strict journal successor source-provenance negative tests."""
import pathlib
import unittest
from hia.tests import worker_journal_original_v6 as current

class WorkerJournalOriginalV6(unittest.TestCase):
    def test_exact_complete_inverse(self):
        root=pathlib.Path(current.__file__).resolve().parents[2]
        raw=current.read_exact_source(root/current.JOURNAL_PATH)
        previous=current.recover_previous_worker_journal(raw)
        self.assertEqual(current.identity(previous), current.PRIOR)
        self.assertEqual(current.identity(current.recover_original_worker_journal(raw)), current.ORIGINAL)
        self.assertFalse(current.original_journal_binding(root)["functional_equivalence_claim"])

    def test_reject_previous_original_extent_and_same_size_mutation(self):
        root=pathlib.Path(current.__file__).resolve().parents[2]
        raw=current.read_exact_source(root/current.JOURNAL_PATH)
        for wrong in (current._recover(raw,current.BLANK), current.recover_previous_worker_journal(raw), current.recover_original_worker_journal(raw),
                      raw+b" ", raw[:-1], bytes([raw[0]^1])+raw[1:]):
            with self.assertRaisesRegex(ValueError,"Unrecognized exact current"):
                current.recover_previous_worker_journal(wrong)
