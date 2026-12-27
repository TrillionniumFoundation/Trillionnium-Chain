"""Verify every pair and transition independently of the adapter and encoder."""
import argparse
from base64 import b64decode
import hashlib
from itertools import combinations,product
import json
import lzma
from pathlib import Path
from statistics import median
import zlib

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/"cell_matrix_phased"
RELAY=HERE.parent/"cell_matrix_relay"
RECORDS=HERE/"records"
MODES=("pack","split")
PAIRS=("01","02","12")
FROZEN="ae80420f0aef898d13aeadf8ed553233623d8f2e3da590588bb310e83da32cdb"
OPS=("parent","child","read-p","read-c")


def need(test,reason):
    if not test:
        raise ValueError(reason)


def line(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":")).encode("ascii")+b"\n"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def load(p):
    return json.loads(p.read_bytes())


def freeze():
    paths=[HERE/f for f in ("export.py","phase23.py","replay.py","source23.py")]
    paths+=[RECORDS/"export/export.json"]+sorted(RECORDS.glob("export/*/*.json"))
    paths+=sorted(RECORDS.glob("local/*/*"))
    manifest="".join(f"{sha(p.read_bytes())}  {p.relative_to(HERE)}\n" for p in paths)
    need(sha(manifest.encode())==FROZEN,"frozen inputs and local observations")
    need(sha((OLD/"phase.py").read_bytes())==
         "0b1c94f4eed56c58228c8103fefac8b7fe7527915b0d9b8a37b8a35773c22d73","unchanged phase")
    need(sha((RELAY/"restore.py").read_bytes())==
         "32bfc1a5c1e07818ebea52f5a13f28eb13d9e496d54885693bd4ca490652f216","unchanged restore")


def original(v):
    controls=[]
    parts=[]
    for i in range(3):
        rec=load(RELAY/f"records/export/{i}{v}.json")
        controls.append(b64decode(rec["m"],validate=True))
        stream=zlib.decompress(b64decode(rec["p"],validate=True))
        at=0
        while at<len(stream):
            a,b=stream[at:at+2]
            n=int.from_bytes(stream[at+2:at+4],"big")
            need((a+b)%3==i and n>0,"original allocation")
            parts.append(stream[at:at+4+n])
            at+=4+n
        need(at==len(stream),"exact original span")
    meta=b"".join(controls)
    need(len(parts)==(101 if v=="P" else 33),"source count")
    return len(meta).to_bytes(4,"big")+meta+b"".join(sorted(parts))


def decode_pair(mode,source,a,b):
    # Recover even and odd bytes from a selected pair only.
    lanes=[None]*3
    for i in (a,b):
        lanes[i]=source[i] if mode=="pack" else lzma.decompress(source[i])
    if 2 in (a,b):
        i=1 if a==0 else 0
        lanes[i]=bytes(x^y for x,y in zip(lanes[2],lanes[1-i],strict=True))
    assembled=bytes(value for pair in zip(lanes[0],lanes[1],strict=True) for value in pair)
    return lzma.decompress(assembled) if mode=="pack" else assembled


def offers(base,mode):
    observations=load(base/"export.json")["exports"]
    summary={}
    for v in "PC":
        ex=observations[mode+v]
        raw=original(v)
        need([sha(raw),len(raw)]==[ex["sha"],ex["raw"]],"raw stream")
        data=[]
        for i in range(3):
            body=(base/mode/f"{i}{v}.json").read_bytes()
            obj=json.loads(body)
            need(line(obj)==body and len(body)<14000 and (obj["i"],obj["v"],obj["f"])==(i,v,mode),
                 "assigned line")
            b=b64decode(obj["b"],validate=True)
            z=b if mode=="pack" else lzma.decompress(b)
            need(len(z)*2==obj["n"],"extent")
            row=dict(i=i,v=v,f=mode,extent=obj["n"],lane=len(b),bytes=len(body),sha=sha(body))
            need(row==ex["rows"][i],"exported inventory")
            summary[i,v]=row
            data.append(b)
        for a,b in combinations(range(3),2):
            need(decode_pair(mode,data,a,b)==raw,"two-site reconstruction")
    return summary


def install(table,receipts):
    need(len(receipts)==3 and {r["site"] for r in receipts}==set(range(3)),"three installations")
    sizes=[]
    for r in sorted(receipts,key=lambda x:x["site"]):
        entries=[table[r["site"],v] for v in "PC"]
        size=len(line(entries))+sum(e["bytes"] for e in entries)
        need(r["rows"]==entries and r["stored"]==size and r["op"]=="install" and
             r["elapsed_ns"]>0,"installed bytes")
        sizes.append(size)
    return sizes


def source(table,reports,p,q):
    need(len(reports)==4,"four source reads")
    used=set()
    for r in reports:
        i=r["site"]
        v=r["row"]["v"]
        prior=[table[i,t] for t in "PC"]
        need(r["op"]=="read" and r["row"]==table[i,v] and
             r["read"]==len(line(prior))+table[i,v]["bytes"] and r["elapsed_ns"]>0,"source reply")
        used.add((i,v))
    need(used=={(int(i),v) for pair,v in ((p,"P"),(q,"C")) for i in pair},"exact source set")


def verify_receivers(table,mode,p,q,rows,native):
    before=[0]*5
    lengths=[]
    for i,(op,r) in enumerate(zip(OPS,rows,strict=True)):
        if i<2:
            pair,v=(p,"P") if i==0 else (q,"C")
            packets=[table[int(k),v] for k in pair]
            need(r["layout"]==mode and sorted(r["received"])==
                 [[e["i"],e["bytes"],e["sha"]] for e in packets],"two supplied lines")
            raw=original(v)
            need(r["raw"]==[len(raw),sha(raw)] and r["extent"]==packets[0]["extent"],
                 "full reconstructed input")
            need(r["extra_pin_read"]==64*i and sum(r["stages_ns"])==r["elapsed_ns"] and
                 min(r["stages_ns"])>=0 and r["wrapper_cpu_ns"]>0 and r["wrapper_peak_bytes"]>0,
                 "wrapper costs")
            inner=r["receiver"]
            need(r["internal"]==[sum(z[0] for z in inner["files"].values()),len(line(inner))]
                 and r["stages_ns"][3]>=inner["elapsed_ns"],"local handoff")
            lengths.append(sum(x["bytes"] for x in packets))
            r=inner
        ref=load(OLD/f"records/matrix-phase-b1/{op}.json")
        fields=("op","root","cid","command","input","control_io")
        need(all(r[x]==ref[x] for x in fields),"frozen command, pins, logical bytes")
        need(set(r["files"])==set(ref["files"]),"local transcode coverage")
        need(r["before"]==before and r["after"][3:]==ref["after"][3:] and
             sum(r["phases_ns"])==r["elapsed_ns"] and r["elapsed_ns"]>0,"continuity")
        before=r["after"]
        if native:
            need(all(r[k]==ref[k] for k in ("binary","native","stdout")),"native V10b read")
        else:
            prior=load(OLD/("records/local/"+("0-parent","2-child","3-read-p","4-read-c")[i]+".json"))
            need(r["binary"] is None and all(r[k]==prior[k] for k in ("tensors","projection"))
                 and before[:2]==prior["after"][:2],"full synthetic output")
    return lengths


def local(folder,table,mode,native):
    directory=folder/mode
    installs=list(map(json.loads,(directory/"installs.jsonl").read_bytes().splitlines()))
    stored=install(table,installs)
    totals=[]
    observations=[[],[]]
    for p,q in product(PAIRS,repeat=2):
        log=list(map(json.loads,(directory/(p+"-"+q+".jsonl")).read_bytes().splitlines()))
        events=log[0]
        need(len(log)==9 and len(events)==8,"calls")
        names=[f"read{k}P" for k in p]+["parent"]+[f"read{k}C" for k in q]+["child","read-p","read-c"]
        last=0
        lengths=verify_receivers(table,mode,p,q,[log[j] for j in (3,6,7,8)],native)
        source(table,[log[j] for j in (1,2,4,5)],p,q)
        for name,event,report in zip(names,events,log[1:],strict=True):
            label,start,stop,n=event
            count=report["row"]["bytes"] if "row" in report else (
                lengths[0] if label=="parent" else lengths[1] if label=="child" else 0)
            need(name==label and last<=start and stop-start>=report["elapsed_ns"] and n==count,
                 "phase order and bytes")
            last=stop
        totals.append(sum(lengths))
        observations[0].append(log[3])
        observations[1].append(log[6])
    print(mode,"stored",stored,"min/mean/max retrieval",min(totals),sum(totals)//9,max(totals))
    for v,d in zip("PC",observations):
        print(mode,v,"median decode ns",median(z["stages_ns"][1] for z in d),
              "peak wrapper bytes",max(z["wrapper_peak_bytes"] for z in d))
    return totals


def remote(folder,table,mode,p,q):
    rows=[load(folder/f"{name}.json") for name in OPS]
    sites=list(map(json.loads,(folder/"sites.jsonl").read_bytes().splitlines()))
    need(len(sites)==7,"three installations and four requested reads")
    installs=[r for r in sites if r["op"]=="install"]
    reads=[r for r in sites if r["op"]=="read"]
    install(table,installs)
    source(table,reads,p,q)
    lengths=verify_receivers(table,mode,p,q,rows,True)
    t=load(folder/"clock.json")
    jobs=t["logs"]
    groups=[["install0","install1","install2"],["read"+i+"P" for i in p],
            ["parent"],["read"+i+"C" for i in q],["child"],["read-p"],["read-c"]]
    need(set(jobs)==set(sum(groups,[])),"known job schedule")
    last=t["started"]
    intervals=[]
    for g in groups:
        for label in g:
            record=jobs[label]
            need(set(record)=={"start","stop","sent","output"} and
                 all(isinstance(x,int) and x>=0 for x in record.values()) and
                 last<=record["start"]<record["stop"]<=t["stop"],"controller phase order")
        last=max(jobs[label]["stop"] for label in g)
        intervals.append([min(jobs[label]["start"] for label in g)-t["started"],last-t["started"]])
    print(mode,p,q,"four-device bytes",lengths,"controller ms",t["stop"]-t["started"],
          "intervals",intervals)
    return intervals


def stream_checks(path):
    seen=set()
    peaks={}
    for row in load(path):
        mode,v,pair=row["mode"],row["v"],"".join(map(str,row["pair"]))
        need((mode,v,pair) not in seen,"distinct stream cases")
        seen.add((mode,v,pair))
        raw=original(v)
        need(sorted(o["method"] for o in row["obs"])==["full","stream"],"two decoders")
        for item in row["obs"]:
            k=item["method"]
            cap=8192 if k=="stream" else len(raw)
            need(item["raw"]==[len(raw),sha(raw)] and item["largest"]==cap and
                 item["blocks"]==(len(raw)+cap-1)//cap,"same concatenated cells")
            need(min(item[x] for x in ("cpu_ns","elapsed_ns","traced_peak"))>0,"profiling")
            peaks[(mode,v,k)]=max(peaks.get((mode,v,k),0),item["traced_peak"])
    need(seen==set(product(MODES,"PC",PAIRS)),"stream profiles")
    print("traced maximum bytes full / streamed",
          {m+v:(peaks[m,v,"full"],peaks[m,v,"stream"]) for m in MODES for v in "PC"})


def published():
    files=[HERE/"stream.py",RECORDS/"stream.json"]+sorted(RECORDS.glob("matrix-two-t*/*"))
    manifest="".join(f"{sha(p.read_bytes())}  {p.relative_to(HERE)}\n" for p in files)
    need(sha(manifest.encode())=="4104f047ec6f2169fdc82165bdb8de4d2d94325e8fb1f05fff668fa0571b6553",
         "retained roles and stream timings")
    for n,(mode,p,q) in enumerate((("pack","02","12"),("split","01","02")),1):
        directory=RECORDS/f"matrix-two-t{n}"
        table=offers(RECORDS/"export",mode)
        windows=remote(directory,table,mode,p,q)
        need(windows[-1][-1]==(188262 if n==1 else 170992),"role window")
        for op in ("parent","child"):
            r=load(directory/(op+".json"))
            need(r["receiver"]["files"]==load(OLD/f"records/matrix-phase-b1/{op}.json")["files"],
                 "inner command input equivalent")
    stream_checks(RECORDS/"stream.json")


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--replay",type=Path)
    p.add_argument("--native-replay",action="store_true")
    p.add_argument("--native",type=Path)
    p.add_argument("--stream",type=Path)
    p.add_argument("--offers",type=Path,default=RECORDS/"export")
    args=p.parse_args()
    freeze()
    published()
    if args.stream:
        stream_checks(args.stream)
    for mode in MODES:
        table=offers(args.offers,mode)
        local(args.replay or RECORDS/"local",table,mode,args.native_replay)
    if args.native:
        r=[load(args.native/f"{op}.json") for op in ("parent","child")]
        a,b=["".join(map(str,sorted(y[0] for y in z["received"]))) for z in r]
        mode=r[0]["layout"]
        remote(args.native,offers(args.offers,mode),mode,a,b)
    print("PASS 8 retained native reads plus 18 local transitions and 72 complete reads")


if __name__=="__main__":
    main()
