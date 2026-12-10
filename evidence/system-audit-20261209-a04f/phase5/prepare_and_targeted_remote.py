"""Explicit phase-5 native candidate preparation; run only after root patch review."""
import hashlib
import json
import os
import pathlib
import re
import subprocess
import tarfile
import time

BASE = pathlib.Path('/home/qian-qi/chain-audit-20261209-a04f')
ROOT = pathlib.Path('/home/qian-qi/chain-complete-strong-v3-20261209-a04f')
OUT = pathlib.Path('/home/qian-qi/chain-complete-strong-v3-results-20261209-a04f')
PATCH = pathlib.Path('/home/qian-qi/chain-complete-strong-v3-review-02-20261209-a04f.patch')
ARCHIVE = pathlib.Path('/home/qian-qi/chain-complete-strong-v3-review-20261209-a04f.tar.gz')
HEAD = 'bf8121942397043195a1f82e295786f668668b0b'
PATCH_SHA = '3ec377049197dc54a53769471a0d57ef26d907d865d5d70083f5a52215807a08'
CARGO = '/home/qian-qi/.cargo/bin/cargo'
ENV = dict(os.environ, CARGO_TARGET_DIR='/home/qian-qi/chain-audit-target-20261209-a04f',
           CARGO_BUILD_JOBS='2', CARGO_NET_OFFLINE='true')
ALLOWED = {
    'docs/development/specs/pon/CELL_BEP52_RELEASE_CONTENT_V3.md',
    'trillionnium/crates/trnm-data-availability/src/cell.rs',
    'trillionnium/crates/trnm-data-availability/src/cell/bep52_peer.rs',
    'trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release.rs',
    'trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release/content_v3.rs',
    'trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release/content_v3/tests.rs',
    'trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release/content_v3/tests/controls.rs',
    'trillionnium/crates/trnm-data-availability/src/cell/version_content.rs',
    'trillionnium/crates/trnm-data-availability/src/cell/version_content/tests.rs',
}
NEW = [p for p in ALLOWED if 'content_v3' in p or p.endswith('CELL_BEP52_RELEASE_CONTENT_V3.md')]
OUT.mkdir(exist_ok=False)


def run(name, argv, cwd=ROOT, stdin=None, expected_tests=None, timeout=600):
    start = time.monotonic_ns()
    try:
        result = subprocess.run(argv, cwd=cwd, env=ENV, input=stdin, capture_output=True, timeout=timeout)
        stdout, stderr, code = result.stdout, result.stderr, result.returncode
        timed_out = False
    except subprocess.TimeoutExpired as error:
        stdout, stderr, code = error.stdout or b'', error.stderr or b'', None
        timed_out = True
    (OUT / (name + '.stdout')).write_bytes(stdout)
    (OUT / (name + '.stderr')).write_bytes(stderr)
    summaries = [dict(zip(['status', 'passed', 'failed', 'ignored'], [m[0], *map(int, m[1:])]))
                 for m in re.findall(r'test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored;', stdout.decode(errors='replace'))]
    count_ok = expected_tests is None or (sum(x['passed'] for x in summaries) == expected_tests
        and all(x['failed'] == 0 and x['ignored'] == 0 for x in summaries))
    receipt = {'argv': argv, 'cwd': str(cwd), 'returncode': code, 'timeout': timed_out,
               'elapsed_ns': time.monotonic_ns() - start, 'test_summaries': summaries,
               'expected_tests': expected_tests, 'test_count_gate': count_ok,
               'stdout_sha256': hashlib.sha256(stdout).hexdigest(), 'stderr_sha256': hashlib.sha256(stderr).hexdigest()}
    (OUT / (name + '.receipt.json')).write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({'step': name, **receipt}), flush=True)
    assert code == 0 and count_ok, name + ' failed; original observations retained'
    return stdout


def snapshot(name):
    changed = set(subprocess.check_output(['/usr/bin/git', 'diff', '--name-only', 'HEAD'], cwd=ROOT, text=True).splitlines())
    assert changed <= ALLOWED, sorted(changed - ALLOWED)
    untracked = subprocess.check_output(['/usr/bin/git', 'ls-files', '--others', '--exclude-standard'], cwd=ROOT, text=True).splitlines()
    assert not untracked, untracked
    files = {}
    for path in sorted(changed):
        raw = (ROOT / path).read_bytes()
        files[path] = {'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}
    value = {'baseline_commit': HEAD, 'changed_files': files,
             'cargo_lock_sha256': hashlib.sha256((ROOT / 'trillionnium/Cargo.lock').read_bytes()).hexdigest()}
    (OUT / (name + '.source.json')).write_text(json.dumps(value, indent=2) + '\n')
    return value


try:
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest() == PATCH_SHA
    (OUT / 'review-02.patch').write_bytes(PATCH.read_bytes())
    run('00-base-preflight', ['bash', 'scripts/project-preflight.sh', '--audit'], BASE)
    run('01-create-isolated-worktree', ['/usr/bin/git', 'worktree', 'add', '--no-checkout', '-b',
        'fix/chain-complete-strong-v3-20261209-a04f', str(ROOT), HEAD], BASE)
    evidence = ['/' + p for p in subprocess.check_output(['/usr/bin/git', 'ls-files', '-z'], cwd=BASE).decode().split('\0')
                if p.startswith('evidence/') and (BASE / p).is_file()]
    patterns = ['/AGENTS.md', '/PROJECT_ID', '/PROJECT_BOUNDARY.json', '/rust-toolchain.toml',
                '/trillionnium/', '/config/', '/scripts/', '/tests/', '/formal/',
                '/docs/development/specs/pon/CELL_BEP52_RELEASE_CONTENT_V3.md'] + sorted(evidence)
    run('02-bounded-projection', ['/usr/bin/git', 'sparse-checkout', 'set', '--no-cone', '--stdin'], stdin=('\n'.join(patterns) + '\n').encode())
    run('03-materialize-base', ['/usr/bin/git', 'read-tree', '-mu', 'HEAD'])
    assert not run('04-clean-base', ['/usr/bin/git', 'status', '--porcelain']).strip()
    assert run('05-exact-base', ['/usr/bin/git', 'rev-parse', 'HEAD']).decode().strip() == HEAD
    run('06-preflight-before-edit', ['bash', 'scripts/project-preflight.sh'])
    run('07-exact-patch-check', ['/usr/bin/git', 'apply', '--check', str(PATCH)])
    run('08-apply-reviewed-patch', ['/usr/bin/git', 'apply', str(PATCH)])
    run('09-track-new-diff-entries', ['/usr/bin/git', 'add', '-N', '--', *sorted(NEW)])
    snapshot('10-before-format')
    run('11-native-format', [CARGO, '+1.95.0', 'fmt', '--all'], ROOT / 'trillionnium')
    formatted = snapshot('12-formatted')
    assert set(formatted['changed_files']) == ALLOWED
    patch = run('13-formatted-patch', ['/usr/bin/git', '--no-pager', 'diff', '--binary', 'HEAD'])
    (OUT / 'complete-strong-v3-formatted.patch').write_bytes(patch)
    for path in sorted(ALLOWED):
        target = OUT / 'formatted-source' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / path).read_bytes())
    run('14-v3-owner-controls', [CARGO, '+1.95.0', 'test', '--locked', '--offline', '-p', 'trnm-data-availability',
        '--lib', 'cell::bep52_peer::release::content_v3::tests::', '--', '--nocapture', '--test-threads=1'],
        ROOT / 'trillionnium', expected_tests=12)
    assert snapshot('14-after-owner-controls') == formatted
    run('15-same-byte-scanner-controls', [CARGO, '+1.95.0', 'test', '--locked', '--offline', '-p', 'trnm-data-availability',
        '--lib', 'cell::version_content::tests::complete_scanner_', '--', '--nocapture', '--test-threads=1'],
        ROOT / 'trillionnium', expected_tests=2)
    assert snapshot('15-after-scanner-controls') == formatted
    print(json.dumps({'result': 'TARGETED_PASS_AWAITING_EXACT_FORMATTED_REVIEW', 'new_unique_tests': 14,
                      'source': formatted, 'full_regression_run': False, 'product_gate': False}), flush=True)
finally:
    with tarfile.open(ARCHIVE, 'w:gz') as archive:
        for source in sorted(OUT.rglob('*')):
            if source.is_file(): archive.add(source, arcname=str(source.relative_to(OUT)), recursive=False)
    print(json.dumps({'review_archive': str(ARCHIVE), 'bytes': ARCHIVE.stat().st_size,
                      'sha256': hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()}), flush=True)
