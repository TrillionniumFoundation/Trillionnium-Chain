import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import tarfile
import time

BASE = pathlib.Path('/home/qian-qi/chain-audit-20261209-a04f')
ROOT = pathlib.Path('/home/qian-qi/chain-strong-hash-opt-20261209-a04f')
OUT = pathlib.Path('/home/qian-qi/chain-strong-hash-opt-results-20261209-a04f')
PRIOR = pathlib.Path('/home/qian-qi/chain-strong-matched-results-20261209-a04f')
TARGET = pathlib.Path('/home/qian-qi/chain-audit-target-20261209-a04f')
PATCH = pathlib.Path('/home/qian-qi/chain-strong-hash-opt-patch-20261209-a04f.patch')
HEAD = 'bf8121942397043195a1f82e295786f668668b0b'
CARGO = '/home/qian-qi/.cargo/bin/cargo'
ENV = dict(os.environ, CARGO_TARGET_DIR=str(TARGET), CARGO_BUILD_JOBS='2', CARGO_NET_OFFLINE='true')
ALLOWED = {
    'trillionnium/crates/trnm-data-availability/src/cell/bep52_storage.rs',
    'trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer.rs',
    'trillionnium/crates/trnm-data-availability/src/cell/version_content.rs',
    'trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/tests.rs',
    'trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/tests/strong_content.rs',
    'trillionnium/crates/trnm-data-availability/src/cell/version_content/tests.rs',
}
assert OUT.is_dir()


def run(name, argv, cwd=ROOT, stdin=None, expected_tests=None, timeout=600):
    start = time.monotonic_ns()
    result = subprocess.run(argv, cwd=cwd, env=ENV, input=stdin, capture_output=True, timeout=timeout)
    (OUT / (name + '.stdout')).write_bytes(result.stdout)
    (OUT / (name + '.stderr')).write_bytes(result.stderr)
    summary = [dict(zip(['status', 'passed', 'failed', 'ignored'], [m[0], *map(int, m[1:])])) for m in
               re.findall(r'test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored;', result.stdout.decode())]
    count_ok = expected_tests is None or (sum(x['passed'] for x in summary) == expected_tests and all(x['failed'] == 0 and x['ignored'] == 0 for x in summary))
    receipt = {'argv': argv, 'cwd': str(cwd), 'returncode': result.returncode, 'elapsed_ns': time.monotonic_ns() - start,
               'test_summaries': summary, 'expected_tests': expected_tests, 'test_count_gate': count_ok,
               'stdout_sha256': hashlib.sha256(result.stdout).hexdigest(), 'stderr_sha256': hashlib.sha256(result.stderr).hexdigest()}
    (OUT / (name + '.receipt.json')).write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({'step': name, **receipt}), flush=True)
    assert result.returncode == 0 and count_ok, name + ' failed; all original logs retained'
    return result.stdout


def snapshot(name):
    expected = json.loads((PRIOR / 'inputs/expected-production-manifest.json').read_text())
    changed = {}
    for path, meta in expected['files'].items():
        actual = (ROOT / path).read_bytes()
        digest = hashlib.sha256(actual).hexdigest()
        if digest != meta['sha256']:
            changed[path] = {'sha256': digest, 'bytes': len(actual), 'reference_sha256': meta['sha256']}
    assert set(changed) <= ALLOWED, sorted(set(changed) - ALLOWED)
    observer = {}
    for source in sorted((PRIOR / 'formatted-observer').rglob('*')):
        if source.is_file():
            path = 'trillionnium/crates/trnm-data-availability/examples/' + str(source.relative_to(PRIOR / 'formatted-observer'))
            data = (ROOT / path).read_bytes()
            assert data == source.read_bytes(), path
            observer[path] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
    record = {'base': HEAD, 'production_files_checked': len(expected['files']), 'changed_files': changed,
              'unchanged_observer_files': observer, 'cargo_lock_sha256': hashlib.sha256((ROOT / 'trillionnium/Cargo.lock').read_bytes()).hexdigest()}
    (OUT / (name + '.source.json')).write_text(json.dumps(record, indent=2) + '\n')
    return record



formatted = json.loads((OUT/'12-formatted.source.json').read_text())
assert snapshot('17-regression-before') == formatted
run('17-preflight-before-regression', ['bash','scripts/project-preflight.sh'])
run('18-da-alltargets', [CARGO,'+1.95.0','test','--locked','--offline','-p','trnm-data-availability','--all-targets','--','--test-threads=1'], ROOT/'trillionnium',expected_tests=1078)
assert snapshot('18-regression-after') == formatted
run('19-da-doc', [CARGO,'+1.95.0','test','--locked','--offline','-p','trnm-data-availability','--doc'],ROOT/'trillionnium',expected_tests=17)
assert snapshot('19-doc-after') == formatted
run('20-strict-da-clippy', [CARGO,'+1.95.0','clippy','--locked','--offline','-p','trnm-data-availability','--all-targets','--','-D','warnings'],ROOT/'trillionnium')
assert snapshot('20-clippy-after') == formatted
run('21-fmt-check', [CARGO,'+1.95.0','fmt','--all','--check'],ROOT/'trillionnium')
metadata=json.loads(run('22-locked-graph', [CARGO,'+1.95.0','metadata','--locked','--offline','--format-version','1'],ROOT/'trillionnium'))
assert snapshot('22-graph-after') == formatted
assert len(metadata['workspace_members']) == 26 and len(metadata['resolve']['nodes']) == 183
run('23-release-observer-build', [CARGO,'+1.95.0','build','--locked','--offline','--release','-p','trnm-data-availability','--example','strong_parallel_throughput_observer'],ROOT/'trillionnium')
assert snapshot('23-build-after') == formatted
binary=TARGET/'release/examples/strong_parallel_throughput_observer'
identity={'source':formatted,'executable':str(binary),'executable_sha256':hashlib.sha256(binary.read_bytes()).hexdigest(),
          'baseline_executable_sha256':hashlib.sha256((OUT/'baseline-observer-elf').read_bytes()).hexdigest(),
          'workspace_members':26,'resolved_nodes':183,'da_tests':1078,'doc_tests':17,'strict_da_clippy':'PASS','fmt':'PASS',
          'performance_executed':False,'qualification':'HOLD_NO_GO'}
(OUT/'24-build-identity.json').write_text(json.dumps(identity,indent=2)+'\n')
print(json.dumps({'result':'REGRESSION_PASS_AWAITING_ROOT_PERFORMANCE_REVIEW',**identity}),flush=True)

