"""Preserve prefix facts and rebuild every interior batch after each native change."""
import argparse
import json
from pathlib import Path
import dense as v
from dense import HERE,check,digest
import collect_query as c
from collect_query import H,live,compact,read,resources,wall_rows
S=10**9
PLAN=[[160,1150],[208,10000],[208,1150],[208,10000]]
ID="a4814d6e40541634b061e8993ad390e0c2181ec95fc0967f6593df6e11781559"


def queries(x,n,last,g):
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
        check(live.a.previous.valid(identity),"digest format")
        check((tag==identity)==(control==actual),"time and receipt relationship on observed inputs")
        key=(origin,h,actual)
        check(history.setdefault(key,identity)==identity,"equal views")
        out.append(dict(origin=origin,h=h,role=role,confirmed=confirmed,actual=actual,
                        control=control,bytes=num,elapsed=b[3]-a[2],digest=identity,
                        read_start=a[2],read_end=b[3]))
    count=2*(last-n-6)+15*len(t["switches"])+2*len(t["rechecked"])
    check(len(out)==count,"all requests")
    return out


def service(x,n,last,g):
    t=x["tail"]
    trace=t["trace"]
    length=last-n
    origins=list(range(n+1,last-5))
    full=[h for h in range(1,n+1) if (h-1)%16<10]+origins
    valid=live.a.previous.valid
    check(n==128 and last in (160,208) and len(trace)==length and
          t["distinct"]==len(full)*256 and t["mode"]=="copy","scope")
    previous=x["rows"][-1][-1]
    for h,r in enumerate(trace,n+1):
        check(len(r)==17 and r[0]==h and all(valid(r[k])for k in (1,3,4,5)),"header fields")
        check(r[2]==49508+201*256*(h in origins),"packet bytes")
        check(previous<r[9] and all(type(z)is int and z>0 for z in r[6:15])
              and all(a<b for a,b in zip(r[6:14],r[7:15])),"ordered clocks")
        previous=r[14]
        check(r[15]==max(0,h-n-6)*256,"first confirmation coverage")
        required=[h-j for j in (5,6)if h-j in origins]
        for item,origin in zip(r[16],required,strict=True):
            live.details(item,origin,h,g)
    check(len({r[1]for r in trace})==length and
          previous<t["closed"]<t["reopened"]<t["recovered"]<t["checked"],"restart")
    for record,origin in zip(t["rechecked"],full,strict=True):
        live.a.previous.occurrence(record,origin,last,256)
    check(t["rechecked"][-1][-1]==trace[-1][16][-1][-1],"last reply")
    check(t["progress"]==t["switches"][0],"first switch")
    for p,w in zip(t["switches"],range(0,length,16),strict=True):
        h=n+w+7
        r=trace[w+6]
        check(p["height"]==h and p["omitted"]==w and p["walked"]==w+7,"restored count")
        check(p["read_total"]==sum(z[2]for z in trace[:w+7]) and
              p["historical_bytes"]==sum(z[2]for z in trace[:w]),"block scan")
        a,b,prepared,opened,qualified=p["times"]
        check(r[13]<a<b<prepared<opened<p["restored"]<qualified<p["retired"]<p["released"]<r[14],
              "complete switch")
        check(p["copy_bytes"]>0 and p["copy_bytes"]%512==0 and len(p["sqlite"].split("."))==3
              and p["bytes"]>0 and valid(p["committed"]) and valid(p["tag"]),"copy")
        check(p["before"]==p["after"] and p["old_probe"]==p["after"][:1] and
              p["before"][:2]==r[16][::-1],"both lifetime reads")
        for item,origin in zip(p["before"],range(h-6,h+1),strict=True):
            live.details(item,origin,h,g)
    wall_rows(x,n,last,g)
    queries(x,n,last,g)
    markers=("release-test","read-start","read-finish")
    c.clock.clock_samples(dict(t,clocks=[z for z in t["clocks"]if z[0]not in markers]),n,last)


def verify(x,ref,n,last,ms,obj,result):
    H.replay(obj,n,256,live.v.reference(256))
    cut,old_open,old_closed,answered,new_open=x["prior"]
    check(0<old_open<x["rows"][0][2] and x["rows"][cut-1][-1]<old_closed and
          0<new_open<x["opened"]<=x["rows"][cut][2],"separate observer clocks")
    check(cut==120 and x["previous_bindings"]==[cut,0,cut,0,0] and x["bindings"]==[n-cut,0,n-cut,0,0],
          "independent counters")
    check(answered==sum(row[1]<=cut for row in ref["responses"]),"prefix responses")
    check(len(x["probes"])==len(x["rows"])==n,"all archived heights")
    check(result["batch"]==256 and result["n"]==n and result["exit"]==result["stderr_bytes"]==0 and
          result["wall_ns"]>=obj["sample"]["checked"]+old_closed+x["tail"]["checked"],"owner clock envelope")
    check(digest(compact(obj))==result["stdout"],"process bytes")
    check(x["cadence"]==ms*10**6,"launch interval")
    genesis=obj["history"]["timestamp"]
    service(x,n,last,genesis)
    for h,(row,p,base) in enumerate(zip(x["rows"],x["probes"],live.v.reference(256)[:n],strict=True),1):
        if h in (1,cut+1):
            prev=None
            stamp=old_open if h==1 else x["opened"]
        check(row[:2]==[h,genesis+10*n] and len(row)==9 and stamp<=row[2] and
              all(a<b for a,b in zip(row[2:],row[3:])),"archived height order")
        stamp=row[-1]
        prev=H.pool_progress(prev,p[2])
        for step,scope in enumerate(("admit","activate")):
            stats=H.counters(p[step],step,row[4+2*step]-row[3+2*step])
            if h<=cut:
                check(all(stats[key]==base[scope][key]for key in H.COUNT_FIELDS),"unchanged prefix")

def fingerprints(t):
    return [r[:6]+r[15:]for r in t["trace"]]


def compare(rows,parent):
    for name,k,ms,bill,x,_ in rows:
        tip=x["tail"]
        # The first ten live packets and replies use exactly the same material.
        check(fingerprints(tip)[:10]==fingerprints(parent["tail"])[:10],"pre-change bytes")
        check(tip["trace"][10][2]>parent["tail"]["trace"][10][2],"first additional payment block")
        for _,_,_,_,y,_ in rows:
            other=y["tail"]
            same=min(len(tip["trace"]),len(other["trace"]))-6
            check(fingerprints(tip)[:same]==fingerprints(other)[:same],"shared mandatory prefix")
            if len(tip["trace"])==len(other["trace"]):
                check(fingerprints(tip)==fingerprints(other) and
                      tip["rechecked"]==other["rechecked"],"same workload replies")
                for a,b in zip(tip["switches"],other["switches"],strict=True):
                    for key in ("before","after","old_probe","tag","bytes","committed","historical_bytes"):
                        check(a[key]==b[key],"switch identity")


def collect(folder,raw=None,total=len(PLAN)):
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
    parent=live.recover(live.HERE/"observations","paced")[1]
    rows=[]
    for i,(last,ms) in enumerate(PLAN[:total]):
        name="turn-"+str(i)
        n=128
        pieces=("producer","prefix","probes","tail","timing","reads")
        if raw:
            doc["jobs"].append(read(raw/name/"checked.json"))
            obj=read(raw/name/"native.json")
            x=obj["joining"]
            check(x.pop("responses")==parent["responses"],"source replies")
            tail=x.pop("tail")
            parts=(obj["sample"],x,x.pop("probes"),tail,tail.pop("clocks"),tail.pop("elapsed_reads"))
            for part,data in zip(pieces,parts,strict=True):
                blob=compact(data)
                sealed=H.encode(blob)
                check(len(sealed)<100000 and H.decode(sealed)==blob,"record")
                (folder/f"{name}-{part}.z64").write_bytes(sealed)
        meta=doc["jobs"][i]
        check(meta["volume"]=="tmpfs" and meta["mode"]=="copy","recorded storage")
        totals=resources(meta)
        sample,x,p,t,marks,records=[json.loads(H.decode((folder/f"{name}-{q}.z64").read_bytes())) for q in pieces]
        t=dict(sorted(dict(t,clocks=marks,elapsed_reads=records).items()))
        x.update(probes=p,tail=t,responses=parent["responses"])
        obj=dict(history=H.history(n,256),joining=dict(sorted(x.items())),sample=sample)
        verify(x,parent,n,last,ms,obj,meta["run"])
        rows.append((name,120,ms,totals,x,{}))
    check(len(rows)==len(doc["jobs"])==total,"all runs")
    compare(rows,parent)
    if raw:
        (folder/"receipt.json").write_bytes(compact(doc))
    return rows


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path)
    p.add_argument("folder",type=Path)
    a=p.parse_args()
    if a.archive:
        collect(a.folder,a.archive)
    print("verified",len(collect(a.folder)),"streams")
