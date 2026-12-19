#!/usr/bin/env python3
"""Exercise the actual canonical CLI re-exec and identity refusal boundaries."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import hia_exact_ci_python as entry


PROBE = '''import importlib.util, json, os, pathlib, sys
spec = importlib.util.spec_from_file_location('canonical_entry', os.environ['CI_PROBE_HELPER'])
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)
marker = pathlib.Path(os.environ['CI_PROBE_MARKER'])
with marker.open('a') as stream:
    stream.write(json.dumps({'executable': sys.executable, 'orig_argv': sys.orig_argv, 'pid': os.getpid()}) + '\\n')
helper.reexec_canonical_python()
print(json.dumps({'executable': sys.executable, 'orig_argv': sys.orig_argv,
                  'argv': sys.argv, 'pid': os.getpid(),
                  'flags': {'isolated': sys.flags.isolated, 'no_site': sys.flags.no_site,
                            'dont_write_bytecode': sys.flags.dont_write_bytecode},
                  'environment': os.environ['CI_PROBE_VALUE']}))
'''


@unittest.skipUnless(sys.platform == 'linux', 'The exact native CI entry is Linux-specific')
class CanonicalPythonEntryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='trnm-ci-python-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.real = Path(sys.executable).resolve(strict=True)
        self.alias = self.root / 'python-alias'
        self.alias.symlink_to(self.real)
        self.probe = self.root / 'probe.py'
        self.probe.write_text(PROBE)
        self.marker = self.root / 'entries.jsonl'
        self.env = dict(os.environ, CI_PROBE_HELPER=str(Path(entry.__file__).resolve()),
                        CI_PROBE_MARKER=str(self.marker), CI_PROBE_VALUE='same environment')

    def execute(self, arguments, *, canonical=False, stdin=None):
        command = [str(self.real if canonical else self.alias), *arguments]
        result = subprocess.run(command, cwd=self.root, env=self.env, input=stdin,
                                text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=20, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        observed = json.loads(result.stdout)
        entries = [json.loads(line) for line in self.marker.read_text().splitlines()]
        self.assertEqual(len(entries), 1 if canonical else 2)
        self.assertEqual(observed['executable'], str(self.real))
        self.assertEqual(observed['orig_argv'], [str(self.real), *arguments])
        self.assertEqual(observed['environment'], 'same environment')
        self.assertEqual({row['pid'] for row in entries}, {observed['pid']})
        self.assertEqual(entries[0]['orig_argv'], command)
        if not canonical:
            self.assertEqual(entries[0]['executable'], str(self.alias))
            self.assertEqual(entries[1]['orig_argv'][1:], entries[0]['orig_argv'][1:])
        return observed

    def test_real_symlink_preserves_isolated_no_site_bytecode_flags_and_script_arguments(self):
        args = ['-I', '-S', '-B', str(self.probe), 'two words', '', '--sentinel']
        observed = self.execute(args)
        self.assertEqual(observed['argv'], [str(self.probe), 'two words', '', '--sentinel'])
        self.assertEqual(observed['flags'], {'isolated': 1, 'no_site': 1, 'dont_write_bytecode': 1})

    def test_module_invocation_is_preserved(self):
        observed = self.execute(['-B', '-m', 'probe', 'module argument'])
        self.assertEqual(observed['argv'], [str(self.probe), 'module argument'])
        self.assertEqual(observed['flags']['dont_write_bytecode'], 1)

    def test_command_invocation_is_preserved(self):
        observed = self.execute(['-I', '-S', '-B', '-c', PROBE, 'command argument'])
        self.assertEqual(observed['argv'], ['-c', 'command argument'])

    def test_canonical_invocation_does_not_reexecute(self):
        self.execute(['-B', str(self.probe), 'unchanged'], canonical=True)

    def test_consumed_stdin_is_refused_before_qualification(self):
        result = subprocess.run([str(self.alias), '-B', '-'], cwd=self.root, env=self.env,
                                input=PROBE, text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, timeout=20, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, '')
        self.assertIn('consumed stdin', result.stderr)
        self.assertEqual(len(self.marker.read_text().splitlines()), 1)

    def test_missing_original_arguments_are_refused(self):
        with patch.object(sys, 'orig_argv', []), self.assertRaisesRegex(
                entry.InterpreterIdentityError, 'original Python interpreter arguments'):
            entry.reexec_canonical_python()

    def test_nonstring_original_argument_is_refused(self):
        with patch.object(sys, 'orig_argv', [str(self.real), 42]), self.assertRaisesRegex(
                entry.InterpreterIdentityError, 'original Python interpreter arguments'):
            entry.reexec_canonical_python()

    def test_nul_in_original_arguments_is_refused(self):
        with patch.object(sys, 'orig_argv', [str(self.real), 'bad\0argument']), self.assertRaisesRegex(
                entry.InterpreterIdentityError, 'original Python interpreter arguments'):
            entry.reexec_canonical_python()

    def test_missing_executable_is_refused(self):
        with patch.object(sys, 'executable', ''), self.assertRaisesRegex(
                entry.InterpreterIdentityError, 'executable path'):
            entry.reexec_canonical_python()

    def test_relative_executable_is_refused(self):
        with patch.object(sys, 'executable', 'python3'), self.assertRaisesRegex(
                entry.InterpreterIdentityError, 'must be absolute'):
            entry.reexec_canonical_python()

    def test_broken_alias_is_refused(self):
        broken = self.root / 'broken-python'
        broken.symlink_to(self.root / 'absent-interpreter')
        with patch.object(sys, 'executable', str(broken)), self.assertRaises(FileNotFoundError):
            entry.reexec_canonical_python()

    def test_different_executable_is_refused(self):
        with patch.object(sys, 'executable', '/bin/true'), self.assertRaisesRegex(
                entry.InterpreterIdentityError, 'running Python executable'):
            entry.reexec_canonical_python()

    def test_identical_bytes_in_another_inode_are_refused(self):
        copied = self.root / 'copied-python'
        shutil.copy2(self.real, copied)
        with patch.object(sys, 'executable', str(copied)), self.assertRaisesRegex(
                entry.InterpreterIdentityError, 'running Python executable'):
            entry.reexec_canonical_python()

    def test_exec_failure_is_not_converted_to_success(self):
        with patch.object(sys, 'executable', str(self.alias)), patch.object(
                entry.os, 'execv', side_effect=PermissionError('actual exec refused')) as execute:
            with self.assertRaisesRegex(PermissionError, 'actual exec refused'):
                entry.reexec_canonical_python()
            execute.assert_called_once_with(str(self.real), [str(self.real), *sys.orig_argv[1:]])

    def test_returning_exec_does_not_report_success(self):
        with patch.object(sys, 'executable', str(self.alias)), patch.object(entry.os, 'execv'):
            with self.assertRaisesRegex(entry.InterpreterIdentityError, 'unexpectedly returned'):
                entry.reexec_canonical_python()


if __name__ == '__main__':
    unittest.main()
