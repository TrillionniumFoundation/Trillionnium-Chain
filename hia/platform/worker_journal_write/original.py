"""Build the three untouched original helpers against one exact current lock graph."""
from pathlib import Path
import os
import re
import shutil
import tomllib

from hia.platform.worker_journal_file.original import execute, digest, identity, require, save
from hia.platform.worker_journal_next_task.dependency_profile import LOCKS, require_current_locks
from hia.tests.original_locked_graph import project_original_lock
from hia.tools.ml_dsa_original import check_environment

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ORIGINAL = ROOT / 'trillionnium/crates/trnm-worker-agent/src/worker_journal.rs'
ORIGINAL_SHA256 = '7a9cb50d12fdfbffcf990cb8cbd896e4c1888d60226a64f9c0681bca47193d08'
LOCK_SHA256 = LOCKS['trillionnium/Cargo.lock']['sha256']
ORIGINAL_SCHEMA = 'trnm.worker-journal-write-original.v2'
CURRENT_SCHEMA = 'trnm.worker-journal-write-current-inputs.v1'
DECLARATIONS = ('parent', 'check_named_file', 'atomic_write')
PACKAGES = ('anyhow 1.0.103', 'getrandom 0.4.2', 'hex 0.4.3', 'rustix 1.1.6')
FEATURES = {'anyhow': ['default', 'std'], 'getrandom': ['sys_rng'],
            'hex': ['alloc', 'default', 'std'],
            'rustix': ['alloc', 'default', 'event', 'fs', 'net', 'process', 'rand', 'std', 'time']}
# Cargo 1.95 --filter-platform returns the target view, while the complete
# projected lock retains the original WASI/WIT/Windows/r-efi graph too. These
# exact target identities and edges were checked against the real metadata;
# no non-target package is removed from the locked compilation input.
TARGET_GRAPH = {
    ('anyhow', '1.0.103'): (), ('bitflags', '2.11.0'): (), ('cfg-if', '1.0.4'): (),
    ('errno', '0.3.14'): ('libc',),
    ('getrandom', '0.4.2'): ('cfg-if', 'libc', 'rand_core'),
    ('hex', '0.4.3'): (), ('libc', '0.2.184'): (), ('linux-raw-sys', '0.12.1'): (),
    ('rand_core', '0.10.1'): (), ('rustix', '1.1.6'): ('bitflags', 'errno', 'libc', 'linux-raw-sys'),
    ('trnm-worker-journal-write-oracle-deps', '0.0.0'): ('anyhow', 'getrandom', 'hex', 'rustix'),
}
TARGET_FEATURES = {**FEATURES, 'bitflags': ['std'], 'cfg-if': [], 'errno': ['std'],
    'libc': ['std'], 'rand_core': [], 'trnm-worker-journal-write-oracle-deps': [],
    'linux-raw-sys': ['auxvec', 'elf', 'errno', 'general', 'if_ether', 'ioctl',
                      'net', 'netlink', 'no_std', 'prctl', 'xdp']}
BACKEND_SOURCES = ('Cargo.toml', 'src/backends.rs', 'src/backends/linux_android_with_fallback.rs',
                   'src/backends/use_file.rs', 'src/utils/lazy_ptr.rs',
                   'src/utils/sys_fill_exact.rs', 'src/utils/get_errno.rs',
                   'src/error.rs', 'src/lib.rs')
MANIFEST = '''[package]
name = "trnm-worker-journal-write-oracle-deps"
version = "0.0.0"
edition = "2021"
publish = false

[dependencies]
anyhow = "=1.0.103"
getrandom = { version = "=0.4.2", features = ["sys_rng"] }
hex = "=0.4.3"
rustix = { version = "=1.1.6", features = ["fs", "process", "event", "net", "rand", "time"] }
'''


def fixture_source():
    raw = ORIGINAL.read_bytes()
    require(digest(raw) == ORIGINAL_SHA256, 'The complete original journal source changed')
    driver = (HERE / 'rust_reference.rs').read_bytes()
    declarations = {}
    for name in DECLARATIONS:
        found = re.findall(rb'(?ms)^fn ' + name.encode() + rb'\(.*?^\}\n', raw)
        marker = ('include_original_' + name + '!();').encode()
        require(len(found) == 1 and driver.count(marker) == 1,
                'Ambiguous complete original declaration: ' + name)
        declarations[name] = digest(found[0])
        driver = driver.replace(marker, found[0])
    return driver, declarations


def projected_lock():
    require_current_locks(ROOT)
    return project_original_lock((ROOT / 'trillionnium/Cargo.lock').read_bytes(), LOCK_SHA256,
        'trnm-worker-journal-write-oracle-deps', PACKAGES,
        inactive_edges=(('hashbrown 0.16.1', 'foldhash 0.2.0'),
                        ('serde 1.0.230', 'serde_derive 1.0.230')))


def current_inputs():
    """Bind the workspace graph separately from this Serde-free Linux target."""
    workspace = require_current_locks(ROOT)
    # The shared profile describes the workspace parser. This fixture's real
    # target graph below contains no Serde; do not label it default/std Serde.
    workspace.pop('serde_json_features')
    names = (
        'hia/platform/worker_journal_write/original.py',
        'hia/platform/worker_journal_write/verification.py',
        'hia/platform/worker_journal_write/qualify.py',
        'hia/platform/worker_journal_write/rust_reference.rs',
        'hia/tests/test_worker_journal_write.py',
        'hia/platform/worker_journal_file/original.py',
        'hia/platform/worker_journal_next_task/dependency_profile.py',
        'hia/tests/original_locked_graph.py', 'hia/tools/ml_dsa_original.py',
        'rust-toolchain.toml', *LOCKS, ORIGINAL.relative_to(ROOT).as_posix(),
    )
    return {
        'schema': CURRENT_SCHEMA, 'workspace_dependency_profile': workspace,
        'target_platform': 'x86_64-unknown-linux-gnu',
        'target_graph': [{'name': name, 'version': version, 'dependencies': list(edges)}
                         for (name, version), edges in sorted(TARGET_GRAPH.items())],
        'target_features': {name: list(features) for name, features in TARGET_FEATURES.items()},
        'manifest_sha256': digest(MANIFEST.encode()),
        'projected_lock_sha256': digest(projected_lock()),
        'source_inputs': {name: identity(ROOT / name) for name in names},
    }


def require_current_original(directory, proof):
    """Read retained current inputs without executing a compiler or product."""
    require(proof.get('schema') == ORIGINAL_SCHEMA,
            'Current atomic writer original evidence namespace differs')
    expected = current_inputs()
    require(proof.get('current_before') == proof.get('current_after') == expected,
            'Current atomic writer dependency/source profile differs')
    retained = Path(directory) / 'current-source'
    require({path.relative_to(retained).as_posix() for path in retained.rglob('*') if path.is_file()}
            == set(expected['source_inputs']), 'Complete current original source roster differs')
    for name, row in expected['source_inputs'].items():
        require(identity(retained / name) == row, 'Retained current original input differs: ' + name)
    return expected


def check_metadata(raw):
    import json
    data = json.loads(raw)
    ids = {row['id']: row for row in data['packages']}
    features = {ids[row['id']]['name']: row['features'] for row in data['resolve']['nodes']}
    require(features == TARGET_FEATURES,
            'Original getrandom/stdio library features differ')
    lock = tomllib.loads(projected_lock().decode())
    packages = {(row['name'], row['version']): row for row in lock['package']}
    require(len(ids) == len(data['packages']) == len(TARGET_GRAPH)
            and {(row['name'], row['version']) for row in data['packages']} == set(TARGET_GRAPH)
            and set(TARGET_GRAPH) <= set(packages),
            'Original Cargo target package view differs from the complete retained lock')
    for row in data['packages']:
        expected = packages[(row['name'], row['version'])]
        require(row['source'] == expected.get('source'), 'Original package source identity differs')
    nodes = data['resolve']['nodes']
    require(len(nodes) == len(ids) and {row['id'] for row in nodes} == set(ids),
            'Complete original target resolve-node roster differs')
    root = data['resolve']['root']
    require(root in ids and ids[root]['name'] == 'trnm-worker-journal-write-oracle-deps'
            and data['workspace_members'] == [root], 'Original metadata fixture root differs')
    for node in nodes:
        package = ids[node['id']]
        expected = set(TARGET_GRAPH[(package['name'], package['version'])])
        require(len(node['dependencies']) == len(expected)
                and len(node['deps']) == len(expected)
                and all(value in ids for value in node['dependencies'])
                and {ids[value]['name'] for value in node['dependencies']} == expected
                and {value['pkg'] for value in node['deps']} == set(node['dependencies']),
                'Original complete target dependency edges differ: ' + package['name'])
    return data


def compile_original(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    guard = check_environment(ROOT, os.environ)
    current_before = current_inputs()
    for name, row in current_before['source_inputs'].items():
        retained = directory / 'current-source' / name
        retained.parent.mkdir(parents=True, exist_ok=True)
        retained.write_bytes((ROOT / name).read_bytes())
        require(identity(retained) == row, 'Current original source changed while retaining: ' + name)
    driver, declarations = fixture_source()
    (directory / 'journal-reference.rs').write_bytes(driver)
    names = {name: os.environ.get(name.upper(), name) for name in ('rustc', 'cargo')}
    tools = {name: Path(shutil.which(value) or value).resolve(strict=True)
             for name, value in names.items()}
    require(tools['rustc'].parent == tools['cargo'].parent,
            'Original Rust and Cargo tool families differ')
    versions, stdout, stderr = execute([tools['rustc'], '--version', '--verbose'],
                                       directory, 'rustc-version', timeout=10)
    pin = tomllib.loads((ROOT / 'rust-toolchain.toml').read_text())['toolchain']['channel']
    require(versions['exit_code'] == 0 and not versions['timed_out'] and not stderr
            and stdout.startswith(('rustc ' + pin + ' ').encode())
            and ('release: ' + pin + '\n').encode() in stdout
            and b'host: x86_64-unknown-linux-gnu\n' in stdout,
            'Exact original Rust compiler and GNU platform required')
    version = stdout.decode()
    tool_inputs = {name: {'path': str(path), **identity(path)} for name, path in tools.items()}
    for name, path in tools.items():
        shutil.copyfile(path, directory / (name + '-retained'))
    environment = {**os.environ, 'RUSTC': str(tools['rustc']), 'CARGO_BUILD_JOBS': '2',
                   'CARGO_INCREMENTAL': '0', 'CARGO_NET_OFFLINE': 'true'}
    dep = directory / 'dependencies'
    (dep / 'src').mkdir(parents=True)
    (dep / 'Cargo.toml').write_text(MANIFEST)
    lock = projected_lock()
    (dep / 'Cargo.lock').write_bytes(lock)
    (dep / 'src/lib.rs').write_text('#![forbid(unsafe_code)]\n')
    cargo_commands = []
    argv = [tools['cargo'], 'metadata', '--offline', '--locked', '--format-version=1',
            '--filter-platform', 'x86_64-unknown-linux-gnu', '--manifest-path', dep / 'Cargo.toml']
    row, stdout, stderr = execute(argv, directory, 'cargo-metadata', timeout=60, env=environment)
    row['environment'] = {key: environment.get(key) for key in
        ('PATH', 'RUSTC', 'CARGO_BUILD_JOBS', 'CARGO_INCREMENTAL', 'CARGO_NET_OFFLINE')}
    save(directory / 'cargo-metadata.command.json', row)
    cargo_commands.append(row)
    require(row['exit_code'] == 0 and not row['timed_out'] and not stderr
            and (dep / 'Cargo.lock').read_bytes() == lock,
            'Original locked Cargo metadata failed')
    metadata = check_metadata(stdout)
    argv = [tools['cargo'], 'build', '--offline', '--locked', '--lib', '--manifest-path',
            dep / 'Cargo.toml', '--target-dir', directory / 'dependency-target', '--message-format=json']
    row, _, _ = execute(argv, directory, 'cargo-build', timeout=60, env=environment)
    row['environment'] = {key: environment.get(key) for key in
        ('PATH', 'RUSTC', 'CARGO_BUILD_JOBS', 'CARGO_INCREMENTAL', 'CARGO_NET_OFFLINE')}
    save(directory / 'cargo-build.command.json', row)
    cargo_commands.append(row)
    require(row['exit_code'] == 0 and not row['timed_out'] and (dep / 'Cargo.lock').read_bytes() == lock,
            'Original exact offline dependency build changed the pinned graph or failed')
    libs = directory / 'dependency-target/debug/deps'
    externs = []
    for name in ('anyhow', 'getrandom', 'hex', 'rustix'):
        selected = list(libs.glob('lib' + name + '-*.rlib'))
        require(len(selected) == 1, 'Ambiguous original library: ' + name)
        externs += ['--extern', name + '=' + str(selected[0])]
    commands, artifacts = [], {}
    for kind, name in (('bin', 'journal-reference'), ('cdylib', 'journal-reference.so')):
        argv = [tools['rustc'], '--edition=2021', '-Dwarnings', '--crate-type=' + kind,
                directory / 'journal-reference.rs', '-L', 'dependency=' + str(libs),
                *externs, '-o', directory / name]
        row, stdout, stderr = execute(argv, directory, kind, env=environment)
        commands.append(row)
        require(row['exit_code'] == 0 and not row['timed_out'] and not stdout and not stderr,
                'Original unchanged helper build failed: ' + kind)
        require((directory / name).read_bytes().startswith(b'\x7fELF\x02\x01'),
                'Original helper artifact is not ELF64')
        artifacts[kind] = {'filename': name, **identity(directory / name)}
    package = next(row for row in metadata['packages'] if row['name'] == 'getrandom')
    package_root = Path(package['manifest_path']).parent
    backend = {}
    for name in BACKEND_SOURCES:
        target = directory / 'getrandom-source' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((package_root / name).read_bytes())
        backend[name] = identity(target)
    rlibs = {path.relative_to(directory).as_posix(): identity(path)
             for path in sorted(libs.glob('*.rlib'))}
    require(fixture_source() == (driver, declarations), 'Original helper source changed during compilation')
    require(all(identity(path) == {key: tool_inputs[name][key] for key in ('bytes', 'sha256')}
                for name, path in tools.items()), 'Original compiler changed during actual execution')
    current_after = current_inputs()
    require(current_before == current_after, 'Current original dependency/source inputs changed during compilation')
    proof = {'schema': ORIGINAL_SCHEMA, 'status': 'PASS',
        'current_before': current_before, 'current_after': current_after,
        'source_root': str(ROOT), 'executed_directory': str(directory),
        'source_sha256': ORIGINAL_SHA256, 'driver_sha256': digest(driver),
        'declarations_sha256': declarations, 'original_operation_bodies_unchanged': True,
        'original_complete_worker_suite_run': False, 'environment_guard': guard,
        'full_lock_sha256': LOCK_SHA256, 'projected_lock_sha256': digest(lock),
        'features': FEATURES, 'tools': tool_inputs, 'rustc_version': version.splitlines()[0],
        'dependency_commands': cargo_commands, 'compiler_commands': commands,
        'artifacts': artifacts, 'getrandom_sources': backend, 'rlibs': rlibs}
    save(directory / 'original-build.json', proof)
    require_current_original(directory, proof)
    return {kind: directory / row['filename'] for kind, row in artifacts.items()}, proof
