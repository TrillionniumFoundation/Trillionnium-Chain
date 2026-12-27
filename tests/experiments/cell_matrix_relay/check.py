"""Audit six public bodies, nine site receipts, one receiver and optional local clock."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import sys
import zlib

HERE = Path(__file__).resolve().parent
SWITCH = HERE.parent/"cell_matrix_switch"
sys.path.insert(0,str(SWITCH))
import verify as matrix
from catalog import PUB,catalog,command,compact
from export import pack

ROOT = "fb9f4db8d6422e6c720dfe8bf2dd8eb2dd23bcf204f3327067a73b4e9dab6b46"
FROZEN = "e768ab8d134dea13a63ecb46dbb14a0b845b5d906ccf62365b5592c555050cab"
LOCAL = HERE/"records/local"
PUBLISHED = HERE/"records/export"


def need(ok,message):
    if not ok:
        raise ValueError(message)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def canonical(data):
    return json.dumps(data,sort_keys=True,separators=(",",":")).encode("ascii")+b"\n"


def timing(receipt):
    need(len(receipt["utc_ns"])==2 and all(n>0 for n in receipt["utc_ns"]) and
         receipt["elapsed_ns"]>0,"local timing")


def freeze():
    paths = [HERE/name for name in ("export.py","replay.py","restore.py","source_site.py")]
    paths += sorted(PUBLISHED.glob("*.json")) + sorted(LOCAL.glob("*.json*"))
    listing = "".join(f"{sha(p.read_bytes())}  {p.relative_to(HERE)}\n" for p in paths)
    need(sha(listing.encode())==FROZEN,"retained public input hashes")


def packets(cases,bodies):
    index,ids = {},[]
    for stage,v in zip("PC","PD"):
        compressed = b""
        full = command(cases,v,(),True)
        expected = compact({k:w for k,w in json.loads(full).items() if k not in ("members","complete")})
        ids.append(bytes.fromhex(sha(expected)))
        for i in range(3):
            name = f"{i}{stage}.json"
            body = bodies[name]
            row = json.loads(body)
            need(canonical(row)==body and len(body)<15000,"line size")
            need((row["v"],row["i"],row["root"])==(stage,i,ROOT),"selection")
            data = base64.b64decode(row["p"],validate=True)
            lane = base64.b64decode(row["m"],validate=True)
            compressed+=lane
            stream = bytearray()
            size = count = 0
            for f,item in enumerate(cases[v][0]):
                payload = item["data"]
                for pos in range(0,len(payload),16384):
                    j = pos//16384
                    if (f+j)%3!=i or (stage=="C" and not (f==4 or (f in (1,2) and 8<=j<=23))):
                        continue
                    piece = payload[pos:pos+16384]
                    stream.extend(bytes([f,j])+len(piece).to_bytes(2,"big")+piece)
                    count+=1
                    size+=len(piece)
            need(zlib.decompress(data)==stream,"independent piece reconstruction")
            index[name]=dict(bytes=len(body),compressed=len(data),metadata_lane=len(lane),
                             pieces=count,raw=size,root=ROOT,sha=sha(body),site=i,stage=stage)
        need(zlib.decompress(compressed)==expected,"exact original declaration")
    need(sha(b"MXR1"+b"".join(ids))==ROOT,"pinned declaration ID")
    return index


def sites(raw,index):
    entries = {}
    held = []
    for buf in raw.splitlines():
        report = json.loads(buf)
        timing(report)
        i = report["site"]
        key = f"install-{i}" if report["op"]=="install" else f"read-{i}"+report["row"]["stage"]
        need(key not in entries,"distinct site record")
        entries[key]=report
    need(len(entries)==9,"site coverage")
    for i in range(3):
        inst = entries[f"install-{i}"]
        batch = [index[f"{i}{v}.json"] for v in "PC"]
        table = len(canonical(batch))
        size = sum(r["bytes"] for r in batch)+table
        need(inst["rows"]==batch and inst["stored"]==size,"site inventory")
        held.append(size)
        for r in batch:
            reply = entries[f"read-{i}"+r["stage"]]
            need(reply["op"]=="read" and reply["row"]==r and reply["read"]==r["bytes"]+table,
                 "site reopen")
    return entries,held


def native_records():
    native = json.loads((SWITCH/"run-v10b.json").read_bytes())
    warm = [r[-1] for r in native["runs"]["both"]]
    archive = json.loads((PUB/"records/cycle-1.json").read_bytes())
    item, = [r for r in archive["tests"] if r["mode"]=="direct" and not r["warm"]]
    direct = item["report"]
    state = direct["state"]
    cold = dict(before=state[0],after=state[1],scan=[1,1573202,101],pin=direct["content"],
                members=[[s["i"],*s["pieces"]] for s in direct["sessions"]],typed=direct["typed"])
    reopen = dict(cold,before=state[1],members=[],typed=item["reopen"]["typed"])
    return native["binary"],warm+[cold,reopen]


def receipt(r,index,cases,require_native):
    timing(r)
    need(r["root"]==ROOT and r["files"]=={k:[q["bytes"],q["sha"]] for k,q in index.items()},
         "received complete inputs")
    phases = r["phases_ns"]
    need(set(phases)=={"lines","unpack","inspect","binary","cases"} and
         min(phases.values())>=0 and sum(phases.values())==r["elapsed_ns"],"accounted time")
    binary,native = native_records()
    if require_native:
        need(r["binary"]==binary,"pinned V10b binary")
    if r["binary"] is not None:
        need(len(bytes.fromhex(r["binary"]))==32,"reader ID")
    need(len(r["warm"])==4 and len(r["cold"])==2,"warm and cold")
    projections = {v:matrix.numeric(cases,v) for v in "PD"}
    elapsed = 0
    for i,(row,ref,v) in enumerate(zip(r["warm"]+r["cold"],native,"PDDPDD",strict=True)):
        fetch = i in (0,1,4)
        msg = command(cases,v,((0,1,2,3,4) if fetch else ()),True)
        expected = [sum(m[j] for m in ref["members"]) for j in (2,3)]
        need(row["input"]==expected and row["command"]==[len(msg),sha(msg)],"stage input")
        need(row["v"]==("P" if v=="P" else "C") and row["fetch"]==fetch,"stage order")
        typed,projection = projections[v]
        need(typed==ref["typed"] and typed["tensors"]==row["tensors"] and
             projection==row["projection"],"tensor and projection")
        need(min(row["stage_ns"],row["python_ns"])>0,"local load duration")
        elapsed+=row["stage_ns"]+row["python_ns"]
        if r["binary"] is not None:
            need(row["native"]==ref and row["native_ns"]>0 and
                 row["stdout"]==len(compact(ref))+1,"native readback")
            elapsed+=row["native_ns"]
        else:
            need("native" not in row,"Python-only")
    need(elapsed<=phases["cases"],"stage durations")


def clock(folder,idx,entries,r):
    timeline = json.loads((folder/"clock.json").read_bytes())
    manifest = (folder/"generation.json").read_bytes()
    generation = json.loads(manifest)
    timing(timeline)
    timing(generation)
    need(generation["files"]==idx and generation["root"]==ROOT and
         0<generation["generation_ns"]<=generation["elapsed_ns"],"export")
    work = dict(generate=(0,len(manifest),generation))
    for i in range(3):
        key = f"install-{i}"
        work[key] = sum(idx[f"{i}{v}.json"]["bytes"] for v in "PC"),len(canonical(entries[key])),entries[key]
    for v in "PC":
        for i in range(3):
            key = f"read-{i}{v}"
            work[key] = 0,idx[f"{i}{v}.json"]["bytes"]+len(canonical(entries[key])),entries[key]
    work["restore"]=0,(folder/"restore.json").stat().st_size,r
    last = 0
    for name,step in zip(work,timeline["steps"],strict=True):
        key,start,end,stdin,stdout = step
        need(key==name and last<=start<end<=timeline["elapsed_ns"],"single clock")
        a,b,entry = work[key]
        need((a,b)==(stdin,stdout) and entry["elapsed_ns"]<=end-start,"local outer duration")
        last=end
    print("local clock ns",timeline["elapsed_ns"])


def relays(cases):
    """Both native job receipts, checked against the returned public packets."""
    held = []
    idx = packets(cases,{f"{i}{v}.json":(PUBLISHED/f"{i}{v}.json").read_bytes()
                          for i in range(3) for v in "PC"})
    archived = bytearray()
    last = 0
    for n in (1,2):
        folder = HERE/f"records/relay-{n}"
        clock_raw,sources_raw,result_raw = [(folder/f).read_bytes()
                                             for f in ("clock.json","sites.jsonl","result.json")]
        archived.extend(clock_raw+sources_raw+result_raw)
        entries,capacity = sites(sources_raw,idx)
        need(capacity==[19261,19309,19060],"source files")
        t = json.loads(clock_raw)
        r = json.loads(result_raw)
        receipt(r,idx,cases,True)
        jobs = t["logs"]
        first,export,stop = t["start"],t["exportStop"],t["stop"]
        need(last<first<=export<stop,"outer order")
        last=stop
        need(set(jobs)=={"restore",*(f"install{i}" for i in range(3)),
                         *(f"read{i}{v}" for i in range(3) for v in "PC")},"job schedule")
        for name,job in jobs.items():
            need(set(job)=={"start","stop","sent","output"} and
                 export<=job["start"]<job["stop"]<=stop,"inside controller window")
            # Job wrapper counts are deliberately excluded from application bytes.
            need(all(isinstance(x,int) and x>=0 for x in job.values()),"clock counters")
        for i in range(3):
            wrote=jobs[f"install{i}"]
            for v in "PC":
                req = jobs[f"read{i}{v}"]
                need(wrote["stop"]<=req["start"] and req["stop"]<=jobs["restore"]["start"],
                     "reopen before receiver")
        begin = min(j["start"] for j in jobs.values())
        end = max(j["stop"] for k,j in jobs.items() if k!="restore")
        receive = jobs["restore"]
        spans = [export-first,begin-export,end-begin,receive["start"]-end,
                 receive["stop"]-receive["start"],stop-receive["stop"]]
        need(sum(spans)==stop-first and min(spans)>=0,"non-overlapping accounting")
        need(spans==([307,382,19784,364,3173,0] if n==1 else [394,358,16513,2552,5280,0]),
             "captured wall window")
        rows = r["warm"]+r["cold"]
        observed = sum(item["native_ns"] for item in rows)
        held.append((r["elapsed_ns"],observed))
        print("relay",n,"coordinator ms",stop-first,"receiver ns",r["elapsed_ns"],
              "native process ns",observed,"line bytes",sum(v["bytes"] for v in idx.values()),
              "new native reads",len(rows))
    need(held==[(582308211,291997532),(578986007,287709493)],"receiver timings")
    need(sha(archived)=="9f7c1d3f1c0b18061a462538fa2716493699a7d0bee4887c420b07d039394be5",
         "public role records")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--replay",type=Path)
    p.add_argument("--sites",type=Path)
    p.add_argument("--restore",type=Path)
    p.add_argument("--inbox",type=Path)
    p.add_argument("--native",action="store_true")
    args = p.parse_args()
    need(bool(args.sites)==bool(args.restore) and not (args.sites and args.replay),"matching files")
    freeze()
    matrix.verify(argparse.Namespace(records=SWITCH/"records",native=SWITCH/"run-v10b.json"))
    cases = catalog()
    relays(cases)
    folder = args.replay or LOCAL
    if args.replay and not args.inbox:
        bodies = {f"{i}{v}.json":b for i,v,b in pack(cases)}
    else:
        bodies = {f"{i}{v}.json":((args.inbox or PUBLISHED)/f"{i}{v}.json").read_bytes()
                  for i in range(3) for v in "PC"}
    idx = packets(cases,bodies)
    entries,held = sites((args.sites or folder/"sites.jsonl").read_bytes(),idx)
    r = json.loads((args.restore or folder/"restore.json").read_bytes())
    receipt(r,idx,cases,args.native and bool(args.sites or args.replay))
    if not args.sites:
        clock(folder,idx,entries,r)
    print("PASS selected record stored",held,"relay body",sum(map(len,bodies.values())),"full reads",6,
          "new native reads",6 if r["binary"] else 0,"receiver ns",r["elapsed_ns"])


if __name__=="__main__":
    main()
