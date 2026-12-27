"""Keep the original rejection separate from a narrower work and timing audit."""
import argparse
import inspect
import json
from pathlib import Path

import verify_tmpfs as q
from verify_tmpfs import a,check,compact,vp,HERE,ORDER
from verify_lease import v,p,digest,live


def rss(t):
    samples=[entry[2] for entry in t["meters"]]+[t["peak"]]
    check(len(samples)==321 and all(type(n)==int and 0<n<2*1024*1024 for n in samples),
          "all observed values individually within the process limit")
    return dict(final_sample_kib=samples[-1],maximum_observed_kib=max(samples),
                original_rss_condition_met=(max(samples)==samples[-1]),
                num_higher_than_final=sum(n>samples[-1] for n in samples))


def series(x,mode):
    n=len(x["rows"])
    tail=x["tail"]
    pools=x["probes"][-1][2][-1]
    identity=[]
    for row,meter in zip(tail["trace"],tail["meters"],strict=True):
        height=row[0]
        first,second,peak,admit,activate,snap=meter
        check(type(peak)==int and 0<peak<2*1024*1024,"each RSS reading")
        pools=v.prior.pool_progress(pools,snap)
        observed=[]
        for j,(raw,obs) in enumerate(((admit,first),(activate,second))):
            d=v.prior.counters(raw,j,row[11+j]-row[10+j])
            check(d["verify_history_calls"]==2-j,"same original walk count")
            check(d["record_calls"]==[4*height+17,2*height+4][j],"both SQL record calls retained")
            check(len(obs)==11 and all(type(k)==int and k>=0 for k in obs),"walk counters")
            heads=[height,height-1] if j==0 else [height]
            count=len(heads)
            check(obs[:2]==[count,count] and obs[2]>=sum(4*(h+1)+5 for h in heads),
                  "walk, return and progress checkpoints")
            calls=[sum(z) for z in zip(*((2*h+1,h+1,h,h+1) for h in heads),strict=True)]
            expected=calls+[count]*4 if mode==2 else [0]*8
            check(obs[3:]==expected,"all bound statements and exact per-walk checkouts")
            observed.append(([d[k] for k in v.prior.COUNT_FIELDS],obs[:3]))
        identity.append((observed,snap))
        if (height-n-1)%(16 if n==16 else 80)==6:
            pools=None
    return identity


def case(stage,raw,meta):
    n,last,cadence,gate,upgrade,mode=a.STAGES[stage]
    baseline=v.prior.packed(a.BASE/"observations/receipt.json")["build"]
    build=meta["build"]
    check(meta["test"]==digest(a.generate())==a.PIN and meta["flags"]==a.previous.CALLER.FLAGS and
          meta["stage"]==stage and len(meta["runs"])==1 and
          all(baseline[k]==build[k] for k in ("rustc","profiles","revision")) and
          all(a.previous.valid(build[k]) for k in ("binary","cargo_json")),"observer and libraries")
    r=meta["runs"][0]
    obj=json.loads(raw)
    check(r["stdout"]==digest(raw) and compact(obj)==raw and r["exit"]==r["stderr_bytes"]==0 and
          r["batch"]==256 and r["n"]==n,"raw process bytes")
    v.prior.replay(obj,n,256,v.reference(256))
    x=obj["joining"]
    check(x["cadence"]==cadence and r["cpu_ns"]>0 and
          r["wall_ns"]>=x["tail"]["checked"]+obj["sample"]["checked"],"scope and elapsed time")
    p.initial(x,n,obj["history"])
    live(x["tail"],n,last,cadence,obj["history"]["timestamp"],x["rows"][-1][-1])
    p.booking(x,n,last,cadence,gate,upgrade,meta["ticks_per_s"],r["cpu_ns"])
    check(meta["patch"]==a.PATCHED and build["linked"].keys()==baseline["linked"].keys() and
          all(a.previous.valid(k) for k in build["linked"].values()) and
          build["linked"]["trnm_pon_node"]!=baseline["linked"]["trnm_pon_node"],"isolated linked library")
    rss(x["tail"])
    series(x,mode)
    return obj


def structure():
    original=inspect.getsource(vp.series)
    expected=original.replace('check(0<peak<=tail["peak"]<2*1024*1024,"sampled RSS")',
                              'check(type(peak)==int and 0<peak<2*1024*1024,"each RSS reading")')
    check(inspect.getsource(series)==expected,"all other per-stage checks")
    old=inspect.getsource(vp.case)
    check(inspect.getsource(case)==old.replace('    series(x,mode)','    rss(x["tail"])\n    series(x,mode)'),
          "same receipt checks")


def wait4(entry,meta):
    r=meta["runs"][0]
    check(entry["source"]=="wait4" and entry["scope"]=="exact-observer-child" and
          entry["stdout"]==r["stdout"] and entry["exit"]==r["exit"]==0,"exact process")
    check(all(type(entry[k])==int and entry[k]>0 for k in
              ("user_us","system_us","process_ns","maximum_kib")),"complete child accounting")
    check(entry["maximum_kib"]<2*1024*1024 and entry["process_ns"]<=r["wall_ns"],"child measurement")
    check(abs(1000*(entry["user_us"]+entry["system_us"])-r["cpu_ns"])<=3000,
          "separate wait4 and child CPU totals")


def read(folder):
    import rejected
    structure()
    separate=folder.name=="wait4"
    medium=v.prior.packed(folder/"medium.json")
    check(medium["filesystem"]=="tmpfs" and medium["order"]==list(ORDER) and
          [r["stage"] for r in medium["runs"]]==list(ORDER) and
          all(r["exit"]==0 and len(r["sampled_kib"])>=10 for r in medium["runs"]) and
          max(max(r["sampled_kib"]) for r in medium["runs"])==medium["max_sample_kib"]<2048*1024,
          "paired temporary storage and both launches")
    if separate:
        check(medium["status"]=="children-finished","both wait4 launches")
    else:
        checks=rejected.verify(folder)
        check(len(checks)==2 and not checks[0]["excess"] and checks[1]["excess"],
              "reproduce the strict historical rejection")
    ref=vp.h.recover(vp.h.HERE/"observations","middle_free")[1]
    records={}
    meters=[]
    for name in ORDER:
        raw=rejected.restore(folder,name)
        meta=v.prior.packed(folder/(name+".json"))
        x=case(name,raw,meta)["joining"]
        try:
            vp.case(name,raw,meta)
        except ValueError as error:
            check(str(error)=="sampled RSS" and not rss(x["tail"])["original_rss_condition_met"],
                  "only the final-sample check failed")
        else:
            check(rss(x["tail"])["original_rss_condition_met"],"original result")
        if separate:
            wait4(v.prior.packed(folder/(name+"-usage.json")),meta)
        check(p.same(x)==p.same(ref) and
              [g["tag"] for g in x["tail"]["progress"]]==[g["tag"] for g in ref["tail"]["progress"]],
              "original timing-independent receipts")
        meters.append((meta["build"],p.same(x),series(x,a.STAGES[name][-1])))
        records[name]=(x,meta)
    check(meters[0]==meters[1],"paired outcomes, callbacks, charges and non-time fields")
    q.lease_counts.panels(records)
    return records


def tables(folder):
    records=read(folder)
    stats={}
    for name,(x,m) in records.items():
        r=q.costs.totals(x,m)
        status=rss(x["tail"])
        check(r.pop("peak_kib")==status["final_sample_kib"],"label last observation explicitly")
        check(r["confirmations"]==51200 and r["reopened"]==71680 and r["walks"]==960 and
              r["progress_calls"]==1119680,"complete work")
        if name.endswith("_leased"):
            check(sum(r["projection_reads"])==1386080 and sum(r["projection_checkouts"])==3840,
                  "all ordered queries")
        if folder.name=="wait4":
            status["child"]=v.prior.packed(folder/(name+"-usage.json"))
        r["rss"]=status
        r["periods"]=q.chunks(x)
        stats[name]=r
    result=dict(original_pair_accepted=all(z["rss"]["original_rss_condition_met"] for z in stats.values()),
                wait4_observed=folder.name=="wait4",medium="tmpfs",runs=stats)
    decomposition=q.reconcile.mix(*(q.reconcile.parts(records[name][0]) for name in ORDER))
    return compact(result),compact(decomposition)
