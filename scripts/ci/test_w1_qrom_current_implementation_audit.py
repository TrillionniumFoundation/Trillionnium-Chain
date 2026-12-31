#!/usr/bin/env python3
"""Current mapping/source consistency controls; no native security qualification."""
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

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import w1_qrom_current_implementation_audit as current


# Independently reviewed additions at the consolidated source checkpoint.
CONSOLIDATED_LOCAL_SOURCE_PINS = {
    'trillionnium/crates/trnm-crypto-primitives/examples/pq_root_v3_cost_observation.rs':
        (21222, '2af82ca049a155882b8577c32f45d7867ad24adf04dd0d42b8d960d58ecbb1fb'),
    'trillionnium/crates/trnm-crypto-primitives/src/pon_work/low_rank_prefix.rs':
        (13950, '83007c8d1395ba38328f4546cb88da89786c7aa5e1048f76a7568787d28732c5'),
    'trillionnium/crates/trnm-crypto-primitives/src/pon_work/statement_boundaries.rs':
        (5504, '4e03678b595de74ec6556c6b1db8c1ea2230dd0660d7c7a97a910c142bd1a496'),
    'trillionnium/crates/trnm-crypto-primitives/src/pon_work/task_product_facts.rs':
        (9625, '3c5dd05a1f7fd2cd90f92f310b7e708963895dd0965946e0006fa2dd2d5d3870'),
    'trillionnium/crates/trnm-crypto-primitives/src/pon_work/task_product_facts/tests.rs':
        (15147, '69a7a12a240f4a71983a815b00c34058dca938f4392ff918a8b84d638c61b97f'),
}



CURRENT_CONTINUATION_SOURCE_PINS = {
    'trillionnium/Cargo.lock':
        (41856, 'b07f0cb957b5a3264755ced33783bb615d0ec8f5db4f7680c33cd2ddecfd52dc'),
    'trillionnium/Cargo.toml':
        (2845, '6a01ce94d84bf6d139807397db2e18e2567a3740f344e5924478c7591c4ae09a'),
    'trillionnium/crates/trnm-crypto-primitives/Cargo.toml':
        (1016, '2a943d4159486f381a61ae7f8f360cd319bd609675145f2c3ce1006690051209'),
    'trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs':
        (106379, '7a5f4b72fe9c236ff42ca90329badce900542972bda19a16fdeb75a42e5511c4'),
    'trillionnium/crates/trnm-crypto-primitives/src/pon_work/noise_frame.rs':
        (5494, '5efc10dbb10209fcb3d460dee5c89febe89bda5c870e61e7564ca1268d3da0cc'),
    'trillionnium/crates/trnm-protocol/Cargo.toml':
        (684, '13eac94e6a11e649c094cb7b6ce88241a1d4c321a9157f644519456fe8143f6d'),
    'trillionnium/crates/trnm-protocol/src/funded_service_task_v1.rs':
        (14269, 'd2226533609ac4737dfe4240220c3f81e6728689165b7b6a9e74df6d988ab571'),
}

class CurrentImplementationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit, cls.contract, cls.contract_raw = current.load_current(current.ROOT)
        cls.report = current.build_report(current.ROOT)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def copy_inputs(self):
        rows = self.contract['project_files'] + self.contract['audit_helpers']
        rows += self.contract['saved_v2_files'] + self.contract['local_path_closure']['files']
        rows += [self.contract['upstream_snapshot'], self.contract['historical_contract'],
                 self.contract['historical_reader']]
        for name in {row['path'] for row in rows} | {current.CONTRACT, current.PREVIOUS_CURRENT_CONTRACT, current.PRIOR_CONTINUATION_CONTRACT}:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(current.ROOT / name, target)

    def test_current_mapping_reaches_the_original_complete_saved_fixture(self):
        report = self.report
        self.assertEqual(report['result'], 'CURRENT_MAPPING_REPRODUCED_SECURITY_HOLD')
        self.assertEqual(report['qualification'], self.audit.QUALIFICATION)
        self.assertEqual(report['saved_v2']['historical_rv32im_segments'], 43)
        self.assertEqual(report['saved_v2']['outer_recursion_seal_po2_raw'], 18)
        self.assertTrue(report['saved_v2']['control_inclusion_matches_reconstructed_tree'])
        self.assertFalse(report['saved_v2']['fresh_cryptographic_verification'])
        self.assertFalse(report['saved_v2']['guest_elf_to_image_recomputed'])

    def test_fixed_parameters_and_fri_mapping_are_preserved(self):
        self.assertEqual(self.report['control_tree']['root'], self.audit.CONTROL_ROOT)
        self.assertEqual(self.report['parameter_digest_independently_recomputed'], self.audit.PARAMETERS)
        self.assertEqual(self.report['stark_parameters']['QUERIES'], 50)
        self.assertEqual(len(self.report['fri_schedules']), 25)
        self.assertEqual(self.report['field']['extension_degree'], 4)
        self.assertIsNone(self.report['field']['uniform_bit_oracle_sigma_justified'])

    def test_all_lifetime_and_cryptographic_obligations_remain_unknown(self):
        self.assertTrue(all(row['state'] == 'UNRESOLVED' for row in self.report['open_obligations']))
        self.assertTrue(all(value is None for key, value in self.report['lifetime_budget'].items()
                            if key != 'policy_adopted'))
        self.assertFalse(self.report['lifetime_budget']['policy_adopted'])
        for key in ('native_binary_executed', 'whole_repository_source_verified',
                    'third_party_source_closure_verified', 'provider_build_identity_verified',
                    'fresh_cryptographic_verification', 'git_commit_ancestry_verified'):
            self.assertIs(self.report[key], False)

    def test_old_contract_and_its_failure_remain_visible(self):
        historical = self.report['historical_v1']
        self.assertEqual(historical['result'], 'INPUT_REJECTED')
        self.assertFalse(historical['workflow_passed'])
        self.assertFalse(historical['named_roster_completed'])
        self.assertEqual(historical['reader_sha256'], current.LEGACY_READER_SHA256)
        with self.assertRaisesRegex(self.audit.AuditError, 'input exceeds bound'):
            self.audit.build_report(current.ROOT)

    def test_all_six_local_crates_and_literal_inputs_are_bound(self):
        result = self.report['local_path_closure']
        self.assertEqual(result['source_files_checked'], 146)
        self.assertTrue(result['source_before_after_equal'])
        manifests = set(self.contract['local_path_closure']['entry_manifests'])
        manifests.update(row['target'] for row in result['path_edges'])
        self.assertEqual(len(manifests), 6)
        names = {row['path'] for row in result['files']}
        self.assertIn('trillionnium/crates/trnm-protocol/src/funded_service_task_v1.rs', names)
        self.assertIn('trillionnium/crates/trnm-protocol/src/pon_wire/state_root_arithmetic.rs', names)
        self.assertIn('config/pon/work-profile-v1.json', names)
        self.assertIn(
            'trillionnium/crates/trnm-crypto-primitives/examples/pon_from_zero_filter_cost_v1.rs',
            names)
        self.assertIn(
            'trillionnium/crates/trnm-crypto-primitives/examples/pon_w1_zero_paired_lazy_v1.rs',
            names)
        for path in ('src/pq_root_v3.rs', 'src/pq_root_v3/tests.rs', 'tests/pq_root_v3_native.rs'):
            self.assertIn('trillionnium/crates/trnm-crypto-primitives/' + path, names)
        self.assertIn(
            'trillionnium/crates/trnm-crypto-primitives/tests/ed25519_rfc8032.rs',
            names)
        self.assertEqual(len(result['literal_include_files']), 8)

    def test_unlisted_rust_file_is_not_silently_accepted(self):
        self.copy_inputs()
        path = self.root / 'trillionnium/crates/trnm-protocol/src/unreviewed.rs'
        path.write_text('// additional ordinary module requires review\n')
        with self.assertRaisesRegex(current.AuditError, 'Rust source inventory differs'):
            current.build_report(self.root)

    def test_missing_funded_source_is_refused(self):
        self.copy_inputs()
        path = self.root / 'trillionnium/crates/trnm-protocol/src/funded_service_task_v1.rs'
        path.unlink()
        with self.assertRaises(OSError):
            current.build_report(self.root)

    def test_local_path_manifest_change_requires_review(self):
        self.copy_inputs()
        path = self.root / 'formal/pon-nakamoto-v1/w1_zkvm/relation/Cargo.toml'
        raw = path.read_bytes()
        path.write_bytes(raw.replace(b'0.1.0', b'0.1.1', 1))
        with self.assertRaisesRegex(current.AuditError, 'current source pin differs'):
            current.build_report(self.root)

    def test_included_work_profile_change_requires_review(self):
        self.copy_inputs()
        path = self.root / 'config/pon/work-profile-v1.json'
        raw = path.read_bytes()
        path.write_bytes(raw.replace(b' ', b'\t', 1))
        with self.assertRaisesRegex(current.AuditError, 'current source pin differs'):
            current.build_report(self.root)

    def test_new_local_build_script_requires_review(self):
        self.copy_inputs()
        path = self.root / 'trillionnium/crates/trnm-protocol/build.rs'
        path.write_text('fn main() {}\n')
        with self.assertRaisesRegex(current.AuditError, 'new unreviewed build input'):
            current.build_report(self.root)

    def test_contract_edit_cannot_relabel_unreviewed_source(self):
        self.copy_inputs()
        path = self.root / current.CONTRACT
        value = json.loads(path.read_bytes())
        value['source_base_commit'] = '0' * 40
        path.write_text(json.dumps(value))
        with self.assertRaisesRegex(current.AuditError, 'unreviewed current implementation contract'):
            current.build_report(self.root)

    def test_historical_reader_bytes_are_preserved(self):
        self.copy_inputs()
        path = self.root / current.LEGACY_READER
        path.write_bytes(path.read_bytes() + b'\n')
        with self.assertRaisesRegex(current.AuditError, 'historical reader differs'):
            current.build_report(self.root)

    def test_project_input_digests_are_the_reviewed_values(self):
        # Independent review pins bind the new graph; no runtime-generated expectation.
        self.assertEqual(current.SOURCE, '5c04c60e463462d9df8884786e0d5bb32af08a64')
        self.assertEqual(current.CHANGED, frozenset({
            'formal/pon-nakamoto-v1/w1_v2_verifier/Cargo.lock',
            'formal/pon-nakamoto-v1/w1_v2_verifier/src/main.rs',
            'trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs',
            'trillionnium/crates/trnm-protocol/src/pon_wire.rs',
        }))
        lock = next(row for row in self.contract['project_files']
                    if row['path'] == 'formal/pon-nakamoto-v1/w1_v2_verifier/Cargo.lock')
        self.assertEqual((lock['bytes'], lock['sha256']),
                         (46018, '93a68edce98e5c61e0cba33ebfbe392ff52df24633347da5a214ac8eb6eae24b'))
        pon_work = next(row for row in self.contract['project_files']
                        if row['path'] == 'trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs')
        self.assertEqual((pon_work['bytes'], pon_work['sha256']),
                         (106379, '7a5f4b72fe9c236ff42ca90329badce900542972bda19a16fdeb75a42e5511c4'))
        old, _ = self.audit.load_contract(current.ROOT)
        old_rows = {row['path']: row for row in old['project_files']}
        new_rows = {row['path']: row for row in self.contract['project_files']}
        self.assertEqual({name for name in old_rows if old_rows[name] != new_rows[name]}, current.CHANGED)
        for name in current.CHANGED:
            raw = (current.ROOT / name).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), new_rows[name]['sha256'])


    def test_preceding_current_contract_bytes_and_inventory_remain_exact(self):
        raw = (current.ROOT / current.PREVIOUS_CURRENT_CONTRACT).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         'b8249228d4399f12f58cb593599536b2831bb11145af59b74b7217435a68d6c1')
        prior = json.loads(raw)
        self.assertEqual(len(prior['local_path_closure']['files']), 145)
        old_work = next(row for row in prior['project_files'] if row['path'] ==
                        'trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs')
        self.assertEqual((old_work['bytes'], old_work['sha256']),
                         (106066, '7af17da8488782bf403275b5fd401ad469dd460fd0ecda38a0edb4e714c5494e'))
        self.assertEqual(self.report['preceding_current_contract_sha256'], current.PREVIOUS_CURRENT_CONTRACT_SHA256)
        frozen = json.loads((current.ROOT / current.PRIOR_CONTINUATION_CONTRACT).read_bytes())
        current.verify_current_continuation(prior, frozen)
        rows = {row['path']: row for row in frozen['local_path_closure']['files']}
        for path, expected in CURRENT_CONTINUATION_SOURCE_PINS.items():
            self.assertEqual((rows[path]['bytes'], rows[path]['sha256']), expected)
        self.assertEqual(current.CURRENT_SOURCE_ADDITIONS,
                         frozenset({'trillionnium/crates/trnm-crypto-primitives/src/pon_work/noise_frame.rs'}))

    def test_preceding_current_contract_tamper_refuses(self):
        self.copy_inputs()
        path = self.root / current.PREVIOUS_CURRENT_CONTRACT
        path.write_bytes(path.read_bytes() + b'\n')
        with self.assertRaisesRegex(current.AuditError, 'preceding current implementation contract changed'):
            current.build_report(self.root)

    def test_each_current_continuation_source_refuses_omission_and_mutation(self):
        for name in CURRENT_CONTINUATION_SOURCE_PINS:
            for mode in ('missing', 'changed'):
                with self.subTest(path=name, mode=mode):
                    self.copy_inputs()
                    path = self.root / name
                    if mode == 'missing':
                        path.unlink()
                    else:
                        path.write_bytes(path.read_bytes() + b'\n')
                    with self.assertRaises((current.AuditError, OSError)):
                        current.build_report(self.root)

    def test_consolidated_local_sources_have_independent_reviewed_pins(self):
        rows = {row["path"]: row for row in self.contract["local_path_closure"]["files"]}
        for path, expected in CONSOLIDATED_LOCAL_SOURCE_PINS.items():
            with self.subTest(path=path):
                self.assertIn(path, rows)
                self.assertEqual((rows[path]["bytes"], rows[path]["sha256"]), expected)
        self.assertNotIn(
            "trillionnium/crates/trnm-research-protocol/examples/sp27_03_authorization_adapter.rs",
            rows)

    def test_each_consolidated_source_refuses_omission_and_mutation(self):
        for name in CONSOLIDATED_LOCAL_SOURCE_PINS:
            for mode in ("missing", "changed"):
                with self.subTest(path=name, mode=mode):
                    self.copy_inputs()
                    path = self.root / name
                    if mode == "missing":
                        path.unlink()
                    else:
                        path.write_bytes(path.read_bytes() + b"\n")
                    with self.assertRaises((current.AuditError, OSError)):
                        current.build_report(self.root)

    def test_finite_lock_continuation_preserves_all_other_reviewed_inputs(self):
        raw = (current.ROOT / current.PRIOR_CONTINUATION_CONTRACT).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         '904a499f0e0a2a020dfdd1c021ab9d59b29c2a578b9fb6f5d4819c50198d471a')
        prior = json.loads(raw)
        current.verify_latest_continuation(prior, self.contract)
        old = {row['path']: row for row in prior['local_path_closure']['files']}
        new = {row['path']: row for row in self.contract['local_path_closure']['files']}
        self.assertEqual([name for name in old if old[name] != new[name]], ['trillionnium/Cargo.lock'])
        self.assertEqual((new['trillionnium/Cargo.lock']['bytes'], new['trillionnium/Cargo.lock']['sha256']),
                         (41908, '6827df52a5e8fe2e3ec721f603ec8dbca97ea29310bc9ededb09908688f2adde'))
        self.assertEqual(self.report['preceding_source_continuation_contract_sha256'],
                         current.PRIOR_CONTINUATION_CONTRACT_SHA256)
        with self.assertRaisesRegex(current.AuditError, 'nonregular or oversized current source'):
            current.local_closure(current.ROOT, prior)

    def test_prior_source_continuation_bytes_cannot_be_replaced(self):
        self.copy_inputs()
        path = self.root / current.PRIOR_CONTINUATION_CONTRACT
        path.write_bytes(path.read_bytes() + b'\n')
        with self.assertRaisesRegex(current.AuditError, 'preceding source continuation contract changed'):
            current.build_report(self.root)

    def test_finite_lock_continuation_rejects_unreviewed_source_changes(self):
        prior = json.loads((current.ROOT / current.PRIOR_CONTINUATION_CONTRACT).read_bytes())
        for mode in ('wrong_lock', 'other_input', 'missing', 'duplicate', 'reordered',
                     'crate_root', 'project', 'qualification', 'qualification_zero', 'prior_review'):
            with self.subTest(mode=mode):
                changed = deepcopy(self.contract)
                rows = changed['local_path_closure']['files']
                if mode == 'wrong_lock':
                    next(row for row in rows if row['path'] == 'trillionnium/Cargo.lock')['sha256'] = '0' * 64
                elif mode == 'other_input':
                    rows[0]['sha256'] = '0' * 64
                elif mode == 'missing':
                    rows.pop()
                elif mode == 'duplicate':
                    rows.append(deepcopy(rows[0]))
                elif mode == 'reordered':
                    rows.reverse()
                elif mode == 'crate_root':
                    changed['local_path_closure']['crate_roots'].pop()
                elif mode == 'project':
                    changed['project_files'][0]['sha256'] = '0' * 64
                elif mode in ('qualification', 'qualification_zero'):
                    changed['qualification']['production_qualified'] = True if mode == 'qualification' else 0
                else:
                    changed['reviewed_changes'][current.CURRENT_REVIEW_ADDITION] += ' changed'
                with self.assertRaises(current.AuditError):
                    current.verify_latest_continuation(prior, changed)

    def test_cli_report_is_created_once_and_never_replaces_prior_evidence(self):
        target = self.root / 'report.json'
        command = [sys.executable, str(current.ROOT / 'scripts/w1_qrom_current_implementation_audit.py'),
                   '--repo-root', str(current.ROOT), '--output', str(target)]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        raw = target.read_bytes()
        self.assertEqual(json.loads(raw)['result'], 'CURRENT_MAPPING_REPRODUCED_SECURITY_HOLD')
        repeated = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(repeated.returncode, 2)
        self.assertEqual(target.read_bytes(), raw)


if __name__ == '__main__':
    unittest.main(verbosity=2)
