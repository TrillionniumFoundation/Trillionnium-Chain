#!/usr/bin/env python3
"""Pinned dual-source Rust bridge runner for Python 3.11+ and Linux x86_64."""
import argparse
import os
import re
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1, sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib

C = 'b5a8c4b0008c5edbda7e9388089b24716eccae2d'
H = '6bb85878eed3cacb0e1f11a18efcae0d610e734e'
PREV = '0a8af105479017d1a04a56afc265e0bec62aa5c8'
BASE = 'a09f6a410113eea200c5d4651d1c61d8dc7e0fea'
DONOR = 'ed09c45b3ad5c20c489be452b21d6a8b6a81eab0'
CHAIN = 'Trillionnium-Chain'
HEPTA = 'hepta-private-ci'
BRIDGES = ('integrations/hepta-selected-cell-source-v1/',
           'integrations/hepta-selected-cell-current-source-v1/')
DER = 'trillionnium/crates/trnm-protocol/tests/fixtures/pq_transfer/public.der'
TREE = {
    C: 'f4f4d12b13faa9698953b95c698399f69a49e226',
    H: '41a5933a3342967cae40a228050bcd729db1da0b',
    PREV: '772877d191e26b275ac6db1ebbc80b1f89c4a0de',
    BASE: 'fd057bde6e18e0f4f7029708367744ac927b849a',
    DONOR: 'f2f69142797a2e05cbed42223359d343ad903fc3',
}
COMBINED = '0fa51121aed6ef74cca97cca1eaf6e7925b52bb7'
DELTA = '76f8cb29e1fc36ca26ed1099b9062b43dd2eb7731e15a3f0dfa34010d72bad03'
SELECTION = {
    CHAIN: (473, '092098e61e75d7a4a91a69e4a01616a9e7e249a4bd827cfc85c275c2957006d1'),
    HEPTA: (180, 'e4df0c1237d6d32505830909b848f30c4844353b900c4780d4725102c438dd36'),
}
RUSTC = 'ac68faa20c58cbccd01ee7208bf3b6e93a7d7f96'
HOST = 'x86_64-unknown-linux-gnu'
VERSION = '1.96.0'
TARGETS = {'source_root_current': 22, 'current_source': 1, 'durable_revocation': 1}
PROFILE = BRIDGES[1] + 'Cargo.toml'



def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def git(repo, *args, stdin=None):
    return subprocess.check_output(['git', '-C', str(repo), *args], input=stdin)


def fetch(repo, name, refs):
    repo.mkdir()
    git(repo, 'init', '-q', '--bare')
    git(repo, 'remote', 'add', 'origin', 'https://github.com/TrillionniumFoundation/' + name + '.git')
    git(repo, 'config', 'remote.origin.promisor', 'true')
    git(repo, 'config', 'remote.origin.partialclonefilter', 'blob:none')
    git(repo, 'fetch', '--depth=1', '--no-write-fetch-head', '--filter=blob:none',
        '--quiet', '--no-tags', 'origin', *refs)


def tree(repo, ref):
    raw = git(repo, 'ls-tree', '-r', '-z', ref)
    return {row.split(b'\t', 1)[1].decode(): (row.split()[0].decode(), row.split()[2].decode())
            for row in raw.split(b'\0') if row}


def object_id(kind, data):
    return sha1(f'{kind} {len(data)}\0'.encode() + data).hexdigest()


def root_id(paths):
    root = {}
    for path, item in paths.items():
        obj = root
        *parents, name = path.split('/')
        for key in parents:
            obj = obj.setdefault(key, {})
        obj[name] = item

    def visit(folder):
        entries = []
        for name, item in folder.items():
            mode, oid = ('40000', visit(item)) if isinstance(item, dict) else item
            label = name.encode()
            entries.append((label + (b'/' if mode == '40000' else b''),
                            mode.encode() + b' ' + label + b'\0' + bytes.fromhex(oid)))
        return object_id('tree', b''.join(data for _, data in sorted(entries)))

    return visit(root)


def selected(name, path):
    if name == HEPTA:
        return path.startswith(('codex-rs/hepta-learning-artifacts/', 'codex-rs/hepta-types/',
                                'codex-rs/third_party/getrandom-0.2.17/', 'codex-rs/.cargo/')) or path in (
            'codex-rs/Cargo.toml', 'codex-rs/Cargo.lock')
    return path.startswith(BRIDGES + ('trillionnium/crates/trnm-data-availability/',
                                      'trillionnium/crates/trnm-crypto-primitives/',
                                      'trillionnium/crates/trnm-protocol/', 'trillionnium/.cargo/')) or path in (
        'trillionnium/Cargo.toml', 'trillionnium/Cargo.lock', 'config/pon/work-profile-v1.json')


def stage(repo, root, name, files):
    plain = {p: item for p, item in files.items() if p != DER}
    keys = sorted({oid for _, oid in plain.values()})
    for start in range(0, len(keys), 175):
        git(repo, '-c', 'fetch.negotiationAlgorithm=noop', 'fetch', 'origin', '--quiet',
            '--no-tags', '--no-write-fetch-head', '--recurse-submodules=no', '--no-filter',
            '--stdin', stdin=('\n'.join(keys[start:start+175]) + '\n').encode())
    data = git(repo, 'cat-file', '--batch', stdin=''.join(oid + '\n' for _, oid in plain.values()).encode())
    pos = 0
    for p, (mode, oid) in plain.items():
        line = data.index(b'\n', pos)
        head, kind, length = data[pos:line].decode().split()
        body = data[line+1:line+1+int(length)]
        pos = line + 2 + int(length)
        require(mode in ('100644', '100755') and head == oid and kind == 'blob'
                and object_id('blob', body) == oid and b'\0' not in body, p)
        path = root / name / p
        require(path.resolve().is_relative_to(root / name), 'path')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        require(object_id('blob', path.read_bytes()) == oid, 'readback')
    return len(plain)


def toml(path):
    return tomllib.loads(path.read_text())


def table_id(values):
    return sha256(json.dumps(values, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def prepare(root, temp, record):
    cr, hr = temp/'chain.git', temp/'hepta.git'
    with ThreadPoolExecutor(2) as pool:
        jobs = [pool.submit(fetch, cr, CHAIN, [C]), pool.submit(fetch, hr, HEPTA, [H, PREV, BASE, DONOR])]
        for job in jobs:
            job.result()
    trees = {}
    for ref, expected in TREE.items():
        repo = cr if ref == C else hr
        entries = tree(repo, ref)
        require(root_id(entries) == git(repo, 'rev-parse', ref + '^{tree}').decode().strip()
                == expected, 'tree ' + ref)
        trees[ref] = entries
    record['verified_trees'] = TREE
    base, donor, main = trees[BASE], trees[DONOR], trees[H]
    delta = {p: v for p, v in donor.items() if base.get(p) != v}
    require(not base.keys() - donor.keys() and len(delta) == 20 and table_id(delta) == DELTA, 'donor delta')
    require(all(base.get(p) == main.get(p) for p in delta), 'donor preimage')
    combined = main | delta
    require(root_id(combined) == COMBINED, 'overlay tree')
    record.update(overlay_tree=COMBINED, overlay_paths=delta, synthetic_tree=True,
                  references=dict(chain=C, hepta=H, previous_hepta=PREV, base=BASE, donor=DONOR))
    changes = sorted(p for p in main.keys() | trees[PREV].keys() if main.get(p) != trees[PREV].get(p))
    require(len(changes) == 15 and all(p not in trees[PREV] and p in main and
                                      p.startswith('experiments/multimodal_output_portfolio/dirichlet_joint_20261228/')
                                      and not selected(HEPTA, p) and p not in delta for p in changes), 'main delta')
    record['hepta_main_change_count'] = len(changes)
    sources = {}
    for name, files in ((CHAIN, trees[C]), (HEPTA, combined)):
        subset = {p: v for p, v in files.items() if selected(name, p)}
        require((len(subset), table_id(subset)) == SELECTION[name], 'bridge subset ' + name)
        sources[name] = subset
    require(all(path in sources[HEPTA] for path in delta), 'unmaterialized donor')
    with ThreadPoolExecutor(2) as pool:
        counts = [pool.submit(stage, r, root, name, sources[name]) for r, name in ((cr, CHAIN), (hr, HEPTA))]
        record['files_written'] = sum(job.result() for job in counts)
    require(record['files_written'] == 652, 'materialization count')
    record['source_subsets'] = SELECTION
    record['unbuilt_test_fixture_tree_only'] = {DER: sources[CHAIN][DER][1]}
    return {name+'/'+path: item for name, rows in sources.items() for path, item in rows.items() if path != DER}


def readback(root, entries):
    files = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    require(files == entries.keys(), 'staged inventory changed')
    actual = {}
    for path, (mode, oid) in entries.items():
        p = root/path
        require(p.is_file() and not p.is_symlink() and mode == '100644', 'file type ' + path)
        data = p.read_bytes()
        require(object_id('blob', data) == oid, 'readback ' + path)
        actual[path] = sha256(data).hexdigest()
    return table_id(actual)


def inspect(root, report):
    profile = root/CHAIN/PROFILE
    bridge = profile.parent
    doc = toml(profile)
    tool = toml(bridge/'rust-toolchain.toml')['toolchain']
    require(tool['channel'] == VERSION and doc['package']['rust-version'] == '1.96', 'Rust version declaration')
    lock = toml(bridge/'Cargo.lock')['package']
    require(len(lock) == 142 and sum('source' not in p for p in lock) == 7, 'locked graph')
    require((bridge/doc['lib']['path']).is_file(), 'lib')
    profile_bytes = (root/CHAIN/'config/pon/work-profile-v1.json').read_bytes()
    require(object_id('blob', profile_bytes) == '54e43139d3691b62f76f9e8976e1d2a974e8524b', 'embedded profile')
    local = {}
    stack = [bridge]
    while stack:
        path = stack.pop().resolve()
        pkg = toml(path/'Cargo.toml')
        name = pkg['package']['name']
        version = pkg['package']['version']
        if version == {'workspace': True}:
            version = toml(path.parent/'Cargo.toml')['workspace']['package']['version']
        key = (name, version)
        if key in local:
            require(local[key] == path, 'duplicate path package')
            continue
        local[key] = path
        require((path/pkg.get('lib', {}).get('path', 'src/lib.rs')).is_file(), 'library ' + name)
        for group in [pkg.get('dependencies', {}), pkg.get('patch', {}).get('crates-io', {})]:
            for value in group.values():
                if isinstance(value, dict) and 'path' in value:
                    stack.append(path/value['path'])
    require(set(local) == {(p['name'], p['version']) for p in lock if 'source' not in p}, 'local lock closure')
    report['local_packages'] = {k[0]: str(path.relative_to(root)) for k, path in local.items()}
    report['lock_records'] = len(lock)
    report['lock_sha256'] = sha256((bridge/'Cargo.lock').read_bytes()).hexdigest()
    report['profile_sha256'] = sha256(profile.read_bytes()).hexdigest()
    pattern = r'(?m)^#\[test\]\s*(?:#\[cfg\(target_os = "linux"\)\]\s*)?fn (\w+)\('
    roster = {}
    for test in doc['test']:
        path = bridge/test['path']
        text = path.read_text()
        expected = re.findall(pattern, text)
        for module in ('common', 'progress'):
            if 'mod '+module+';' in text:
                expected.extend(module+'::'+k for k in re.findall(pattern, (path.parent/module/'mod.rs').read_text()))
        roster[test['name']] = sorted(expected)
    require({k: len(set(v)) for k, v in roster.items()} == TARGETS, 'source test roster')
    report['expected_test_names'] = roster
    return lock, local, roster


def parse_tests(text, names):
    rows = re.findall(r'^test ([A-Za-z0-9_:]+) \.\.\. ok$', text, re.M)
    totals = re.findall(r'^test result: ok\. (\d+) passed; 0 failed; 0 ignored; '
                        r'0 measured; 0 filtered out; finished in [^\n]+$', text, re.M)
    require(totals == [str(len(names))] and sorted(rows) == names, 'libtest names or totals')
    return len(rows)


def execute(root, out, report, args, lock, local, roster):
    env = dict(os.environ)
    for key in ('RUSTC_WRAPPER', 'RUSTC_WORKSPACE_WRAPPER', 'RUSTFLAGS', 'CARGO_ENCODED_RUSTFLAGS',
                'CARGO_BUILD_TARGET', 'CARGO_BUILD_RUSTC', 'CARGO_BUILD_RUSTC_WRAPPER',
                'CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_RUNNER'):
        env.pop(key, None)
    env.update(RUSTUP_TOOLCHAIN=VERSION, RUSTUP_AUTO_INSTALL='0', CARGO_TERM_COLOR='never',
               CARGO_TARGET_DIR=str(out/'target'), CARGO_INCREMENTAL='0')
    rust = shutil.which('rustc')
    cargo = shutil.which('cargo')
    require(rust and cargo, 'Rust 1.96.0 and Cargo 1.96.0 must be installed')
    env['RUSTC'] = rust
    cmdlog = report['commands']
    def run(label, *argv):
        cmd = list(argv)
        start = time.monotonic()
        result = subprocess.run(cmd, cwd=root/CHAIN, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        std = result.stdout
        for suffix, data in (('stdout', std), ('stderr', result.stderr)):
            (out/'logs'/(label+'.'+suffix)).write_bytes(data)
        cmdlog.append(dict(label=label, command=[Path(cmd[0]).name, *cmd[1:]], exit_code=result.returncode,
                           seconds=round(time.monotonic()-start, 3), output_sha256=sha256(std).hexdigest()))
        require(result.returncode == 0, label + ' command failed. See logs.')
        return std.decode()
    def identity(text):
        return dict(line.split(': ', 1) for line in text.splitlines() if ': ' in line)
    rust_info = identity(run('rustc', rust, '-Vv'))
    cargo_info = identity(run('cargo', cargo, '-Vv'))
    report['versions'] = {'rustc': rust_info, 'cargo': cargo_info}
    require(rust_info.get('release') == cargo_info.get('release') == VERSION and
            rust_info.get('commit-hash') == RUSTC and rust_info.get('host') == cargo_info.get('host') == HOST,
            'expected Rust '+VERSION+' '+RUSTC+' and Cargo '+VERSION+' on '+HOST)
    report['phase'] = 'locked_metadata'
    common = ['--locked', '--manifest-path', PROFILE]
    offline = ['--offline'] if args.offline else []
    run('fetch', cargo, 'fetch', *common, '--target', HOST, *offline)
    meta = json.loads(run('metadata', cargo, 'metadata', *common, '--filter-platform', HOST,
                          '--format-version', '1', '--offline'))
    known = {(p['name'], p['version'], p.get('source')) for p in lock}
    actual = {}
    resolved = {n['id'] for n in meta['resolve']['nodes']}
    for pkg in meta['packages']:
        if pkg['id'] not in resolved:
            continue
        name, ver, source = pkg['name'], pkg['version'], pkg['source']
        require((name, ver, source) in known, 'metadata mismatch ' + name)
        if source is None:
            actual[(name, ver)] = Path(pkg['manifest_path']).resolve().parent
    require(actual == local, 'resolved paths differ from pinned local packages')
    report['resolved_packages'] = len(resolved)
    report['resolved_path_packages'] = len(actual)
    failures = []
    for target in TARGETS:
        report['phase'] = 'test_'+target
        try:
            text = run(target, cargo, 'test', *common, '--offline', '--test', target,
                       '--', '--test-threads=1', '--format=pretty', '--color=never')
            report['observed_passes'][target] = parse_tests(text, roster[target])
        except ValueError as exc:
            failures.append(target + ' ' + str(exc))
    require(not failures, ' | '.join(failures))
    require(report['observed_passes'] == TARGETS, '24 native passes required')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work-dir', type=Path, required=True, help='new output path, must not exist')
    parser.add_argument('--prepare-only', action='store_true', help='source checks only, no native claim')
    parser.add_argument('--offline', action='store_true', help='Cargo cache only. Git still needs network.')
    args = parser.parse_args()
    out = args.work_dir.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out/'logs').mkdir()
    root = out/'src'
    root.mkdir()
    report = dict(status='FAILED', phase='source', native_verified=False, observed_passes={},
                  commands=[], required_passes=TARGETS, prepare_only=args.prepare_only)
    try:
        with tempfile.TemporaryDirectory(dir=out) as temp:
            entries = prepare(root, Path(temp), report)
        report['phase'] = 'preflight'
        report['before_sha256'] = readback(root, entries)
        lock, local, roster = inspect(root, report)
        if args.prepare_only:
            report['status'] = 'PREPARED_ONLY'
        else:
            report['phase'] = 'toolchain'
            try:
                execute(root, out, report, args, lock, local, roster)
            finally:
                report['after_sha256'] = readback(root, entries)
                require(report['after_sha256'] == report['before_sha256'], 'source changed')
            report.update(status='PASS_24', native_verified=True, phase='finished')
    except Exception as exc:
        report['error'] = str(exc)
    (out/'report.json').write_text(json.dumps(report, sort_keys=True, indent=2)+'\n')
    print(json.dumps({k: report[k] for k in ('status', 'phase', 'native_verified', 'observed_passes', 'error')
                      if k in report}, sort_keys=True))
    return int(report['status'] == 'FAILED')


if __name__ == '__main__':
    sys.exit(main())
