"""Strict readback of the fixed twelve-row local observer contract.

This validates provenance/counters reported by one controlled process. It does
not make the reporter an independent validator or qualify a public network.
"""
import argparse
import copy
import hashlib
import json
import math
import statistics
from pathlib import Path

SCHEMA = 'trnm-bep52-strong-matched-v1'
PAYLOAD = 32 << 20
NS = 1_000_000_000
NETWORK = ('connections', 'received_bytes', 'sent_bytes', 'received_messages', 'sent_messages', 'refused_connections')
WORK = ('chunk_loads', 'reserved_logical_read_bytes', 'reserved_chunk_hash_bytes', 'cpu_time_ns', 'cpu_scopes')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exact_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'duplicate JSON key')
        result[key] = value
    return result


def load_json(text):
    return json.loads(text, object_pairs_hook=exact_object,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError('nonfinite JSON')))


def matrix():
    tuples = []
    for repeat in range(3):
        for shift in range(2):
            two = (repeat + shift) % 2 == 1
            pair = ['parallel_2_w64', 'strong_parallel_2_w64'] if two else ['parallel_1_w64', 'strong_parallel_1_w64']
            for arm in range(2):
                tuples.append([repeat, pair[(arm + repeat + int(two)) % 2]])
    return tuples


def policy(peer):
    connections = [12, 6][peer]
    chunks, blocks = 8, 2048
    loads = 2 * chunks * connections
    return {
        'max_connections_per_arm': connections,
        'max_received_bytes_per_arm': connections * PAYLOAD + (16 << 20),
        'max_sent_bytes_per_arm': connections * PAYLOAD + (16 << 20),
        'max_messages_per_arm': connections * (2 * blocks + 32) + 512,
        'source_budget_on': {
            'max_chunk_loads': loads,
            'max_reserved_logical_read_bytes': loads * 2 * (4 << 20),
            'max_reserved_chunk_hash_bytes': loads * (32 << 20) + (1 << 20),
            'max_thread_cpu_ns': 10 * NS,
        },
        'never_replenished_between_connections': True,
    }


def validate(records):
    require(len(records) == 15, 'whole denominator is 1 registration + 12 observations + 2 finals')
    require(all(r['schema'] == SCHEMA and r['qualification'] == 'HOLD_NO_GO' and r['production_activation'] is False for r in records), 'scope/schema changed')
    registration = records[0]
    require(registration['event'] == 'preregistered_limits', 'preregistration first')
    require(registration['payload_bytes'] == PAYLOAD and registration['expected_observations'] == 12, 'payload/denominator')
    require(registration['frozen_order'] == matrix(), 'exact preregistered order')
    require(registration['expected_connections'] == [12, 6] and registration['source_work_arms'] == ['on'], 'connections/arms')
    require(registration['per_peer_limits'] == [policy(0), policy(1)], 'fixed source caps')
    policies = [policy(0), policy(1)]
    aggregate = {'logical_sources': 2,
                 'max_connections': sum(p['max_connections_per_arm'] for p in policies),
                 'max_received_bytes': sum(p['max_received_bytes_per_arm'] for p in policies),
                 'max_sent_bytes': sum(p['max_sent_bytes_per_arm'] for p in policies),
                 'max_messages': sum(p['max_messages_per_arm'] for p in policies),
                 'source_budget_on': {key: sum(p['source_budget_on'][key] for p in policies) for key in policies[0]['source_budget_on']}}
    require(registration['aggregate_limits'] == aggregate, 'fixed aggregate caps')
    require(registration['original_deadline_after_experiment_start_ns'] == 500 * NS and registration['request_timeout_ns'] == 5 * NS, 'fixed deadlines')
    require(registration['complete_fixture_and_tensor_validated'] is True and registration['strong_fixture_scan_attempts'] == 1, 'actual fixture')
    require(len(registration['content_commitment_sha512']) == 128 and len(registration['member_payload_sha512']) == 128, 'strong commitment width')
    last_network = {p: {key: 0 for key in NETWORK} for p in range(2)}
    last_work = {p: {**{key: 0 for key in WORK}, 'cpu_clock_fault': False, 'refusal_latched': False} for p in range(2)}
    observations = []
    last_elapsed = -1
    for sequence, record in enumerate(records[1:13]):
        require(record['event'] == 'observation' and record['sequence'] == sequence, 'observation sequence')
        for key in ('content_commitment_sha512', 'manifest_id', 'payload_sha256'):
            require(record[key] == registration[key], 'row expected pin changed: ' + key)
        require(record['proxy_one_way_delay_ns'] == 10_000_000 and record['proxy_queue_segments'] == 64 and record['proxy_segment_bytes'] == 16384, 'proxy profile')
        row = record['observation']
        require([row['repeat'], row['mode']] == matrix()[sequence], 'fixed tuple/order')
        strong = row['mode'].startswith('strong_')
        count = 2 if row['mode'].endswith('2_w64') else 1
        require(row['status'] == 'PASS_LOCAL_OBSERVATION', 'failed row retained, cannot pass matrix')
        require(row['source_budget_on'] is True and row['strong_content_requested'] is strong, 'entry profile')
        require(row['entry'] == ('explicit_parallel_with_content_v2' if strong else 'original_parallel_v1'), 'actual entry')
        require(row['strong_content_verified_by_native_entry'] is strong, 'native strong scope')
        require(row['complete_payload_verified'] is True and row['wire_counts_agree_at_client_proxy_source'] is True, 'payload/wire flags')
        require(row['payload_bytes'] == PAYLOAD and row['downloaded_bytes'] == PAYLOAD and row['downloaded_chunks'] == 8 and row['cached_chunks_at_entry'] == 0 and row['completed_fetches'] == 1, 'fresh full download')
        require(row['expected_peers'] == count and row['supplying_peers'] == count and row['active_peers'] == count, 'actual supplying peers')
        require(row['original_payload_staging_bound'] == count * (4 << 20) and 0 < row['observed_peak_staged_payload_bytes'] <= row['original_payload_staging_bound'], 'original staging bound')
        require(row['client_error'] is None and row['source_receipt_errors'] == [] and row['proxy_errors'] == [], 'operation error')
        elapsed = row['experiment_elapsed_before_ns']
        require(last_elapsed < elapsed < 500 * NS and 0 < row['original_deadline_remaining_before_ns'] <= 500 * NS - elapsed, 'shared original deadline')
        last_elapsed = elapsed
        require(0 < row['client_fetch_wall_ns'] <= row['complete_transfer_wall_ns'] <= row['fully_validated_wall_ns'], 'nested timing')
        require(elapsed + row['fully_validated_wall_ns'] < 500 * NS, 'measured full readback inside original campaign deadline')
        require(0 <= row['complete_transfer_process_cpu_ns'] <= row['fully_validated_process_cpu_ns'], 'nested process CPU')
        for field in ('client_fetch_thread_cpu_ns', 'independent_validation_process_cpu_ns', 'independent_validation_wall_ns'):
            require(isinstance(row[field], int) and row[field] >= 0, 'actual integer timing: ' + field)
        for prefix in ('transfer', 'fully_validated'):
            wall = row['complete_transfer_wall_ns'] if prefix == 'transfer' else row['fully_validated_wall_ns']
            require(math.isclose(row[prefix + '_goodput_mib_s'], 32.0 * NS / wall, rel_tol=1e-12), 'goodput arithmetic')
        require(len(row['sources']) == count and len(row['proxy_wire_bytes']) == count, 'complete source/proxy receipts')
        client = row['client_network']
        require(client['connections'] == count and client['refused_connections'] == 0, 'client original connections')
        require(client['received_bytes'] <= 64 << 20 and client['sent_bytes'] <= 64 << 20, 'client byte cap')
        require(client['received_messages'] + client['sent_messages'] <= 10_000, 'client messages cap')
        sent = received = 0
        for peer, source in enumerate(row['sources']):
            require(source['logical_source_peer'] == peer and source['budget_on'] is True and source['operation_id'] == bytes([238 + peer] * 32).hex(), 'source owner identity')
            require(source['original_deadline_preserved'] is True and source['error'] is None, 'source deadline/error')
            before, after = source['network_before'], source['network_after']
            require(before == last_network[peer], 'network owner reset/discontinuity')
            require(after['connections'] == before['connections'] + 1 and after['refused_connections'] == 0, 'source connection accounting')
            require(all(isinstance(after[k], int) and after[k] >= before[k] for k in NETWORK), 'monotonic source network')
            limits = policy(peer)
            require(after['connections'] <= limits['max_connections_per_arm'] and after['received_bytes'] <= limits['max_received_bytes_per_arm'] and after['sent_bytes'] <= limits['max_sent_bytes_per_arm'], 'source byte/connection cap')
            require(after['received_messages'] + after['sent_messages'] <= limits['max_messages_per_arm'], 'source message cap')
            work_before, work_after = source['source_work_before'], source['source_work_after']
            require(work_before == last_work[peer], 'work owner reset/discontinuity')
            require(all(isinstance(work_after[k], int) and work_after[k] >= work_before[k] for k in WORK), 'monotonic source work')
            require(work_after['cpu_clock_fault'] is False and work_after['refusal_latched'] is False, 'source work fault/refusal')
            for key, cap in [('chunk_loads', 'max_chunk_loads'), ('reserved_logical_read_bytes', 'max_reserved_logical_read_bytes'), ('reserved_chunk_hash_bytes', 'max_reserved_chunk_hash_bytes'), ('cpu_time_ns', 'max_thread_cpu_ns')]:
                require(work_after[key] <= limits['source_budget_on'][cap], 'source work cap: ' + key)
            for field, counter in [('source_work_cpu_delta_ns', 'cpu_time_ns'), ('source_chunk_load_delta', 'chunk_loads'), ('source_read_credit_delta', 'reserved_logical_read_bytes'), ('source_chunk_hash_credit_delta', 'reserved_chunk_hash_bytes')]:
                require(source[field] == work_after[counter] - work_before[counter], 'source delta arithmetic')
            up = after['received_bytes'] - before['received_bytes']
            down = after['sent_bytes'] - before['sent_bytes']
            require(row['proxy_wire_bytes'][peer] == [up, down], 'proxy/source wire mismatch')
            sent += down
            received += up
            last_network[peer] = after
            last_work[peer] = work_after
        require(sent == client['received_bytes'] and received == client['sent_bytes'], 'client/source wire mismatch')
        observations.append(row)
    for peer, record in enumerate(records[13:]):
        require(record['event'] == 'source_final' and record['logical_source_peer'] == peer and record['error'] is None, 'final source identity/error')
        state = record['state']
        require(state['budget_on_operation'] == bytes([238 + peer] * 32).hex() and state['budget_off_operation'] == bytes([236 + peer] * 32).hex(), 'final operation identity')
        require(state['budget_on_network'] == last_network[peer] and state['budget_on_source_work'] == last_work[peer], 'source final continuity')
        require(state['budget_on_network']['connections'] == [12, 6][peer] and state['budget_off_network'] == {key: 0 for key in NETWORK}, 'full final connection denominator')
        require(state['policy'] == policy(peer), 'final policy unchanged')
    return observations


def summarize(rows):
    groups = []
    for mode in sorted(set(r['mode'] for r in rows)):
        sample = [r for r in rows if r['mode'] == mode]
        item = {'mode': mode, 'n': len(sample)}
        values = {
            'fully_validated_goodput_mib_s': [r['fully_validated_goodput_mib_s'] for r in sample],
            'transfer_goodput_mib_s': [r['transfer_goodput_mib_s'] for r in sample],
            'fully_validated_process_cpu_ms': [r['fully_validated_process_cpu_ns'] / 1e6 for r in sample],
            'complete_transfer_process_cpu_ms': [r['complete_transfer_process_cpu_ns'] / 1e6 for r in sample],
            'native_client_thread_cpu_ms': [r['client_fetch_thread_cpu_ns'] / 1e6 for r in sample],
            'source_thread_cpu_ms': [sum(s['source_thread_cpu_ns'] for s in r['sources']) / 1e6 for r in sample],
            'source_logical_read_credit_ratio': [sum(s['source_read_credit_delta'] for s in r['sources']) / PAYLOAD for r in sample],
            'source_hash_credit_ratio': [sum(s['source_chunk_hash_credit_delta'] for s in r['sources']) / PAYLOAD for r in sample],
            'independent_validation_wall_ms': [r['independent_validation_wall_ns'] / 1e6 for r in sample],
        }
        for key, value in values.items():
            item[key] = {'median': statistics.median(value), 'range': [min(value), max(value)]}
        groups.append(item)
    by_tuple = {(r['repeat'], r['mode']): r for r in rows}
    paired = []
    comparisons = [(f'parallel_{n}_w64', f'strong_parallel_{n}_w64', f'whole_strong_entry_vs_old_{n}_peer') for n in [1, 2]]
    comparisons += [(p + 'parallel_1_w64', p + 'parallel_2_w64', p + 'two_vs_one_peer') for p in ['', 'strong_']]
    for before, after, name in comparisons:
        item = {'comparison': name, 'n': 3}
        for field in ['fully_validated_goodput_mib_s', 'transfer_goodput_mib_s', 'fully_validated_process_cpu_ns', 'complete_transfer_process_cpu_ns', 'client_fetch_thread_cpu_ns']:
            ratios = [by_tuple[(i, after)][field] / by_tuple[(i, before)][field] for i in range(3)]
            item[field + '_ratio_after_over_before'] = {'paired': ratios, 'median_paired_ratio': statistics.median(ratios), 'range': [min(ratios), max(ratios)]}
        paired.append(item)
    return {'groups': groups, 'paired_comparisons': paired}


def negative_controls(records):
    variants = {}
    x = copy.deepcopy(records); x[2] = copy.deepcopy(x[1]); variants['duplicate_tuple'] = x
    x = copy.deepcopy(records); x[1]['observation']['proxy_wire_bytes'][0][0] += 1; variants['wire_corruption'] = x
    x = copy.deepcopy(records); x[2]['observation']['sources'][0]['network_before']['connections'] = 0; variants['owner_reset'] = x
    x = copy.deepcopy(records); x[1]['observation']['complete_payload_verified'] = False; variants['payload_unverified'] = x
    x = copy.deepcopy(records); x[1]['content_commitment_sha512'] = '0' * 128; variants['changed_expected_pin'] = x
    x = copy.deepcopy(records); x[-1]['state']['budget_on_network']['sent_bytes'] -= 1; variants['final_discontinuity'] = x
    results = {}
    for name, mutated in variants.items():
        try:
            validate(mutated)
        except (ValueError, KeyError, TypeError) as error:
            results[name] = {'status': 'REFUSED', 'reason': str(error)}
        else:
            raise AssertionError('negative control accepted: ' + name)
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('raw_log', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    raw = args.raw_log.read_bytes()
    records = [load_json(line) for line in raw.decode().splitlines() if line.strip()]
    rows = validate(records)
    result = {'schema': 'trnm-strong-matched-readback-v1', 'qualification': 'HOLD_NO_GO',
              'raw_sha256': hashlib.sha256(raw).hexdigest(), 'observations': len(rows),
              'registration_count': 1, 'source_final_count': 2, 'original_caps_and_owner_continuity': 'PASS',
              'negative_reader_controls': negative_controls(records), **summarize(rows),
              'scope': 'One physical host, warm/unspecified source pages, 20ms delay proxy, synthetic 32MiB member; no WAN, model-load, p99, independence, SLA or standalone SHA512 speed claim.'}
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'result': 'PASS_LOCAL_EVIDENCE_READBACK', 'rows': len(rows), 'raw_sha256': result['raw_sha256']}))


if __name__ == '__main__':
    main()
