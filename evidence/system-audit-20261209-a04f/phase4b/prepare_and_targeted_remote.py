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
OUT.mkdir(exist_ok=False)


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


assert hashlib.sha256(PATCH.read_bytes()).hexdigest() == 'b186bef3ea04b6ac0c25a9d99c33697576ed621428ba55c889a34e05f73107d7'
shutil.copy2(PATCH, OUT / 'checked-storage-attempt01.patch')
run('00-base-preflight', ['bash', 'scripts/project-preflight.sh', '--audit'], BASE)
run('01-isolated-worktree', ['/usr/bin/git', 'worktree', 'add', '--no-checkout', '-b', 'fix/chain-strong-hash-opt-20261209-a04f', str(ROOT), HEAD], BASE)
extra_evidence = []
for path in subprocess.check_output(['/usr/bin/git', 'ls-files', '-z'], cwd=BASE).decode().split('\0'):
    if path.startswith('evidence/') and (BASE / path).is_file():
        extra_evidence.append('/' + path)
patterns = ['/AGENTS.md','/PROJECT_ID','/PROJECT_BOUNDARY.json','/rust-toolchain.toml','/trillionnium/','/config/','/scripts/','/tests/','/formal/'] + sorted(extra_evidence)
run('02-sparse-patterns', ['/usr/bin/git', 'sparse-checkout', 'set', '--no-cone', '--stdin'], stdin=('\n'.join(patterns) + '\n').encode())
run('03-materialize-reference', ['/usr/bin/git', 'read-tree', '-mu', 'HEAD'])
assert not run('04-clean-reference', ['/usr/bin/git', 'status', '--porcelain']).strip()
assert run('05-reference-head', ['/usr/bin/git', 'rev-parse', 'HEAD']).decode().strip() == HEAD
for source in sorted((PRIOR / 'formatted-observer').rglob('*')):
    if source.is_file():
        target = ROOT / 'trillionnium/crates/trnm-data-availability/examples' / source.relative_to(PRIOR / 'formatted-observer')
        target.parent.mkdir(parents=True, exist_ok=True)
        assert not target.exists()
        shutil.copy2(source, target)
baseline = snapshot('06-before-patch')
assert not baseline['changed_files']
old_identity = json.loads((PRIOR / '15-built-identity.json').read_text())
old_binary = pathlib.Path(old_identity['executable'])
assert hashlib.sha256(old_binary.read_bytes()).hexdigest() == old_identity['executable_sha256']
shutil.copy2(old_binary, OUT / 'baseline-observer-elf')
run('07-preflight-before-patch', ['bash', 'scripts/project-preflight.sh'])
run('08-patch-check', ['/usr/bin/git', 'apply', '--check', str(PATCH)])
run('09-apply-patch', ['/usr/bin/git', 'apply', str(PATCH)])
snapshot('10-before-format')
run('11-format', [CARGO, '+1.95.0', 'fmt', '--all'], ROOT / 'trillionnium')
formatted = snapshot('12-formatted')
assert set(formatted['changed_files']) == ALLOWED
patch = run('13-exact-formatted-patch', ['/usr/bin/git', 'diff', '--binary', 'HEAD'])
(OUT / 'checked-storage-formatted.patch').write_bytes(patch)
for path in sorted(ALLOWED):
    target = OUT / 'formatted-source' / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes((ROOT / path).read_bytes())
run('14-new-checked-byte-controls', [CARGO, '+1.95.0', 'test', '--locked', '--offline', '-p', 'trnm-data-availability', '--lib', 'checked_storage', '--', '--nocapture', '--test-threads=1'], ROOT / 'trillionnium', expected_tests=3)
assert snapshot('14-after-checked-controls') == formatted
run('15-public-dual-hash-control', [CARGO, '+1.95.0', 'test', '--locked', '--offline', '-p', 'trnm-data-availability', '--lib', 'cell::version_content::tests::public_chunk_checker_retains_independent_legacy_hash_and_error_order', '--', '--exact', '--nocapture', '--test-threads=1'], ROOT / 'trillionnium', expected_tests=1)
assert snapshot('15-after-public-control') == formatted
run('16-retained-strong-controls', [CARGO, '+1.95.0', 'test', '--locked', '--offline', '-p', 'trnm-data-availability', '--lib', 'cell::bep52_storage::peer::tests::strong_content::', '--', '--nocapture', '--test-threads=1'], ROOT / 'trillionnium', expected_tests=14)
assert snapshot('16-after-retained-strong') == formatted
package = OUT.parent / 'chain-strong-hash-opt-review-20261209-a04f.tar.gz'
with tarfile.open(package, 'w:gz') as archive:
    for source in sorted((OUT / 'formatted-source').rglob('*')):
        if source.is_file(): archive.add(source, arcname=str(source.relative_to(OUT)), recursive=False)
    for name in ['checked-storage-formatted.patch', '12-formatted.source.json', '14-new-checked-byte-controls.receipt.json', '14-new-checked-byte-controls.stdout', '14-new-checked-byte-controls.stderr', '15-public-dual-hash-control.receipt.json', '15-public-dual-hash-control.stdout', '15-public-dual-hash-control.stderr', '16-retained-strong-controls.receipt.json', '16-retained-strong-controls.stdout', '16-retained-strong-controls.stderr']:
        archive.add(OUT / name, arcname=name, recursive=False)
print(json.dumps({'result':'TARGETED_PASS_AWAITING_ROOT_PERFORMANCE_REVIEW','base':HEAD,'patch_sha256':hashlib.sha256(patch).hexdigest(),
                  'review_archive':str(package),'archive_bytes':package.stat().st_size,'archive_sha256':hashlib.sha256(package.read_bytes()).hexdigest(),
                  'new_controls':4,'strong_suite':14,'unique_selected_tests':16,'source':formatted}),flush=True)
