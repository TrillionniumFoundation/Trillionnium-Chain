#!/usr/bin/env python3
"""Current mapping/source consistency controls; no native security qualification."""
from __future__ import annotations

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


class CargoBuildInputControls(unittest.TestCase):
    def test_effective_default_explicit_and_closed_build_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            approved = current.APPROVED_BUILD_MANIFEST
            script = root / current.APPROVED_BUILD_SCRIPT
            script.parent.mkdir(parents=True)
            other = 'trillionnium/crates/trnm-protocol/Cargo.toml'
            other_script = root / 'trillionnium/crates/trnm-protocol/build.rs'
            other_script.parent.mkdir(parents=True)

            def select(manifest, **package):
                return current.local_build_script(root, manifest, {'package': package})

            self.assertIsNone(select(other))
            self.assertIsNone(select(other, build=False))
            with self.assertRaisesRegex(current.AuditError, 'unreviewed build input'):
                select(approved)
            with self.assertRaisesRegex(current.AuditError, 'unreviewed build input'):
                select(other, build=True)
            script.write_text('fn main() {}\n')
            for config in ({}, {'build': True}, {'build': 'build.rs'}):
                self.assertEqual(select(approved, **config), current.APPROVED_BUILD_SCRIPT)
            for config in ({'build': False}, {'build': 'other.rs'}):
                with self.assertRaisesRegex(current.AuditError, 'unreviewed build input'):
                    select(approved, **config)
            for name in ('../build.rs', '/build.rs', './build.rs', 'a//b.rs', '', '.'):
                with self.subTest(name=name), self.assertRaisesRegex(current.AuditError, 'noncanonical'):
                    select(approved, build=name)
            other_script.write_text('fn main() {}\n')
            with self.assertRaisesRegex(current.AuditError, 'new unreviewed build input'):
                select(other)
            # Cargo doesn't discover a conventionally named file when disabled;
            # local_closure still checks its unchanged absent_build_inputs roster.
            self.assertIsNone(select(other, build=False))

    def test_approved_build_script_must_be_pinned_and_no_config_appears(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / current.APPROVED_BUILD_MANIFEST
            script = root / current.APPROVED_BUILD_SCRIPT
            manifest.parent.mkdir(parents=True)
            manifest.write_text('[package]\nname = "trnm-w1-tile-bridge"\nversion = "0.1.0"\n')
            script.write_text('fn main() {}\n')
            cfg = script.parent / '.cargo/config.toml'

            def row(path):
                body = path.read_bytes()
                return {'path': path.relative_to(root).as_posix(), 'bytes': len(body),
                        'sha256': hashlib.sha256(body).hexdigest()}

            closure = {'files': [row(manifest)], 'crate_roots': [manifest.parent.relative_to(root).as_posix()],
                       'entry_manifests': [current.APPROVED_BUILD_MANIFEST], 'literal_include_files': [],
                       'absent_build_inputs': [cfg.relative_to(root).as_posix()], 'workspace_inputs': []}
            contract = {'local_path_closure': closure}
            with self.assertRaisesRegex(current.AuditError, 'missing from pinned inputs'):
                current.local_closure(root, contract)
            closure['files'].append(row(script))
            inputs, edges = current.local_closure(root, contract)
            self.assertIn(current.APPROVED_BUILD_SCRIPT, inputs)
            self.assertEqual(edges, [])
            script.write_text('fn test() {}\n')
            with self.assertRaisesRegex(current.AuditError, 'current source pin differs'):
                current.local_closure(root, contract)
            script.write_text('fn main() { }\n')
            with self.assertRaisesRegex(current.AuditError, 'nonregular or oversized current source'):
                current.local_closure(root, contract)
            script.write_text('fn main() {}\n')
            cfg.parent.mkdir()
            cfg.write_text('[build]\n')
            with self.assertRaisesRegex(current.AuditError, 'new unreviewed build input'):
                current.local_closure(root, contract)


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
        for name in {row['path'] for row in rows} | {current.CONTRACT}:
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
        # The preceding current map is also an exact retained identity. It
        # cannot silently substitute its outdated host/workspace inputs.
        self.copy_inputs()
        previous = json.loads(self.contract_raw)
        previous['reviewed_changes'].pop('reviewed_current_input_drift_20261217')
        old_pins = {
            'formal/pon-nakamoto-v1/w1_zkvm/Cargo.lock':
                (74379, 'ed6ea70f20cbe45bf0bdef7f841adbdaa7c3b2a9838ffdfed64fa88f129b707a'),
            'trillionnium/Cargo.lock':
                (42397, '6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f'),
            'trillionnium/Cargo.toml':
                (2280, 'd8c424cc03628c1a6cbc7b171daa0ed73ee39a6aa62d976e91aa0cb5356241bd'),
        }
        for row in previous['local_path_closure']['files']:
            if row['path'] in old_pins:
                row['bytes'], row['sha256'] = old_pins[row['path']]
        previous_raw = (json.dumps(previous, indent=2) + '\n').encode()
        self.assertEqual(current.sha(previous_raw),
                         'cc9b64b8822bac044533a1df4bccbc25db2091fe2a056a61b98170ab005af946')
        (self.root / current.CONTRACT).write_bytes(previous_raw)
        with self.assertRaisesRegex(current.AuditError, 'unreviewed current implementation contract'):
            current.load_current(self.root)

    def test_all_seven_local_crates_and_literal_inputs_are_bound(self):
        result = self.report['local_path_closure']
        self.assertEqual(result['source_files_checked'], 148)
        self.assertTrue(result['source_before_after_equal'])
        manifests = set(self.contract['local_path_closure']['entry_manifests'])
        manifests.update(row['target'] for row in result['path_edges'])
        self.assertEqual(len(manifests), 7)
        names = {row['path'] for row in result['files']}
        self.assertIn(current.APPROVED_BUILD_SCRIPT, names)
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
                         (109952, '4b81f82d9ca53c4e163d6f38409b15782950b946d4f1fb521485134b2874c24d'))
        old, _ = self.audit.load_contract(current.ROOT)
        old_rows = {row['path']: row for row in old['project_files']}
        new_rows = {row['path']: row for row in self.contract['project_files']}
        self.assertEqual({name for name in old_rows if old_rows[name] != new_rows[name]}, current.CHANGED)
        for name in current.CHANGED:
            raw = (current.ROOT / name).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), new_rows[name]['sha256'])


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
