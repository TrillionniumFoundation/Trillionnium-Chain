"""Conservation of the original synthetic transfer identities across observed streams."""
from collections import Counter,defaultdict
from fractions import Fraction
from pathlib import Path
import argparse

from archive_reader import ARCHIVE,SOURCE,FIXTURE,STUDIES,check,compact,digest,load

S=10**9
ANCHOR=10*S
B=256
LANES=("timed","change","pinned")
COLUMNS=("prefix","clock","first","on_time","timed","ordinary","change","pinned","later","same")
REQUESTS=("timed","ordinary","change","pinned")


def loaded(h):
    return 10*(h//16)+min(10,h%16)


def occupied(h):
    return h>0 and (h-1)%16<10


def interval(h):
    check(occupied(h),"included transfer block")
    return B*loaded(h-1),B*loaded(h)


def pair(a,b):
    if not b:
        return None
    r=Fraction(a,b)
    return [r.numerator,r.denominator]


def indices(n):
    return [h for h in range(1,n+1) if occupied(h)]


def cutoff(n,j,ms):
    return ANCHOR+(j-n-1)*ms*10**6


def count(key,entries):
    return sum(x.get(key,0) for x in entries)


def view_key(kind,origin,seen,delay):
    return ("history" if kind=="pinned" else "current",origin,seen,delay)


class Book:
    def __init__(self,history):
        self.identity={k:history[k] for k in ("network","genesis","parameters","timestamp","batch")}
        self.blocks={}
        self.proofs={}
        self.batches=defaultdict(Counter)
        self.switches={}
        self.demands=[]
        self.all_views={}
        self.profile=defaultdict(set)
        self.reports=[]
        self.join=[]
        self.windows=defaultdict(list)
        for row in history["blocks"]:
            h=row[0]
            self.block([h,row[1],row[6],*row[8:11]])
            for record in row[12]:
                self.native(record,h)
        check(set(self.blocks)==set(range(1,129)),"full prefix")

    def block(self,signature):
        h,identifier,length,packet,state,receipts=signature
        check(length==49508+(201*B if occupied(h) else 0) and
              self.blocks.setdefault(h,signature)==signature,"same height requires exact packet evidence")

    def native(self,item,h):
        i,depth,work,required,positive,width,fingerprint=item
        check(occupied(i) and depth==h-i and required==12 and work==depth*2 and width==B and
              positive is (depth>=6 and work>=required),"native depth and work record")
        check(self.proofs.setdefault((i,h),fingerprint)==fingerprint,"matched answer digest")

    def answer(self,item,live=True):
        i,h,now,ok,width,length,tag=item
        check(occupied(i) and i<=h and width==B and ok is (h-i>=6),"observed group")
        key=i,h,now
        check(self.all_views.setdefault(key,tuple(item))==tuple(item),"identity, view and response")
        self.profile[i,h].add((now,tag))
        if live:
            check(now==self.identity["timestamp"]+10*h and
                  self.proofs.setdefault((i,h),tag)==tag,"live observation context")

    def add(self,key,r):
        group=key if key!="clock" else "clock"
        trial=r["trial"]
        t=r["tail"]
        n=r["n"]
        seq=t["trace"]
        last=n+len(seq)
        ms=r["ms"]
        check((n,len(seq)) in ((16,16),(128,80)) and (key=="clock" or n==128),"trial class")
        prefix=indices(n)
        live=[h for h in indices(last) if h>n]
        check(t["distinct"]==B*(len(live)+len(prefix)),"native per-execution ID set")
        check(len(r["prefix_answers"])==2*len(prefix),"original retained/catch-up observations")
        list_before=[]
        for v in r["prefix_answers"]:
            self.answer(v,False)
            check(v[2]==self.identity["timestamp"]+10*n,"prefix has its own caller time")
            if v[3]:
                list_before.append(v[0])
                self.batches[v[0]]["prefix"]+=1
        check(list_before==prefix,"positive replay coverage")
        check([x[0] for x in t["rechecked"]]==prefix+live,"final recheck across both stores")
        for item in t["rechecked"]:
            self.native(item,last)
        committed=seq[-1][14]
        served=t.get("served",committed)
        plan_end=ANCHOR+len(seq)*ms*10**6
        check(ANCHOR<committed<=served<t["closed"]<t["checked"]<r["process_ns"],"real timing endpoints")
        z=Counter()
        origins={}
        for index,line in enumerate(seq):
            h=line[0]
            check(h==n+1+index,"contiguous height")
            self.block(line[:6])
            planned=cutoff(n,h,ms)
            check(line[6]>=planned and line[13]<line[14],"production and commitment")
            late=line[14]>planned+6*S
            z["late_blocks"]+=int(late)
            for v in line[16]:
                self.answer(v)
                i=v[0]
                check(v[1]==h and h-i in (5,6) and i>n,"live control")
                if not v[3]:
                    z["negative_checks"]+=1
                    continue
                check(i not in origins,"one new positive per origin")
                origins[i]=v
                z["within_plan"]+=int(line[14]<=plan_end)
                z["on_time"]+=int(not late)
                z["verified_on_time"]+=int(line[13]<=planned+6*S)
                self.batches[i]["clock" if key=="clock" else "first"]+=1
                if key!="clock":
                    self.batches[i]["on_time"]+=int(not late)
            check(line[15]==len(origins)*B,"live first-positive accumulator")
        check(list(origins)==live and z["negative_checks"]==len(live),"each live batch negative then positive")
        for window in t["switches"]:
            h=window["height"]
            check(self.switches.setdefault(h,window["committed"])==window["committed"],"done-set digest")
            check(window["before"]==window["after"] and len(window["before"])==7,"handoff continuity")
            for field in ("before","after","old_probe"):
                for v in window[field]:
                    self.answer(v)
                    z["switch_observations"]+=1
                    z["switch_positive"]+=int(v[3])
        gate=max(r["startup"],max(v[14]-cutoff(n,v[0],ms) for v in seq))<=6*S and max(
            v[8]-v[7] for v in seq)<=S
        if key!="clock":
            check(gate==r["combined"],"original startup, timing and binding")
        if key=="clock":
            starts=[(height,elapsed) for mark,height,_,_,elapsed in t["clocks"] if mark=="reader-admit-before"]
            check([h for h,w in starts]==list(range(n+1,last+1)),"all clock brackets")
            z["deferred_counterfactual"]=sum(10*(h-n)>w//S+120 for h,w in starts)
        obligations=set()
        if key!="clock":
            obligations={(i,d) for i in live for d in (6,8)}
            if key=="change":
                obligations.update((i,0) for i in live if (i-n)%16==1)
        views=set()
        new_reads=[]
        for event in t.get("requests",[]):
            due,delay,owner,aux,begin,end,reply=event
            i,h=reply[:2]
            self.answer(reply)
            check((i,delay) in obligations and reply[3] and i+6<=h<=last,"one scheduled reply")
            obligations.remove((i,delay))
            anchor=seq[i+6-n-1]
            check(due==(anchor[13] if delay==0 else anchor[8]+delay*S) and due<=begin<end<=served,
                  "original targeted demand and completion")
            kind=("ordinary" if delay else "change") if key=="change" else key
            if key=="pinned":
                check(reply==origins[i] and aux==anchor[1],"delivered historical receipt")
            else:
                check(type(aux) is bool and type(owner) is int,"native current view")
                z["retiring"]+=int(aux)
            z["query_steps"]+=1
            z["within_250ms"]+=int(end-due<=S//4)
            z["within_1s"]+=int(end-due<=S)
            z["query_by_commit"]+=int(end<=committed)
            z["query_by_plan"]+=int(end<=plan_end)
            z["due_by_plan"]+=int(due<=plan_end)
            z["same_view"]+=int(h==i+6)
            z["service_ns"]+=end-begin
            z["response_bytes"]+=reply[5]
            self.batches[i][kind]+=1
            self.batches[i]["same" if h==i+6 else "later"]+=1
            views.add((i,h))
            new_reads.append((kind,i,h,delay,reply[6],reply[5],end-due))
        check(not obligations and len(new_reads)==(0 if key=="clock" else 105 if key=="change" else 100),
              "all obligations")
        if key!="clock":
            outcome={(i,d):int(latency>S//4)+int(latency>S) for label,i,h,d,tag,length,latency in new_reads}
            for i in live:
                ok=int(seq[i+6-n-1][14]<=cutoff(n,i+6,ms)+6*S)
                self.join.append([key,trial,i,ok,int(gate),outcome[i,6],outcome[i,8],outcome.get((i,0),-1)])
        self.demands.extend(new_reads)
        entry=dict(z)
        entry.update(dict(suite=group,gate=gate,trial=trial,mode=t["mode"],prefix=n,kept=r["kept"],last=last,
                      period_ms=ms,logical=len(live)*B,final=t["distinct"],batches=len(live),
                      versions=len(views),planned_ns=plan_end-ANCHOR,to_commit_ns=committed-ANCHOR,
                      through_tail_ns=served-ANCHOR,process_ns=r["process_ns"],
                      startup_ns=r["startup"],last_recheck_ns=t["checked"],stdout=r["stdout"]))
        self.reports.append(entry)
        self.windows[group].append(entry)

    def finish(self):
        check(set(self.blocks)==set(range(1,209)) and len({z[1] for z in self.blocks.values()})==208 and
              len({z[3] for z in self.blocks.values()})==208,"one aligned history")
        check(sorted(self.batches)==indices(208),"complete coverage")
        for h,q in self.batches.items():
            check(q["first"]+q["prefix"]+q["clock"] in (27,31),"canonical cohorts")
            check(q["same"]+q["later"]==sum(q[k] for k in REQUESTS),"query identity balance")
        check(len({r["stdout"] for r in self.reports})==len(self.reports)==31,
              "separate native timing receipts")
        return dict(context=self.identity,heights=len(self.blocks),switch_digests=self.switches,
                    block_catalogue=digest(compact([self.blocks[k] for k in sorted(self.blocks)])),
                    distinct_contexts=len(self.all_views),
                    multi_timestamp_pairs=sum(len(v)>1 for v in self.profile.values()),
                    changed_context_digests=sum(len({tag for _,tag in v})>1 for v in self.profile.values()))

def table(header,rows):
    return ("\t".join(header)+"\n"+"".join("\t".join(map(str,row))+"\n" for row in rows)).encode()


def summarize(streams):
    target=sum(v["last"]-v["prefix"] for v in streams)
    a={k:count(k,streams) for k in ("planned_ns","to_commit_ns","through_tail_ns","process_ns",
       "logical","query_steps","within_plan","on_time","verified_on_time","late_blocks","within_250ms",
       "within_1s","query_by_plan","due_by_plan","query_by_commit","same_view","retiring","service_ns",
       "response_bytes","switch_observations","switch_positive","negative_checks","final",
       "deferred_counterfactual")}
    a["streams"]=len(streams)
    if not all(r["suite"]=="clock" for r in streams):
        a["deferred_counterfactual"]=None
    a["live_heights"]=target
    scheduled,committed,drain,process=(a[k] for k in ("planned_ns","to_commit_ns","through_tail_ns","process_ns"))
    tx,queries=a["logical"],a["query_steps"]
    def rate(number,seconds_ns):
        return pair(number*S,seconds_ns)
    rates=dict(planned_offered=rate(tx,scheduled),by_plan_end=rate(B*a["within_plan"],scheduled),
               to_last_commit=rate(tx,committed),through_tail=rate(tx,drain),
               on_time_through_tail=rate(a["on_time"]*B,drain),whole_process=rate(tx,process),
               nominal=pair(tx,10*target))
    if queries:
        rates.update(request_batches=rate(queries,drain),references=rate(B*queries,drain),
                     invalid_sum=rate(tx+B*queries,drain),invalid_factor=pair(tx+B*queries,tx))
    a["rates"]=None if any(x["suite"]=="clock" for x in streams) and queries else rates
    return a


def coverage(book):
    sets={k:{h for h,c in book.batches.items() if c[k]} for k in COLUMNS}
    sets["live"]=sets["first"]|sets["clock"]
    sets["complete"]=sets["live"]|sets["prefix"]
    sets["overlap"]=sets["live"]&sets["prefix"]
    sets["always_on_time"]={h for h in sets["first"] if book.batches[h]["first"]==book.batches[h]["on_time"]}
    sets["never_on_time"]=sets["first"]-sets["on_time"]
    result={k:B*len(v) for k,v in sets.items()}
    result["on_time_histogram"]=dict(sorted(Counter(book.batches[h]["on_time"] for h in sets["first"]).items()))
    result["repeats_per_batch"]=dict(sorted(Counter(sum(book.batches[h][q] for q in REQUESTS)
                                                for h in sets["first"]).items()))
    return result


def versions(book):
    all_views=defaultdict(Counter)
    per_digest={}
    kinds={"current":set(),"historical":set()}
    summary={}
    for label,subset in [(k,[r for r in book.demands if r[0]==k]) for k in REQUESTS]+[
            ("current",[r for r in book.demands if r[0]!="pinned"]),("all",book.demands)]:
        summary[label]=dict(requests=len(subset),references=B*len(subset),origins=len({r[1] for r in subset}),
             views=len({(r[1],r[2]) for r in subset}),templates=len({(view_key(*r[:4])[0],r[1],r[3]) for r in subset}),
             same_as_first=sum(h==i+6 for _,i,h,*_ in subset),
             within_250ms=sum(r[-1]<=S//4 for r in subset),within_1s=sum(r[-1]<=S for r in subset),
             bytes=sum(r[5] for r in subset),payloads=len({r[4] for r in subset}))
    for role,i,h,d,tag,size,elapsed in book.demands:
        k="historical" if role=="pinned" else "current"
        kinds[k].add((i,h))
        check(per_digest.setdefault(tag,(i,h,size))==(i,h,size),"same response context")
        all_views[i,h][role+str(d)]+=1
    summary["intersection"]=len(kinds["current"]&kinds["historical"])
    summary["delay_slots"]=len({(r[1],r[3]) for r in book.demands})
    summary["templates_with_view"]=len({view_key(*r[:4]) for r in book.demands})
    summary["direct_and_delivered_same_view"]=sum(r[0]!="pinned" and r[2]==r[1]+6 for r in book.demands)
    summary["distinct_payload_bytes"]=sum(v[2] for v in per_digest.values())
    header=["inclusion","observed","bytes","digest","timed6","timed8","ordinary6","ordinary8","change0",
            "pinned6","pinned8"]
    rows=[[i,h,sz,tag,*[all_views[i,h][z] for z in header[4:]]]
          for tag,(i,h,sz) in sorted(per_digest.items(),key=lambda r:r[1])]
    return summary,table(header,rows)


def intersection(rows,level,exposure):
    n=len(rows)
    check(level in (0,1) and n>0,"declared threshold")
    good=[(bool(on),bool(qualified),a<=level,b<=level,c<=level)
          for _,_,_,on,qualified,a,b,c in rows]
    onset,gate,six,eight,extra=[sum(values) for values in zip(*good)]
    regular=sum(first and a and b for first,g,a,b,c in good)
    complete=sum(first and a and b and c for first,g,a,b,c in good)
    covered=sum(first and g and a and b and c for first,g,a,b,c in good)
    all_requests=sum(a and b and c for first,g,a,b,c in good)
    low=max(0,onset+six+eight-2*n)
    high=min(onset,six,eight)
    check(0<=covered<=complete<=regular<=n and low<=regular<=high,"joint bounds")
    check(onset==exposure["on_time"] and n*B==exposure["logical"],"same exposure")
    return dict(batches=n,committed_in_budget=onset,stream_pass=gate,six=six,eight=eight,
                bounds=[low,high],independence_diagnostic=pair(onset*six*eight,n*n),
                joint_regular=regular,joint_all=complete,all_queries_in_budget=all_requests,
                joint_stream=covered,extra_misses=n-extra,
                joined_per_second=pair(complete*B*S,exposure["through_tail_ns"]),
                stream_conditioned_per_second=pair(covered*B*S,exposure["through_tail_ns"]))


def assemble(root,source):
    metadata={}
    first=None
    for key in STUDIES:
        archive=load(key,root,source)
        metadata[key]=archive["source"]
        current=archive["history"]
        if first is None:
            first=current
            book=Book(current)
        check(current==first,"common source ledger")
        for stream in archive["streams"]:
            book.add(key,stream)
    chain=book.finish()
    visible=coverage(book)
    groups={k:summarize(v) for k,v in book.windows.items()}
    groups["request_trials"]=summarize([item for item in book.reports if item["suite"] in LANES])
    groups["all_trials"]=summarize(book.reports)
    totals=groups["request_trials"]
    metrics,view_table=versions(book)
    check(totals["query_steps"]==metrics["all"]["requests"] and
          totals["response_bytes"]==metrics["all"]["bytes"],"serving denominators")
    head=["height","block","start","stop","confirmed_at",*COLUMNS]
    rows=[[h,book.blocks[h][1],*interval(h),h+6,*[book.batches[h][key] for key in COLUMNS]]
          for h in sorted(book.batches)]
    batches=table(head,rows)
    fixed={}
    for item in book.reports:
        key=(item["suite"],item["prefix"],item["period_ms"])
        fixed.setdefault(key,[]).append(item)
    periods=[dict(scope=key,summary=summarize(records)) for key,records in fixed.items()]
    streams=compact(book.reports)
    joined=table(["suite","turn","origin","commit","gate","delay6","delay8","change"],book.join)
    intersections={}
    for group in (*LANES,"request_trials"):
        sample=[r for r in book.join if r[0]==group or group=="request_trials"]
        intersections[group]=[intersection(sample,k,groups[group]) for k in (0,1)]
    output=dict(commit=ARCHIVE,joined=intersections,library=SOURCE,fixture=FIXTURE,original=metadata,
                history=chain,exposures=groups,coverage=visible,responses=metrics,
                files={k:digest(v) for k,v in (("batches.tsv",batches),("views.tsv",view_table),("joined.tsv",joined),
                                              ("streams.json",streams),("periods.json",compact(periods)))},
                new_native_runs=0,production_rate=None)
    return {"summary.json":compact(output),"streams.json":streams,"periods.json":compact(periods),
            "batches.tsv":batches,"views.tsv":view_table,"joined.tsv":joined}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--out",type=Path)
    args=p.parse_args()
    evidence=assemble(args.repo,args.source)
    if args.out:
        args.out.mkdir(exist_ok=False)
        for k,v in evidence.items():
            (args.out/k).write_bytes(v)
    else:
        for k,v in evidence.items():
            check((Path(__file__).resolve().parent/"records"/k).read_bytes()==v,k)
    print("verified four original reports and 31 complete streams")
