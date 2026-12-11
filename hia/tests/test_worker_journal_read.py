"""Full original/native journal read and independently retained ownership gates."""
from pathlib import Path
import os
import struct
import tempfile
import unittest

from hia.platform.worker_journal_read import contract
from hia.platform.worker_journal_read.controls import PROTOCOLS
from hia.platform.worker_journal_read.observe import SCENARIOS
from hia.platform.worker_journal_read.original import DECLARATIONS, CONSTANTS
from hia.platform.worker_journal_read.qualify import MUTATIONS, qualify, validate


class WorkerJournalReadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get('HIA_WORKER_JOURNAL_READ_EVIDENCE')
        if selected:
            base = Path(selected).absolute()
            base.mkdir(parents=True, exist_ok=True)
        else:
            cls.temporary = tempfile.TemporaryDirectory(prefix='trnm-journal-read-')
            base = Path(cls.temporary.name)
        cls.directory = base / 'qualification'
        cls.proof = qualify(cls.directory)
        cls.cases = {row['name']: row for row in cls.proof['cases']}

    def test_complete_original_read_domain_and_precedence(self):
        self.assertEqual(tuple(self.cases), SCENARIOS)
        self.assertTrue(all(row['same_original_result'] for row in self.cases.values()))
        self.assertEqual(set(self.proof['original']['declarations_sha256']), set(DECLARATIONS) | set(CONSTANTS))
        self.assertEqual(self.cases['bytes-at-limit']['native']['result']['data']['bytes'], contract.MAX_BYTES)
        self.assertEqual(self.cases['late-invalid-after-records']['native']['read']['status'], 6 << 32)
        self.assertEqual(self.cases['late-incomplete-after-records']['native']['read']['status'], 3 << 32 | 9)
        self.assertEqual(self.cases['rows-over-limit']['native']['read']['status'], 3 << 32 | 10)

    def test_real_growth_retry_named_checks_and_lifetimes(self):
        for name in ('grow-after-metadata', 'shrink-after-metadata', 'read-eintr',
                     'raw-open-enoent', 'raw-open-metadata-enoent'):
            row = self.cases[name]['native']
            self.assertEqual(row['read']['status'], 0)
            self.assertEqual(row['kernel_control']['actual_action_count'], 1)
            self.assertTrue(row['result']['fork_probe_omitted_for_active_notifier'])
        self.assertGreaterEqual(self.cases['raw-lock-exclusive']['native']['read']['seconds'], .5)
        for name in ('raw-replace-before-name', 'raw-replace-after-read'):
            self.assertEqual(self.cases[name]['native']['read']['status'], 3 << 32 | 4)
        self.assertTrue(self.cases['locked-result-retained']['native']['result_retained_after_file_release_and_unlink'])
        snapshot = self.cases['rows-at-limit']['native']['result']['snapshot_hex']
        self.assertEqual(struct.unpack('<16Q', bytes.fromhex(snapshot))[4], 100000)

    def test_ordinary_binary_and_c_cxx_consumers(self):
        self.assertEqual(self.proof['protocols']['controls'], len(PROTOCOLS))
        self.assertEqual([row['language'] for row in self.proof['callers']['callers']], ['c11', 'c++17'])
        for row in self.proof['callers']['callers']:
            for name in ('independent_results', 'retained_after_unlink', 'actual_unmap'):
                self.assertTrue(row['observed'][name])
        for name in ('whole_worker_native', 'whole_journal_native', 'rust_retired', 'production_activation'):
            self.assertFalse(self.proof[name])

    def test_independent_reader_and_all_refusals(self):
        self.assertEqual(validate(self.directory)['status'], 'PASS')
        self.assertEqual(len(self.proof['readback_controls']['rows']), len(MUTATIONS))
        self.assertTrue(self.proof['readback_controls']['baseline_unchanged'])


if __name__ == '__main__':
    unittest.main()
