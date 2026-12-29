"""Check archived, public receipt consistency. No execution of archived programs."""
from pathlib import Path
import hashlib,json,sys,zipfile
base=Path(__file__).resolve().parent
def require(ok,why):
    if not ok:raise ValueError(why)
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def identity(src,ref):
    require(src['tracked_worktree_verified'] is True and src['tested_commit']==ref['head'],ref['id'])
    return src['tested_tree']
def phase(a,b):
    win=b['window_ns']
    require(win==4000000000 and a['mode']==b['mode'],'profile')
    metrics=b['business']; start=a['business_started_ns']
    end=a['confirmation_ended_ns']; elapsed=a['client_confirmation_latency_ns']
    hit=int(end is not None and end<=win and a['client_confirmed_transactions']==1)
    require(hit==metrics['reported_independently_confirmed_in_window']==a['client_confirmed_before_original_window_end']==a['finite_business_target_met'],'confirmation')
    require(metrics['required_signed_transactions']==1 and hit+metrics['unconfirmed']+metrics['unknown']==1,'accounting')
    require((end-start if end is not None else None)==elapsed==metrics['observed_success_latency_ns'],'latency')
    require(metrics['unconfirmed_latency_lower_bound_ns']==(None if hit else win-start),'censor')
    d=dict(mode=a['mode'],workers=b['workers'],window_ns=win,business_started_ns=start,
           confirmed=hit,unconfirmed=metrics['unconfirmed'],unknown=metrics['unknown'],
           latency_ns=elapsed,unconfirmed_lower_bound_ns=metrics['unconfirmed_latency_lower_bound_ns'])
    intervals=[]
    cutoff=end if hit else win
    def push(k,left,right):
        require(0<=left<=right,'interval')
        intervals.append((left,right,k))
    for key,sub,name in [('honest_submissions','signed_submit_ack','submit'),('honest_history','history_response','history')]:
        success=0
        for call in a[key]:
            success+=int(call['status']=='ok' and call['ended_ns']<=win and not call['returned_after_deadline'])
            push(name,call['started_ns'],call['ended_ns'])
        require(len(a[key])==b[sub]['attempts'] and success==b[sub]['successful_in_original_window'],name)
        d[name]=[success,len(a[key])]
    pgs=a['independent_history_page_replay']; passed=0; waits=[]
    for p in pgs:
        passed+=int(p['replay_accepted'] and p['replay_ended_ns']<=win)
        require(p['history_request_ended_ns']==a['honest_history'][p['history_call_index']]['ended_ns'],'history link')
        require(p['replay_ended_ns']-p['replay_started_ns']==p['replay_wall_ns'],'page duration')
        push('page',p['replay_started_ns'],p['replay_ended_ns'])
        for s in (p.get('native_import_observation') or {}).get('phases',[]):
            if s['phase']=='cpu_wait' and s['completed']:
                require(s['wall_ns']==s['ended_ns']-s['started_ns'] and 0<=s['wall_ns']<=p['replay_wall_ns'],'nested wait')
                waits.append(s['wall_ns'])
    d['page']=[passed,len(pgs)]
    require(d['page']==[b['independent_page_replay'][k] for k in ('accepted_in_original_window','attempts')],'replay')
    final=a['independent_final_confirmation_stage']
    if final:push('final',final['confirmation_started_ns'],final['confirmation_ended_ns'])
    times=dict.fromkeys(('submit','history','page','final'),0)
    prev=start
    for l,h,name in sorted(intervals):
        require(l>=prev,'overlap')
        times[name]+=max(0,min(h,cutoff)-l)
        prev=h
    times['residual']=cutoff-start-sum(times.values())
    require(times['residual']>=0,'negative residual')
    d['nonoverlapping_clipped_ns']=times
    d['page_internal_cpu_wait_full_calls_ns']=waits
    return d
def native(z,ref):
    def get(n):return z.read('from-zero-native/'+n)
    m=json.loads(get('manifest.json')); r=json.loads(get('confirmation/report.json'))
    s=m['source_before']
    require(s==m['source_after'] and s['commit']==ref['head'] and s['tree']==identity(s['tracked_source_identity'],ref),'native source')
    require(m['binary_sha256_before']==m['binary_sha256_after'] and m['source_recompiled'],'binary')
    require(len(m['files'])==54 and all(hashlib.sha256(get(k)).hexdigest()==v for k,v in m['files'].items()),'manifest')
    require(m['all_named_tests_passed'] and len(m['runs'])==5 and r['same_packet_sequence_in_both_runs'],'tests')
    require(not any([m['production_activation'],m['independent_wan_accepted'],r['public_network_ready']]),'scope')
    rows=[phase(a,b) for a,b in zip(r['phases'],m['confirmation_observation']['phases'],strict=True)]
    require(len(rows)==2 and r['finite_target_met']==m['passed']==all(d['confirmed'] for d in rows),'result')
    return dict(id=ref['id'],head=s['commit'],tree=s['tree'],named_tests=5,files_checked=len(m['files']),
                binary_sha256=m['binary_sha256_before'],passed=m['passed'],failures=m['failures'],phases=rows)
def main(folder):
    sources=json.loads((base/'inputs.json').read_text())
    require(len(set(r['id'] for r in sources))==len(sources)==18,'archives')
    native_runs=[]; shards={}; fanins={}; policy={}
    for ref in sources:
        path=folder/(str(ref['id'])+'.zip')
        require(path.stat().st_size==ref['size_in_bytes'] and 'sha256:'+digest(path)==ref['digest'],path.name)
        with zipfile.ZipFile(path) as z:
            names=z.namelist()
            require(len(names)==len(set(names)),path.name)
            if 'from-zero-native/manifest.json' in names:native_runs.append(native(z,ref))
            if 'rust-shard.json' in names:
                q=json.loads(z.read('rust-shard.json'))
                require(q['before']==q['after'] and identity(q['before'],ref) and int(q['run']['GITHUB_RUN_ID'])==ref['run'],'shard')
                require(hashlib.sha256(z.read('rust-shard.sh')).hexdigest()==q['command_sha256'],'command')
                row={k:q[k] for k in ['status','exit_code','command_sha256']}
                part=shards.setdefault(str(ref['run']),{})
                require(part.setdefault(q['shard'],row)==row,'shard mismatch')
            if 'rust-fanin.json' in names:
                identity(json.loads(z.read('source.json')),ref)
                fanins[str(ref['run'])]=json.loads(z.read('rust-fanin.json'))['status']
            if 'supply-chain/manifest.json' in names:
                j=json.loads(z.read('supply-chain/manifest.json'))
                require(j['source_expected']==ref['head'] and j['source_consistent'],'policy')
                policy=dict(id=ref['id'],result=j['result'],source=j['source_expected'],input_sha256=j['input_sha256'],
                            exit_codes=[t['exit_code'] for t in j['observations']])
    require(len(native_runs)==6 and len(fanins)==2 and set(shards)==set(fanins),'coverage')
    for key,value in fanins.items():
        require(set(shards[key])=={'quality','runtime'} and (value=='passed')==all(x['status']=='passed' for x in shards[key].values()),'fan-in')
    return dict(archives_checked=len(sources),native=native_runs,rust_shards=shards,fanins=fanins,main_policy=policy,
                public_tps=None,production_acceptance=False)
if __name__=='__main__':print(json.dumps(main(Path(sys.argv[1])),indent=2,sort_keys=True))
