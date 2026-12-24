"""Complete original path locking, native ownership and retained qualification."""
from pathlib import Path
import errno
import os
import tempfile
import unittest

from hia.platform.worker_journal_lock import contract
from hia.platform.worker_journal_lock.observe import SCENARIOS
from hia.platform.worker_journal_lock.original import DECLARATIONS, STD_SOURCE_SHA256
from hia.platform.worker_journal_lock.qualify import MUTATIONS, PROTOCOLS, qualify, validate


class WorkerJournalLockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get('HIA_WORKER_JOURNAL_LOCK_EVIDENCE')
        base = Path(selected) if selected else Path(tempfile.mkdtemp(prefix='trnm-journal-lock-'))
        if not base.is_absolute():
            raise ValueError('HIA_WORKER_JOURNAL_LOCK_EVIDENCE must name an absolute fresh evidence base')
        cls.output = base / 'qualification'
        cls.proof = qualify(cls.output)

    def test_complete_original_declarations_and_exact_composed_image(self):
        proof = self.proof
        self.assertEqual(proof['status'], 'PASS')
        self.assertEqual(set(proof['original']['declarations_sha256']), set(DECLARATIONS))
        self.assertTrue(proof['original']['original_operation_bodies_unchanged'])
        self.assertEqual(set(proof['original']['rust_std_sources']), set(STD_SOURCE_SHA256))
        self.assertFalse(proof['original']['rust_std_sources_recompiled'])
        image = (self.output / 'native/owner.elf').read_bytes()
        self.assertEqual(contract.digest(image[contract.FILE_IMAGE_AT:]), contract.FILE_IMAGE_SHA256)
        self.assertEqual(contract.inspect_image(image)['statx_state_offset'], 16384)
        self.assertEqual([row['name'] for row in proof['cases']], list(SCENARIOS))
        self.assertTrue(all(row['same_original_result'] for row in proof['cases']))

    def test_actual_directory_error_priority_side_effects_and_lock_lifetime(self):
        rows = {row['name']: row['native'] for row in self.proof['cases']}
        for kind in ('try', 'snapshot'):
            for name in ('parent-file', 'parent-symlink-file', 'parent-dangling', 'parent-loop'):
                self.assertEqual(rows[kind + '-' + name]['operations'][0]['status'], 1 << 32 | errno.EEXIST)
            created = rows[kind + '-nul-leaf']['after']
            self.assertEqual([(bytes.fromhex(row['path_hex']), row['kind']) for row in created],
                             [(b'new', 'directory')])
            self.assertTrue(rows[kind + '-contention']['stable_inode_on_reacquisition'])
        self.assertEqual(rows['try-nul-before-dotdot']['operations'][0]['status'], 3 << 32 | 6)
        self.assertEqual(rows['snapshot-nul-before-dotdot']['operations'][0]['status'], 3 << 32 | 11)
        self.assertEqual(rows['snapshot-contention']['operations'][1]['status'], 3 << 32 | 5)
        for value in rows.values():
            for operation in value['operations']:
                if operation['action'] == 'release':
                    self.assertTrue(operation['actual_fd_closed'])
                    self.assertEqual(operation['native_owner_maps_after'], [])

    def test_ordinary_execution_and_independent_header_consumers(self):
        self.assertEqual(self.proof['protocol_controls']['controls'], len(PROTOCOLS))
        self.assertEqual([row['language'] for row in self.proof['c_callers']['callers']], ['c11', 'c++17'])
        for row in self.proof['c_callers']['callers']:
            self.assertTrue(row['observed']['snapshot_deadline'])
            self.assertTrue(row['observed']['stable_inode'])
            self.assertTrue(row['observed']['retained_bytes'])
        for name in ('whole_worker_native', 'whole_journal_native', 'rust_retired',
                     'production_activation', 'fault_injection', 'memory_write_fault_probe',
                     'allocator_failure_parity'):
            self.assertFalse(self.proof[name])

    def test_independent_reader_refuses_correlated_incomplete_evidence(self):
        self.assertEqual(validate(self.output)['status'], 'PASS')
        self.assertEqual(self.proof['readback_controls']['controls'], len(MUTATIONS))
        self.assertTrue(self.proof['readback_controls']['baseline_unchanged'])


if __name__ == '__main__':
    unittest.main()
