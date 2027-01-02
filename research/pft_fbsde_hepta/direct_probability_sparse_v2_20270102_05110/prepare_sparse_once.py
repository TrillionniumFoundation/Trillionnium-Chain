"""Static sparse-once assembly: byte copies, JSON, hashes and AST; no target imports."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import zipfile

PRODUCER_FREEZE = '13ba055cf1816fe214644cca005531e9bd65c62fda228333914306e9f590f075'
READER_FREEZE = 'ea2751e2bcb7ab06becc073839d598c5f1883f71138c742b7e6290d1a13443d7'
CAPSULE_NAME = 'pft_direct_probability_sparse_v2_source_05110.zip'
RUN_ID = 'pft-direct-probability-sparse-colab-20270102-05110-v2'
ARTIFACT_NAME = 'pft_direct_probability_sparse_v2_05110_artifacts.zip'
WORK_NAME = 'pft_direct_probability_sparse_v2_05110_once'
PREFIX = '_pft_direct_probability_sparse_once_05110_v2'
FAMILIES = ('common_dyadic_heat_v1', 'heat_gate_origin_v1', 'direct_probability_sparse_v2',
            'direct_probability_sparse_reader_v2', 'direct_probability_sparse_root_v2')
OBSERVED = {
    'common_dyadic_heat_v1.heat_reference_log_bounds': ('log_ratio_bounds',),
    'heat_gate_origin_v1.origin_rational_exp': ('stable_exp_bounds',),
    'direct_probability_sparse_v2.sparse_arithmetic':
        ('largest_remainder', 'common_sparse_target', 'sparse_largest_remainder'),
    'direct_probability_sparse_v2.sparse_codec': ('encode_canonical',),
    'direct_probability_sparse_v2.sparse_contract': ('decode_inputs',),
    'direct_probability_sparse_v2.sparse_manifest': ('verify_vocabulary_bytes',),
    'direct_probability_sparse_v2.sparse_targets': ('floor_kkt_sparse', 'build_targets'),
    'direct_probability_sparse_v2.sparse_plan': ('admit_basic', 'admit_matrix_plan'),
    'direct_probability_sparse_v2.sparse_gate': ('build_gate_matrix',),
    'direct_probability_sparse_v2.sparse_neumann': ('neumann_integer_matrix', 'build_readout'),
    'direct_probability_sparse_v2.sparse_producer': ('candidate_object', 'produce_sparse_field_bytes'),
    'direct_probability_sparse_v2.sparse_fixtures': ('fixture', 'hand_candidate', 'query_bytes'),
    'direct_probability_sparse_v2.sparse_load': ('_extract', 'prepare_sparse_field_bytes'),
    'direct_probability_sparse_v2.sparse_query_contract': ('decode_query_bytes',),
    'direct_probability_sparse_v2.sparse_query_kernel': ('shifted_gate',),
    'direct_probability_sparse_v2.sparse_query_semantic': ('semantic_probabilities',),
    'direct_probability_sparse_v2.sparse_query_api': ('_wire_result', 'query_sparse_field_bytes'),
    'direct_probability_sparse_reader_v2.sparse_reader_inputs': ('parse_inputs',),
    'direct_probability_sparse_reader_v2.sparse_reader_rebuild': ('rebuild_sources',),
    'direct_probability_sparse_reader_v2.sparse_reader_candidate': ('read_candidate',),
    'direct_probability_sparse_reader_v2.sparse_reader_source': ('verify_gaussian_rows',),
    'direct_probability_sparse_reader_v2.sparse_reader_acceptance': ('verify_saved_risk',),
    'direct_probability_sparse_reader_v2.sparse_independent_reader': ('verify_sparse_field_bytes',),
    'direct_probability_sparse_reader_v2.sparse_reader_hand_fixtures': ('fixture', 'rebind'),
    'direct_probability_sparse_root_v2.test_sparse_saved_integration': ('save_read_bytes', 'run_actual_sparse_case'),
}
SUITE_CLASSES = (
    ('direct_probability_sparse_v2.test_sparse_producer_v2', 'SparseProducerTests'),
    ('direct_probability_sparse_reader_v2.test_sparse_independent_reader', 'SparseIndependentReaderTests'),
    ('direct_probability_sparse_v2.test_sparse_query_v2', 'SparseQueryTests'),
    ('direct_probability_sparse_root_v2.test_sparse_saved_integration', 'SparseSavedIntegrationTests'),
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2) + '\n').encode('ascii')


def create(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as handle:
        if handle.write(raw) != len(raw):
            raise OSError('short static source write')


def identity(path, raw):
    return {'path': path, 'bytes': len(raw), 'lines': len(raw.splitlines()), 'sha256': sha(raw)}


def module_path(name):
    return name.replace('.', '/') + '.py'


def components(producer, reader, integration):
    content, origins, metadata = {}, {}, []
    for label, root, filename, expected, key in (
            ('producer_query', producer, 'SOURCE_FREEZE_V2.json', PRODUCER_FREEZE, 'files'),
            ('independent_reader', reader, 'SOURCE_FREEZE.json', READER_FREEZE, 'members')):
        freeze_raw = (root / filename).read_bytes()
        if sha(freeze_raw) != expected:
            raise ValueError('component freeze identity mismatch: ' + label)
        freeze = json.loads(freeze_raw)
        for row in freeze[key]:
            name = row['path']
            if Path(name).is_absolute() or '..' in Path(name).parts:
                raise ValueError('unsafe frozen component path')
            raw = (root / name).read_bytes()
            if any(identity(name, raw)[k] != row[k] for k in ('bytes', 'lines', 'sha256')):
                raise ValueError('component member changed: ' + name)
            if name in content and content[name] != raw:
                raise ValueError('shared dependency differs: ' + name)
            content[name] = raw
            origins.setdefault(name, []).append(label)
        content['provenance/' + label + '_SOURCE_FREEZE.json'] = freeze_raw
        metadata.append({'component': label, 'freeze_sha256': expected,
                         'original_member_count': len(freeze[key]), 'original_bytes_unchanged': True})
    for path in sorted(integration.rglob('*.py')):
        name = path.relative_to(integration).as_posix()
        if name in content:
            raise ValueError('integration overwrites original source')
        content[name] = path.read_bytes()
        origins[name] = ['new_actual_saved_integration']
    content['FROZEN_COMPONENTS.json'] = json_bytes({
        'schema': 'hepta.sparse-once.frozen-components.v1', 'components': metadata,
        'new_integration_groups': 1, 'original_groups': {'producer': 6, 'reader': 7, 'query_load': 6},
        'source_preparation_only': True, 'scientific_calls': 0, 'observed_function_origins': origins})
    return content


def static_layout(content):
    trees = {path: ast.parse(raw, filename=path) for path, raw in content.items() if path.endswith('.py')}
    if len(trees) != 37:
        raise ValueError('exact thirty-seven Python source files required')
    dependencies = {}
    for path, tree in trees.items():
        family = path.split('/')[0]
        deps = set() if path.endswith('/__init__.py') else {family + '/__init__.py'}
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                if node.level:
                    if node.level != 1 or not node.module or '.' in node.module:
                        raise ValueError('unsupported frozen relative import')
                    dep = family + '/' + node.module + '.py'
                elif node.module and node.module.split('.')[0] in FAMILIES:
                    dep = module_path(node.module)
                else:
                    continue
                if dep not in trees:
                    raise ValueError('missing frozen dependency: ' + dep)
                deps.add(dep)
        dependencies[path] = deps
        if len(content[path].splitlines()) >= 500:
            raise ValueError('source file must be below 500 lines')
    order, remaining = [], set(trees)
    while remaining:
        ready = sorted(path for path in remaining if dependencies[path] <= set(order))
        if not ready:
            raise ValueError('cyclic source definition dependency')
        order.extend(ready)
        remaining.difference_update(ready)
    for module, names in OBSERVED.items():
        definitions = {node.name for node in trees[module_path(module)].body if isinstance(node, ast.FunctionDef)}
        if not set(names) <= definitions:
            raise ValueError('missing selected function boundary: ' + module)
    suites = []
    for module, class_name in SUITE_CLASSES:
        classes = [n for n in trees[module_path(module)].body if isinstance(n, ast.ClassDef) and n.name == class_name]
        if len(classes) != 1:
            raise ValueError('frozen test class missing')
        methods = [n.name for n in classes[0].body if isinstance(n, ast.FunctionDef) and n.name.startswith('test_')]
        suites.append({'module': module, 'class': class_name, 'methods': methods})
    if [len(group['methods']) for group in suites] != [6, 7, 6, 1]:
        raise ValueError('test group coverage differs')
    return order, suites


def expected_counts():
    rows = [
        ('direct_probability_sparse_v2.sparse_producer.produce_sparse_field_bytes', 18, 5, 13),
        ('direct_probability_sparse_reader_v2.sparse_independent_reader.verify_sparse_field_bytes', 28, 12, 16),
        ('direct_probability_sparse_v2.sparse_load.prepare_sparse_field_bytes', 12, 7, 5),
        ('direct_probability_sparse_v2.sparse_query_api.query_sparse_field_bytes', 17, 9, 8),
        ('direct_probability_sparse_v2.sparse_query_contract.decode_query_bytes', 17, 12, 5),
        ('direct_probability_sparse_v2.sparse_query_kernel.shifted_gate', 9, 9, 0),
        ('direct_probability_sparse_v2.sparse_query_semantic.semantic_probabilities', 9, 9, 0),
        ('direct_probability_sparse_v2.sparse_query_api._wire_result', 10, 10, 0),
        ('direct_probability_sparse_v2.sparse_codec.encode_canonical', 16, 14, 2),
        ('direct_probability_sparse_v2.sparse_contract.decode_inputs', 24, 17, 7),
        ('direct_probability_sparse_v2.sparse_manifest.verify_vocabulary_bytes', 19, 17, 2),
        ('direct_probability_sparse_v2.sparse_plan.admit_basic', 11, 9, 2),
        ('direct_probability_sparse_v2.sparse_targets.build_targets', 9, 8, 1),
        ('direct_probability_sparse_v2.sparse_targets.floor_kkt_sparse', 12, 12, 0),
        ('direct_probability_sparse_v2.sparse_arithmetic.common_sparse_target', 8, 8, 0),
        ('direct_probability_sparse_v2.sparse_plan.admit_matrix_plan', 8, 6, 2),
        ('direct_probability_sparse_v2.sparse_gate.build_gate_matrix', 6, 6, 0),
        ('direct_probability_sparse_v2.sparse_neumann.neumann_integer_matrix', 6, 6, 0),
        ('direct_probability_sparse_v2.sparse_neumann.build_readout', 6, 6, 0),
        ('direct_probability_sparse_v2.sparse_producer.candidate_object', 6, 6, 0),
        ('direct_probability_sparse_v2.sparse_load._extract', 6, 6, 0),
        ('direct_probability_sparse_v2.sparse_arithmetic.largest_remainder', 17, 17, 0),
        ('direct_probability_sparse_v2.sparse_arithmetic.sparse_largest_remainder', 8, 8, 0),
        ('heat_gate_origin_v1.origin_rational_exp.stable_exp_bounds', 51, 51, 0),
        ('common_dyadic_heat_v1.heat_reference_log_bounds.log_ratio_bounds', 23, 22, 1),
        ('common_dyadic_heat_v1.heat_independent_budget.OracleBudget.__init__', 165, 165, 0),
        ('direct_probability_sparse_v2.sparse_fixtures.fixture', 16, 16, 0),
        ('direct_probability_sparse_v2.sparse_fixtures.hand_candidate', 7, 7, 0),
        ('direct_probability_sparse_v2.sparse_fixtures.query_bytes', 10, 10, 0),
        ('direct_probability_sparse_reader_v2.sparse_reader_hand_fixtures.fixture', 10, 10, 0),
        ('direct_probability_sparse_reader_v2.sparse_reader_hand_fixtures.rebind', 3, 3, 0),
        ('direct_probability_sparse_root_v2.test_sparse_saved_integration.save_read_bytes', 10, 10, 0),
        ('direct_probability_sparse_root_v2.test_sparse_saved_integration.run_actual_sparse_case', 1, 1, 0),
        ('direct_probability_sparse_reader_v2.sparse_reader_inputs.parse_inputs', 28, 22, 6),
        ('direct_probability_sparse_reader_v2.sparse_reader_rebuild.rebuild_sources', 21, 21, 0),
        ('direct_probability_sparse_reader_v2.sparse_reader_candidate.read_candidate', 21, 13, 8),
        ('direct_probability_sparse_reader_v2.sparse_reader_source.verify_gaussian_rows', 13, 13, 0),
        ('direct_probability_sparse_reader_v2.sparse_reader_acceptance.verify_saved_risk', 13, 12, 1),
    ]
    return {name: {'attempts': attempts, 'original_returns': returns, 'original_raises': raises}
            for name, attempts, returns, raises in rows}


def build(producer, reader, integration, wrapper, output):
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    content = components(producer, reader, integration)
    order, suites = static_layout(content)
    freeze = {'schema': 'hepta.sparse-once.scientific-source-freeze.v1',
              'files': [identity(name, raw) for name, raw in sorted(content.items())],
              'scientific_calls': 0, 'test_executions': 0, 'original_sources_modified': False}
    content['SOURCE_FREEZE.json'] = json_bytes(freeze)
    for name, raw in content.items():
        create(output / 'source' / name, raw)
    capsule_path = output / CAPSULE_NAME
    with zipfile.ZipFile(capsule_path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, raw in sorted(content.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, raw)
    capsule = capsule_path.read_bytes()
    wrapper_names = ('sparse_once_observer.py', 'sparse_once_bytes.py', 'verify_sparse_bytes_pool.py',
                     'run_sparse_probability_once.template.py')
    source = {name: (wrapper / name).read_bytes() for name in wrapper_names}
    for name, raw in source.items():
        ast.parse(raw, filename=name)
        if len(raw.splitlines()) >= 500:
            raise ValueError('wrapper code must be below 500 lines')
        create(output / name, raw)
    template = ast.parse(source['run_sparse_probability_once.template.py'])
    literals = {node.targets[0].id: ast.literal_eval(node.value) for node in template.body
                if isinstance(node, ast.Assign) and len(node.targets) == 1 and
                isinstance(node.targets[0], ast.Name) and node.targets[0].id in
                ('RUN_ID', 'ARTIFACT_NAME', 'WORK_NAME', 'PREFIX', 'FAMILIES', 'EXACT_TEST_SUITES',
                 'EXPECTED_TEST_GROUPS')}
    if (literals['EXACT_TEST_SUITES'] != suites or tuple(literals['FAMILIES']) != FAMILIES or
            literals['EXPECTED_TEST_GROUPS'] != 20 or literals['RUN_ID'] != RUN_ID or
            literals['ARTIFACT_NAME'] != ARTIFACT_NAME or literals['WORK_NAME'] != WORK_NAME or
            literals['PREFIX'] != PREFIX):
        raise ValueError('template and static plan differ')
    plan = {
        'schema': 'hepta.sparse-probability-first-execution-plan.v2', 'run_id': RUN_ID,
        'artifact_name': ARTIFACT_NAME, 'work_name': WORK_NAME, 'private_prefix': PREFIX,
        'source_capsule_sha256': sha(capsule), 'original_source_freeze_sha256': sha(content['SOURCE_FREEZE.json']),
        'observer_sha256': sha(source['sparse_once_observer.py']),
        'byte_pool_sha256': sha(source['sparse_once_bytes.py']),
        'byte_join_reader_sha256': sha(source['verify_sparse_bytes_pool.py']),
        'families': FAMILIES, 'load_order': order, 'observed_boundaries': OBSERVED,
        'budget_constructors': {'common_dyadic_heat_v1.heat_independent_budget': 'OracleBudget'},
        'opaque_bindings': {'direct_probability_sparse_v2.sparse_query_types': ['_CONTEXT_SEAL']},
        'embedded_encoding': 'base64-zlib-single-stream-v1',
        'test_suites': suites, 'test_group_count': 20, 'expected_boundary_counts': expected_counts(),
        'limits': {'provider_source_bytes': 262144, 'source_capsule_bytes': 1048576, 'source_member_bytes': 131072,
                   'source_total_uncompressed_bytes': 2097152, 'source_member_count': len(content),
                   'python_source_count': 37, 'capture_bytes': 67108864, 'single_capture_bytes': 8388608,
                   'metadata_bytes': 8388608, 'raw_threshold_bytes': 65536, 'single_raw_bytes': 8388608,
                   'raw_total_bytes': 67108864, 'raw_objects': 1024, 'raw_references': 50000,
                   'calls': 10000, 'events': 80000, 'opaque_objects': 64,
                   'archive_input_bytes': 201326592, 'artifact_bytes': 33554432,
                   'max_single_archive_member_bytes': 8388608, 'provider_wall_timeout_seconds': 600,
                   'local_cpu_hard_limit_seconds': None, 'local_rss_hard_limit_bytes': None},
        'static_byte_prediction': {'unique_large_contents': 2, 'distinct_vocabulary_contents': 10,
                                  'largest_negative_original_bytes': 4194305,
                                  'different_python_bytes_instances_not_collapsed_as_scientific_calls': True,
                                  'normal_byte_values_losslessly_reconstructed': True,
                                  'pre_run_numerical_measurement_performed': False},
        'status': 'source_static_preparation_only', 'original_fixture_mutations': 0,
        'additional_scientific_test_groups': 1, 'scientific_retry_count': 0,
        'quality_experiment': False, 'native_pon_eligibility': False, 'economic_credit': 0,
        'counter_prediction_scope': 'static only; complete actual original ledger is execution authority',
        'scientific_io_scope': 'one additional group; ten create-fsync-full-readback operations',
        'byte_join_scope': 'independent post-run evidence reader; no scientific reexecution',
        'no_external_module_aliases': True,
    }
    plan_raw = json_bytes(plan)
    source['FIRST_EXECUTION_PLAN.json'] = plan_raw
    create(output / 'FIRST_EXECUTION_PLAN.json', plan_raw)
    source[CAPSULE_NAME] = capsule
    root_freeze = {'schema': 'hepta.sparse-once.root-source-freeze.v2',
                   'files': [identity(name, raw) for name, raw in sorted(source.items())],
                   'scientific_calls': 0, 'observer_executions': 0,
                   'renderer_and_this_freeze_excluded_to_avoid_self_reference': True}
    create(output / 'ROOT_ONCE_SOURCE_FREEZE.json', json_bytes(root_freeze))
    metadata = {'source_python_count': 37, 'source_members': len(content),
                'test_groups': [6, 7, 6, 1], 'observed_function_count': sum(map(len, OBSERVED.values())),
                'budget_constructor_count': 1, 'capsule': identity(CAPSULE_NAME, capsule),
                'source_freeze_sha256': sha(content['SOURCE_FREEZE.json']),
                'root_freeze_sha256': sha(json_bytes(root_freeze)),
                'source_static_only': True, 'scientific_imports': 0, 'scientific_calls': 0,
                'observer_executions': 0, 'renderer_execution_is_not_scientific_execution': True}
    create(output / 'PREPARATION_METADATA.json', json_bytes(metadata))
    print(json.dumps(metadata, sort_keys=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--producer', type=Path, required=True)
    parser.add_argument('--reader', type=Path, required=True)
    parser.add_argument('--integration', type=Path, required=True)
    parser.add_argument('--wrapper', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    build(args.producer, args.reader, args.integration, args.wrapper, args.output)
