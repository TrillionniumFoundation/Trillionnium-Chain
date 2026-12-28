#!/usr/bin/env python3
"""Current-source provenance and unknown-bound controls, not security tests."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import w1_lifetime_current_observation as current


class CurrentLifetimeObservationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.legacy, cls.contract, cls.sources, cls.pins = current.load(ROOT)

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for name in [current.LEGACY, current.PREVIOUS_CONTRACT, current.CONTRACT, *self.sources]:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)

    def test_current_selected_source_observation_preserves_unknown_security(self):
        result = current.report(self.root)
        self.assertEqual(result['schema'], 'TRNM-W1-LIFETIME-CURRENT-OBSERVATION2')
        self.assertEqual(result['status'], 'CURRENT_SELECTED_SOURCE_OBSERVED_SECURITY_HOLD')
        self.assertEqual(result['selected_source_survey']['base_commit'], current.CURRENT)
        self.assertFalse(result['selected_source_survey']['whole_repository_build_or_behavior_verified'])
        self.assertIsNone(result['lifetime_ledger']['conditional_union']['project_total_error_upper'])
        self.assertIsNone(result['lifetime_ledger']['sum_of_group_adversary_query_envelopes'])
        self.assertTrue(all(value is False or value is None for value in result['qualification'].values()))
        for line in result['independent_acceptance']['lines'].values():
            self.assertFalse(line['qualified'])
            self.assertIsNone(line['security_bits'])

    def test_historical_reader_still_rejects_current_source(self):
        child = subprocess.run([sys.executable, str(ROOT / current.LEGACY), '--root', str(self.root)],
                               capture_output=True, text=True, timeout=30, check=False)
        self.assertEqual(child.returncode, 2)
        self.assertEqual(child.stdout, '')
        self.assertEqual(json.loads(child.stderr), {
            'status': 'REFUSED', 'error': 'source identity mismatch: ' + current.CHANGED[0]})

    def test_private_current_context_does_not_change_legacy_function_or_pins(self):
        legacy, contract, sources, pins = current.load(self.root)
        original_pins = dict(legacy.SOURCE_PINS)
        original_context = legacy.source_survey.__globals__
        with patch.object(current, 'load', return_value=(legacy, contract, sources, pins)):
            report = current.report(self.root)
        self.assertEqual(legacy.SOURCE_PINS, original_pins)
        self.assertEqual(legacy.SOURCE_BASE, current.HISTORICAL)
        self.assertIs(legacy.source_survey.__globals__, original_context)
        with self.assertRaisesRegex(ValueError, 'source identity mismatch'):
            legacy.source_survey(sources)
        self.assertFalse(report['historical_reader_or_pin_bytes_changed'])

    def test_only_the_reviewed_store_source_delta_is_present(self):
        # Retain this frozen roster identity while checking the exact eight reviewed deltas.
        changed = [row['path'] for row in self.contract['sources']
                   if row['historical_sha256'] != row['current_sha256']]
        self.assertEqual(changed, list(current.CHANGED))
        self.assertEqual(changed, [
            'trillionnium/crates/trnm-crypto-primitives/Cargo.toml',
            'trillionnium/Cargo.lock',
            'trillionnium/crates/trnm-mvcc-fee/src/pon_executor/pq_accounts_v2.rs',
            'trillionnium/crates/trnm-pon-node/src/pq_application_v6.rs',
            'trillionnium/crates/trnm-pon-node/src/store.rs',
            'trillionnium/crates/trnm-pon-node/src/consensus.rs',
            'trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs',
            'formal/pon-nakamoto-v1/quantum_oracle_resources.py',
        ])
        self.assertEqual(len(self.sources), 20)
        lock = next(row for row in self.contract['sources'] if row['path'] == 'trillionnium/Cargo.lock')
        self.assertEqual(lock['bytes'], 41856)
        self.assertEqual(lock['historical_sha256'], '05cce83ab22c3085ff18ba8107b28bed70349fa56176784eab033897c282216c')
        self.assertEqual(lock['current_sha256'], 'b07f0cb957b5a3264755ced33783bb615d0ec8f5db4f7680c33cd2ddecfd52dc')
        self.assertEqual(self.contract['sources'][7]['current_sha256'],
                         'a3fc532afc98ca0e95d3a48da43e261350e1b2f120d7780b252be74e448ce7a4')
        self.assertEqual(self.contract['sources'][7]['historical_sha256'],
                         'b712a86b9997a098df5e8257f309d22445b2c749c9aa474457e958a0f65f5153')

        oracle = next(row for row in self.contract['sources']
                      if row['path'] == 'formal/pon-nakamoto-v1/quantum_oracle_resources.py')
        self.assertEqual(oracle['bytes'], 29812)
        self.assertEqual(oracle['current_sha256'],
                         '3768567c5e2905c90ef766a9ff4e1ff625e14fd7614aede108ae81df000a6049')
        self.assertEqual(self.contract['source_base_commit'],
                         '5c04c60e463462d9df8884786e0d5bb32af08a64')

    def test_historical_reader_and_contract_hashes_are_independently_frozen(self):
        self.assertEqual(current.LEGACY, 'tests/fixtures/w1-lifetime-historical-7150/ledger.py')
        self.assertEqual(current.LEGACY_SHA256,
                         '7e494ba406c63442dfbd17147d006b967cb07d7f6c886ce5779a0f2f05fceef6')
        self.assertEqual(hashlib.sha256((ROOT / current.LEGACY).read_bytes()).hexdigest(),
                         current.LEGACY_SHA256)
        self.assertEqual(hashlib.sha256((ROOT / current.CONTRACT).read_bytes()).hexdigest(),
                         current.CONTRACT_SHA256)
        self.assertNotEqual(current.CURRENT, current.HISTORICAL)

    def test_preceding_current_lifetime_map_is_independently_frozen(self):
        raw = (ROOT / current.PREVIOUS_CONTRACT).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         'ea0f8e2a0c82a01c0601e627cf64d8df34682457904fb00a65639138a0be46fa')
        previous = json.loads(raw)
        self.assertEqual(len(previous['sources']), 20)
        old_lock = next(row for row in previous['sources'] if row['path'] == 'trillionnium/Cargo.lock')
        self.assertEqual((old_lock['bytes'], old_lock['current_sha256']),
                         (42127, '86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e'))
        expected = {
            'trillionnium/Cargo.lock': (41856, 'b07f0cb957b5a3264755ced33783bb615d0ec8f5db4f7680c33cd2ddecfd52dc'),
            'trillionnium/crates/trnm-crypto-primitives/Cargo.toml': (1016, '2a943d4159486f381a61ae7f8f360cd319bd609675145f2c3ce1006690051209'),
            'trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs': (106379, '7a5f4b72fe9c236ff42ca90329badce900542972bda19a16fdeb75a42e5511c4'),
            'trillionnium/crates/trnm-pon-node/src/store.rs': (396551, 'a3fc532afc98ca0e95d3a48da43e261350e1b2f120d7780b252be74e448ce7a4'),
        }
        rows = {row['path']: row for row in self.contract['sources']}
        self.assertEqual(set(expected), current.CURRENT_SOURCE_CONTINUATION_PATHS)
        for path, pin in expected.items():
            self.assertEqual((rows[path]['bytes'], rows[path]['current_sha256']), pin)

    def test_preceding_current_lifetime_map_mutation_refuses(self):
        path = self.root / current.PREVIOUS_CONTRACT
        path.write_bytes(path.read_bytes() + b'\n')
        with self.assertRaisesRegex(ValueError, 'preceding current lifetime source contract changed'):
            current.load(self.root)

    def test_each_current_lifetime_continuation_path_mutation_refuses(self):
        for name in sorted(current.CURRENT_SOURCE_CONTINUATION_PATHS):
            with self.subTest(path=name):
                path = self.root / name
                original = path.read_bytes()
                try:
                    path.write_bytes(original + b'\n')
                    with self.assertRaises((ValueError, OSError)):
                        current.load(self.root)
                finally:
                    path.write_bytes(original)

    def test_current_survey_preserves_original_exact_anchors(self):
        historical = (ROOT / current.LEGACY).read_text()
        selected = (ROOT / 'scripts/w1_lifetime_current_observation.py').read_text()
        section = lambda text: text.split('    anchors = (', 1)[1].split('    observations = {}', 1)[0]
        self.assertEqual(section(historical), section(selected))
        result = current.report(self.root)
        self.assertEqual(result['selected_source_survey']['canonical_signature']['crate_version'], '0.1.3')
        self.assertEqual(result['selected_source_survey']['canonical_signature']['crate_checksum'],
                         '38e28827319205698f363692c269e81a627ed8a4817b0e2e94e26a062c39614f')

    def test_current_provider_does_not_accept_old_version_or_other_checksum(self):
        for before, after in ((b'version = "0.1.3"', b'version = "0.1.1"'),
                              (b'38e28827319205698f363692c269e81a627ed8a4817b0e2e94e26a062c39614f', b'0' * 64)):
            with self.subTest(after=after):
                sources, pins = dict(self.sources), dict(self.pins)
                path = 'trillionnium/Cargo.lock'
                raw = sources[path]
                # Replace only the exact selected provider record/version, not other crates.
                if before.startswith(b'version'):
                    before = b'name = "ml-dsa"\n' + before
                    after = b'name = "ml-dsa"\n' + after
                self.assertEqual(raw.count(before), 1)
                sources[path] = raw.replace(before, after, 1)
                pins[path] = hashlib.sha256(sources[path]).hexdigest()
                with self.assertRaisesRegex(ValueError, 'current locked ML-DSA graph'):
                    current.current_source_survey(self.legacy, sources, pins)

    def test_current_provider_feature_change_refuses_even_with_rebound_test_pin(self):
        sources, pins = dict(self.sources), dict(self.pins)
        path = 'trillionnium/crates/trnm-crypto-primitives/Cargo.toml'
        raw = sources[path]
        before = b'features = ["alloc", "zeroize"]'
        self.assertEqual(raw.count(before), 1)
        sources[path] = raw.replace(before, b'features = ["alloc"]')
        pins[path] = hashlib.sha256(sources[path]).hexdigest()
        with self.assertRaisesRegex(ValueError, 'current reviewed ML-DSA provider features'):
            current.current_source_survey(self.legacy, sources, pins)

    def test_ledger_arithmetic_and_input_semantics_are_not_rewritten(self):
        raw = self.legacy.template()
        result = current.report(self.root, raw)
        expected = self.legacy.serializable(self.legacy.evaluate(raw))
        self.assertEqual(result['lifetime_ledger'], expected)
        self.assertEqual(result['counterexamples'], self.legacy.serializable(self.legacy.counterexamples()))
        raw['whole_chain_post_quantum_qualified'] = True
        with self.assertRaises(ValueError):
            current.report(self.root, raw)

    def test_store_source_mutation_is_refused(self):
        path = self.root / 'trillionnium/crates/trnm-pon-node/src/store.rs'
        path.write_bytes(path.read_bytes() + b'\n')
        with self.assertRaises(ValueError):
            current.report(self.root)

    def test_other_selected_source_mutation_is_refused(self):
        for name in ('trillionnium/crates/trnm-crypto-primitives/src/pq_auth.rs', 'trillionnium/Cargo.lock'):
            path = self.root / name
            original = path.read_bytes()
            path.write_bytes(original + b'\n')
            with self.assertRaises(ValueError):
                current.report(self.root)
            path.write_bytes(original)

    def test_source_and_manifest_changed_together_do_not_repin_the_reader(self):
        path = self.root / 'trillionnium/crates/trnm-pon-node/src/store.rs'
        data = path.read_bytes() + b'\n'
        path.write_bytes(data)
        contract = deepcopy(self.contract)
        row = next(row for row in contract['sources'] if row['path'] == 'trillionnium/crates/trnm-pon-node/src/store.rs')
        row.update(bytes=len(data), current_sha256=hashlib.sha256(data).hexdigest())
        (self.root / current.CONTRACT).write_text(json.dumps(contract))
        with self.assertRaisesRegex(ValueError, 'unreviewed current source contract'):
            current.report(self.root)

    def test_historical_reader_mutation_is_refused(self):
        path = self.root / current.LEGACY
        path.write_bytes(path.read_bytes() + b'\n')
        with self.assertRaisesRegex(ValueError, 'historical reader bytes changed'):
            current.report(self.root)

    def test_missing_file_and_symlink_do_not_count_as_source_observations(self):
        path = self.root / 'trillionnium/crates/trnm-pon-node/src/store.rs'
        path.unlink()
        with self.assertRaises(OSError):
            current.report(self.root)
        path.symlink_to(ROOT / current.CHANGED[0])
        with self.assertRaises(OSError):
            current.report(self.root)

    def test_noncanonical_paths_and_symlink_roots_are_refused(self):
        for name in ('../store.rs', '/etc/passwd', 'scripts/../scripts/w1_lifetime_ledger.py'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                current.read_regular(self.root, name)
        alias = self.root / 'alias'
        alias.symlink_to(ROOT, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'alias'):
            current.report(alias)

    def test_cli_reports_new_schema_without_historical_comparison(self):
        child = subprocess.run([sys.executable, str(ROOT / 'scripts/w1_lifetime_current_observation.py'),
                                '--root', str(self.root)], capture_output=True, text=True,
                               timeout=30, check=False)
        self.assertEqual(child.returncode, 0, child.stderr)
        result = json.loads(child.stdout)
        self.assertEqual(result['schema'], 'TRNM-W1-LIFETIME-CURRENT-OBSERVATION2')
        self.assertFalse(result['historical_positive_replay_established'])
        self.assertFalse(result['current_source_observation_is_historical_reproduction'])

    def test_cli_rejects_changed_source_without_success_report(self):
        (self.root / current.LEGACY).write_bytes(b'changed')
        child = subprocess.run([sys.executable, str(ROOT / 'scripts/w1_lifetime_current_observation.py'),
                                '--root', str(self.root)], capture_output=True, text=True,
                               timeout=30, check=False)
        self.assertEqual(child.returncode, 2)
        self.assertEqual(child.stdout, '')
        failure = json.loads(child.stderr)
        self.assertEqual(failure['status'], 'REFUSED')
        self.assertTrue(all(value is False or value is None for value in failure['qualification'].values()))


if __name__ == '__main__':
    unittest.main()
