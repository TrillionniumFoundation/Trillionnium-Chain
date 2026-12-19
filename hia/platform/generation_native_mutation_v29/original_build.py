"""Build the observer and independent V3 oracle from a fresh original Node tree."""
import hashlib
import json
import os
from pathlib import Path
import shutil

from hia.platform.generation_native_mutation_v29.binding import ROOT, need
from hia.platform.generation_owned_mutation_v22.checkpoint_build import identity
from hia.platform.generation_witness_owned_transport_v25.original_build import original_snapshot

REFERENCE = ROOT / 'hia/tests/rust_generation_native_mutation_v29_reference.rs'
LIBRARIES = ('trnm_pon_node', 'trnm_service_settlement', 'trnm_crypto_primitives',
             'trnm_mvcc_fee', 'trnm_protocol', 'borsh', 'rusqlite', 'serde_json',
             'libc', 'hex', 'zeroize')


def original_reference(original_root, output, execute):
    original_root, output = Path(original_root), Path(output)
    source_before = original_snapshot(original_root)
    rustc = Path(shutil.which(os.environ.get('TRNM_HIA_RUSTC', 'rustc'))).resolve(strict=True)
    cargo = Path(shutil.which(os.environ.get('TRNM_HIA_CARGO', 'cargo'))).resolve(strict=True)
    rustc_version = execute([rustc, '--version', '--verbose']).stdout.decode()
    cargo_version = execute([cargo, '--version']).stdout.decode()
    need(rustc_version.split()[1] == '1.95.0' and cargo_version.split()[1] == '1.95.0',
         'Pinned original Rust/Cargo1.95.0 required')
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
                need(not path.is_symlink(), 'Linked original Cargo configuration')
                configuration[str(path)] = identity(path)
    target = output / 'original-cargo-target'
    target.mkdir()
    result = execute([cargo, 'build', '--locked', '--offline', '--manifest-path',
        original_root / 'trillionnium/Cargo.toml', '--target-dir', target,
        '--lib', '-p', 'trnm-pon-node', '--message-format=json'], env=env, timeout=900)
    events = [json.loads(line) for line in result.stdout.splitlines()]
    need(events and events[-1].get('reason') == 'build-finished' and events[-1].get('success') is True,
         'Fresh original Node build did not finish')
    libraries = {}
    for name in LIBRARIES:
        found = [row for row in events if row.get('reason') == 'compiler-artifact'
                 and row['target']['name'] == name and row['target']['kind'] == ['lib']
                 and not row['profile']['test']]
        need(len(found) == 1 and found[0]['fresh'] is False, 'Actual fresh original library required: ' + name)
        candidates = [Path(raw).resolve(strict=True) for raw in found[0]['filenames'] if raw.endswith('.rlib')]
        need(len(candidates) == 1 and candidates[0].is_relative_to(target),
             'Original library outside fresh private target')
        libraries[name] = candidates[0]
        if name == 'trnm_pon_node':
            need(Path(found[0]['target']['src_path']) == original_root / 'trillionnium/crates/trnm-pon-node/src/lib.rs'
                 and found[0]['features'] == ['default'], 'Unexpected original Node source or features')
    native, static_libraries, sqlite = set(), {}, []
    for row in events:
        if row.get('reason') != 'build-script-executed':
            continue
        if row['package_id'].endswith('libsqlite3-sys@0.39.1'):
            sqlite.append(row)
        for value in row['linked_paths']:
            need(value.startswith('native='), 'Unreviewed original native search path')
            directory = Path(value[7:]).resolve(strict=True)
            need(directory.is_relative_to(target), 'Original native library outside fresh target')
            native.add(value)
            for path in directory.glob('*.a'):
                need(not path.is_symlink(), 'Linked original native library')
                static_libraries[str(path.relative_to(target))] = identity(path)
    need(len(sqlite) == 1 and sqlite[0]['linked_libs'] == ['static=sqlite3']
         and len(sqlite[0]['linked_paths']) == 1, 'Actual locked bundled SQLite evidence differs')
    executable = output / 'original-node-native-mutation-reference'
    command = [rustc, '--edition=2024', '-Dwarnings', '-C', 'debuginfo=0',
               '-L', 'dependency=' + str(target / 'debug/deps')]
    for name, path in libraries.items():
        command += ['--extern', name + '=' + str(path)]
    for value in sorted(native):
        command += ['-L', value]
    execute([*command, REFERENCE, '-o', executable], env=env, timeout=180)
    need(original_snapshot(original_root) == source_before
         and hashlib.sha256(json.dumps(env, sort_keys=True).encode()).hexdigest() == environment_identity,
         'Original build source or selected environment changed')
    for path, expected in configuration.items():
        need(identity(path) == expected, 'Original Cargo configuration changed during build')
    return executable, {
        'fresh_locked_offline_original_build': True, 'source': source_before,
        'rustc_version': rustc_version, 'cargo_version': cargo_version,
        'rustc': identity(rustc), 'cargo': identity(cargo),
        'cargo_configuration_inputs': configuration, 'environment_sha256': environment_identity,
        'libraries': {name: identity(path) for name, path in libraries.items()},
        'native_libraries': static_libraries,
        'bundled_sqlite': identity(Path(sqlite[0]['linked_paths'][0][7:]) / 'libsqlite3.a'),
        'observer_source': identity(REFERENCE), 'observer': identity(executable),
        'candidate_and_original_run_in_separate_processes': True,
        'original_prepare_process_receives_no_candidate_image_or_observation': True,
        'original_implementation_modified': False,
    }
