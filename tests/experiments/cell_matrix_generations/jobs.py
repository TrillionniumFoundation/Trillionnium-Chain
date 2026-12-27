"""Independent checks of public source offers, two-stage receipts and observed file sets."""
from base64 import b64decode
from itertools import combinations
import json
import lzma
import zlib

from oracle import HERE,GENS,U,need,numeric,graph,geometry,map_bytes,identity

RECORDS=HERE/"records"
OFFERS=RECORDS/"offers"
ROLES=((2,3,5,6),(2,4,5,7),(3,6,7))
TAGS=("16384-pack-ranges","1024-pack-ranges")


def load(p):
    return json.loads(p.read_bytes())


def wire(x):
    return json.dumps(x,sort_keys=True,separators=(",",":")).encode("ascii")+b"\n"


def expected():
    generated={g:numeric(g) for g in GENS}
    packets=[load(OFFERS/f"{i}.json") for i in range(3)]
    owner=load(OFFERS/"owner.json")
    for u,key in zip(U,TAGS):
        gr=graph(generated,u)
        rows=geometry(gr,u,"pack",False)[0]
        for g in GENS:
            raw=map_bytes(gr,rows,u,"pack","ranges",g)[0]
            need(zlib.decompress(b64decode(owner[key][str(g)]))==raw,"independent map")
            payload=b"".join(gr["objects"][x] for x in gr["fresh"][g])
            lanes=[b64decode(p["lanes"][key][str(g)]) for p in packets]
            for i,j in combinations(range(3),2):
                a,b=lanes[i],lanes[j]
                if j==2:
                    b=bytes(x^y for x,y in zip(a,b,strict=True))
                if i==1:
                    a,b=b,a
                mix=bytes(q for pair in zip(a,b,strict=True) for q in pair)
                need(lzma.decompress(mix)==payload,"two-site origin")
    sites={}
    calls={}
    files={k:[[f"{g}.map",len(b64decode(owner[k][str(g)]))] for g in GENS] for k in TAGS}
    snapshots=[{k:sorted(items) for k,items in files.items()}]
    for i,p in enumerate(packets):
        sizes={k:{g:len(b64decode(body)) for g,body in r.items()} for k,r in p["lanes"].items()}
        n,sha=identity(wire(p))
        index=dict(site=i,sizes=sizes,sha=sha,bytes=n)
        sites[i]=index
    for extra in (False,True):
        for i in ([2] if extra else range(3)):
            chosen=[4] if extra else list(ROLES[i])
            lanes={k:{str(g):packets[i]["lanes"][k][str(g)] for g in chosen} for k in TAGS}
            msg=wire(dict(i=i,lanes=lanes))
            n,sha=identity(msg)
            calls[i,extra]=(n,sha,chosen)
            for k in TAGS:
                files[k].extend([f"{g}.{i}",sites[i]["sizes"][k][str(g)]] for g in chosen)
        snapshots.append({k:sorted(items) for k,items in files.items()})
    return sites,calls,snapshots


def audit(folder,ref,remote):
    sites,calls,snapshots=ref
    seen=set()
    for row in map(json.loads,(folder/"sites.jsonl").read_bytes().splitlines()):
        i=row["site"]
        need(row["elapsed_ns"]>0,"measured job")
        size=sites[i]["bytes"]+len(wire(sites[i]))
        if row["op"]=="install":
            key=f"install{i}"
            need(row["index"]==sites[i] and row["stored"]==size,"installation")
        else:
            extra=row["origins"]==[4]
            key=("add" if extra else "initial")+str(i)
            need((row["bytes"],row["sha"],row["origins"])==calls[i,extra] and
                 row["read"]==size and row["op"]=="read","response")
        need(key not in seen,"one receipt per job")
        seen.add(key)
    need(seen=={"install0","install1","install2","initial0","initial1","initial2","add2"},"calls")
    groups=[["install0","install1","install2"],["initial0","initial1","initial2"],["initial"],
            ["add2"],["add"]]
    time=load(folder/"clock.json")
    if remote:
        begin,end,clock=time["started"],time["stop"],time["logs"]
        need(set(clock)==seen|{"initial","add"},"job schedule")
        latest=begin
        for group in groups:
            for k in group:
                r=clock[k]
                need(latest<=r["start"]<r["stop"]<=end,"phase order")
            latest=max(clock[k]["stop"] for k in group)
        duration=end-begin
    else:
        latest=0
        for k in sum(groups,[]):
            start,stop,_,_=time[k]
            need(latest<=start<stop,"local ordering")
            latest=stop
        duration=latest/1e6
    for n,op in enumerate(("initial","add")):
        r=load(folder/(op+".json"))
        need(r["before"]==snapshots[n] and r["after"]==snapshots[n+1],"physical file continuity")
        need(bool(n)==r["add"] and sum(r["stages_ns"])==r["elapsed_ns"] and
             r["elapsed_ns"]>0,"receiver stages")
        need(r["owner"]==(None if n else identity((OFFERS/"owner.json").read_bytes())),"map once")
        roles=[2] if n else range(3)
        need(sorted(r["files"])==[[i,*calls[i,bool(n)][:2]] for i in roles],"received files")
        for k in TAGS:
            prior=load(RECORDS/(k+".json"))
            control=prior["full-0"][:6] if n else prior["partial-0"]
            for got,want in zip(r["results"][k],control,strict=True):
                need(min(got["cpu"],got["elapsed"])>0,"load timing")
                clean=lambda item:{a:b for a,b in item.items() if a not in ("cpu","elapsed")}
                need(clean(got)==clean(want),"content identity and read counters")
    print(folder.name,"ms",duration,"first and supplement",13193,779,"20 complete / 4 deferred")
    return duration


def receipts():
    files=sorted(RECORDS.glob("matrix-gen-s*/*"))
    listing="".join(f"{identity(f.read_bytes())[1]}  {f.relative_to(HERE)}\n" for f in files)
    need(identity(listing.encode())[1]=="12a3e5d83580b2110c139c19fc1e77716b3dfa5087b24fe8c3cc63ef82653a87",
         "two original job recordings")
    ref=expected()
    audit(RECORDS/"local",ref,False)
    for i,elapsed in enumerate((29905,22378),1):
        need(audit(RECORDS/f"matrix-gen-s{i}",ref,True)==elapsed,"controller window")
    return ref


if __name__=="__main__":
    from argparse import ArgumentParser
    p=ArgumentParser()
    p.add_argument("--remote",type=type(HERE))
    p.add_argument("--local",type=type(HERE))
    args=p.parse_args()
    ref=receipts()
    if args.remote:
        audit(args.remote,ref,True)
    if args.local:
        audit(args.local,ref,False)
