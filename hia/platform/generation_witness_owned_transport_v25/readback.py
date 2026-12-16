"""Independently bind fresh commands, complete images and actual typed results."""
import json
from pathlib import Path
import re
import stat
import sys

from hia.platform.generation_witness_owned_transport_v25.binding import ROOT, identity, need
from hia.platform.generation_witness_owned_transport_v25 import error_observations, observations, original_build, qualify

PROFILE = Path('hia/platform/generation_witness_owned_transport_v25')
V17_OBJECTS = ('pq-owned.o', 'pq-auth-private.o', 'pq-verify-private.o', 'pq-profile-private.o',
               'v16-carrier.o', 'v16-step-private.o', 'binding-private.o', 'admission-private.o', 'carrier.o')
NATIVE_OBJECTS = tuple('v17-' + name for name in V17_OBJECTS) + (
    'physical-private.o', 'terminal-private.o', 'carrier.o')
LINK_FLAGS = '-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--no-relax,-Bsymbolic-functions'
exact = observations.exact


def python_command_interpreter(argv):
    """Bind the recorded Python path to this reader without changing its argv."""
    need(type(argv) is list and bool(argv) and type(argv[0]) is str,
         'A recorded Python command is required')
    interpreter = Path(argv[0])
    need(interpreter.is_absolute()
         and interpreter.resolve(strict=True) == Path(sys.executable).resolve(strict=True),
         'The recorded command used another Python interpreter')
    return argv[0]


def ordinary(path):
    path = Path(path)
    info = path.lstat()
    need(path.is_absolute() and path.resolve(strict=True) == path
         and stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
         'An ordinary canonical evidence file is required: ' + str(path))
    return identity(path)


def cargo_library(path, target):
    path, target = Path(path), Path(target)
    need(path.is_absolute() and target.is_absolute() and target.resolve(strict=True) == target
         and path.resolve(strict=True) == path and path.is_relative_to(target)
         and stat.S_ISREG(path.lstat().st_mode),
         'An original Cargo library must stay inside its own fresh target')
    return identity(path)


def build_commands(directory, commands):
    need(type(commands) is list and commands, 'Missing actual native build command observations')
    for index, row in enumerate(commands):
        exact({key: row[key] for key in ('cwd', 'returncode', 'timed_out', 'timeout_seconds')},
              {'cwd': str(ROOT), 'returncode': 0, 'timed_out': False, 'timeout_seconds': 60},
              'An actual native build command failed or changed scope')
        need(type(row['argv']) is list and row['argv'] and all(type(value) is str for value in row['argv']),
             'Invalid actual native build arguments')
        label = f'command-{index:03}'
        ordinary(directory / (label + '.stdin.raw'))
        for stream in ('stdout', 'stderr'):
            name = label + '.' + stream + '.raw'
            exact(row[stream], {'path': name, **ordinary(directory / name)},
                  'An actual native build stream changed')
        need(not any('__wrap' in value or '--wrap=' in value for value in row['argv']),
             'The production image contains an injected wrapper')


def native_build(gate, backend, expected):
    from hia.platform.generation_witness_constructor_v17.link_readback import check_object
    from hia.platform.generation_sqlite_owner_v2.link_readback import Image
    directory = gate / (backend + '-build')
    exact(ordinary(directory / 'build.json'), expected['receipt'], 'The actual build receipt changed')
    build = observations.read_json(directory / 'build.json')
    required = {'schema': 'trnm.generation-witness-owned-transport-build.v25',
        'status': 'NATIVE_TYPED_OWNED_EMITTED_NOT_EXECUTED', 'backend': backend,
        'native_object_count': 12, 'source_interval_unchanged': True,
        'runtime_c_carrier': False, 'host_crypto_callback': False,
        'owned_transport_execution_qualified': False, 'actual_socket_outcomes_qualified': False,
        'v24_signing_cache_integrated': False, 'deadline_performance_closed': False,
        'whole_chain_native': False, 'production_activation': False,
        'physical_results_classified_in_hia': True, 'terminal_priority_in_hia': True,
        'same_image_frozen_native_pq': True, 'same_image_frozen_request_authentication': True}
    exact({key: build[key] for key in required}, required, 'The native build scope differs')
    image = directory / 'witness-owned-transport-v25.so'
    exact(build['image'], str(image), 'The actual image path differs')
    exact(ordinary(image), expected['image'], 'The executed native image changed')
    exact(build['image_identity'], expected['image'], 'The build image identity differs')
    exact(sorted(build['dependency_objects']), sorted(NATIVE_OBJECTS), 'The full native object roster differs')
    exact(sorted(build['linked_machine_readback']), sorted(NATIVE_OBJECTS), 'The linked text roster is incomplete')
    permitted = set()
    for name in NATIVE_OBJECTS:
        path = directory / name
        exact(ordinary(path), build['dependency_objects'][name], 'An actual native object changed: ' + name)
        for symbols in Image(path.read_bytes(), 1).tables.values():
            permitted.update(symbol for symbol, info, section, address, size in symbols if section)
    raw_image = image.read_bytes()
    for name in NATIVE_OBJECTS:
        row = build['linked_machine_readback'][name]
        exact(check_object(raw_image, (directory / name).read_bytes(), row['anchor'], permitted), row,
              'The complete actual text or relocation differs: ' + name)
    exports = observations.read_json(ROOT / PROFILE / 'exports.json')
    wanted = sorted(set(exports['pq_auth']) | set(exports['owned_transport']))
    need(len(wanted) == 63 and not any(value.startswith('trnm_test') for value in wanted),
         'The public owned transport export roster differs')
    exact(build['public_exports'], wanted, 'The actual public native export roster changed')
    build_commands(directory, build['commands'])
    links = [row['argv'] for row in build['commands'] if '-shared' in row['argv']]
    exact(links, [['/usr/bin/cc', '-shared', LINK_FLAGS,
        '-Wl,--version-script=' + str(ROOT / PROFILE / 'exports.map'),
        *(str(directory / name) for name in NATIVE_OBJECTS), '-o', str(image)]],
        'The actual unwrapped production link differs')
    names = [index for index, row in enumerate(build['commands'])
             if row['argv'] == ['/usr/bin/nm', '-D', '--defined-only', str(image)]]
    need(len(names) == 1, 'Missing actual image symbol observation')
    text = (directory / f'command-{names[0]:03}.stdout.raw').read_text()
    exact(sorted(line.split()[-1] for line in text.splitlines() if line.strip()), wanted,
          'The actual linked public symbols differ')
    carrier = build['carrier']
    need(carrier['actual_native_carrier_linked'] is True and carrier['assembler_reference_linked'] is False
         and carrier['execution']['status'] == 'PASS' and carrier['execution']['actual_native_emission'] is True
         and carrier['execution']['sealed_memfd'] is True and carrier['build']['ok'] is True
         and carrier['build']['claims']['fallback_used'] is False,
         'The actual HIA-emitted calling layer evidence is missing')
    need((directory / 'carrier.o').read_bytes() == (directory / 'carrier-reference.o').read_bytes(),
         'The actual HIA carrier differs from its independent assembler reference')
    exact(ordinary(directory / 'carrier.o')['sha256'], carrier['authoring']['object_sha256'],
          'The actual HIA carrier differs from its authoring bytes')
    dependency = directory / 'native-v17-dependency'
    exact(ordinary(dependency / 'build.json'), build['dependency_build'],
          'The actual frozen predecessor build receipt changed')
    previous = observations.read_json(dependency / 'build.json')
    need(previous['status'] == 'NATIVE_COMPOSITION_EMITTED_NOT_EXECUTED'
         and previous['source_interval_unchanged'] is True and previous['fresh_native_dependencies'] is True
         and previous['native_pq_dependency_backend'] == 'selfhost'
         and previous['native_pq_calls_bound_to_same_image'] is True,
         'The frozen same-image native dependency build changed')
    for name in V17_OBJECTS:
        exact(ordinary(dependency / name), previous['dependency_objects'][name], 'An actual predecessor object changed')
        exact(ordinary(dependency / name), ordinary(directory / ('v17-' + name)),
              'The linked predecessor differs from its freshly built object')
    for role in ('physical', 'terminal'):
        row = build['units'][role]
        receipt = row['receipt']
        need(receipt['ok'] is True and receipt['claims']['fallback_used'] is False
             and row['private_rename_text_equal'] is True, 'A native typed decision was substituted')
        exact(receipt['chain_migration']['backend'], backend, 'The decision used another backend')
        exact(ordinary(directory / (role + '-private.o')), row['private'], 'A private native decision object changed')
        need((directory / (role + '-raw.text')).read_bytes() == (directory / (role + '-private.text')).read_bytes(),
             'Private symbol binding changed native instructions')
    return build


def gate_commands(gate, commands):
    need(type(commands) is list and len(commands) == 15, 'The actual complete command census differs')
    for index, row in enumerate(commands):
        exact({key: row[key] for key in ('cwd', 'returncode', 'timed_out')},
              {'cwd': str(ROOT), 'returncode': 0, 'timed_out': False},
              'An actual isolated command did not finish normally')
        exact(observations.read_json(gate / 'commands' / f'{index:03}.json'), row,
              'The retained actual command record differs')
        for stream in ('stdout', 'stderr'):
            name = f'commands/{index:03}.{stream}.raw'
            exact(row[stream], {'path': name, **ordinary(gate / name)}, 'The actual command stream changed')
    exact(commands[0]['argv'], ['bash', str(ROOT / 'scripts/project-preflight.sh')],
          'The original project preflight is missing')
    return commands


def original_reference(gate, observed, commands, original_root):
    reference = observed['original_build']
    for flag in ('fresh_locked_offline_original_build', 'candidate_and_original_run_in_separate_processes',
                 'original_process_receives_no_candidate_image_or_observation'):
        need(reference[flag] is True, 'The actual independent original build evidence is incomplete')
    need(reference['original_implementation_modified'] is False, 'The original implementation changed')
    exact(reference['source'], observed['original_source'], 'The actual original compile tree differs')
    exact(sorted(reference['libraries']), sorted(original_build.LIBRARIES), 'The original library roster changed')
    target, observer = gate / 'original-cargo-target', gate / 'original-node-typed-reference'
    exact(ordinary(observer), reference['observer'], 'The actual original observer executable changed')
    exact(ordinary(original_build.REFERENCE), reference['observer_source'], 'The actual observer source changed')
    versions = {}
    for role, suffix in (('rustc', ['--version', '--verbose']), ('cargo', ['--version'])):
        found = [row for row in commands if row['argv'][1:] == suffix]
        need(len(found) == 1, 'Missing actual pinned compiler version output')
        row = found[0]
        exact(identity(Path(row['argv'][0])), reference[role], 'The selected original compiler changed')
        version = (gate / row['stdout']['path']).read_text()
        exact(version, reference[role + '_version'], 'The recorded original compiler version changed')
        need(version.split()[1] == '1.95.0', 'The original compiler version differs')
        versions[role] = row['argv'][0]
    found = [row for row in commands if len(row['argv']) > 1 and row['argv'][1] == 'build']
    need(len(found) == 1, 'Missing actual fresh original Node Cargo compilation')
    cargo = found[0]
    exact(cargo['argv'], [versions['cargo'], 'build', '--locked', '--offline', '--manifest-path',
          str(original_root / 'trillionnium/Cargo.toml'), '--target-dir', str(target),
          '--lib', '-p', 'trnm-pon-node', '--message-format=json'], 'The actual original Cargo command differs')
    events = [json.loads(line) for line in (gate / cargo['stdout']['path']).read_bytes().splitlines()]
    need(events[-1].get('reason') == 'build-finished' and events[-1].get('success') is True,
         'The actual original Cargo event stream did not finish')
    compile_argv = [versions['rustc'], '--edition=2024', '-Dwarnings', '-C', 'debuginfo=0',
                    '-L', 'dependency=' + str(target / 'debug/deps')]
    for name in original_build.LIBRARIES:
        rows = [row for row in events if row.get('reason') == 'compiler-artifact'
                and row['target']['name'] == name and row['target']['kind'] == ['lib'] and not row['profile']['test']]
        need(len(rows) == 1 and rows[0]['fresh'] is False,
             'An original library was reused instead of being built fresh: ' + name)
        paths = [Path(path) for path in rows[0]['filenames'] if path.endswith('.rlib')]
        need(len(paths) == 1, 'An actual original library is ambiguous')
        exact(cargo_library(paths[0], target), reference['libraries'][name], 'An actual original library changed')
        if name == 'trnm_pon_node':
            exact(rows[0]['target']['src_path'], str(original_root / 'trillionnium/crates/trnm-pon-node/src/lib.rs'),
                  'The genuine original Node source was replaced')
            exact(rows[0]['features'], ['default'], 'The genuine original Node features changed')
        compile_argv += ['--extern', name + '=' + str(paths[0])]
    native_paths = sorted({path for row in events if row.get('reason') == 'build-script-executed'
                           for path in row['linked_paths']})
    for path in native_paths:
        need(path.startswith('native=') and Path(path[7:]).resolve(strict=True).is_relative_to(target),
             'An original native search path escaped the fresh target')
        compile_argv += ['-L', path]
    compile_argv += [str(original_build.REFERENCE), '-o', str(observer)]
    compiled = [row for row in commands if '--edition=2024' in row['argv']]
    need(len(compiled) == 1, 'Missing actual independent observer compiler invocation')
    exact(compiled[0]['argv'], compile_argv, 'The actual independent observer compiler command differs')
    for name, expected in reference['native_libraries'].items():
        exact(ordinary(target / name), expected, 'An actual original native library changed')
    return observer


def validate(gate, observed, original_root):
    gate, original_root = Path(gate), Path(original_root)
    expected_keys = {'schema', 'status', 'source_root', 'scope', 'native', 'builds', 'original_build',
        'unit_tests', 'sources', 'original_source', 'original', 'census', 'errors', 'error_census', 'common_input_identity',
        'commands', *qualify.TRUE_FLAGS, *qualify.FALSE_FLAGS}
    exact(sorted(observed), sorted(expected_keys), 'The complete typed transport qualification fields differ')
    exact(observed['schema'], 'trnm.generation-witness-owned-transport-qualification.v25.2', 'Wrong qualification schema')
    exact(observed['status'], 'OWNED_TYPED_UNIX_ORDINARY_AND_ERRORS_PASS', 'The complete ordinary and fixed error domains did not pass')
    exact(observed['scope'], 'ordinary-and-fourteen-owned-unix-errors', 'The qualified scope changed')
    exact(observed['source_root'], str(ROOT), 'The actual source root differs')
    for flag in qualify.TRUE_FLAGS:
        need(observed[flag] is True, 'A required actual observation is missing: ' + flag)
    for flag in qualify.FALSE_FLAGS:
        need(observed[flag] is False, 'The ordinary observation overstates its scope: ' + flag)
    sources = {str(path): observations.raw_identity(raw) for path, raw in qualify.qualification_sources().items()}
    exact(observed['sources'], sources, 'The complete current producer input roster changed')
    for name, expected in sources.items():
        path = Path(name)
        exact(ordinary(gate / 'source' / path.relative_to(ROOT)), expected,
              'A retained actual producer input changed')
    exact(original_build.original_snapshot(original_root), observed['original_source'],
          'The genuine original source changed')
    commands = gate_commands(gate, observed['commands'])
    builds = {backend: native_build(gate, backend, observed['builds'][backend])
              for backend in ('selfhost', 'direct')}
    observer = original_reference(gate, observed, commands, original_root)
    build_rows = [row for row in commands if 'hia.platform.generation_witness_owned_transport_v25.build' in row['argv']]
    need(len(build_rows) == 2, 'Missing both actual fresh native backend builds')
    for backend in ('selfhost', 'direct'):
        matches = [row for row in build_rows if row['argv'][-3] == backend]
        need(len(matches) == 1, 'An actual native build is missing or repeated')
        interpreter = python_command_interpreter(matches[0]['argv'])
        exact(matches[0]['argv'], [interpreter, '-B', '-m', 'hia.platform.generation_witness_owned_transport_v25.build',
            '--backend', backend, '--output', str(gate / (backend + '-build'))],
            'The actual native backend build command differs')
    common = gate / 'inputs'
    wanted = [[python_command_interpreter(commands[7]['argv']), '-B', '-m', 'unittest', '-v', qualify.UNIT_TEST],
              [str(observer), '--inputs', str(common)]]
    for backend in ('selfhost', 'direct'):
        for mode, suffix in (('--native', ''), ('--faults-native', '-errors')):
            wanted.append([str(observer), mode, str(gate / (backend + '-build/witness-owned-transport-v25.so')),
                observed['builds'][backend]['image']['sha256'], str(common), str(gate / (backend + suffix))])
    wanted += [[str(observer), '--original', str(common), str(gate / 'original')]]
    wanted += [[str(observer), '--faults-original', str(common), str(gate / 'original-errors')]]
    exact([row['argv'] for row in commands[7:]], wanted,
          'Actual native/original process order or no-feedback command inputs differ')
    unit_log = (gate / commands[7]['stderr']['path']).read_text()
    need(len(re.findall(r'^test_[^\n]+ \.\.\. ok$', unit_log, flags=re.MULTILINE)) == 5
         and re.search(r'\nRan 5 tests in [0-9.]+s\n\nOK\n\Z', unit_log) is not None,
         'The actual complete native terminal unit suite did not pass without skips')
    exact(observed['unit_tests'], {'module': qualify.UNIT_TEST, 'tests_run': 5, 'failures': 0, 'errors': 0, 'skips': 0},
          'The actual unit test roster differs')
    outputs = [{'inputs': 'PASS'}, observed['native']['selfhost'], observed['errors']['selfhost'],
               observed['native']['direct'], observed['errors']['direct'], observed['original'], observed['errors']['original']]
    for row, expected in zip(commands[8:], outputs):
        exact(json.loads((gate / row['stdout']['path']).read_bytes()), expected,
              'The actual independent process stdout differs from its recorded result')
    exact(qualify.directory_identity(common), observed['common_input_identity'], 'The common input bytes changed')
    exact(observations.validate_observations(gate, observed), observed['census'],
          'The actual complete native/original result census differs')
    exact(error_observations.validate_errors(gate, observed), observed['error_census'],
          'The actual complete native/original error and followup census differs')
    return {'builds': builds, 'census': observed['census'], 'error_census': observed['error_census'],
            'all_actual_native_objects_rechecked': 24,
            'actual_native_and_original_process_order_verified': True, 'new_native_calls_in_readback': 0}
