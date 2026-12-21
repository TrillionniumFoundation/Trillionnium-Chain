"""Read-only audit of the frozen R6 archive and its published CSV."""
from pathlib import Path
import csv
import hashlib
import json
import math
import statistics
import subprocess

ROOT = Path(__file__).resolve().parent
RAW = ROOT / 'r6_raw'
EVIDENCE = RAW / 'evidence'
REPO = ROOT.parent / 'Trillionnium-Chain'
COMMIT = '1063f4d8a3a7fb0f45c2d086225c8dbdeafbecdc'
issues = []
checks = 0

def check(value, description):
    global checks
    checks += 1
    if not value:
        issues.append(description)

def digest(data):
    return hashlib.sha256(data).hexdigest()

archive = ROOT / 'r6_evidence.tar.xz'
check(archive.stat().st_size == 841240, 'archive length')
check(digest(archive.read_bytes()) == '24dbf7bdca46759d8c918f81622c1a84692eff4574d673e56fdeab9aba54ae32', 'archive digest')
manifest = json.loads((EVIDENCE / 'MANIFEST.json').read_text())
for item in manifest['files']:
    data = (RAW / item['path']).read_bytes()
    check(len(data) == item['bytes'], 'manifest length ' + item['path'])
    check(digest(data) == item['sha256'], 'manifest digest ' + item['path'])

source_records = []
for path in sorted((EVIDENCE / 'executed-source').rglob('*.rs')):
    relative = path.relative_to(EVIDENCE / 'executed-source').as_posix()
    published = subprocess.check_output(['git', '-C', str(REPO), 'show', COMMIT + ':' + relative])
    same = path.read_bytes() == published
    check(same, 'published runtime source ' + relative)
    source_records.append({'path': relative, 'equals_published_commit': same, 'sha256': digest(published)})

with (ROOT / 'r6_all_observations.csv').open(newline='') as stream:
    flat = list(csv.DictReader(stream))
flat_index = {(r['invocation'], int(r['payload_bytes']), r['mode'], r['source_budget_on'] == 'True', int(r['repeat'])): r for r in flat}
check(len(flat_index) == len(flat) == 144, 'CSV unique full denominator')
raw_observations = []
raw_cohorts = []
totals = {}
for invocation, quantum in [('A1', 1), ('B1', 64), ('B2', 64), ('A2', 1)]:
    payload = (EVIDENCE / 'ext4-ready-quantum-abba-v2' / invocation / 'native.stdout').read_bytes()
    records = [json.loads(line) for line in payload.splitlines() if line.strip()]
    observations = [r for r in records if r['event'] == 'observation']
    finals = [r for r in records if r['event'] == 'source_final']
    limits = [r for r in records if r['event'] == 'preregistered_limits']
    check(len(records) == 42 and len(observations) == 36 and len(finals) == 4 and len(limits) == 2, 'raw denominator ' + invocation)
    observed_keys = set()
    latest = {}
    for row in observations:
        o = row['observation']
        key = (invocation, o['payload_bytes'], o['mode'], o['source_budget_on'], o['repeat'])
        check(key not in observed_keys, 'duplicate original ' + str(key))
        observed_keys.add(key)
        check(key in flat_index, 'CSV membership ' + str(key))
        r = flat_index[key]
        check(o['status'] == r['status'] == 'PASS_LOCAL_OBSERVATION', 'pass ' + str(key))
        check(o['complete_payload_verified'] and o['client_error'] is None and not o['source_receipt_errors'] and not o['proxy_errors'], 'full completion ' + str(key))
        check(o['complete_transfer_wall_ns'] == int(r['complete_transfer_wall_ns']), 'wall CSV correspondence ' + str(key))
        computed = o['payload_bytes'] / 1048576 / (o['complete_transfer_wall_ns'] / 1e9)
        check(math.isclose(computed, o['verified_goodput_mib_s'], rel_tol=1e-12) and math.isclose(computed, float(r['verified_goodput_mib_s']), rel_tol=1e-12), 'raw goodput arithmetic ' + str(key))
        check(sum(s['source_thread_cpu_ns'] for s in o['sources']) == int(r['source_thread_cpu_ns']), 'source CPU CSV correspondence ' + str(key))
        received = sent = 0
        for source in o['sources']:
            sk = (o['payload_bytes'], o['source_budget_on'], source['logical_source_peer'])
            before, after = source['network_before'], source['network_after']
            check(source['error'] is None and source['original_deadline_preserved'], 'source outcome ' + str(key))
            if sk in latest:
                old = latest[sk]
                check(before == old['network_after'] and source['operation_id'] == old['operation_id'], 'source original owner/network continuity ' + str(key) + str(sk))
                check(source['source_work_before'] == old['source_work_after'], 'source work continuity ' + str(key) + str(sk))
            check(all(after[k] >= before[k] for k in before) and after['connections'] == before['connections'] + 1, 'source cumulative counters ' + str(key) + str(sk))
            received += after['received_bytes'] - before['received_bytes']
            sent += after['sent_bytes'] - before['sent_bytes']
            latest[sk] = source
        check(received == o['client_network']['sent_bytes'] and sent == o['client_network']['received_bytes'], 'client/source bytes ' + str(key))
        if o['mode'].startswith('parallel'):
            b, s = o['ready_batch_publication'], o['service_quantum']
            peer_count = int(o['mode'].split('_')[1])
            n, k, largest = b['published_chunks'], b['successful_batches'], b['largest_batch']
            calls, rounds, maximum = s['step_calls'], s['peer_service_rounds'], s['largest_peer_service_calls']
            check([n,k,largest,calls,rounds,maximum] == [int(r[x]) for x in ['published_chunks','successful_batches','largest_batch','step_calls','peer_service_rounds','largest_peer_service_calls']], 'batch/service CSV correspondence ' + str(key))
            check(math.ceil(n / peer_count) <= k <= n and 1 <= largest <= peer_count and largest + k - 1 <= n <= largest*k, 'batch bound ' + str(key))
            check(s['complete'] and s['maximum_steps_per_peer_round'] == quantum and rounds <= calls <= rounds*quantum and 1 <= maximum <= quantum and maximum+rounds-1 <= calls <= maximum*rounds, 'service bound ' + str(key))
            check(peer_count != 1 or (k == n and largest == 1), 'single peer batch ' + str(key))
            t = totals.setdefault(str(quantum), {'observations': 0, 'chunks': 0, 'batches': 0, 'step_calls': 0, 'rounds': 0, 'multi_member_observations': 0})
            for name,value in [('observations',1),('chunks',n),('batches',k),('step_calls',calls),('rounds',rounds),('multi_member_observations',int(largest>1))]:
                t[name] += value
        else:
            check(o['ready_batch_publication'] is None and o['service_quantum'] is None, 'unchanged window diagnostics ' + str(key))
        raw_observations.append((key, o))
    for final in finals:
        state = final['state']
        policy = state['policy']
        check(final['error'] is None, 'final error ' + invocation)
        for arm in ['off', 'on']:
            network = state['budget_' + arm + '_network']
            check(network['connections'] == policy['max_connections_per_arm'], 'final expected connections ' + invocation)
            sk = (final['payload_bytes'], arm == 'on', final['logical_source_peer'])
            check(network == latest[sk]['network_after'], 'final owner matches last record ' + invocation + str(sk))
        work = state['budget_on_source_work']
        check(work['cpu_time_ns'] <= policy['source_budget_on']['max_thread_cpu_ns'] and not work['refusal_latched'] and not work['cpu_clock_fault'], 'final source CPU bound ' + invocation)
    raw_cohorts.append({'invocation': invocation, 'rows': len(records), 'observations': len(observations), 'finals': len(finals), 'raw_sha256': digest(payload)})

primary = {name: sorted([o for key,o in raw_observations if key[0] == name and key[1:4] == (33554432,'parallel_2_w64',True)], key=lambda x:x['repeat']) for name in ['A1','B1','B2','A2']}
medians = {k:statistics.median(o['verified_goodput_mib_s'] for o in v) for k,v in primary.items()}
ratios = [b['verified_goodput_mib_s'] / a['verified_goodput_mib_s'] for ai,bi in [('A1','B1'),('A2','B2')] for a,b in zip(primary[ai],primary[bi])]
receipt = {'schema':'trillionnium-independent-r6-raw-audit-20261221','source_commit':COMMIT,'archive_sha256':digest(archive.read_bytes()),'manifest_bound_files':len(manifest['files']),'checks':checks,'issues':issues,'raw_observations':len(raw_observations),'native_workloads_executed':0,'source_matches':source_records,'raw_cohorts':raw_cohorts,'totals':totals,'primary':{'medians_MiB_s':medians,'order_ratios':[medians['B1']/medians['A1'],medians['B2']/medians['A2']],'paired_geometric_ratio':math.exp(sum(map(math.log,ratios))/len(ratios))},'scope':'Independent integrity, arithmetic, per-record correspondence, and original-owner bookkeeping audit; no new throughput experiment or full-tree CI qualification.'}
(ROOT / 'r6_raw_audit_receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps({k:v for k,v in receipt.items() if k not in ['source_matches','raw_cohorts']},indent=2))
raise SystemExit(bool(issues))
