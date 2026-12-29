#!/usr/bin/env python3
"""Run two original just/nextest targets in the unedited Hepta workspace."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from native_pair import (BASE, COMBINED, DELTA, DONOR, H, HEPTA, HOST, PREV, RUSTC, SELECTION,
                         TREE, VERSION, fetch, git, readback, require, root_id, selected, stage,
                         table_id, toml, tree)

ART = 'codex-hepta-learning-artifacts'
TYPES = 'codex-hepta-types'
TARGETS = {ART: 205, TYPES: 90}
ART_NAMES = 'ed09049303e644cde342574e3fd548d4c5be8a6f79272e119bdb9b23d34c2c33'
SUBSET = '0079e305d8b50d4d2acf4c2f752baf1958dfff4ba2bbc0cb5d885fcdb93c7d7e'
FULL = '3187b79ff2f0090ee921d9d14a79d49b58a2169f9fac848cc807996753b49168'


def checked_tree(repo):
    fetch(repo, HEPTA, [H, BASE, DONOR, PREV])
    trees = {}
    for key in [H, BASE, DONOR, PREV]:
        trees[key] = tree(repo, key)
        require(root_id(trees[key]) == git(repo, 'rev-parse', key+'^{tree}').decode().strip()
                == TREE[key], 'exact tree')
    base, donor, current = (trees[k] for k in (BASE, DONOR, H))
    delta = {p: v for p, v in donor.items() if base.get(p) != v}
    require(not base.keys() - donor.keys() and len(delta) == 20 and table_id(delta) == DELTA, 'overlay')
    require(all(base.get(p) == current.get(p) for p in delta), 'overlay preimages')
    combined = current | delta
    require(root_id(combined) == COMBINED, 'combined tree')
    require(table_id({p: v for p, v in combined.items() if p.startswith('codex-rs/')}) == FULL, 'workspace')
    subset = {p: v for p, v in combined.items() if selected(HEPTA, p)}
    require((len(subset), table_id(subset)) == SELECTION[HEPTA], '180 file subset')
    return combined


def stageplan(paths, cache, declared):
    req = {'justfile', 'scripts/run-nextest.py', 'scripts/just-shell.py',
           'codex-rs/.config/nextest.toml', 'codex-rs/rust-toolchain.toml'}
    req |= {p for p in paths if selected(HEPTA, p)}
    req |= declared
    for manifest in declared:
        data = toml(cache/manifest)
        if 'package' not in data:
            continue
        base = str(Path(manifest).parent)+'/'
        for ty in ('lib', 'bin', 'example', 'test', 'bench'):
            entries = [data[ty]] if ty == 'lib' and 'lib' in data else data.get(ty, [])
            for ent in entries:
                if 'path' in ent:
                    req.add(os.path.normpath(base+ent['path']))
        for key in ['build', 'readme', 'license-file']:
            value = data['package'].get(key)
            if isinstance(value, str):
                path = os.path.normpath(base+value)
                if path in paths:
                    req.add(path)
        pat = re.compile(r'(?:build\.rs|src/(?:lib|main)\.rs|(?:src/bin|tests|examples|benches)/[^/]+(?:/main)?\.rs)')
        req.update(p for p in paths if p.startswith(base) and pat.fullmatch(p[len(base):]))
    return req


def prepare(out, repo):
    full = checked_tree(repo)
    src = out/'src'
    root = src/HEPTA
    declared = {p for p in full if p.startswith('codex-rs/') and p.endswith('/Cargo.toml')}
    require(len(declared) == 220, 'workspace manifests')
    stage(repo, src, HEPTA, {p: full[p] for p in sorted(declared)})
    req = stageplan(full, root, declared)
    files = {p: full[p] for p in sorted(req)}
    require(len(files) == 1266 and table_id(files) == SUBSET, 'sparse workspace')
    stage(repo, src, HEPTA, {p: full[p] for p in sorted(req-declared)})
    (out/'paths.json').write_text(json.dumps(files, sort_keys=True, indent=1)+'\n')
    return files


def closure(lock, name):
    todo = [next(i for i, v in enumerate(lock) if v['name'] == name)]
    seen = set()
    while todo:
        i = todo.pop()
        if i in seen:
            continue
        seen.add(i)
        for raw in lock[i].get('dependencies', []):
            bits = raw.split()
            matches = [j for j, p in enumerate(lock) if p['name'] == bits[0] and
                       (len(bits) == 1 or p['version'] == bits[1]) and
                       (len(bits) < 3 or p.get('source') == bits[2][1:-1])]
            require(len(matches) == 1, 'locked edge '+raw)
            todo.extend(matches)
    return dict(upper_bound_records=len(seen), local=sorted(lock[i]['name'] for i in seen if 'source' not in lock[i]),
                registry=sum(lock[i].get('source', '').startswith('registry+') for i in seen),
                git=sum(lock[i].get('source', '').startswith('git+') for i in seen))


def type_names(folder):
    # Pinned source layout. All current tests reside in these modules.
    names = []
    for f in folder.rglob('*.rs'):
        text = f.read_text()
        if '#[test]' not in text:
            continue
        if f.name == 'cell_split_tests.rs':
            module = 'cell_split_tests'
        elif f.name == 'digest_stream_tests.rs':
            module = 'digest::stream_tests'
        elif f.name == 'tests.rs':
            module = f.parent.name+'::tests'
        else:
            module = f.stem.removesuffix('_tests')+'::tests'
        names += [module+'::'+m for m in re.findall(r'#\[test\]\s*fn (\w+)\(', text)]
    require(len(set(names)) == len(names) == TARGETS[TYPES], 'types roster')
    return sorted(names)


def inspect(root, report):
    ws = root/'codex-rs'
    cfg = toml(ws/'Cargo.toml')
    lock = toml(ws/'Cargo.lock')['package']
    members = cfg['workspace']['members']
    require(len(members) == 190 and all((ws/m/'Cargo.toml').is_file() for m in members), 'member manifests')
    require(toml(ws/'rust-toolchain.toml')['toolchain']['channel'] == VERSION, 'toolchain')
    patches = [v['path'] for v in cfg['patch']['crates-io'].values() if 'path' in v]
    require(all((ws/p/'Cargo.toml').is_file() for p in patches), 'path patches')
    source_counts = Counter(p.get('source', 'local').split('+')[0] for p in lock)
    require(source_counts == dict(local=214, registry=1305, git=6), 'workspace lock')
    require(not re.search(r'\b(?:rdeps|deps)\s*\(', (ws/'.config/nextest.toml').read_text()),
            'scoped metadata')
    art = '\n'.join(p.read_text() for p in (ws/'hepta-learning-artifacts/src').rglob('*.rs'))
    require(art.count('#[test]') == 207 and art.count('#[ignore') == 2, 'worker roster')
    report['workspace'] = dict(members=len(members), path_patches=len(patches),
                               lock_records=len(lock), source_counts=dict(source_counts),
                               git_repositories=sorted({p['source'].split('?')[0] for p in lock if p.get('source','').startswith('git+')}),
                               lock_sha256=sha256((ws/'Cargo.lock').read_bytes()).hexdigest(),
                               conservative_lock_closures={p: closure(lock, p) for p in TARGETS})
    report['expected_roster_digests'] = {ART: ART_NAMES, TYPES: table_id(type_names(ws/'hepta-types/src'))}
    report['static_declarations'] = {ART: 207, TYPES: 90}
    report['ignored_worker_entries'] = {ART: 2, TYPES: 0}


def source_only(out, report):
    with TemporaryDirectory(dir=out) as temp:
        files = prepare(out, Path(temp)/'h.git')
    root = out/'src'/HEPTA
    report['paths'] = len(files)
    report['staged_bytes'] = sum((root/p).stat().st_size for p in files)
    report['input_sha256'] = readback(root, files)
    inspect(root, report)
    return root, files


def check_junit(data, stderr, package, expected):
    root = ET.fromstring(data)
    total = TARGETS[package]
    require(root.tag == 'testsuites' and root.get('tests') == str(total), 'suite count')
    require(all(root.get(k) == '0' for k in ('skipped', 'failures', 'errors')), 'JUnit failures')
    tests = list(root.iter('testcase'))
    require(len(tests) == total and all(t.get('classname') == package for t in tests), 'suite identity')
    require(not any(t.tag in ('failure', 'error', 'skipped', 'flakyFailure', 'rerunFailure', 'rerunError')
                    for t in root.iter()), 'nonpassing test')
    names = sorted(t.get('name') for t in tests)
    require(len(set(names)) == total and table_id(names) == expected, 'exact names')
    run_id = root.get('uuid', '')
    require(run_id and 'Nextest run ID '+run_id+' with nextest profile: local' in stderr, 'run identity')
    lines = sorted(re.findall(r'(?m)^\s*PASS\s+\[[^\]]+\]\s+\(\s*\d+/\d+\)\s+'+
                              re.escape(package)+r'\s+(\S+)\s*$', stderr))
    require(names == lines, 'PASS lines')
    require(f'{total} tests run: {total} passed' in stderr, 'summary')
    if package == ART:
        require('205 tests run: 205 passed, 2 skipped' in stderr, 'two ignored workers')
    return dict(passed=total, run_id=run_id, junit_sha256=sha256(data).hexdigest())


def run_native(root, out, report, offline):
    ws = root/'codex-rs'
    env = dict(os.environ)
    for key in ('RUSTC_WRAPPER', 'RUSTC_WORKSPACE_WRAPPER', 'RUSTFLAGS', 'CARGO_ENCODED_RUSTFLAGS',
                'CARGO_BUILD_TARGET', 'CARGO_BUILD_RUSTC', 'CARGO_BUILD_RUSTC_WRAPPER',
                'NEXTEST_PROFILE', 'NEXTEST_USER_CONFIG_FILE', 'HEPTA_NEXTTEST_FULL_METADATA',
                'CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_RUNNER'):
        env.pop(key, None)
    env.update(RUSTUP_TOOLCHAIN=VERSION, RUSTUP_AUTO_INSTALL='0', CARGO_TERM_COLOR='never',
               CARGO_TARGET_DIR=str(out/'build'), CARGO_BUILD_JOBS='1', CARGO_INCREMENTAL='0',
               CARGO_NET_OFFLINE='true' if offline else 'false', NO_COLOR='1', PYTHONDONTWRITEBYTECODE='1')
    rust, cargo, just = map(shutil.which, ('rustc', 'cargo', 'just'))
    require(rust and cargo, 'rustc/cargo 1.96.0 required')
    env['RUSTC'] = rust

    def run(label, cwd, *argv):
        proc = subprocess.run(argv, env=env, cwd=cwd, capture_output=True)
        for suffix, data in (('stdout', proc.stdout), ('stderr', proc.stderr)):
            (out/'logs'/(label+'.'+suffix)).write_bytes(data)
        report['commands'].append(dict(label=label, command=[Path(argv[0]).name, *argv[1:]],
                                       exit_code=proc.returncode))
        require(proc.returncode == 0, label + ' failed, see logs')
        return proc.stdout.decode(), proc.stderr.decode()

    def info(text):
        return dict(line.split(': ', 1) for line in text.splitlines() if ': ' in line)
    report['phase'] = 'toolchain'
    rust_info = info(run('rustc', root, rust, '-Vv')[0])
    cargo_info = info(run('cargo', root, cargo, '-Vv')[0])
    report['versions'] = dict(rustc=rust_info, cargo=cargo_info)
    require(rust_info.get('release') == cargo_info.get('release') == VERSION and
            rust_info.get('commit-hash') == RUSTC and rust_info.get('host') == cargo_info.get('host') == HOST,
            'Rust 1.96.0 '+RUSTC+' and Cargo 1.96.0 on '+HOST+' required')
    require(just, 'just required')
    report['versions']['just'] = run('just', root, just, '--version')[0].strip()
    nxt = run('nextest', ws, cargo, 'nextest', '--version')[0].strip()
    report['versions']['nextest'] = nxt
    require(re.search(r'\b0\.9\.154(?=\s|$)', nxt), 'expected cargo-nextest 0.9.154')
    report['phase'] = 'metadata'
    raw = run('metadata', ws, cargo, 'metadata', '--no-deps', '--locked', '--offline', '--format-version=1')[0]
    meta = json.loads(raw)
    by_name = {p['name']: p for p in meta['packages'] if p['id'] in meta['workspace_members']}
    require(set(TARGETS) <= by_name.keys(), 'workspace membership')
    for package in TARGETS:
        require(Path(by_name[package]['manifest_path']).resolve() == ws/package.removeprefix('codex-')/'Cargo.toml',
                'manifest identity '+package)
    report['resolved_workspace_members'] = len(meta['workspace_members'])
    report['phase'] = 'scoped_build'
    run('build', ws, cargo, 'test', '--no-run', '--locked', '-p', ART, '-p', TYPES)
    env['CARGO_NET_OFFLINE'] = 'true'
    reports = [d/'nextest/local/junit.xml' for d in (out/'build', ws/'target')]
    failures = []
    for package in TARGETS:
        report['phase'] = package
        try:
            require(not any(p.exists() for p in reports), 'unexpected earlier JUnit')
            stdout, stderr = run(package, root, just, 'test', '-p', package,
                                 '--locked', '--offline', '--test-threads', '1')
            found = [p for p in reports if p.is_file()]
            require(len(found) == 1, 'missing or multiple fresh JUnit reports')
            path = out/'logs'/(package+'.xml')
            found[0].rename(path)
            report['actual'][package] = check_junit(path.read_bytes(), stderr+'\n'+stdout, package,
                                                    report['expected_roster_digests'][package])
        except (ValueError, ET.ParseError) as error:
            failures.append(package+' '+str(error))
    require(not failures, ' | '.join(failures))
    require({p: d['passed'] for p, d in report['actual'].items()} == TARGETS, 'both rosters')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--work-dir', type=Path, required=True, help='must be a new directory')
    cli.add_argument('--prepare-only', action='store_true', help='stop after static source verification')
    cli.add_argument('--offline', action='store_true', help='use prewarmed Cargo cache; source Git needs network')
    args = cli.parse_args()
    out = args.work_dir.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out/'logs').mkdir()
    report = dict(status='FAILED', phase='source', actual={}, native_verified=False,
                  commands=[], hepta=H, donor=DONOR, base=BASE, overlay_tree=COMBINED, expected=TARGETS)
    try:
        root, files = source_only(out, report)
        if args.prepare_only:
            report['status'] = 'PREPARED_ONLY'
        else:
            try:
                run_native(root, out, report, args.offline)
            finally:
                # Nextest may place its own output under codex-rs/target/.
                tracked = {p: v for p, v in files.items()}
                for path, (mode, oid) in tracked.items():
                    loc = root/path
                    require(loc.is_file() and not loc.is_symlink(), path)
                report['after_sha256'] = table_id({p: sha256((root/p).read_bytes()).hexdigest() for p in tracked})
                require(report['input_sha256'] == report['after_sha256'], 'source changed')
            report.update(status='PASS_205_AND_90', phase='finished', native_verified=True)
    except Exception as exc:
        report['error'] = str(exc)
    (out/'report.json').write_text(json.dumps(report, sort_keys=True, indent=2)+'\n')
    print(json.dumps({k: report[k] for k in ('status','phase','actual','native_verified','error') if k in report}))
    return int(report['status'] == 'FAILED')


if __name__ == '__main__':
    sys.exit(main())
