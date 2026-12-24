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
import w1_lifetime_historical_store_fixture as historical_store
import w1_lifetime_current_observation_v5 as v5_historical


class CurrentLifetimeObservationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Exact historical V2 source fixture: current physical root has the
        # separately reviewed V3 lock. Do not relax or repin the V2 reader.
        cls.fixture_temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.fixture_temporary.cleanup)
        cls.fixture = Path(cls.fixture_temporary.name)
        contract = json.loads((ROOT / current.CONTRACT).read_bytes())
        lock = 'trillionnium/Cargo.lock'
        old = ROOT / 'tests/fixtures/w1-lifetime-current-v2-lock-4e6de45/Cargo.lock'
        original = old.read_bytes()
        if (len(original), hashlib.sha256(original).hexdigest(),
                hashlib.sha1(b'blob ' + str(len(original)).encode('ascii') + b'\0' + original).hexdigest()) != (
                42586, '994917d57495373360b5b45769e1dc5993af8ab8e661c5a39a6af91937f9ad87',
                'b13a73603073e6f97c5f5ec309d967b5e378db6a'):
            raise ValueError('exact V2 historical lock fixture differs')
        for name in [current.LEGACY, current.CONTRACT, *(row['path'] for row in contract['sources'])]:
            target = cls.fixture / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if name == historical_store.PATH:
                target.write_bytes(historical_store.read(ROOT, current.read_regular))
            elif name == v5_historical.CRYPTO_CARGO:
                target.write_bytes(v5_historical.historical_crypto(ROOT, current.read_regular))
            else:
                shutil.copyfile(old if name == lock else ROOT / name, target)
        cls.legacy, cls.contract, cls.sources, cls.pins = current.load(cls.fixture)

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for name in [current.LEGACY, current.CONTRACT, *self.sources]:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.fixture / name, target)

    def test_current_selected_source_observation_preserves_unknown_security(self):
        result = current.report(self.root)
        self.assertEqual(result['schema'], 'TRNM-W1-LIFETIME-CURRENT-OBSERVATION2')
        self.assertEqual(result['status'], 'CURRENT_SELECTED_SOURCE_OBSERVED_SECURITY_HOLD')
        self.assertEqual(result['selected_source_survey']['base_commit'], current.CURRENT)
        self.assertFalse(result['selected_source_survey']['whole_repository_build_or_behavior_verified'])
        transition = result['current_source_transition']
        self.assertEqual(transition, {'schema': 'TRNM-W1-LIFETIME-CURRENT-STORE-TRANSITION1',
         'path': 'trillionnium/crates/trnm-pon-node/src/store.rs',
         'previous_source_contract_sha256': '9631ea99f5685db8b7e2e586f6e0464c678bd41999bc10c7f6863a0bb9a6096a',
         'previous': {'bytes': 394623,
                      'sha256': '9d79fd3c37db4a664d0a01b89e943276e07d2800cc64cb4986a1452ccf8fb820',
                      'git_blob': '7942a89b4395834183741df95a43872fa4db002c'},
         'current': {'bytes': 403675,
                     'sha256': '57c3c0482db08af5af51e037131ef667ed697ad7f320c5c3f99a9254e8f6b5eb',
                     'git_blob': '77726fa5bcb0b260cbe67bce42c47a8459d191a8'},
         'prior_observation_is_current_acceptance': False})
        self.assertIs(transition['prior_observation_is_current_acceptance'], False)
        self.assertEqual(self.pins[transition['path']], transition['current']['sha256'])
        self.assertEqual(len(self.sources[transition['path']]), transition['current']['bytes'])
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
        self.assertEqual(lock['bytes'], 42586)
        self.assertEqual(lock['historical_sha256'], '05cce83ab22c3085ff18ba8107b28bed70349fa56176784eab033897c282216c')
        self.assertEqual(lock['current_sha256'], '994917d57495373360b5b45769e1dc5993af8ab8e661c5a39a6af91937f9ad87')
        self.assertEqual(self.contract['sources'][7]['current_sha256'],
                         '9d79fd3c37db4a664d0a01b89e943276e07d2800cc64cb4986a1452ccf8fb820')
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
        # Reconstruct the preceding current map exactly. Its old source labels
        # must not become an accepted substitute for the reviewed current bytes.
        previous = deepcopy(self.contract)
        lock = next(row for row in previous['sources'] if row['path'] == 'trillionnium/Cargo.lock')
        lock.update(bytes=42397,
                    current_sha256='6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f')
        previous_raw = (json.dumps(previous, indent=2, sort_keys=True) + '\n').encode()
        self.assertEqual(hashlib.sha256(previous_raw).hexdigest(),
                         'b3416e5f447d32b3a3ba6950cd97a354534ac3117a41452d72bd68be70d93571')
        (self.root / current.CONTRACT).write_bytes(previous_raw)
        with self.assertRaisesRegex(ValueError, 'unreviewed current source contract'):
            current.load(self.root)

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
        actual = path.read_bytes()
        path.write_bytes(actual + b'\n')
        with self.assertRaisesRegex(ValueError, 'oversized source'):
            current.report(self.root)
        path.write_bytes(bytes([actual[0] ^ 1]) + actual[1:])
        with self.assertRaisesRegex(ValueError, 'current source identity mismatch'):
            current.report(self.root)
        # Same-length legacy placeholder cannot masquerade as the old exact pin;
        # the old full object is independently pinned and never a current input.
        path.write_bytes(actual[:394623])
        with self.assertRaisesRegex(ValueError, 'current source identity mismatch'):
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
