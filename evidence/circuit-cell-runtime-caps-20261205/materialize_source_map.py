#!/usr/bin/env python3
"""Restore only fixed-commit, absent source-map paths; preserve current edits."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen
import hashlib
import json
import os
import subprocess
import time

ROOT = Path('/tmp/hepta-audit-67ad8f6cf7d2/Trillionnium-Chain')
AUDIT = Path('/tmp/chain-audit-67ad8f')
COMMIT = 'd078e4effd39192d3193688c43840a9d37f4509d'
PROTECTED = (
    'scripts/dev_circuit_evaluation.py',
    'scripts/test_dev_circuit_evaluation.py',
    'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md',
    'config/pon/pq-corpus-current-source-v2.json',
    'scripts/ci/pq_corpus_current_v2.py',
)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git_blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw).hexdigest()


def verify(raw, row):
    if len(raw) != row['bytes'] or git_blob(raw) != row['git_blob']:
        raise ValueError('fixed Git blob or byte length mismatch: ' + row['path'])


def create_absent(raw, row):
    path = row['path']
    if path in PROTECTED or Path(path).is_absolute() or '..' in Path(path).parts:
        raise ValueError('invalid or protected materialization target: ' + path)
    target = ROOT / path
    if not target.resolve(strict=False).is_relative_to(ROOT):
        raise ValueError('materialization target leaves checkout: ' + path)
    if target.is_symlink():
        raise ValueError('symlink materialization target: ' + path)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with target.open('xb') as stream:
            stream.write(raw)
    except FileExistsError:
        verify(target.read_bytes(), row)
        return 'already_present_matching'
    return 'created'


def main():
    plan = json.loads((AUDIT / 'source-map-download-plan.json').read_bytes())
    known = json.loads((AUDIT / 'source-map-object-sizes.json').read_bytes())
    known_paths = {row['path'] for row in known['known']}
    assert plan['commit'] == COMMIT
    assert plan['total_bytes'] == 188251456
    assert len(plan['missing_paths']) == 1498
    assert not (set(PROTECTED) & {row['path'] for row in plan['missing_paths']})
    before = {path: sha256(ROOT / path) for path in PROTECTED}
    began = time.monotonic()
    utc_start = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())

    def restore(row):
        started = time.monotonic()
        target = ROOT / row['path']
        result = dict(row, source=None, response_content_bytes=0, attempts=[])
        if target.exists():
            verify(target.read_bytes(), row)
            result.update(source='concurrent_materialization', result='already_present_matching', elapsed_seconds=0)
            return result
        if row['path'] in known_paths:
            env = dict(os.environ, GIT_NO_LAZY_FETCH='1')
            loaded = subprocess.run(
                ['git', 'cat-file', 'blob', row['git_blob']],
                cwd=ROOT, env=env, capture_output=True, check=True, timeout=20,
            )
            raw = loaded.stdout
            result['source'] = 'existing_local_git_blob'
        else:
            result['source'] = 'fixed_commit_raw_https'
            url = ('https://raw.githubusercontent.com/TrillionniumFoundation/'
                   'Trillionnium-Chain/' + COMMIT + '/' + quote(row['path'], safe='/'))
            for attempt in range(1, 4):
                received = 0
                try:
                    request = Request(url, headers={'User-Agent': 'Hepta-Circuit-Source-Audit'})
                    with urlopen(request, timeout=30) as response:
                        chunks = []
                        while True:
                            chunk = response.read(min(65536, row['bytes'] + 1 - received))
                            if not chunk:
                                break
                            chunks.append(chunk)
                            received += len(chunk)
                            if received > row['bytes']:
                                raise ValueError('response exceeds fixed blob byte length')
                        raw = b''.join(chunks)
                    verify(raw, row)
                    result['response_content_bytes'] += received
                    result['attempts'].append({'attempt': attempt, 'received_bytes': received, 'status': 'verified'})
                    break
                except Exception as error:
                    result['response_content_bytes'] += received
                    result['attempts'].append({'attempt': attempt, 'received_bytes': received, 'status': 'failed', 'error': str(error)})
                    if attempt == 3:
                        result.update(result='failed', elapsed_seconds=time.monotonic() - started)
                        return result
                    time.sleep(attempt)
        verify(raw, row)
        result.update(result=create_absent(raw, row), elapsed_seconds=time.monotonic() - started)
        return result

    receipts = []
    failures = []
    print(json.dumps({'status': 'starting', 'commit': COMMIT, 'paths': len(plan['missing_paths']), 'max_workers': 6,
                      'expected_file_content_bytes': plan['total_bytes'], 'protected_before': before}, sort_keys=True), flush=True)
    with (AUDIT / 'source-map-materialization-receipts.jsonl').open('w') as journal:
        with ThreadPoolExecutor(max_workers=6) as pool:
            futures = {pool.submit(restore, row): row for row in plan['missing_paths']}
            for future in as_completed(futures):
                row = futures[future]
                try:
                    result = future.result()
                except Exception as error:
                    result = dict(row, result='failed', error=str(error), response_content_bytes=0)
                receipts.append(result)
                if result['result'] == 'failed':
                    failures.append(result)
                journal.write(json.dumps(result, sort_keys=True) + '\n')
                journal.flush()
                if len(receipts) % 100 == 0 or len(receipts) == len(futures):
                    print(json.dumps({'completed': len(receipts), 'failed': len(failures),
                                      'response_content_bytes': sum(r['response_content_bytes'] for r in receipts),
                                      'elapsed_seconds': round(time.monotonic() - began, 3)}, sort_keys=True), flush=True)
    after = {path: sha256(ROOT / path) for path in PROTECTED}
    report = {
        'commit': COMMIT, 'max_workers': 6, 'utc_start': utc_start,
        'elapsed_seconds': time.monotonic() - began,
        'expected_file_content_bytes': plan['total_bytes'],
        'response_content_bytes': sum(r['response_content_bytes'] for r in receipts),
        'local_object_content_bytes': sum(r['bytes'] for r in receipts if r.get('source') == 'existing_local_git_blob'),
        'completed': len(receipts) - len(failures), 'failed': len(failures),
        'failed_paths': [r['path'] for r in failures],
        'protected_before_sha256': before, 'protected_after_sha256': after,
        'protected_files_unchanged': before == after,
        'git_index_operations': False,
        'namespace_or_roster_changes': False,
    }
    (AUDIT / 'source-map-materialization-result.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, sort_keys=True), flush=True)
    if failures or before != after:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
