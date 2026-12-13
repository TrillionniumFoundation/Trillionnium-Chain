import hashlib
import json
import os
import pathlib
import subprocess
import tarfile
import time

ROOT = pathlib.Path('/home/qian-qi/chain-complete-strong-v3-20261209-a04f')
OUT = pathlib.Path('/home/qian-qi/chain-complete-strong-v3-results-20261209-a04f')
DEST = OUT / 'combined-format'
DEST.mkdir(exist_ok=False)
ENV = dict(os.environ, CARGO_TARGET_DIR='/home/qian-qi/chain-audit-target-20261209-a04f',
           CARGO_BUILD_JOBS='2', CARGO_NET_OFFLINE='true')
EXPECTED = {'docs/development/specs/pon/CELL_BEP52_RELEASE_CONTENT_V3.md': {'bytes': 8724, 'sha256': '3ce13045aa076796be77324e8bb64710cca559625d30f2ed8bdbfab7da40f0a5'}, 'trillionnium/crates/trnm-data-availability/src/cell.rs': {'bytes': 16204, 'sha256': '6d49293dea663558a58d2ab0ec46ec72a10064c2c4448f75fe937a3595b21ca5'}, 'trillionnium/crates/trnm-data-availability/src/cell/bep52_peer.rs': {'bytes': 40336, 'sha256': 'd2f1c70b5aaca1b145f82ef9b3c7ab3237e5f2d9f843e417e26907cebd97d174'}, 'trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release.rs': {'bytes': 13960, 'sha256': '6d0470661c755a7a3e331276e7c647f18fc82179a445917af2afbc8f27361ca9'}, 'trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release/content_v3.rs': {'bytes': 15500, 'sha256': '03e956897859d1d14f6d4ab70e51afdd66fec2d3f0f8bc854f886600eaf480f3'}, 'trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release/content_v3/tests.rs': {'bytes': 19054, 'sha256': '695a4b1c2e11493b9106670e07cf77f1a51aef70fa72ca5f517c1c75a737bbf7'}, 'trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release/content_v3/tests/controls.rs': {'bytes': 29531, 'sha256': '5858dbefe38a64d969337a361f2f35192eb9cc88c2f7328f3f3d0bed9cdf068d'}, 'trillionnium/crates/trnm-data-availability/src/cell/version_content.rs': {'bytes': 25864, 'sha256': '34a0af3447bf09a13f61e734127c266addaf1a621993371521bc4a52c4fa04bd'}, 'trillionnium/crates/trnm-data-availability/src/cell/version_content/tests.rs': {'bytes': 19936, 'sha256': '6f2281961c547492675151c5dc647ce4563eb5f9d83a8a1a7760785b6ffa2556'}, 'trillionnium/crates/trnm-data-availability/src/cell/bep52_storage.rs': {'bytes': 28773, 'sha256': 'ffd31479d2938ca4d339dd888ece0bd1b695b45822e5620476d1ba33b7ee42e9'}, 'trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer.rs': {'bytes': 30009, 'sha256': 'af755c1707dfc79db87e37a81f0c736fde19352e3338a697bfb55f90e6e02ff0'}, 'trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/tests/strong_content.rs': {'bytes': 28837, 'sha256': 'e358cef808de30f93bd32e6bf787076b33739c63dd2aeccc1baef72a641405e2'}, 'trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/tests.rs': {'bytes': 22172, 'sha256': '71d99e86f9c1cdc4e5065c1696baa6a6d074f9f0c55ce8ed687c08cf02523e57'}}
PATCHES = [
    ('phase4b', '/home/qian-qi/chain-complete-v3-phase4b-increment-f3e4ac-20261209-a04f.patch',
     'f3e4ac78754f363793d845106d9d56eb3231f970b80a79ed173935bdc21c6dad'),
    ('sealed-late', '/home/qian-qi/chain-complete-v3-sealed-late-d062cce-20261209-a04f.patch',
     'd062cce24c33a5de9659247837d8873a82ddaf77769f81f2d682b87fec754773'),
]


def run(name, args):
    start = time.monotonic_ns()
    result = subprocess.run(args, cwd=ROOT, env=ENV, capture_output=True, timeout=120)
    (DEST / (name + '.stdout')).write_bytes(result.stdout)
    (DEST / (name + '.stderr')).write_bytes(result.stderr)
    receipt = {'argv': args, 'returncode': result.returncode, 'elapsed_ns': time.monotonic_ns() - start,
               'stdout_sha256': hashlib.sha256(result.stdout).hexdigest(), 'stderr_sha256': hashlib.sha256(result.stderr).hexdigest()}
    (DEST / (name + '.receipt.json')).write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({'step': name, **receipt}), flush=True)
    assert result.returncode == 0
    return result.stdout


def snapshot():
    changed = set(subprocess.check_output(['/usr/bin/git', 'diff', '--name-only', 'HEAD'], cwd=ROOT, text=True).splitlines())
    assert changed == set(EXPECTED)
    result = {}
    for path in sorted(EXPECTED):
        raw = (ROOT / path).read_bytes()
        result[path] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    return result


try:
    original = json.loads((OUT / '12-formatted.source.json').read_text())['changed_files']
    before_files = set(subprocess.check_output(['/usr/bin/git', 'diff', '--name-only', 'HEAD'], cwd=ROOT, text=True).splitlines())
    assert before_files == set(original)
    for path, meta in original.items():
        raw = (ROOT / path).read_bytes()
        assert len(raw) == meta['bytes'] and hashlib.sha256(raw).hexdigest() == meta['sha256']
    assert subprocess.check_output(['/usr/bin/git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == 'bf8121942397043195a1f82e295786f668668b0b'
    run('00-preflight', ['bash', 'scripts/project-preflight.sh'])
    for label, name, digest in PATCHES:
        path = pathlib.Path(name)
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
        run(label + '-check', ['/usr/bin/git', 'apply', '--check', name])
        run(label + '-apply', ['/usr/bin/git', 'apply', name])
    before = snapshot()
    assert before == EXPECTED
    (DEST / 'before.source.json').write_text(json.dumps(before, indent=2) + '\n')
    run('01-native-format-only', ['/home/qian-qi/.cargo/bin/cargo', '+1.95.0', 'fmt', '--manifest-path', 'trillionnium/Cargo.toml', '--all'])
    after = snapshot()
    (DEST / 'after.source.json').write_text(json.dumps(after, indent=2) + '\n')
    changed_by_format = [path for path in sorted(EXPECTED) if before[path] != after[path]]
    for path in changed_by_format:
        target = DEST / 'formatted-source' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / path).read_bytes())
    patch = run('02-combined-source-patch', ['/usr/bin/git', '--no-pager', 'diff', '--binary', 'HEAD'])
    (DEST / 'combined-source.patch').write_bytes(patch)
    result = {'result': 'FORMAT_ONLY_COMPLETE', 'tests_executed': False, 'changed_by_format': changed_by_format,
              'source_files': len(after), 'combined_patch_sha256': hashlib.sha256(patch).hexdigest(),
              'matched_root_preformat_identity': True}
    (DEST / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result), flush=True)
finally:
    archive = OUT.parent / 'chain-complete-v3-combined-format-20261209-a04f.tar.gz'
    with tarfile.open(archive, 'w:gz') as output:
        for source in sorted(DEST.rglob('*')):
            if source.is_file(): output.add(source, arcname=str(source.relative_to(DEST)), recursive=False)
    print(json.dumps({'archive': str(archive), 'bytes': archive.stat().st_size,
                      'sha256': hashlib.sha256(archive.read_bytes()).hexdigest()}), flush=True)
