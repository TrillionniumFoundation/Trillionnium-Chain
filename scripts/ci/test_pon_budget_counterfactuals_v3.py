#!/usr/bin/env python3
"""Preserve the original V3 reader controls and test the current frozen dispatch.

The original source-test bytes and workflow source fixtures are retained under
fixtures/pon-budget-counterfactual-v3/original-88d8. The inherited reader methods
run against the retained original reader and current compatible legacy helpers;
only the original historical workflow-literal method uses its exact old source
fixtures. Current dispatch controls exercise the real shell guard. These are
source/reader tests, not native or hosted qualification.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
import run_pon_budget_controls as legacy
import run_pon_budget_counterfactuals_v3 as current

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / 'scripts/ci/fixtures/pon-budget-counterfactual-v3/original-88d8'
FROZEN_DRIVER = '88d8c306c6edff9a843850113d617b879e02f219'
FROZEN_FILES = {
    'scripts/ci/test_pon_budget_counterfactuals_v3.py': 'ba8552a2624648d6e1fd4ec9c63b97072cbdfab258fb492c224b27b32969fc2e',
    '.github/workflows/pon-budget-controls.yml': 'ff74a5ea069691889665ae9b0c415d383824cead8cad16f964d188814140f9cc',
    '.github/workflows/pon-budget-counterfactuals-v3.yml': '8597289709a9e4972c4f95a1cd66f2d69be7a5e237f00f4293fab595bb7992f9',
}
ORIGINAL_READER_SHA256 = 'b9ee6b6c9b03e8d50d65b25d85845d34d8018564326ede00c10fda2728d4b943'
MANUAL = ROOT / '.github/workflows/pon-budget-counterfactuals-v3.yml'
LEGACY = ROOT / '.github/workflows/pon-budget-controls.yml'
GUARD_NAME = 'Refuse any unpinned V3 driver or counterfactual subject'


def original_suite():
    # Load the exact source fixture, not copied or rewritten methods. Refuse
    # changed fixture bytes before any of its test code is imported.
    for relative, digest in FROZEN_FILES.items():
        raw = (FIXTURE / relative).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError('FROZEN_V3_SOURCE_FIXTURE_CHANGED:' + relative)
    path = FIXTURE / 'scripts/ci/test_pon_budget_counterfactuals_v3.py'
    spec = importlib.util.spec_from_file_location('_frozen_original_budget_v3_tests', path)
    if spec is None or spec.loader is None:
        raise ValueError('FROZEN_V3_TEST_MODULE_REQUIRED')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_frozen = original_suite()


class RetainedV3ReaderTests(_frozen.CurrentCounterfactualTests):
    # The old workflow assertion continues to test exactly its old workflow,
    # whereas the current dispatch contract is independently checked below.
    def test_workflows_separate_event_identity_from_historical_driver_and_keep_both_generations(self):
        with patch.object(current, 'ROOT', FIXTURE):
            super().test_workflows_separate_event_identity_from_historical_driver_and_keep_both_generations()


class CurrentFrozenDispatchTests(unittest.TestCase):
    def require_manual_contract(self, text):
        self.assertTrue(text.startswith('name: PoN frozen 2026-11-29 budget counterfactuals V3\non:\n  workflow_dispatch:\npermissions:\n'))
        self.assertNotIn('  pull_request:', text)
        self.assertNotIn('  push:', text)
        self.assertEqual(text.count('DRIVER_SHA: ' + FROZEN_DRIVER), 1)
        self.assertIn('EVENT_HEAD_SHA: ${{ github.event.pull_request.head.sha || github.sha }}', text)
        self.assertNotIn('DRIVER_SHA: ${{', text)
        self.assertIn('source: [budget-counterfactual-v3, pool-counterfactual-v3, pool-scan-counterfactual-v3]', text)
        self.assertIn('generation=frozen-20261129-current-input-v3', text)
        self.assertIn('"$EVENT_HEAD_SHA" "$GITHUB_SHA" "$DRIVER_SHA" "$SUBJECT_SHA"', text)
        self.assertIn('cp "$GITHUB_EVENT_PATH" "$out/github-event.json"', text)
        self.assertLess(text.index(GUARD_NAME), text.index('Checkout exact frozen V3 comparison driver'))
        self.assertIn('path: driver', text)
        self.assertIn('path: subject', text)
        self.assertEqual(text.count('fetch-depth: 0'), 2)
        self.assertEqual(text.count('persist-credentials: false'), 2)
        self.assertIn('python3 -B driver/scripts/ci/test_pon_budget_controls.py', text)
        self.assertIn('python3 -B driver/scripts/ci/test_pon_budget_counterfactuals_v3.py', text)
        self.assertIn('--driver-sha "$DRIVER_SHA" --source-sha "$SUBJECT_SHA"', text)
        self.assertIn('if: always()', text)
        self.assertIn('uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9', text)
        self.assertNotIn('continue-on-error:', text)
        self.assertNotIn('GITHUB_SHA=', text)
        self.assertIn('CARGO_BUILD_JOBS: "1"', text)
        self.assertIn('rustup toolchain install 1.95.0', text)

    def test_exact_old_source_and_workflow_fixture_bytes_remain_distinct(self):
        self.assertEqual(hashlib.sha256(Path(current.__file__).read_bytes()).hexdigest(), ORIGINAL_READER_SHA256)
        for relative, digest in FROZEN_FILES.items():
            self.assertEqual(hashlib.sha256((FIXTURE / relative).read_bytes()).hexdigest(), digest)
        self.assertEqual(len(unittest.defaultTestLoader.getTestCaseNames(_frozen.CurrentCounterfactualTests)), 14)
        self.assertEqual(len(unittest.defaultTestLoader.getTestCaseNames(RetainedV3ReaderTests)), 14)

    def test_v2_original_frozen_driver_and_present_fixed_scope_do_not_mix(self):
        text = LEGACY.read_text()
        self.assertIn('source: [budget-before-v2, pool-before-v2, pool-scan-before, fixed]', text)
        self.assertIn("COMPARISON_GENERATION: ${{ matrix.source == 'fixed' && 'current-fixed' || 'historical-v2' }}", text)
        self.assertIn("DRIVER_SHA: ${{ matrix.source == 'fixed' && (github.event.pull_request.head.sha || github.sha) || '" + current.HISTORICAL_COMPARISON_DRIVER_SHA + "' }}", text)
        for sha, _ in legacy.BEFORE_SOURCES.values():
            self.assertIn(sha, text)
        self.assertIn('"$EVENT_HEAD_SHA" "$GITHUB_SHA" "$DRIVER_SHA" "$SUBJECT_SHA"', text)
        self.assertIn('cp "$GITHUB_EVENT_PATH" "$out/github-event.json"', text)
        new_step = text.split('      - name: Require retained V3 reader and frozen-scope controls on the current fixed driver\n', 1)[1].split('\n      - name:', 1)[0]
        self.assertIn("        if: matrix.source == 'fixed'", new_step)
        self.assertIn('python3 -B driver/scripts/ci/test_pon_budget_counterfactuals_v3.py', new_step)
        self.assertIn('python3 -B driver/scripts/ci/run_pon_budget_controls.py', text)
        self.assertIn('uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9', text)
        self.assertNotIn('continue-on-error:', text)

    def test_current_manual_scope_refuses_old_auto_trigger_and_latest_driver(self):
        text = MANUAL.read_text()
        self.require_manual_contract(text)
        for before, after in [('on:\n  workflow_dispatch:', 'on:\n  pull_request:\n  workflow_dispatch:'),
                              ('DRIVER_SHA: ' + FROZEN_DRIVER, 'DRIVER_SHA: ${{ github.event.pull_request.head.sha || github.sha }}'),
                              ('generation=frozen-20261129-current-input-v3', 'generation=current-input-v3'),
                              ('cp "$GITHUB_EVENT_PATH" "$out/github-event.json"', ':')]:
            self.assertIn(before, text)
            with self.subTest(after=after), self.assertRaises(AssertionError):
                self.require_manual_contract(text.replace(before, after, 1))
        with self.assertRaises(AssertionError):
            self.require_manual_contract((FIXTURE / '.github/workflows/pon-budget-counterfactuals-v3.yml').read_text())

    def test_real_dispatch_shell_refuses_nonmatching_driver_subject_and_mode(self):
        text = MANUAL.read_text()
        block = text.split('      - name: ' + GUARD_NAME + '\n', 1)[1].split('\n      - name:', 1)[0]
        script = textwrap.dedent(block.split('        run: |\n', 1)[1]) + '\n'

        def check(mode, driver, subject, expected):
            result = subprocess.run(['bash', '-c', script],
                env=dict(os.environ, SOURCE_MODE=mode, DRIVER_SHA=driver, SUBJECT_SHA=subject),
                text=True, capture_output=True, check=False)
            self.assertEqual(result.returncode == 0, expected, (mode, driver, subject, result.stderr))

        for mode, (subject, _) in current.BEFORE_SOURCES.items():
            check(mode, FROZEN_DRIVER, subject, True)
            for driver in ('a' * 40, current.BASE_COMMIT, current.HISTORICAL_COMPARISON_DRIVER_SHA, subject):
                check(mode, driver, subject, False)
            for wrong, _ in (*legacy.BEFORE_SOURCES.values(), *current.BEFORE_SOURCES.values()):
                if wrong != subject:
                    check(mode, FROZEN_DRIVER, wrong, False)
            check('fixed', FROZEN_DRIVER, subject, False)
            check('unreviewed', FROZEN_DRIVER, subject, False)

    def test_original_v3_real_input_comparison_refuses_mismatch_before_build(self):
        # Exercise the retained runner's actual file-record and equality gate.
        # Only Git identity and preflight execution are explicit test doubles;
        # these small synthetic inputs are not the real historical snapshots.
        for mode, (subject_sha, subject_tree) in current.BEFORE_SOURCES.items():
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as td:
                base = Path(td).resolve()
                driver, subject, out = (base / d for d in ('driver', 'subject', 'out'))
                driver.mkdir(); subject.mkdir()
                for paths in current.same_input_groups(mode).values():
                    for relative in paths:
                        for checkout in (driver, subject):
                            p = checkout / relative; p.parent.mkdir(parents=True, exist_ok=True)
                            p.write_text('synthetic equal input: ' + relative + '\n')
                (driver / current.COMMON_INPUTS[0]).write_text('synthetic changed current manifest\n')
                (driver / current.COMMON_INPUTS[1]).write_text('synthetic changed current lock\n')
                seen = []

                def identity(_kind, sha, root):
                    return {'tested_commit': sha, 'tested_tree': subject_tree if root == subject else 'b' * 40}

                def preflight(command, cwd, directory, label, env):
                    seen.append(label)
                    self.assertEqual(command, ['bash', 'scripts/project-preflight.sh', '--audit'])
                    self.assertIn(label, ('driver-preflight', 'subject-preflight'))
                    (directory / (label + '.stdout')).write_text('synthetic preflight identity test double\n')
                    return {'started': True, 'exit_code': 0, 'failure': None, 'cleanup_errors': []}

                args = argparse.Namespace(source=subject, out=out, source_sha=subject_sha, driver_sha='a' * 40, mode=mode)
                with patch.object(current, 'ROOT', driver), patch.object(current, 'verify_source', side_effect=identity), patch.object(current, 'capture', side_effect=preflight):
                    report = current.run(args)
                self.assertEqual(seen, ['driver-preflight', 'subject-preflight'])
                self.assertEqual(report['result'], 'FAIL')
                self.assertEqual(report['native_control_processes_started'], 0)
                self.assertEqual(report['matched_pass_controls'], 0)
                self.assertEqual(report['matched_failure_controls'], 0)
                self.assertFalse(report['native_pool_integration_process_started'])
                self.assertEqual(report['cases'], [])
                self.assertNotIn('identical_group_inputs', report)
                self.assertTrue(any('IDENTICAL_GROUP_TESTS_LOCK_AND_PROFILE_REQUIRED' in error for error in report['errors']))
                self.assertEqual(json.loads((out / 'report.json').read_text()), report)


if __name__ == '__main__':
    unittest.main(verbosity=2)
