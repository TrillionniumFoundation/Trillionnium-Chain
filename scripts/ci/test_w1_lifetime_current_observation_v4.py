#!/usr/bin/env python3
"""Nineteen finite provenance controls, retaining all fourteen V2 semantic cases.

These are source-observation tests. They do not qualify cryptography, native
execution, work, QROM, a complete relation, or a production deployment.
"""
from __future__ import annotations
import ast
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
import w1_lifetime_current_observation_v4 as current

class CurrentLifetimeObservationV4Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.legacy, cls.contract, cls.sources, cls.pins = current.load(ROOT)

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        for name in current.required_paths(self.contract):
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
            target.chmod(0o644)

    def git_fixture(self):
        for argv in (['git', 'init', '-q'],
                     ['git', 'config', 'user.name', 'Finite source fixture'],
                     ['git', 'config', 'user.email', 'fixture@example.invalid'],
                     ['git', 'config', 'core.autocrlf', 'false'],
                     ['git', 'add', '--', *current.required_paths(self.contract)],
                     ['git', '-c', 'commit.gpgsign=false', 'commit', '-qm', 'exact selected fixture']):
            subprocess.run(argv, cwd=self.root, capture_output=True, check=True, timeout=20)
        return subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=self.root, text=True).strip()

    def cli(self, source, script=None):
        return subprocess.run([sys.executable, str(script or self.root / current.SELF),
                               '--root', str(self.root), '--expected-source', source],
                              capture_output=True, text=True, timeout=30, check=False)

    # The following fourteen names retain the preceding suite's case mapping.
    def test_current_selected_source_observation_preserves_unknown_security(self):
        result = current.report(self.root)
        self.assertEqual(result['schema'], 'TRNM-W1-LIFETIME-CURRENT-OBSERVATION4')
        self.assertEqual(result['status'], 'CURRENT_SELECTED_SOURCE_OBSERVED_SECURITY_HOLD')
        self.assertEqual(result['selected_source_survey']['base_commit'], current.CURRENT)
        self.assertFalse(result['selected_source_survey']['whole_repository_build_or_behavior_verified'])
        self.assertFalse(result['actual_git_source_verified'])
        self.assertIsNone(result['lifetime_ledger']['conditional_union']['project_total_error_upper'])
        self.assertIsNone(result['lifetime_ledger']['sum_of_group_adversary_query_envelopes'])
        self.assertTrue(all(v is False or v is None for v in result['qualification'].values()))
        for line in result['independent_acceptance']['lines'].values():
            self.assertFalse(line['qualified'])
            self.assertIsNone(line['security_bits'])

    def test_historical_reader_still_rejects_current_source(self):
        child = subprocess.run([sys.executable, str(self.root / current.LEGACY),
                                '--root', str(self.root)], capture_output=True, text=True, timeout=30)
        self.assertEqual(child.returncode, 2)
        self.assertEqual(child.stdout, '')
        self.assertEqual(json.loads(child.stderr), {
            'status': 'REFUSED', 'error': 'source identity mismatch: ' + current.CHANGED[0]})

    def test_private_current_context_does_not_change_legacy_function_or_pins(self):
        legacy, contract, sources, pins = current.load(self.root)
        original_pins = dict(legacy.SOURCE_PINS)
        original_globals = legacy.source_survey.__globals__
        original_code = legacy.source_survey.__code__
        with patch.object(current, 'load', return_value=(legacy, contract, sources, pins)):
            result = current.report(self.root)
        self.assertEqual(legacy.SOURCE_PINS, original_pins)
        self.assertEqual(legacy.SOURCE_BASE, current.HISTORICAL)
        self.assertIs(legacy.source_survey.__globals__, original_globals)
        self.assertIs(legacy.source_survey.__code__, original_code)
        with self.assertRaisesRegex(ValueError, 'source identity mismatch'):
            legacy.source_survey(sources)
        self.assertFalse(result['historical_reader_or_pin_bytes_changed'])

    def test_only_the_reviewed_store_source_delta_is_present(self):
        changed = [r['path'] for r in self.contract['sources']
                   if r['previous_sha256'] != r['sha256']]
        self.assertEqual(changed, list(current.CHANGED))
        self.assertEqual(changed, ['trillionnium/crates/trnm-crypto-primitives/Cargo.toml',
                                   'trillionnium/Cargo.lock'])
        self.assertEqual(len(self.sources), 20)
        previous = json.loads((self.root / current.PREVIOUS_CONTRACT).read_text())
        self.assertEqual(previous['source_base_commit'], '5c04c60e463462d9df8884786e0d5bb32af08a64')
        self.assertEqual(previous['sources'][1]['bytes'], 42127)
        self.assertEqual(previous['sources'][1]['current_sha256'],
                         'a502db1b61b7318ed9619890be2acae2b53aedd4539a7e9770d9849bb5921d4e')
        self.assertEqual(previous['sources'][7]['current_sha256'],
                         '0ea5d0a0029c1c687f2a5c40f1f6cdb4cfd8d66c8d68cbc917eaf7beed8ab4c2')
        self.assertEqual(len(previous['changed_paths']), 8)
        preceding = json.loads((self.root / current.PREVIOUS_CURRENT_V3['contract']).read_text())
        self.assertEqual([a['path'] for a, b in zip(self.contract['sources'], preceding['sources'])
                          if a != b], ['trillionnium/Cargo.lock'])
        self.assertIsNone(self.contract['reviewed_source_commit'])
        self.assertFalse(self.contract['candidate_input_basis']['metadata_or_native_qualification_transferred'])
        self.assertEqual(self.contract['sources'][1]['bytes'], 42182)
        self.assertEqual(self.contract['sources'][1]['sha256'],
                         '97ff9661eb8b3285221cecd698dcd41faddc32234b230a6c8ed15028df42446c')

    def test_historical_reader_and_contract_hashes_are_independently_frozen(self):
        for name, expected in current.PRESERVED.items():
            self.assertEqual(hashlib.sha256((self.root / name).read_bytes()).hexdigest(), expected)
        self.assertEqual(hashlib.sha256((self.root / current.CONTRACT).read_bytes()).hexdigest(),
                         current.CONTRACT_SHA256)
        self.assertNotEqual(current.CURRENT, current.HISTORICAL)

    def test_ledger_arithmetic_and_input_semantics_are_not_rewritten(self):
        raw = self.legacy.template()
        result = current.report(self.root, raw)
        self.assertEqual(result['lifetime_ledger'], self.legacy.serializable(self.legacy.evaluate(raw)))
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
        row = next(r for r in contract['sources'] if r['path'].endswith('/store.rs'))
        row.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        (self.root / current.CONTRACT).write_text(json.dumps(contract))
        with self.assertRaisesRegex(ValueError, 'unreviewed V4 source contract'):
            current.report(self.root)

    def test_historical_reader_mutation_is_refused(self):
        path = self.root / current.LEGACY
        path.write_bytes(path.read_bytes() + b'\n')
        with self.assertRaisesRegex(ValueError, 'preserved historical bytes changed'):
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
        source = self.git_fixture()
        child = self.cli(source)
        self.assertEqual(child.returncode, 0, child.stderr)
        result = json.loads(child.stdout)
        self.assertEqual(result['schema'], 'TRNM-W1-LIFETIME-CURRENT-OBSERVATION4')
        self.assertFalse(result['historical_positive_replay_established'])
        self.assertFalse(result['current_source_observation_is_historical_reproduction'])
        self.assertTrue(result['actual_git_source_verified'])
        self.assertEqual(result['actual_git_source']['head'], source)
        self.assertEqual(result['selected_source_survey']['base_commit'], source)
        self.assertEqual(result['reviewed_source_anchor'], current.REVIEWED_BASELINE)
        self.assertFalse(result['actual_git_source']['full_repository_source_closure_verified'])
        self.assertTrue(all(v is False or v is None for v in result['qualification'].values()))

    def test_cli_rejects_changed_source_without_success_report(self):
        source = self.git_fixture()
        (self.root / current.LEGACY).write_bytes(b'changed')
        child = self.cli(source)
        self.assertEqual(child.returncode, 2)
        self.assertEqual(child.stdout, '')
        failure = json.loads(child.stderr)
        self.assertEqual(failure['status'], 'REFUSED')
        self.assertTrue(all(v is False or v is None for v in failure['qualification'].values()))

    # New V3 boundaries: original V2 refusal, exact AST transition and actual Git owner.
    def test_previous_v2_still_refuses_current_source(self):
        child = subprocess.run([sys.executable, str(self.root / current.PREVIOUS),
                                '--root', str(self.root)], capture_output=True, text=True, timeout=30)
        self.assertEqual(child.returncode, 2)
        self.assertEqual(child.stdout, '')
        error = json.loads(child.stderr)
        self.assertEqual(error['status'], 'REFUSED')
        self.assertEqual(error['error'], 'current source identity mismatch: ' + current.CHANGED[0])
        self.assertTrue(all(v is False or v is None for v in error['qualification'].values()))
        v3 = current.PREVIOUS_CURRENT_V3['reader']
        child = subprocess.run([sys.executable, str(self.root / v3), '--root', str(self.root),
                                '--expected-source', '0' * 40], capture_output=True, text=True, timeout=30)
        self.assertEqual(child.returncode, 2)
        self.assertEqual(child.stdout, '')
        refusal = json.loads(child.stderr)
        self.assertEqual(refusal['schema'], 'TRNM-W1-LIFETIME-CURRENT-OBSERVATION3')
        self.assertEqual(refusal['error'], current.PREVIOUS_CURRENT_V3['expected_source_load_refusal'])
        self.assertTrue(all(v is False or v is None for v in refusal['qualification'].values()))

    def test_exact_survey_version_transition_and_original_function_survive(self):
        legacy, _, sources, pins = current.load(self.root)
        fn, transition = current.adapted_survey(self.root, legacy, pins)
        self.assertEqual(fn(sources)['canonical_signature']['crate_version'], '0.1.3')
        self.assertIn('0.1.1', legacy.source_survey.__code__.co_consts)
        self.assertEqual(transition['only_change'], 'mldsa[0]["version"]: 0.1.1 -> 0.1.3')
        self.assertNotEqual(transition['original_function_ast_sha256'],
                            transition['current_function_ast_sha256'])
        self.assertFalse(transition['historical_function_or_globals_modified'])

    def test_cli_rejects_wrong_actual_head(self):
        self.git_fixture()
        child = self.cli('0' * 40)
        self.assertEqual(child.returncode, 2)
        self.assertEqual(child.stdout, '')
        self.assertIn('actual HEAD differs', json.loads(child.stderr)['error'])

    def test_cli_rejects_orchestration_worktree_drift(self):
        source = self.git_fixture()
        path = self.root / current.TEST
        path.write_bytes(path.read_bytes() + b'\n')
        child = self.cli(source)
        self.assertEqual(child.returncode, 2)
        self.assertEqual(child.stdout, '')
        self.assertIn('actual source Git leaf', json.loads(child.stderr)['error'])

    def test_cli_rejects_external_execution_path(self):
        source = self.git_fixture()
        child = self.cli(source, ROOT / current.SELF)
        self.assertEqual(child.returncode, 2)
        self.assertEqual(child.stdout, '')
        self.assertIn('outside selected root', json.loads(child.stderr)['error'])

if __name__ == '__main__':
    unittest.main()
