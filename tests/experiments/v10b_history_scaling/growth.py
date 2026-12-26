"""Prospective count identities, bounded packet retention and short-history timing fits."""
from fractions import Fraction
from statistics import mean

from run import MODEL, check

STAGES=MODEL["timing_stages"]
LIMIT=4*1024**2


def loaded(h):
    return h>0 and (h-1)%16<10


def relation(prefix,previous,current,admission):
    return [2*prefix+5*previous+admission*current,prefix+2*current]


def predicted(batch,n,overhead):
    """Use only the prescribed schedule and the first packet's software charge."""
    accum=[0,0,0,0]
    last=[0,0,0,0]
    entries=charge=0
    for h in range(1,n+1):
        length=49508+201*batch*loaded(h)
        added=length+overhead
        keep=entries<64 and added+charge<=LIMIT
        if keep:
            entries+=1
            charge+=added
        widths=[1,length,6 if loaded(h) else 2,int(not keep)]
        count,size,delta,missing=[relation(s,p,c,m) for s,p,c,m in
                                  zip(accum,last,widths,(4,4,3,4),strict=True)]
        missing[0]+=int(keep)
        yield dict(packet_lookups=count,packet_bytes_observed=size,delta_rows_observed=delta,
                   packet_computations=missing,record_calls=[16 if h==1 else 4*h+17,2*h+4],
                   packet_pool=[entries,charge])
        accum=[a+b for a,b in zip(accum,widths,strict=True)]
        last=widths


def first_charge(rows):
    before,after,_=rows[0]["pools"]
    check(before[2:4]==[0,0] and after[2]==1,"first packet retained")
    return after[3]


def assess(batch,rows):
    overhead=first_charge(rows)-49508-201*batch
    check(overhead>0,"positive entry overhead")
    models=list(predicted(batch,len(rows),overhead))
    failures={k:[] for k in models[0]}
    for r,m in zip(rows,models,strict=True):
        for k,y in m.items():
            if k=="packet_pool":
                actual=r["pools"][-1][2:4]
            elif k=="packet_lookups":
                actual=[r[s]["packet_hits"]+r[s]["packet_computations"] for s in ("admit","activate")]
            else:
                actual=[r[s][k] for s in ("admit","activate")]
            if actual!=y:
                failures[k].append(r["h"])
    result={k:dict(first=v[0] if v else None,heights=len(v),holdout=sum(h>16 for h in v))
            for k,v in failures.items()}
    return dict(entry_overhead=overhead,disagreements=result,
                first_new_packet_not_retained=next((r["h"] for r in rows
                    if r["pools"][-1][2]==r["pools"][0][2]),None))


def matured(rows):
    """Secondary accounting after the failed short ledger assertion exposed the maturity boundary."""
    last=prefix=0
    fails=[]
    for r in rows:
        h=r["h"]
        width=(6 if loaded(h) else 2)+2*(h>20)
        expected=relation(prefix,last,width,3)
        if expected!=[r[s]["delta_rows_observed"] for s in ("admit","activate")]:
            fails.append(h)
        prefix+=width
        last=width
    return dict(first=fails[0] if fails else None,heights=len(fails),new_rows=prefix)


def fit(rows,key):
    """Two load intercepts and a common slope. Exact rational OLS via de-meaning."""
    train=rows[1:16]
    check([r["h"] for r in train]==list(range(2,17)),"predeclared short fit")
    def avg(v):
        return Fraction(sum(v),len(v))
    y=key+"_wall_ns"
    centers=[]
    cross=spread=0
    for load in (False,True):
        subset=[r for r in train if loaded(r["h"])==load]
        hx=avg([r["h"] for r in subset])
        hy=avg([r[y] for r in subset])
        centers.append((hx,hy))
        cross+=sum((r["h"]-hx)*(r[y]-hy) for r in subset)
        spread+=sum((r["h"]-hx)**2 for r in subset)
    slope=cross/spread
    return [vy-vx*slope for vx,vy in centers]+[slope]


def forecast(beta,h):
    return beta[int(loaded(h))]+h*beta[2]


def ms(value):
    return round(float(value)/1e6,5)


def timing(series,key):
    """Report all runs. The two-run median at each load equals the arithmetic mean."""
    rows=[(x,fit(x,key)) for x in series]
    n=len(series[0])
    windows=[]
    for offset in range(0,n,16):
        truth=[]
        ratios=[]
        estimated=[]
        cumulative=[]
        last=[]
        for x,beta in rows:
            period=x[offset:offset+16]
            obs=sum(p[key+"_wall_ns"] for p in period)
            truth.append(obs)
            cumulative.append(sum(p[key+"_wall_ns"] for p in x[:offset+16]))
            last.append(period[-1][key+"_wall_ns"])
            if offset:
                model=sum(forecast(beta,p["h"]) for p in period)
                estimated.append(model)
                ratios.append(round(float(model/obs),5))
        windows.append([offset+16,ms(mean(truth)),ms(mean(truth)/16),ms(mean(last)),
                        ms(mean(cumulative)),ms(mean(estimated)) if offset else None,ratios])
    return dict(fits_ms=[[ms(v) for v in beta] for _,beta in rows],windows=windows)


def counts(batch,rows):
    intervals=[]
    totals=dict.fromkeys(("record_bytes_observed","packet_bytes_observed","delta_rows_observed",
                          "delta_payload_bytes_observed","packet_hits","packet_computations",
                          "record_hits","record_computations","delta_leaf_hits","delta_leaf_computations",
                          "execution_parent_checked_apply","verify_history_calls","publish_calls",
                          "execution_parent_full_root","execute_calls","admission_persistence_calls",
                          "atomic_calls","execution_parent_active_candidates"),0)
    for start in range(0,len(rows),16):
        segment=rows[start:start+16]
        values={k:sum(r[k] for r in segment) for k in totals}
        for k,v in values.items():
            totals[k]+=v
        intervals.append([start+16,values["packet_bytes_observed"],totals["packet_bytes_observed"],
                          segment[-1]["packet_bytes_observed"],values["packet_hits"],
                          values["packet_computations"],values["record_computations"],
                          values["delta_leaf_computations"],segment[-1]["pools"][-1]])
    totals["packet_input_once"]=(49508*16+201*batch*10)*(len(rows)//16)
    totals["observation_ratio"]=round(totals["packet_bytes_observed"]/totals["packet_input_once"],5)
    return dict(intervals=intervals,totals=totals)


def walks(batch,rows):
    """Source-implied contribution from the three complete history verifications per step."""
    prefix=rows_seen=walked=all_bytes=0
    for r in rows:
        h=r["h"]
        length=49508+201*batch*loaded(h)
        for stage,visits,volume,n in (("admit",2*h-1,2*prefix+length,2),
                                      ("activate",h,prefix+length,1)):
            x=r[stage]
            check(x["verify_history_calls"]==n and x["packet_bytes_observed"]>=volume and
                  x["packet_hits"]+x["packet_computations"]>=visits,"three contiguous walks")
            rows_seen+=visits
            walked+=volume
            all_bytes+=x["packet_bytes_observed"]
        prefix+=length
    check(rows_seen==(3*len(rows)**2+len(rows))//2,"three-walk sum")
    return dict(non_genesis_visits=rows_seen,logical_bytes=walked,
                share=round(walked/all_bytes,7),other_bytes=all_bytes-walked)


def budget(batch,n,overhead):
    """Post hoc ceiling on hits for a fixed subset, no eviction, under the fitted multiplicities."""
    buckets={False:[],True:[]}
    for i in range(1,n+1):
        buckets[loaded(i)].append(5+3*(n-i)+5*(i<n))
    def sums(xs):
        prefix=[0]
        for v in xs:
            prefix.append(prefix[-1]+v)
        return prefix
    empty,full=sums(buckets[False]),sums(buckets[True])
    best=(0,0,0)
    width=49508+overhead
    for a,x in enumerate(empty):
        for b,y in enumerate(full):
            if a+b<=64 and width*(a+b)+201*batch*b<=LIMIT:
                best=max(best,(x+y,a,b))
    hits,a,b=best
    return dict(n=n,empty=a,populated=b,fixed_subset_miss_floor=n+empty[-1]+full[-1]-hits,
                bytes_for_all=width*n+201*batch*(len(full)-1))


def report(records,same):
    out={}
    n=len(records[0][1])
    for b in sorted({k for k,_ in records}):
        series=[seq for k,seq in records if k==b]
        check(len(series)==2 and all(len(s)==n for s in series),"two matching sequences")
        # Wall measures can differ. Only collapse repeated deterministic fields after equality.
        def stats(s):
            return [{k:v for k,v in row.items() if not k.endswith("_wall_ns") and
                     k not in ("admit","activate")} for row in s]
        check(stats(series[0])==stats(series[1]),"paired counts and software charges")
        model=[assess(b,s) for s in series]
        check(model[0]==model[1],"paired prediction outcomes")
        fixed=[budget(b,h,model[0]["entry_overhead"]) for h in (16,32,64,128) if h<=n]
        for item in fixed:
            item["observed_misses"]=sum(r["packet_computations"] for r in series[0][:item["n"]])
        out[str(b)]=dict(predictions=model[0],work=counts(b,series[0]),fixed_subset=fixed,
                         secondary_maturity_model=matured(series[0]),walks=walks(b,series[0]),
                         timings={k:timing(series,k) for k in STAGES})
    return dict(height=n,replicates=2,identical_build_inputs=same,loads=out)
