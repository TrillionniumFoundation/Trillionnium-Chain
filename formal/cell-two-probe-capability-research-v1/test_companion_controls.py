#!/usr/bin/env python3
"""Nine ordinary metadata/file controls; no model/project/native execution."""
import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import unittest

ARGS = OWNER = OUT = POLICY = DATA = None


class CompanionControls(unittest.TestCase):
    def sample(self):
        return (copy.deepcopy(POLICY), copy.deepcopy(POLICY['cases'][0]),
                copy.deepcopy(DATA['execution_inputs']['requests'][0]),
                copy.deepcopy(DATA['observations'][0]))

    def test_duplicate_json_key_is_refused(self):
        with self.assertRaisesRegex(ValueError, 'duplicate JSON key'):
            OWNER.strict_json(b'{"a":1,"a":2}')

    def test_nonfinite_or_overflow_float_is_refused(self):
        for text in (b'NaN', b'Infinity', b'1e400'):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, 'nonfinite'):
                OWNER.strict_json(text)

    def test_boolean_score_and_authority_zero_are_refused(self):
        policy, case, request, response = self.sample()
        response['scores_q32'][0] = False
        with self.assertRaisesRegex(ValueError, 'bool is not int'):
            OWNER.classify(policy, case, request, response)
        policy, case, request, response = self.sample()
        response['authority']['independent_accepted'] = 0
        with self.assertRaisesRegex(ValueError, 'false authority'):
            OWNER.classify(policy, case, request, response)

    def test_parent_binding_mismatch_is_refused(self):
        policy, case, request, response = self.sample()
        response['artifact'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'parent binding'):
            OWNER.classify(policy, case, request, response)

    def test_tie_is_unresolved_and_not_correct(self):
        policy, case, request, response = self.sample()
        response['scores_q32'] = [0, 0]
        observed = OWNER.classify(policy, case, request, response)
        self.assertIsNone(observed['derived_restricted_choice'])
        self.assertTrue(observed['tie_unresolved'])
        self.assertFalse(observed['correct'])

    def test_real_two_records_keep_runtime_success_and_capability_failure(self):
        observed = OWNER.evaluate(POLICY, DATA)
        self.assertIs(observed['execution_complete'], True)
        self.assertIs(observed['capability_pass'], False)
        self.assertEqual(observed['original_probe_count'], 2)
        self.assertEqual(observed['correct_restricted_choices'], 1)
        self.assertEqual(observed['capability_status'], 'CAPABILITY_FAILED_1_OF_2')
        self.assertEqual([x['derived_restricted_choice'] for x in observed['cases']], ['yes', 'yes'])
        self.assertEqual([x['expected_from_integer_relation'] for x in observed['cases']], ['yes', 'no'])
        self.assertIs(DATA['summary']['run_passed'], True)

    def test_ordinary_file_mutation_and_alias_are_refused(self):
        directory = OUT/'ordinary-file-control'; directory.mkdir(mode=0o700)
        path = directory/'input'; OWNER.create_bytes(path, b'ordinary original')
        raw, ident = OWNER.read_ordinary(path, 64)
        path.write_bytes(b'ordinary changed')
        with self.assertRaisesRegex(ValueError, 'changed'):
            OWNER.require_unchanged(path, raw, ident, 64)
        alias = directory/'alias'; alias.symlink_to(path)
        with self.assertRaisesRegex(ValueError, 'aliases'):
            OWNER.read_ordinary(alias, 64)
        alias.unlink()
        OWNER.create_bytes(directory/'before.original', raw)

    def test_create_only_preserves_existing_output(self):
        directory = OUT/'create-only-control'; directory.mkdir(mode=0o700)
        path = directory/'record'; OWNER.create_bytes(path, b'first original')
        before = OWNER.read_ordinary(path, 64)
        with self.assertRaises(FileExistsError):
            OWNER.create_bytes(path, b'replacement')
        self.assertEqual(OWNER.read_ordinary(path, 64), before)

    def test_missing_original_keeps_refusal_and_all_attempted_output(self):
        inputs = OUT/'refusal-inputs'; inputs.mkdir(mode=0o700)
        for role, rel in OWNER.INPUT_PATHS.items():
            if role == 'observations':
                continue
            path = inputs/rel; path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            OWNER.create_bytes(path, (Path(ARGS.input_root)/rel).read_bytes())
        target = OUT/'refusal-output'
        argv = [sys.executable, '-I', '-B', ARGS.reader, '--input-root', str(inputs),
            '--policy', ARGS.policy, '--expected-policy-sha256', ARGS.expected_policy_sha256,
            '--expected-reader-sha256', ARGS.expected_reader_sha256, '--output', str(target)]
        started = time.monotonic(); timed_out = False; code = None
        try:
            process = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     timeout=10, check=False)
            stdout, stderr, code = process.stdout, process.stderr, process.returncode
        except subprocess.TimeoutExpired as error:
            timed_out = True
            stdout, stderr = error.stdout or b'', error.stderr or b''
        OWNER.create_bytes(OUT/'refusal-child.stdout', stdout)
        OWNER.create_bytes(OUT/'refusal-child.stderr', stderr)
        OWNER.create_bytes(OUT/'refusal-child-command.json', OWNER.canonical(dict(argv=argv,
            returncode=code, timed_out=timed_out, wall_seconds=time.monotonic()-started,
            stdout_bytes=len(stdout), stdout_sha256=OWNER.sha(stdout),
            stderr_bytes=len(stderr), stderr_sha256=OWNER.sha(stderr), model_executions=0))+b'\n')
        self.assertFalse(timed_out)
        self.assertEqual(code, 2)
        result = OWNER.strict_json((target/'RESULT.json').read_bytes())
        self.assertEqual(result['status'], 'REFUSED')
        self.assertEqual(result['first_failure']['phase'], 'read-bind-classify')
        self.assertEqual(result['first_failure']['type'], 'FileNotFoundError')
        self.assertIsNone(result['execution_complete'])
        self.assertIs(result['capability_pass'], False)
        self.assertIs(result['reader_completed'], False)
        self.assertTrue(result['source_before_equals_after'])
        manifest = OWNER.strict_json((target/'ARTIFACT_MANIFEST.json').read_bytes())
        self.assertTrue(manifest['artifact_set_complete'])
        self.assertEqual(manifest['reader_returncode'], 2)
        for row in manifest['files']:
            raw = (target/row['path']).read_bytes()
            self.assertEqual(len(raw), row['bytes'])
            self.assertEqual(OWNER.sha(raw), row['sha256'])


def main():
    global ARGS, OWNER, OUT, POLICY, DATA
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('reader', 'policy', 'input-root', 'output', 'expected-reader-sha256',
                 'expected-policy-sha256', 'expected-tests-sha256'):
        parser.add_argument('--'+name, required=True)
    ARGS = parser.parse_args()
    reader = Path(ARGS.reader)
    raw = reader.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ARGS.expected_reader_sha256:
        raise ValueError('reviewed reader module identity')
    import types
    namespace = {'__name__': 'reviewed_companion_without_main', '__file__': str(reader)}
    exec(compile(raw, str(reader), 'exec'), namespace)
    OWNER = types.SimpleNamespace(**namespace)
    raw_again, reader_identity = OWNER.read_ordinary(reader, 65536)
    OWNER.require(raw_again == raw, 'same captured module bytes')
    self_path = Path(__file__)
    self_raw, self_identity = OWNER.read_ordinary(self_path, 65536)
    OWNER.require(OWNER.sha(self_raw) == ARGS.expected_tests_sha256, 'reviewed ordinary-control source')
    policy_raw, policy_identity = OWNER.read_ordinary(Path(ARGS.policy), 32768)
    OWNER.require(OWNER.sha(policy_raw) == ARGS.expected_policy_sha256, 'reviewed policy')
    POLICY = OWNER.strict_json(policy_raw)
    input_root = Path(ARGS.input_root)
    frozen = [(reader, raw, reader_identity, 65536), (self_path, self_raw, self_identity, 65536),
              (Path(ARGS.policy), policy_raw, policy_identity, 32768)]
    DATA = {}
    for role, rel in OWNER.INPUT_PATHS.items():
        path = input_root/rel
        content, ident = OWNER.read_ordinary(path, 65536)
        pin = POLICY['input_files'][role]
        OWNER.require(pin['path'] == rel and len(content) == pin['bytes']
                      and OWNER.sha(content) == pin['sha256'], 'fixed original control input')
        OWNER.require(hashlib.sha1(b'blob '+str(len(content)).encode()+b'\0'+content).hexdigest()
                      == pin['git_blob'], 'fixed original control blob')
        DATA[role] = OWNER.strict_json(content)
        frozen.append((path, content, ident, 65536))
    OUT = Path(ARGS.output)
    OWNER.require(OUT.is_absolute() and OUT.parent.resolve(strict=True) == OUT.parent
                  and not OUT.is_relative_to(input_root) and not os.path.lexists(OUT), 'fresh ordinary-control output')
    OUT.mkdir(mode=0o700)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(CompanionControls)
    registered = [test.id() for test in suite]
    class ObservedResult(unittest.TextTestResult):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.started_ids = []
            self.success_ids = []
        def startTest(self, test):
            self.started_ids.append(test.id())
            super().startTest(test)
        def addSuccess(self, test):
            self.success_ids.append(test.id())
            super().addSuccess(test)
    started = time.monotonic()
    observed = unittest.TextTestRunner(verbosity=2, resultclass=ObservedResult).run(suite)
    guards = []
    for path, content, ident, maximum in frozen:
        try:
            OWNER.require_unchanged(path, content, ident, maximum)
        except Exception as error:
            guards.append({'path': str(path), 'type': type(error).__name__, 'message': str(error)})
    passed = (observed.wasSuccessful() and not observed.skipped and not guards
              and len(registered) == 9 and sorted(registered) == sorted(observed.started_ids)
              == sorted(observed.success_ids))
    result = dict(schema='trnm-cell-two-probe-companion-ordinary-controls-v2',
        registered_ids=registered, started_ids=observed.started_ids, successful_ids=observed.success_ids,
        tests_run=observed.testsRun, ordinary_test_denominator=9,
        failures=[{'id': t.id(), 'traceback': detail} for t, detail in observed.failures],
        errors=[{'id': t.id(), 'traceback': detail} for t, detail in observed.errors],
        skipped=[{'id': t.id(), 'reason': reason} for t, reason in observed.skipped],
        source_guard_errors=guards, source_files_guarded=len(frozen), passed=passed,
        elapsed_seconds=time.monotonic()-started, new_model_or_native_executions=0,
        original_model_execution_replayed=False, production_qualification=False, B09_closed=False)
    OWNER.create_bytes(OUT/'RESULT.json', json.dumps(result, sort_keys=True, indent=2,
                       ensure_ascii=False, allow_nan=False).encode()+b'\n')
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
