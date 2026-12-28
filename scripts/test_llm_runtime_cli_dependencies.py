#!/usr/bin/env python3
"""Real isolated CLI processes; no model or parent workflow is simulated."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class RuntimeCliDependencyTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.scripts = self.root / 'scripts'
        self.scripts.mkdir()
        for name in ('llm_runtime_pilot.py', 'llm_runtime_trial_ledger.py', 'llm_runtime_assessment.py'):
            (self.scripts / name).write_bytes(Path(__file__).with_name(name).read_bytes())

    def command(self, *args):
        return subprocess.run(
            [sys.executable, '-E', '-S', str(self.scripts / 'llm_runtime_pilot.py'), *args],
            cwd=self.root, capture_output=True, text=True, timeout=10)

    def child_arguments(self, phase):
        return ('_child', '--materials', str(self.root / 'materials'),
                '--output', str(self.root / 'child-output'),
                '--plan', str(self.root / 'missing-plan'), '--phase', phase,
                '--role', 'current-backbone')

    def test_top_level_help_loads_no_optional_parent_workflow(self):
        result = self.command('--help')
        self.assertEqual((result.returncode, result.stderr), (0, ''))
        self.assertIn('parent-step', result.stdout)
        self.assertIn('trial-ledger-reconcile', result.stdout)

    def test_ordinary_run_reaches_missing_authority_refusal_without_parent_modules(self):
        result = self.command('run', '--materials', str(self.root / 'materials'),
            '--output', str(self.root / 'output'),
            '--trial-ledger', str(self.root / 'missing-ledger'),
            '--trial-policy', '1' * 64, '--trial-checkpoint', '2' * 64,
            '--trial-id', '3' * 64, '--related-identity', 'isolated-cli-fixture')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('FileNotFoundError', result.stderr)
        self.assertIn('missing-ledger', result.stderr)
        self.assertNotIn('ModuleNotFoundError', result.stderr)
        self.assertFalse((self.root / 'missing-ledger').exists())
        self.assertFalse((self.root / 'output').exists())

    def test_ordinary_child_reaches_missing_plan_refusal_without_parent_modules(self):
        result = self.command(*self.child_arguments('loader'))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('FileNotFoundError', result.stderr)
        self.assertIn('missing-plan', result.stderr)
        self.assertNotIn('ModuleNotFoundError', result.stderr)
        self.assertFalse((self.root / 'child-output').exists())

    def test_explicit_parent_command_requires_its_real_implementation(self):
        result = self.command('parent-step', '--help')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ModuleNotFoundError: No module named 'llm_runtime_parent_step'", result.stderr)
        self.assertNotIn('usage:', result.stdout)

    def test_parent_child_requires_its_real_implementation(self):
        result = self.command(*self.child_arguments('parent-step'))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ModuleNotFoundError: No module named 'llm_runtime_parent_step'", result.stderr)
        self.assertFalse((self.root / 'child-output').exists())

    def test_delimited_parent_command_requires_its_real_implementation(self):
        for arguments in (('--', 'parent-step', '--help'), ('--', 'parent-step')):
            with self.subTest(arguments=arguments):
                result = self.command(*arguments)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("ModuleNotFoundError: No module named 'llm_runtime_parent_step'", result.stderr)
                self.assertNotIn('UnboundLocalError', result.stderr)
                self.assertNotIn('usage:', result.stdout)


if __name__ == '__main__':
    unittest.main()
