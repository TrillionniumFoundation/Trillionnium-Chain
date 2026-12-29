"""Price late withdrawal with complete availability at the repair epoch. Offline only."""
from functools import cache
import json

from payout_floor import PINS, pinned
from sunk_market import BITS, STATES, networks, need, rights, suppliers

CAPS=range(5)
ORDER=networks()


@cache
def links(g):
    return frozenset((b,i) for i,m in enumerate(g) for b in BITS if m&b and b!=BITS[i])


def surplus(data,g,e):
    values=[row[str(m)]-(1+e)*(m.bit_count()-1) for row,m in zip(data,g,strict=True)]
    if any(v<=0 and m!=b for v,m,b in zip(values,g,BITS,strict=True)):
        return None
    return sum(values)


def repair(g,h,value,goal):
    """Increment beyond the cost of settling h from scratch."""
    old=links(g)
    new=links(h)
    left=len(old-new)
    need(goal>=value)
    return goal-value+left,len(new-old)


def panel(data,e):
    worth=rights(data,e)
    value={g:z for g in ORDER if (z:=surplus(data,g,e)) is not None}
    menu=[{g:v for g,v in value.items() if not suppliers(g)&~d} for d in STATES]
    goals=[m[15] for m in worth]
    need([max(m.values()) for m in menu]==goals)
    return goals,menu


def options(d,goals,menu):
    out={}
    for g,score in menu[d].items():
        if score!=goals[d]:
            continue
        rec={}
        for a in STATES:
            if a&~d:
                continue
            costs=[(*repair(g,h,v,goals[a]),h) for h,v in menu[a].items() if a!=d or h==g]
            rec[a]=[min(t for t in costs if t[1]<=r) for r in CAPS]
            need(all((suppliers(g)&~a).bit_count()<=t[0] for t in rec[a]))
        out[g]=rec
    return out


def run_one(p,e):
    goals,menu=panel(p,e)
    offers=[]
    for d in STATES:
        choices=options(d,goals,menu)
        online=[g for g in ORDER if g in choices]
        need(online)
        blocks=[]
        for f in CAPS:
            row=[]
            for r in CAPS:
                rank=[]
                for g in online:
                    paths=[(x[r][0],a,x[r][2]) for a,x in choices[g].items() if (d^a).bit_count()<=f]
                    worst=max(paths)
                    rank.append((worst[0],g,worst[1],worst[2]))
                loss,g,a,h=min(rank)
                row.append((loss,ORDER.index(g),a,ORDER.index(h)))
            blocks.append(row)
        offers.append(blocks)
    return offers


def run():
    data=pinned("sunk_offer.json")["gross"]
    need(list(data)==pinned("available_offer.json")["order"])
    results=[]
    for e in (0,1):
        cases=[run_one(p,e) for p in data.values()]
        grid=[]
        start=[]
        certificate=[]
        for f in CAPS:
            row=[]
            obstruction=[]
            for r in CAPS:
                loss,t,d,g,a,h=max((v,t,d,g,a,h) for t,stage in enumerate(cases)
                                    for d,cell in enumerate(stage) for v,g,a,h in [cell[f][r]])
                row.append(loss)
                obstruction.append([t,d,g,a,h])
            grid.append(row)
            start.append(next(i for i,v in enumerate(row) if v==row[-1]))
            certificate.append(obstruction)
        results.append(dict(e=e,peak=grid,repairs_to_match=start,witness=certificate))
    return dict(version=1,inputs=PINS,tasks=list(data),settlement=False,independent_owners=False,
                initial_graphs="positive optimum",edge_order="lexicographic masks",results=results)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
