"""Read-only finite-record comparison; does not load or execute a model."""
import copy
import hashlib
import llm_base_material as base

OLD_PROFILE = 'trnm-smollm-full-captured-load-cpu-eager-fp32-fixed8-no-eos-stop-v3'
NEW_PROFILE = 'trnm-smollm-full-captured-load-cpu-eager-fp32-fixed8-no-eos-stop-v4'
SNAPSHOT_PROFILE = 'trnm-tokenizer-single-check-snapshot-v1'


def require(condition, message):
    if not condition:
        raise ValueError('V4_REFERENCE_COMPARISON: ' + message)


def digest(domain, value):
    return hashlib.sha256(domain + base.canonical(value)).hexdigest()


def compare_records(old, new):
    require(old['profile'] == OLD_PROFILE and new['profile'] == NEW_PROFILE, 'profiles')
    require(old['state'] == 'PASS_LOCAL_FULL_LOADED_DECODE_ONLY'
            and new['state'] == 'PASS_LOCAL_FULL_LOADED_DECODE_V4_ONLY', 'completed states')
    for record, version in ((old, 'v3'), (new, 'v4')):
        contract = record['contract']
        domain = ('trnm-loaded-decoder-research-state-' + version + '\0').encode()
        root = digest(domain, contract['loaded_state'])
        require(root == contract['loaded_state_sha256'] == record['final_loaded_state_sha256'],
                'complete state roots: ' + version)
        require(contract['loaded_state'] == record['final_loaded_state'], 'final state')
        require(digest(('trnm-loaded-decoder-research-contract-' + version + '\0').encode(),
                       contract) == record['contract_hash'], 'contract root')
        require(record['actual_cases'] == 2 and record['actual_forward_calls'] == 16
                and record['actual_generated_tokens'] == 16, 'finite counts')
        require(all(record[k] is False for k in (
            'production_qualified', 'ordinary_hepta_consumer_qualified', 'final_use_qualified',
            'quality_improvement_qualified', 'legacy_tests_reclassified', 'prior_pilot_reexecuted')),
            'qualification boundary')
    expected = copy.deepcopy(old['contract']['loaded_state'])
    normalized = copy.deepcopy(new['contract']['loaded_state'])
    require(normalized.pop('consumer_profile') == NEW_PROFILE, 'new state identity')
    require(normalized.pop('tokenizer_snapshot_api_profile') == SNAPSHOT_PROFILE,
            'new snapshot identity')
    require(normalized == expected, 'all actual loaded-state semantics')
    oc, nc = copy.deepcopy(old['contract']), copy.deepcopy(new['contract'])
    require(nc.pop('tokenizer_snapshot_api_profile') == SNAPSHOT_PROFILE, 'API identity')
    for c, version, profile in ((oc, 'v3', OLD_PROFILE), (nc, 'v4', NEW_PROFILE)):
        require(c.pop('schema') == 'trnm-loaded-decoder-research-contract-' + version, 'schema')
        require(c.pop('profile') == profile, 'contract profile')
        c.pop('loaded_state')
        c.pop('loaded_state_sha256')
    require(oc == nc, 'unchanged contract declarations')
    require(old['runtime_closure_sha256'] == new['runtime_closure_sha256'], 'runtime closure')
    require(old['source_inventory'] == new['source_inventory'], 'source tensor inventory')
    require(len(old['cases']) == len(new['cases']) == 2, 'case roster')
    rows = []
    for before, after in zip(old['cases'], new['cases']):
        for key in ('case', 'prompt_ids', 'prompt_tokens', 'rendered_prompt', 'generated_ids',
                    'generated_text_with_special_tokens', 'eos_token_positions', 'stop_reason',
                    'eos_does_not_stop_generation', 'is_model_quality_evaluation',
                    'actual_forward_calls', 'actual_generated_tokens',
                    'loop_excludes_full_checks_prompt_encoding_and_final_text_decode',
                    'loop_includes_light_guards_tensor_creation_and_logit_hashing'):
            require(before[key] == after[key], 'request field: ' + key)
        require(before['actual_forward_calls'] == before['actual_generated_tokens'] == 8, 'eight steps')
        for row, record in ((before, old), (after, new)):
            require(row['loaded_state_before'] == row['loaded_state_after']
                    == record['final_loaded_state_sha256'], 'request full roots')
        require(len(before['steps']) == len(after['steps']) == 8, 'step roster')
        for bs, ns in zip(before['steps'], after['steps']):
            for key in ('step', 'input_tokens', 'next_token_id', 'logits',
                        'forward_api_includes_mask_allocation_and_framework_dispatch'):
                require(bs[key] == ns[key], 'step/logits field: ' + key)
        rows.append({'case_id': before['case']['id'], 'logit_records_equal': 8,
                     'generated_ids': before['generated_ids'], 'semantic_fields_equal': True})
    return {'schema': 'trnm-v3-v4-finite-record-comparison-v1', 'state': 'PASS_FINITE_RECORDS_ONLY',
            'cases': rows, 'logit_records_equal': 16, 'generated_tokens_equal': 16,
            'all_loaded_semantics_equal_except_explicit_v4_identity': True,
            'new_identity_fields': ['consumer_profile', 'tokenizer_snapshot_api_profile'],
            'old_complete_state_sha256': old['final_loaded_state_sha256'],
            'new_complete_state_sha256': new['final_loaded_state_sha256'],
            'old_contract_sha256': old['contract_hash'], 'new_contract_sha256': new['contract_hash'],
            'full_root_equality_required': False, 'statistical_speedup_qualified': False,
            'production_qualified': False, 'ordinary_hepta_consumer_qualified': False,
            'final_use_qualified': False, 'new_model_execution_by_this_comparator': False}
