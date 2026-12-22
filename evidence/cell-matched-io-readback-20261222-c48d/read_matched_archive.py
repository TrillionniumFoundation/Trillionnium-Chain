#!/usr/bin/env python3
"""Recompute one pinned historical storage matrix; never execute archive code."""
import argparse
from collections import Counter
from decimal import Decimal
from fractions import Fraction
import hashlib
import io
import json
import lzma
from pathlib import Path, PurePosixPath
import statistics
import tarfile

ARCHIVE_SHA = '02f7d1e40ae5f52e408b55f0eda61da3c0920444f708cb59dcb2605d9c2da92a'
COMMITS = {'baseline':'120028cc1ec2212e714c9db599973da88e0c73ef','candidate':'50ac96cddeb58521d411517573a1e55423b12999'}
RAW_SHA = {'baseline':'97a55742a75678d42a9ca5ce1f63a6bd23569963e797ef91c4fbd3f4d306175e','candidate':'1a413ac32fe870e70f17b3a7374c20f4a84b76609e58632bf4ab666935491be1'}
SOURCE_SHA = {'observer':'5f88ea52fe523b43f9b102f75595036e336799f93c9fc30c8843fbdfe67ed151','fixture':'9c235f2a6d47f078a2aa3e5851948db551a050fb7362962193b7a9b7265976a6','sources':'608eb706cfab0202427a5e78f871dcbffc3103a581b06339dc22e2bb463c523f'}
PAYLOADS = (8 << 20, 32 << 20)
MODES = ('window_w64','parallel_1_w64','parallel_2_w64')
NET = ('connections','received_bytes','sent_bytes','received_messages','sent_messages','refused_connections')
WORK = ('cpu_time_ns','chunk_loads','reserved_logical_read_bytes','reserved_chunk_hash_bytes','cpu_scopes')
PINS = ('manifest_id','mapping_id','payload_sha256','release_plan_commitment','tensor_contract')


def check(value, message):
    if not value:
        raise ValueError(message)


def integer(value):
    check(type(value) is int and 0 <= value < 1 << 128, 'invalid integer counter')
    return value


def unique(pairs):
    result = {}
    for key, value in pairs:
        check(key not in result, 'duplicate JSON key')
        result[key] = value
    return result


def decode(raw):
    def reject(value):
        raise ValueError('nonfinite JSON number: ' + value)
    return json.loads(raw, parse_float=Decimal, parse_constant=reject, object_pairs_hook=unique)


def close(left, right):
    left, right = Fraction(left), Fraction(right)
    check(abs(left-right) <= max(Fraction(1,10**10), abs(right)/10**12), 'recomputed numeric value disagrees')


def read_selected(path):
    compressed = path.read_bytes()
    check(len(compressed) == 182460 and hashlib.sha256(compressed).hexdigest() == ARCHIVE_SHA, 'archive identity')
    decoder = lzma.LZMADecompressor(memlimit=64 << 20)
    expanded = decoder.decompress(compressed, max_length=(64 << 20)+1)
    check(len(expanded) <= 64 << 20 and decoder.eof and not decoder.unused_data, 'decompression bound')
    needed = ['analysis/comparison.json']
    for arm in COMMITS:
        needed += [f'{arm}/evidence-matched-v1/{name}' for name in ('matched-io-v2.jsonl','plan.json','receipt.json','native.receipt.json','binary-before.json','binary-after.json','full-source-before.json','full-source-after.json')]
    selected, names = {}, set()
    with tarfile.open(fileobj=io.BytesIO(expanded), mode='r:') as archive:
        for member in archive.getmembers():
            path = PurePosixPath(member.name)
            check(not path.is_absolute() and '..' not in path.parts and '\\' not in member.name, 'unsafe member path')
            check(member.name not in names and (member.isdir() or member.isreg()), 'duplicate/link/special member')
            check(path.parts and 0 <= member.size <= 8 << 20, 'member scope or size')
            names.add(member.name)
        check(len(names) == 197, 'archive member denominator')
        roots = {PurePosixPath(name).parts[0] for name in names}
        check(len(roots) == 1, 'archive must have one root directory')
        prefix = roots.pop() + '/'
        manifests = [PurePosixPath(name).name for name in names
                     if len(PurePosixPath(name).parts) == 2 and name.endswith('.manifest.json')]
        check(len(manifests) == 1, 'archive must have one root manifest')
        manifest_name = manifests[0]
        needed.append(manifest_name)
        for name in needed:
            member = archive.getmember(prefix+name)
            check(member.isreg(), 'selected member not regular')
            selected[name] = archive.extractfile(member).read()
    manifest = decode(selected[manifest_name])
    entries = {item['relative_path']:item for item in manifest['files']}
    check(len(entries) == manifest['files_count'] == len(manifest['files']), 'manifest denominator')
    for name, data in selected.items():
        if name.endswith('.manifest.json'):
            continue
        check(entries[name]['bytes'] == len(data) and entries[name]['sha256'] == hashlib.sha256(data).hexdigest(), 'member manifest identity')
    return selected


def audit_rows(rows):
    check(len(rows) == 42 and Counter(r['event'] for r in rows) == {'preregistered_limits':2,'observation':36,'source_final':4}, 'row/event denominator')
    registrations, finals, last_net, last_work, operations, last_elapsed = {}, {}, {}, {}, {}, {}
    records, seen = [], set()
    for row in rows:
        check(row['schema'] == 'trnm-bep52-matched-io-throughput-owned-v2', 'schema')
        if row['event'] == 'preregistered_limits':
            payload = row['payload_bytes']
            check(payload in PAYLOADS and payload not in registrations, 'registration identity')
            check(row['modes'] == list(MODES) and row['source_work_arms'] == ['off','on'] and row['repetitions_per_arm_mode'] == 3, 'matrix scope')
            check(row['source_sha256'] == SOURCE_SHA, 'observer source identity')
            check(row['request_timeout_ns'] == 5_000_000_000 and row['original_deadline_after_experiment_start_ns'] == 500_000_000_000, 'original time bounds')
            check([p['max_connections_per_arm'] for p in row['per_peer_limits']] == [9,3], 'connection bounds')
            check(all(p['never_replenished_between_connections'] is True and p['source_budget_on']['max_thread_cpu_ns'] == 10_000_000_000 for p in row['per_peer_limits']), 'persistent budget profile')
            check(row['qualification'] == 'HOLD_NO_GO' and row['production_activation'] is False, 'qualification')
            registrations[payload] = row
            continue
        if row['event'] == 'source_final':
            key = (row['payload_bytes'],row['logical_source_peer'])
            check(key not in finals and row['error'] is None, 'source final identity/error')
            finals[key] = row['state']
            continue
        obs = row['observation']
        payload, on, mode, repeat = obs['payload_bytes'],obs['source_budget_on'],obs['mode'],obs['repeat']
        check(type(on) is bool and mode in MODES and type(repeat) is int and repeat in range(3), 'observation identity')
        key = (payload,on,mode,repeat)
        check(key not in seen and payload in registrations, 'duplicate or unregistered observation')
        seen.add(key)
        reg = registrations[payload]
        check(row['manifest_id'] == reg['manifest_id'] and row['payload_sha256'] == reg['payload_sha256'], 'payload pin')
        check(row['proxy_one_way_delay_ns'] == 10_000_000 and row['proxy_queue_segments'] == 64 and row['proxy_segment_bytes'] == 16384, 'proxy profile')
        check(row['qualification'] == 'HOLD_NO_GO' and row['production_activation'] is False and row['physical_io_and_peak_rss_measured'] is False, 'scope flags')
        check(obs['status'] == 'PASS_LOCAL_OBSERVATION' and obs['complete_payload_verified'] is True and obs['wire_counts_agree_at_client_proxy_source'] is True, 'native outcome')
        check(obs['client_error'] is None and not obs['proxy_errors'] and not obs['source_receipt_errors'], 'native errors')
        wall, fetch = integer(obs['complete_transfer_wall_ns']), integer(obs['client_fetch_wall_ns'])
        elapsed, remaining = integer(obs['experiment_elapsed_before_ns']), integer(obs['original_deadline_remaining_before_ns'])
        check(0 < fetch <= wall <= remaining and elapsed >= last_elapsed.get(payload,0) and elapsed+remaining <= 500_000_000_000, 'timer/deadline continuity')
        last_elapsed[payload] = elapsed
        rate = Fraction(integer(payload)*10**9, (1 << 20)*wall)
        close(obs['verified_goodput_mib_s'], rate)
        peers = 2 if mode == 'parallel_2_w64' else 1
        check(obs['active_peers'] == obs['supplying_peers'] == peers and [s['logical_source_peer'] for s in obs['sources']] == list(range(peers)), 'source roster')
        check(0 < obs['original_payload_staging_bound_or_observed_peak'] <= peers*(4 << 20), 'staging bound')
        client = obs['client_network']
        for field in NET:
            integer(client[field])
        check(client['connections'] == peers and client['refused_connections'] == 0, 'client connections')
        sent = received = source_cpu = 0
        for source in obs['sources']:
            peer = source['logical_source_peer']; owner = (payload,on,peer)
            before, after = source['network_before'],source['network_after']
            check(source['budget_on'] is on and source['error'] is None and source['original_deadline_preserved'] is True, 'source status')
            check(before == last_net.get(owner,dict.fromkeys(NET,0)), 'source network continuity')
            check(all(integer(after[k]) >= integer(before[k]) for k in NET), 'negative network delta')
            check(after['connections']-before['connections'] == 1 and after['refused_connections'] == 0, 'source connection count')
            policy = reg['per_peer_limits'][peer]
            check(after['connections'] <= policy['max_connections_per_arm'] and after['received_bytes'] <= policy['max_received_bytes_per_arm'] and after['sent_bytes'] <= policy['max_sent_bytes_per_arm'] and after['received_messages']+after['sent_messages'] <= policy['max_messages_per_arm'], 'transport budget')
            operation = bytes([228+peer+(2 if on else 0)]*32).hex()
            check(source['operation_id'] == operation == operations.get(owner,operation), 'operation continuity')
            operations[owner],last_net[owner] = operation,after
            sent += after['sent_bytes']-before['sent_bytes']; received += after['received_bytes']-before['received_bytes']
            cpu = integer(source['source_thread_cpu_ns']); source_cpu += cpu
            delta_fields = {'cpu_time_ns':'source_work_cpu_delta_ns','chunk_loads':'source_chunk_load_delta','reserved_logical_read_bytes':'source_read_credit_delta','reserved_chunk_hash_bytes':'source_chunk_hash_credit_delta'}
            if on:
                wb,wa = source['source_work_before'],source['source_work_after']
                zero = dict.fromkeys(WORK,0) | {'cpu_clock_fault':False,'refusal_latched':False}
                check(wb == last_work.get(owner,zero), 'source work continuity')
                check(all(integer(wa[k]) >= integer(wb[k]) for k in WORK), 'negative work delta')
                check(wa['cpu_clock_fault'] is False and wa['refusal_latched'] is False, 'work fault/refusal')
                check(all(wa[k]-wb[k] == source[v] for k,v in delta_fields.items()), 'work delta readout')
                check(wa['cpu_scopes']-wb['cpu_scopes'] == 1 and source['source_work_cpu_delta_ns'] <= cpu, 'CPU scope')
                ceilings = {'cpu_time_ns':'max_thread_cpu_ns','chunk_loads':'max_chunk_loads','reserved_logical_read_bytes':'max_reserved_logical_read_bytes','reserved_chunk_hash_bytes':'max_reserved_chunk_hash_bytes'}
                check(all(wa[k] <= policy['source_budget_on'][v] for k,v in ceilings.items()), 'work budget')
                last_work[owner] = wa
            else:
                check(all(source[k] is None for k in ['source_work_before','source_work_after',*delta_fields.values()]), 'off work counters')
        check(sent == client['received_bytes'] and received == client['sent_bytes'], 'source/client protocol bytes')
        records.append({'payload_bytes':payload,'budget_on':on,'mode':mode,'repeat':repeat,'goodput_mib_s':float(rate),'complete_wall_ns':wall,'fetch_wall_ns':fetch,'post_fetch_tail_ns':wall-fetch,'source_cpu_ns':source_cpu,'client_cpu_ns':integer(obs['client_fetch_thread_cpu_ns']),'process_cpu_ns':integer(obs['complete_transfer_process_cpu_ns']),'protocol_received_bytes':client['received_bytes'],'protocol_sent_bytes':client['sent_bytes'],'staging_bound_or_peak_bytes':obs['original_payload_staging_bound_or_observed_peak']})
    check(seen == {(p,on,m,r) for p in PAYLOADS for on in (False,True) for m in MODES for r in range(3)}, 'planned observation denominator')
    check(set(finals) == {(p,peer) for p in PAYLOADS for peer in (0,1)}, 'final record denominator')
    for (payload,peer),state in finals.items():
        check(state['logical_source_peer'] == peer and state['policy'] == registrations[payload]['per_peer_limits'][peer], 'final policy')
        for on in (False,True):
            name = 'on' if on else 'off'; owner = (payload,on,peer)
            check(state[f'budget_{name}_network'] == last_net[owner] and state[f'budget_{name}_operation'] == operations[owner], 'final network owner')
        check(state['budget_on_source_work'] == last_work[(payload,True,peer)], 'final work owner')
    groups = []
    for p in PAYLOADS:
        for on in (False,True):
            for mode in MODES:
                subset = [r for r in records if (r['payload_bytes'],r['budget_on'],r['mode']) == (p,on,mode)]
                groups.append({'payload_bytes':p,'budget_on':on,'mode':mode,'n':len(subset),'goodput_mib_s_median':statistics.median(r['goodput_mib_s'] for r in subset),'goodput_mib_s_range':[min(r['goodput_mib_s'] for r in subset),max(r['goodput_mib_s'] for r in subset)],'source_cpu_ns_median':statistics.median(r['source_cpu_ns'] for r in subset)})
    return {'planned_observations':36,'retained_observations':len(records),'preregistrations':2,'successful_source_final_records':4,'retained_network_owners':len(last_net),'retained_work_owners':len(last_work),'sum_timed_wall_ns':sum(r['complete_wall_ns'] for r in records),'sum_post_fetch_tail_ns':sum(r['post_fetch_tail_ns'] for r in records),'verified_payload_bytes':sum(r['payload_bytes'] for r in records),'protocol_received_bytes':sum(r['protocol_received_bytes'] for r in records),'protocol_sent_bytes':sum(r['protocol_sent_bytes'] for r in records),'registrations':{str(p):{k:reg[k] for k in PINS} for p,reg in registrations.items()},'groups':groups,'observations':records}


def audit(selected):
    arms = {}
    for arm,commit in COMMITS.items():
        prefix = f'{arm}/evidence-matched-v1/'
        raw = selected[prefix+'matched-io-v2.jsonl']; digest = hashlib.sha256(raw).hexdigest()
        check(digest == RAW_SHA[arm], 'raw JSONL identity')
        plan,receipt,native = [decode(selected[prefix+n]) for n in ('plan.json','receipt.json','native.receipt.json')]
        check(plan['commit'] == receipt['commit'] == commit and plan['native_retries'] == 0, 'plan identity')
        check(native['exit_code'] == receipt['native_exit_code'] == 0 and native['timed_out'] is False and receipt['native_invocations'] == 1, 'native receipt')
        check(native['stdout_sha256'] == receipt['raw_sha256'] == digest, 'native stdout identity')
        check(decode(selected[prefix+'binary-before.json']) == decode(selected[prefix+'binary-after.json']), 'recorded binary identity changed')
        check(selected[prefix+'full-source-before.json'] == selected[prefix+'full-source-after.json'], 'recorded source identity changed')
        source = decode(selected[prefix+'full-source-before.json'])
        check(source['candidate'] == source['tested_commit'] == commit and source['tracked_worktree_verified'] is True, 'source guard scope')
        arms[arm] = audit_rows([decode(line) for line in raw.splitlines()])
        arms[arm].update(commit=commit,raw_sha256=digest,native_receipt_elapsed_ns=native['elapsed_ns'],recorded_binary_sha256=decode(selected[prefix+'binary-before.json'])['sha256'])
    check(arms['baseline']['registrations'] == arms['candidate']['registrations'], 'cross-run payload/version pins')
    old = decode(selected['analysis/comparison.json'])
    old_groups = {(g['payload_bytes'],g['budget_on'],g['mode']):g for g in old['groups']}
    groups = []
    for b,c in zip(arms['baseline']['groups'],arms['candidate']['groups']):
        key = b['payload_bytes'],b['budget_on'],b['mode']
        check(key == (c['payload_bytes'],c['budget_on'],c['mode']), 'cross-run group identity')
        group = {'payload_bytes':key[0],'budget_on':key[1],'mode':key[2],'n_per_run':3,'baseline_goodput_mib_s':b['goodput_mib_s_median'],'candidate_goodput_mib_s':c['goodput_mib_s_median'],'baseline_source_cpu_ns':b['source_cpu_ns_median'],'candidate_source_cpu_ns':c['source_cpu_ns_median'],'goodput_change_percent':(c['goodput_mib_s_median']/b['goodput_mib_s_median']-1)*100,'source_cpu_change_percent':(c['source_cpu_ns_median']/b['source_cpu_ns_median']-1)*100}
        for field in ('baseline_goodput_mib_s','candidate_goodput_mib_s','baseline_source_cpu_ns','candidate_source_cpu_ns','goodput_change_percent','source_cpu_change_percent'):
            close(old_groups[key][field],group[field])
        groups.append(group)
    indexed = {arm:{(r['payload_bytes'],r['budget_on'],r['mode'],r['repeat']):r for r in value['observations']} for arm,value in arms.items()}
    cross_equal = all(indexed['baseline'][k][field] == indexed['candidate'][k][field] for k in indexed['baseline'] for field in ('protocol_received_bytes','protocol_sent_bytes','staging_bound_or_peak_bytes'))
    return {'schema':'trnm-independent-historical-storage-archive-readback-v1','archive_sha256':ARCHIVE_SHA,'archive_members':197,'selected_json_members':len(selected),'native_benchmarks_executed':0,'qualification':'HOLD_NO_GO','whole_chain_qualified':False,'production_activation':False,'all_recorded_checks_pass':True,'all_twelve_goodput_medians_lower':all(g['goodput_change_percent']<0 for g in groups),'all_twelve_source_cpu_medians_lower':all(g['source_cpu_change_percent']<0 for g in groups),'cross_run_protocol_bytes_and_staging_equal':cross_equal,'archived_readout_matches_recomputation':True,'groups':groups,'arms':arms,'limitations':['One synthetic member; same physical host; warm/unspecified source pages; not full model, WAN, TPS or effective evolution.','Client/source protocol byte counters are recomputable. Raw proxy directional counters were not emitted; their agreement is a recorded native assertion.','Protocol bytes are not TCP/IP overhead or physical disk I/O. Per-row RSS/I/O were not measured.','The extra observer destination.verify_complete occurs after complete_transfer_wall_ns sampling. Native fetch readback remains inside its own interval.','Source-thread CPU includes accept/serve; budget CPU excludes caller accept/wait; these scopes differ.','Before/after source and binary JSON receipts agree. No historical binary execution or complete 4 GB source revalidation was performed here.','Sequential shared-host samples cannot identify the causal reason for the throughput decrease. N=2 doubles total window and staging capacity.']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(read_selected(args.archive)),ensure_ascii=False,indent=2))
