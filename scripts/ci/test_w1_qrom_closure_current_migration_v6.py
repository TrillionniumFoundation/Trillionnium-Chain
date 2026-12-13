#!/usr/bin/env python3
"""Eight actual-source routing controls, separate from the complete 115 roster."""
from __future__ import annotations
import fnmatch
import hashlib
import json
from pathlib import Path
import unittest
import w1_qrom_closure_current_controls_v6 as controls
import w1_qrom_closure_current_migration_v6 as migration

ROOT = Path(__file__).resolve().parents[2]

class CurrentClosureMigrationV6Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile, cls.roster = migration.verify_current(ROOT)
        cls.current = migration.read_regular(ROOT, migration.WORKFLOW)
        cls.previous = migration.historical_view(cls.current)
        cls.version3 = migration.version3_view(cls.current)
        cls.version4 = migration.version4_view(cls.current)
        cls.version5 = migration.version5_view(cls.current)

    def test_actual_current_workflow_has_only_reviewed_transition(self):
        old = self.previous.decode().split('  closure-historical:\n', 1)[1].split('  closure:\n', 1)[0]
        new = self.current.decode().split('  closure-historical:\n', 1)[1].split('  closure:\n', 1)[0]
        self.assertEqual(new, old)
        current = self.current.decode().split('  closure:\n', 1)[1]
        self.assertIn('source: [head, prospective-merge]', current)
        self.assertEqual(current.count('timeout-minutes: 20'), 1)
        self.assertIn('ref: ${{ env.EXPECTED_SOURCE }}', current)
        self.assertIn('--root "$PWD" --expected-source "$EXPECTED_SOURCE" --input', current)
        self.assertEqual(current.count('id: previous_current_refusal'), 1)
        self.assertEqual(current.count('id: previous_v3_refusal'), 1)
        self.assertIn("steps.source_before.outcome == 'success'", current)
        self.assertIn('if-no-files-found: error', current)

    def test_actual_full115_roster_is_loaded_and_original84_retained(self):
        actual = []
        for row in self.roster['suites']:
            loader = unittest.TestLoader()
            suite = loader.discover(str(ROOT / 'scripts/ci'), pattern=row['module'] + '.py',
                                    top_level_dir=str(ROOT / 'scripts/ci'))
            ids = sorted(test.id() for test in controls.flatten(suite))
            self.assertEqual(loader.errors, [])
            self.assertEqual(ids, row['tests'])
            actual.append(ids)
        self.assertEqual([len(ids) for ids in actual], [19, 16, 10, 22, 9, 8, 31])
        old = json.loads((ROOT / 'config/pon/w1-qrom-closure-current-required-tests-v5.json').read_bytes())
        self.assertEqual(self.roster['suites'][:6], old['suites'][:6])
        self.assertEqual(sum(map(len, actual)), 115)

    def test_original_histories_and_named31_mapping_are_complete(self):
        old = json.loads((ROOT / 'config/pon/w1-qrom-closure-current-required-tests-v5.json').read_bytes())
        before = {test for row in old['suites'] for test in row['tests']}
        current = {test for row in self.roster['suites'] for test in row['tests']}
        rows = self.profile['previous_to_current_ids']
        self.assertEqual(len(rows), 115)
        self.assertEqual({row['previous_id'] for row in rows}, before)
        self.assertEqual(len({row['current_id'] for row in rows}), 115)
        self.assertTrue({row['current_id'] for row in rows} <= current)
        mapped = [row for row in rows if row['previous_id'].startswith('test_w1_qrom_closure_current_controls_v5.')]
        self.assertEqual(len(mapped), 31)
        for row in mapped:
            self.assertEqual(row['previous_id'].split('.', 1)[1], row['current_id'].split('.', 1)[1])
        self.assertEqual(sorted(current - {row['current_id'] for row in rows}), self.profile['added_lifetime_ids'])
        self.assertEqual(self.profile['added_lifetime_ids'], [])
        self.assertEqual(sum(row['previous_id'] == row['current_id'] for row in rows), 84)
        self.assertEqual(self.profile['qualification'], controls.QUALIFICATION)

    def test_workflow_changes_outside_reviewed_transition_are_refused(self):
        for old, new in ((b'timeout-minutes: 20', b'timeout-minutes: 30'),
                         (b'source: [head, prospective-merge]', b'source: [head]'),
                         (b'persist-credentials: false', b'persist-credentials: true'),
                         (b'if-no-files-found: error', b'if-no-files-found: warn')):
            self.assertIn(old, self.current)
            with self.subTest(old=old), self.assertRaises(ValueError):
                migration.historical_view(self.current.replace(old, new, 1))

    def test_current_workflow_cannot_be_replaced_by_historical_bytes(self):
        self.assertNotEqual(self.current, self.previous)
        with self.assertRaisesRegex(ValueError, 'unreviewed current workflow'):
            migration.historical_view(self.previous)
        with self.assertRaisesRegex(ValueError, 'unreviewed current workflow'):
            migration.historical_view(self.version3)
        with self.assertRaisesRegex(ValueError, 'unreviewed current workflow'):
            migration.historical_view(self.version4)
        with self.assertRaisesRegex(ValueError, 'unreviewed current workflow'):
            migration.historical_view(self.version5)

    def test_all_bound_current_paths_trigger_current_workflow(self):
        patterns = self.current.decode().split('    paths:\n', 1)[1].split('permissions:\n', 1)[0]
        patterns = [line.strip()[2:] for line in patterns.splitlines() if line.strip().startswith('- ')]
        self.assertEqual(len(patterns), len(set(patterns)))
        paths = [migration.PROFILE, migration.WORKFLOW, controls.ROSTER,
                 'scripts/ci/w1_qrom_closure_current_migration_v6.py',
                 'scripts/ci/test_w1_qrom_closure_current_migration_v6.py',
                 'scripts/ci/w1_qrom_closure_current_controls_v6.py',
                 'scripts/ci/test_w1_qrom_closure_current_controls_v6.py',
                 'scripts/w1_lifetime_current_observation_v4.py',
                 'scripts/ci/test_w1_lifetime_current_observation_v4.py',
                 'config/pon/w1-lifetime-current-source-v4.json',
                 'tests/fixtures/w1-lifetime-historical-7150/ledger.py',
                 'docs/specs/w1-lifetime-current-source-v3.md',
                 'docs/specs/w1-qrom-closure-current-v3.md',
                 'docs/specs/w1-qrom-closure-current-v4.md',
                 'docs/specs/serde-source-evidence-ownership-v1.md',
                 *self.profile['preserved_files'],
                 *(row['path'] for row in [*self.profile['baseline_callers'],
                                                        *self.profile['additional_callers']])]
        for path in paths:
            with self.subTest(path=path):
                self.assertTrue(any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns))

    def test_repository_truth_four_argv_migrate_without_other_source_changes(self):
        self.assertEqual([row['path'] for row in self.profile['baseline_callers']],
            ['scripts/ci/ci_job.sh', 'scripts/ci/check_ci_contract.py', 'scripts/ci/test_ci_contract.py'])
        rows = [*self.profile['baseline_callers'], *self.profile['additional_callers']]
        self.assertEqual([len(row['replacements']) for row in rows], [5, 5, 5])
        self.assertEqual([row['path'] for row in self.profile['additional_callers']],
                         [])
        self.assertEqual(self.profile['inherited_v4_additional_callers'],
                         ['scripts/ci/test_retained_research_ci.py'])
        for row in rows:
            raw = migration.read_regular(ROOT, row['path'])
            old = migration.predecessor_caller(raw, row)
            self.assertNotEqual(old, raw)
            self.assertEqual(hashlib.sha256(old).hexdigest(), row['before_sha256'])
        # Actual current conformance checker: never a historical execution view.
        from check_ci_contract import check_independent_conformance
        current = (ROOT / 'scripts/ci/ci_job.sh').read_text()
        check_independent_conformance(current, {'repository-truth', 'protocol-contract',
            'fuzz-smoke', 'rust-baseline', 'external-evidence-contract'})

    def test_historical_semantics_command_and_two_lock_pins_remain_frozen(self):
        old = self.previous.decode().split('  closure:\n', 1)[1]
        new = self.current.decode().split('  closure:\n', 1)[1]
        old_commands = [line for line in old.splitlines() if ' check-semantics --output ' in line]
        new_commands = [line for line in new.splitlines() if ' check-semantics --output ' in line]
        self.assertEqual(new_commands, old_commands)
        self.assertEqual(len(new_commands), 1)
        import w1_qrom_closure_current_controls as historical
        self.assertEqual(controls.REVIEWED_LOCK_CHANGES, historical.REVIEWED_LOCK_CHANGES)
        for _, path, _, expected in controls.REVIEWED_LOCK_CHANGES:
            self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), expected)

if __name__ == '__main__':
    unittest.main()
