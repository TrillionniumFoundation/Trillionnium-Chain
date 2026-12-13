#!/usr/bin/env python3
"""Reviewed prepare-only job: exact sources, installed Rust, offline lock, fmt.

No compiler/test invocation, network fallback, toolchain installation or GitHub
write is implemented. A later separately approved native job consumes its output.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import signal
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
import time
import tomllib
import traceback

PREFIX = Path('integrations/hepta-selected-cell-source-v1')
APPROVED_BASE = Path('/home/qian-qi/chain-hepta-source-v1-20261210-a04f')
TOOLCHAIN = '1.96.0'
SOURCE_CARGO_HOME = Path('/home/qian-qi/.cargo')
PROCESS_DEADLINE = time.monotonic() + 550
LOCAL_PACKAGES = {
    ('trnm-hepta-selected-cell-source-v1', '0.1.0'),
    ('trnm-data-availability', '0.1.0'), ('trnm-crypto-primitives', '0.1.0'),
    ('trnm-protocol', '0.1.0'), ('codex-hepta-learning-artifacts', '0.0.0'),
    ('codex-hepta-types', '0.0.0'), ('curve25519-dalek', '4.1.3'),
}

def digest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f'not an ordinary file: {path}')
    hasher = hashlib.sha256()
    with path.open('rb') as source:
        before = os.fstat(source.fileno())
        for chunk in iter(lambda: source.read(1 << 20), b''):
            hasher.update(chunk)
        after = os.fstat(source.fileno())
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
            after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
        raise ValueError(f'file changed during read: {path}')
    return dict(bytes=after.st_size, sha256=hasher.hexdigest())

def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n')

def input_inventory(root, manifest):
    return {path: digest(root / path) for path in manifest['entries']}

def run(root, label, argv, cwd, env, timeout=180):
    began = time.time()
    with (root / f'{label}.stdout').open('wb') as out, (root / f'{label}.stderr').open('wb') as err:
        remaining = PROCESS_DEADLINE - time.monotonic()
        if remaining <= 5:
            raise RuntimeError('original preparation wall deadline exhausted')
        actual_timeout = min(timeout, remaining - 5)
        process = subprocess.Popen(argv, cwd=cwd, env=env, stdout=out, stderr=err, start_new_session=True)
        try:
            code = process.wait(timeout=actual_timeout)
            receipt = dict(argv=argv, returncode=code, elapsed_seconds=time.time()-began,
                           timeout_seconds=actual_timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                pass
            # Kill the owned group even if its leader has exited: descendants
            # must not survive a per-command timeout until the outer job limit.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait(timeout=2)
            receipt = dict(argv=argv, returncode=None, timeout=True,
                           owned_process_group_terminated=True,
                           elapsed_seconds=time.time()-began, timeout_seconds=actual_timeout)
    save(root / f'{label}.receipt.json', receipt)
    if receipt['returncode'] != 0:
        raise RuntimeError(f'{label} failed; original stderr/receipt retained')
    return (root / f'{label}.stdout').read_text(errors='replace')

def validate_lock(lock, allowed):
    accepted = {(r['name'], r['version'], r['source']):r['checksum'] for r in allowed['entries']}
    local = set()
    for row in lock['package']:
        if 'source' not in row:
            key = (row['name'], row['version'])
            if key not in LOCAL_PACKAGES:
                raise ValueError(f'unexpected local package: {key}')
            local.add(key)
        else:
            key = (row['name'], row['version'], row['source'])
            if accepted.get(key) != row.get('checksum'):
                raise ValueError(f'resolver selected an unreviewed version/checksum: {key}')
    if local != LOCAL_PACKAGES:
        raise ValueError(f'missing/extra real path packages: {local ^ LOCAL_PACKAGES}')

def validate_graph(metadata, checkout):
    local = {}
    for row in metadata['packages']:
        if row['source'] is None:
            local[row['name']] = Path(row['manifest_path']).resolve()
    expected = {
        'trnm-hepta-selected-cell-source-v1': checkout / PREFIX / 'Cargo.toml',
        'trnm-data-availability': checkout / 'trillionnium/crates/trnm-data-availability/Cargo.toml',
        'trnm-crypto-primitives': checkout / 'trillionnium/crates/trnm-crypto-primitives/Cargo.toml',
        'trnm-protocol': checkout / 'trillionnium/crates/trnm-protocol/Cargo.toml',
        'codex-hepta-learning-artifacts': checkout / PREFIX / '.source-deps/hepta-private-ci/codex-rs/hepta-learning-artifacts/Cargo.toml',
        'codex-hepta-types': checkout / PREFIX / '.source-deps/hepta-private-ci/codex-rs/hepta-types/Cargo.toml',
        'curve25519-dalek': checkout / PREFIX / '.source-deps/hepta-private-ci/codex-rs/third_party/curve25519-dalek-4.1.3/Cargo.toml',
    }
    if local != expected:
        raise ValueError('real dependency manifest paths differ from frozen graph plan')
    roots = [p for p in metadata['packages'] if p['id'] in metadata['workspace_members']]
    if len(roots) != 1 or roots[0]['name'] != 'trnm-hepta-selected-cell-source-v1':
        raise ValueError('unexpected default workspace expansion')
    ed = {p['version'] for p in metadata['packages'] if p['name'] == 'ed25519-dalek'}
    curve = {p['version'] for p in metadata['packages'] if p['name'] == 'curve25519-dalek'}
    if '2.2.0' not in ed or not any(v.startswith('3.') for v in ed) or '4.1.3' not in curve or not any(v.startswith('5.') for v in curve):
        raise ValueError('required independent cryptographic implementations absent')

def reject_cargo_configuration(checkout, private_home):
    found = []
    for parent in [checkout / PREFIX, *(checkout / PREFIX).parents]:
        for name in ('.cargo/config', '.cargo/config.toml'):
            candidate = parent / name
            if candidate.exists() or candidate.is_symlink():
                found.append(str(candidate))
    for name in ('config', 'config.toml'):
        candidate = private_home / name
        if candidate.exists() or candidate.is_symlink():
            found.append(str(candidate))
    if found:
        raise ValueError('unreviewed Cargo ancestor/home configuration: '+repr(sorted(set(found))))
    return dict(ancestor_configurations=[], private_home_configurations=[])


def bounded_bytes(path, maximum):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f'not a regular source cache file: {path}')
    with path.open('rb') as source:
        before = os.fstat(source.fileno())
        raw = source.read(maximum + 1)
        after = os.fstat(source.fileno())
    if len(raw) > maximum or len(raw) != before.st_size:
        raise ValueError(f'source cache read bound: {path}')
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
            after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
        raise ValueError(f'source cache changed during read: {path}')
    return raw


def sparse_index_path(name):
    if len(name) == 1:
        return Path('1') / name
    if len(name) == 2:
        return Path('2') / name
    if len(name) == 3:
        return Path('3') / name[0] / name
    return Path(name[:2]) / name[2:4] / name


def seed_private_cargo_home(private_home, allowed, evidence):
    # No credentials, Cargo configuration, shared unpacked src or arbitrary
    # package-cache files are copied. Both reads and copies are explicitly bounded.
    private_home.mkdir(mode=0o700, exist_ok=False)
    source_index = SOURCE_CARGO_HOME / 'registry/index/index.crates.io-1949cf8c6b5b557f'
    source_cache = SOURCE_CARGO_HOME / 'registry/cache/index.crates.io-1949cf8c6b5b557f'
    index_name = source_index.name
    target_index = private_home / 'registry/index' / index_name
    target_cache = private_home / 'registry/cache' / index_name
    report = dict(source_index=str(source_index), source_cache=str(source_cache),
                  private_cargo_home=str(private_home), copied=[], unavailable=[],
                  index_bytes=0, archive_bytes=0, potential_unpacked_archive_bytes=0,
                  existing_shared_src_copied=False, shared_cache_writes=False,
                  inherited_cargo_configuration_copied=False, network_downloads=False)
    def persist():
        save(evidence / 'private-cargo-cache-seed.json', report)
    def write_new(relative, raw, kind, source):
        target = private_home / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as output:
            output.write(raw)
        identity = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        if digest(target) != identity:
            raise ValueError('private cache readback mismatch')
        report['copied'].append(dict(relative=relative.as_posix(), source=str(source), kind=kind, **identity))
        persist()
    try:
        config = bounded_bytes(source_index / 'config.json', 4096)
        parsed = json.loads(config)
        if parsed != {'dl':'https://static.crates.io/crates', 'api':'https://crates.io'}:
            raise ValueError('unreviewed registry index configuration')
        write_new(Path('registry/index') / index_name / 'config.json', config,
                  'official_crates_io_index_config', source_index / 'config.json')
        rows_by_name = {}
        for row in allowed['entries']:
            if row['source'] != 'registry+https://github.com/rust-lang/crates.io-index':
                raise ValueError('unreviewed registry identity')
            if not all(c.isalnum() or c in '-_' for c in row['name']):
                raise ValueError('unexpected package name syntax')
            if '/' in row['version'] or '..' in row['version']:
                raise ValueError('unexpected package version syntax')
            rows_by_name.setdefault(row['name'], []).append(row)
        for name, rows in sorted(rows_by_name.items()):
            index_relative = Path('.cache') / sparse_index_path(name)
            original_index = source_index / index_relative
            if original_index.exists():
                raw = bounded_bytes(original_index, 16 << 20)
                report['index_bytes'] += len(raw)
                if report['index_bytes'] > 128 << 20:
                    raise ValueError('private index seed aggregate bound')
                records = {}
                for part in raw.split(b'\0'):
                    if part.startswith(b'{'):
                        entry = json.loads(part)
                        if entry.get('name') != name or entry.get('vers') in records:
                            raise ValueError('unexpected or duplicate cached index record')
                        records[entry['vers']] = entry
                for row in rows:
                    record = records.get(row['version'])
                    if record is not None and record.get('cksum') != row['checksum']:
                        raise ValueError('fixed lock checksum differs from actual cached index')
                write_new(Path('registry/index') / index_name / index_relative, raw,
                          'unchanged_sparse_cache_for_allowlisted_name', original_index)
            else:
                report['unavailable'].append(dict(kind='index', name=name))
                persist()
            for row in rows:
                filename = f"{name}-{row['version']}.crate"
                original_archive = source_cache / filename
                if not original_archive.exists():
                    report['unavailable'].append(dict(kind='crate_archive', name=name, version=row['version']))
                    persist()
                    continue
                raw = bounded_bytes(original_archive, 16 << 20)
                if hashlib.sha256(raw).hexdigest() != row['checksum']:
                    raise ValueError('original crate archive differs from fixed lock checksum: '+filename)
                report['archive_bytes'] += len(raw)
                if report['archive_bytes'] > 128 << 20:
                    raise ValueError('private archive seed aggregate bound')
                # Bound possible Cargo extraction before any archive is used.
                import io
                with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as archive:
                    for item in archive:
                        parts = PurePosixPath(item.name).parts
                        if not parts or parts[0] != f"{name}-{row['version']}" or '..' in parts or item.name.startswith('/'):
                            raise ValueError('unexpected crate archive path')
                        if not (item.isfile() or item.isdir()):
                            raise ValueError('nonregular crate archive member')
                        report['potential_unpacked_archive_bytes'] += item.size
                        if report['potential_unpacked_archive_bytes'] > 512 << 20:
                            raise ValueError('potential Cargo extraction aggregate bound')
                write_new(Path('registry/cache') / index_name / filename, raw,
                          'original_crate_verified_against_fixed_lock', original_archive)
        report['status'] = 'SEEDED_AVAILABLE_ALLOWLIST_SUBSET_NO_DOWNLOADS'
        persist()
        return report
    except Exception:
        report['status'] = 'CACHE_SEED_FAILED'
        persist()
        raise


def terminal_source_readback(root, manifest, formatting_started):
    result = dict(files={}, errors={}, unexpected_changes=[], formatting_changes=[])
    for path, original in manifest['entries'].items():
        try:
            actual = digest(root / path)
            result['files'][path] = actual
            if actual != {k:original[k] for k in ('bytes','sha256')}:
                if formatting_started and original['kind']=='candidate_source' and path.endswith('.rs'):
                    result['formatting_changes'].append(path)
                else:
                    result['unexpected_changes'].append(path)
        except Exception as error:
            result['errors'][path] = repr(error)
    result['attempted_files'] = len(manifest['entries'])
    result['status'] = 'PASS_EXACT_OR_PERMITTED_FORMAT_PATHS' if not result['errors'] and not result['unexpected_changes'] else 'FAIL_SOURCE_CHANGED_OR_MISSING'
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--proposal', type=Path, required=True)
    parser.add_argument('--proposal-sha256', required=True)
    parser.add_argument('--capsule', type=Path, required=True)
    args = parser.parse_args()
    if digest(args.proposal)['sha256'] != args.proposal_sha256:
        raise SystemExit('proposal identity mismatch')
    proposal = json.loads(args.proposal.read_text())
    if proposal['remote_root'] != str(APPROVED_BASE) or proposal['mode'] != 'prepare_only':
        raise SystemExit('unapproved preparation target or mode')
    if digest(args.capsule) != proposal['capsule']:
        raise SystemExit('capsule identity mismatch')
    # This exact identity may be started at most once. Unknown state is reconciled
    # through its original process receipt; existing output never causes a rerun.
    APPROVED_BASE.mkdir(mode=0o700, parents=False, exist_ok=False)
    evidence = APPROVED_BASE / 'prepare-evidence'; evidence.mkdir()
    manifest = None
    formatting_started = False
    tool_identities = {}
    state = dict(status='RUNNING', phase='source_extraction', native_tests_executed=0, network_downloads_enabled=False,
        actual_toolchain=None, source_scope='fixed source projection, not a Git HEAD reproduction')
    try:
        with tarfile.open(args.capsule, 'r:gz') as archive:
            total = 0
            for item in archive:
                parts = PurePosixPath(item.name).parts
                if not item.isfile() or not parts or item.name.startswith('/') or '..' in parts or '.' in parts:
                    raise ValueError(f'unsafe capsule entry: {item.name}')
                total += item.size
                if total > 64 << 20 or item.size > 32 << 20:
                    raise ValueError('source capsule byte bound')
                target = APPROVED_BASE.joinpath(*parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open('xb') as out:
                    payload = archive.extractfile(item)
                    if payload is None:
                        raise ValueError('missing tar file stream')
                    while chunk := payload.read(1 << 20):
                        out.write(chunk)
                target.chmod(item.mode & 0o777)
        manifest = json.loads((APPROVED_BASE / '_inputs/source-inputs.json').read_text())
        if digest(APPROVED_BASE / '_inputs/source-inputs.json') != proposal['source_manifest']:
            raise ValueError('source manifest identity')
        allowed = json.loads((APPROVED_BASE / '_inputs/registry-allowlist.json').read_text())
        if digest(APPROVED_BASE / '_inputs/registry-allowlist.json') != proposal['registry_allowlist']:
            raise ValueError('registry baseline identity')
        initial = input_inventory(APPROVED_BASE, manifest)
        expected = {p:{k:r[k] for k in ('bytes','sha256')} for p,r in manifest['entries'].items()}
        if initial != expected:
            raise ValueError('source capsule readback mismatch')
        save(evidence / 'initial-input-readback.json', initial)
        checkout = APPROVED_BASE / 'checkout'; integration = checkout / PREFIX
        private_home = APPROVED_BASE / 'cargo-home'
        state['phase'] = 'cargo_configuration_and_private_cache'
        save(evidence/'cargo-configuration-boundary.json', reject_cargo_configuration(checkout, private_home))
        seed_private_cargo_home(private_home, allowed, evidence)
        env = {key:value for key,value in os.environ.items() if not key.startswith('CARGO_')}
        for key in ('RUSTC','RUSTDOC','RUSTFMT','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER','RUSTFLAGS','RUSTDOCFLAGS','RUSTC_BOOTSTRAP','RUSTUP_TOOLCHAIN'):
            env.pop(key, None)
        env.update(CARGO_HOME=str(private_home), CARGO_NET_OFFLINE='true', CARGO_BUILD_JOBS='2',
            CARGO_TARGET_DIR=str(APPROVED_BASE / 'target'), RUSTUP_TOOLCHAIN=TOOLCHAIN,
            CARGO_REGISTRIES_CRATES_IO_PROTOCOL='sparse', CARGO_TERM_COLOR='never')
        # Isolated Git metadata only satisfies the unchanged project preflight.
        # No commit/object identity is fabricated, and no remote is contacted.
        run(evidence, 'git-init', ['git','init','--quiet','--initial-branch=fix/chain-hepta-source-v1-20261210-a04f'], checkout, env, 20)
        run(evidence, 'git-origin', ['git','remote','add','origin','https://github.com/TrillionniumFoundation/Trillionnium-Chain.git'], checkout, env, 20)
        run(evidence, 'project-preflight', ['bash','scripts/project-preflight.sh'], checkout, env, 30)
        rustup = '/home/qian-qi/.cargo/bin/rustup'
        installed = run(evidence, 'toolchain-inventory', [rustup,'toolchain','list'], integration, env, 20)
        if not any(line.split()[0].startswith(TOOLCHAIN+'-') or line.split()[0] == TOOLCHAIN
                   for line in installed.splitlines() if line.strip()):
            state['status'] = 'BLOCKED_MISSING_INSTALLED_1_96_0'
            raise RuntimeError('required toolchain absent; no download or fallback permitted')
        state['phase'] = 'exact_installed_toolchain'
        binaries = {}
        for name in ('rustc','cargo','rustfmt'):
            located = run(evidence, 'which-'+name, [rustup,'which','--toolchain',TOOLCHAIN,name], integration, env, 20).strip()
            path = Path(located)
            if not path.is_absolute() or len(located.splitlines()) != 1:
                raise ValueError('toolchain which did not return one absolute path')
            resolved = path.resolve(strict=True)
            binaries[name] = str(resolved)
            tool_identities[name] = dict(reported_path=str(path), resolved_path=str(resolved), **digest(resolved))
        save(evidence/'toolchain-binary-identities.json', tool_identities)
        env['RUSTC'] = binaries['rustc']
        env['RUSTFMT'] = binaries['rustfmt']
        env['PATH'] = str(Path(binaries['cargo']).parent)+':/usr/bin:/bin'
        rustc = run(evidence, 'rustc-version', [binaries['rustc'],'-Vv'], integration, env, 20)
        cargo = run(evidence, 'cargo-version', [binaries['cargo'],'-Vv'], integration, env, 20)
        formatter = run(evidence, 'rustfmt-version', [binaries['rustfmt'],'-V'], integration, env, 20)
        if not rustc.startswith('rustc 1.96.0 ') or not cargo.startswith('cargo 1.96.0 '):
            raise ValueError('installed toolchain release mismatch')
        state['actual_toolchain'] = dict(rustc=rustc, cargo=cargo, rustfmt=formatter)
        command = [binaries['cargo']]
        state['phase'] = 'offline_lock_resolution'
        run(evidence, 'offline-lock-resolution', command+['generate-lockfile','--offline'], integration, env, 180)
        state['phase'] = 'lock_validation'
        lock = tomllib.loads((integration/'Cargo.lock').read_text())
        validate_lock(lock, allowed)
        save(evidence/'lock-validation.json', dict(status='PASS', packages=len(lock['package']),
            lock=digest(integration/'Cargo.lock'), actual_combined_resolution=True))
        state['phase'] = 'offline_metadata'
        metadata = json.loads(run(evidence, 'offline-metadata', command+['metadata','--locked','--offline','--format-version','1'], integration, env, 180))
        state['phase'] = 'graph_validation'
        validate_graph(metadata, checkout)
        save(evidence/'graph-validation.json', dict(status='PASS', packages=len(metadata['packages']),
            resolved_nodes=len(metadata['resolve']['nodes']), workspace_members=metadata['workspace_members'],
            preserved_hepta_curve_path=True, mock_crates=False))
        # Only formatting is allowed to alter the reviewed candidate files here.
        state['phase'] = 'candidate_formatting'
        formatting_started = True
        run(evidence, 'candidate-format', [binaries['rustfmt'],'--edition','2024','src/lib.rs','tests/source_root.rs'], integration, env, 60)
        final = input_inventory(APPROVED_BASE, manifest)
        changed = [p for p in final if final[p] != initial[p]]
        permitted = {p for p,r in manifest['entries'].items() if r['kind']=='candidate_source' and p.endswith('.rs')}
        if any(p not in permitted for p in changed):
            raise ValueError('preparation changed an input outside candidate Rust formatting')
        save(evidence/'formatted-input-readback.json', final)
        state.update(status='PREPARED_PENDING_NATIVE_REVIEW', source_files=len(final),
            formatting_changed_paths=changed, lock=digest(integration/'Cargo.lock'),
            tests_planned=22, lockfile_generated_by_actual_cargo=True,
            actual_source_inventory=digest(evidence/'formatted-input-readback.json'))
    except Exception as error:
        if state['status'] == 'RUNNING':
            state['status'] = 'PREPARATION_FAILED'
        state['error'] = repr(error)
        state['failure_phase'] = state.get('phase')
        (evidence/'exception.txt').write_text(traceback.format_exc())
    finally:
        state['outcome_before_terminal_readback'] = state['status']
        if manifest is not None:
            terminal = terminal_source_readback(APPROVED_BASE, manifest, formatting_started)
            save(evidence/'terminal-original-input-readback.json', terminal)
            state['terminal_original_inputs'] = dict(status=terminal['status'], attempted_files=terminal['attempted_files'],
                errors=len(terminal['errors']), unexpected_changes=len(terminal['unexpected_changes']),
                permitted_format_path_changes=len(terminal['formatting_changes']))
            if terminal['status'] != 'PASS_EXACT_OR_PERMITTED_FORMAT_PATHS':
                state['status'] = 'PREPARATION_FAILED_SOURCE_CHANGED_OR_MISSING'
        if tool_identities:
            tool_terminal = {}
            for name, original in tool_identities.items():
                try:
                    actual = digest(Path(original['resolved_path']))
                    tool_terminal[name] = dict(actual=actual, unchanged=actual=={k:original[k] for k in ('bytes','sha256')})
                except Exception as error:
                    tool_terminal[name] = dict(unchanged=False, error=repr(error))
            save(evidence/'terminal-toolchain-readback.json', tool_terminal)
            if not all(v['unchanged'] for v in tool_terminal.values()):
                state['status'] = 'PREPARATION_FAILED_TOOLCHAIN_CHANGED'
        save(evidence/'result.json', state)
        # Include the exact after-format source and lock without copying the
        # entire original source capsule or any dependency caches into evidence.
        archive_path = APPROVED_BASE / 'prepare-result.tar.gz'
        with tarfile.open(archive_path, 'w:gz') as archive:
            archive.add(evidence, arcname='prepare-evidence')
            integration = APPROVED_BASE / 'checkout' / PREFIX
            if integration.exists():
                for path in sorted(integration.rglob('*')):
                    if path.is_file() and '.source-deps' not in path.parts and 'target' not in path.parts:
                        archive.add(path, arcname='formatted-candidate/'+path.relative_to(integration).as_posix())
        print(json.dumps(dict(status=state['status'], result=str(evidence/'result.json'),
            archive=str(archive_path), archive_identity=digest(archive_path), native_tests_executed=0)))
    return 0 if state['status']=='PREPARED_PENDING_NATIVE_REVIEW' else 2

if __name__ == '__main__':
    raise SystemExit(main())
