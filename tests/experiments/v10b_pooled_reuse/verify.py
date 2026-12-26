"""Offline record verification. Also verifies original receipts if --raw is supplied."""
import argparse,json,re
from pathlib import Path
from compare import HERE, sha, need, read, encode, EXPECTED, spec
from summarize import main as summarize
from diagnostic import PROGRAMS, FIT, validate

SPLITS=['evaluation_a','evaluation_b','consumer']
TIMER=re.compile(rb'("(?:duration_seconds|end_to_end_seconds|elapsed)"\s*:\s*)(-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)')

def timer_free(data,count):
    masked,n=TIMER.subn(rb'\g<1>0',data)
    need(n==count,'unexpected timing structure')
    return sha(masked)

def check_raw(record,raw,trace):
    expected=read(HERE/'reference.json')['repeated_payloads']
    for arm in ['A','B']:
        need(sha((raw/arm/'experiments/model_loop.py').read_bytes())==PROGRAMS[arm])
    pairs=[record['isolated_warmup']]+record['pairs']
    all_rows=[r for pair in pairs for r in pair]
    need([json.loads(x) for x in (raw/'elapsed.jsonl').read_bytes().splitlines()]==all_rows)
    norm=set()
    raw_by_file={}
    duration_count=0
    for i,pair in enumerate(pairs):
        for r in pair:
            d=raw/(str(i)+'-'+r['arm'])
            need(not (d/'stderr').read_bytes())
            out=d/'record'
            need(set(x.name for x in out.iterdir())==set(expected))
            masked={}
            original={}
            for name,h in expected.items():
                b=(out/name).read_bytes()
                original[name]=sha(b)
                raw_by_file.setdefault(name,set()).add(original[name])
                if name in r['durations']:
                    j=json.loads(b)
                    if name=='report.json':
                        elapsed=j.pop('end_to_end_seconds')
                        for s in SPLITS:
                            need(j['results'][s].pop('duration_seconds')==r['durations'][s+'-result.json'])
                            c=trace[r['arm']]['correct'][s]
                            row=j['results'][s]
                            need(row['composed_correct']==c['composed'])
                            need(row['strong_reference_correct']==c['mean_merge'])
                            need(row['control_correct']['pooled']==row['pooled_120_epoch_control_correct']==c['pooled'])
                            need(row['samples']==c['rows'])
                            need(not row['public_reward_eligible'] and not row['independent_administration'])
                        need(j['strong_reference']=='mean_merge' and not j['production_activation'])
                        need(j['evaluation_partitions_previously_observed_in_exploration'] and not j['future_time_window_observed'])
                        timers=4
                    else:
                        elapsed=j.pop('duration_seconds')
                        timers=1
                    need(elapsed==r['durations'][name] and sha(encode(j))==h)
                    duration_count+=timers
                    masked[name]=timer_free(b,timers)
                else:
                    need(original[name]==h)
                    masked[name]=h
            need(sha(encode(original))==r['raw_file_root'])
            stdout=(d/'stdout').read_bytes()
            top=json.loads(stdout)
            need(top.pop('elapsed')==r['durations']['report.json'])
            for s in SPLITS:
                need(top['results'][s].pop('duration_seconds')==r['durations'][s+'-result.json'])
            need(sha(encode(top))==r['canonical_stdout_hash'])
            masked['stdout']=timer_free(stdout,4)
            norm.add(sha(encode(masked)))
    need(len(norm)==1)
    return dict(executions=len(all_rows),files=len(expected)*len(all_rows),record_timer_values=duration_count,
           stdout_timer_values=4*len(all_rows),raw_file_distinct_digests={k:len(v) for k,v in raw_by_file.items()},
           timer_masked_bytes_root_including_stdout=norm.pop())

def verify(record,raw):
    datum=read(record)
    trace=read(HERE/'trace.json')
    validate(trace)
    need(datum['program_sha256']==PROGRAMS)
    need(sha((HERE/'reference_fit.py').read_bytes())==FIT)
    need(sha((HERE/'reference.json').read_bytes())=='0244a4ad6cb5131c4ea1258c1a34a3379e8fcb17dd2813a23de995770aa82dee')
    official=record.resolve()==(HERE/'observed.json').resolve()
    summary=summarize(record)
    need(summary['sample_steps_removed']==trace['A']['sample_steps']-trace['B']['sample_steps'])
    if official:
        need(sha(record.read_bytes())=='70c993e222e6da151c70c9346181f6feb163e9ce281913f0c765429db03e5fb9')
        need(summary==read(HERE/'summary.json'))
    if raw:
        detail=check_raw(datum,raw,trace)
        if (HERE/'receipt_check.json').exists():
            historical=read(HERE/'receipt_check.json')
            need(detail['timer_masked_bytes_root_including_stdout']==historical['timer_masked_bytes_root_including_stdout'])
            if official:need(detail==historical)
        return detail
    return dict(off_line_receipt_arithmetic=True,runs=summary['runs'],sample_steps=summary['sample_steps_removed'],
                raw_files_checked=False,protocol=spec()['source'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--record',type=Path,default=HERE/'observed.json')
    p.add_argument('--raw',type=Path)
    args=p.parse_args()
    print(json.dumps(verify(args.record,args.raw),sort_keys=True,indent=2))
