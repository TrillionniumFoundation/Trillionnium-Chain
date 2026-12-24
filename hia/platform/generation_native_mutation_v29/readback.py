"""Independently read actual mutation, native transport and original observations."""
import copy
import importlib
import json
import os
from pathlib import Path
import stat

from hia.platform.generation_native_mutation_v29.binding import ROOT, HERE, bind_sources, need
from hia.platform.generation_owned_mutation_v22.checkpoint_build import identity
from hia.platform.generation_native_mutation_v29.qualify import TRUE_FLAGS, FALSE_FLAGS
from hia.platform.generation_native_mutation_v29.build import V20_RENAMES, MUTATION_RENAMES
from hia.platform.generation_witness_native_stack_v27.binding import bind_sources as v27_bind_sources
from hia.platform.generation_witness_native_stack_v27.build import (
    NATIVE_OBJECTS as V27_OBJECTS, KEPT_TYPED, REMOVED_PQ, text_bytes)
from hia.platform.generation_witness_native_stack_v27.readback import (
    native_receipt, typed_dependency, cached_owner, physical_dependency,
    build_commands as witness_build_commands)
from hia.platform.generation_witness_native_stack_v27 import observations as witness_observations
from hia.platform.generation_witness_owned_transport_v25.readback import python_command_interpreter
from hia.tools import toolchain

PROFILE = Path('hia/platform/generation_native_mutation_v29')
V27_PROFILE = Path('hia/platform/generation_witness_native_stack_v27')
CHECKPOINT = Path('hia/platform/generation_owned_mutation_v22')
V20_OBJECTS = ('v11-carrier.o', 'v11-step-private.o', 'v11-snapshot-private.o',
               'frame-private.o', 'cleanup-private.o', 'callback-private.o', 'carrier.o')
V21_ROLES = ('frame', 'fence', 'step', 'replay_commit', 'owner', 'snapshot', 'append')
NATIVE_OBJECTS = tuple('v20-' + name for name in V20_OBJECTS) + tuple(
    'v27-' + name for name in V27_OBJECTS) + tuple(
    'v21-' + role + '-private.o' for role in V21_ROLES) + (
    'v21-carrier.o', 'checkpoint-private.o', 'coordinator-private.o',
    'checkpoint-carrier.o', 'mutation-carrier.o', 'factory-carrier.o')
PROVIDER_OBJECTS = ('provider-sqlite.o', 'provider-witness.o', 'provider-provider.o')
LINK_FLAGS = '-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--no-relax,-Bsymbolic-functions'


def exact(actual, expected, reason):
    if type(actual) is bytes or type(expected) is bytes:
        need(type(actual) is bytes and type(expected) is bytes and actual == expected, reason)
        return
    if type(actual) is frozenset or type(expected) is frozenset:
        need(type(actual) is frozenset and type(expected) is frozenset
             and all(type(name) is str for name in actual | expected)
             and actual == expected, reason)
        return
    if type(actual) is dict or type(expected) is dict:
        need(type(actual) is dict and type(expected) is dict
             and all(type(key) is str for key in (*actual, *expected))
             and actual.keys() == expected.keys(), reason)
        for key in expected:
            exact(actual[key], expected[key], reason)
        return
    if type(actual) in (list, tuple) or type(expected) in (list, tuple):
        need(type(actual) in (list, tuple) and type(expected) in (list, tuple)
             and len(actual) == len(expected), reason)
        for left, right in zip(actual, expected):
            exact(left, right, reason)
        return
    need(json.dumps(actual, sort_keys=True, allow_nan=False) ==
         json.dumps(expected, sort_keys=True, allow_nan=False), reason)


def file_identity(raw):
    path = Path(raw)
    info = path.lstat()
    need(path.is_absolute() and path.resolve(strict=True) == path
                   and stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                   'Ordinary canonical evidence file required: ' + str(path))
    return identity(path)


def cargo_library_identity(raw, target):
    """Cargo links a root rlib to its deps artifact inside the fresh target."""
    path, target = Path(raw), Path(target)
    need(path.is_absolute() and target.is_absolute()
                   and target.resolve(strict=True) == target
                   and path.resolve(strict=True) == path and path.is_relative_to(target)
                   and stat.S_ISREG(path.lstat().st_mode),
                   'Ordinary original library inside the fresh Cargo target required')
    return identity(path)


def build_commands(directory, commands, root):
    need(type(commands) is list and commands, 'Missing actual native command observations')
    for index, row in enumerate(commands):
        exact({key: row[key] for key in ('cwd', 'returncode', 'timed_out', 'timeout_seconds')},
              {'cwd': str(root), 'returncode': 0, 'timed_out': False, 'timeout_seconds': 60},
              'Actual native build command failed or changed scope')
        need(type(row['argv']) is list and row['argv']
                       and all(type(value) is str for value in row['argv']), 'Invalid actual native command')
        prefix = 'command-' + str(index).zfill(3)
        file_identity(directory / (prefix + '.stdin.raw'))
        for stream in ('stdout', 'stderr'):
            name = prefix + '.' + stream + '.raw'
            exact(row[stream], {'path': name, **file_identity(directory / name)},
                  'Actual native build stream identity changed')
        need(not any('__wrap' in value or '--wrap=' in value or 'test-close-wrapper' in value
                               for value in row['argv']), 'Production image contains test fault injection')


def check_build(gate, backend, expected, root):
    toolchain.pinned_toolchain()
    from hia.platform.generation_witness_constructor_v17.link_readback import check_object
    from hia.platform.generation_sqlite_fenced_prepare_v21.link_readback import check_carrier
    from hia.platform.generation_sqlite_owner_v2.link_readback import Image, check_linked_provider
    directory = gate / (backend + '-build')
    exact(sorted(expected), ['image', 'native_object_count', 'provider_object_count', 'receipt'],
          'The actual qualified build fields differ')
    exact([expected['native_object_count'], expected['provider_object_count']], [33, 3],
          'The actual qualified object census differs')
    exact(file_identity(directory / 'build.json'), expected['receipt'], 'Actual full build receipt changed')
    build = json.loads((directory / 'build.json').read_bytes())
    required = {'schema': 'trnm.generation-native-mutation-build.v29',
        'status': 'NATIVE_MUTATION_EMITTED_NOT_EXECUTED', 'backend': backend,
        'native_object_count': 33, 'provider_object_count': 3, 'source_interval_unchanged': True,
        'same_image_native_pq': True, 'same_image_fenced_prepare': True, 'same_image_physical_checkpoint': True,
        'same_image_typed_transport': True, 'same_image_direct_linux_io': True,
        'original_mutation_program_preserved': True, 'factory_descriptor_bytes': 32,
        'host_physical_callback_used': False, 'host_physical_callback_functions': 0,
        'native_constructor_execution_qualified': False, 'native_mutation_execution_qualified': False,
        'runtime_c_carrier': False, 'host_business_decision_proxy': False, 'host_crypto_callback_used': False,
        'whole_chain_native': False, 'production_activation': False}
    exact({key: build[key] for key in required}, required, 'Complete native build scope differs')
    image = directory / 'generation-native-mutation-v29.so'
    exact(build['image'], str(image), 'Actual complete native image path differs')
    exact(file_identity(image), expected['image'], 'Executed complete native image changed')
    exact(build['image_identity'], expected['image'], 'Complete native image receipt differs')
    exact(sorted(build['dependency_objects']), sorted(NATIVE_OBJECTS), 'Actual native object roster differs')
    exact(sorted(build['provider_objects']), sorted(PROVIDER_OBJECTS), 'Actual provider object roster differs')
    exact(sorted(build['linked_machine_readback']), sorted(NATIVE_OBJECTS), 'Incomplete native linked-text roster')
    for group in ('dependency_objects', 'provider_objects'):
        for name, value in build[group].items():
            exact(file_identity(directory / name), value, 'Actual linked object changed: ' + name)
    permitted = {'trnm_task_provider', 'trnm_task_provider_new', 'trnm_task_provider_reset', 'trnm_task_provider_free'}
    for name in NATIVE_OBJECTS:
        for symbols in Image((directory / name).read_bytes(), 1).tables.values():
            permitted.update(symbol for symbol, info, section, address, size in symbols if section)
    raw_image = image.read_bytes()
    for name in NATIVE_OBJECTS:
        row, raw = build['linked_machine_readback'][name], (directory / name).read_bytes()
        if name == 'v21-carrier.o':
            wanted = {'anchor': 'trnm_generation_sqlite_fenced_prepare_v21',
                      **check_carrier(raw_image, raw, observed=False)}
        else:
            wanted = check_object(raw_image, raw, row['anchor'], permitted)
        exact(row, wanted, 'Actual complete native text/relocation readback changed: ' + name)
    actual_provider = check_linked_provider(raw_image,
        (directory / 'provider-provider.o').read_bytes(), (directory / 'provider-witness.o').read_bytes(),
        (directory / 'provider-sqlite.o').read_bytes())
    exact(build['sqlite_direct_targets'], actual_provider, 'Actual SQLite direct targets changed')
    wanted_exports = json.loads((root / PROFILE / 'exports.json').read_bytes())
    exports = sorted(set(wanted_exports['pq_auth']) | set(wanted_exports['composition']))
    need(len(exports) == 62 and not any(name.startswith('trnm_test') for name in exports),
                   'Unreviewed public mutation export roster')
    exact(build['public_exports'], exports, 'Actual public export roster differs')
    build_commands(directory, build['commands'], root)
    links = [row['argv'] for row in build['commands'] if '-shared' in row['argv']]
    exact(links, [['/usr/bin/cc', '-shared', LINK_FLAGS,
        '-Wl,--version-script=' + str(root / PROFILE / 'exports.map'),
        *(str(directory / name) for name in NATIVE_OBJECTS + PROVIDER_OBJECTS),
        '-lm', '-ldl', '-lpthread', '-o', str(image)]], 'Actual unwrapped production link differs')
    indexes = [index for index, row in enumerate(build['commands'])
               if row['argv'] == ['/usr/bin/nm', '-D', '--defined-only', str(image)]]
    need(len(indexes) == 1, 'Missing actual complete native export observation')
    raw = (directory / ('command-' + str(indexes[0]).zfill(3) + '.stdout.raw')).read_text()
    exact(sorted(line.split()[-1] for line in raw.splitlines() if line.strip()), exports,
          'Actual linked public symbols differ')
    for role in ('checkpoint', 'mutation', 'factory'):
        row = build['carriers'][role]
        need(row['actual_native_carrier_linked'] is True and row['assembler_reference_linked'] is False
                       and row['native_execution']['status'] == 'PASS'
                       and row['native_execution']['actual_native_emission'] is True
                       and row['native_execution']['sealed_memfd'] is True
                       and row['native_build']['ok'] is True
                       and row['native_build']['claims']['fallback_used'] is False,
                       'Actual emitted native calling layer evidence is missing')
    for role, path in (('owned', directory / 'native-owned-dependency/build.json'),
                       ('fenced_prepare', directory / 'native-fenced-prepare-dependency/build.json'),
                       ('native_witness', directory / 'native-witness-stack-dependency/build.json')):
        exact(file_identity(path), build['dependency_builds'][role], 'Actual predecessor build receipt changed')
    check_sources_and_dependencies(directory, backend, build, root)
    return build


def gate_commands(gate, rows, root):
    need(type(rows) is list and len(rows) == 20, 'Actual isolated mutation command census differs')
    for index, row in enumerate(rows):
        exact({key: row[key] for key in ('cwd', 'returncode', 'timed_out')},
              {'cwd': str(root), 'returncode': 0, 'timed_out': False}, 'Actual mutation command did not finish normally')
        exact(json.loads((gate / 'commands' / (str(index).zfill(3) + '.json')).read_bytes()), row,
              'Retained mutation command record differs')
        for stream in ('stdout', 'stderr'):
            name = 'commands/' + str(index).zfill(3) + '.' + stream + '.raw'
            exact(row[stream], {'path': name, **file_identity(gate / name)},
                  'Actual mutation command stream changed')
    return rows


def original_build(gate, value, commands, root, original_root):
    from hia.platform.generation_native_mutation_v29.original_build import LIBRARIES
    reference = value['original_build']
    need(reference['original_implementation_modified'] is False,
         'The genuine original implementation was modified')
    need(len(reference['native_libraries']) == 3,
         'The original three static library artifacts are incomplete')
    for flag in ('fresh_locked_offline_original_build', 'candidate_and_original_run_in_separate_processes',
                 'original_prepare_process_receives_no_candidate_image_or_observation'):
        need(reference[flag] is True, 'Missing genuine independent original build evidence')
    exact(reference['source'], value['original_source'], 'Actual original compile tree differs from its source interval')
    exact(sorted(reference['libraries']), sorted(LIBRARIES), 'Original library roster differs')
    target, observer = gate / 'original-cargo-target', gate / 'original-node-native-mutation-reference'
    exact(file_identity(observer), reference['observer'], 'Actual independent observer executable changed')
    exact(file_identity(root / 'hia/tests/rust_generation_native_mutation_v29_reference.rs'),
          reference['observer_source'], 'Actual original observer source changed')
    versions = {}
    for role, suffix in (('rustc', ['--version', '--verbose']), ('cargo', ['--version'])):
        found = [row for row in commands if row['argv'][1:] == suffix]
        need(len(found) == 1, 'Missing actual selected original compiler version')
        row = found[0]
        exact(file_identity(Path(row['argv'][0])), reference[role], 'Selected original compiler identity differs')
        version = (gate / row['stdout']['path']).read_text()
        exact(version, reference[role + '_version'], 'Actual original compiler version output changed')
        need(version.split()[1] == '1.95.0', 'Wrong original Rust/Cargo version')
        versions[role] = row['argv'][0]
    found = [row for row in commands if len(row['argv']) > 1 and row['argv'][1] == 'build']
    need(len(found) == 1, 'Missing fresh original Node Cargo compilation')
    cargo = found[0]
    exact(cargo['argv'], [versions['cargo'], 'build', '--locked', '--offline', '--manifest-path',
          str(original_root / 'trillionnium/Cargo.toml'), '--target-dir', str(target),
          '--lib', '-p', 'trnm-pon-node', '--message-format=json'], 'Actual original Node build command differs')
    events = [json.loads(line) for line in (gate / cargo['stdout']['path']).read_bytes().splitlines()]
    need(events[-1].get('reason') == 'build-finished' and events[-1].get('success') is True,
                   'Actual original Cargo event stream did not finish')
    compile_argv = [versions['rustc'], '--edition=2024', '-Dwarnings', '-C', 'debuginfo=0',
                    '-L', 'dependency=' + str(target / 'debug/deps')]
    for name in LIBRARIES:
        rows = [row for row in events if row.get('reason') == 'compiler-artifact'
                and row['target']['name'] == name and row['target']['kind'] == ['lib'] and not row['profile']['test']]
        need(len(rows) == 1 and rows[0]['fresh'] is False, 'Actual original library was not built fresh: ' + name)
        paths = [Path(path) for path in rows[0]['filenames'] if path.endswith('.rlib')]
        need(len(paths) == 1 and paths[0].resolve(strict=True).is_relative_to(target),
                       'Actual original library escaped the fresh target')
        exact(cargo_library_identity(paths[0], target), reference['libraries'][name],
              'Actual original library changed: ' + name)
        if name == 'trnm_pon_node':
            exact(rows[0]['target']['src_path'], str(original_root / 'trillionnium/crates/trnm-pon-node/src/lib.rs'),
                  'Wrong original Node source')
            exact(rows[0]['features'], ['default'], 'Wrong original Node feature graph')
        compile_argv += ['--extern', name + '=' + str(paths[0])]
    native_paths = sorted({path for row in events if row.get('reason') == 'build-script-executed'
                           for path in row['linked_paths']})
    for path in native_paths:
        need(path.startswith('native=') and Path(path[7:]).resolve(strict=True).is_relative_to(target),
                       'Original native search path escaped the fresh target')
        compile_argv += ['-L', path]
    compile_argv += [str(root / 'hia/tests/rust_generation_native_mutation_v29_reference.rs'), '-o', str(observer)]
    compiled = [row for row in commands if '--edition=2024' in row['argv']]
    need(len(compiled) == 1, 'Missing actual independent observer compiler invocation')
    exact(compiled[0]['argv'], compile_argv, 'Actual independent observer build command differs')
    for name, expected in reference['native_libraries'].items():
        exact(file_identity(target / name), expected, 'Actual bundled original native library changed')
    return observer


def validate(gate, observed, original_root, *, producer_root=ROOT):
    root, gate, original_root = Path(producer_root), Path(gate), Path(original_root)
    module = importlib.import_module('hia.platform.generation_native_mutation_v29.qualify')
    reader = importlib.import_module('hia.platform.generation_native_mutation_v29.observations')
    error_reader = importlib.import_module('hia.platform.generation_native_mutation_v29.error_observations')
    expected_keys = {'schema', 'status', 'source_root', 'native', 'candidate_inspections', 'original',
                     'builds', 'original_build', 'common_input_identity', 'census', 'sources',
                     'original_source', 'commands', 'factory_ownership',
                     'factory_ownership_census', 'errors', 'error_inspections', 'error_census',
                     *TRUE_FLAGS, *FALSE_FLAGS}
    exact(sorted(observed), sorted(expected_keys), 'Complete mutation qualification schema keys differ')
    exact(observed['schema'], 'trnm.generation-native-mutation-qualification.v29', 'Wrong mutation gate schema')
    exact(observed['status'], 'NATIVE_MUTATION_DOMAIN_PASS', 'Fresh owned mutation matrix did not pass')
    exact(observed['source_root'], str(root), 'Actual qualified producer root differs')
    for flag in TRUE_FLAGS:
        need(observed[flag] is True, 'Missing actual complete mutation observation: ' + flag)
    for flag in FALSE_FLAGS:
        need(observed[flag] is False, 'Mutation observation overstates its scope: ' + flag)
    sources = {str(path): identity(path) for path in module.qualification_sources()}
    exact(observed['sources'], sources, 'The complete mutation producer inputs changed')
    capsule = {str(Path(name).relative_to(root)): value for name, value in sources.items()}
    exact(module.directory_identity(gate / 'source'), capsule,
          'The retained mutation producer source capsule differs')
    exact(module.original_snapshot(original_root), observed['original_source'], 'Independent original source changed')
    commands = gate_commands(gate, observed['commands'], root)
    exact(commands[0]['argv'], ['bash', str(root / 'scripts/project-preflight.sh')], 'Missing original preflight')
    builds = {backend: check_build(gate, backend, observed['builds'][backend], root)
              for backend in ('selfhost', 'direct')}
    observer = original_build(gate, observed, commands, root, original_root)
    build_rows = [row for row in commands if 'hia.platform.generation_native_mutation_v29.build' in row['argv']]
    need(len(build_rows) == 2, 'Missing independent actual native backend builds')
    for backend in ('selfhost', 'direct'):
        rows = [row for row in build_rows if row['argv'][-3] == backend]
        need(len(rows) == 1, 'Actual native backend command is missing or repeated')
        interpreter = python_command_interpreter(rows[0]['argv'])
        exact(rows[0]['argv'], [interpreter, '-B', '-m', 'hia.platform.generation_native_mutation_v29.build',
              '--backend', backend, '--output', str(gate / (backend + '-build'))], 'Actual native backend command differs')
    common = gate / 'inputs'
    actual = [commands[index]['argv'] for index in range(7, 20)]
    wanted = [[str(observer), '--inputs', str(common)]]
    wanted += [[str(observer), '--native', str(gate / (backend + '-build/generation-native-mutation-v29.so')),
                builds[backend]['image_identity']['sha256'], str(common), str(gate / backend)]
               for backend in ('selfhost', 'direct')]
    wanted += [[str(observer), '--faults-native',
                str(gate / (backend + '-build/generation-native-mutation-v29.so')),
                builds[backend]['image_identity']['sha256'], str(common), str(gate / (backend + '-errors'))]
               for backend in ('selfhost', 'direct')]
    wanted += [[str(observer), '--factory-ownership',
                str(gate / (backend + '-build/generation-native-mutation-v29.so')),
                builds[backend]['image_identity']['sha256'], str(common),
                str(gate / (backend + '-factory-ownership'))]
               for backend in ('selfhost', 'direct')]
    wanted += [[str(observer), '--original', str(common), str(gate / 'original')]]
    wanted += [[str(observer), '--faults-original', str(common), str(gate / 'original-errors')]]
    wanted += [[str(observer), '--inspect-candidate', str(common), str(gate / backend),
                str(gate / (backend + '-inspection'))] for backend in ('selfhost', 'direct')]
    wanted += [[str(observer), '--inspect-errors', str(common), str(gate / (backend + '-errors')),
                str(gate / (backend + '-error-inspection'))] for backend in ('selfhost', 'direct')]
    exact(actual, wanted, 'Actual native/original/inspection order or no-feedback inputs differ')
    outputs = [json.loads((common / 'inputs.json').read_bytes()), observed['native']['selfhost'],
               observed['native']['direct'], observed['errors']['selfhost'], observed['errors']['direct'],
               observed['factory_ownership']['selfhost'],
               observed['factory_ownership']['direct'], observed['original'],
               observed['errors']['original'],
               observed['candidate_inspections']['selfhost'],
               observed['candidate_inspections']['direct'],
               observed['error_inspections']['selfhost'], observed['error_inspections']['direct']]
    for row, expected in zip(commands[7:20], outputs):
        exact(json.loads((gate / row['stdout']['path']).read_bytes()), expected,
              'Actual isolated observer output differs from retained qualification result')
    exact(module.directory_identity(common), observed['common_input_identity'], 'Common initial inputs changed')
    exact(reader.validate_observations(gate, observed), observed['census'],
          'Retained actual native/public/original census or complete comparison differs')
    exact(reader.validate_factory_ownership(gate, observed), observed['factory_ownership_census'],
          'The actual four factory ownership controls or complete FD lifecycle differ')
    exact(error_reader.validate_error_observations(gate, observed), observed['error_census'],
          'The actual six mutation errors or complete physical/public comparison differs')
    return {'builds': builds, 'census': observed['census'],
            'factory_ownership_census': observed['factory_ownership_census'],
            'error_census': observed['error_census'],
            'all_actual_native_objects_rechecked': 66,
            'all_actual_provider_objects_rechecked': 6,
            'actual_native_and_original_process_order_verified': True,
            'new_native_calls_in_readback': 0}


def v27_dependency(directory, backend, expected):
    toolchain.pinned_toolchain()
    from hia.platform.generation_witness_constructor_v17.link_readback import check_object
    from hepta.object_symbols import inspect_object_symbols
    exact(file_identity(directory / 'build.json'), expected['receipt'], 'The actual composite receipt changed')
    built = witness_observations.read_json(directory / 'build.json')
    required = {'schema': 'trnm.generation-witness-native-stack-build.v27',
        'status': 'NATIVE_STACK_EMITTED_NOT_EXECUTED', 'backend': backend,
        'native_object_count': 13, 'source_interval_unchanged': True,
        'runtime_c_carrier': False, 'host_crypto_callback': False, 'host_physical_callback': False,
        'owned_transport_execution_qualified': False, 'actual_socket_outcomes_qualified': False,
        'deadline_performance_closed': False, 'whole_chain_native': False, 'production_activation': False,
        'v24_signing_cache_integrated': True, 'direct_linux_physical_integrated': True,
        'physical_results_classified_in_hia': True, 'terminal_priority_in_hia': True,
        'same_image_v24_native_pq': True, 'same_image_frozen_request_authentication': True}
    exact({key: built[key] for key in required}, required, 'Native composition scope differs')
    exact(built['excluded_frozen_pq_objects'], list(REMOVED_PQ), 'Frozen PQ replacement roster differs')
    sources = {str(path): witness_observations.raw_identity(raw) for path, raw in v27_bind_sources().items()}
    exact(built['sources'], sources, 'Complete composite source roster differs')
    image = directory / 'witness-native-stack-v27.so'
    exact(built['image'], str(image), 'Composite image path differs')
    exact(file_identity(image), expected['image'], 'Executed native composite image changed')
    exact(built['image_identity'], expected['image'], 'Composite image identity differs')
    exact(expected['native_object_count'], 13, 'Qualified native object census differs')
    exact(sorted(built['dependency_objects']), sorted(V27_OBJECTS), 'Thirteen-object roster differs')
    exact(sorted(built['linked_machine_readback']), sorted(V27_OBJECTS), 'Full-text roster differs')
    permitted = set()
    for name in V27_OBJECTS:
        path = directory / name
        exact(file_identity(path), built['dependency_objects'][name], 'Actual native object changed: ' + name)
        permitted.update(inspect_object_symbols(path.read_bytes(), 'ELF64', 62)['defined'])
    for name in V27_OBJECTS:
        row = built['linked_machine_readback'][name]
        exact(check_object(image.read_bytes(), (directory / name).read_bytes(), row['anchor'], permitted),
              row, 'Complete composite instructions or relocations differ: ' + name)
    exports = witness_observations.read_json(ROOT / V27_PROFILE / 'exports.json')
    wanted = sorted(set(exports['pq_auth']) | set(exports['owned_transport']) | set(exports['linux_io']))
    need(len(wanted) == 68 and not any('trnm_test' in name for name in wanted),
         'Composite public export roster differs')
    exact(built['public_exports'], wanted, 'Composite recorded exports differ')
    witness_build_commands(directory, built['commands'])
    typed = directory / 'native-v25-dependency'
    previous = witness_observations.read_json(typed / 'build.json')
    previous = typed_dependency(typed, backend, {'receipt': built['typed_dependency_build'],
                                                'image': previous['image_identity']})
    for name in KEPT_TYPED:
        target = 'typed-' + name
        exact(file_identity(typed / name), file_identity(directory / target), 'Typed native object substitution')
        exact(built['linked_machine_readback'][target]['anchor'],
              previous['linked_machine_readback'][name]['anchor'], 'Typed link anchor differs')
    owner_dir = directory / 'native-v24-owner'
    owner = cached_owner(owner_dir, backend, built['cached_owner_build'])
    exact(owner['emitted_object'], file_identity(directory / 'cached-owned.o'), 'Cached owner copy differs')
    exact(built['linked_machine_readback']['cached-owned.o']['anchor'],
          'trnm_pq_seed_copy', 'Cached owner link anchor differs')
    expected_commands = [
        ['bash', str(ROOT / 'scripts/project-preflight.sh')],
        [python_command_interpreter(built['commands'][1]['argv']), '-I', '-S', '-B',
         str(ROOT / 'hia/platform/pq_sign_matrix_cache_v24/authoring/derive_cache.py'), '--check']]
    exact(sorted(built['cache_units']), ['auth', 'profile', 'verify'], 'Cached core roster differs')
    for role, source, anchor in (
        ('auth', ROOT / 'hia/platform/pq_sign_matrix_cache_v24/auth.hepta', 'trnm_pq_auth_private'),
        ('verify', ROOT / 'hia/src/crypto/pq_auth_verify.hepta', 'trnm_pq_verify_private'),
        ('profile', ROOT / 'hia/src/crypto/pq_profile_auth.hepta', 'trnm_pq_profile_private')):
        raw, private = directory / ('cached-' + role + '.o'), directory / ('cached-' + role + '-private.o')
        unit = built['cache_units'][role]
        exact(unit['source'], source.relative_to(ROOT).as_posix(), 'Actual cached core source differs')
        exact(file_identity(raw), unit['raw_object'], 'Actual raw cached core differs')
        exact(file_identity(private), unit['private_object'], 'Actual private cached core differs')
        exact(unit['anchor'], anchor, 'Cached private symbol differs')
        need(unit['private_rename_text_equal'] is True, 'Private cached core lacks instruction binding')
        program = native_receipt(source, raw, unit['receipt'], backend, 'object')
        exact(unit['functions'], len(program['functions']), 'Cached function census differs')
        exact(unit['ops'], sum(len(b['ops']) for f in program['functions'] for b in f['blocks']),
              'Cached instruction census differs')
        symbols = inspect_object_symbols(raw.read_bytes(), 'ELF64', 62)
        rebound = inspect_object_symbols(private.read_bytes(), 'ELF64', 62)
        need('f0' in symbols['defined'] and rebound == {**symbols, 'defined': frozenset({anchor})},
             'Cached symbol binding or imports differ')
        exact(text_bytes(raw), text_bytes(private), 'Private cached binding changed instructions')
        exact(built['linked_machine_readback'][private.name]['anchor'], anchor, 'Cached link anchor differs')
        expected_commands.append(['/usr/bin/objcopy', '--redefine-sym', 'f0=' + anchor,
            *['--localize-symbol=' + name for name in sorted(symbols['defined'] - {'f0'})], str(raw), str(private)])
    exact([built['cache_units']['auth']['functions'], built['cache_units']['auth']['ops']],
          [127, 7435], 'Complete cached authentication core differs')
    physical = physical_dependency(directory / 'native-v26-dependency' / backend, backend,
                                   built['physical_dependency_build'])
    exact(file_identity(directory / 'linux-io.o'), physical['emitted_object'], 'Physical object copy differs')
    exact(built['linked_machine_readback']['linux-io.o']['anchor'],
          'trnm_witness_linux_io_v26_new', 'Physical link anchor differs')
    expected_commands += [
        ['/usr/bin/cc', '-shared', LINK_FLAGS, '-Wl,--version-script=' + str(ROOT / V27_PROFILE / 'exports.map'),
         *(str(directory / name) for name in V27_OBJECTS), '-o', str(image)],
        ['/usr/bin/nm', '-D', '--defined-only', str(image)]]
    exact([row['argv'] for row in built['commands']], expected_commands,
          'Actual composite command roster or native link differs')
    for index in range(len(expected_commands)):
        exact((directory / f'command-{index:03}.stdin.raw').read_bytes(), b'',
              'Unexpected composite build stdin')
    exact(sorted(line.split()[-1] for line in
          (directory / 'command-006.stdout.raw').read_text().splitlines() if line.strip()),
          wanted, 'Actual composite exported symbols differ')
    return built

def private_unit(source, raw, private, receipt, anchor, backend):
    """Check source/Core, the actual object, and its complete private binding."""
    from hepta.object_symbols import inspect_object_symbols
    program = native_receipt(source, raw, receipt, backend, 'object')
    symbols = inspect_object_symbols(raw.read_bytes(), 'ELF64', 62)
    rebound = inspect_object_symbols(private.read_bytes(), 'ELF64', 62)
    need('f0' in symbols['defined'], 'The actual unit lost its borrowed native entry')
    exact(rebound, {**symbols, 'defined': frozenset({anchor})},
          'An actual private native symbol binding changed')
    exact(text_bytes(raw), text_bytes(private), 'Private binding changed actual instructions')
    return program


def check_rebinding(source, target, mapping, row):
    from hepta.object_symbols import inspect_object_symbols
    before = inspect_object_symbols(source.read_bytes(), 'ELF64', 62)
    selected = {name: value for name, value in mapping.items()
                if name in before['defined'] | before['undefined']}
    need(selected, 'The declared private rebinding has no actual target')
    expected = dict(before)
    for kind in ('defined', 'undefined'):
        expected[kind] = frozenset(selected.get(name, name) for name in before[kind])
    exact(inspect_object_symbols(target.read_bytes(), 'ELF64', 62), expected,
          'The complete actual symbol rebinding differs')
    exact(text_bytes(source), text_bytes(target), 'A private rebinding changed instruction bytes')
    exact(row, {'source': source.name, 'source_identity': file_identity(source),
                'target_identity': file_identity(target), 'mapping': selected,
                'complete_instruction_bytes_unchanged': True},
          'The actual private symbol rebinding record differs')
    return ['/usr/bin/objcopy',
            *['--redefine-sym=' + name + '=' + value for name, value in selected.items()],
            str(source), str(target)]


def check_sources_and_dependencies(directory, backend, built, root):
    """Bind every retained object to the fresh dependency that produced it."""
    from hepta.object_symbols import inspect_object_symbols
    from hia.platform.generation_native_mutation_v29.build import EXCLUDED_WITNESS
    from hia.platform.generation_sqlite_fenced_prepare_v21.build import UNITS as PREPARE_UNITS
    from hia.platform.task_kernel.readback_provider import Reader, check_provider

    sources = {str(path): file_identity(path) for path in bind_sources()}
    exact(built['sources'], sources, 'The complete actual mutation build input roster differs')
    exact(built['excluded_uncached_witness_objects'], sorted(EXCLUDED_WITNESS),
          'The old uncached Witness replacement roster differs')
    exact(sorted(built['symbol_rebindings']),
          ['checkpoint-carrier.o', 'mutation-carrier.o', 'v20-carrier.o'],
          'The private symbol rebinding roster differs')
    expected_commands = [['bash', str(root / 'scripts/project-preflight.sh')]]

    owned_dir = directory / 'native-owned-dependency'
    owned = json.loads((owned_dir / 'build.json').read_bytes())
    need(owned['status'] == 'NATIVE_COMPOSITION_EMITTED_NOT_EXECUTED'
         and owned['source_interval_unchanged'] is True
         and owned['fresh_native_dependencies'] is True
         and owned['test_fault_wrapper_linked'] is False
         and owned['backend'] == backend
         and owned['native_object_count'] == 16
         and owned['provider_object_count'] == 3,
         'The actual owned generation dependency is incomplete')
    need(set(owned['dependency_objects']) == set(V20_OBJECTS) | EXCLUDED_WITNESS,
         'The complete owned dependency object roster differs')
    for name, recorded in owned['sources'].items():
        exact(file_identity(name), recorded, 'An actual owned dependency source changed')
        capsule = owned['source_capsule'][name]
        rel = Path(capsule['path'])
        need(not rel.is_absolute() and '..' not in rel.parts,
             'The owned source capsule escaped its build')
        exact(file_identity(owned_dir / rel), recorded, 'A retained actual owned source changed')
    for name in V20_OBJECTS:
        source, target = owned_dir / name, directory / ('v20-' + name)
        exact(file_identity(source), owned['dependency_objects'][name],
              'A retained original generation object changed')
        if name == 'carrier.o':
            expected_commands.append(check_rebinding(source, target, V20_RENAMES,
                                      built['symbol_rebindings'][target.name]))
        else:
            exact(file_identity(target), file_identity(source),
                  'A retained generation object was substituted')
        exact(built['linked_machine_readback'][target.name]['anchor'],
              owned['linked_machine_readback'][name]['anchor'],
              'The retained original generation entry differs')
    for role, source, anchor in (
        ('frame', root / 'hia/platform/generation_sqlite_readback_owned_witness_v18/frame.hepta',
         'trnm_generation_owned_witness_v18_frame'),
        ('cleanup', root / 'hia/platform/generation_sqlite_readback_recoverable_owner_v20/cleanup.hepta',
         'trnm_generation_recoverable_owner_v20_cleanup'),
        ('callback', root / 'hia/platform/generation_sqlite_readback_native_current_v14/callback.hepta',
         'trnm_generation_native_current_v14_callback')):
        row = owned['units'][role]
        raw, private = owned_dir / (role + '.o'), owned_dir / (role + '-private.o')
        program = private_unit(source, raw, private, row['receipt'], anchor, backend)
        exact(row['raw'], file_identity(raw), 'An owned raw unit changed')
        exact(row['private'], file_identity(private), 'An owned private unit changed')
        exact(row['functions'], len(program['functions']), 'An owned unit function census differs')
        need(row['private_rename_text_equal'] is True and row['anchor'] == anchor,
             'The owned private entry binding differs')
    carrier = owned['carrier']
    native_receipt(root / 'hia/platform/generation_sqlite_readback_recoverable_owner_v20/carrier_emitter.hepta',
                   owned_dir / 'carrier-emitter.so', carrier['native_build'], backend, 'shared')
    need(carrier['actual_native_carrier_linked'] is True
         and carrier['assembler_reference_linked'] is False
         and carrier['native_execution']['actual_native_emission'] is True
         and carrier['native_execution']['sealed_memfd'] is True,
         'The actual owned calling layer was substituted')
    exact(file_identity(owned_dir / 'carrier.o')['sha256'], carrier['authoring']['object_sha256'],
          'The actual owned calling layer differs from its source derivation')
    check_provider(Reader().read, owned_dir / 'provider', root)
    for name in PROVIDER_OBJECTS:
        source, target = owned_dir / name, directory / name
        exact(file_identity(source), owned['provider_objects'][name],
              'The actual original provider object changed')
        exact(file_identity(target), file_identity(source), 'A copied provider object was substituted')

    witness_dir = directory / 'native-witness-stack-dependency'
    witness_record = json.loads((witness_dir / 'build.json').read_bytes())
    witness = v27_dependency(witness_dir, backend, {
        'receipt': built['dependency_builds']['native_witness'],
        'image': witness_record['image_identity'], 'native_object_count': 13})
    for name in V27_OBJECTS:
        target = directory / ('v27-' + name)
        exact(file_identity(target), file_identity(witness_dir / name),
              'The complete native Witness stack object was substituted')
        exact(built['linked_machine_readback'][target.name]['anchor'],
              witness['linked_machine_readback'][name]['anchor'],
              'The same-image native Witness entry differs')

    prepare_dir = directory / 'native-fenced-prepare-dependency'
    prepared = json.loads((prepare_dir / 'build.json').read_bytes())
    need(prepared['schema'] == 'trnm.hia.generation-fenced-prepare-linked.v21'
         and prepared['status'] == 'PASS' and prepared['backend'] == backend
         and prepared['observed'] is False and prepared['physical_held_snapshot_fence'] is True
         and prepared['held_write_transaction'] is True and prepared['runtime_c_carrier'] is False
         and prepared['runtime_rust_sqlite_transaction_carrier'] is False,
         'The actual held SQLite prepare dependency differs')
    exact(sorted(prepared['units']), sorted(V21_ROLES), 'The seven held prepare units differ')
    for name, sha in prepared['sources'].items():
        exact(file_identity(name)['sha256'], sha, 'An actual held prepare source changed')
    for role in V21_ROLES:
        row = prepared['units'][role]
        source = root / 'hia' / PREPARE_UNITS[role]
        raw, private = prepare_dir / (role + '.o'), prepare_dir / (role + '-private.o')
        anchor = ('trnm_generation_fenced_prepare_v21_' if role in ('frame', 'fence')
                  else 'trnm_generation_prepare_v12_') + role
        program = private_unit(source, raw, private, row['receipt'], anchor, backend)
        exact(row['symbol'], anchor, 'A held prepare symbol differs')
        exact(row['private_sha256'], file_identity(private)['sha256'], 'A held prepare object changed')
        exact(row['functions'], len(program['functions']), 'A held prepare function census differs')
        exact(row['operations'], sum(len(b['ops']) for f in program['functions'] for b in f['blocks']),
              'A held prepare operation census differs')
        exact(file_identity(directory / ('v21-' + role + '-private.o')), file_identity(private),
              'A held prepare object was substituted')
    exact(file_identity(directory / 'v21-carrier.o'), file_identity(prepare_dir / 'carrier.o'),
          'The held prepare calling layer was substituted')
    emitted = prepared['carrier_emitter']
    native_receipt(root / 'hia/platform/generation_sqlite_fenced_prepare_v21/carrier_emitter.hepta',
                   prepare_dir / 'carrier-emitter.so', emitted['receipt'], backend, 'shared')
    need(emitted['actual_native_execution'] is True and emitted['reference_object_linked'] is False,
         'The actual held prepare carrier was replaced by its assembler reference')
    need(emitted['native_execution']['status'] == 'PASS'
         and emitted['native_execution']['host_compiler_modules_loaded'] == []
         and emitted['native_execution']['input_and_output_guards'] is True,
         'The actual held prepare carrier emission is incomplete')
    actual_carrier = file_identity(prepare_dir / 'carrier.o')
    exact(actual_carrier, file_identity(prepare_dir / 'carrier-reference.o'),
          'The actual held prepare emission differs from independent assembly')
    exact(actual_carrier, {'bytes': emitted['authoring']['object_bytes'],
                           'sha256': emitted['authoring']['object_sha256']},
          'The complete held prepare carrier differs from its reviewed derivation')
    for field in ('emitted_object_sha256', 'reference_object_sha256'):
        exact(emitted[field], actual_carrier['sha256'], 'A held prepare carrier identity differs')
    emission_names = ('check-carrier-authoring', 'execute-native-carrier-emitter',
                      'independent-assembler-reference', 'inspect-carrier-relocations',
                      'inspect-carrier-instructions')
    exact([stage['name'] for stage in prepared['stages']
           if not stage['name'].startswith('platform-')], list(emission_names),
          'The actual held prepare emission stage roster differs')
    for stage in prepared['stages']:
        platform_stage = stage['name'].startswith('platform-')
        if platform_stage:
            need(stage['returncode'] == 0 and stage['timed_out'] is False
                 and stage['timeout_seconds'] == 40, 'An actual held prepare build stage failed')
        else:
            need(stage['exit_code'] == 0 and not stage.get('timed_out', False),
                 'An actual held prepare emitter stage failed')
        need(not any('--wrap=' in arg or '__wrap' in arg for arg in stage['argv']),
             'The actual held prepare contains a substituted wrapper')
        for stream in ('stdout', 'stderr'):
            suffix = '.' + stream + ('.raw' if platform_stage else '')
            exact(file_identity(prepare_dir / (stage['name'] + suffix))['sha256'],
                  stage[stream + '_sha256'], 'A held prepare build stage stream changed')
        if not platform_stage:
            if stage['name'] == 'execute-native-carrier-emitter':
                raw = prepare_dir / (stage['name'] + '.stdin')
                exact(file_identity(raw)['sha256'], stage['stdin_sha256'],
                      'The held prepare native emitter input changed')
                exact(json.loads(raw.read_bytes()), {
                    'image': str(prepare_dir / 'carrier-emitter.so'),
                    'sha256': file_identity(prepare_dir / 'carrier-emitter.so')['sha256'],
                    'object_bytes': actual_carrier['bytes'], 'output': str(prepare_dir / 'carrier.o')},
                    'The actual held prepare emitter input differs')
                exact(json.loads((prepare_dir / (stage['name'] + '.stdout')).read_bytes()),
                      emitted['native_execution'], 'The actual held prepare emitter stdout differs')
            else:
                exact(stage['stdin_sha256'], None, 'An unexpected held prepare emitter input was supplied')

    for role, source_root, anchor in (
        ('checkpoint', root / CHECKPOINT, 'trnm_generation_owned_mutation_v22_checkpoint_gate'),
        ('coordinator', root / PROFILE, 'trnm_generation_owned_mutation_v22_step')):
        row = built['units'][role]
        raw, private = directory / (role + '.o'), directory / (role + '-private.o')
        program = private_unit(source_root / (role + '.hepta'), raw, private,
                               row['build'], anchor, backend)
        exact(row['functions'], len(program['functions']), 'A mutation unit function census differs')
        exact(row['object'], file_identity(private), 'The actual mutation unit changed')
        need(row['private_rename_text_equal'] is True and row['anchor'] == anchor,
             'The actual mutation unit entry differs')
        symbols = inspect_object_symbols(raw.read_bytes(), 'ELF64', 62)
        expected_commands += [
            [python_command_interpreter(built['commands'][len(expected_commands)]['argv']), '-I', '-S', '-B',
             str(source_root / 'authoring' / ('generate_' + role + '.py')), '--check'],
            ['/usr/bin/objcopy', '--redefine-sym', 'f0=' + anchor,
             *['--localize-symbol=' + name for name in sorted(symbols['defined'] - {'f0'})],
             str(raw), str(private)]]
        for label, path in (('raw', raw), ('private', private)):
            expected_commands.append(['/usr/bin/objcopy', '--dump-section',
                '.text=' + str(directory / (role + '-' + label + '.text')),
                str(path), str(directory / (role + '-' + label + '-copy.o'))])
            exact((directory / (role + '-' + label + '.text')).read_bytes(),
                  text_bytes(path), 'A retained complete mutation text section changed')

    emission_inputs = {}
    for role, source_root, renames in (
        ('checkpoint', root / CHECKPOINT,
         {'trnm_generation_owned_mutation_v22_checkpoint': 'trnm_generation_native_mutation_v29_checkpoint'}),
        ('mutation', root / PROFILE, MUTATION_RENAMES),
        ('factory', root / PROFILE, {})):
        row = built['carriers'][role]
        emitter = directory / (role + '-emitter.so')
        raw = directory / (role + '-emitted-raw.o')
        carrier = directory / (role + '-carrier.o')
        authoring_path = directory / (role + '-authoring.json')
        exact(json.loads(authoring_path.read_bytes()), row['authoring'],
              'The retained actual mutation authoring receipt differs')
        native_receipt(source_root / (role + '_emitter.hepta'), emitter,
                       row['native_build'], backend, 'shared')
        exact(file_identity(source_root / (role + '_emitter.hepta')),
              {'bytes': row['authoring']['source_bytes'], 'sha256': row['authoring']['source_sha256']},
              'The actual carrier emitter source differs')
        exact(file_identity(source_root / (role + '_linux_x64.S'))['sha256'],
              row['authoring']['assembly_sha256'], 'The reviewed assembly derivation changed')
        exact(file_identity(raw), row['emitted_object'], 'The actual native carrier emission changed')
        exact(file_identity(raw), {'bytes': row['authoring']['object_bytes'],
                                  'sha256': row['authoring']['object_sha256']},
              'The native carrier differs from its complete object derivation')
        exact(raw.read_bytes(), (directory / (role + '-reference.o')).read_bytes(),
              'The actual native emitter differs from the independent assembler')
        exact(file_identity(carrier), row['linked_object'], 'The actually linked carrier changed')
        exact(row['symbol_renames'], renames, 'The reviewed private carrier bindings differ')
        expected_commands += [
            [python_command_interpreter(built['commands'][len(expected_commands)]['argv']), '-I', '-S', '-B',
             str(source_root / 'authoring/generate_carrier.py'),
             '--unit', role, '--check', '--receipt', str(authoring_path)],
            [python_command_interpreter(built['commands'][len(expected_commands) + 1]['argv']), '-I', '-S', '-B',
             str(root / PROFILE / 'emit_host.py')],
            ['/usr/bin/as', '--64', str(source_root / (role + '_linux_x64.S')),
             '-o', str(directory / (role + '-reference.o'))]]
        emission_inputs[len(expected_commands) - 2] = {
            'image': str(emitter), 'sha256': file_identity(emitter)['sha256'],
            'object_bytes': row['authoring']['object_bytes'], 'output': str(raw)}
        if renames:
            expected_commands.append(check_rebinding(raw, carrier, renames,
                                      built['symbol_rebindings'][carrier.name]))
        else:
            exact(file_identity(raw), file_identity(carrier), 'A native factory object was substituted')
    image = directory / 'generation-native-mutation-v29.so'
    expected_commands += [
        ['/usr/bin/cc', '-shared', LINK_FLAGS,
         '-Wl,--version-script=' + str(root / PROFILE / 'exports.map'),
         *[str(directory / name) for name in NATIVE_OBJECTS + PROVIDER_OBJECTS],
         '-lm', '-ldl', '-lpthread', '-o', str(image)],
        ['/usr/bin/nm', '-D', '--defined-only', str(image)]]
    exact([row['argv'] for row in built['commands']], expected_commands,
          'The complete actual native mutation build command roster differs')
    for index, row in enumerate(built['commands']):
        raw = (directory / f'command-{index:03}.stdin.raw').read_bytes()
        if index in emission_inputs:
            exact(json.loads(raw), emission_inputs[index], 'The actual native emitter input differs')
            exact(json.loads((directory / row['stdout']['path']).read_bytes()),
                  built['carriers'][('checkpoint', 'mutation', 'factory')[
                      sorted(emission_inputs).index(index)]]['native_execution'],
                  'The actual native emitter stdout differs from its receipt')
        else:
            exact(raw, b'', 'An unexpected native mutation build input was supplied')
