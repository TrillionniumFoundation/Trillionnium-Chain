"""Link one standalone control. Read existing Cargo test artifacts for the default native_node integration test."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def artifact(profile, label, ident):
    candidates = []
    for path in (profile / '.fingerprint').glob(f"*/lib-{label}"):
        if int.from_bytes(bytes.fromhex(path.read_text()), "little") != ident:
            continue
        rlib = profile / 'deps' / f"lib{label}-{path.parent.name.split('-')[-1]}.rlib"
        if rlib.is_file():
            candidates.append((rlib, json.loads(path.with_suffix('.json').read_text())))
    if len(candidates) != 1:
        raise RuntimeError(f"exactly one Cargo rlib required for {label}, found {len(candidates)}")
    return candidates[0]


def inputs(fixture):
    metadata = json.loads(fixture.read_text())
    if fixture.name != "test-integration-test-native_node.json" or metadata["features"] != '["default"]':
        raise RuntimeError("expected the original default-feature native_node build")
    profile = fixture.parent.parent.parent
    deps = {name: ident for _, name, _, ident in metadata['deps']}
    result = {'trnm_pon_node': artifact(profile, 'trnm_pon_node', deps['trnm_pon_node'])}
    node = result['trnm_pon_node'][1]
    if node["features"] != '["default"]':
        raise RuntimeError("expected the original default-feature Node library")
    for _, name, _, ident in node['deps']:
        if name in ('serde_json', 'tempfile', 'rusqlite', 'zeroize', 'hex'):
            result[name] = artifact(profile, name, ident)
    if len(result) != 6:
        raise RuntimeError("incomplete artifacts")
    return profile / 'deps', {name: lib for name, (lib, _) in result.items()}


def link(fixture, exe, sql_only=False):
    if exe.exists():
        raise FileExistsError(exe)
    deps, libs = inputs(fixture)
    flags = ['--edition', '2021', '-C', 'opt-level=0', '-C', 'debuginfo=0',
             '-C', 'codegen-units=1', '-C', 'strip=symbols']
    paths = ['-L', f'dependency={deps}']
    targets = ('trnm_pon_node', 'serde_json', 'tempfile', 'rusqlite', 'zeroize', 'hex')
    if sql_only:
        targets = ('rusqlite',)
    for name in targets:
        path = libs[name]
        paths.extend(['--extern', f'{name}={path}'])
    src = Path(__file__).resolve().with_name('count_prefix.rs' if sql_only else 'paced.rs')
    subprocess.run(['rustc', *flags, *paths, os.path.relpath(src), '-o', exe], check=True)
    print(json.dumps({
        'rustc': subprocess.check_output(['rustc', '--version'], text=True).strip(),
        'rustc_flags': flags,
        'native_node_cargo_fingerprint_sha256': sha(fixture),
        'library_sha256': {p.name: sha(p) for p in (libs[k] for k in targets)},
        'source_sha256': sha(src), 'binary_sha256': sha(exe)
    }, indent=2))


if __name__ == '__main__':
    if len(sys.argv) not in (3, 4) or (len(sys.argv) == 4 and sys.argv[3] != '--sql'):
        raise SystemExit("link.py NATIVE_NODE_CARGO_FINGERPRINT_JSON NEW_LOCAL_EXECUTABLE [--sql]")
    link(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve(), len(sys.argv) == 4)
