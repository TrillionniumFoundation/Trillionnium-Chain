#!/usr/bin/env python3
"""Task-local recorder; invokes the original unmodified lane and source verifier."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

SOURCE = Path('/home/qq/chain-system-gates-06bb')
RUNS = Path('/home/qq/chain-system-gates-06bb-run')
PREP = RUNS / 'prerequisites-attempt-01'


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--commit', required=True)
    parser.add_argument('--lane', choices=('rust-baseline', 'repository-truth'), required=True)
    parser.add_argument('--attempt', type=int, default=1)
    args = parser.parse_args()
    if not re.fullmatch('[0-9a-f]{40}', args.commit) or args.attempt < 1:
        raise SystemExit('invalid commit or attempt')
    if 'GITHUB_ACTIONS' in os.environ:
        raise SystemExit('local recorder refuses an inherited GitHub Actions identity')
    out = RUNS / args.commit / f'{args.lane}-attempt-{args.attempt:02d}'
    out.mkdir(parents=True, exist_ok=False)
    for relative in ('cargo-home', 'target', 'tmp', 'receipts', 'logs'):
        (out / relative).mkdir()
    env = os.environ.copy()
    env.update({
        'PATH': str(PREP / 'pon-state-env/bin') + ':/home/qq/.cargo/bin:/usr/local/bin:/usr/bin:/bin',
        'RUSTUP_TOOLCHAIN': '1.95.0', 'CARGO_HOME': str(out / 'cargo-home'),
        'CARGO_TARGET_DIR': str(out / 'target'), 'TMPDIR': str(out / 'tmp'),
        'RUNNER_TEMP': str(out / 'tmp'), 'TRNM_CI_RECEIPT_DIR': str(out / 'receipts'),
        'TRNM_CI_TOOL_ROOT': str(PREP / 'tools'),
        'TRNM_RUNTIME_RELEASE_PYTHON': str(PREP / 'runtime-release-env/bin/python'),
        'CARGO_INCREMENTAL': '0', 'CARGO_BUILD_JOBS': '2', 'RUST_TEST_THREADS': '1',
        'CARGO_TERM_COLOR': 'never', 'PYTHONDONTWRITEBYTECODE': '1',
        'GIT_NO_LAZY_FETCH': '1', 'CI': 'true', 'TRNM_EXPECTED_SOURCE_SHA': args.commit,
    })
    provider = json.loads((PREP / 'receipts/pq-provider/provider.json').read_text())
    if provider['result'] != 'PREPARED_AND_SMOKE_VERIFIED':
        raise SystemExit('provider not prepared')
    if sha(SOURCE / 'scripts/ci/prepare_pq_provider.sh') != provider['preparation_script_sha256']:
        raise SystemExit('provider preparation script changed after preparation')
    for item in provider['native_backend_inputs']:
        path = Path(item['path'])
        if path.stat().st_size != item['bytes'] or sha(path) != item['sha256']:
            raise SystemExit('prepared native provider input changed: ' + str(path))
    expected_requirements = {
        'formal/pon-nakamoto-v1/requirements.txt': 'ae117e781e1420b46bfc2c4b9a550da3fe3f98ff9cbe868192036d34c342aed5',
        'scripts/ci/runtime-release-requirements.txt': '2acf07322b544b1d2318642b59877dd035bc7808590619f3cf23e75eedd0bbe7',
        'scripts/ci/tool-versions.env': 'b752f1fc81cdd1b4a2ca852e30f1597b27c08af13cef9259d066dbae825d1408',
    }
    for relative, expected in expected_requirements.items():
        if sha(SOURCE / relative) != expected:
            raise SystemExit(f'prepared dependency input changed: {relative}')
    allowed = {'OPENSSL_DIR', 'OPENSSL_STATIC', 'TRNM_PQ_OPENSSL', 'TRNM_PQ_OPENSSL_SHA256',
               'TRNM_PQ_OPENSSL_VERSION', 'OPENSSL_CONF', 'OPENSSL_MODULES'}
    values = dict(line.split('=', 1) for line in (PREP / 'provider.env').read_text().splitlines())
    if values.keys() != allowed or sha(Path(values['TRNM_PQ_OPENSSL'])) != values['TRNM_PQ_OPENSSL_SHA256']:
        raise SystemExit('provider output identity mismatch')
    env.update(values)
    steps = []
    report = {'schema': 'audit-local-original-lane-v1', 'expected_commit': args.commit,
              'lane': args.lane, 'scope': 'local original full lane; not GitHub workflow success',
              'github_actions_reported': False, 'production_activation': False,
              'started_unix_ns': time.time_ns(), 'steps': steps, 'lane_executed': False,
              'source_before_after_identical': False, 'runner_sha256': sha(Path(__file__)),
              'dependency_requirement_sha256': expected_requirements, 'environment': {
                  k: env[k] for k in ('PATH', 'RUSTUP_TOOLCHAIN', 'CARGO_HOME', 'CARGO_TARGET_DIR',
                      'TMPDIR', 'RUNNER_TEMP', 'TRNM_CI_RECEIPT_DIR', 'TRNM_CI_TOOL_ROOT',
                      'TRNM_RUNTIME_RELEASE_PYTHON', 'CARGO_INCREMENTAL', 'CARGO_BUILD_JOBS',
                      'RUST_TEST_THREADS', 'CARGO_TERM_COLOR', 'PYTHONDONTWRITEBYTECODE',
                      'GIT_NO_LAZY_FETCH', 'CI', 'TRNM_EXPECTED_SOURCE_SHA', *sorted(allowed))}}

    def run(name: str, argv: list[str]) -> int:
        item = {'name': name, 'argv': argv, 'cwd': str(SOURCE), 'started_unix_ns': time.time_ns()}
        steps.append(item)
        print(json.dumps({'event': 'start', **item}), flush=True)
        try:
            with (out / 'logs' / (name + '.stdout')).open('xb') as stdout, (out / 'logs' / (name + '.stderr')).open('xb') as stderr:
                result = subprocess.run(argv, cwd=SOURCE, env=env, stdout=stdout, stderr=stderr)
            item['exit_code'] = result.returncode
            return result.returncode
        finally:
            item['finished_unix_ns'] = time.time_ns()
            for kind in ('stdout', 'stderr'):
                path = out / 'logs' / (name + '.' + kind)
                if path.is_file():
                    item[kind] = {'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path)}
            print(json.dumps({'event': 'finish', **item}), flush=True)

    py = str(PREP / 'pon-state-env/bin/python')
    verifier = [py, '-B', 'scripts/ci/verify_ci_source.py', '--kind', 'head', '--expected-head', args.commit]
    exit_code = 2
    try:
        before = run('source-before', verifier + ['--output', str(out / 'source-before.json')])
        if before != 0:
            report['refusal'] = 'original source-before verifier rejected'
        elif run('project-preflight', ['/usr/bin/bash', 'scripts/project-preflight.sh', '--audit']) != 0:
            report['refusal'] = 'original project preflight rejected'
        else:
            report['lane_executed'] = True
            exit_code = run('original-lane', ['/usr/bin/bash', 'scripts/ci/ci_job.sh', args.lane])
            report['lane_exit_code'] = exit_code
    except Exception as error:
        report['recorder_error'] = repr(error)
        raise
    finally:
        try:
            after = run('source-after', verifier + ['--output', str(out / 'source-after.json')])
            before_path, after_path = out / 'source-before.json', out / 'source-after.json'
            report['source_before_after_identical'] = (
                after == 0 and before_path.is_file() and after_path.is_file()
                and before_path.read_bytes() == after_path.read_bytes())
            if not report['source_before_after_identical']:
                exit_code = exit_code if exit_code else 2
        except Exception as error:
            report['source_after_recorder_error'] = repr(error)
            exit_code = exit_code if exit_code else 2
        finally:
            report['finished_unix_ns'] = time.time_ns()
            report['recorder_exit_code'] = exit_code
            report['result'] = 'PASS' if exit_code == 0 else 'FAIL'
            (out / 'report.json').write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
            print(json.dumps({'event': 'report', 'path': str(out / 'report.json'),
                              'result': report['result'], 'exit_code': exit_code}), flush=True)
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())
