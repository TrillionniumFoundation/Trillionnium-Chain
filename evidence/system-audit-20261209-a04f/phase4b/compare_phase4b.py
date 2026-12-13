"""Read the unchanged 12-row profile and compare two completed campaigns.

Cross-campaign ratios are descriptive matched tuples, not randomised causal
estimates. Within each campaign the old/strong observations remain paired.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / 'phase4'
spec = importlib.util.spec_from_file_location('profile_reader', PRIOR / 'analyze_strong_matched.py')
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)


def load(path):
    raw = path.read_bytes()
    records = [reader.load_json(line) for line in raw.decode().splitlines() if line.strip()]
    return raw, records, reader.validate(records)


def distribution(values):
    return {'values': values, 'median': statistics.median(values), 'range': [min(values), max(values)]}


def main():
    old_raw, old_records, old_rows = load(PRIOR / '17-strong-matched.stdout.jsonl')
    new_raw, new_records, new_rows = load(ROOT / '26-strong-matched.stdout.jsonl')
    assert hashlib.sha256(old_raw).hexdigest() == '24f2b6219da1fa913ff581237c1834e1150e06a968edb40a47692fc7da1bcef9'
    fixed_keys = [
        'schema', 'event', 'qualification', 'production_activation', 'payload_bytes',
        'expected_observations', 'repetitions_per_mode', 'frozen_order', 'source_work_arms',
        'per_peer_limits', 'aggregate_limits', 'original_deadline_after_experiment_start_ns',
        'request_timeout_ns', 'expected_connections', 'owner_lifetime',
        'strong_fixture_scan_attempts', 'strong_fixture_reserved_payload_bytes',
        'strong_fixture_reserved_chunks', 'content_commitment_sha512', 'member_payload_sha512',
        'payload_sha256', 'manifest_id', 'mapping_id', 'release_plan_commitment',
        'tensor_contract', 'complete_fixture_and_tensor_validated', 'source_sha256',
    ]
    assert {k: old_records[0][k] for k in fixed_keys} == {k: new_records[0][k] for k in fixed_keys}
    new_analysis = {'schema': 'trnm-strong-matched-readback-v1', 'qualification': 'HOLD_NO_GO',
                    'raw_sha256': hashlib.sha256(new_raw).hexdigest(), 'observations': len(new_rows),
                    'registration_count': 1, 'source_final_count': 2, 'original_caps_and_owner_continuity': 'PASS',
                    'negative_reader_controls': reader.negative_controls(new_records),
                    **reader.summarize(new_rows),
                    'scope': 'Unchanged phase4 observer/profile on exactly reviewed optimisation; same-host local observation only.'}
    (ROOT / 'strong_matched_analysis.json').write_text(json.dumps(new_analysis, indent=2) + '\n')
    before = {(r['repeat'], r['mode']): r for r in old_rows}
    after = {(r['repeat'], r['mode']): r for r in new_rows}
    fields = ['fully_validated_goodput_mib_s', 'transfer_goodput_mib_s',
              'fully_validated_process_cpu_ns', 'complete_transfer_process_cpu_ns',
              'client_fetch_thread_cpu_ns']
    cross = []
    for mode in sorted({r['mode'] for r in old_rows}):
        row = {'mode': mode, 'n': 3}
        for field in fields:
            row[field + '_optimized_over_baseline'] = distribution([after[(i, mode)][field] / before[(i, mode)][field] for i in range(3)])
        for i in range(3):
            for credit in ['source_read_credit_delta', 'source_chunk_hash_credit_delta']:
                assert sum(s[credit] for s in before[(i, mode)]['sources']) == sum(s[credit] for s in after[(i, mode)]['sources'])
        cross.append(row)
    normalized = []
    for peers in [1, 2]:
        row = {'peers': peers, 'n': 3, 'definition': '(strong/old within optimized campaign) / (strong/old within baseline campaign)'}
        old_mode, strong_mode = f'parallel_{peers}_w64', f'strong_parallel_{peers}_w64'
        for field in fields:
            ratios = []
            for i in range(3):
                initial = before[(i, strong_mode)][field] / before[(i, old_mode)][field]
                current = after[(i, strong_mode)][field] / after[(i, old_mode)][field]
                ratios.append(current / initial)
            row[field + '_normalized_ratio'] = distribution(ratios)
        normalized.append(row)
    result = {'schema': 'trnm-strong-hash-optimization-readback-v1', 'qualification': 'HOLD_NO_GO',
              'baseline_raw_sha256': hashlib.sha256(old_raw).hexdigest(), 'optimized_raw_sha256': hashlib.sha256(new_raw).hexdigest(),
              'reader_sha256': hashlib.sha256((PRIOR / 'analyze_strong_matched.py').read_bytes()).hexdigest(),
              'baseline_observations': 12, 'optimized_observations': 12, 'fixed_profile_and_content_and_observer_identical': True,
              'source_read_and_hash_credit_per_tuple_unchanged': True,
              'cross_campaign_matched_tuple_ratios': cross, 'normalized_within_campaign_strong_old_ratios': normalized,
              'limits': ['two temporally separate completed campaigns', 'not randomized cross-campaign causal evidence',
                         'three observations per mode; no p99/CI/SLA qualification', 'same-host synthetic member; no WAN/full-model claim',
                         'all old/strong complete payload and resource checks retained; no source credits lowered']}
    (ROOT / 'optimization_comparison.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'result': 'PASS_UNCHANGED_FULL_PROFILE_READBACK', 'rows_per_campaign': 12,
                      'raw_sha256': result['optimized_raw_sha256'], 'negative_controls': 6}))


if __name__ == '__main__':
    main()
