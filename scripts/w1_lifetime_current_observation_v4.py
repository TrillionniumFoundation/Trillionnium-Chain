#!/usr/bin/env python3
"""V4 selected-source observation for one reviewed Serde lock delta. Security stays HOLD.

V1, V2 and V3 remain byte-for-byte historical owners. This successor changes
only the reviewed native lock relative to V3; its source-survey predicate is unchanged. Twenty
selected paths are not a full dependency, execution or hash-use closure.
"""
from __future__ import annotations
import argparse
import ast
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
from types import ModuleType

ROOT = Path(__file__).absolute().parents[1]
SELF = 'scripts/w1_lifetime_current_observation_v4.py'
TEST = 'scripts/ci/test_w1_lifetime_current_observation_v4.py'
CONTRACT = 'config/pon/w1-lifetime-current-source-v4.json'
CONTRACT_SHA256 = '662a9c79c14f6b13f0ff84291beb2cf8fe65f01f9020ca24f0e5e96cfc4c4b9c'
PREVIOUS = 'scripts/w1_lifetime_current_observation.py'
PREVIOUS_CONTRACT = 'config/pon/w1-lifetime-current-source-v2.json'
PREVIOUS_TEST = 'scripts/ci/test_w1_lifetime_current_observation.py'
LEGACY = 'tests/fixtures/w1-lifetime-historical-7150/ledger.py'
PRESERVED = {
    PREVIOUS: 'daa88c24d6d68c6c44e87fb05d1c23bd81db9ea8ab35ddbc53530e08ae0133e5',
    PREVIOUS_CONTRACT: '3bca9ef1cd01e6e1fc404e4d3e9d7a1849e0cee74ac8e21a5f23f254cd296dbf',
    PREVIOUS_TEST: '938402cc53e76d0f5f4fffa8d69762583de1350c6ce2e19b5c09fc2abe73d05a',
    LEGACY: '7e494ba406c63442dfbd17147d006b967cb07d7f6c886ce5779a0f2f05fceef6',
    'scripts/w1_lifetime_current_observation_v3.py': '8f55dca0bafb91d73edd7741a5718661acda3c7942b7c8cf0dca19dcff419918',
    'scripts/ci/test_w1_lifetime_current_observation_v3.py': '482fcdbbbc0cf9c868af03c758757720bdc356ccb2fd900881db39134466c9e8',
    'config/pon/w1-lifetime-current-source-v3.json': 'ea69e1240828d16afec1a8bc925f9e85d3ded3a6132549fddc2c668e043a23c1',
}
CURRENT = None
REVIEWED_BASELINE = {'commit': 'd2bed08553068b44d2e93241d387d54f50fbdca4', 'tree': 'e98be43c0cfb3c9439486f8298922125ff62dc0e'}
HISTORICAL = '7150d96a2112875b4afcf3023361a5cef4a0e4b1'
CHANGED = ('trillionnium/crates/trnm-crypto-primitives/Cargo.toml', 'trillionnium/Cargo.lock')
CANDIDATE_INPUT_BASIS = {'kind': 'actual-external-Cargo-locked-source-candidate', 'source_commit': None, 'original_resolver_result_sha256': 'f0a68443d31a02c747e7e688e07ee0e096c8e6d9c808aa61baed3cf3d2cda7ac', 'native_lock_sha256': '97ff9661eb8b3285221cecd698dcd41faddc32234b230a6c8ed15028df42446c', 'metadata_or_native_qualification_transferred': False}
PREVIOUS_CURRENT_V3 = {'reader': 'scripts/w1_lifetime_current_observation_v3.py', 'contract': 'config/pon/w1-lifetime-current-source-v3.json', 'tests': 'scripts/ci/test_w1_lifetime_current_observation_v3.py', 'reviewed_delta_paths': ['trillionnium/Cargo.lock'], 'expected_source_load_refusal': 'current source identity mismatch: trillionnium/Cargo.lock'}
MAX_BYTES = 2 * 1024 * 1024
QUALIFICATION = {
    'production_activation': False, 'consensus_admission': False,
    'whole_chain_post_quantum_qualified': False, 'actual_lifetime_failure_bound': None,
    'coverage_exhaustiveness_proved': False, 'composition_theorem_instantiated': False,
    'post_quantum_soundness_qualified': False, 'complete_w1_soundness_qualified': False,
    'quantum_work_qualified': False, 'native_execution_qualified': False,
    'pq_signature_qualification_inferred': False,
}

def require(value, message):
    if not value:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def strict_json(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            require(key not in out, 'duplicate JSON field')
            out[key] = value
        return out
    def nonfinite(_):
        raise ValueError('nonfinite JSON')
    require(type(raw) is bytes and len(raw) <= MAX_BYTES, 'JSON size bound')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)

def read_regular(root, relative, limit=MAX_BYTES):
    root = Path(root).absolute()
    require(root == root.resolve(strict=True), 'source root/ancestor alias')
    parts = PurePosixPath(relative)
    require(not parts.is_absolute() and parts.as_posix() == relative and bool(parts.parts)
            and all(part not in ('.', '..') for part in parts.parts), 'source path syntax')
    current = root
    for part in parts.parts[:-1]:
        current /= part
        require(stat.S_ISDIR(current.lstat().st_mode), 'nonregular source ancestor: ' + relative)
    path = root / relative
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= limit,
                'nonregular or oversized source: ' + relative)
        with os.fdopen(descriptor, 'rb', closefd=False) as stream:
            raw = stream.read(limit + 1)
        after, visible = os.fstat(descriptor), path.lstat()
        identity = lambda value: (value.st_dev, value.st_ino, value.st_size,
                                  value.st_mtime_ns, value.st_ctime_ns)
        require(identity(before) == identity(after) == identity(visible)
                and len(raw) == before.st_size, 'source changed during read: ' + relative)
        return raw
    finally:
        os.close(descriptor)

def load(root):
    contract_raw = read_regular(root, CONTRACT, 128 * 1024)
    require(sha(contract_raw) == CONTRACT_SHA256, 'unreviewed V4 source contract')
    contract = strict_json(contract_raw)
    require(set(contract) == {'schema', 'reviewed_source_commit', 'selected_source_scope',
                             'preserved_orchestration', 'changed_paths', 'sources',
                             'survey_version_transition', 'qualification', 'reviewed_source_baseline',
                             'candidate_input_basis', 'previous_current_v3'}, 'V4 fields')
    require(contract['schema'] == 'TRNM-W1-LIFETIME-CURRENT-SOURCE-CONTRACT4'
            and contract['reviewed_source_commit'] == CURRENT
            and contract['selected_source_scope'] ==
                '20_selected_paths_not_full_dependency_or_execution_closure'
            and contract['changed_paths'] == list(CHANGED), 'V4 namespace or scope')
    require(contract['preserved_orchestration'] == PRESERVED, 'preserved roster')
    require(contract['reviewed_source_baseline'] == REVIEWED_BASELINE,
            'reviewed source baseline changed')
    require(contract['candidate_input_basis'] == CANDIDATE_INPUT_BASIS,
            'candidate input provenance changed')
    require(contract['previous_current_v3'] == PREVIOUS_CURRENT_V3,
            'previous V3 source ownership changed')
    require(contract['survey_version_transition'] ==
            {'from': '0.1.1', 'to': '0.1.3', 'predicate': 'mldsa[0]["version"]'},
            'unreviewed survey transition')
    require(type(contract['qualification']) is dict
            and set(contract['qualification']) == set(QUALIFICATION)
            and all(contract['qualification'][k] is v for k, v in QUALIFICATION.items()),
            'unsupported qualification')
    preserved = {}
    for name, digest in PRESERVED.items():
        raw = read_regular(root, name)
        require(sha(raw) == digest, 'preserved historical bytes changed: ' + name)
        preserved[name] = raw
    previous = strict_json(preserved[PREVIOUS_CONTRACT])
    old_rows = previous['sources']
    rows = contract['sources']
    require(type(rows) is list and len(rows) == 20
            and [r['path'] for r in rows] == [r['path'] for r in old_rows],
            'selected source roster')
    legacy = ModuleType('_trnm_lifetime_preserved_v1')
    legacy.__file__ = str(Path(root) / LEGACY)
    exec(compile(preserved[LEGACY], legacy.__file__, 'exec'), legacy.__dict__)
    require(legacy.SOURCE_BASE == HISTORICAL
            and list(legacy.SOURCE_PINS) == [r['path'] for r in rows], 'legacy identity')
    sources, pins, changed = {}, {}, []
    for row, old in zip(rows, old_rows):
        require(set(row) == {'path', 'bytes', 'sha256', 'previous_sha256', 'git_oid', 'git_mode'},
                'source row fields')
        name = row['path']
        require(row['previous_sha256'] == old['current_sha256']
                and row['git_mode'] == '100644'
                and re.fullmatch('[0-9a-f]{40}', row['git_oid']) is not None
                and re.fullmatch('[0-9a-f]{64}', row['sha256']) is not None
                and type(row['bytes']) is int and 0 < row['bytes'] <= MAX_BYTES,
                'source row identity')
        data = read_regular(root, name, row['bytes'])
        require(len(data) == row['bytes'] and sha(data) == row['sha256']
                and hashlib.sha1(('blob ' + str(len(data)) + '\0').encode() + data).hexdigest()
                    == row['git_oid'], 'current source identity mismatch: ' + name)
        if row['previous_sha256'] != row['sha256']:
            changed.append(name)
        sources[name], pins[name] = data, row['sha256']
    require(tuple(changed) == CHANGED, 'unreviewed current delta')
    preceding = strict_json(preserved[PREVIOUS_CURRENT_V3['contract']])
    preceding_rows = preceding['sources']
    require([r['path'] for r in rows] == [r['path'] for r in preceding_rows],
            'V3 selected source roster changed')
    require([a['path'] for a, b in zip(rows, preceding_rows) if a != b]
            == PREVIOUS_CURRENT_V3['reviewed_delta_paths'], 'unreviewed delta from V3')
    previous_reader = ModuleType('_trnm_lifetime_preserved_v3')
    previous_reader.__file__ = str(Path(root) / PREVIOUS_CURRENT_V3['reader'])
    exec(compile(preserved[PREVIOUS_CURRENT_V3['reader']], previous_reader.__file__, 'exec'),
         previous_reader.__dict__)
    try:
        previous_reader.load(root)
    except ValueError as error:
        require(str(error) == PREVIOUS_CURRENT_V3['expected_source_load_refusal'],
                'unexpected preserved V3 source-load refusal')
    else:
        raise ValueError('preserved V3 unexpectedly accepted the new lock')
    return legacy, contract, sources, pins

def adapted_survey(root, legacy, pins):
    """One explicit AST predicate transition; no historical module mutation."""
    raw = read_regular(root, LEGACY)
    require(sha(raw) == PRESERVED[LEGACY], 'historical survey bytes changed')
    tree = ast.parse(raw)
    matches = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'source_survey']
    require(len(matches) == 1, 'historical source_survey roster')
    original = matches[0]
    fn = deepcopy(original)
    expected_left = ast.dump(ast.parse('mldsa[0]["version"]', mode='eval').body,
                             include_attributes=False)
    comparisons = [n for n in ast.walk(fn) if isinstance(n, ast.Compare)
                   and ast.dump(n.left, include_attributes=False) == expected_left
                   and len(n.ops) == 1 and isinstance(n.ops[0], ast.Eq)
                   and len(n.comparators) == 1 and isinstance(n.comparators[0], ast.Constant)
                   and n.comparators[0].value == '0.1.1']
    require(len(comparisons) == 1, 'survey version predicate differs')
    comparisons[0].comparators[0].value = '0.1.3'
    # Reverse the only permitted edit and compare the entire function AST.
    reverted = deepcopy(fn)
    changed = [n for n in ast.walk(reverted) if isinstance(n, ast.Compare)
               and ast.dump(n.left, include_attributes=False) == expected_left
               and len(n.comparators) == 1 and isinstance(n.comparators[0], ast.Constant)
               and n.comparators[0].value == '0.1.3']
    require(len(changed) == 1, 'ambiguous version transition')
    changed[0].comparators[0].value = '0.1.1'
    require(ast.dump(reverted, include_attributes=False) ==
            ast.dump(original, include_attributes=False), 'extra survey AST delta')
    context = dict(legacy.__dict__)
    context.update(SOURCE_PINS=dict(pins), SOURCE_BASE=CURRENT)
    module = ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[]))
    exec(compile(module, '<explicit-lifetime-V4-survey>', 'exec'), context)
    return context['source_survey'], {
        'original_function_ast_sha256': sha(ast.dump(original, include_attributes=False).encode()),
        'current_function_ast_sha256': sha(ast.dump(fn, include_attributes=False).encode()),
        'only_change': 'mldsa[0]["version"]: 0.1.1 -> 0.1.3',
        'historical_function_or_globals_modified': False,
    }

def required_paths(contract):
    return [CONTRACT, SELF, TEST, *PRESERVED, *[r['path'] for r in contract['sources']]]

def snapshot(root, contract):
    result = {}
    for name in required_paths(contract):
        data = read_regular(root, name)
        s = (Path(root) / name).lstat()
        result[name] = {'sha256': sha(data), 'bytes': len(data),
                        'metadata': [s.st_dev, s.st_ino, s.st_mode, s.st_size,
                                     s.st_mtime_ns, s.st_ctime_ns]}
    return result

def report(root=ROOT, raw=None):
    legacy, contract, sources, pins = load(root)
    before = snapshot(root, contract)
    original_pins, original_globals = dict(legacy.SOURCE_PINS), legacy.source_survey.__globals__
    survey_function, transition = adapted_survey(root, legacy, pins)
    survey = survey_function(sources)
    require(legacy.SOURCE_PINS == original_pins and legacy.SOURCE_BASE == HISTORICAL
            and legacy.source_survey.__globals__ is original_globals,
            'historical reader context was changed')
    value = legacy.serializable({
        'schema': 'TRNM-W1-LIFETIME-CURRENT-OBSERVATION4',
        'status': 'CURRENT_SELECTED_SOURCE_OBSERVED_SECURITY_HOLD',
        'reviewed_source_anchor': dict(REVIEWED_BASELINE),
        'candidate_input_basis': dict(CANDIDATE_INPUT_BASIS),
        'previous_current_v3_source_load_refusal': {
            'reason': PREVIOUS_CURRENT_V3['expected_source_load_refusal'],
            'historical_positive_replay_established': False, 'old_pins_changed': False},
        'current_source_contract': {'path': CONTRACT, 'sha256': CONTRACT_SHA256},
        'current_delta_paths': list(CHANGED),
        'preserved_historical_orchestration': dict(PRESERVED),
        'survey_transition': transition,
        'historical_reader_or_pin_bytes_changed': False,
        'historical_positive_replay_established': False,
        'current_source_observation_is_historical_reproduction': False,
        'actual_git_source_verified': False,
        'selected_source_survey': survey,
        'lifetime_ledger': legacy.evaluate(legacy.template() if raw is None else raw),
        'independent_acceptance': legacy.independent_acceptance_lines(survey),
        'counterexamples': legacy.counterexamples(),
        'qualification': dict(QUALIFICATION),
    })
    require(snapshot(root, contract) == before, 'source changed during observation')
    return value

def git_binding(root, expected_source, contract):
    require(re.fullmatch('[0-9a-f]{40}', expected_source) is not None, 'expected source syntax')
    env = dict(os.environ, GIT_NO_LAZY_FETCH='1', GIT_OPTIONAL_LOCKS='0',
               GIT_TERMINAL_PROMPT='0')
    def git(*argv):
        r = subprocess.run(['git', *argv], cwd=root, env=env, capture_output=True, timeout=30)
        require(r.returncode == 0 and len(r.stdout) <= 256 * 1024, 'Git source read refused')
        return r.stdout
    require(Path(git('rev-parse', '--show-toplevel').decode().strip()).resolve() == Path(root),
            'Git root differs from selected root')
    head = git('rev-parse', '--verify', 'HEAD').decode().strip()
    require(head == expected_source, 'actual HEAD differs from expected source')
    names = required_paths(contract)
    wire = git('ls-tree', '-z', expected_source, '--', *names)
    entries = {}
    for record in wire.split(b'\0'):
        if not record:
            continue
        tag, name = record.split(b'\t', 1)
        mode, kind, oid = tag.decode().split()
        path = name.decode()
        require(path not in entries and path in names and mode == '100644'
                and kind == 'blob', 'nonregular or unexpected source Git leaf')
        data = read_regular(root, path)
        require(hashlib.sha1(('blob ' + str(len(data)) + '\0').encode() + data).hexdigest() == oid,
                'worktree bytes differ from actual source Git leaf: ' + path)
        entries[path] = {'mode': mode, 'git_oid': oid, 'sha256': sha(data), 'bytes': len(data)}
    require(set(entries) == set(names), 'incomplete committed observation source')
    for row in contract['sources']:
        require(entries[row['path']]['git_oid'] == row['git_oid'], 'unreviewed committed selected source')
    return {'head': head, 'tree': git('rev-parse', 'HEAD^{tree}').decode().strip(),
            'scope': '20_selected_inputs_and_observation_orchestration_only',
            'files': entries, 'full_repository_source_closure_verified': False}

def current_report(root, expected_source, raw=None):
    root = Path(root).absolute()
    require(Path(__file__).absolute() == root / SELF, 'executed reader is outside selected root')
    _, contract, _, _ = load(root)
    before = snapshot(root, contract)
    binding = git_binding(root, expected_source, contract)
    value = report(root, raw)
    require(snapshot(root, contract) == before
            and git_binding(root, expected_source, contract) == binding,
            'source or HEAD changed during current observation')
    value['actual_git_source_verified'] = True
    value['actual_git_source'] = binding
    value['selected_source_survey']['base_commit'] = binding['head']
    return value

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=ROOT)
    p.add_argument('--expected-source', required=True)
    p.add_argument('--input', type=Path)
    args = p.parse_args()
    try:
        raw = None
        if args.input:
            legacy, _, _, _ = load(args.root)
            path = args.input.absolute()
            raw = legacy.strict_json(read_regular(path.parent, path.name, legacy.MAX_INPUT_BYTES))
        value = current_report(args.root, args.expected_source, raw)
        print(json.dumps(value, indent=2, sort_keys=True, allow_nan=False))
    except (ValueError, OSError, KeyError, TypeError, RecursionError,
            subprocess.TimeoutExpired) as error:
        print(json.dumps({'schema': 'TRNM-W1-LIFETIME-CURRENT-OBSERVATION4',
                          'status': 'REFUSED', 'error': str(error),
                          'qualification': QUALIFICATION}), file=sys.stderr)
        return 2
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
