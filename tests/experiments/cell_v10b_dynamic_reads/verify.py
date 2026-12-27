"""Independent request oracle, exhaustive state transitions, and observed I/O checks."""
import argparse
import base64
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import zlib

HERE = Path(__file__).resolve().parent
SIBLINGS = HERE.parent
if not (SIBLINGS/"cell_v10b_passive_replica").is_dir():
    SIBLINGS = HERE.parents[1]/"Chain/tests/experiments"
FIXED = {
    "forward":"8ef412a9fad30af34dee5fd6f57b09b04608dbb5c2317e08ec89bff9eec85562",
    "reverse":"fdd15a2f68ced2e4cf64bc3573d74b8a0a1fde0a56b525867238f0f8143d49db",
    "memory":"673cda16a9840e640fe7bfb55be86a1c49aead47b8d7351aeeeb4af7b629caac",
}
BASE = [16384]*4+[34,27,59,16384]
READ = [16708]*4+[360,352,384,16708]
LIMITS = (0,16384,32768,49272,65655,65656,82040)
GROUP = (6,6,5,4,7,1,2,3,5,0,1,2,3)
SIZE = [sum(n for g,n in enumerate(BASE) if i>>g&1) for i in range(256)]
P = [4,5,6,7,1,8,3]
C = [9,10,11,12,0,2,3]


def complete(ids):
    return [(i,0,BASE[GROUP[i]]) for i in ids]


a,b = [(4,4504,16)],[(9,4504,16)]
x,y = complete(P),complete(C)
WORK = {
    "switch":[x,y,y,x,y,x],
    "slices":[a,b,b,a,b,a],
    "mixed":[x,b,[(9,16376,8),(10,0,8),(2,0,27)],b,a,
             [(11,16376,8),(12,0,8),(3,0,34)],b,x],
}


def ok(value,why):
    if not value:
        raise ValueError(why)


def sha(v):
    return sha256(v).hexdigest()


def outputs(root):
    # Assemble requested bytes directly from original systematic streams.
    # The worker used a mix of systematic and parity fragments instead.
    pub = root/"cell_v10b_passive_replica"
    inv = json.loads((pub/"owner.json").read_bytes())["inventory"]
    streams = []
    for s in range(4):
        name = f"s{s}"
        stream = zlib.decompress(base64.b64decode((pub/"objects"/(name+".txt")).read_bytes()))
        ok(sha(stream)==inv[name][1],"source stream")
        streams.append(stream)
    payload = []
    for g in GROUP:
        w = READ[g]//4
        block = b"".join(v[81:w] for v in streams)[:BASE[g]]
        ok(sha(block)==streams[0][44:76].hex(),"raw")
        payload.append(block)
        streams = [v[w:] for v in streams]
    ok(payload[4][4504:4520]!=payload[9][4504:4520],"distinct requested bytes")
    return {k:sha(b"".join(payload[j][o:o+n] for frame in trace for j,o,n in frame))
            for k,trace in WORK.items()}


@lru_cache(None)
def subsets(mask):
    out = []
    r = mask
    while r:
        out.append(r)
        r = (r-1)&mask
    return out+[0]


@lru_cache(None)
def optimal(name,cap,parent):
    # Separate minimum costs for range and bundle. They can use different plans.
    cost = {0:(0,0)}
    for step,frame in enumerate(WORK[name]):
        dp = {(s,False):v for s,v in cost.items()}
        for pos,(i,_,_) in enumerate(frame):
            g = GROUP[i]
            nxt = {}
            for (s,charged),(vr,vb) in dp.items():
                miss = not s>>g & 1
                a = vr + READ[g]*miss
                b = vb + sum(READ)*(miss and not charged)
                for after in subsets(s|1<<g):
                    if SIZE[after]>cap:
                        continue
                    if parent and (step or pos==len(frame)-1) and after&254!=254:
                        continue
                    key = (after,charged or miss)
                    u,v = nxt.get(key,(10**9,10**9))
                    nxt[key] = min(u,a),min(v,b)
            dp = nxt
        cost = {}
        for (s,_),(u,v) in dp.items():
            x,y = cost.get(s,(10**9,10**9))
            cost[s] = min(x,u),min(y,v)
    return tuple(min(v) for v in zip(*cost.values()))


def audit(key,path,mode):
    name,cap,policy = key
    mask = index = hit = gone = bypass = peak = parent = 0
    size = rep = calls = opens = buf = user = checked = recovered = 0
    used = set()
    last = {}
    for f,frame in enumerate(WORK[name]):
        misses = set()
        for i,_,n in frame:
            g = GROUP[i]
            bit = 1<<g
            t = path[index]
            user += n
            checked += BASE[g]
            ok(not t&~(mask|bit) and SIZE[t]<=cap,"valid transition")
            if mask&bit:
                hit |= 1<<index
            else:
                bypass += not t&bit
                recovered += BASE[g]
                misses.add(g)
            if policy != "offline":
                pin = {"parent":254,"common":126,"lru":0}[policy]
                result = mask|bit
                evictable = sorted((j for j in range(8) if (mask&~pin)>>j&1),key=last.get)
                while SIZE[result]>cap and evictable:
                    result ^= 1<<evictable.pop(0)
                if SIZE[result]>cap:
                    result = mask
                ok(t==result,"online policy")
            last[g] = index
            gone += (mask&~t).bit_count()
            peak = max(peak,SIZE[t])
            mask = t
            index += 1
        if mask&254==254:
            parent |= 1<<f
        if not misses:
            continue
        read = set(range(8)) if mode=="bundle" else misses
        lengths = [READ[j] for j in read]
        size += sum(lengths)
        rep += sum(READ[j] for j in read&used)
        used |= read
        spans = sum(j-1 not in read for j in read)
        if mode in ("bundle","adjacent"):
            buf = max(buf,sum(lengths))
            calls += 4*spans
        else:
            buf = max(buf,max(lengths))
            calls += 4*len(read)
        opens += 4*(len(read) if mode=="single" else 1)
    ok(index==len(path),"full trace")
    return [hit,gone,bypass,peak,mask,parent,size,rep,calls,opens,buf,user,checked,recovered]


def eager(args,frozen,output):
    raw = (args.records/"eager.json").read_bytes()
    ok(not frozen or sha(raw)=="6145e309e93af0f704afc9745429f15c2f4f43eb61e91b1713a98f11051ae4c9",
       "eager record")
    info = json.loads(raw)
    ok(info["script"]==sha((HERE/"eager.py").read_bytes()),"eager script")
    seen = set()
    for row in info["rows"]:
        name,cap,pin,loads = row[:4]
        seen.add((name,cap,pin))
        frame = [[GROUP[j] for j,_,_ in parts] for parts in WORK[name]]
        demand = [sum(1<<g for g in batch) for batch in frame]
        fixed = 254 if pin else 0
        # The price of any one complete read is constant. If a request is
        # covered, keeping the entire cache dominates discarding a subset for free.
        prices = {0:0}
        for request in demand:
            fee = 1+min(prices.values())
            prices = {s:min(fee,prices.get(s,fee) if request&s==request else fee)
                      for s in range(256) if SIZE[s]<=cap and s&fixed==fixed}
        count = loads.bit_count()
        ok(count==min(prices.values()),"minimum bundle count")
        resident = hits = pos = evictions = extra = peak = kept = decoded = 0
        for i,batch in enumerate(frame):
            if loads>>i&1:
                # The measured policy keeps precisely the groups required in
                # free requests until its next paid read, plus the pin.
                target = fixed
                for j in range(i+1,len(frame)):
                    if loads>>j&1:
                        break
                    target |= demand[j]
                evictions += (resident&~target).bit_count()
                resident &= target
            else:
                ok(demand[i]&resident==demand[i],"no input needed")
                target = resident
            for g in batch:
                if resident>>g&1:
                    hits |= 1<<pos
                else:
                    decoded += BASE[g]
                pos += 1
            ahead = target&~(resident|demand[i])
            decoded += SIZE[ahead]
            extra += ahead.bit_count()
            peak = max(peak,SIZE[target])
            resident = target
            if resident&254==254:
                kept |= 1<<i
        ok(peak<=cap and row[4:14]==[hits,evictions,extra,peak,kept,count*84636,(count-1)*84636,
                                     4*count,84636,decoded],"prefetch ledger")
        ok(row[-2]==output[name] and row[-1]>0,"prefetch output")
        if args.all:
            print("prefetch",name,cap,pin,count,"source",row[9],"traced",row[-1])
    ok(len(info["rows"])==25 and seen=={(name,c,pin) for name in WORK for c in LIMITS
       for pin in (0,1) if not pin or name!="slices" and c>=65656},"prefetch coverage")


def main(args):
    result = outputs(args.experiments)
    frozen = args.records.resolve()==HERE/"records"
    profile = {(name,c,p) for name in WORK for c in LIMITS
               for p,bound in (("lru",0),("common",49272),("parent",65656),("offline",0))
               if c>=bound}
    modes = ("single","range","adjacent","bundle")
    expected = {(*key,m) for key in profile for m in modes}
    reference = {}
    summary = defaultdict(list)
    for token,digest in FIXED.items():
        raw = (args.records/f"{token}.json").read_bytes()
        ok(not frozen or sha(raw)==digest,"frozen observation")
        obj = json.loads(raw)
        for name in ("run.py","read.py","schedule.py","experiment.py","repair.py"):
            folder = HERE if name not in ("experiment.py","repair.py") else HERE.parent/"cell_v10b_recovery_io"
            ok(sha((folder/name).read_bytes())==obj["code"][name],"script")
        ok(obj["run"]==token and obj["control"]==5159 and obj["outputs"]==result,"outputs")
        ok(not frozen or obj["allocated"]==[319488,147456],"observed file blocks")
        plans = {(n,c,p):bytes.fromhex(route) for n,c,p,route in obj["plans"]}
        ok(set(plans)==profile and len(obj["plans"])==60,"coverage")
        order = []
        for row in obj["records"]:
            key = tuple(row[:4])
            order.append(key)
            ok(row[4:18]==audit(key[:3],plans[key[:3]],key[3]),("actual ledger",key))
            ok(min(row[18:20])>0 and (row[20]>0)==(token=="memory"),"timing")
            ok(reference.setdefault(key,row[:18])==row[:18],"exact replay")
            summary[key].append(row)
        ok(len(order)==240 and set(order)==expected,"layout coverage")
        if token=="forward":
            initial = order
        ok(order==(initial[::-1] if token=="reverse" else initial),"paired order")
    for name in WORK:
        for limit in LIMITS:
            opt = optimal(name,limit,False)
            ok(reference[name,limit,"offline","range"][10]==opt[0],"exact offline minimum")
            if name!="slices" and limit>=65656:
                pinned = optimal(name,limit,True)
                ok(reference[name,limit,"parent","range"][10]==pinned[0],"pinned online")
            else:
                pinned = ()
            print("independent optima",name,limit,opt,"parent preserved",pinned)
    print("trace cap policy mode hits misses evictions bypass resident peak parent steps read reread calls opens wire peak control+read traced")
    for key,group in summary.items():
        name,c,p,m = key
        if args.all or (m=="range" and (name!="slices" or c<=32768)):
            first = group[0]
            print(*key,first[4].bit_count(),sum(map(len,WORK[name]))-first[4].bit_count(),
                  *first[5:8],first[9].bit_count(),*first[10:15],5159+first[10],group[-1][-1])
    eager(args,frozen,result)
    print("verified 480 timed and 240 separately traced replays plus 25 whole-stream prefetch cases")


if __name__=="__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--experiments",type=Path,default=SIBLINGS)
    ap.add_argument("--records",type=Path,default=HERE/"records")
    ap.add_argument("--all",action="store_true")
    main(ap.parse_args())
