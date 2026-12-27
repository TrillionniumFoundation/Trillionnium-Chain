"""Check fresh receipts against the frozen uncompressed commands and two offline optima."""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SWITCH = HERE.parent/"cell_matrix_switch"
sys.path.insert(0,str(SWITCH))
import verify as original
from catalog import catalog,command,compact

PROFILES = ("both","left-first","right-first")
MODES = (("replace",53680),("larger",53680),("replace",95046))
SIZES = {"P":41334,"D":53648}
COST = {x:y+41 for x,y in SIZES.items()}
WEIGHT = {x:y+32 for x,y in SIZES.items()}
SUBSETS = [frozenset(s) for s in ("","P","D","PD")]
FROZEN = "bbf32de1562819978e85c4ced9f7c4f31670d4a7c87428e1c951dabe25f33359"


def check(test,what):
    if not test:
        raise ValueError(what)


def sha(blob):
    return sha256(blob).hexdigest()


def best(seq,budget):
    choices = [s for s in SUBSETS if sum(WEIGHT[x] for x in s)<=budget]
    frontier = {frozenset():0}
    for v in seq:
        frontier = {new:min(cost+(0 if v in old else COST[v])
                            for old,cost in frontier.items() if new<=old|{v})
                    for new in choices if any(new<=old|{v} for old in frontier)}
    return min(frontier.values())


def intervals(seq,budget):
    last = {}
    gaps = []
    for j,v in enumerate(seq):
        if v in last:
            gaps.append((last[v],j,v))
        last[v] = j
    total = sum(COST[x] for x in seq)
    result = total
    for chosen in product((False,True),repeat=len(gaps)):
        held = [0]*len(seq)
        cost = total
        for pick,(i,j,v) in zip(chosen,gaps):
            if pick:
                cost -= COST[v]
                for t in range(i,j):
                    held[t]+=WEIGHT[v]
        if max(held)<=budget:
            result=min(result,cost)
    return result


def proofs():
    count = 0
    for n in range(1,8):
        for seq in product("PD",repeat=n):
            for b in (0,41365,41366,53679,53680,95045,95046):
                check(best(seq,b)==intervals(seq,b),"two optima")
                count+=1
    check(best("DPP",53680)==95064 and COST["D"]+2*COST["P"]==136439,"larger example")
    check(best("PDPDDP",95045)==177814 and best("PDPDDP",95046)==95064,"threshold")
    feasible = [s for s in SUBSETS if sum(WEIGHT[x] for x in s)<=53680]
    check(best("PDP",53680)==best("PDD",53680)==95064,"same prefix")
    worst = min(max(0 if x in keep else COST[x] for x in "PD") for keep in feasible)
    check(worst==41375,"one-step unknown successor")
    print("offline comparisons",count,"minimax extra",worst)


def one(data,k,mode,budget,cases,code):
    check(data["code"]==code and (data["profile"],data["policy"],data["budget"])==(k,mode,budget),
          "inputs")
    base = json.loads((SWITCH/"records"/(k+".json")).read_bytes())["rows"]
    rows = data["rows"]
    cache = {}
    missing = control = reads = writes = acks = pieces = loads = 0
    seq = ""
    for planned,prior,row in zip(original.plan(k),base,rows,strict=True):
        v,idx,complete,_ = planned
        seq+=v
        name,envelope,extra,requests,ack,t,result = row
        check(name==v and envelope==70+len(idx) and requests==prior[2],"source bytes")
        check(t>0 and result["cpu"]>0 and ack==5+len(compact(result)),"delivery")
        prior_report = prior[-1]
        meta = result["meta"]
        check(result==dict(prior_report,cpu=result["cpu"],meta=meta),"typed and cache")
        buf = command(cases,v,idx,complete)
        decl = compact({a:b for a,b in json.loads(buf).items() if a not in ("members","complete")})
        key = sha(decl)
        check(len(decl)==SIZES[v] and len(buf)+4==prior[1],"envelope objects")
        hit = key in cache
        before = dict(cache)
        check(extra==([] if hit else [37,SIZES[v]+4]),"miss charge")
        if not hit:
            if budget==95046:
                cache[key]=WEIGHT[v]
            elif mode=="replace" or not cache or v=="D":
                cache={key:WEIGHT[v]}
            missing+=1
        read = int(hit)*SIZES[v]
        written = int(not hit and key in cache)*SIZES[v]
        check(sum(cache.values())<=budget and
              meta==dict(before=before,after=cache,hit=hit,command=sha(buf),key=key,
                         read=read,written=written),"logical controls")
        charge = envelope+sum(extra)
        source = sum(q+s for _,_,q,s in requests)
        control+=charge
        reads+=read
        writes+=written
        pieces+=source
        acks+=ack
        if v=="D" and idx:
            loads+=charge+source
    low = best(seq,budget)+sum(row[1] for row in rows)
    check(control-low==(53689 if k!="both" and mode=="replace" and budget==53680 else 0),
          "offline difference")
    check(pieces==2098132,"piece traffic fixed")
    print(k,mode,budget,"miss",missing,"control",control,"opt",low,
          "read",reads,"write",writes,"D_fetch",loads,"with_reports",control+pieces+acks)
    return len(seq),sum(r[-1]["scan"] is not None for r in rows)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--records",type=Path,default=HERE/"records")
    args = p.parse_args()
    original.verify(argparse.Namespace(records=SWITCH/"records",native=SWITCH/"run-v10b.json"))
    files = [HERE/"reader.py",HERE/"trial.py",SWITCH/"local.py",SWITCH/"catalog.py"]
    code = {p.name:sha(p.read_bytes()) for p in files}
    cases = catalog()
    manifests = []
    processes = full = 0
    for k in PROFILES:
        for mode,b in MODES:
            name = f"{k}-{mode}-{b}.json"
            raw = (args.records/name).read_bytes()
            manifests.append((name,sha(raw)))
            count,ready = one(json.loads(raw),k,mode,b,cases,code)
            processes+=count
            full+=ready
    if args.records.resolve()==HERE/"records":
        listing = "".join(f"{h}  records/{name}\n" for name,h in sorted(manifests))
        check(sha(listing.encode())==FROZEN,"bundled captures")
    proofs()
    check((processes,full)==(48,42),"coverage")
    print("PASS new pipe processes",processes,"full",full,"partial",processes-full)


if __name__=="__main__":
    main()
