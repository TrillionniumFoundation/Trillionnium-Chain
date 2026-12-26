#!/usr/bin/env python3
"""Check recorded libtest outcomes, phase evidence, state replay and denominator separation."""
from pathlib import Path
import argparse,json,re,statistics
from observe import PIN,CASES,digest,BINARY
from replay import replay
from capacity_controls import analyze,NAMES
BASE=Path(__file__).resolve().parent
def read(path):return json.loads((BASE/path).read_text())
def archived(path):
    return read("log_contents.json")[path.relative_to(BASE).as_posix()]
def log_check(log,selector,sha,filtered):
    import hashlib
    text=archived(log)
    assert hashlib.sha256(text.encode('utf-8')).hexdigest()==sha
    assert text.count('running 1 test\n')==1 and f'test {selector} ... ' in text
    assert text.count('test result:')==1
    assert re.search(r'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; '+str(filtered)+r' filtered out; finished in [0-9.]+s\s*\Z',text)
def check_controls():
    ctrl=read('controls/summary.json')
    assert [r['selector'] for r in ctrl]==NAMES
    for i,row in enumerate(ctrl,1):
        name=row['selector']
        assert row['source']==PIN and row['default_ignored']==(i==3)
        assert row['binary_sha256']=='b48ecbf3923bcff529727d2a67e4cc89c07262c9e8c94dba9d127d3556f36aa6'
        assert row['native_exit']==row['reader_exit']==0
        path=BASE/'controls'/f'test-{i}.log'
        log_check(path,name,row['log_sha256'],204)
        if i==3:assert analyze(archived(path))==row['abba']
def check_old():
    raw=read('timeouts.json')
    assert raw['node_test_binary_sha256']==BINARY
    for phase,limit in [('primary',120),('retry',600)]:
        assert [q['case'] for q in raw[phase]]==CASES
        for item in raw[phase]:
            assert item['status']=='timeout' and item['exit'] is None
            assert item['seconds']>=limit and 'test result:' not in item['output']
            if phase=='retry':assert item['binary_sha256']==BINARY and item['limit_seconds']==limit
def check_phase(case):
    phase=read(f'fresh/case-{case}.json')
    selector=CASES[case-1]
    assert phase['commit']==PIN and phase['selector']==selector and phase['binary_sha256']==BINARY
    assert phase['argv']==['<binary>','--exact','--test-threads=1',selector]
    assert phase['test_passed'] and phase['native_exit']==phase['reader_exit']==0 and phase['stop_reason'] is None
    log_check(BASE/f'fresh/test-{case}.log',selector,phase['test_log_sha256'],1574)
    snapshot=read(f'snapshots/fresh-{case}.json')
    assert snapshot['selector']==selector and snapshot['phase']=='fresh'
    tip=snapshot['active']['tip']
    assert snapshot['active']['height']==(21 if case==1 else 25)
    assert snapshot['active']['keys']==65536
    roots={q['id']:(q['height'],q['root']) for q in snapshot['blocks']}
    assert len(roots)==len(snapshot['blocks'])==(22 if case==1 else 28)
    journal=BASE/f'fresh/progress-{case}.jsonl'
    assert digest(journal)==phase['samples_sha256']
    samples=[json.loads(s) for s in journal.read_text().splitlines()]
    events=[s for s in samples if 'committed' in s]
    assert len(events)==phase['observed_state_transitions_including_initial'] and events[-1]['committed']['tip']==tip
    assert all(p['seconds']<q['seconds'] for p,q in zip(samples,samples[1:]))
    valid=[q for q in samples if 'cpu_seconds' in q]
    assert all(p['cpu_seconds']<=q['cpu_seconds'] for p,q in zip(valid,valid[1:]))
    assert phase['wall_seconds']>=samples[-1]['seconds']>0
    for wrapper in events:
        event=wrapper['committed']
        assert roots[event['tip']]==(event['height'],event['state_root'])
        assert event['keys']<=65536 and event['rewards']==min(event['height'],20)
    for role in ('first','retry'):
        old=read(f'snapshots/{role}-{case}.json')
        assert old['selector']==selector and old['phase']==role
        assert old['blocks']==snapshot['blocks'][:len(old['blocks'])]
        assert old['canonical_snapshot_sha256']==snapshot['canonical_snapshot_sha256']
    first_seen={}
    first_admission={}
    for e in events:
        row=e['committed']
        first_seen.setdefault(row['height'],e['seconds'])
        first_admission.setdefault(row['max_admitted_height'],e['seconds'])
    # Discrete observation windows, omitting the setup block and h21+ rejection/reopen steps.
    gaps=[first_seen[h]-first_seen[h-1] for h in range(2,21) if h in first_seen and h-1 in first_seen]
    seen_staged=[h for h in range(2,21) if h in first_seen and h in first_admission and first_admission[h]<first_seen[h]]
    descriptive={'window_heights':[2,20],'consecutive_height_gaps':len(gaps),'median_observed_active_gap_s':round(statistics.median(gaps),3),'staged_before_activation_distinct_samples':len(seen_staged),'seconds_after_last_active_observation':round(phase['wall_seconds']-first_seen[snapshot['active']['height']],3)}
    if case==2:
        full_history={b['id']:b for b in snapshot['blocks']}
        # The accepted transfer must disappear on the taller empty branch then reappear.
        states_by_height={h:next(e['committed'] for e in events if e['committed']['height']==h) for h in (21,22,23,24,25)}
        assert [states_by_height[h]['keys'] for h in (21,22,23,24,25)]==[65536,65536,65536,65535,65536]
        assert [states_by_height[h]['accounts'] for h in (21,22,23,24,25)]==[65510,65510,65511,65510,65511]
        assert [states_by_height[h]['quota'] for h in (21,22,23,24,25)]==[[['reserved',1024]],[['expired',0]],[],[],[]]
        assert full_history[states_by_height[24]['tip']]['parent']!=states_by_height[23]['tip']
        assert full_history[states_by_height[25]['tip']]['parent']!=states_by_height[24]['tip']
        assert full_history[full_history[states_by_height[25]['tip']]['parent']]['parent']==states_by_height[23]['tip']
        groups=[]
        for target in (24,25):
            positions=[]
            for wrapper in events:
                event=wrapper['committed']
                cursor=event['reorg']
                if cursor is None or cursor[0]!=target:continue
                assert cursor[2] in (0,1)
                assert event['generation']==target+cursor[2]-1
                assert event['tip']==states_by_height[event['generation']]['tip']
                if not positions or positions[-1]['cursor']!=cursor[1] or positions[-1]['done']!=cursor[2]:
                    positions.append({'at_s':wrapper['seconds'],'cursor':cursor[1],'done':cursor[2]})
            assert positions and positions[-1]['done']==1
            assert all(p['cursor']<=q['cursor'] and p['done']<=q['done'] for p,q in zip(positions,positions[1:]))
            groups.append({'generation':target,'observed_reorg_steps':positions})
        descriptive['reorganizations']=groups
    else:
        assert all(e['committed']['accounts']==65511 for e in events)

    assert {0,20,21}.issubset(first_seen)
    if case==2:assert {22,23,24,25}.issubset(first_seen)
    return {'case':case,'native_exit':phase['native_exit'],'upstream_reader_exit':phase['reader_exit'],'elapsed_seconds':phase['wall_seconds'],'last_sampled_cpu_seconds':valid[-1]['cpu_seconds'],'maximum_sampled_rss_kib':max(q['rss_kib'] for q in valid),'maximum_sample_gap_seconds':round(max(v['seconds']-u['seconds'] for u,v in zip(samples,samples[1:])),3),'observed_distinct_active_heights':len(first_seen),'observed_transitions_including_initial':len(events),'first_observed_active_seconds':first_seen,'sampling_windows':descriptive,'observed_block_records':len(roots),'last_observed_tip':tip}
def main():
    p=argparse.ArgumentParser();p.add_argument('--full',action='store_true');p.add_argument('--write',action='store_true');p.add_argument('--prior-only',action='store_true')
    args=p.parse_args()
    check_old()
    check_controls()
    if args.prior_only:print('verified 4 earlier timeouts, 2 standard M06 tests and 1 separate M06 observation');return
    summary=[check_phase(c) for c in (1,2)]
    if args.write:
        with (BASE/'summary.json').open('x') as f:json.dump(summary,f,indent=2);f.write('\n')
    else:assert json.loads(json.dumps(summary))==read('summary.json')
    from cadence import calculate
    tables=calculate()
    if args.write:
        with (BASE/'cadence.json').open('x') as out:json.dump(tables,out,indent=2);out.write('\n')
    assert read('cadence.json')==tables
    for cost,detail in zip(read('work-counts.json'),tables,strict=True):
        actual=detail['options'][0]
        assert actual['child_history_steps']==cost['postwrite_child_history_iterations']
        assert actual['child_delta_rows']==cost['postwrite_child_delta_rows']
    data=read('replay.json')
    assert data['commit']==PIN and len(data['records'])==6
    if args.full:
        records=[json.loads(p.read_text()) for p in sorted((BASE/'snapshots').glob('*.json'))]
        actual,_=replay(records)
        assert actual==data
    for group in data['records']:
        raw=read('snapshots/'+group['phase']+'-'+str(group['case'])+'.json')
        assert raw['active']==group['active']
        assert [(r['id'],r['root']) for r in raw['blocks']]==[(r['tip'],r['root']) for r in group['states']]
        row=next(s for s in group['states'] if s['tip']==raw['active']['tip'])
        if group['phase']=='fresh':
            assert row['next_nonce']==(2 if group['case']==1 else 3) and row['unreserved_keys']==0 and row['quota'] is None
    for case in (1,2):
        fixture=read(f'snapshots/fresh-{case}.json')
        online=read(f'online-{case}.json')
        blocks=fixture['blocks']
        assert online['roots_including_genesis']==len(blocks)
        assert online['initial_root']==blocks[0]['root']
        assert [(u['tip'],u['root'],u['changes']) for u in online['updates']]==[(r['id'],r['root'],len(r['deltas'])) for r in blocks[1:]]
        assert online['totals']['changed']==sum(len(b['deltas']) for b in blocks)
        assert online['totals']['parent_current_union_visits']==sum(r['keys_visited'] for r in online['updates'])
        assert online['internal_hashes_after_initial']==sum(r['internal_hashes_including_prior_root_check'] for r in online['updates'])
        if args.full:
            from online import replay_one
            rebuilt,_=replay_one(fixture)
            assert rebuilt==online
    print('verified 4 earlier timeouts and 2 completed serial Node reruns, plus 2 standard M06 controls and 1 separate M06 observation')
if __name__=='__main__':main()
