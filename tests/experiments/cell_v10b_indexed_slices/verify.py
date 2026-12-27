"""Independent byte oracle using the original systematic lanes and raw byte keys."""
import argparse
import base64
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from statistics import median
import zlib

HERE = Path(__file__).resolve().parent
SIBLINGS = HERE.parent
if not (SIBLINGS/"cell_v10b_passive_replica").is_dir():
    SIBLINGS = HERE.parents[1]/"Chain/tests/experiments"
FILES = {
    16384:"70a782b8bbeba27ba548e80af6d85bdc0f5a79e3d66b77f45dc502a16058ca31",
    4096:"500a3fd0ddc87f35b3d98dbc280c9fd41a0cf2955d9921fecbf8c4dc0ca30640",
    1024:"a51cfd5e6865cda038bb6196155dd3d6bd6461d38f08f73ba1419ebfc3bcf31e",
    256:"610712d24a3320666d65d0e56fd6461e60954aa21f6780319e0a4f7522cd31f9",
}
MODES = ("pread","mapped","memo","all")


def chk(ok,why):
    if not ok:
        raise ValueError(why)


def sha(b):
    return sha256(b).hexdigest()


def inputs(path):
    pub = path/"cell_v10b_passive_replica"
    roster = (pub/"owner.json").read_bytes()
    chk(sha(roster)=="4f16bc3f30dc244baa3dd1bd1ec9e58de63e50c1b0fa7eed07d60cc0c6d697ed","public roster")
    lanes = []
    for s in range(4):
        lane = zlib.decompress(base64.b64decode((pub/f"objects/s{s}.txt").read_bytes()))
        chk(sha(lane)==json.loads(roster)["inventory"][f"s{s}"][1],"stream")
        lanes.append(lane)
    raw = []
    while lanes[0]:
        n = int.from_bytes(lanes[0][40:44],"big")
        w = int.from_bytes(lanes[0][77:81],"big")+81
        block = b"".join(x[81:w] for x in lanes)[:n]
        chk(sha(block)==lanes[0][44:76].hex(),"original systematic read")
        raw.append(block)
        lanes = [x[w:] for x in lanes]
    diff = [i for i,(x,y) in enumerate(zip(raw[4],raw[9],strict=True)) if x!=y]
    chk(diff==[4506,4510,4514,4518],"four byte differences")
    p = [raw[i] for i in (4,5,6,7,1,8,3)]
    c = [raw[i] for i in (9,10,11,12,0,2,3)]
    chk(p[1:]==c[1:] and sum(map(len,p))==65656,"parent and child raw")
    def edit(x):
        return x[0],4504,16
    scattered = [edit(p),edit(c)]
    r = 20261226
    for _ in range(30):
        r = (r*1664525+1013904223)&0xffffffff
        scattered.append(((p,c)[r//2**29%2][r//2**26%4],16*(r//1024%1024),16))
    return p,c,{"edit":[edit(x) for x in (p,c,c,p,c,p)],"scatter":scattered,
                "switch":[(v,0,len(v)) for v in p+c+p]}


def blocks(b,n):
    return [b[i:i+n] for i in range(0,len(b),n)]


def account(size,p,c,doc,frozen):
    seen = set()
    total = 0
    physical = 0
    control = 0
    for groups,measured in zip((p,c),doc["space"],strict=True):
        parts = [x for v in groups for x in blocks(v,size)]
        fresh = set(parts)-seen
        body = 6*sum(81+(len(x)+3)//4 for x in fresh)
        rows = 236*len(fresh)
        pins = 32*len(fresh)
        view = 8+72*7+4*len(parts)
        control += pins+view
        total += body+rows+pins+view
        physical += body
        seen.update(fresh)
        chk(measured[:6]==[len(fresh),body,rows,pins,view,total],"write/append ledger")
        if frozen:
            lens = [physical//6]*6+[236*len(seen),32*len(seen)]+[view]*(1+int(groups is c))
            chk(measured[6]==sum((x+4095)//4096*4096 for x in lens),"observed file allocation")
        counts = Counter(parts)
        for data,count in counts.items():
            if count>1:
                chk(data==b" "*len(data),"repeated padding")
    chk(doc["space"][1][0]==1,"one edited block")
    return control,len(seen)


def simulate(size,p,c,trace,policy,mode,limit,entries):
    # Reference identities are raw bytes. The worker uses directory indices.
    priority = []
    visited = set()
    peak = 0

    def count(query,admission=False):
        nonlocal peak
        reads = hits = misses = decoded = checked = 0
        start = len(visited)
        for group,pos,n in query:
            if policy=="full" or admission:
                checked += len(group)
                pos,n = 0,len(group)
            for offset in range(pos-pos%size,pos+n,size):
                obj = group[offset:offset+size]
                if obj in priority:
                    hits += 1
                    priority.remove(obj)
                    priority.append(obj)
                else:
                    cost = len(obj)
                    misses += 1
                    reads += 4*(81+(cost+3)//4)
                    decoded += cost
                    visited.add(obj)
                    if not admission and cost<=limit:
                        priority.append(obj)
                        while sum(map(len,priority))>limit:
                            priority.pop(0)
                peak = max(peak,sum(map(len,priority)))
        lookups = {"all":0,"memo":len(visited)-start}.get(mode,misses)
        resident = {"all":entries,"memo":len(visited)}.get(mode,0)
        return [236*lookups,reads,4*misses+lookups,hits,misses,decoded,checked,peak,
                sum(map(len,priority)),236*resident]
    initial = count([(v,0,len(v)) for v in p+c] if policy=="admit" else [],True)
    if mode=="all":
        initial[0] = 236*entries
        initial[2] += 1
    return [initial,count(trace),count(trace)]


def first(r):
    return r[4]+sum(sum(w[:2]) for w in r[5:7])


def repeat(r):
    return sum(r[7][:2])


def stats(measured):
    print("original index. mode | n | descriptor B | source B | median CPU ms | median wall ms")
    for mode in MODES:
        sample = [v for v in measured[16384] if v[1]==mode]
        estimates = [sum(sum(w[i] for w in r[5:]) for r in sample) for i in (0,1)]
        timing = [median(sum(w[i] for w in r[5:]) for r in sample) for i in (-2,-1)]
        print(mode,len(sample),*estimates,*(round(t/1e6,3) for t in timing))
    print("memo. bytes per empty and repeated session, warm raw hits, and misses")
    for size,all_rows in measured.items():
        for r in all_rows[:len(all_rows)//2]:
            if r[1]=="memo":
                print(size,r[0],r[2],r[3],first(r),repeat(r),r[7][3:5])
    print("zero raw cap. modeled winner as trace count rises, over 1..100")
    for query in ("edit","scatter","switch"):
        rates = {}
        for size,all_rows in measured.items():
            for r in all_rows:
                if r[1:4]==["memo",query,0]:
                    rates[size,r[0]] = first(r),repeat(r)
        prior = None
        for k in range(1,101):
            best = min(rates,key=lambda key:rates[key][0]+(k-1)*rates[key][1])
            if best!=prior:
                print(query,k,best,rates[best])
                prior = best


def main(args):
    p,c,jobs = inputs(args.experiments)
    result = {k:sha(b"".join(v[i:i+n] for v,i,n in query)) for k,query in jobs.items()}
    frozen = args.records.resolve()==HERE/"records"
    measured = {}
    for size,pin in FILES.items():
        data = (args.records/f"{size}.json").read_bytes()
        chk(not frozen or sha(data)==pin,"frozen receipt")
        doc = json.loads(data)
        for path in (HERE/"fixtures.py",HERE/"reader.py",HERE/"measure.py",
                     HERE.parent/"cell_v10b_dynamic_reads/run.py",
                     HERE.parent/"cell_v10b_recovery_io/experiment.py",
                     HERE.parent/"cell_v10b_recovery_io/repair.py"):
            chk(doc["scripts"][path.name]==sha(path.read_bytes()),"worker sources")
        chk(doc["size"]==size and doc["outputs"]==result,"ordered results")
        control,entries = account(size,p,c,doc,frozen)
        policy = ["full"] if size==16384 else ["full","admit"]
        expected = list(product(policy,MODES,jobs,(0,16384,69752)))
        for run,sequence in [("forward",expected),("reverse",expected[::-1])]:
            for row,key in zip(doc[run],sequence,strict=True):
                chk(tuple(row[:4])==key and row[4]==control,"coverage")
                exact = simulate(size,p,c,jobs[row[2]],row[0],row[1],row[3],entries)
                chk([x[:10] for x in row[5:]]==exact,("phase ledger",key))
                chk(all(min(x[10:])>0 for x in row[5:]),"phase clocks")
        measured[size]=doc["forward"]+doc["reverse"]
    stats(measured)
    print("verified",sum(map(len,measured.values())),"local cases with two traces each")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--experiments",type=Path,default=SIBLINGS)
    parser.add_argument("--records",type=Path,default=HERE/"records")
    main(parser.parse_args())
