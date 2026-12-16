"""Fresh independent original Node libraries for the typed transport observer."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

from hia.platform.generation_witness_optimized_native_stack_v30.binding import HERE, ROOT, identity, need

REFERENCE = ROOT / 'hia/tests/rust_generation_witness_optimized_native_stack_v30_reference.rs'
LIBRARIES = ('trnm_pon_node', 'trnm_service_settlement', 'trnm_crypto_primitives',
             'trnm_mvcc_fee', 'trnm_protocol', 'borsh', 'rusqlite', 'serde_json',
             'libc', 'hex', 'zeroize')
FORMAL = ('formal/pon-nakamoto-v1/vectors/consensus-arithmetic-v1.json',
          'formal/pon-nakamoto-v1/vectors/consensus-domain-v2.json')


def original_snapshot(root):
    root = Path(root)
    need(root.is_absolute() and root.resolve(strict=True) == root and root != ROOT,
         'A separate canonical original checkout is required')
    lineage = json.loads((ROOT / 'hia/platform/generation_witness_owned_transport_v25/source-inputs.json').read_bytes())

    def git(*args):
        return subprocess.check_output(['/usr/bin/git', '--no-replace-objects', '-C', str(root), *args],
                                       stderr=subprocess.PIPE, timeout=60)

    head = git('rev-parse', 'HEAD').decode().strip()
    tree = git('rev-parse', 'HEAD:trillionnium').decode().strip()
    need(head == lineage['original_commit'] and tree == lineage['original_rust_tree'],
         'The genuine original Node revision and complete Rust tree are required')
    need(not git('status', '--porcelain=v1', '--untracked-files=all'),
         'The original source checkout must stay entirely clean')
    rows = git('ls-tree', '-r', '-z', 'HEAD', '--', 'trillionnium', 'config',
               'rust-toolchain.toml', '.cargo', *FORMAL).split(b'\0')
    sources = {}
    for row in rows:
        if not row:
            continue
        metadata, name = row.split(b'\t', 1)
        mode, kind, blob = metadata.decode().split()
        path = root / name.decode()
        need(kind == 'blob' and mode in ('100644', '100755'),
             'Original Rust, configuration and formal inputs must be ordinary Git files')
        observed = identity(path)
        raw = path.read_bytes()
        actual = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw,
                              usedforsecurity=False).hexdigest()
        need(actual == blob and bool(path.stat().st_mode & 0o111) == (mode == '100755'),
             'An original Git source byte or mode changed: ' + name.decode())
        sources[name.decode()] = observed
    need(sources and all(name in sources for name in FORMAL),
         'Missing original compile-time source inputs')
    return {'head': head, 'rust_tree': tree, 'sources': sources}


def original_reference(original_root, output, execute, reference_source=REFERENCE):
    from hia.platform.generation_witness_optimized_native_stack_v30.authoring.derive_reference import check
    check()
    need(reference_source == REFERENCE, 'The explicit metadata-only derived observer is required')
    original_root, output = Path(original_root), Path(output)
    source_before = original_snapshot(original_root)
    rustc = Path(shutil.which(os.environ.get('TRNM_HIA_RUSTC', 'rustc'))).resolve(strict=True)
    cargo = Path(shutil.which(os.environ.get('TRNM_HIA_CARGO', 'cargo'))).resolve(strict=True)
    rustc_version = execute([rustc, '--version', '--verbose']).stdout.decode()
    cargo_version = execute([cargo, '--version']).stdout.decode()
    need(rustc_version.split()[1] == '1.95.0' and cargo_version.split()[1] == '1.95.0',
         'The pinned original Rust/Cargo 1.95.0 is required')
    env = {**os.environ, 'RUSTC': str(rustc), 'CARGO_BUILD_JOBS': '1',
           'CARGO_INCREMENTAL': '0', 'CARGO_PROFILE_DEV_DEBUG': '0'}
    environment_identity = hashlib.sha256(json.dumps(env, sort_keys=True).encode()).hexdigest()
    configuration = {}
    cargo_home = Path(env.get('CARGO_HOME', str(Path.home() / '.cargo'))).absolute()
    roots = {cargo_home, *(path / '.cargo' for path in (ROOT, *ROOT.parents,
                                                     original_root, *original_root.parents))}
    for directory in roots:
        for name in ('config', 'config.toml'):
            path = directory / name
            if path.exists():
                configuration[str(path)] = identity(path)
    target = output / 'original-cargo-target'
    target.mkdir()
    result = execute([cargo, 'build', '--locked', '--offline', '--manifest-path',
        original_root / 'trillionnium/Cargo.toml', '--target-dir', target,
        '--lib', '-p', 'trnm-pon-node', '--message-format=json'], env=env, timeout=900)
    events = [json.loads(line) for line in result.stdout.splitlines()]
    need(events and events[-1].get('reason') == 'build-finished' and events[-1].get('success') is True,
         'The fresh original Node build did not finish')
    libraries = {}
    for name in LIBRARIES:
        found = [row for row in events if row.get('reason') == 'compiler-artifact'
                 and row['target']['name'] == name and row['target']['kind'] == ['lib']
                 and not row['profile']['test']]
        need(len(found) == 1 and found[0]['fresh'] is False,
             'An actual freshly built original library is required: ' + name)
        candidates = [Path(raw).resolve(strict=True) for raw in found[0]['filenames'] if raw.endswith('.rlib')]
        need(len(candidates) == 1 and candidates[0].is_relative_to(target),
             'An original library escaped the fresh private target')
        libraries[name] = candidates[0]
        if name == 'trnm_pon_node':
            need(Path(found[0]['target']['src_path']) == original_root / 'trillionnium/crates/trnm-pon-node/src/lib.rs'
                 and found[0]['features'] == ['default'], 'The original Node source or features changed')
    native, static_libraries, sqlite = set(), {}, []
    for row in events:
        if row.get('reason') != 'build-script-executed':
            continue
        if row['package_id'].endswith('libsqlite3-sys@0.39.1'):
            sqlite.append(row)
        for value in row['linked_paths']:
            need(value.startswith('native='), 'An unreviewed original native search path appeared')
            directory = Path(value[7:]).resolve(strict=True)
            need(directory.is_relative_to(target), 'An original native library escaped the fresh target')
            native.add(value)
            for path in directory.glob('*.a'):
                static_libraries[str(path.relative_to(target))] = identity(path)
    need(len(sqlite) == 1 and sqlite[0]['linked_libs'] == ['static=sqlite3']
         and len(sqlite[0]['linked_paths']) == 1, 'The locked bundled SQLite build differs')
    executable = output / 'original-node-typed-reference'
    command = [rustc, '--edition=2024', '-Dwarnings', '-C', 'debuginfo=0',
               '-L', 'dependency=' + str(target / 'debug/deps')]
    for name, path in libraries.items():
        command += ['--extern', name + '=' + str(path)]
    for value in sorted(native):
        command += ['-L', value]
    execute([*command, reference_source, '-o', executable], env=env, timeout=180)
    need(original_snapshot(original_root) == source_before
         and hashlib.sha256(json.dumps(env, sort_keys=True).encode()).hexdigest() == environment_identity,
         'The original build sources or selected environment changed')
    for path, expected in configuration.items():
        need(identity(path) == expected, 'Original Cargo configuration changed during the build')
    return executable, {
        'fresh_locked_offline_original_build': True, 'source': source_before,
        'rustc_version': rustc_version, 'cargo_version': cargo_version,
        'rustc': identity(rustc), 'cargo': identity(cargo),
        'cargo_configuration_inputs': configuration, 'environment_sha256': environment_identity,
        'libraries': {name: identity(path) for name, path in libraries.items()},
        'native_libraries': static_libraries,
        'bundled_sqlite': identity(Path(sqlite[0]['linked_paths'][0][7:]) / 'libsqlite3.a'),
        'observer_source': identity(reference_source), 'observer': identity(executable),
        'candidate_and_original_run_in_separate_processes': True,
        'original_process_receives_no_candidate_image_or_observation': True,
        'original_implementation_modified': False,
    }
