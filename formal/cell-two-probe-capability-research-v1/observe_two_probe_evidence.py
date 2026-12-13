#!/usr/bin/env python3
"""Five fixed originals: execution completion and capability are separate.

No model/network/Git/Cargo/SDK/project module is invoked. Exit 0 requires a valid
two-of-two choice; 1 retains a valid capability failure; 2 is a refusal. The
original fixture must yield 1 with execution_complete true/capability_pass false.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import sys
import time

PREFIX = 'evidence/cell-storage-four-gates-20261111/current/model/'
INPUT_PATHS = {'summary': PREFIX+'summary.json',
    'execution_inputs': PREFIX+'operation-metadata/independent-execution-inputs.json',
    'observations': PREFIX+'operation-metadata/next-use-observations.json',
    'process_result': PREFIX+'operation-metadata/next-use-result.json',
    'native_result': PREFIX+'operation-metadata/native-result.json'}
AUTHORITY = dict(installation_authorized=False, selection_authorized=False,
    independent_accepted=False, prospective_accepted=False,
    public_reward_eligible=False, hepta_final_use=False)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True,
                      separators=(',', ':'), allow_nan=False).encode()


def strict_json(raw):
    def unique(items):
        obj = {}
        for key, value in items:
            require(key not in obj, 'duplicate JSON key')
            obj[key] = value
        return obj
    def finite(text):
        value = float(text)
        require(math.isfinite(value), 'nonfinite JSON float')
        return value
    def constant(_):
        raise ValueError('nonfinite JSON constant')
    return json.loads(raw, object_pairs_hook=unique, parse_float=finite, parse_constant=constant)


def identity(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def read_ordinary(path, maximum):
    require(path.is_absolute() and path.resolve(strict=True) == path, 'canonical input; no aliases')
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and before.st_size <= maximum, 'bounded single-link ordinary file')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        require(identity(os.fstat(fd)) == identity(before), 'changed before input read')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(maximum+1)
        require(len(raw) == before.st_size and identity(os.fstat(fd)) == identity(before)
                == identity(path.lstat()), 'changed while input was read')
        return raw, identity(before)
    finally:
        os.close(fd)


def require_unchanged(path, raw, before, maximum):
    current, after = read_ordinary(path, maximum)
    require(current == raw and after == before, 'input content or FD/stat identity changed')
    return after


def create_bytes(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        position = 0
        while position < len(raw):
            count = os.write(fd, raw[position:])
            require(count > 0, 'short output write')
            position += count
        os.fsync(fd)
    finally:
        os.close(fd)
    require(read_ordinary(path, len(raw))[0] == raw, 'create-only output readback mismatch')


def classify(policy, case, request, response):
    left, right = case['left'], case['right']
    require(type(left) is int and type(right) is int
            and -(1 << 63) <= left < (1 << 63) and -(1 << 63) <= right < (1 << 63),
            'strict signed64 operands')
    prompt = f'Answer with only yes or no. Is {left} greater than {right}?'
    require(type(case['request_id']) is str and case['prompt'] == prompt
            and canonical(request) == canonical({'request_id': case['request_id'], 'prompt': prompt}),
            'exact declared prompt and request')
    wire = canonical(dict(schema=policy['request_schema'], **request))
    require(response['schema'] == policy['response_schema']
            and response['profile'] == policy['response_profile']
            and response['request_id'] == case['request_id']
            and response['input_sha256'] == sha(wire), 'original response/input binding')
    require(response['descriptor'] == policy['descriptor']
            and response['artifact'] == policy['parent']['adapter']
            and response['file_sha256'] == policy['parent']['file_sha256']
            and response['contract'] == policy['parent']['contract'], 'exact original parent binding')
    require(canonical(response['authority']) == canonical(AUTHORITY), 'strict false authority')
    require(response['action_ids'] == policy['action_ids'] == ['no', 'yes'], 'fixed action ordering')
    scores = response['scores_q32']
    require(type(scores) is list and len(scores) == 2
            and all(type(x) is int and -(1 << 63) <= x < (1 << 63) for x in scores),
            'two strict signed64 scores; bool is not int')
    selected = None if scores[0] == scores[1] else ('yes' if scores[1] > scores[0] else 'no')
    expected = 'yes' if left > right else 'no'
    return dict(request_id=case['request_id'], input_sha256=sha(wire), scores_q32=scores,
        derived_restricted_choice=selected, expected_from_integer_relation=expected,
        correct=selected == expected, tie_unresolved=selected is None,
        free_text_generation_observed=False)


def evaluate(policy, data):
    require(policy['schema'] == 'trnm-cell-two-probe-capability-policy-candidate-v1'
            and policy['purpose'] == 'posthoc-fixed-historical-restricted-action-diagnostic'
            and policy['production_qualification'] is False and policy['B09_closed'] is False,
            'explicit historical research policy')
    require(type(policy['required_correct_cases']) is int and policy['required_correct_cases'] == 2
            and type(policy['cases']) is list and len(policy['cases']) == 2, 'fixed two-case denominator')
    summary, inputs, responses, terminal, native = (data[name] for name in
        ('summary', 'execution_inputs', 'observations', 'process_result', 'native_result'))
    require(summary['source'] == policy['original_execution_commit']
            and summary['tree'] == policy['original_execution_tree']
            and summary['run_passed'] is True and type(summary['native']['exit_code']) is int
            and summary['native']['exit_code'] == 0 and summary['native']['watchdog_terminated'] is False
            and summary['native']['interruption'] is None, 'completed original execution')
    require(all(summary[name] is False for name in ('independent_domains_qualified',
            'ordinary_hepta_final_use_qualified', 'production_qualified', 'wan_qualified')),
            'original qualification remains false')
    require(terminal['schema'] == policy['response_schema'] and terminal['connector_complete'] is True
            and terminal['failures'] == [] and type(terminal['observations']) is int
            and terminal['observations'] == 2 and type(terminal['supervisor']['exit_code']) is int
            and terminal['supervisor']['exit_code'] == 0 and terminal['supervisor']['outcome'] == 'success'
            and terminal['supervisor']['waited_child_reaped'] is True and native['passed'] is True,
            'original process completion and terminal evidence')
    require(canonical(terminal['authority']) == canonical(AUTHORITY), 'terminal false authority')
    require(inputs['schema'] == 'trnm.cell-sealed-research-execution.v1'
            and inputs['operation'] == policy['operation'] and inputs['descriptor'] == policy['descriptor']
            and canonical(inputs['parent']) == canonical(policy['parent']), 'bound execution input')
    require(type(inputs['requests']) is list and type(responses) is list
            and len(inputs['requests']) == len(responses) == 2, 'exact two original requests/responses')
    ids = [case['request_id'] for case in policy['cases']]
    require(all(type(x) is str for x in ids) and len(set(ids)) == 2, 'unique request IDs')
    rows = [classify(policy, case, request, response) for case, request, response in
            zip(policy['cases'], inputs['requests'], responses)]
    correct = sum(row['correct'] for row in rows)
    return dict(execution_complete=True, capability_pass=correct == 2, cases=rows,
        original_probe_count=2, correct_restricted_choices=correct,
        capability_status=f'CAPABILITY_{"PASSED" if correct == 2 else "FAILED"}_{correct}_OF_2')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-root', required=True)
    parser.add_argument('--policy', required=True)
    parser.add_argument('--expected-policy-sha256', required=True)
    parser.add_argument('--expected-reader-sha256', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    started = time.monotonic()
    root, policy_path, output = Path(args.input_root), Path(args.policy), Path(args.output)
    try:
        require(root.is_absolute() and root.resolve(strict=True) == root and root.is_dir(), 'canonical input root')
        require(output.is_absolute() and output.parent.resolve(strict=True) == output.parent
                and not output.is_relative_to(root) and not os.path.lexists(output), 'fresh external output directory')
        output.mkdir(mode=0o700)
    except Exception as error:
        print(json.dumps({'status': 'PREOUTPUT_REFUSAL', 'error': str(error), 'automatic_retry': False}), file=sys.stderr)
        return 2
    result = dict(schema='trnm-cell-two-probe-companion-observation-v2', status='REFUSED',
        execution_complete=None, capability_pass=False, reader_completed=False,
        authority=AUTHORITY, production_qualification=False, B09_closed=False,
        new_model_executions=0, new_training_steps=0, new_native_or_SDK_or_Cargo_executions=0,
        actual_Git_execution_verified=False, historical_runtime_status_rewritten=False,
        prospective_or_general_model_quality_inferred=False, first_failure=None,
        final_guard_errors=[], capture_errors=[], automatic_retry=False)
    captured, data, payloads, before, after = {}, {}, {}, [], []
    classified = policy = None
    def failure(error, phase):
        row = {'phase': phase, 'type': type(error).__name__, 'message': str(error)}
        if result['first_failure'] is None:
            result['first_failure'] = row
        return row
    try:
        for name, path, expected, maximum in (
                ('reader', Path(__file__), args.expected_reader_sha256, 65536),
                ('policy', policy_path, args.expected_policy_sha256, 32768)):
            raw, observed = read_ordinary(path, maximum)
            captured[name] = (path, raw, observed, maximum)
            payloads[name+'.original'] = raw
            before.append(dict(role=name, path=str(path), bytes=len(raw), sha256=sha(raw), identity=observed))
            require(sha(raw) == expected, 'externally approved '+name+' identity')
        policy = strict_json(captured['policy'][1])
        require(type(policy['input_files']) is dict and set(policy['input_files']) == set(INPUT_PATHS),
                'exact five-original declared domain')
        for role, rel in INPUT_PATHS.items():
            pin = policy['input_files'][role]
            require(pin['path'] == rel, 'exact original path')
            path = root/rel
            raw, observed = read_ordinary(path, 65536)
            captured[role] = (path, raw, observed, 65536)
            payloads[role+'.original.json'] = raw
            before.append(dict(role=role, path=str(path), bytes=len(raw), sha256=sha(raw), identity=observed))
            require(type(pin['bytes']) is int and len(raw) == pin['bytes'] and sha(raw) == pin['sha256'],
                    'complete original file length/SHA')
            require(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest() == pin['git_blob'],
                    'original Git blob content identity')
            data[role] = strict_json(raw)
        classified = evaluate(policy, data)
    except Exception as error:
        failure(error, 'read-bind-classify')
    finally:
        for role, (path, raw, observed, maximum) in captured.items():
            try:
                current = require_unchanged(path, raw, observed, maximum)
                after.append(dict(role=role, path=str(path), bytes=len(raw), sha256=sha(raw), identity=current))
            except Exception as error:
                result['final_guard_errors'].append(failure(error, 'final-source-'+role))
        if result['first_failure'] is None and classified is not None and len(data) == 5:
            result.update(classified, reader_completed=True, status='OBSERVED',
                source_publication_label=policy['source_publication_label'],
                original_execution_commit=policy['original_execution_commit'],
                original_execution_tree=policy['original_execution_tree'],
                operation=policy['operation'], policy_sha256=args.expected_policy_sha256,
                reader_sha256=args.expected_reader_sha256)
        for name, raw in payloads.items():
            try:
                create_bytes(output/name, raw)
            except Exception as error:
                result['capture_errors'].append(failure(error, 'capture-'+name))
        after = []
        for role, (path, raw, observed, maximum) in captured.items():
            try:
                current = require_unchanged(path, raw, observed, maximum)
                after.append(dict(role=role, path=str(path), bytes=len(raw), sha256=sha(raw), identity=current))
            except Exception as error:
                result['final_guard_errors'].append(failure(error, 'post-capture-source-'+role))
        if result['first_failure'] is not None:
            result.update(status='REFUSED', reader_completed=False, capability_pass=False,
                          execution_complete=None)
        result['complete_five_input_scope'] = len(data) == 5
        result['source_before_equals_after'] = canonical(before) == canonical(after)
        result['captured_original_roles'] = list(captured)
        result['elapsed_seconds_before_final_records'] = time.monotonic()-started
        for name, value in (('SOURCE_BEFORE.json', before), ('SOURCE_AFTER.json', after)):
            payloads[name] = canonical(value)+b'\n'
            try:
                create_bytes(output/name, payloads[name])
            except Exception as error:
                result['capture_errors'].append(failure(error, 'capture-'+name))
        if result['capture_errors']:
            result.update(status='REFUSED', reader_completed=False, capability_pass=False,
                          execution_complete=None)
        result['available_originals_retained'] = not result['capture_errors']
        result['capture_requires_separate_complete_manifest_and_exit'] = True
        code = 2 if not result['reader_completed'] else (0 if result['capability_pass'] else 1)
        try:
            body = json.dumps(result, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False).encode()+b'\n'
            create_bytes(output/'RESULT.json', body)
            files = []
            for name in [*payloads, 'RESULT.json']:
                raw, _ = read_ordinary(output/name, 65536)
                files.append({'path': name, 'bytes': len(raw), 'sha256': sha(raw)})
            manifest = dict(schema='trnm-cell-two-probe-capture-manifest-v2', files=files,
                file_count=len(files), artifact_set_complete=True, reader_returncode=code,
                model_executions=0, production_qualification=False)
            create_bytes(output/'ARTIFACT_MANIFEST.json', canonical(manifest)+b'\n')
        except Exception as error:
            print(json.dumps({'status': 'CAPTURE_REFUSED', 'error': str(error),
                              'first_failure': result['first_failure']}), file=sys.stderr)
            return 2
        print(json.dumps({'status': result['status'], 'execution_complete': result['execution_complete'],
            'capability_pass': result['capability_pass'], 'capture_manifest_written': True,
            'reader_returncode': code, 'new_model_executions': 0, 'production_qualification': False}, sort_keys=True))
        return code


if __name__ == '__main__':
    raise SystemExit(main())
