"""Network-free arithmetic over published timing extracts. Does not authenticate inputs."""
from pathlib import Path
import json,statistics
from replay_ci import require,base
from lookahead import finish

def rollup():
    s=json.loads((base/'summary.json').read_text())
    look=json.loads((base/'lookahead.json').read_text())
    ids={x['id']:x for x in json.loads((base/'inputs.json').read_text())}
    idx={(x['id'],x['mode']):x for x in look}
    require(len(idx)==len(look)==12 and len(s['native'])==6 and len(ids)==18,'coverage')
    stats={}
    saved=[]
    for rec in s['native']:
        inp=ids[rec['id']]
        require(rec['head']==inp['head'] and rec['files_checked']==54,'native receipt')
        for p in rec['phases']:
            role='baseline' if p['workers']==0 else 'pressure'
            require(p['window_ns']==4_000_000_000 and p['workers'] in [0,16],'profile')
            row=stats.setdefault(role,dict(windows=0,confirmed=0,submissions=0,history=0,pages=0,
                                           incomplete_windows=0,observed_latency_ns=[],page_share=[]))
            is_ok=p['confirmed']==1
            require(p['submit']==[7,7] and p['confirmed']+p['unknown']+p['unconfirmed']==1,'dimensions')
            require(is_ok==(p['latency_ns'] is not None) and is_ok==(p['unconfirmed_lower_bound_ns'] is None),'censor')
            total=p['latency_ns'] if is_ok else p['window_ns']-p['business_started_ns']
            times=p['nonoverlapping_clipped_ns']
            require(all(t>=0 for t in times.values()) and sum(times.values())==total,'partition')
            row['windows']+=1
            row['confirmed']+=int(is_ok)
            row['submissions']+=p['submit'][0]
            row['history']+=p['history'][0]
            row['pages']+=p['page'][0]
            row['page_share'].append(round(times['page']/total,6))
            model=idx[(rec['id'],p['mode'])]
            if is_ok:
                require(p['page']==[7,7] and len(model['fetch_ns'])==len(model['replay_ns'])==7,'observed trace')
                row['observed_latency_ns'].append(total)
                v=finish(model['fetch_ns'],model['replay_ns'])
                require(v==model['lookahead'] and v['serial_ns']==times['page']+times['history'],'two stages')
                require(model['latency_saving_ppm']==v['saved_ns']*10**6//total,'ratio')
                saved.append(v['saved_ns']/total)
            else:
                require(model['lookahead'] is None and total==p['unconfirmed_lower_bound_ns'],'no imputation')
                row['incomplete_windows']+=1
    require([stats[x]['confirmed'] for x in ('baseline','pressure')]==[6,1],'receipt totals')
    stats['model_savings_fraction_min_median_max']=[min(saved),statistics.median(saved),max(saved)]
    return stats
if __name__=='__main__':print(json.dumps(rollup(),sort_keys=True,indent=2))
