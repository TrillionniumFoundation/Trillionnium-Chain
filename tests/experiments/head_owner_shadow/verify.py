"""Offline reconciliation of signed replies, direct observations and TEMP counters."""
import csv
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
OWNERS=('legacy','authenticated_v1')
LIMITS=(16,64,256)
SUM_KEYS=('comparisons','prefix_steps','pending_steps','shadow_read_steps','shadow_update_steps')
KNOWN_RLIB='d1df3525d6f96b7c57e580a0580d8d9258400c97f177d15fad70b5137f98b20a'


def need(test,reason):
    if not test:
        raise ValueError(reason)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_logs(path):
    with (path/'calls.csv').open() as f:
        calls=[{k:v if k=='owner' else int(v) for k,v in row.items()} for row in csv.DictReader(f)]
    events=[json.loads(s) for s in (path/'events.jsonl').read_text().splitlines()]
    return calls,events


def times(rows):
    seq=sorted(r['call_ns'] for r in rows)
    return {'calls':len(seq),'upper_median_ns':seq[len(seq)//2],
            'p95_ns':seq[math.ceil(len(seq)*0.95)-1],'max_ns':seq[-1],
            'inside_call_ns':sum(seq)}


def profile(name,rows,events):
    need(len(rows)==256 and len(events)==4,'profile size')
    need(all(r['owner']==name for r in rows+events),'profile separation')
    base=0
    last=None
    windows=[]
    gaps=[]
    for limit,event in zip(LIMITS,events[:3]):
        segment=rows[base:limit]
        count=limit-base
        need(event['event']=='joined' and event['base']==base and event['limit']==limit,'segment')
        m=event['metrics']
        equal={'socket_connections','authenticated_requests','completed_requests'}
        zero={'busy_requests','replayed_responses','rejected_requests',
              'pending_busy_requests','malformed_requests','work_verifications'}
        need(equal|zero<=set(m) and all(v==(count if k in equal else 0) for k,v in m.items()),
             'server metrics')
        observed=int(base>0)
        updates=0
        seen=0
        prev={k:0 for k in SUM_KEYS}
        for n,r in enumerate(segment,base+1):
            need((r['seq'],r['limit'],r['nonce_after'],r['signed_pending'],r['signed_audit'],r['height'])==
                 (n,limit,n+1,1,n,0),'signed response or nonce')
            need(r['call_ns']>0 and r['start_ns']>=0 and 1<=r['reads']<=80,'timing or polling')
            if last is not None:
                gap=r['start_ns']-last
                need(gap>=160_000_000,'client gap')
                gaps.append(gap)
            last=r['start_ns']+r['call_ns']
            got=r['sql_pending_seen']
            need(got in (0,1),'sample indicator')
            seen+=got
            observed+=int(n>1)+got+1  # pre, real intermediate, terminal
            updates+=got+1
            need(r['comparisons']==observed,'comparison count')
            need(all(r[k]>prev[k] for k in SUM_KEYS),'counter order')
            # Exact VM counts of the two fixed TEMP statements with this SQLite build.
            need(r['shadow_read_steps']==9*observed and r['shadow_update_steps']==22*updates,
                 'shadow counters')
            prev=r
        need(all(prev[k]==event[k] for k in SUM_KEYS),'segment totals')
        duration=last-segment[0]['start_ns']
        need(0<duration<=event['server_window_ns'] and event['open_check_ns']>0,
             'server accounting')
        windows.append({
            'first':base+1,'last':limit,'in_call':times(segment),'first_to_last_ns':duration,
            'sql_pending_seen':seen,'sql_pending_unseen':count-seen,
            'signed_pending':count,'terminal_reads':count,'pre_reads_with_session':count-int(base==0),
            'initial_snapshot_with_session':int(base>0),'comparisons':observed,
            'original_count_pair_steps':event['prefix_steps']+event['pending_steps'],
            'shadow_reads_and_updates_steps':event['shadow_read_steps']+event['shadow_update_steps'],
            'partial_setup_steps':event['cold_partial_steps'],'polls':sum(r['reads'] for r in segment)
        })
        base=limit
    final=events[-1]
    need(final['event']=='reopened' and final['sessions']==1 and final['pending']==0 and
         final['audit']==256 and final['retained']==16 and final['height']==0 and
         final['production_activation'] is False and final['sqlite']=='3.54.1' and
         final['shadow_read_steps']==9,'final reopen')
    intermediate=sum(w['sql_pending_seen'] for w in windows)
    checks=sum(w['comparisons'] for w in windows)+1
    need(checks==255+intermediate+256+3,'snapshot accounting')
    whole=times(rows)
    whole['elapsed_ns']=last-rows[0]['start_ns']
    whole['gaps_ns']=sum(gaps)
    whole['minimum_gap_ns']=min(gaps)
    need(whole['inside_call_ns']+sum(gaps)==whole['elapsed_ns'],'time decomposition')
    return {'owner':name,'timing':whole,'signed_pending':len(rows),
            'direct_sql_pending':intermediate,'missed_sql_pending':len(rows)-intermediate,
            'terminal_reads':len(rows),'dual_comparisons':checks,
            'completed_count_steps':sum(e['prefix_steps'] for e in events),
            'pending_count_steps':sum(e['pending_steps'] for e in events),
            'temp_read_steps':sum(e['shadow_read_steps'] for e in events),
            'temp_update_steps':sum(e.get('shadow_update_steps',0) for e in events),
            'partial_setup_steps':sum(e['cold_partial_steps'] for e in events),
            'windows':windows}


def summarise(rows,events):
    need(len(rows)==512 and len(events)==8,'incomplete series')
    owners=[profile(n,rows[256*i:256*i+256],events[4*i:4*i+4]) for i,n in enumerate(OWNERS)]
    return {'owners':owners,'pooled':times(rows),'signed_pending':512,
            'direct_sql_pending':sum(x['direct_sql_pending'] for x in owners),
            'missed_sql_pending':sum(x['missed_sql_pending'] for x in owners),
            'terminal_reads':512,'dual_comparisons':sum(x['dual_comparisons'] for x in owners)}


def source(path):
    listing=json.loads((ROOT/'source.json').read_text())
    need(listing['commit']=='660e56ddb933c9a30740599d86ea932d07dc6f5e','source revision')
    for name,record in listing['files'].items():
        content=(path/name).read_bytes()
        header=f'blob {len(content)}\0'.encode()
        need(hashlib.sha1(header+content).hexdigest()==record['git_blob'] and
             hashlib.sha256(content).hexdigest()==record['sha256'],name)
    store=(path/'trillionnium/crates/trnm-pon-node/src/store.rs').read_text().splitlines()
    code=(ROOT/'observe.rs').read_text()
    for key,line in [('PREFIX',370),('PENDING',402),('FUTURE',410)]:
        value=store[line-1].strip().removesuffix(',')
        need(f'const {key}: &str = {value};' in code,key)


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--source':
        source(Path(sys.argv[2]))
        print('PASS. Source pins and three original query strings matched.')
    elif len(sys.argv)==2:
        print(json.dumps(summarise(*read_logs(Path(sys.argv[1]))),indent=2))
    elif len(sys.argv)==1:
        build=json.loads((ROOT/'build.json').read_text())
        receipt=json.loads((ROOT/'receipt.json').read_text())
        need(build['binary_sha256']==receipt['binary_sha256'] and receipt['exit']==0 and
             build['source_sha256']==sha(ROOT/'observe.rs'),'executable receipt')
        need(build['library_sha256']['libtrnm_pon_node-2a9125b770d0471a.rlib']==KNOWN_RLIB,
             'original library')
        for name in ('calls.csv','events.jsonl'):
            need(sha(ROOT/name)==receipt['files'][name],name)
        need(summarise(*read_logs(ROOT))==json.loads((ROOT/'summary.json').read_text()),'stale reports')
        print('PASS. Both signed series, six server exits and final reopens reconciled.')
    else:
        raise SystemExit('verify.py [FRESH_RESULTS | --source PUBLIC_ROOT]')
