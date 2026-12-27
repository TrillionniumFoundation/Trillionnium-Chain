"""Rebuild the complete caller tape including freshly timed responses."""
import argparse
import json
from pathlib import Path
import query as v
from query import HERE,check,digest
import collect_clock as clock
from collect_clock import read,live,H,compact,comparison,verify_original
from collect_clock import turns,compare_runs

PLAN=[[16,1150],[16,10000],[128,1150],[128,10000]]
JOBS=[("turn-"+str(i),9 if n==16 else 120,ms,"smoke"if n==16 else"paced","copy")
      for i,(n,ms) in enumerate(PLAN)]
ID="dd73216429cd5bad1e1a5b27564f914f03a271fcbe66791e18dc14c7eab84205"
S=10**9


def release_queries(x,n,last,g):
    t=x["tail"]
    changes={s["height"]:s for s in t["switches"]}
    events=t["elapsed_reads"]
    marks=[r for r in t["clocks"] if r[0]in ("read-start","read-finish")]
    check(len(marks)==2*len(events),"paired dynamic reads")
    expected=[]
    def expect(role,entry,start,end):
        origin,h,now,confirmed,count,size,id_=entry
        check(now==g+10*h and count==256,"scheduled view")
        expected.append((role,origin,h,confirmed,size,id_,start,end))
    for r in t["trace"]:
        for z in r[16]:
            expect("active",z,r[12],r[13])
        h=r[0]
        if h in changes:
            y=changes[h]
            for z in y["before"]:
                expect("old",z,y["times"][0],y["times"][1])
            for z in y["after"]:
                expect("new",z,y["restored"],y["times"][4])
            expect("retiring",y["old_probe"][0],y["times"][4],y["retired"])
    for origin,depth,delta,needed,confirmed,count,tag in t["rechecked"]:
        check(origin+depth==last and count==256 and confirmed,"final receipt")
        for role in ["source-reopened","reader-reopened"]:
            expected.append((role,origin,last,True,None,tag,t["recovered"],t["checked"]))
    out=[]
    history={}
    for i,(ref,new)in enumerate(zip(expected,events,strict=True)):
        role,origin,h,confirmed,size,tag,start,end=ref
        label,batch,height,actual,flag,count,num,identity=new
        check((role,origin,h,confirmed,256)==(label,batch,height,flag,count),"request identity")
        a,b=marks[2*i:2*i+2]
        check(a[:2]==["read-start",h] and b[:2]==["read-finish",h],"elapsed markers")
        check(start<=a[2]<=a[3]<b[2]<=b[3]<=end,"inside native phase")
        control=g+10*h
        check(actual==g+10*n+a[4]//S and control<=actual+120,"supplied time")
        check(num>0 and (size is None or size==num),"fixed decimal widths")
        check(len(identity)==64 and len(bytes.fromhex(identity))==32,"digest format")
        check((tag==identity)==(control==actual),"time and receipt relationship on observed inputs")
        key=(origin,h,actual)
        check(history.setdefault(key,identity)==identity,"equal views")
        out.append(dict(origin=origin,h=h,role=role,confirmed=confirmed,actual=actual,
                        control=control,bytes=num,elapsed=b[3]-a[2],digest=identity))
    check(len(out)==len(t["switches"])*35+2*len(t["rechecked"]),"all requests")
    return out


def wall_rows(x,n,last,g):
    t=x["tail"]
    q=t["clocks"]
    check(q[0][:2]==["begin",n]and q[0][4]==0,"wall anchor")
    check(all(0<=a<=b and type(w)is int and w>=0 for m,h,a,b,w in q),"elapsed time")
    check(all(left[3]<=right[2]for left,right in zip(q,q[1:])),"sample brackets")
    stamps={}
    tests={}
    phases=("source-admit","source-activate","reader-admit","reader-activate")
    for mark,h,a,b,w in q:
        if mark=="release-test":
            tests.setdefault(h,[]).append((a,b,w))
        elif mark in {p+"-before"for p in phases}:
            check((mark,h)not in stamps,"unique call start")
            stamps[mark,h]=w
    check(sorted(tests)==list(range(n+1,last+1))and len(stamps)==4*(last-n),"full release record")
    out=[]
    prev=0
    for j,r in enumerate(t["trace"]):
        h=r[0]
        planned=10*S+j*x["cadence"]
        target=10*(h-n)*S
        need=max(target-120*S,0)
        gates=tests[h]
        first=gates[0][0]
        last_gate=gates[-1]
        check(first>=max(planned,prev)and last_gate[1]<=r[6],"clock before producer")
        check(all(z[2]<need for z in gates[:-1]) and last_gate[2]>=need,"first eligible reading")
        actual=[g+10*n+stamps[k+"-before",h]//S for k in phases]
        header=g+10*h
        check(all(header<=u+120 for u in actual),"eligible native arguments")
        out.append(dict(h=h,planned=planned,bound=need,attempts=len(gates),
                        wall_first=gates[0][2],wall_last=last_gate[2],
                        test_begin=first,test_end=last_gate[1],started=r[6],
                        native_now=actual,header=header,ready=r[8],finished=r[14]))
        prev=r[8]
    return out


def resources(doc):
    # The measured horizon extends past the original control timer.
    expected={"cpu.max":"25000 100000","pids.max":"256","memory.max":"2147483648","memory.swap.max":"0"}
    check(doc["cpu_percent"]==25 and doc["systemd_exit"]==0 and doc["same"] is True and
          doc["nice"]==10 and doc["limits"]==expected,"measured limits")
    s=doc["settings"]
    check(s["RuntimeMaxSec"]=="1100s" and s["CPUQuota"]=="25%"and
          s["CPUQuotaPeriodSec"]=="100ms"and s["MemoryMax"]=="2G"and
          s["MemorySwapMax"]=="0"and s["TasksMax"]=="256"and s["Nice"]=="10"and
          s["NoNewPrivileges"]=="yes","requested limits including separate timer")
    a,b=doc["before"],doc["after"]
    for m in (a,b):
        check(0<m["mem"]["memory.current"]<=m["mem"]["memory.peak"]<=2**31
              and 0<m["mem"]["pids.current"]<=256,"resource snapshots")
    def delta(k):
        return b["cpu"][k]-a["cpu"][k]
    check(0<=delta("nr_throttled")<=delta("nr_periods") and delta("usage_usec")>0 and
          doc["peak_kib"]>0 and 0<doc["run"]["cpu_ns"]<=doc["run"]["wall_ns"]<1100*S,"usage")
    return dict(service_cpu_us=delta("usage_usec"),throttled_periods=delta("nr_throttled"),
                elapsed_ns=doc["run"]["wall_ns"],process_cpu_ns=doc["run"]["cpu_ns"],
                peak_kib=doc["peak_kib"],service_peak_bytes=b["mem"]["memory.peak"])


def collect(folder,raw=None,total=len(JOBS)):
    if raw:
        folder.mkdir()
        doc=dict(header=read(raw/"receipt.json"),plan=read(raw/"schedule.json"),jobs=[])
    else:
        doc=read(folder/"receipt.json")
    header=doc["header"]
    base=read(live.HERE/"observations/steady.json")["build"]
    check(doc["plan"]==PLAN and header["test"]==v.PIN==digest(v.generate()) and
          header["flags"]==v.previous.CALLER.FLAGS and header["build"]["binary"]==ID and
          all(base[q]==header["build"][q]for q in ("cargo_json","linked","rustc","profiles","revision")),
          "same library build")
    references={tag:live.recover(live.HERE/"observations",tag)[1]for tag in ("smoke","paced")}
    rows=[]
    for i,(name,k,ms,tag,mode) in enumerate(JOBS[:total]):
        pieces=("producer","prefix","probes","tail","timing","reads")
        if raw:
            doc["jobs"].append(read(raw/name/"checked.json"))
            obj=read(raw/name/"native.json")
            x=obj["joining"]
            check(x.pop("responses")==references[tag]["responses"],"source replies")
            tail=x.pop("tail")
            parts=(obj["sample"],x,x.pop("probes"),tail,tail.pop("clocks"),tail.pop("elapsed_reads"))
            for part,data in zip(pieces,parts,strict=True):
                blob=compact(data)
                sealed=H.encode(blob)
                check(len(sealed)<60000 and H.decode(sealed)==blob,"record")
                (folder/f"{name}-{part}.z64").write_bytes(sealed)
        meta=doc["jobs"][i]
        check(meta["volume"]=="tmpfs" and meta["mode"]==mode,"recorded storage")
        totals=resources(meta)
        n,last,_=live.a.STAGES[tag]
        sample,x,p,t,marks,queries=[json.loads(H.decode((folder/f"{name}-{q}.z64").read_bytes())) for q in pieces]
        t=dict(sorted(dict(t,clocks=marks,elapsed_reads=queries).items()))
        x.update(probes=p,tail=t,responses=references[tag]["responses"])
        obj=dict(history=H.history(n,256),joining=dict(sorted(x.items())),sample=sample)
        wall_rows(x,n,last,obj["history"]["timestamp"])
        release_queries(x,n,last,obj["history"]["timestamp"])
        markers=("release-test","read-start","read-finish")
        original=dict(t,clocks=[z for z in t["clocks"]if z[0]not in markers])
        turns(dict(x,tail=original),n,last,obj["history"]["timestamp"],mode)
        diff=verify_original(x,tag,comparison(references[tag],x),k,n,last,ms,obj,meta["run"])
        rows.append((name,k,ms,totals,x,diff))
    check(len(rows)==len(doc["jobs"])==total,"all runs")
    if raw:
        (folder/"receipt.json").write_bytes(compact(doc))
    compare_runs(rows)
    return rows


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path)
    p.add_argument("folder",type=Path)
    a=p.parse_args()
    if a.archive:
        collect(a.folder,a.archive)
    print("verified",len(collect(a.folder)),"streams")
