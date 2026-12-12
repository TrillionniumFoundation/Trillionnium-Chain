"""Complete original atomic replacement and actual native durable I/O."""
from pathlib import Path
from copy import deepcopy
import json
import os
import tempfile
import unittest

from hia.platform.worker_journal_write.observe import SCENARIOS
from hia.platform.worker_journal_write.original import require_current_original
from hia.platform.worker_journal_write.qualify import (
    DEFAULT_CASES, MUTATIONS, PROTOCOLS, qualify, validate,
)


class WorkerJournalWriteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get('HIA_WORKER_JOURNAL_WRITE_EVIDENCE')
        base = Path(selected) if selected else Path(tempfile.mkdtemp(prefix='trnm-journal-write-'))
        if not base.is_absolute():
            raise ValueError('HIA_WORKER_JOURNAL_WRITE_EVIDENCE must be an absolute fresh evidence base')
        cls.output = base / 'qualification'
        cls.proof = qualify(cls.output)

    def test_unchanged_original_helpers_and_full_ordered_native_effects(self):
        self.assertEqual(self.proof['status'], 'PASS')
        self.assertEqual([row['name'] for row in self.proof['cases']], list(SCENARIOS))
        self.assertEqual(set(self.proof['original']['declarations_sha256']),
                         {'parent', 'check_named_file', 'atomic_write'})
        self.assertTrue(self.proof['original']['original_operation_bodies_unchanged'])
        for row in self.proof['cases']:
            self.assertTrue(row['same_original_result'])
            self.assertEqual(row['original'], row['native'])

    def test_actual_entropy_cache_errors_and_default_platform(self):
        self.assertEqual([row['name'] for row in self.proof['default-libc']], list(DEFAULT_CASES))
        cases = {row['name']: row['native'] for row in self.proof['cases']}
        self.assertEqual(cases['warm-enosys']['statuses'], [0, 7 << 32 | 38, 0])
        self.assertEqual(cases['warm-eperm']['statuses'], [0, 7 << 32 | 1, 0])
        self.assertEqual(cases['fallback-init-eacces-retry']['statuses'], [7 << 32 | 13, 0])
        self.assertEqual(cases['fallback-read-eio-warm']['statuses'], [7 << 32 | 5, 0])
        self.assertFalse(self.proof['provider']['runtime_product_dependency'])
        self.assertFalse(self.proof['provider']['successful_values_fabricated'])

    def test_normal_process_and_strict_c_consumers_preserve_unbounded_helper_domain(self):
        self.assertEqual(self.proof['protocol_controls']['controls'], len(PROTOCOLS))
        self.assertEqual(self.proof['c_callers']['actual_executions'], 4)
        for row in self.proof['c_callers']['callers']:
            self.assertEqual(row['bytes_per_backend'], 67108865)
            self.assertEqual(row['backends'], ['original', 'native'])
        for name in ('whole_worker_native', 'whole_journal_native', 'rust_retired',
                     'production_activation', 'exact_allocator_unwind_parity'):
            self.assertFalse(self.proof[name])

    def test_independent_retained_reader_rejects_correlated_false_proofs(self):
        self.assertEqual(validate(self.output)['status'], 'PASS')
        self.assertEqual(self.proof['readback_controls']['controls'], len(MUTATIONS))
        self.assertTrue(self.proof['readback_controls']['baseline_unchanged'])
        original = self.proof['original']
        self.assertEqual(require_current_original(self.output / 'original', original),
                         original['current_before'])
        for change in ('legacy-unversioned', 'missing-profile', 'stale-workspace-lock', 'false-target-feature'):
            with self.subTest(current_original_reader=change):
                altered = deepcopy(original)
                if change == 'legacy-unversioned':
                    altered.pop('schema')
                elif change == 'missing-profile':
                    altered.pop('current_before')
                elif change == 'stale-workspace-lock':
                    for key in ('current_before', 'current_after'):
                        altered[key]['workspace_dependency_profile']['locks']['trillionnium/Cargo.lock']['sha256'] = (
                            '6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f')
                else:
                    for key in ('current_before', 'current_after'):
                        altered[key]['target_features']['serde_json'] = ['default', 'std']
                with self.assertRaises(ValueError):
                    require_current_original(self.output / 'original', altered)
        with tempfile.TemporaryDirectory(prefix='trnm-journal-write-legacy-envelope-') as selected:
            legacy = deepcopy(self.proof)
            legacy['schema'] = 'trnm.worker-journal-write-qualification.v1'
            (Path(selected) / 'qualification.json').write_text(json.dumps(legacy))
            with self.assertRaisesRegex(ValueError, 'qualification scope/result'):
                validate(Path(selected))


if __name__ == '__main__':
    unittest.main()
