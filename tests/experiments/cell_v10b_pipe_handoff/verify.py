"""Reconstruct public expectations from systematic lanes. Audit all framing and cache changes."""
import argparse
import base64
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import struct
import zlib

HERE = Path(__file__).resolve().parent
DEFAULT = HERE.parent
if not (DEFAULT/"cell_v10b_passive_replica").is_dir():
    DEFAULT = HERE.parents[1]/"Chain/tests/experiments"
FROZEN = {
    "rotate":"8345832ec77949b2809633a1ced3628824675ac37f34a214ebb5ae55ea8f88c9",
    "split":"cf2354a90f1eaeb389a7b05963d425f4bb848c7cbe60d484bc9b543fff3a8ff9",
    "steady":"72bbebef71e87af74b3983cc861b068fb9e7e943b0efece703d6f2e2f0161cf9"
}
WEIGHTS = [96,96,88,90]+[4177]*4+[88]+[4177]*4
WANTED = {"P":[1,3,4,5,6,7,8],"C":[0,2,3,9,10,11,12]}
SCHEDULE = list(zip([10,20,21,30,31,32,799,799,800,900],"PPPPCCCPPC",strict=True))


def check(x,label):
    if not x:
        raise ValueError(label)


def sha(b):
    return sha256(b).hexdigest()


def wire(v):
    return json.dumps(v,sort_keys=True,separators=(",",":")).encode()


def original(base):
    d = base/"cell_v10b_passive_replica"
    control = wire([(d/"owner.json").read_text()]+[(d/"objects"/f"{name}.txt").read_text()
                   for name in ("plan-7.crp1","parent","packed")])+b"\n"
    key = sha(b"public-test/CRP1-TCV2+owner/1\0"+control)
    reads = (base/"cell_v10b_manifest_lifecycle/observed.json").read_bytes()
    check(sha(reads)=="8971f0978f6f94165b5edbb22e6dbe56972b2cbbae3cb6bcfe2ecfb733d34b45","owner observations")
    views = {a["at"]:a for r in json.loads(reads)["trials"][0] for a,ns in r["views"]}
    check(all(v["key"]==key for v in views.values()) and len(control)==22890,"same content")
    inv = json.loads((d/"owner.json").read_bytes())["inventory"]
    lanes = []
    for s in range(6):
        f = zlib.decompress(base64.b64decode((d/f"objects/s{s}.txt").read_bytes()))
        check(sha(f)==inv[f"s{s}"][1],"inventory")
        lanes.append(f)
    raw = []
    for w in WEIGHTS:
        n = int.from_bytes(lanes[0][40:44],"big")
        data = b"".join(f[81:w] for f in lanes[:4])[:n]
        check(sha(data)==lanes[0][44:76].hex(),"systematic")
        raw.append(data)
        lanes = [f[w:] for f in lanes]
    check(not any(lanes),"end")
    expected = {}
    for name,indices in WANTED.items():
        members = {len(raw[i]):raw[i] for i in indices if len(raw[i])<16384}
        members[65536] = b"".join(raw[i] for i in indices if len(raw[i])==16384)
        blob = b"".join(members[n] for n in (27,34,59,65536))
        want = b"".join(struct.pack("<f",2*(i+int(name=="C" and 100<=i<=103))+1) for i in range(15358))
        check(len(blob)==65656,"all files")
        expected[name] = [sha(blob),sha(want)]
    check(expected["P"]!=expected["C"],"version outputs")
    return key,views,raw,expected


def audit(rows,p,order,policy,views,raw,expected):
    a,b,c = order
    active = {21:[a,b],32:[a,c] if policy=="rotate" else [a],
              799:{"rotate":[],"split":[c],"steady":[a]}[policy]}
    lanes = set()
    parts = set()
    cache = set()
    for step,(when,v) in zip(rows,SCHEDULE,strict=True):
        t,ver,out,frames,files,logical,cpu,elapsed = step
        check((t,ver)==(when,v) and min(cpu,elapsed)>0,"request and timing")
        view = views[t]
        check(frames[0]==["V",3,0,40,4+len(wire(view))],"current observation first")
        eligible = view["current"]==["current","current"]
        check(eligible==(t in (21,32,799)),"gate")
        lookups = 0
        hits = sum(raw[j] in cache for j in WANTED[v])
        missing = [j for j in WANTED[v] if raw[j] not in cache]
        needs = [j for j in missing if sum((j,s) in parts for s in range(6))<4]
        for kind,site,mask,tx,rx in frames[1:]:
            check(eligible,"no lookup while waiting")
            if kind=="L":
                check((site,mask,tx,rx)==(3,0,40,4+len(active[t])),"route")
                lookups += 1
                continue
            check(lookups==1 and site in active[t],"current directory")
            if kind=="M":
                check(site not in lanes and t==21 and [mask,tx,rx]==[0,40,11451],"control")
                lanes.add(site)
                continue
            check(kind=="D" and len(lanes)==2,"selected data")
            selected = [i for i in range(13) if mask>>i&1]
            check(mask==sum(1<<i for i in selected) and tx==40+len(selected) and
                  rx==4+2*sum(WEIGHTS[j] for j in selected),"framing")
            if p=="whole":
                check(t==21 and selected==list(range(13)),"whole")
            elif p=="single":
                check(len(selected)==1 and selected[0] in needs,"one")
            else:
                check(selected==needs,"per-site batch")
            for j in selected:
                for s in (2*site,2*site+1):
                    check((j,s) not in parts,"no duplicate transfer")
                    parts.add((j,s))
        check(lookups==int(eligible and bool(needs)),"bounded discovery")
        if not eligible:
            check(out==["hold",0,0,0],"held")
        else:
            check(len(lanes)==2,"metadata assembled")
            if t==21:
                check(len(parts)==(52 if p=="whole" else 28),"initial slots")
            if v=="C":
                ids = {s//2 for j,s in parts if j==9}
                want = {a,b} if p=="whole" else (
                    {a,c} if policy=="rotate" else set() if p=="wait" else
                    {a,c} if t==799 and policy=="split" else {a})
                check(ids==want,"child coverage")
            short = [(j,sum((j,s) in parts for s in range(6))) for j in missing]
            short = [(i,n) for i,n in short if n<4]
            if short:
                check(out==["defer",hits,len(short),short[0][1]],"incomplete")
            else:
                check(out==["loaded",hits,len(missing),0,*expected[v]],"full output")
                cache.update(raw[i] for i in missing)
        check(files==len(lanes)+len(parts)+len(cache),"cache entries")
        check(logical==11447*len(lanes)+sum(WEIGHTS[i] for i,s in parts)+sum(map(len,cache)),
              "cache bytes")


def ms(values):
    return round(median(values)/1e6,3)


def main(args):
    key,views,raw,expected = original(args.experiments)
    outcomes = Counter()
    total = Counter()
    stats = defaultdict(list)
    initial = []
    timing = defaultdict(list)
    breakdown = defaultdict(Counter)
    print("profile, policy, V/L/M/D calls, requests B, replies B, CRS1 B, end cache B, first parent ms, actor-ready ms")
    for mode,pin in FROZEN.items():
        data = (args.records/f"{mode}.json").read_bytes()
        check(args.records.resolve()!=HERE/"records" or sha(data)==pin,"frozen")
        doc = json.loads(data)
        check(doc["id"]==key and doc["mode"]==mode,"known control")
        for f in ("exercise.py","consumer.py","pipes.py"):
            check(doc["scripts"][f]==sha((HERE/f).read_bytes()),"script")
        check(len(doc["rows"])==12,"case count")
        groups = defaultdict(list)
        for p,order,ready,rows in doc["rows"]:
            a,b,c = order
            check(order==[a,(a+1)%3,(a+2)%3] and 0<=a<=2,"permutation")
            starts = [[10,3],[21,a],[21,b]]+{"rotate":[[32,c]],"split":[[799,c]],"steady":[]}[mode]
            check([r[:2] for r in ready]==starts and all(i[-1]>0 for i in ready),"service startup")
            audit(rows,p,order,mode,views,raw,expected)
            totals = [m for step in rows for m in step[3]]
            counts = Counter(x[0] for x in totals)
            outcomes.update(step[2][0] for step in rows)
            traffic = [sum(f[i] for f in totals) for i in (3,4)]
            payload = sum(f[4]-4 for f in totals if f[0]=="D")
            summary = [tuple(counts[k] for k in "VLMD"),*traffic,payload,rows[-1][5]]
            groups[p].append([a,summary,rows[2][-1],sum(x[-1] for x in ready if x[0]<=21)])
            startup = sum(r[-1] for r in ready if r[0]<=21)
            initial.append((startup,rows[2][-2],startup+rows[2][-1]))
            for f in totals:
                breakdown[f[0]].update(dict(calls=1,request=f[-2],response=f[-1]))
            for t,v,out,frames,*_ in rows:
                timing[p,t,v,out[0]].append(sum(f[3]+f[4] for f in frames))
            total.update(counts)
            total.update(dict(request=traffic[0],response=traffic[1],data=payload,
                              reports=sum(5+len(wire([r[2],r[6]])) for r in rows),ready=len(ready)))
            for row in rows:
                stats[row[0],row[1],row[2][0]].append(row[7])
        check(set(groups)=={"single","batch","whole","wait"},"policies")
        for p,group in groups.items():
            check([v[0] for v in group]==[0,1,2] and all(v[1]==group[0][1] for v in group),"rotations")
            print(mode,p,*group[0][1],ms([v[2] for v in group]),ms([v[3] for v in group]))
    check(outcomes==Counter(hold=216,defer=30,loaded=114),"total decisions")
    for k,v in sorted(stats.items()):
        print(k,len(v),ms(v))
    print("startup / parent CPU / combined startup and parent wall ms",*(ms(v) for v in zip(*initial)))
    for k,v in sorted(breakdown.items()):
        print(k,dict(v))
    for k,v in sorted(timing.items()):
        if k[1] in (21,32,799,800) and k[0] in ("batch","whole"):
            print("framed B",k,sorted(set(v)))
    print("outcomes",dict(outcomes))
    print("ledger",dict(total))
    print("local pipe bytes including relay and observer",2*(total["request"]+total["response"])+
          total["reports"]+total["ready"])


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--records",type=Path,default=HERE/"records")
    parser.add_argument("--experiments",type=Path,default=DEFAULT)
    main(parser.parse_args())
