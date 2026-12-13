#!/usr/bin/env python3
"""Explicit metadata successor; preserved CPQ V4 remains an independent owner.

Only reviewed B-to-current substitutions are reversed before invoking V4's
pure historical comparisons. The unchanged old inspection is never granted a
PASS on changed inputs, and source correspondence does not qualify native code.
"""
from __future__ import annotations
from copy import deepcopy
import json
from pathlib import Path
import sys
import cpq1_ci_migration_v4 as original_v4

SELF = 'scripts/ci/cpq1_metadata_current_v1.py'
PROFILE = 'config/pon/cpq1-metadata-current-v1.json'
CONTROL = 'scripts/ci/test_cpq1_metadata_current_v1.py'
PROFILE_SHA256 = '8283766e878f4b3dfdc9d08251f57e7be54b88e006efbb05b528a70eb42a11eb'
SCHEMA = 'trnm-cpq1-metadata-current-migration-v1'
MIGRATION_BASE_COMMIT = '06b35d4a68612b8a863aa3b92ebbb1a5c63dfc3d'
MIGRATION_BASE_TREE = '8c55f104a4482a3526ff8b4eced6c64907412429'
BASELINE_COMMIT, BASELINE_TREE = original_v4.BASELINE_COMMIT, original_v4.BASELINE_TREE
ROOT = Path(__file__).resolve().parents[2]
prior, historical_v3 = original_v4.prior, original_v4.historical_v3
require, MigrationError = original_v4.require, original_v4.MigrationError
GitSnapshot, checked_loaded = original_v4.GitSnapshot, original_v4.checked_loaded
read_regular, strict_json = original_v4.read_regular, original_v4.strict_json
sha, named_tests = original_v4.sha, original_v4.named_tests
check_execution_identity = original_v4.check_execution_identity
command_argv, assertion_ast = original_v4.command_argv, original_v4.assertion_ast
trigger_patterns, verify_trigger_domain = original_v4.trigger_patterns, original_v4.verify_trigger_domain
historical_workflow = original_v4.historical_workflow
validate_provider_script = original_v4.validate_provider_script
apply_recipe, restore_recipe = original_v4.apply_recipe, original_v4.restore_recipe
PROVIDER_SCRIPT, PROVIDER_SCRIPT_SHA256 = original_v4.PROVIDER_SCRIPT, original_v4.PROVIDER_SCRIPT_SHA256
OLD_PROVIDER_SCRIPT, OLD_PROVIDER_SCRIPT_SHA256 = original_v4.OLD_PROVIDER_SCRIPT, original_v4.OLD_PROVIDER_SCRIPT_SHA256
ARCHIVE_SHA256, OLD_ARCHIVE_SHA256 = original_v4.ARCHIVE_SHA256, original_v4.OLD_ARCHIVE_SHA256
SHARDS, RUNNERS, ENVIRONMENT = original_v4.SHARDS, original_v4.RUNNERS, original_v4.ENVIRONMENT
QUALIFICATION = dict(original_v4.QUALIFICATION)
WORKFLOWS, TESTS = original_v4.WORKFLOWS, original_v4.TESTS
ORCHESTRATION = (*original_v4.ORCHESTRATION, SELF, PROFILE, CONTROL)
CURRENT_MUTABLE_INPUTS = original_v4.CURRENT_MUTABLE_INPUTS
STATIC_NATIVE_TRIGGER_INPUTS = original_v4.STATIC_NATIVE_TRIGGER_INPUTS


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def load_binding(root):
    raw = read_regular(root, PROFILE)
    require(sha(raw) == PROFILE_SHA256, 'unreviewed current metadata binding')
    value = strict_json(raw)
    require(value.get('schema') == 'trnm-cpq1-metadata-current-binding-v1'
            and value.get('status') == 'HOLD'
            and (value.get('baseline_commit'), value.get('baseline_tree'))
                == (MIGRATION_BASE_COMMIT, MIGRATION_BASE_TREE)
            and value.get('original_v4_profile_sha256') == original_v4.PROFILE_SHA256,
            'metadata successor source/history identity differs')
    require(value.get('qualification') == QUALIFICATION
            and all(v is False for v in value['qualification'].values())
            and value.get('historical_metadata_execution_transferred') is False,
            'metadata qualification widened')
    require(set(value['workflow_deltas']) == set(WORKFLOWS) | {'.github/workflows/pon-pq-provider-interop-v4.yml'},
            'current workflow ownership domain differs')
    require(value['original_main_commands_changed'] == 0
            and type(value['original_main_commands_changed']) is int
            and value['original_control_ids'] == original_v4.load_profile(root)[0]['new_controls']['named_test_ids'],
            'original command/control lineage differs')
    return value, raw


def apply_delta(before, row):
    require(type(row) is dict and set(row) == {'baseline_sha256', 'current_sha256', 'changes'},
            'explicit delta fields differ')
    require(sha(before) == row['baseline_sha256'] and type(row['changes']) is list
            and len(row['changes']) <= 16, 'fixed B source or finite delta differs')
    after = before
    for change in row['changes']:
        require(type(change) is dict and set(change) == {'before', 'after'}
                and all(type(change[k]) is str and change[k] for k in change)
                and change['before'] != change['after'], 'invalid exact substitution')
        after = prior.apply_exact_substitutions(after, ((change['before'].encode(), change['after'].encode()),))
    require(sha(after) == row['current_sha256'], 'current source delta digest differs')
    return after


def restore_delta(current, row):
    require(sha(current) == row['current_sha256'], 'current bytes differ before metadata restoration')
    before = current
    for change in reversed(row['changes']):
        before = prior.apply_exact_substitutions(before, ((change['after'].encode(), change['before'].encode()),))
    require(sha(before) == row['baseline_sha256'] and apply_delta(before, row) == current,
            'metadata delta does not restore exact B source')
    return before


def trigger_successor(original_paths, binding):
    old, removed, added = set(original_paths), set(binding['trigger_delta']['removed']), set(binding['trigger_delta']['added'])
    require(len(original_paths) == len(old) == 2705 and len(removed) == 2 and len(added) == 6
            and removed <= old and not (added & old) and not (removed & added),
            'declared metadata trigger delta differs')
    current = sorted((old - removed) | added)
    require(len(current) == 2709 and sha(canonical(current)) == binding['current_trigger_domain_sha256'],
            'current metadata source domain differs')
    return current


def receipt_binding(binding):
    return {'schema': 'trnm-cpq1-current-metadata-owner-v1', 'binding_sha256': PROFILE_SHA256,
            'original_v4_profile_sha256': original_v4.PROFILE_SHA256,
            'metadata_execution_commit': binding['metadata_execution']['source_commit'],
            'metadata_execution_tree': binding['metadata_execution']['source_tree'],
            'metadata_original_job_id': binding['metadata_execution']['job_id'],
            'metadata_receipt_sha256': binding['metadata_record']['receipt_sha256'],
            'historical_metadata_execution_transferred': False,
            'native_executed_by_metadata_check': False}


def effective_profile(original, binding):
    original_v4.validate_profile(original)
    value = deepcopy(original)
    value['orchestration_paths'] = list(ORCHESTRATION)
    for path, old in original['workflow_transformations'].items():
        delta = binding['workflow_deltas'][path]
        require(delta['baseline_sha256'] == old['current_sha256'], 'workflow delta lost its original V4 owner')
        value['workflow_transformations'][path] = {
            'baseline_sha256': old['baseline_sha256'], 'current_sha256': delta['current_sha256'],
            'changes': [*deepcopy(old['changes']), *deepcopy(delta['changes'])]}
    for path, old in original['test_transformations'].items():
        delta = binding['code_deltas'][path]
        require(delta['baseline_sha256'] == old['current_sha256'], 'shared control import lost its original V4 owner')
        value['test_transformations'][path] = {
            **deepcopy(old), 'current_sha256': delta['current_sha256'],
            'changes': [*deepcopy(old['changes']), *deepcopy(delta['changes'])]}
    value['new_controls'] = deepcopy(binding['current_controls'])
    for path in original['new_workflow_sha256']:
        value['new_workflow_sha256'][path] = binding['workflow_deltas'][path]['current_sha256']
    value['source_trigger_inputs'] = trigger_successor(original['source_trigger_inputs'], binding)
    value['current_metadata_owner'] = receipt_binding(binding)
    return value


def load_profile(root):
    original, _ = original_v4.load_profile(root)
    binding, raw = load_binding(root)
    return effective_profile(original, binding), raw


def validate_profile(value):
    expected, _ = load_profile(ROOT)
    require(canonical(value) == canonical(expected), 'current metadata/original orchestration profile changed')
    return value


def compare_workflow_bytes(path, historical, current, profile):
    validate_profile(profile)
    binding, _ = load_binding(ROOT)
    original, _ = original_v4.load_profile(ROOT)
    restored = restore_delta(current, binding['workflow_deltas'][path])
    result = original_v4.compare_workflow_bytes(path, historical, restored, original)
    return {**result, 'metadata_baseline_sha256': sha(restored), 'current_sha256': sha(current)}


def compare_test_bytes(path, historical, current, profile):
    validate_profile(profile)
    binding, _ = load_binding(ROOT)
    original, _ = original_v4.load_profile(ROOT)
    restored = restore_delta(current, binding['code_deltas'][path])
    return original_v4.compare_test_bytes(path, historical, restored, original)


def validate_new_workflow(path, raw, profile):
    validate_profile(profile)
    binding, _ = load_binding(ROOT)
    original, _ = original_v4.load_profile(ROOT)
    original_v4.validate_new_workflow(path, restore_delta(raw, binding['workflow_deltas'][path]), original)


def actual_source_trigger_inputs(root):
    domain = set(original_v4.actual_source_trigger_inputs(root))
    provider = strict_json(read_regular(root, CURRENT_MUTABLE_INPUTS[0]))
    receipt = strict_json(read_regular(root, provider['metadata']['receipt_path']))
    domain.update(row['path'] for row in receipt['original_bindings'].values())
    return sorted(domain)


def verify_metadata_inputs(root, source, baseline, binding):
    provider_raw = source.read(CURRENT_MUTABLE_INPUTS[0])
    require(provider_raw == read_regular(root, CURRENT_MUTABLE_INPUTS[0]), 'current provider config differs from Git')
    provider = strict_json(provider_raw)
    require(canonical(provider['metadata']) == canonical(binding['metadata_record']),
            'metadata does not belong to the explicitly adopted execution')
    original_inputs = {}
    for path, row in binding['metadata_inputs'].items():
        raw = source.read(path)
        require(raw == baseline.read(path) == read_regular(root, path)
                and len(raw) == row['bytes'] and sha(raw) == row['sha256'],
                'current metadata original differs: ' + path)
        original_inputs[path] = raw
    record = strict_json(original_inputs[provider['metadata']['receipt_path']])
    require(record['original_bindings'] == binding['original_bindings']
            and record['input_sha256'] == binding['metadata_execution']['input_sha256'],
            'original metadata field/input bindings differ')
    for field, row in record['original_bindings'].items():
        value = strict_json(original_inputs[row['path']])
        require(sha(original_inputs[row['path']]) == row['sha256'], 'original field source digest differs')
        pointer = row['json_pointer']
        require(type(pointer) is str and (pointer == '' or pointer.startswith('/')), 'original JSON pointer invalid')
        if pointer:
            for key in pointer[1:].split('/'):
                value = value[key.replace('~1', '/').replace('~0', '~')]
        require(canonical(value) == canonical(record[field]), 'metadata field differs from original execution')
    identity = binding['metadata_execution']
    require((record['source_commit'], record['source_tree'], record['job_id'])
            == (identity['source_commit'], identity['source_tree'], identity['job_id']),
            'actual metadata execution identity differs')
    executed = GitSnapshot(root, identity['source_commit'])
    require(executed.tree == identity['source_tree'], 'actual A metadata tree differs')
    require(len(identity['input_sha256']) == 28, 'complete original workspace manifest/lock scope required')
    for path, digest in identity['input_sha256'].items():
        raw = source.read(path)
        require(raw == executed.read(path) == read_regular(root, path) and sha(raw) == digest,
                'current/executed metadata workspace input differs: ' + path)
        original_inputs[path] = raw
    executed.unchanged()
    return original_inputs


def inspect_repository_workflows(root, expected_commit=None):
    root = Path(root).absolute()
    current = GitSnapshot(root)
    baseline, historical = GitSnapshot(root, MIGRATION_BASE_COMMIT), GitSnapshot(root, BASELINE_COMMIT)
    require((baseline.commit, baseline.tree) == (MIGRATION_BASE_COMMIT, MIGRATION_BASE_TREE)
            and (historical.commit, historical.tree) == (BASELINE_COMMIT, BASELINE_TREE),
            'fixed B or original8339 source identity differs')
    if expected_commit is not None:
        require(current.commit == expected_commit, 'current metadata workflow owner differs')
    for module, path in ((sys.modules[__name__], SELF), (original_v4, original_v4.SELF),
                         (prior, 'scripts/ci/cpq1_ci_migration_v2.py'),
                         (historical_v3, 'scripts/ci/cpq1_ci_migration_v3.py')):
        checked_loaded(module, current, path)
    profile, raw = load_profile(root)
    binding, binding_raw = load_binding(root)
    original, original_raw = original_v4.load_profile(root)
    require(raw == binding_raw and original['commands'] == profile['commands'], 'original command argv changed')
    initial = {}
    for path in (*ORCHESTRATION, *original['preserved_source_sha256']):
        initial[path] = current.read(path)
        require(initial[path] == read_regular(root, path), 'current input differs from Git: ' + path)
    require(initial[PROFILE] == raw and initial[original_v4.PROFILE] == original_raw, 'binding/profile changed')
    for path, digest in original['preserved_source_sha256'].items():
        require(initial[path] == historical.read(path) and sha(initial[path]) == digest,
                'original historical/guard input changed: ' + path)
    preserved = {}
    for path, row in binding['preserved_b_source'].items():
        # Old metadata originals are historical Git objects, not current runtime
        # files. Sparse absence cannot substitute their precise Git identities.
        preserved[path] = current.read(path)
        require(preserved[path] == baseline.read(path) and len(preserved[path]) == row['bytes']
                and sha(preserved[path]) == row['sha256'], 'preserved B source changed: ' + path)
    for path, row in binding['code_deltas'].items():
        require(initial[path] == apply_delta(baseline.read(path), row), 'unreviewed current caller change: ' + path)
    workflows = [compare_workflow_bytes(path, historical.read(path), initial[path], profile) for path in WORKFLOWS]
    controls = [compare_test_bytes(path, historical.read(path), initial[path], profile) for path in TESTS]
    for path in original['new_workflow_sha256']:
        validate_new_workflow(path, initial[path], profile)
    old_profile = strict_json(historical.read(historical_v3.PROFILE))
    require(sha(historical.read(historical_v3.PROFILE)) == historical_v3.PROFILE_SHA256, 'actual V3 profile changed')
    historical_v3.validate_profile(old_profile)
    require(profile['original_v3_commands'] == old_profile['commands'], 'original argv lineage differs')
    for path, digest in original['historical_input_sha256'].items():
        require(sha(historical.read(path)) == digest, 'original historical snapshot changed')
    for row in original['historical_controls'].values():
        require(sha(initial[row['path']]) == row['sha256'] and named_tests(initial[row['path']]) == row['named_test_ids'],
                'historical 32/13/9 source or named IDs changed')
    mapping = binding['current_control_mapping']
    require(initial[CONTROL] == apply_delta(baseline.read(mapping['baseline_path']), mapping['delta'])
            and sha(initial[CONTROL]) == profile['new_controls']['sha256']
            and named_tests(initial[CONTROL]) == profile['new_controls']['named_test_ids'],
            'current controls lost exact original48 mapping or added refusal controls')
    validate_provider_script(initial[OLD_PROVIDER_SCRIPT], initial[PROVIDER_SCRIPT])
    initial.update(verify_metadata_inputs(root, current, baseline, binding))
    require(actual_source_trigger_inputs(root) == profile['source_trigger_inputs'],
            'actual metadata/native trigger closure differs')
    for path in WORKFLOWS:
        verify_trigger_domain(initial[path], (*initial, *preserved))
    verify_trigger_domain(initial[profile['separate_interop']['workflow']], (*initial, *preserved, *profile['source_trigger_inputs']))
    for path, value in initial.items():
        require(read_regular(root, path) == value == current.read(path), 'bound input changed during inspection: ' + path)
    for path, value in preserved.items():
        require(current.read(path) == value == baseline.read(path), 'preserved Git source changed: ' + path)
    current.unchanged(); baseline.unchanged(); historical.unchanged()
    return {'schema': SCHEMA, 'status': 'PASS_MIGRATION_BYTES_ONLY',
            'source_commit': current.commit, 'source_tree': current.tree,
            'baseline_commit': BASELINE_COMMIT, 'baseline_tree': BASELINE_TREE,
            'metadata_migration_baseline_commit': MIGRATION_BASE_COMMIT,
            'metadata_migration_baseline_tree': MIGRATION_BASE_TREE,
            'metadata_binding': receipt_binding(binding),
            'workflow_transformations': workflows, 'retained_named_controls': controls,
            'original_current_control_ids_retained': 48,
            'additional_metadata_control_ids': binding['additional_metadata_control_ids'],
            'original_main_commands_per_arch': 21, 'additional_original_command_argv_changes': 0,
            'historical_controls_owner': BASELINE_COMMIT, 'historical_controls_executed_by_this_check': False,
            'historical_v4_migration_accepted_new_metadata': False,
            'historical_359_evidence_transferred': False, 'current_provider': 'OpenSSL-3.5.10',
            'separate_interop_native_executed_by_this_check': False, 'qualification': dict(QUALIFICATION)}
