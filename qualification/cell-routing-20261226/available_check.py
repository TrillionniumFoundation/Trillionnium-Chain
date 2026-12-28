"""Verify integer witnesses by exhaustive coalition deviations, without any solver."""
from fractions import Fraction as F
from pathlib import Path
import json

from sunk_check import catalog_cached,check_panel,graph,internal,need,verify as verify_sunk

ROOT=Path(__file__).resolve().parent
ALL=range(16)


def original():
    previous=json.loads((ROOT/"sunk_offer.json").read_bytes())
    verify_sunk(previous)
    return previous["gross"]


def bounds(data,w,e):
    totals={k:[s[15] for s in t] for k,t in w.items()}
    # With everybody available, the 7 sets of welfare-optimal plans are disjoint.
    # Any one chosen plan has at least one large regret, even if paid with
    # knowledge of all scores after the fact.
    gain={g:{k:check_panel(p,g,15,e) for k,p in data.items()} for g in catalog_cached}
    best={k:{g for g,v in gain.items() if v[k]==t[15]} for k,t in totals.items()}
    need(all(best.values()) and all(not best[k]&best[j] for j in best for k in best if k!=j))
    late=min(max(totals[k][15]-v[k] for k in data) for v in gain.values())
    masked=max(t[15] for t in totals.values())-max(min(v.values()) for v in gain.values())
    standby=max(t[b]+(b^d).bit_count()-t[d] for t in totals.values()
                for d in ALL for b in ALL if d&b==b)
    need((late,masked,standby)==(30,46,1+e))
    # In each triple every person occurs exactly twice. The two fixed
    # claims therefore give an upper bound on the variable third one.
    dev=w["dev"]
    if e==0:
        d,m,n,previous,claim=12,6,11,0,13
        need((dev[d][m],dev[d][n],dev[d][15],dev[8][15])==(3,5,6,5))
    else:
        d,m,n,previous,claim=13,7,10,1,5
        need((dev[d][m],dev[d][n],dev[d][15],dev[1][15],dev[1][5])==(10,4,12,8,8))
    need(all(sum(bool(bit&s) for s in (13,m,n))==2 for bit in [1,2,4,8]))
    need((previous&d)==previous and (d^previous)&13==d^previous and claim&13==claim)
    allowed=2*dev[d][15]-dev[d][m]-dev[d][n]-dev[previous][claim]
    rate=F(allowed,dev[d][15]-dev[previous][15])
    need(rate==(F(1,2) if e else F(2,3)))
    if e==0:
        # The last increment must bring at least one point when promises are
        # in whole units. The 5-point first increment can then bring at most 3.
        need(dev[8][15]<dev[d][15] and F(allowed-1,dev[8][15])==F(3,5))
    return dict(known=standby,total=late,mask=masked)


def integer(x):
    return type(x) is int and x>=0


def verify_record(row,data,w):
    e=row["cost"]
    signal=row["signal"]
    unit=row["denominator"]
    reserve=row["reserve"]
    useful=row["mode"]=="useful"
    alpha=F(row["rate"])
    need(len(row["plans"])==16)
    net=[]
    for d,plan in enumerate(row["plans"]):
        need(len(plan)==(7 if signal=="known" else 1))
        graphs=list(map(graph,plan))
        for g in graphs:
            need(all(b&d for _,b in catalog_cached[g]))
        net.append(graphs)
    paid={}
    for d,t,v in row["pay"]:
        need(integer(d) and d<16 and (d,t) not in paid)
        need((signal=="known" and type(t) is str and t in data) or
             (signal=="mask" and t is None) or (signal=="total" and type(t) is int))
        need(type(v) is list and len(v)==4 and all(map(integer,v)))
        paid[d,t]=[sum(x for b,x in zip((1,2,4,8),v,strict=True) if s&b) for s in ALL]
    seen=set()
    checked=0
    pressure=[]
    for j,(k,p) in enumerate(data.items()):
        table=[]
        for d,plan in enumerate(net):
            y=check_panel(p,plan[j if len(plan)>1 else 0],d,e)
            key=d,{"known":k,"total":y,"mask":None}[signal]
            need(key in paid)
            seen.add(key)
            x=paid[key]
            need(all(x[s]>=w[k][d][s]*unit for s in ALL))
            pressure.append(x[15]-unit*y)
            if useful:
                need(y==w[k][d][15] and x[15]==y*unit)
            table.append(x)
        for d in ALL:
            for left in ALL:
                if d==left or left&d!=left:
                    continue
                loss=d^left
                value=w[k][d][15]-w[k][left][15]
                need(value>=0)
                bound=loss.bit_count() if not useful else max(alpha*value,
                                                            row["minimum"] if value else 0)
                for s in range(1,16):
                    if loss&s==loss:
                        need(table[d][s]-table[left][s]>=unit*bound)
                        checked+=1
    need(max(pressure)==reserve*unit and seen==set(paid))
    return checked


def verify(doc,data):
    need(doc["order"]==list(data) and len(data)==7)
    rights={e:{k:internal(t,e) for k,t in data.items()} for e in (0,1)}
    target=set()
    for e,w in rights.items():
        for signal,reserve in bounds(data,w,e).items():
            target.add((e,signal,"standby",1,"0",0,reserve))
        target.add((e,"known","useful",1,"1/2" if e else "3/5",1,0))
    target.add((0,"known","useful",3,"2/3",0,0))
    results=[]
    fields=("cost","signal","mode","denominator","rate","minimum","reserve")
    for row in doc["records"]:
        pick=tuple(row[name] for name in fields)
        need(all(integer(pick[i]) for i in (0,3,5,6)) and pick in target)
        target.remove(pick)
        results.append(verify_record(row,data,rights[pick[0]]))
    need(not target)
    return results


if __name__=="__main__":
    print(verify(json.loads((ROOT/"available_offer.json").read_bytes()),original()))
