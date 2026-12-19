"""Defensive declaration fixtures only; no proof backend or vulnerability replay."""
from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import risc0_advisory_inventory as inventory


def locked(name='risc0-zkvm', version='3.0.6', source=None, checksum=None):
    source = inventory.upstream.REGISTRY if source is None else source
    checksum = 'a' * 64 if checksum is None else checksum
    return ('[[package]]\nname = ' + json.dumps(name) + '\nversion = ' + json.dumps(version)
            + '\nsource = ' + json.dumps(source) + '\nchecksum = ' + json.dumps(checksum) + '\n')


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        subprocess.run(['git', 'init', '--quiet', str(self.root)], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.write('trillionnium/Cargo.toml', '[workspace]\nmembers = []\n')
        self.write('trillionnium/Cargo.lock', 'version = 4\n')

    def write(self, path, text):
        destination = self.root / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(text, encoding='utf-8')
        return destination

    def inspect(self):
        return inventory.inspect(self.root)

    def command(self, *args):
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            code = inventory.main(['--root', str(self.root), *args])
        return code, output.getvalue(), errors.getvalue()

    def test_clear_declarations_never_grant_proof_or_release_authority(self):
        report = self.inspect()
        self.assertEqual(report['status'], 'NO_KNOWN_AFFECTED_ACTIVE_DECLARATIONS')
        self.assertTrue(report['dependency_review_clear'])
        self.assertTrue(report['inventory_complete'])
        for field in ('current_proof_use_eligible', 'migration_approved', 'whole_chain_pq_qualified',
                      'production_activation', 'cargo_resolution_executed',
                      'runtime_dependency_reachability_verified', 'installed_package_bytes_verified',
                      'actual_w1_exploit_reproduced', 'groth16_use_inferred_from_lock_presence'):
            self.assertIs(report[field], False, field)

    def test_untracked_research_lock_is_discovered_and_dependency_gate_refuses(self):
        self.write('formal/new_research/Cargo.lock', 'version = 4\n' + locked())
        report = self.inspect()
        self.assertEqual(report['status'], 'KNOWN_AFFECTED_ACTIVE_DECLARATIONS')
        rows = report['active_known_affected_locked_entries']
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['source_scope'], 'formal_research_source_location')
        self.assertEqual(rows[0]['basis'], 'published_advisory_version_range')
        code, output, errors = self.command('--require-no-known-affected')
        self.assertEqual(code, 2)
        self.assertFalse(json.loads(output)['dependency_review_clear'])
        self.assertEqual(json.loads(errors)['status'], 'REFUSE')

    def test_all_locked_versions_are_examined(self):
        self.write('trillionnium/Cargo.lock', 'version = 4\n' + locked()
                   + '\n' + locked(version='3.1.0'))
        report = self.inspect()
        self.assertEqual(len(report['active_known_affected_locked_entries']), 1)
        self.assertFalse(report['dependency_review_clear'])

    def test_exact_patched_family_does_not_approve_migration(self):
        text = 'version = 4\n' + '\n'.join(locked(name, version)
                    for name, version in inventory.upstream.PATCH_RELEASE.items())
        self.write('formal/research/Cargo.lock', text)
        report = self.inspect()
        self.assertTrue(report['dependency_review_clear'])
        self.assertFalse(report['migration_approved'])
        self.assertFalse(report['current_proof_use_eligible'])

    def test_each_prior_repair_family_version_is_reported(self):
        versions = {'risc0-zkvm': '3.0.6', 'risc0-circuit-recursion': '4.0.5',
                    'risc0-circuit-rv32im': '4.0.5', 'risc0-zkp': '3.0.5',
                    'risc0-groth16': '3.0.5'}
        self.write('formal/research/Cargo.lock', 'version = 4\n'
                   + '\n'.join(locked(name, version) for name, version in versions.items()))
        rows = self.inspect()['active_known_affected_locked_entries']
        self.assertEqual(len(rows), 5)
        self.assertEqual(sum(row['basis'] == 'published_advisory_version_range' for row in rows), 3)
        self.assertEqual(sum(row['basis'] == 'published_repair_release_family' for row in rows), 2)

    def test_unknown_sources_and_versions_are_not_a_clear_review(self):
        cases = ({'source': 'git+https://example.invalid/review-required'},
                 {'checksum': 'not-a-registry-checksum'}, {'version': '3.1.0-rc.1'},
                 {'version': '3.1.0+local'}, {'version': '4.0.0'})
        for case in cases:
            with self.subTest(case=case):
                self.write('formal/research/Cargo.lock', 'version = 4\n' + locked(**case))
                report = self.inspect()
                self.assertFalse(report['dependency_review_clear'])
                self.assertEqual(len(report['active_unreviewed_locked_entries']), 1)

    def test_manifest_alias_workspace_and_target_declarations_are_visible(self):
        self.write('formal/research/Cargo.toml', '''[workspace.dependencies]
r0 = { package = "risc0-zkvm", version = "=3.0.6" }
[target.'cfg(unix)'.build-dependencies]
risc0-circuit-recursion = "=4.0.5"
[dependencies]
risc0-zkp = { workspace = true }
''')
        report = self.inspect()
        row = next(row for row in report['files'] if row['path'] == 'formal/research/Cargo.toml')
        self.assertEqual({row['package'] for row in row['manifest_dependencies']},
                         {'risc0-zkvm', 'risc0-circuit-recursion', 'risc0-zkp'})
        self.assertEqual(len(report['unresolved_active_manifest_declarations']), 3)
        self.assertFalse(report['dependency_review_clear'])

    def test_manifest_exact_pin_must_exist_in_nearby_lock(self):
        self.write('formal/research/Cargo.toml', '[dependencies]\nrisc0-zkvm = "=3.0.6"\n')
        self.write('formal/research/Cargo.lock', 'version = 4\n' + locked(version='3.1.0'))
        report = self.inspect()
        self.assertEqual(len(report['unresolved_active_manifest_declarations']), 1)
        self.assertFalse(report['dependency_review_clear'])

    def test_workspace_child_finds_parent_lock_without_claiming_cargo_resolution(self):
        self.write('formal/research/host/Cargo.toml', '[dependencies]\nrisc0-zkvm = "=3.0.6"\n')
        self.write('formal/research/Cargo.lock', 'version = 4\n' + locked())
        report = self.inspect()
        self.assertEqual(report['unresolved_active_manifest_declarations'], [])
        self.assertFalse(report['cargo_resolution_executed'])
        self.assertFalse(report['dependency_review_clear'])

    def test_historical_copy_is_reported_separately_from_active_declarations(self):
        self.write('evidence/old-run/old-Cargo.lock', 'version = 4\n' + locked())
        report = self.inspect()
        self.assertEqual(len(report['known_affected_locked_entries']), 1)
        self.assertEqual(report['active_known_affected_locked_entries'], [])
        self.assertTrue(report['dependency_review_clear'])
        self.assertTrue(report['scope_labels_are_path_based'])
        self.assertFalse(report['runtime_dependency_reachability_verified'])

    def test_sparse_historical_copy_keeps_inventory_explicitly_incomplete(self):
        destination = self.write('evidence/old-run/Cargo.lock', 'version = 4\n' + locked())
        subprocess.run(['git', '-C', str(self.root), 'add', '--', 'evidence/old-run/Cargo.lock'], check=True)
        destination.unlink()
        report = self.inspect()
        self.assertFalse(report['inventory_complete'])
        self.assertTrue(report['active_source_inventory_complete'])
        self.assertTrue(report['dependency_review_clear'])
        self.assertEqual(len(report['unavailable_or_invalid_sources']), 1)

    def test_missing_native_lock_cannot_be_a_clear_inventory(self):
        (self.root / 'trillionnium/Cargo.lock').unlink()
        report = self.inspect()
        self.assertFalse(report['active_source_inventory_complete'])
        self.assertFalse(report['dependency_review_clear'])

    def test_tracked_missing_research_lock_is_not_silently_omitted(self):
        destination = self.write('formal/research/Cargo.lock', 'version = 4\n' + locked())
        subprocess.run(['git', '-C', str(self.root), 'add', '--', 'formal/research/Cargo.lock'], check=True)
        destination.unlink()
        report = self.inspect()
        self.assertFalse(report['dependency_review_clear'])
        self.assertEqual(len(report['active_unavailable_or_invalid_sources']), 1)

    def test_malformed_or_duplicated_lock_is_unreviewed(self):
        for raw in ('[[package]\n', 'version = 4\n' + locked() + '\n' + locked(),
                    'version = 4\n[[package]]\nunrelated = true\n', 'version = true\n'):
            with self.subTest(raw=raw):
                self.write('formal/research/Cargo.lock', raw)
                report = self.inspect()
                self.assertFalse(report['dependency_review_clear'])
                self.assertEqual(len(report['active_unavailable_or_invalid_sources']), 1)

    def test_source_symlink_is_refused_by_existing_source_reader(self):
        target = self.write('fixture.txt', 'version = 4\n' + locked())
        destination = self.root / 'formal/research/Cargo.lock'
        destination.parent.mkdir(parents=True)
        destination.symlink_to(target)
        report = self.inspect()
        self.assertFalse(report['dependency_review_clear'])
        self.assertIn('symlink', report['active_unavailable_or_invalid_sources'][0]['reason'])

    def test_changed_source_roster_is_refused(self):
        original = inventory.discover(self.root)
        with patch.object(inventory, 'discover', side_effect=[original, original + ['new/Cargo.lock']]):
            with self.assertRaisesRegex(inventory.InventoryError, 'roster changed'):
                self.inspect()

    def test_current_use_mode_preserves_existing_owner_refusal(self):
        edited = {'schema': inventory.upstream.RESULT_SCHEMA, 'current_proof_use_eligible': True}
        with patch.object(inventory.upstream, 'inspect', return_value=edited):
            code, output, errors = self.command('--require-current')
        self.assertEqual(code, 2)
        self.assertFalse(json.loads(output)['current_proof_use_eligible'])
        self.assertIn('not eligible for current use', json.loads(errors)['reason'])

    def test_non_git_root_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(inventory.InventoryError, 'enumerate Git'):
                inventory.inspect(Path(directory))


if __name__ == '__main__':
    unittest.main()
