"""Check successive phase selection, immutable packets, store transitions and typed loads."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
RELAY = HERE.parent/"cell_matrix_relay"
SWITCH = HERE.parent/"cell_matrix_switch"
sys.path.insert(0,str(SWITCH))
from catalog import catalog,command,compact

LOCAL = HERE/"records/local"
FROZEN = "8eeb1f68239c84975334af04ebe19dbbb1b5bdbd94063a12121a0cec229e999d"
PREVIOUS = "a0b6879e09d3d6b886c1cc030b7bc75882c2261648758da8a65d34ad2aa41031"
COST = {"parent":[0,13698],"child":[13698,15610],"read-p":[13698,0],"read-c":[15674,0]}
STANDARD = ("parent","child","read-p","read-c")


def need(ok,what):
    if not ok:
        raise ValueError(what)


def sha(b):
    return sha256(b).hexdigest()


def freeze():
    paths = [HERE/"phase.py",HERE/"replay.py"]+sorted(LOCAL.glob("*.json"))
    listing = "".join(f"{sha(p.read_bytes())}  {p.relative_to(HERE)}\n" for p in paths)
    need(sha(listing.encode())==FROZEN,"retained local run")
    need(sha((RELAY/"restore.py").read_bytes())==
         "32bfc1a5c1e07818ebea52f5a13f28eb13d9e496d54885693bd4ca490652f216","helpers")


def references():
    buf = (RELAY/"records/relay-1/result.json").read_bytes()
    need(sha(buf)==PREVIOUS,"previous native observation")
    record = json.loads(buf)
    cases = catalog()
    ids = []
    for v in "PD":
        tiny = json.loads(command(cases,v,(),True))
        raw = compact({a:b for a,b in tiny.items() if a not in ("members","complete")})
        ids.append(bytes.fromhex(sha(raw)))
    root = sha(b"MXR1"+b"".join(ids))
    need(root==record["root"],"original selection")
    refs = {}
    for op,row in zip(("parent","child","read-c","read-p"),record["warm"],strict=True):
        refs[op]=row
        for i in range(3):
            k=f"{i}"+row["v"]+".json"
            packet = (RELAY/"records/export"/k).read_bytes()
            need([len(packet),sha(packet)]==record["files"][k],"packet")
    return root,ids[1].hex(),record,refs


def verify(rows,refs,operations,native):
    root,cid,prior,expected = refs
    prev = [0,0,0,0,0]
    active = False
    total = 0
    for r,op in zip(rows,operations,strict=True):
        need((r["op"],r["root"],r["cid"])==(op,root,cid),"phase identity")
        need(r["before"]==prev and r["control_io"]==COST[op],"persistent state")
        ref = expected[op]
        names = {k:q for k,q in prior["files"].items() if k[1]==ref["v"]} if ref["fetch"] else {}
        need(names==r["files"] and r["input"]==ref["input"] and
             r["command"]==ref["command"],"phase isolation")
        total+=sum(x[0] for x in names.values())
        active|=op=="child"
        after = r["after"]
        need(after[3:]==([3,29308] if active else [2,13698]),"controls")
        need(all(isinstance(i,int) and i>0 for i in after),"live store")
        need(len(r["phases_ns"])==6 and sum(r["phases_ns"])==r["elapsed_ns"] and
             min(r["phases_ns"])>=0 and r["elapsed_ns"]>0 and
             len(r["utc_ns"])==2 and min(r["utc_ns"])>0,"timer")
        if native:
            expected_native = dict(ref["native"])
            if not active and op=="read-p":
                expected_native.update(before=[1581395,101,5],after=[1581395,101,5])
            need(r["native"]==expected_native and r["stdout"]==len(compact(expected_native))+1,
                 "native admission and reader")
            need(r["binary"]==prior["binary"],"same V10b reader")
        else:
            need(r["binary"] is None and "native" not in r,"Python")
            need((r["tensors"],r["projection"])==(ref["tensors"],ref["projection"]),"Python values")
            need(after[:2]==([134,2097520] if active else [101,1573202]),"file store")
        prev=after
    need(total==56140,"delivered bodies")
    print("verified",len(rows),"receipts, native",native,"control files",prev[3:],
          "P / C relay bytes",30836,25304)


def replay(folder,refs):
    previous=0
    rows=[]
    steps=json.loads((folder/"steps.json").read_bytes())
    seq=("parent","read-p","child","read-p","read-c")
    for i,(step,op) in enumerate(zip(steps,seq,strict=True)):
        name,start,at,stop,body,reply=step
        need(name==f"{i}-{op}.json" and previous<=start<=at<stop,"controller order")
        raw=(folder/name).read_bytes()
        r=json.loads(raw)
        need(body==sum(f[0] for f in r["files"].values()) and len(raw)==reply,"process bytes")
        need(r["elapsed_ns"]<=stop-at,"process interval")
        previous=stop
        rows.append(r)
    verify(rows,refs,seq,rows[0]["binary"] is not None)


def jobs(folder,refs,n):
    labels = ["parent"]+(["pregate"] if n==2 else [])+["child","read-p","read-c"]
    seq = ["read-p" if label=="pregate" else label for label in labels]
    records = [json.loads((folder/(label+".json")).read_bytes()) for label in labels]
    verify(records,refs,seq,True)
    if n==2:
        parent,gate,child = records[:3]
        # The first version of the checker skipped this legitimate store opening.
        # Keeping only the original four labels would break physical continuity.
        need(parent["after"]!=child["before"] and parent["after"]==gate["before"]
             and gate["after"]==child["before"],"fifth step is material")
        need(gate["native"]["before"]==gate["native"]["after"]==[1581395,101,5],
             "unchanged logical pieces")
    # Prior site rows describe the exact immutable, already-installed packets.
    previous = (RELAY/f"records/relay-{n}/sites.jsonl").read_bytes().splitlines()
    bases = {}
    for line in previous:
        row=json.loads(line)
        if row["op"]=="read":
            bases[(row["site"],row["row"]["stage"])]=row
    actual = {}
    for line in (folder/"sites.jsonl").read_bytes().splitlines():
        entry=json.loads(line)
        k=(entry["site"],entry["row"]["stage"])
        need(k not in actual and entry["elapsed_ns"]>0,"six new source opens")
        need(all(entry[f]==bases[k][f] for f in ("site","op","row","read")),"installed packet")
        actual[k]=entry
    need(set(actual)==set(bases)=={(i,v) for i in range(3) for v in "PC"},"all sources")
    t=json.loads((folder/"clock.json").read_bytes())
    begin,end,log=t["started"],t["stop"],t["logs"]
    stages={v:[f"read{i}{v}" for i in range(3)] for v in "PC"}
    need(set(log)==set(labels+stages["P"]+stages["C"]),"controller coverage")
    for r in log.values():
        need(set(r)=={"start","stop","sent","output"} and begin<=r["start"]<r["stop"]<=end,
             "controller containment")
    # Take the envelope of overlapping source jobs, never add overlapping durations.
    schedule = [stages["P"]]
    for label in labels:
        if label=="child":
            schedule.append(stages["C"])
        schedule.append([label])
    intervals = []
    last = begin
    for group in schedule:
        a,b = min(log[x]["start"] for x in group),max(log[x]["stop"] for x in group)
        need(last<=a,"causal phase boundary")
        intervals.append([a-begin,b-begin])
        last=b
    loaded = sum(r["phases_ns"][4] for r in records)
    print("four-device",n,"window ms",end-begin,"intervals",intervals,
          "native invocation and check ns",loaded)
    return [end-begin,intervals,loaded]


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--replay",type=Path)
    p.add_argument("--native",type=Path)
    args=p.parse_args()
    freeze()
    refs=references()
    published = sorted((HERE/"records").glob("matrix-phase-b*/*"))
    contents = "".join(f"{sha(p.read_bytes())}  {p.relative_to(HERE)}\n" for p in published)
    need(sha(contents.encode())=="61bd29f7930bed50396f3ddcd6fb1d92594781fd4b4109f2f9e827b4e7e4c58e",
         "job record files")
    first = jobs(HERE/"records/matrix-phase-b1",refs,1)
    second = jobs(HERE/"records/matrix-phase-b2",refs,2)
    need(first==[54275,[[0,5774],[5868,12545],[12794,26526],[26619,31020],[34247,41613],
                        [49830,54275]],452092490],"first window")
    need(second==[98279,[[1,11812],[11933,20905],[21207,34015],[34230,57964],
                         [58722,82787],[83232,89568],[90121,98279]],803476516],"second window")
    replay(LOCAL,refs)
    if args.replay:
        replay(args.replay,refs)
    if args.native:
        extra = (args.native/"pregate.json").is_file()
        if (args.native/"clock.json").is_file() and (args.native/"sites.jsonl").is_file():
            jobs(args.native,refs,2 if extra else 1)
        else:
            names = ["parent"]+(["pregate"] if extra else [])+list(STANDARD[1:])
            verify([json.loads((args.native/(name+".json")).read_bytes()) for name in names],
                   refs,["read-p" if name=="pregate" else name for name in names],True)
    print("PASS")


if __name__=="__main__":
    main()
