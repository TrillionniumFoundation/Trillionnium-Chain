"""Actual complete original journal helpers and native file/lock ownership."""
from pathlib import Path
import errno
import os
import struct
import tempfile
import unittest

from hia.platform.worker_journal_file.observe import SCENARIOS
from hia.platform.worker_journal_file.qualify import MUTATIONS, PROTOCOLS, qualify, validate


class WorkerJournalFileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get('HIA_WORKER_JOURNAL_FILE_EVIDENCE')
        base = Path(selected) if selected else Path(tempfile.mkdtemp(prefix='trnm-journal-file-'))
        if not base.is_absolute():
            raise ValueError('HIA_WORKER_JOURNAL_FILE_EVIDENCE must name an absolute fresh evidence base')
        cls.output = base / 'qualification'
        cls.proof = qualify(cls.output)

    def test_complete_unchanged_original_helpers_and_actual_metadata(self):
        proof = self.proof
        self.assertEqual(proof['status'], 'PASS')
        self.assertEqual([row['name'] for row in proof['cases']], list(SCENARIOS))
        self.assertTrue(all(row['same_original_result'] for row in proof['cases']))
        self.assertTrue(proof['original']['original_operation_bodies_unchanged'])
        self.assertEqual(set(proof['original']['declarations_sha256']),
                         {'open_regular', 'try_lock', 'lock_for_io', 'check_named_file'})
        for row in proof['cases']:
            for backend in ('original', 'native'):
                for event in row[backend]['steps']:
                    if event['call'] == 'open' and event['status'] == 0:
                        words = struct.unpack('<16Q', bytes.fromhex(event['snapshot_hex']))
                        self.assertEqual(list(words[7:13]), event['actual_metadata'])

    def test_actual_lock_deadline_named_priority_and_lifetime(self):
        rows = {row['name']: row['native'] for row in self.proof['cases']}
        deadline = next(row for row in rows['lock-deadline']['steps'] if row['call'] == 'lock_for_io')
        self.assertEqual(deadline['status'], 3 << 32 | 5)
        self.assertGreaterEqual(deadline['seconds'], .5)
        for name, status in (('fault-named-directory-opened-eio', 1 << 32 | errno.EIO),
                             ('fault-named-missing-opened-eio', 1 << 32 | errno.ENOENT)):
            event = next(row for row in rows[name]['steps'] if row['call'] == 'check_named')
            self.assertEqual(event['status'], status)
        for name, row in rows.items():
            for event in row['steps']:
                if event['call'] == 'release':
                    self.assertEqual(event['native_mapping_after'], [-1, errno.ENOMEM])
                    self.assertEqual(event['fd_closed'], name != 'fault-close-eio')

    def test_ordinary_execution_and_real_c_and_cpp_consumers(self):
        self.assertEqual(self.proof['protocol_controls']['controls'], len(PROTOCOLS))
        self.assertEqual([row['language'] for row in self.proof['c_callers']['callers']], ['c11', 'c++17'])
        for row in self.proof['c_callers']['callers']:
            self.assertTrue(row['observed']['copied_input'])
            self.assertTrue(row['observed']['mapping_released'])
            self.assertTrue(row['observed']['alternate_name'])
        self.assertFalse(self.proof['whole_worker_native'])
        self.assertFalse(self.proof['whole_journal_native'])
        self.assertFalse(self.proof['rust_retired'])
        self.assertFalse(self.proof['production_activation'])

    def test_retained_reader_rejects_missing_and_coincidentally_wrong_results(self):
        self.assertEqual(validate(self.output)['status'], 'PASS')
        self.assertEqual(self.proof['readback_controls']['controls'], len(MUTATIONS))
        self.assertTrue(self.proof['readback_controls']['baseline_unchanged'])


if __name__ == '__main__':
    unittest.main()
