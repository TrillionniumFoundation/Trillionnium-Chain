"""Independent finite scheduling and reconstruction of every local expected transcript."""
import argparse
from functools import lru_cache
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
OLD = HERE.parent/"cell_v10b_pipe_handoff"
spec = importlib.util.spec_from_file_location("original",OLD/"verify.py")
ref = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ref)
PINS = {
    "idle2":"04a56ac32d861a929821a01ba65f1e39cd01af1343d6a4a45c3561303b224fe7",
    "keep2":"570519bcea392de7a090b192e89ee38734c2e949e8394f1a5fbaad4820db85da",
    "next2":"8b77acc39eacb47927b9e19f7f6ee1eb2462b878854b4b6d0eecc2eeffd89906",
    "spread3":"b684d95ac4cd570291c3ea50d50bba30b834383079d946b57cea9971d9ae9573",
    "raw":"2951bd12a507348a13fcbc0242ba591a557dc330c7dfbc3d707e6086e58ffa98"
}
PAIRS = (3,12,48)


def require(x,name):
    if not x:
        raise ValueError(name)


def all_masks(q):
    return [x for x in range(64) if x.bit_count()<=q]


def better(values):
    return max(values,key=lambda v:(v[0],-v[1]),default=(0,0))


def optimum(q,idle_limit,allow_same=False,rounds=4):
    """The objective maximizes completions then minimizes reads over all words.
    At a branch, charge the current action once for each still possible suffix.
    """
    masks = all_masks(q)
    degree = 6 if allow_same else 4

    @lru_cache(None)
    def solve(h,s,x):
        if not h:
            return (1,0)
        counts = paid = 0
        for nxt,pair in enumerate(PAIRS):
            if nxt==s and not allow_same:
                continue
            for flip in (False,True):
                candidates = []
                for bought in (0,pair,pair&-pair,pair^(pair&-pair)):
                    fee = bought.bit_count()
                    seen = x|bought
                    enough = seen.bit_count()>=4
                    if (flip and not enough) or (not flip and fee>idle_limit):
                        continue
                    for dest in masks:
                        # With four alternate labels the entire alternate can
                        # be restored; on a flip the former active is complete.
                        if not enough and dest&~seen:
                            continue
                        ok,units = solve(h-1,nxt,dest)
                        candidates.append((ok,units+fee*degree**(h-1)))
                ok,units = better(candidates)
                counts += ok
                paid += units
        return counts,paid

    return better(solve(rounds,0,initial) for initial in masks)


def word(i):
    """Rank in the four-way tree. Bit one indexes the next live source."""
    last = 0
    result = []
    for shift in (6,4,2,0):
        d = (i>>shift)&3
        last = [s for s in range(3) if s!=last][d//2]
        result.append((last,d%2))
    return result


@lru_cache(None)
def hindsight(events,standby):
    if not events:
        return 0
    s,flip = events[0]
    best = 10**6
    for r in range(64):
        if r&~PAIRS[s]:
            continue
        complete = (standby|r).bit_count()>=4
        if flip and not complete:
            continue
        for dest in all_masks(2):
            if complete or not dest&~(standby|r):
                best = min(best,r.bit_count()+hindsight(events[1:],dest))
    return best


def replay(policy,doc,outputs):
    h = sha256()
    common = {}
    completed = served = input_bytes = idle_bytes = flips = 0
    rows = doc["rows"]
    require(len(rows)==256,"all histories")
    for i,(encoded,loads,source,peak,seed,wall,cpu) in enumerate(rows):
        trace = word(i)
        evidence = bytes.fromhex(encoded)
        q = 3 if policy=="spread3" else 0 if policy=="raw" else 2
        require(peak==(82040 if q==0 else 65656+q*4177),"resident bytes")
        require(len(evidence)==1+2*min(4,loads+1) and min(seed,wall,cpu)>0,"case receipt")
        h.update(outputs["P"]+outputs["C"])
        bits = evidence[0]
        require(bits.bit_count()==q,"bootstrap reserve")
        if policy!="next2":
            require(bits==common.setdefault((),bits),"causal start")
        v = "P"
        n = local = 0
        for t,(site,flip) in enumerate(trace):
            read,after = evidence[1+2*t:3+2*t]
            if policy!="next2":
                prefix = tuple(trace[:t+1])
                require(common.setdefault(prefix,(read,after))==(read,after),"causal action")
            require(after<64 and after.bit_count()<=q and not read&~PAIRS[site],"available labels")
            require(not read&bits,"no duplicate")
            local += read.bit_count()
            if flip and q and (bits|read).bit_count()<4:
                require(policy=="idle2" and (bits|PAIRS[site]).bit_count()<4 and
                        read==0 and after==bits,"legitimate defer")
                break
            if not flip:
                idle_bytes += read.bit_count()*4177
                require(policy=="keep2" or not read,"idle policy")
                require(not after&~(bits|read),"available reserve")
            else:
                flips += 1
                v = "P" if v=="C" else "C"
                require(not q or (bits|read).bit_count()==4,"complete")
            h.update(outputs[v])
            bits = after
            n += 1
        require((n,4177*local)==(loads,source),"trace bytes")
        if policy=="next2":
            require(local==min(hindsight(tuple(trace),m) for m in all_masks(2))
                    ==2*sum(f for _,f in trace),"clairvoyant optimum")
        served += n
        completed += int(n==4)
        input_bytes += source
    require(h.hexdigest()==doc["transcript"],"full ordered release contents")
    if policy in ("keep2","spread3","idle2"):
        score = optimum(q,2 if policy=="keep2" else 0)
        require(score==(completed,input_bytes//4177),"optimal causal count and read cost")
    print(policy,completed,served,flips,input_bytes,idle_bytes,
          *(round(median(r[i] for r in rows)/1e6,3) for i in (4,5,6)))


def main(args):
    _,_,_,expected = ref.original(args.experiments)
    outputs = {v:bytes.fromhex(p[0]) for v,p in expected.items()}
    print("policy complete histories | served | switches | source B | idle B | seed, service, CPU medians ms")
    for policy,digest in PINS.items():
        buf = (args.records/f"{policy}.json").read_bytes()
        require(args.records.resolve()!=HERE/"records" or sha256(buf).hexdigest()==digest,"frozen")
        d = json.loads(buf)
        require(d["policy"]==policy,"policy")
        for f in (HERE/"play.py",HERE/"run.py",OLD/"consumer.py",OLD/"pipes.py",
                  HERE.parent/"cell_v10b_recovery_io/repair.py",
                  args.experiments/"cell_v10b_split_metadata/bundle.py"):
            require(d["code"][f.name]==sha256(f.read_bytes()).hexdigest(),"script identity")
        replay(policy,d,outputs)
    g,d = 1,1
    for h in range(1,51):
        g,d = 2*g+2*d,2*g+d
        if h<=10 or h in (20,50):
            require(g==optimum(2,0,rounds=h)[0],"long history recurrence")
        if h<=10:
            require(optimum(2,2,rounds=h)==(4**h,(2*h-1)*4**h),"minimum refresh cost")
            require(optimum(3,0,rounds=h)==(4**h,h*4**h//2),"one per switch")
        if h in (4,10,20,50):
            print("modeled no-refresh peak coverage",h,g,4**h,g/(4**h))
    print("additional modeled cases. q, idle read cap, consecutive repeats allowed, completions and read pieces")
    for q,cap,repeat in [(1,2,False),(2,1,False),(2,2,True),(3,0,True)]:
        print(q,cap,repeat,optimum(q,cap,repeat))


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--experiments",type=Path,default=ref.DEFAULT)
    p.add_argument("--records",type=Path,default=HERE/"records")
    main(p.parse_args())
