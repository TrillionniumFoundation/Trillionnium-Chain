"""Exact ranked source credit, fixed and causal contact rules for frozen arithmetic traces."""
from fractions import Fraction as F
from itertools import permutations
import json
from pathlib import Path
import sys

from calc_outcome import ARMS, DEC, WORDS, PIN, SIZE, encode, files, locked, numeric, origin, perform, require, slots, target
import re


def terms(question):
    t = ["#" if w[0].isdigit() or w in WORDS else w for w in re.findall(DEC+r"|[a-z]+|%",question.lower())]
    return (set(t)|{a+" "+b for a,b in zip(t,t[1:])})-{"#","# #"}


def masks(owner):
    return [m for m in range(16) if not m & (1<<owner)]


def joined(candidates,mask,owner):
    return next((k for k in candidates if k==owner or mask&(1<<k)),None)


def claim(index,x,program):
    if index is None:
        return None
    z,trace = perform(program,x)
    return [index,index%4,program,len(trace),z]


def utility(proposal,truth):
    return (int(proposal[-1]==truth),proposal[3]) if proposal else (0,0)


def ranked(order,owner,values):
    # Winner utility telescopes into prefix-coverage games. Null bidders have zero credit.
    active = list(order[:order.index(owner)]) if owner in order else list(order)
    result = [[F(0),F(0)] for _ in range(4)]
    after = values.get(owner,(0,0))
    running = [F(0),F(0)]
    for r in range(len(active),0,-1):
        k = active[r-1]
        v = values[k]
        running = [z+F(a-b,r) for z,a,b in zip(running,v,after,strict=True)]
        result[k] = running
        after = v
    return result


def enumerate_credit(game,owner):
    out = [[F(0),F(0)] for _ in range(4)]
    for order in permutations(k for k in range(4) if k!=owner):
        old = 0
        for k in order:
            new = old | (1<<k)
            for j in (0,1):
                out[k][j] += F(game[new][j]-game[old][j],6)
            old = new
    return out


def bind(j,truth,chosen,offers):
    owner = j%4
    order = list(chosen)
    values = {k:utility(z,truth) for k,z in chosen.items()}
    game = {}
    for m in masks(owner):
        k = joined(order,m,owner)
        score,calls = values.get(k,(0,0))
        game[m] = (score,calls,m.bit_count())
    full = max(game)
    for a,m in (("local",0),("shared",full),*(("drop%d"%d,full^(1<<((owner+d)%4))) for d in (1,2,3))):
        require(encode(chosen.get(joined(order,m,owner)))==encode(offers[ARMS.index(a)]),"retrieval")
    credit = ranked(order,owner,values)
    require(credit==enumerate_credit(game,owner),"allocation")
    require(all(sum(x[t] for x in credit)==game[full][t]-game[0][t] for t in range(2)))
    extra = {}
    for m in game:
        winner = joined(order,m,owner)
        # A replayed result can serve all coalitions using the same program. Deduplicate fully.
        winners = {joined(order,h,owner) for h in game if not h & ~m}
        programs = {encode(chosen[k][2]):values[k][1] for k in winners if k is not None}
        if winner is not None:
            del programs[encode(chosen[winner][2])]
        extra[m] = sum(programs.values())
    return game,credit,extra


def recover(root,seals,base):
    data = files(root,locked(base/"calc_sources.json",PIN["calc_sources"]))
    original = locked(base/"calc_stream.json",PIN["calc_stream"])
    history = {}
    batches = []
    for b,r in enumerate(original["rounds"]):
        rows = locked(seals/("batch%d.json"%b),r["seal"])
        require([j for j,_ in rows]==[j for j in range(SIZE) if 8*j//SIZE==b])
        require([sum(k%4==i for k in history) for i in range(4)]==r["before"],"archive")
        groups = [[] for _ in range(4)]
        for j,offers in rows:
            current = data["test"][j+1]
            x = slots(current)
            words = terms(current["question"])
            bids = {}
            for k,(width,vocab,plan) in history.items():
                if len(x)!=width:
                    continue
                common = len(vocab & words)
                if common:
                    key = (-F(common,len(vocab)+len(words)-common),k)
                    if k%4 not in bids or key<bids[k%4]:
                        bids[k%4] = key
            choices = {k%4:claim(k,x,history[k][2]) for _,k in sorted(bids.values())}
            groups[j%4].append(bind(j,str(target(current)),choices,offers))
        batches.append(groups)
        for j,_ in rows:
            try:
                width,plan = origin(data,j)
            except (ValueError,SyntaxError):
                continue
            history[j] = width,terms(data["test"][j+1]["question"]),plan
    require([sum(k%4==i for k in history) for i in range(4)]==[v["ok"] for v in original["accepted"]])
    return batches


def join(rows):
    return list(map(sum,zip(*rows,strict=True)))


def price(row,fee):
    return row[0]*1000-(5*row[1]+row[2] if fee else 0)


def best(observed):
    return max(observed,key=lambda m:(observed[m],-m.bit_count(),-m))


def route(groups,owner,mode,fee):
    actions = masks(owner)
    full = max(actions)
    amount = [0,0,0]
    calls_for_comparison = contacts_for_logging = 0
    history = {m:[0,0] for m in actions}
    selected = []
    if mode=="oracle":
        optimum = best({m:sum(price(game[m],fee) for group in groups for game,_,_ in group) for m in actions})
    for b,items in enumerate(groups):
        if mode in ("closed","open","oracle"):
            m = 0 if mode=="closed" else full if mode=="open" else optimum
        elif mode in ("explore","refresh") and (b==1 or (b==4 and mode=="refresh")):
            m = full
        else:
            require(mode in ("explore","refresh","logged"))
            m = best({h:F(total,n) for h,(total,n) in history.items() if n} or {0:F(0)})
        selected.append(m)
        for game,_,extra in items:
            amount = join([amount,game[m]])
            if b==len(groups)-1 or mode in ("closed","open","oracle"):
                continue
            visible = full if mode=="logged" else m
            # At batch zero the archive is empty for everyone. Only the fee differs.
            if b:
                contacts_for_logging += visible.bit_count()-m.bit_count()
                calls_for_comparison += extra[visible]+game[visible][1]-game[m][1]
            for mask in actions:
                if not mask & ~visible:
                    pair = history[mask]
                    pair[0] += price(game[mask],fee)-price(game[0],fee)
                    pair[1] += 1
    require(calls_for_comparison>=0 and contacts_for_logging>=0)
    return selected,amount,[calls_for_comparison,contacts_for_logging]


def policies(batches,fee):
    out = {}
    for mode in ("open","closed","oracle","logged","explore","refresh"):
        result = [route([batch[i] for batch in batches],i,mode,fee) for i in range(4)]
        arms,counts,costs = zip(*result,strict=True)
        charged = [[v[0],v[1]+z[0],v[2]+z[1]] for v,z in zip(counts,costs,strict=True)]
        out[mode] = dict(paths=arms,counts=join(counts),additional=join(costs),
                         service=price(join(counts),fee),charged=price(join(charged),fee),
                         by_owner=[price(v,fee) for v in charged])
    for row in out.values():
        row["passes"] = (row["counts"][2]+row["additional"][1]<out["open"]["counts"][2] and
                         row["charged"]>=out["open"]["charged"] and row["charged"]>out["closed"]["charged"]
                         and all(a>=b for a,b in zip(row["by_owner"],out["closed"]["by_owner"],strict=True)))
    return out


def report(root,seals,base):
    batches = recover(root,seals,base)
    n = sum(len(g) for batch in batches for g in batch)
    counts = policies(batches,False)
    fees = policies(batches,True)
    matrix = [[join(credit[k] for group in batches for _,credit,_ in group[i]) for k in range(4)] for i in range(4)]
    suppliers = [join(line[k] for line in matrix) for k in range(4)]
    require(join(suppliers)==[22,298])
    require(n==SIZE and counts["open"]["counts"]==[35,4160,3954] and counts["closed"]["counts"]==[13,3862,0])
    def strings(table):
        return [list(map(str,row)) for row in table]
    return dict(requests=n,proposals_verified=5*n,coalitions=n*8,orders=n*6,by_buyer=[strings(row) for row in matrix],
                by_source=strings(suppliers),correct_only=counts,with_cost=fees,settlement=False,production=False)


if __name__=="__main__":
    print(encode(report(*map(Path,sys.argv[1:]))).decode())
