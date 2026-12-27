"""Reconstruct every adaptive contact, then stress-test ID-blind fixed graphs."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import permutations
from pathlib import Path
import sys
import calc_graph as g
from calc_outcome import locked,require,encode

PEER = "2b024a57b0a917b7ec1123d160c498cfe06f702e533f3a3140480dc5edbec385"
CASES = [("local",-1)]+[(rule,d) for rule in ["ring","all","online"] for d in g.DROPS]
SIZE = 8*((257*258)//2+4*257)


def contact(kind,who,b,exit_id,memory):
    if not b or kind=="local":
        return []
    options = [i for i in g.OWN if i not in (who,exit_id)]
    if kind=="all":
        return options
    target = (who+(1 if kind=="ring" else b))%4
    if kind=="ring" or b<4:
        return [target] if target in options else []
    scores = {}
    for i in options:
        changes = [v for source,v in memory if source==[i]]
        if changes and sum(changes)>0:
            scores[i] = F(sum(changes),len(changes))
    if not scores:
        return []
    return [min(scores,key=lambda i:(-scores[i],i))]


def verify(panel,item,folder,code):
    history = [[[] for _ in g.OWN] for _ in CASES]
    gains = [[[0,0,0] for _ in g.OWN] for _ in CASES]
    require(len(item["seals"])==len(panel["reports"])==8 and item["n"]==panel["n"])
    require(item["fixed"]==[max(t) for t in panel["fixed"]])
    count = 0
    for b,(ids,_,choice,success) in enumerate(panel["reports"]):
        sealed = locked(folder/(code+str(b)+".json"),item["seals"][b])
        routes = [[contact(kind,k,b,d,history[j][k]) for k in g.OWN] for j,(kind,d) in enumerate(CASES)]
        plans = []
        masks = [[(1<<k)+sum(1<<i for i in r[k]) for k in g.OWN] for r in routes]
        for t,i in enumerate(ids):
            plans.append([int(choice[m[i%4],t]) for m in masks])
        require(encode([ids,routes,plans])==encode(sealed),"online decisions")
        count += len(ids)*len(CASES)
        for j,case in enumerate(routes):
            for k,sources in enumerate(case):
                local = 1<<k
                mask = masks[j][k]
                previous = gains[j][k]
                diff = -len(sources)
                for t,i in enumerate(ids):
                    if i%4!=k:
                        continue
                    hit = int(success[mask,t])
                    incr = hit-int(success[local,t])
                    diff += 100*incr
                    previous[0] += hit
                    previous[1] += int(incr>0)
                    previous[2] += int(incr<0)
                history[j][k].append((sources,diff))
    for j,(kind,d) in enumerate(CASES):
        expected = item["runs"][kind+str(d)]
        totals = dict.fromkeys(["hits","new","lost","cents","received","bytes"],0)
        for k in g.OWN:
            h = history[j][k]
            codes = [sum(1<<i for i in src) for src,_ in h]
            n = sum(len(src) for src,_ in h)
            hits,new,lost = gains[j][k]
            detail = dict(hits=hits,new=new,lost=lost,cents=sum(v for _,v in h),
                          received=n,edges=codes,bytes=SIZE*n)
            require(detail==expected["owners"][k],"individual")
            for key in totals:
                totals[key] += detail[key]
        require(all(expected[key]==v for key,v in totals.items()),"panel")
    return count


def blind(board,who):
    # No exit and no cost. Conditional on a given degree, all external subsets are equally likely.
    row = board["totals"][who]
    adv = [row[e|(1<<who)]-row[1<<who] for e in g.SETS[who]]
    bydegree = []
    for d in range(4):
        vals = [v for e,v in zip(g.SETS[who],adv,strict=True) if e.bit_count()==d]
        bydegree.append(F(sum(vals),len(vals)))
    return adv,bydegree


def rename(edge,order):
    return sum(1<<order[k] for k in g.OWN if (1<<k)&edge)


def proof(panels):
    board = panels["cc_source"]
    k = 3
    changes,means = blind(board,k)
    require(means[0]==0 and max(means[1:])<0)
    v = board["totals"][k]
    desired = (4,0,11,0)
    outcomes = []
    for order in permutations(g.OWN):
        # Reassign old role i to receiver order[i] with data held fixed.
        neighbors = rename(desired[order.index(k)],order)
        delta = v[neighbors|(1<<k)]-v[1<<k]
        outcomes.append(delta)
    require(F(sum(outcomes),24)==sum(means[e.bit_count()] for e in desired)/4)
    # Every ID-independent degree mixture has the same bound against this receiver.
    return dict(panel="cc_source",receiver=k,original=v[1<<k],edges=g.SETS[k],differences=changes,
                means=list(map(str,means)),max_if_connected=str(max(means[1:])),
                fixed_roles=desired,permutations=len(outcomes),sum=sum(outcomes),
                average=str(F(sum(outcomes),len(outcomes))),losing=sum(x<0 for x in outcomes))


def report(gsm,sv,cc,base,folder):
    data = g.raw(gsm,sv,cc,base)
    ref = locked(base/"calc_peer.json",PEER)
    require(encode(CASES)==encode(ref["frames"]) and ref["size"]==SIZE)
    count = sum(verify(b,ref["panels"][k],folder,k) for k,b in data.items())
    out = {}
    for arm in ("ring","all","online"):
        table = [v["runs"][arm+str(d)] for v in ref["panels"].values() for d in g.DROPS]
        r = dict(positive=sum(t["cents"]>0 for t in table),
                 all_safe=sum(min(q["cents"] for q in t["owners"])>=0 for t in table),
                 received=sum(t["received"] for t in table),bytes=sum(t["bytes"] for t in table))
        require(all(ref["metrics"][arm][k]==v for k,v in r.items()))
        out[arm] = r
    return dict(proof=proof(data),counts=out,choices=count,frames=len(CASES)*4*8*len(data),
                receipts=8*len(data),settlement=False,production=False)


if __name__=="__main__":
    print(encode(report(*map(Path,sys.argv[1:]))).decode())
