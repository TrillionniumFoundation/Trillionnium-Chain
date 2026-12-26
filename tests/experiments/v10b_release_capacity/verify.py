"""Validate the three original opt-in account controls and separate cost scopes."""
import argparse
import base64
from collections import defaultdict
import json
from pathlib import Path
import re
from statistics import median
import zlib
from collect import digest, need, project

HERE = Path(__file__).resolve().parent
PIN = 'f05bde591e8698f5837b4ca83b9fe148872807e40179385a89e64c20d8d9b5d7'
PHASES = ['producer_make', 'producer_admit', 'producer_activate', 'validator_admit', 'validator_activate']
TAIL = ['h20_full_state_and_capacity_checks', 'h21_growth_rejection_and_rollback_checks',
        'h21_refund_and_state_checks', 'h22_reentry_state_and_membership_proof',
        'side_branch_construction_and_admission', 'reorganization_fault_and_old_state_check',
        'first_cold_reopen_recovery_and_proof', 'second_cold_reopen_final_state_check']


def read():
    folder = HERE / 'records'
    meta = (folder / 'execution.json').read_bytes()
    need(digest(meta) == PIN, 'execution identity')
    data = json.loads(meta)
    raw = {}
    for name, info in data['records'].items():
        body = (folder / (name + '.z64')).read_text()
        b = zlib.decompress(base64.b64decode(''.join(body.splitlines()), validate=True))
        need(len(b) == info['bytes'] and digest(b) == info['sha256'], 'event stream')
        raw[name] = b
    return raw, data


def account(rows):
    need(len(rows) == 98 and rows[0]['debug_assertions'] is False, 'account execution')
    need(rows[-1]['cold_reopen_equal'] and rows[-1]['signed_transfers'] == 256 and
         rows[-1]['whole_node_performance_qualified'] is False, 'account boundary')
    samples = rows[1:-1]
    result = []
    for n, count in enumerate([4, 68, 132, 196, 260, 4]):
        pairs = []
        for pair in range(8):
            j = 16*n + 2*pair
            a, b = samples[j:j+2]
            if pair % 2:
                a, b = b, a
            need((a['arm'], b['arm']) == ('original', 'current'), 'order')
            keys = ['case', 'pair', 'block', 'height', 'account_count', 'complete_state_keys',
                    'result', 'visited_nodes']
            need(all(a[k] == b[k] for k in keys), 'pair equality')
            need(a['case'] == n and a['pair'] == pair and a['result'] == 'Ok(())', 'pair identity')
            need(a['account_count'] == count and a['visited_nodes'] == 2*count-1, 'tree visits')
            need(b['retained_statement_runs'] == b['visited_nodes'], 'reused statement runs')
            pairs.append((a['elapsed_ns'], b['elapsed_ns']))
        result.append(dict(case=n, accounts=count, original_median_ns=median(a for a, b in pairs),
                           current_median_ns=median(b for a, b in pairs),
                           current_faster=sum(a > b for a, b in pairs)))
    return result


def roots(rows):
    need(len(rows) == 413 and not rows[0]['debug_assertions'] and
         not rows[0]['source_authority'] and not rows[0]['business_acceptance_qualified'], 'root scope')
    results = []
    for count in [1024, 9216]:
        sample = [x for x in rows if x.get('accounts') == count and x['kind'] == 'root']
        need(len(sample) == 204 and len({x['root'] for x in sample}) == 1, 'root consensus within fixture')
        need(all(x['retained_account_rows'] == count for x in sample), 'row count')
        for rnd in range(51):
            group = sample[rnd*4:rnd*4+4]
            arms = [0, 1, 1, 0] if rnd % 2 == 0 else [1, 0, 0, 1]
            need([x['arm'] for x in group] == arms, 'crossed order')
            need([x['instance'] for x in group] == [0, 0, 1, 1], 'cache allocation')
            need(all(x['round'] == rnd and x['temperature'] == ('cold' if not rnd else 'warm')
                     for x in group), 'cache state')
        medians = []
        for arm in (0, 1):
            group = [x['elapsed_ns'] for x in sample if x['arm'] == arm]
            warm = sorted(group[2:])
            summary, = [x for x in rows if x.get('accounts') == count and x['arm'] == arm
                        and x['kind'] == 'summary']
            need(summary['cold_elapsed_ns'] == group[:2] and summary['warm_samples'] == len(warm) == 100,
                 'split temperatures')
            need([summary[k] for k in ['warm_p50_ns', 'warm_p99_ns', 'warm_max_ns']] ==
                 [warm[i] for i in (49, 98, 99)], 'nearest rank')
            medians.append(warm[49])
        results.append(dict(accounts=count, warm_nearest_rank_p50_ns=medians,
                            p50_ratio=round(medians[0]/medians[1], 5)))
    return results


def capacity(rows, meta):
    need(len(rows) == 218, 'stage events')
    expected = [(0, 'genesis_and_both_nodes_open')]
    expected += [(h, phase) for h in range(1, 21) for phase in PHASES]
    expected += list(zip([20, 21, 21, 22, 23, 23, 23, 23], TAIL))
    stages = defaultdict(list)
    for (h, name), start, end in zip(expected, rows[::2], rows[1::2], strict=True):
        need(start['event'] == 'begin' and end['event'] == 'end', 'phase order')
        need(all(x['height'] == h and x['phase'] == name for x in (start, end)), 'stage name')
        need(start['elapsed_seconds'] == 0 and end['elapsed_seconds'] > 0, 'duration')
        stages[name].append(end['elapsed_seconds'])
    need(meta['checker'] == dict(executed_tests=1, result='PASS', scope='named-libtest-execution-only',
                                 test=meta['463']['name']), 'upstream case checker')
    need(meta['genesis'].startswith('real 65515-key test genesis'), 'preallocation')
    values, seconds = meta['final'].split(', elapsed ')
    need(dict(item.split('=') for item in values.split(', ')) == dict(
        accepted_native_packets='24', signed_transactions='2', rejected_growth='1',
        full_keys='65536', quota_refund='1', recipient_reentry='1', reorg_cut='detach:0',
        cold_reopens='2', synthetic_preallocated_genesis='true'), 'final event')
    sums = {k: sum(v) for k, v in stages.items()}
    total = float(seconds.removesuffix('s'))
    need(sum(sums.values()) <= total, 'no overlapping stage sum')
    first = sum(sums[k] for k in PHASES)
    admit = sums['validator_admit']
    return dict(total_seconds=total, phases_seconds={k: round(v, 6) for k, v in sums.items()},
                first_twenty_seconds=round(first, 5), validator_admission_fraction=round(admit/first, 6),
                first_twenty_optimistic_speedup_if_admission_free=round(first/(first-admit), 5),
                unassigned_seconds=round(total-sum(sums.values()), 5))


def derive(raw, meta):
    catalog = HERE.parent / 'v10b_selector_readback' / 'records' / 'rust.json'
    base = json.loads(catalog.read_bytes())
    names = {i: n for r in base.values() for b in r['tests'].values()
             for i, n, state in b['hits'] if state == 'ignored'}
    for i in (454, 459, 463):
        item = meta[str(i)]
        need(item['name'] == names[i] and item['result'].startswith('ok. 1 passed;'), 'original case')
        need(item['binary_sha256'] == meta['454']['binary_sha256'], 'shared executable')
    cases = {k: [json.loads(line) for line in b.splitlines()] for k, b in raw.items()}
    need(cases['verify'][0]['binary_sha256'] == meta['454']['binary_sha256'], 'binary observation')
    return dict(verification=account(cases['verify']), digest=roots(cases['roots']),
                capacity=capacity(cases['capacity'], meta))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--logs', type=Path)
    p.add_argument('--emit', type=Path)
    args = p.parse_args()
    records, data = read()
    if args.logs:
        need(project(args.logs) == (records, data), 'original logs')
    result = derive(records, data)
    if args.emit:
        args.emit.write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
    else:
        need(result == json.loads((HERE / 'summary.json').read_bytes()), 'derived totals')
    print(json.dumps(result, sort_keys=True))
