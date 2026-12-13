import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import tarfile
import time

BASE = pathlib.Path('/home/qian-qi/chain-audit-20261209-a04f')
ROOT = pathlib.Path('/home/qian-qi/chain-strong-matched-20261209-a04f')
OUT = pathlib.Path('/home/qian-qi/chain-strong-matched-results-20261209-a04f')
INPUT = pathlib.Path('/home/qian-qi/chain-audit-phase4-inputs-20261209-a04f.tar.gz')
HEAD = 'bf8121942397043195a1f82e295786f668668b0b'
BRANCH = 'fix/chain-strong-matched-20261209-a04f'
EXPECTED_ARCHIVE = '7a353f406a93b343a40a2e0aa37fe3b2dbde4a3ccedbda1ec2416b196ee3d3eb'
assert OUT.is_dir()
os.environ['GIT_TERMINAL_PROMPT'] = '0'


def run(name, args, cwd, stdin=None, timeout=180):
    start = time.monotonic_ns()
    p = subprocess.run(args, cwd=cwd, input=stdin, capture_output=True, timeout=timeout)
    (OUT / (name + '.stdout')).write_bytes(p.stdout)
    (OUT / (name + '.stderr')).write_bytes(p.stderr)
    record = {'argv': args, 'cwd': str(cwd), 'elapsed_ns': time.monotonic_ns() - start, 'returncode': p.returncode}
    (OUT / (name + '.receipt.json')).write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({'step': name, **record}), flush=True)
    if p.returncode:
        raise RuntimeError(name + ' failed; retained original stdout/stderr')
    return p.stdout


assert hashlib.sha256(INPUT.read_bytes()).hexdigest() == EXPECTED_ARCHIVE
run('05b-materialize-empty-index', ['/usr/bin/git', 'read-tree', '-mu', 'HEAD'], ROOT)
assert run('05c-exact-head', ['/usr/bin/git','rev-parse','HEAD'], ROOT).decode().strip() == HEAD
assert not run('05d-materialized-clean-status', ['/usr/bin/git','status','--porcelain'], ROOT).strip()
with tarfile.open(INPUT) as t:
    for member in t:
        assert member.isfile() and not pathlib.PurePosixPath(member.name).is_absolute()
        assert '..' not in pathlib.PurePosixPath(member.name).parts
    t.extractall(OUT / 'inputs', filter='data')
expected = json.loads((OUT / 'inputs/expected-production-manifest.json').read_text())
mismatches = []
for path, meta in expected['files'].items():
    p = ROOT / path
    if not p.is_file() or p.stat().st_size != meta['bytes'] or hashlib.sha256(p.read_bytes()).hexdigest() != meta['sha256']:
        mismatches.append(path)
identity = {'reference_commit': HEAD, 'files_checked': len(expected['files']), 'mismatches': mismatches,
            'cargo_lock_sha256': hashlib.sha256((ROOT / 'trillionnium/Cargo.lock').read_bytes()).hexdigest(),
            'input_archive_sha256': EXPECTED_ARCHIVE, 'production_tree_clean_before_observer': True}
(OUT / 'production-reference-identity.json').write_text(json.dumps(identity, indent=2) + '\n')
assert not mismatches, mismatches
run('06-preflight-before-observer', ['bash', 'scripts/project-preflight.sh'], ROOT)
example_dir = ROOT / 'trillionnium/crates/trnm-data-availability/examples'
for source in sorted((OUT / 'inputs/observer').rglob('*')):
    if source.is_file():
        target = example_dir / source.relative_to(OUT / 'inputs/observer')
        assert not target.exists(), target
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
run('07-preflight-with-observer', ['bash', 'scripts/project-preflight.sh'], ROOT)
run('08-final-status', ['/usr/bin/git', 'status', '--porcelain'], ROOT)
print(json.dumps({'result': 'PREPARED_NOT_BUILT', 'workspace': str(ROOT), 'results': str(OUT), **identity}), flush=True)

