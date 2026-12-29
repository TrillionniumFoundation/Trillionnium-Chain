"""Exact audit of the public dispatch witnesses, rebuilt from the buyer side."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BITS = (1,2,4,8)
ALL = range(16)
PANELS = range(7)


def need(condition):
    if not condition:
        raise ValueError("inconsistent credit certificate")


def get(name,pin=None):
    raw = (ROOT/name).read_bytes()
    if pin is not None:
        need(sha256(raw).hexdigest()==pin)
    return json.loads(raw)


def subtotal(row,s):
    return sum(v for b,v in zip(BITS,row,strict=True) if s&b)


def bounds(e):
    need(type(e) is int and e in (0,1))
    gross = get("sunk_offer.json","6a0ca997d6ddf40f2107d0c9f82791d71c47b7705225dd3cccf8f5170061d881")["gross"]
    old = get("available_offer.json","f986099e70da814cd80cb8e420f2a77bf1750ceed34df7175ea1ebb973935ede")
    need(list(gross)==old["order"] and len(gross)==7)
    rule, = [v for v in old["records"] if v["denominator"]==1 and
             v["mode"]=="useful" and v["cost"]==e]
    pay = {(d,k):tuple(x) for d,k,x in rule["pay"]}
    original = [[pay[d,k] for k in gross] for d in ALL]
    worth = [[[0]*16 for k in PANELS] for d in ALL]
    menus = [{} for _ in ALL]
    # Join choices from four buyers. No external seller can appear twice.
    for g in product(*([m for m in range(1,15) if m&b] for b in BITS)):
        links = [(i,b) for i,m in enumerate(g) for b in BITS if b&m and b!=BITS[i]]
        sellers = {b for i,b in links}
        if len(sellers)<len(links):
            continue
        required = sum(sellers)
        team = required|sum({BITS[i] for i,b in links})
        values = tuple(sum(v[str(m)] for v,m in zip(table,g,strict=True))-(1+e)*len(links)
                       for table in gross.values())
        for d in ALL:
            if required&~d:
                continue
            for k,value in enumerate(values):
                for s in ALL:
                    if not team&~s:
                        worth[d][k][s] = max(worth[d][k][s],value)
            floors = tuple(tuple(max(original[d][j][i] for j in PANELS if values[j]==z)
                                 for i in range(4)) for z in values)
            menus[d][g] = (values,floors,max(sum(x)-y for x,y in zip(floors,values,strict=True)))
    need(len(menus[15])==240 and sum(map(len,menus))==605)
    for d,k in product(ALL,PANELS):
        need(sum(original[d][k])==worth[d][k][15])
    return menus,worth,original


def validate(data,witness,rate,flexible=False):
    menus,w,original = data
    need(type(witness["reserve"]) is int and len(witness["graphs"])==16)
    if flexible:
        need(len(witness["pay"])==16 and all(len(z)==7 for z in witness["pay"]))
    net = []
    final = []
    reserves = []
    extra = []
    padding = []
    colliding = 0
    disagreements = 0
    for d,graph in enumerate(witness["graphs"]):
        need(isinstance(graph,list) and len(graph)==4 and all(type(x) is int for x in graph) and tuple(graph) in menus[d])
        values,floors,_ = menus[d][tuple(graph)]
        known = {}
        for k,v in enumerate(values):
            x = tuple(witness["pay"][d][k]) if flexible else floors[k]
            need(len(x)==4 and all(type(a) is int for a in x))
            need(x==known.setdefault(v,x))
            need(all(a>=b for a,b in zip(x,floors[k],strict=True)))
            net.append(v)
            reserves.append(sum(x)-v)
            extra.append(sum(x)-sum(original[d][k]))
            padding.append(sum(x)-sum(floors[k]))
            colliding += int(values.count(v)>1)
            disagreements += int(any(u==v and original[d][j]!=original[d][k] for j,u in enumerate(values)))
        final.append([[subtotal(known[v],s) for s in ALL] for v in values])
    worst = []
    rights = 0
    for d,k in product(ALL,PANELS):
        for s in range(1,16):
            need(final[d][k][s]>=w[d][k][s])
            rights += 1
            for lost in range(1,16):
                if lost&s&d!=lost:
                    continue
                removed = d^lost
                delta = w[d][k][15]-w[removed][k][15]
                need(delta>=0)
                threshold = max(rate*delta,int(rate>0 and delta>0))
                gain = final[removed][k][s]-final[d][k][s]
                worst.append((gain+threshold,d,k,s,lost,gain))
    need(max(reserves)==witness["reserve"] and len(worst)==2583)
    return dict(net_sum=sum(net),net_signs=[sum(z<0 for z in net),net.count(0),sum(z>0 for z in net)],
                booked=sum(net)+sum(reserves),original=sum(net)+sum(reserves)-sum(extra),
                peak=max(reserves),promises=4*len(extra),max_over_original=max(extra),
                total_over_original=sum(extra),max_over_floors=max(padding),
                total_over_floors=sum(padding),observations_with_collisions=colliding,
                observations_with_distinct_credits=disagreements,coalitions=rights,
                withdrawal_tests=len(worst),violations=sum(row[0]>0 for row in worst),
                largest_shortfall=str(max(row[0] for row in worst)),max_gain=max(v[-1] for v in worst))


def disprove(data,B,rate):
    # Each removal excludes a graph lacking even one compatible neighbor.
    menus,w,_ = data
    live = [{g for g,(_,_,r) in row.items() if r<=B} for row in menus]
    sizes = [list(map(len,live))]
    sums = [{g:tuple(tuple(subtotal(x,s) for s in ALL) for x in floors)
             for g,(_,floors,_) in menu.items() if g in live[d]} for d,menu in enumerate(menus)]
    constraints = {(d,d^b):[(k,s,rate.numerator*(w[d][k][15]-w[d^b][k][15]))
                   for s in range(1,16) if s&b for k in PANELS] for d in ALL for b in BITS if b&d}
    def compatible(d,q,g,h):
        before = sums[d][g]
        after = sums[q][h]
        return all(rate.denominator*(before[k][s]-after[k][s])>=limit for k,s,limit in constraints[d,q])
    while all(live):
        old = [set(v) for v in live]
        for d in ALL:
            for b in BITS:
                if d&b:
                    q = d^b
                    valid = [(g,h) for g in old[d] for h in old[q] if compatible(d,q,g,h)]
                    live[d].intersection_update(g for g,h in valid)
                    live[q].intersection_update(h for g,h in valid)
        need(live!=old)
        sizes.append(list(map(len,live)))
    return sizes


def check(e,receipt,top):
    need(type(top["cost"]) is int and type(receipt["cost"]) is int and receipt["cost"]==top["cost"]==e)
    need(receipt["order"]==list(get("sunk_offer.json")["gross"]))
    data = bounds(e)
    menus,_,_ = data
    rate = F(1,2) if e else F(3,5)
    lower = [min(item[2] for item in menu.values()) for menu in menus]
    need(lower==receipt["lower"] and len(receipt["order"])==7)
    need(top["reserve"]==max(lower))
    binding = [g for g,(_,_,r) in menus[15].items() if r<=max(lower)]
    need(binding==[(11,3,4,8)] and lower[-1]==max(lower))
    results = dict(cost=e,lower=lower,binding_net=menus[15][binding[0]][0])
    plain = dict(graphs=receipt["unconstrained"],reserve=max(lower))
    results["unconstrained"] = validate(data,plain,F())
    for label,target in (("weak",F()),("full",rate)):
        item = receipt[label]
        need(item["feasible"] is True and item["rate"]==str(target))
        outcome = validate(data,item,target)
        need(outcome["violations"]==0)
        outcome["exclusion_at_one_less"] = disprove(data,item["reserve"]-1,target)
        results[label] = outcome
    results["extra"] = validate(data,top,rate,True)
    need(results["extra"]["violations"]==0)
    return results


def main():
    floors = get("payout_floor.json")
    need(len(floors)==2)
    return [check(e,floors[e],get(f"payout_topup_{e}.json")) for e in range(2)]


if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True,separators=(",",":")))
