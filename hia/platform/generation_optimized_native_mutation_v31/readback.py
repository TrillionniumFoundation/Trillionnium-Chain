"""Read both fresh predecessor builds and the actual V31 persistent-mutation image."""
import importlib
import json
from pathlib import Path

from hia.platform.generation_optimized_native_mutation_v31.binding import ROOT, bind_sources, identity, need
from hia.platform.generation_optimized_native_mutation_v31.contract import (
    BUILD_SCHEMA, BUILD_STATUS, IMAGE_NAME, LINK_FLAGS, MUTATION_PROFILE,
    NATIVE_OBJECTS, PROVIDER_OBJECTS, REMOVED_OBJECTS, RETAINED_OBJECTS, V30_OBJECTS,
    object_origin, profile)
from hia.platform.generation_optimized_native_mutation_v31.qualify import TRUE_FLAGS, FALSE_FLAGS
from hia.platform.generation_native_mutation_v29 import readback as retained_reader
from hia.platform.generation_witness_optimized_native_stack_v30 import readback as witness_reader
from hia.platform.generation_witness_owned_transport_v25.readback import python_command_interpreter
from hia.platform.generation_optimized_native_mutation_v31.elf_exports import public_exports as actual_public_exports

exact = retained_reader.exact
file_identity = retained_reader.file_identity
gate_commands = retained_reader.gate_commands
original_build = retained_reader.original_build


def check_predecessor_builds(directory, backend, declared, root):
    """Validate the intact child domains with their original independent readers."""
    exact(sorted(declared), ['optimized_witness', 'retained_mutation'],
          'Both fresh original predecessor build domains are required')
    retained_gate, witness_gate = directory / 'retained-v29', directory / 'optimized-v30'
    retained = retained_reader.check_build(
        retained_gate, backend, declared['retained_mutation'], root)
    witness = witness_reader.native_build(
        witness_gate, backend, declared['optimized_witness'])
    exact(sorted(retained['dependency_objects']), sorted(RETAINED_OBJECTS + REMOVED_OBJECTS),
          'The untouched retained mutation object roster differs')
    exact(sorted(witness['dependency_objects']), sorted(V30_OBJECTS),
          'The optimized Witness predecessor object roster differs')
    exact(witness['authority_profile'], profile()['signing_authority'],
          'The real predecessor authority differs from V31')
    return retained, witness


def check_object_origins(directory, backend, built, retained, witness):
    """Check final-link origins against real child object bytes without executing them."""
    retained_directory = directory / 'retained-v29' / (backend + '-build')
    witness_directory = directory / 'optimized-v30' / (backend + '-build')
    predecessors = {'retained_mutation': retained, 'optimized_witness': witness}
    exact(built['removed_witness_objects'], list(REMOVED_OBJECTS),
          'The exact replaced Witness object roster differs')
    for key in ('dependency_objects', 'linked_machine_readback', 'object_origins'):
        exact(sorted(built[key]), sorted(NATIVE_OBJECTS), 'The final native roster differs: ' + key)
    for key in ('provider_objects', 'provider_origins'):
        exact(sorted(built[key]), sorted(PROVIDER_OBJECTS), 'The final provider roster differs: ' + key)
    for name in NATIVE_OBJECTS:
        role, source = object_origin(name, retained_directory, witness_directory)
        parent = predecessors[role]
        source_identity = parent['dependency_objects'][source.name]
        anchor = parent['linked_machine_readback'][source.name]['anchor']
        exact(built['object_origins'][name],
              {'predecessor': role, 'path': str(source), 'identity': source_identity, 'anchor': anchor},
              'A final native object is bound to the wrong source: ' + name)
        exact(file_identity(source), source_identity, 'A predecessor native object changed')
        exact(file_identity(directory / name), source_identity, 'A final native object was substituted')
        exact(built['dependency_objects'][name], source_identity, 'A final native object identity differs')
        exact(built['linked_machine_readback'][name]['anchor'], anchor, 'A final native anchor differs')
    for name in PROVIDER_OBJECTS:
        source_identity = retained['provider_objects'][name]
        exact(built['provider_origins'][name],
              {'path': str(retained_directory / name), 'identity': source_identity},
              'A final SQLite provider came from another build')
        exact(file_identity(directory / name), source_identity, 'A final SQLite provider was substituted')
        exact(built['provider_objects'][name], source_identity, 'A final SQLite provider identity differs')


def check_build(gate, backend, expected, root):
    """Keep the original child receipts intact; qualify the final image separately."""
    from hia.platform.generation_witness_constructor_v17.link_readback import check_object
    from hia.platform.generation_sqlite_fenced_prepare_v21.link_readback import check_carrier
    from hia.platform.generation_sqlite_owner_v2.link_readback import Image, check_linked_provider
    directory = Path(gate) / (backend + '-build')
    exact(sorted(expected), ['image', 'native_object_count', 'provider_object_count', 'receipt'],
          'The V31 qualified build fields differ')
    exact([expected['native_object_count'], expected['provider_object_count']], [33, 3],
          'The V31 qualified object census differs')
    exact(file_identity(directory / 'build.json'), expected['receipt'], 'The V31 build receipt changed')
    built = json.loads((directory / 'build.json').read_bytes())
    required = {
        'schema': BUILD_SCHEMA, 'status': BUILD_STATUS, 'backend': backend,
        'native_object_count': 33, 'provider_object_count': 3, 'source_interval_unchanged': True,
        'same_image_native_pq': True, 'same_image_fenced_prepare': True,
        'same_image_physical_checkpoint': True, 'same_image_typed_transport': True,
        'same_image_direct_linux_io': True, 'v24_owned_cache_carrier_integrated': True,
        'v28_optimized_auth_integrated': True, 'original_mutation_program_preserved': True,
        'retained_public_abi_unchanged': True, 'actual_elf_exports_verified': True,
        'factory_descriptor_bytes': 32,
        'host_physical_callback_used': False, 'host_physical_callback_functions': 0,
        'native_constructor_execution_qualified': False, 'native_mutation_execution_qualified': False,
        'runtime_c_carrier': False, 'host_business_decision_proxy': False,
        'host_crypto_callback_used': False, 'predecessor_qualification_inherited': False,
        'whole_chain_native': False, 'production_activation': False,
    }
    exact({key: built[key] for key in required}, required, 'The V31 build scope differs')
    exact(built['profile'], profile(), 'The declared optimized mutation authority or ABI differs')
    exact(built['sources'], {str(path): identity(path) for path in bind_sources()},
          'The complete V31 and predecessor source closure changed')
    retained, witness = check_predecessor_builds(directory, backend, built['predecessor_builds'], root)
    check_object_origins(directory, backend, built, retained, witness)
    image = directory / IMAGE_NAME
    exact(built['image'], str(image), 'The final optimized mutation image path differs')
    exact(file_identity(image), expected['image'], 'The actually executed V31 image changed')
    exact(built['image_identity'], expected['image'], 'The final V31 image identity differs')
    permitted = {'trnm_task_provider', 'trnm_task_provider_new', 'trnm_task_provider_reset',
                 'trnm_task_provider_free'}
    for name in NATIVE_OBJECTS:
        for symbols in Image((directory / name).read_bytes(), 1).tables.values():
            permitted.update(symbol for symbol, info, section, address, size in symbols if section)
    raw_image = image.read_bytes()
    for name in NATIVE_OBJECTS:
        row, raw = built['linked_machine_readback'][name], (directory / name).read_bytes()
        if name == 'v21-carrier.o':
            actual = {'anchor': 'trnm_generation_sqlite_fenced_prepare_v21',
                      **check_carrier(raw_image, raw, observed=False)}
        else:
            actual = check_object(raw_image, raw, row['anchor'], permitted)
        exact(row, actual, 'Final V31 instructions or relocation targets differ: ' + name)
    actual_provider = check_linked_provider(raw_image,
        (directory / 'provider-provider.o').read_bytes(), (directory / 'provider-witness.o').read_bytes(),
        (directory / 'provider-sqlite.o').read_bytes())
    exact(built['sqlite_direct_targets'], actual_provider, 'Final V31 SQLite targets differ')
    export_contract = json.loads((root / MUTATION_PROFILE / 'exports.json').read_bytes())
    exports = sorted(set(export_contract['pq_auth']) | set(export_contract['composition']))
    need(len(exports) == 62 and not any(name.startswith('trnm_test') for name in exports),
         'The retained ordinary mutation ABI differs')
    exact(built['public_exports'], exports, 'The complete final public ABI differs')
    exact(actual_public_exports(raw_image, exports), exports, 'The actual ELF public symbol table differs')
    exact(built['elf_public_exports'], exports, 'The recorded ELF public symbols differ')
    retained_reader.build_commands(directory, built['commands'], root)
    wanted_commands = [
        ['bash', str(root / 'scripts/project-preflight.sh')],
        ['/usr/bin/cc', '-shared', LINK_FLAGS,
         '-Wl,--version-script=' + str(root / MUTATION_PROFILE / 'exports.map'),
         *(str(directory / name) for name in NATIVE_OBJECTS + PROVIDER_OBJECTS),
         '-lm', '-ldl', '-lpthread', '-o', str(image)],
        ['/usr/bin/nm', '-D', '--defined-only', str(image)],
    ]
    exact([row['argv'] for row in built['commands']], wanted_commands,
          'The actual V31 final link is not the complete admitted object composition')
    for index in range(3):
        exact((directory / f'command-{index:03}.stdin.raw').read_bytes(), b'',
              'Unexpected final-link command input')
    raw_exports = (directory / 'command-002.stdout.raw').read_text()
    exact(sorted(line.split()[-1] for line in raw_exports.splitlines() if line.strip()), exports,
          'The actual final exported symbols differ')
    return built


def validate(gate, observed, original_root, *, producer_root=ROOT):
    root, gate, original_root = Path(producer_root), Path(gate), Path(original_root)
    module = importlib.import_module('hia.platform.generation_optimized_native_mutation_v31.qualify')
    reader = importlib.import_module('hia.platform.generation_native_mutation_v29.observations')
    error_reader = importlib.import_module('hia.platform.generation_native_mutation_v29.error_observations')
    expected_keys = {'schema', 'status', 'source_root', 'profile', 'native', 'candidate_inspections', 'original',
                     'builds', 'original_build', 'common_input_identity', 'census', 'sources',
                     'original_source', 'commands', 'factory_ownership',
                     'factory_ownership_census', 'errors', 'error_inspections', 'error_census',
                     *TRUE_FLAGS, *FALSE_FLAGS}
    exact(sorted(observed), sorted(expected_keys), 'Complete mutation qualification schema keys differ')
    exact(observed['schema'], 'trnm.generation-optimized-native-mutation-qualification.v31', 'Wrong mutation gate schema')
    exact(observed['status'], 'OPTIMIZED_NATIVE_MUTATION_DOMAIN_PASS', 'Fresh owned mutation matrix did not pass')
    need(root == ROOT, 'The V31 reader must use its admitted producer root')
    exact(observed['source_root'], str(root), 'Actual qualified producer root differs')
    exact(observed['profile'], profile(), 'The actual optimized authority/ABI profile differs')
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
    build_rows = [row for row in commands if 'hia.platform.generation_optimized_native_mutation_v31.build' in row['argv']]
    need(len(build_rows) == 2, 'Missing independent actual native backend builds')
    for backend in ('selfhost', 'direct'):
        rows = [row for row in build_rows if row['argv'][-3] == backend]
        need(len(rows) == 1, 'Actual native backend command is missing or repeated')
        interpreter = python_command_interpreter(rows[0]['argv'])
        exact(rows[0]['argv'], [interpreter, '-B', '-m', 'hia.platform.generation_optimized_native_mutation_v31.build',
              '--backend', backend, '--output', str(gate / (backend + '-build'))], 'Actual native backend command differs')
    common = gate / 'inputs'
    actual = [commands[index]['argv'] for index in range(7, 20)]
    wanted = [[str(observer), '--inputs', str(common)]]
    wanted += [[str(observer), '--native', str(gate / (backend + '-build/generation-optimized-native-mutation-v31.so')),
                builds[backend]['image_identity']['sha256'], str(common), str(gate / backend)]
               for backend in ('selfhost', 'direct')]
    wanted += [[str(observer), '--faults-native',
                str(gate / (backend + '-build/generation-optimized-native-mutation-v31.so')),
                builds[backend]['image_identity']['sha256'], str(common), str(gate / (backend + '-errors'))]
               for backend in ('selfhost', 'direct')]
    wanted += [[str(observer), '--factory-ownership',
                str(gate / (backend + '-build/generation-optimized-native-mutation-v31.so')),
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
            'predecessor_native_objects_rechecked': 92,
            'predecessor_provider_objects_rechecked': 6,
            'optimized_authority_and_final_image_bound': True,
            'actual_native_and_original_process_order_verified': True,
            'new_native_calls_in_readback': 0}
