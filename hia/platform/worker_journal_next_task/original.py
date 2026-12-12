"""Build the complete untouched next_task_id and its exact original helper/type declarations."""
from pathlib import Path
import os
import re
import shutil
import tomllib

from hia.platform.worker_journal_file.original import execute, digest, identity, require, save
from hia.tests.original_locked_graph import project_original_lock
from hia.tools.ml_dsa_original import check_environment
from hia.platform.worker_journal_next_task import dependency_profile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ORIGINAL = ROOT / 'trillionnium/crates/trnm-worker-agent/src/worker_journal.rs'
ORIGINAL_SHA256 = '7a9cb50d12fdfbffcf990cb8cbd896e4c1888d60226a64f9c0681bca47193d08'
LOCK_SHA256 = dependency_profile.LOCKS['trillionnium/Cargo.lock']['sha256']
DECLARATIONS = ('parent', 'open_regular', 'try_lock', 'lock_for_io', 'check_named_file',
                'lock_snapshot', 'atomic_write', 'next_task_id')
PACKAGES = ('anyhow 1.0.103', 'getrandom 0.4.2', 'hex 0.4.3', 'rustix 1.1.6',
            'serde 1.0.230', 'serde_json 1.0.157')
FEATURES = {'anyhow': ['default', 'std'], 'getrandom': ['sys_rng'],
            'hex': ['alloc', 'default', 'std'],
            'serde': ['default', 'derive', 'serde_derive', 'std'],
            'serde_json': ['default', 'std'],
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
    ('trnm-worker-journal-next-task-oracle-deps', '0.0.0'): ('anyhow', 'getrandom', 'hex', 'rustix', 'serde', 'serde_json'),
}
TARGET_FEATURES = {**FEATURES, 'bitflags': ['std'], 'cfg-if': [], 'errno': ['std'],
    'libc': ['std'], 'rand_core': [], 'trnm-worker-journal-next-task-oracle-deps': [],
    'linux-raw-sys': ['auxvec', 'elf', 'errno', 'general', 'if_ether', 'ioctl',
                      'net', 'netlink', 'no_std', 'prctl', 'xdp']}
TARGET_GRAPH.update({('itoa', '1.0.18'): (), ('memchr', '2.8.0'): (), ('proc-macro2', '1.0.106'): ('unicode-ident',), ('quote', '1.0.45'): ('proc-macro2',), ('serde', '1.0.230'): ('serde_core', 'serde_derive'), ('serde_core', '1.0.230'): (), ('serde_derive', '1.0.230'): ('proc-macro2', 'quote', 'syn'), ('serde_json', '1.0.157'): ('itoa', 'memchr', 'serde_core', 'zmij'), ('syn', '3.0.9'): ('proc-macro2', 'quote', 'unicode-ident'), ('unicode-ident', '1.0.24'): (), ('zmij', '1.0.21'): ()})
TARGET_FEATURES.update({'itoa': [], 'memchr': ['alloc', 'std'], 'proc-macro2': ['proc-macro'], 'quote': ['proc-macro'], 'serde': ['default', 'derive', 'serde_derive', 'std'], 'serde_core': ['result', 'std'], 'serde_derive': ['default'], 'serde_json': ['default', 'std'], 'syn': ['clone-impls', 'derive', 'parsing', 'printing', 'proc-macro'], 'unicode-ident': [], 'zmij': []})
# The complete getrandom WASI/WIT lock closure unifies these feature labels
# even in Cargo's filtered Linux metadata view. All package versions/edges stay
# exact; serde_json's parser feature set remains only default+std.
TARGET_FEATURES.update({'serde': ['alloc', 'default', 'derive', 'serde_derive', 'std'],
                        'serde_core': ['alloc', 'result', 'std'],
                        'proc-macro2': ['default', 'proc-macro'],
                        'quote': ['default', 'proc-macro']})
FEATURES['serde'] = TARGET_FEATURES['serde']
BACKEND_SOURCES = ('Cargo.toml', 'src/backends.rs', 'src/backends/linux_android_with_fallback.rs',
                   'src/backends/use_file.rs', 'src/utils/lazy_ptr.rs',
                   'src/utils/sys_fill_exact.rs', 'src/utils/get_errno.rs',
                   'src/error.rs', 'src/lib.rs')
MANIFEST = '''[package]
name = "trnm-worker-journal-next-task-oracle-deps"
version = "0.0.0"
edition = "2021"
publish = false

[dependencies]
anyhow = "=1.0.103"
getrandom = { version = "=0.4.2", features = ["sys_rng"] }
hex = "=0.4.3"
rustix = { version = "=1.1.6", features = ["fs", "process", "event", "net", "rand", "time"] }
serde = { version = "=1.0.230", features = ["derive"] }
serde_json = "=1.0.157"
'''


def primary_sources():
    import json
    return dependency_profile.require_primary(
        json.loads((HERE / 'authoring/parser_sources.json').read_bytes()))


def fixture_source():
    raw = ORIGINAL.read_bytes()
    require(digest(raw) == ORIGINAL_SHA256, 'The complete original journal source changed')
    driver = (HERE / 'rust_reference.rs').read_bytes()
    declarations = {}
    main = ORIGINAL.with_name('main.rs').read_bytes()
    require(digest(main) == '479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d',
            'Original WorkerState defining source changed')
    found = re.findall(rb'(?ms)^#\[derive\(Debug, Serialize, Deserialize\)\]\nstruct WorkerState \{.*?^\}\n', main)
    marker = b'include_original_WorkerState!();'
    require(len(found) == 1 and driver.count(marker) == 1, 'Ambiguous complete original WorkerState declaration')
    declarations['WorkerState'] = digest(found[0])
    driver = driver.replace(marker, found[0])
    for name in DECLARATIONS:
        found = re.findall(rb'(?ms)^(?:pub\(crate\) )?fn ' + name.encode() + rb'\(.*?^\}\n', raw)
        marker = ('include_original_' + name + '!();').encode()
        require(len(found) == 1 and driver.count(marker) == 1,
                'Ambiguous complete original declaration: ' + name)
        declarations[name] = digest(found[0])
        driver = driver.replace(marker, found[0])
    import json
    primary = primary_sources()
    require(declarations['WorkerState'] == primary['original_WorkerState']['sha256']
            and declarations['next_task_id'] == primary['original_next_task_id']['sha256'],
            'Complete original type/function parser source binding differs')
    return driver, declarations


def projected_lock():
    dependency_profile.require_current_locks(ROOT)
    return project_original_lock((ROOT / 'trillionnium/Cargo.lock').read_bytes(), LOCK_SHA256,
        'trnm-worker-journal-next-task-oracle-deps', PACKAGES,
        inactive_edges=(('hashbrown 0.16.1', 'foldhash 0.2.0'),))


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
    require(root in ids and ids[root]['name'] == 'trnm-worker-journal-next-task-oracle-deps'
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
    for name in ('anyhow', 'getrandom', 'hex', 'rustix', 'serde', 'serde_json'):
        selected = list(libs.glob('lib' + name + '-*.rlib'))
        require(len(selected) == 1, 'Ambiguous original library: ' + name)
        externs += ['--extern', name + '=' + str(selected[0])]
    commands, artifacts = [], {}
    for kind, name in (('bin', 'journal-reference'), ('cdylib', 'journal-reference.so')):
        argv = [tools['rustc'], '--edition=2021', '-Dwarnings', '--check-cfg=cfg(worker_task_state_hia)', '--crate-type=' + kind,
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
    import json
    primary = primary_sources()
    parser_inputs = {}
    package_roots = {row['name']: Path(row['manifest_path']).parent for row in metadata['packages']}
    for name, expected in primary['primary_inputs'].items():
        package, relative = name.split('/', 1)
        source = package_roots[package] / relative
        require(identity(source) == expected, 'Exact parser/derive source input differs: ' + name)
        target = directory / 'parser-source' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
        parser_inputs[name] = identity(target)
    rlibs = {path.relative_to(directory).as_posix(): identity(path)
             for path in sorted(libs.glob('*.rlib'))}
    require(fixture_source() == (driver, declarations), 'Original helper source changed during compilation')
    require(all(identity(path) == {key: tool_inputs[name][key] for key in ('bytes', 'sha256')}
                for name, path in tools.items()), 'Original compiler changed during actual execution')
    proof = {'schema': 'trnm.worker-journal-next-task-original-current-build.v1',
        'dependency_profile': dependency_profile.profile(),
        'status': 'PASS', 'source_root': str(ROOT), 'executed_directory': str(directory),
        'source_sha256': ORIGINAL_SHA256, 'driver_sha256': digest(driver),
        'declarations_sha256': declarations, 'original_operation_bodies_unchanged': True,
        'original_complete_worker_suite_run': False, 'environment_guard': guard,
        'full_lock_sha256': LOCK_SHA256, 'projected_lock_sha256': digest(lock),
        'features': FEATURES, 'tools': tool_inputs, 'rustc_version': version.splitlines()[0],
        'dependency_commands': cargo_commands, 'compiler_commands': commands,
        'artifacts': artifacts, 'getrandom_sources': backend, 'parser_sources': parser_inputs,
        'normal_response_result_words': 6, 'native_only_auxiliary_diagnostics': True, 'rlibs': rlibs}
    save(directory / 'original-build.json', proof)
    return {kind: directory / row['filename'] for kind, row in artifacts.items()}, proof
