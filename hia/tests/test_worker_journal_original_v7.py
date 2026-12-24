"""Exact framing-to-joint-to-original provenance negative controls."""
import pathlib
import unittest
from hia.tests import worker_journal_original_v7 as current

class WorkerJournalOriginalV7(unittest.TestCase):
    def test_complete_exact_inverse(self):
        root=pathlib.Path(current.__file__).resolve().parents[2]
        raw=current.read_exact_source(root/current.JOURNAL_PATH)
        self.assertEqual(current.identity(current.recover_previous_worker_journal(raw)),current.PRIOR)
        self.assertEqual(current.identity(current.recover_original_worker_journal(raw)),current.ORIGINAL)
        self.assertFalse(current.original_journal_binding(root)["functional_equivalence_claim"])

    def test_previous_original_and_same_extent_mutations_refused(self):
        root=pathlib.Path(current.__file__).resolve().parents[2]
        raw=current.read_exact_source(root/current.JOURNAL_PATH)
        for wrong in (current.recover_previous_worker_journal(raw),current.recover_original_worker_journal(raw),
                      raw+b" ",raw[:-1],bytes([raw[0]^1])+raw[1:]):
            with self.assertRaisesRegex(ValueError,"Unrecognized exact current"):
                current.recover_previous_worker_journal(wrong)
