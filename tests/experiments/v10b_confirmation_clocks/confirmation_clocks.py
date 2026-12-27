"""Conservative clocks for first observed positive and later repeat service."""
import argparse
from collections import Counter,defaultdict
from pathlib import Path
import json

from restore_times import HERE,PRIOR,STUDIES,Book,S,cutoff,occupied,load,compact,digest,check
from ledger import table,indices

BUDGETS=(6,8)


def classify(lo,hi,deadline):
    check(0<=lo<=hi,"elapsed interval")
    return 0 if hi<=deadline else 2 if lo>deadline else 1


def elapsed(start_lo,start_hi,end_lo,end_hi):
    check(start_lo<=start_hi<=end_lo<=end_hi,"non-overlapping event brackets")
    return (end_lo-start_hi,end_hi-start_lo)


def ordered(pairs):
    n=len(pairs)
    check(n and all(0<=a<=b for a,b in pairs),"positive elapsed sample")
    ranks=0,(n-1)//2,(95*n-1)//100,n-1
    low,high=map(sorted,zip(*pairs))
    return [[low[i],high[i]] for i in ranks]


def summary(pairs,budgets=BUDGETS,scale=S):
    def counts(t):
        c=Counter(classify(a,b,t) for a,b in pairs)
        return [c[k] for k in range(3)]
    return dict(n=len(pairs),quantile_ns=ordered(pairs),
                deadlines={str(d):counts(d*scale) for d in budgets})


def fixed(x):
    return x,x


def tighter(tail):
    before=[x for x in tail["clocks"] if x[0]=="answer-before"]
    after=[x for x in tail["clocks"] if x[0]=="answer-after"]
    observed=[(z,v) for z in tail["trace"] for v in z[16]]
    marks={}
    for (row,answer),a,b in zip(observed,before,after,strict=True):
        check(a[1]==b[1]==row[0]==answer[1] and row[12]<=a[2]<=a[3]<=b[2]<=b[3]<=row[13],
              "answer markers enclosed by receiver")
        if answer[3]:
            check(answer[0]+6==row[0] and row[0] not in marks,"positive bracket")
            marks[row[0]]=(a[3],b[2])
    return marks


def collect_trial(key,trial):
    n=trial["n"]
    trace=trial["tail"]["trace"]
    period=trial["ms"]*10**6
    entries={row[0]:row for row in trace}
    fine=tighter(trial["tail"]) if key=="clock" else {}
    batches={}
    for i,origin in entries.items():
        if not occupied(i):
            continue
        h=i+6
        successor=entries[h]
        start,bound,ready=origin[6:9]
        act,verified,committed=successor[12:15]
        plan=cutoff(n,i,trial["ms"])
        due=cutoff(n,h,trial["ms"])
        check(due==plan+6*period and origin[14]<act<verified<committed and
              successor[8]<act and plan<=start<bound<ready and due<=successor[6],"ordered transition")
        negative,=[a for a in entries[h-1][16] if a[0]==i]
        positive,=[a for a in successor[16] if a[0]==i]
        check(not negative[3] and positive[3] and negative[4]==positive[4]==256,"same original group")
        a,v=fine[h] if fine else (act,verified)
        x=dict(slot=elapsed(plan,plan,a,v),batch=elapsed(start,start,a,v),
               creation=elapsed(start,bound,a,v),bound=elapsed(bound,bound,a,v),
               ready=elapsed(ready,ready,a,v),successor=elapsed(successor[8],successor[8],a,v),
               source_control=elapsed(ready,ready,successor[7],successor[8]),
               handoff=fixed(committed-verified),release_gap=fixed(successor[8]-ready),
               own_block=fixed(origin[14]-plan),own_release=fixed(origin[14]-ready),
               next_block=fixed(committed-due),commit_age=fixed(committed-ready),
               source_creation_span=fixed(bound-start),bracket=fixed(v-a),coarse_span=fixed(verified-act),
               coarse_ready=elapsed(ready,ready,act,verified),activation=elapsed(ready,ready,successor[11],act))
        check(x["slot"][0]>6*period and x["release_gap"][0]==6*period+(successor[8]-due)-(ready-plan),
              "schedule accounting")
        check(x["ready"]==tuple(x["release_gap"][0]+z for z in x["successor"]),
              "packet-to-observation decomposition")
        batches[i]=x
    check(len(batches)==len(trace)*10//16,"whole cohort")
    queries=[]
    for due,delay,epoch,old,begin,end,v in trial["tail"].get("requests",[]):
        i=v[0]
        src=entries[i]
        z=entries[i+6]
        a,b=z[12:14]
        check(due==(z[8]+delay*S if delay else b) and end>=begin>=max(due,b),
              "request after original check")
        kind="change" if delay==0 else "pinned" if key=="pinned" else "current"
        age=elapsed(src[6],src[7],end,end)
        lag=(max(0,a-due),max(0,b-due))
        datum=dict(from_creation=age,from_ready=fixed(end-src[8]),from_successor=fixed(end-z[8]),
                   from_due=fixed(end-due),from_start=fixed(end-begin),wait=fixed(begin-due),
                   missing=lag,age_at_start=elapsed(a,b,begin,begin),
                   verified_by_due=int(b<=due),committed_by_due=int(z[14]<=due),
                   delivered_before_commit=int(end<z[14]),
                   newer_view=int(v[1]>i+6))
        check(datum["from_due"][0]==datum["wait"][0]+datum["from_start"][0] and
              lag[1]<=begin-due and datum["from_ready"][0]==end-z[8]+z[8]-src[8],
              "request clock conservation")
        if key=="pinned":
            check(b<=epoch<=z[14] and epoch<=begin and old==z[1] and v[1]==i+6,
                  "historical reply handoff")
            datum["sent_by_due"]=int(epoch<=due)
        queries.append((kind,i,delay,datum))
    return batches,queries


def pacing(key,r,batches):
    data=[]
    lines=r["tail"]["trace"]
    by_h={z[0]:z for z in lines}
    for d in BUDGETS:
        chosen=r["cuts"][str(d)]
        if chosen is None:
            continue
        for h,threshold,present in chosen:
            rec=by_h[h]
            deadline=rec[8]+d*S
            best=max(present,default=0)
            check(not best or best>=threshold,"floor score")
            if h in batches:
                activation=classify(*batches[h]["activation"],d*S)
                answer=classify(*batches[h]["ready"],d*S)
                prior_to_release=int(by_h[h+6][8]>deadline)
            else:
                activation=answer=prior_to_release=-1
            data.append([key,r["trial"],d,h,threshold,best,int(rec[13]<=deadline),
                         int(rec[14]<=deadline),activation,answer,prior_to_release,int(h-6 in batches)])
    return data


def summarize_paced(rows,eligible):
    relevant=[row for row in rows if row[9]!=-1]
    yes=lambda test,seq:sum(bool(test(row)) for row in seq)
    return dict(projected=eligible,selected=len(rows),absent=yes(lambda z:not z[5],rows),
                floor_but_stale=yes(lambda z:0<z[5]<z[3],rows),
                selected_inclusion=len(relevant),selected_successor=yes(lambda z:z[11],rows),
                block_verified=yes(lambda z:z[6],relevant),block_committed=yes(lambda z:z[7],relevant),
                not_yet_released=sum(r[10] for r in relevant),
                active_inclusion=yes(lambda z:z[5]>=z[3],relevant),
                active_through_successor=yes(lambda z:z[5]>=z[3]+6,relevant),
                activation=[yes(lambda z:z[8]==j,relevant) for j in range(3)],
                answer=[yes(lambda z:z[9]==j,relevant) for j in range(3)],
                verified_without_answer=yes(lambda z:z[6] and z[9]==2,relevant),
                active_fresh_without_answer=yes(lambda z:z[5]>=z[3] and z[9]==2,relevant))

def group(rows):
    return {k:summary([x[k] for x in rows]) for k in rows[0]}


def query_stats(rows):
    data={}
    for name,value in rows[0].items():
        col=[x[name] for x in rows]
        if type(value) is int:
            data[name]=sum(col)
        elif name in ("from_due","from_start","wait","missing"):
            data[name]=summary(col,(0,250,1000),10**6)
        else:
            data[name]=summary(col,(6,8,12,16))
        check(len(col)==len(rows),"all query events")
    return data


def collect(repo,source):
    anchor=json.loads((PRIOR/"records/summary.json").read_bytes())
    main=[]
    queries=defaultdict(list)
    paced=[]
    eligible=0
    classes=defaultdict(list)
    first=None
    times=[]
    for key in STUDIES:
        package=load(key,repo,source)
        check(package["source"]==anchor["original"][key],"same public receipt")
        if first is None:
            first=package["history"]
            book=Book(first)
        check(first==package["history"],"same prefix")
        for item in package["streams"]:
            book.add(key,item)
            batches,requests=collect_trial(key,item)
            tag=key if key!="clock" else key+"-"+str(item["n"])+"-"+str(item["ms"])
            classes[tag].extend(batches.values())
            if key=="clock":
                check(not requests,"no extra demand")
                continue
            main.extend(batches.values())
            valid=all(v is not None for v in item["cuts"].values())
            check(valid or all(v is None for v in item["cuts"].values()),"same gamma test")
            eligible+=int(valid)
            paced.extend(pacing(key,item,batches))
            for kind,i,d,z in requests:
                queries[kind+str(d)].append(z)
            for i,z in batches.items():
                times.append([key,item["trial"],i,
                              *[classify(*z[k],6*S) for k in ("own_block","next_block","own_release",
                                                              "batch","creation","ready","successor")],
                              classify(*z["ready"],8*S)])
    check(json.loads(compact(book.finish()))==anchor["history"] and
          digest(compact(book.reports))==anchor["files"]["streams.json"],"prior ledger identical")
    check(len(main)==1250 and sum(map(len,queries.values()))==2540,"complete demand")
    counts={}
    for tag,data in classes.items():
        keep=("ready","creation","own_release","successor","coarse_ready","coarse_span","bracket")
        counts[tag]={k:summary([z[k] for z in data]) for k in keep}
    rows={"trials.json":compact(dict(cohorts=counts,all_requests=group(main))),
          "requests.json":compact({k:query_stats(v) for k,v in queries.items()}),
          "pacing.json":compact({str(d):summarize_paced([z for z in paced if z[2]==d],eligible) for d in BUDGETS}),
          "positions.tsv":table(["study","trial","inclusion","block","sixth","block_ready",
                                 "start","creation","ready","after_sixth","ready8"],times),
          "cuts.tsv":table(["study","trial","seconds","height","floor","reader","verified","committed",
                            "active6","positive6","unreleased6","observes_prior"],paced)}
    return rows


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--repo",type=Path,required=True)
    cli.add_argument("--source",type=Path,required=True)
    cli.add_argument("--out",type=Path)
    opts=cli.parse_args()
    result=collect(opts.repo.resolve(),opts.source.resolve())
    if opts.out:
        opts.out.mkdir(exist_ok=False)
    for label,content in result.items():
        if opts.out:
            (opts.out/label).write_bytes(content)
        else:
            check((HERE/"records"/label).read_bytes()==content,label)
    print("checked full identity ledger, observations and paced heights")
