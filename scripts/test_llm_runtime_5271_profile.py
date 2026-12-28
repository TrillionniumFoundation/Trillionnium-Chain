"""Current CPU profile and durable-history controls; no model execution."""
import builtins
import copy
import importlib.util
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import llm_base_material_5271_v4 as base
import llm_runtime_pilot as runtime
import llm_runtime_trial_ledger as ledger

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = Path(__file__).with_name('fixtures') / 'llm_runtime_8db_reservation_v2.json'


class CurrentProfileTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='trnm-5271-profile-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.database = self.root / 'journal.sqlite3'
        self.initial = ledger.initialize(self.database, 2)
        self.trial = 'bc' * 32

    def plan(self):
        return runtime.registered_plan(runtime.experiment_plan({'synthetic': 'no-model-material'}),
                                       self.initial['policy_id'], self.trial)

    def owner(self):
        return ledger.TrialLedger(self.database, self.initial['policy_id'])

    def rows(self):
        with sqlite3.connect(self.database) as connection:
            return list(connection.execute('SELECT * FROM events ORDER BY seq'))

    def test_current_lock_profile_and_components_are_exact(self):
        plan = self.plan()
        self.assertEqual(plan['schema'], 'llm-runtime-registered-public-pilot-plan-v2')
        self.assertEqual(plan['pilot_schema'], runtime.CURRENT_PILOT_SCHEMAS[0])
        self.assertEqual(plan['model_runtime'], base.source_profile())
        self.assertEqual(plan['run_components']['llm_base_material_5271_v4.py'],
                         plan['model_runtime']['source_sha256'])
        self.assertEqual((ROOT / base.LOCK_RELATIVE).read_bytes(),
                         (ROOT / base.ACTIVE_LOCK_RELATIVE).read_bytes())
        self.assertEqual(plan['model_runtime']['versions']['transformers'], '5.27.1')
        self.assertEqual(runtime.validate_plan(plan), plan)

    def test_all_current_exit_profiles_have_new_namespaces(self):
        for profile, schema in zip(runtime.EXIT_PROFILES, runtime.CURRENT_PILOT_SCHEMAS):
            plan = runtime.experiment_plan({}, exit_observation=profile)
            self.assertEqual(plan['schema'], schema)
            self.assertEqual(runtime.plan_exit_profile(plan), profile)
            runtime.validate_plan(plan)

    def test_wrong_profile_lock_version_source_and_backend_refuse_before_journal(self):
        original = self.plan()
        mutations = []
        for field, value in [('profile', 'retired-v3'), ('lock_sha256', 'ff' * 32),
                             ('source_sha256', 'ee' * 32)]:
            plan = copy.deepcopy(original); plan['model_runtime'][field] = value
            mutations.append(plan)
        plan = copy.deepcopy(original); plan['model_runtime']['versions']['transformers'] = '5.27.0'
        mutations.append(plan)
        plan = copy.deepcopy(original); plan['backend'] = 'cuda'; mutations.append(plan)
        for plan in mutations:
            with self.subTest(profile=plan['model_runtime'], backend=plan['backend']), \
                    self.assertRaisesRegex(ValueError, 'RUNTIME5271_PLAN_PROFILE'):
                self.owner().reserve(plan, self.trial, self.initial['checkpoint'], 'synthetic')
            self.assertEqual(self.rows(), [])
        self.assertEqual(self.owner().inspect()['spent'], 0)

    def test_old_namespace_is_not_a_current_write_even_with_new_component_hashes(self):
        plan = self.plan()
        plan.update(schema='llm-runtime-registered-public-pilot-plan-v1',
                    pilot_schema='llm-runtime-public-pilot-plan-v1')
        with self.assertRaisesRegex(ValueError, 'RUNTIME5271_PLAN_NAMESPACE'):
            self.owner().reserve(plan, self.trial, self.initial['checkpoint'], 'synthetic')
        self.assertEqual(self.rows(), [])

    def test_new_reservation_is_versioned_and_cold_read_never_imports_live_runner(self):
        plan = self.plan()
        receipt = self.owner().reserve(plan, self.trial, self.initial['checkpoint'], 'synthetic')
        before = self.rows()
        names = [row[1] for row in sqlite3.connect(self.database).execute('PRAGMA table_info(events)')]
        event = dict(zip(names, before[0]))
        self.assertEqual(event['kind'], 'reserve-v3')
        payload = json.loads(event['payload'])
        self.assertEqual(payload['schema'], 'llm-runtime-trial-reservation-v3')
        self.assertEqual(payload['replay_profile'], 'llm-runtime-public-history-transformers5271-v3')
        importer = builtins.__import__
        def no_live_source(name, *args, **kwargs):
            if name in ('llm_runtime_pilot', 'llm_base_material_5271_v4', 'transformers', 'torch'):
                raise AssertionError('historical read attempted live runtime import: ' + name)
            return importer(name, *args, **kwargs)
        with patch.object(builtins, '__import__', side_effect=no_live_source):
            state = self.owner().inspect()
        self.assertEqual(state['checkpoint'], receipt['checkpoint'])
        self.assertEqual(state['spent'], 1)
        self.assertEqual(self.rows(), before)


class FrozenHistoryTests(unittest.TestCase):
    def test_original_8db_rows_stay_exact_and_migration_does_not_refund_allowance(self):
        fixture = json.loads(FIXTURE.read_text())
        self.assertEqual(fixture['source_commit'], '8db3d916fd749d308294e8f11092f86ab76abb1d')
        with tempfile.TemporaryDirectory(prefix='trnm-5271-history-') as directory:
            database = Path(directory) / 'journal.sqlite3'
            with patch.object(ledger.os, 'urandom', return_value=b'\x17' * 32):
                initial = ledger.initialize(database, 1)
            self.assertEqual(initial, fixture['initial'])
            with sqlite3.connect(database) as connection:
                placeholders = ','.join('?' for _ in fixture['columns'])
                connection.executemany('INSERT INTO events VALUES (' + placeholders + ')', fixture['rows'])
            owner = ledger.TrialLedger(database, initial['policy_id'])
            state = owner.inspect()
            self.assertEqual(state['spent'], 1)
            self.assertEqual(state['checkpoint'], fixture['receipt']['checkpoint'])
            trial = 'cd' * 32
            plan = runtime.registered_plan(runtime.experiment_plan({'synthetic': 'new-request'}),
                                           initial['policy_id'], trial)
            with self.assertRaisesRegex(ValueError, 'ALLOWANCE_OR_REPLAY'):
                owner.reserve(plan, trial, state['checkpoint'], 'synthetic-no-refund')
            with sqlite3.connect(database) as connection:
                after = [list(row) for row in connection.execute('SELECT * FROM events ORDER BY seq')]
            self.assertEqual(after, fixture['rows'])
            self.assertEqual(owner.inspect()['spent'], 1)


class RetiredHostedEntryTests(unittest.TestCase):
    def test_actual_old_cli_refuses_before_creating_any_work_files(self):
        script = ROOT / 'scripts/ci/llm_hosted_once.py'
        with tempfile.TemporaryDirectory(prefix='trnm-retired-hosted-') as directory:
            root = Path(directory)
            environment = dict(os.environ, RUNNER_TEMP=str(root),
                               GITHUB_EVENT_PATH=str(root / 'absent-event.json'))
            for arguments in (['validate'], ['execute'],
                              ['register', '--source-commit', '8db3d916fd749d308294e8f11092f86ab76abb1d',
                               '--ledger', str(root / 'absent-ledger'), '--manifest', str(root / 'absent-manifest'),
                               '--trial-id', 'ab' * 32]):
                result = subprocess.run([sys.executable, '-I', '-B', str(script), *arguments],
                                        env=environment, text=True, capture_output=True, timeout=10)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn('HOSTED_ONCE_RUNTIME_NAMESPACE_RETIRED', result.stderr)
                self.assertEqual(list(root.iterdir()), [])

    def test_direct_register_and_execute_refuse_before_any_effect(self):
        spec = importlib.util.spec_from_file_location('retired_hosted_5271', ROOT / 'scripts/ci/llm_hosted_once.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        effects = ('command', 'download_materials', 'write_once', 'work_root', 'read_regular')
        patches = [patch.object(module, name, side_effect=AssertionError('effect reached: ' + name))
                   for name in effects]
        mocks = [item.start() for item in patches]
        try:
            with self.assertRaisesRegex(ValueError, 'HOSTED_ONCE_RUNTIME_NAMESPACE_RETIRED'):
                module.register(None, None, None, None, None)
            with self.assertRaisesRegex(ValueError, 'HOSTED_ONCE_RUNTIME_NAMESPACE_RETIRED'):
                module.execute(None, None, None)
            for mocked in mocks:
                mocked.assert_not_called()
        finally:
            for item in reversed(patches):
                item.stop()


if __name__ == '__main__':
    unittest.main()

