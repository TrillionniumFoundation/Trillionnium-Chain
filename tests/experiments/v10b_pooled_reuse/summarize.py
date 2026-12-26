"""Verify aggregate records and report paired measurements. Python standard library."""
import argparse,statistics,json
from pathlib import Path
from compare import HERE,spec,sha,need,read,encode,EXPECTED,OLD,NEW

def delta(pairs,metric):
    a=[x['A'][metric] for x in pairs]
    b=[x['B'][metric] for x in pairs]
    differences=[x-y for x,y in zip(a,b)]
    ratios=[100*(x-y)/x for x,y in zip(a,b)]
    return dict(pairs=len(a),a_median=statistics.median(a),b_median=statistics.median(b),
              paired_median_saved=statistics.median(differences),paired_median_pct=round(statistics.median(ratios),5),
              paired_min_pct=round(min(ratios),5),paired_max_pct=round(max(ratios),5),
              paired_wins=sum(x>0 for x in differences),total_saved_pct=round(100*(sum(a)-sum(b))/sum(a),5))
def main(p):
    result=read(p);plan=spec()
    expected=read(HERE/'reference.json')['repeated_payloads']
    need(sha(encode(expected))==EXPECTED)
    need(result['source']==plan['source'] and result['protocol_sha256']==sha((HERE/'PROTOCOL.json').read_bytes()))
    need(result['program_sha256']['A']==plan['code_sha256']!=result['program_sha256']['B'])
    need(result['artifact_sha256']==expected['model.json'] and result['bundle_sha256']==expected['evaluation-bundle.json'])
    need(result['openblas_threads']==1)
    all_pairs=[result['isolated_warmup']]+result['pairs']
    reduced=[];stdout=set();raw=set()
    immutable={'base.json','evaluation-bundle.json','train.json','calibration.json','evaluation_a.json',
               'evaluation_b.json','consumer.json','model-work.bin','model.json'}
    for i,(rows,order) in enumerate(zip(all_pairs,['BA']+plan['order'],strict=True)):
        need(''.join(x['arm'] for x in rows)==order)
        pair={x['arm']:x for x in rows}
        need(all(x['seed']==39103+i for x in rows))
        for r in rows:
            need(r['cpu_us']==r['user_us']+r['system_us']>0 and r['wall_ns']>0)
            need(set(r['unchanged_files'])==immutable and set(expected)-immutable==set(r['durations']))
            need(r['normalized_file_root']==EXPECTED and all(v>=0 for v in r['durations'].values()))
            stdout.add(r['canonical_stdout_hash']); raw.add(r['raw_file_root'])
        if i:reduced.append(pair)
    need(len(stdout)==1 and len(raw)==2*len(all_pairs))
    groups={'both':reduced,**{s:[r for r,order in zip(reduced,plan['order']) if order==s] for s in ['AB','BA']}}
    return dict(runs=len(all_pairs)*2,pairs=len(reduced),exact_raw_files_each=len(immutable),
             equal_excluding_durations_each=len(expected)-len(immutable),distinct_unfiltered_roots=len(raw),
             sample_steps_removed=126840,original_sample_steps=482040,
             nominal_sample_step_reduction_pct=round(12684000/482040,5),
             metrics={k:{m:delta(g,m) for m in ['cpu_us','wall_ns']} for k,g in groups.items()})
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('record',type=Path,nargs='?',default=HERE/'observed.json')
    args=parser.parse_args()
    print(json.dumps(main(args.record),sort_keys=True,indent=2))
