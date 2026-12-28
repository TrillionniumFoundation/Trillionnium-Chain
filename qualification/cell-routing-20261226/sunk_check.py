"""Enumerate buyer choices independently and verify all lower and upper witnesses."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from exit_check import BASE,need,number
from locked_flow import sources

HERE=Path(__file__).resolve().parent
GROSS="0634494ec459174353d139b09a06657d715b5bd0771bdc7d64fcbb0db905d66f"


def catalog():
    choices=[[m for m in range(1,15) if m&b] for b in BASE]
    graphs={}
    for masks in product(*choices):
        pairs=tuple((i,j) for i,b in enumerate(BASE) for j in BASE
                    if b!=j and masks[i]&j)
        if len({j for _,j in pairs})==len(pairs):
            graphs[masks]=pairs
    need(len(graphs)==240)
    return graphs


def check_panel(table,g,d,e):
    links=catalog_cached[g]
    selected=list(BASE)
    costs=len(links)
    for buyer,seller in links:
        if d&seller:
            selected[buyer]+=seller
            costs+=e
    return sum(t[str(m)] for t,m in zip(table,selected,strict=True))-costs


catalog_cached=catalog()


def internal(table,e):
    # A coalition chooses any plan using only its members with sell-side
    # capacity still present. All buyers keep their own node.
    out=[[0]*16 for _ in range(16)]
    for g,links in catalog_cached.items():
        value=check_panel(table,g,15,e)
        if value<=0:
            continue
        for s in range(1,16):
            if all(s&BASE[i] and s&j for i,j in links):
                for d in range(16):
                    if all(d&j for _,j in links):
                        out[d][s]=max(value,out[d][s])
    return out


def key(g,d,signal,k,v):
    c=sum(j for _,j in catalog_cached[g])
    # Canonicalize undetected idle suppliers to available. Their outside
    # rights are largest there and all 16 actual states are checked.
    return (d|(15^c),dict(mask=None,total=v,panel=k)[signal])


def graph(raw):
    need(type(raw) is list and all(type(t) is int for t in raw) and tuple(raw) in catalog_cached)
    return tuple(raw)


def witness(tags,mode,goal,g,e,signal,data,w,limit):
    # Each row is 'terms <= RHS'. Prove a bound by exact cancellation.
    coefficients=Counter()
    rhs=F(0)
    need(mode in ("reserve","bonus"))
    for k,d,kind,*items in tags:
        weight=number(items.pop())
        need(weight>0 and type(d) is int and d in range(16) and k in data)
        need(all(type(x) is int and 1<=x<16 for x in items))
        def add(state,mask,factor):
            value=check_panel(data[k],g,state,e)
            z=key(g,state,signal,k,value)
            for bit in BASE:
                if mask&bit:
                    coefficients[z,bit]+=factor*weight
        if kind=="cap":
            need(not items)
            add(d,15,1)
            coefficients["reserve"]-=weight
            rhs+=weight*check_panel(data[k],g,d,e)
        elif kind=="right":
            (s,)=items
            add(d,s,-1)
            rhs-=weight*w[k][d][s]
        else:
            s,l=items
            need(kind=="deliver" and l&s&d&sum(j for _,j in catalog_cached[g])==l)
            add(d^l,s,1)
            add(d,s,-1)
            coefficients["bonus"]+=weight*l.bit_count()
    r,b=coefficients.pop("reserve",0),coefficients.pop("bonus",0)
    need(all(z==0 for z in coefficients.values()))
    if mode=="reserve":
        need(r<0 and r*goal+b==rhs)
    else:
        need(b>0 and r*limit+b*goal==rhs)


def validate(row,data,w):
    e,signal=row["effort"],row["signal"]
    g=graph(row["network"])
    r,q=map(number,(row["reserve"],row["bonus"]))
    need(q>=1)
    pay={}
    for d,t,amounts in row["allocation"]:
        need(type(d) is int and type(t) in (str,int,type(None)))
        need((d,t) not in pay and len(amounts)==4)
        pay[d,t]=list(map(number,amounts))
    def table(h,k,d):
        v=check_panel(data[k],h,d,e)
        return key(h,d,signal,k,v),v
    def sum_for(k,d,m):
        z,_=table(g,k,d)
        return sum(x for x,b in zip(pay[z],BASE,strict=True) if b&m)
    need(pay.keys()=={table(g,k,d)[0] for k in data for d in range(16)})
    supply=sum(j for _,j in catalog_cached[g])
    checks=0
    needed=[]
    for k in data:
        for d in range(16):
            needed.append(sum_for(k,d,15)-check_panel(data[k],g,d,e))
            for s in range(1,16):
                earned=sum_for(k,d,s)
                need(earned>=w[k][d][s])
                for loss in range(1,16):
                    if loss&d&s&supply==loss:
                        need(earned>=sum_for(k,d^loss,s)+q*loss.bit_count())
                        checks+=1
    need(max(needed)==r)
    witness(row["ceiling"],"bonus",q,g,e,signal,data,w,r)
    exceptional={graph(rec["network"]):rec for rec in row["exceptions"]}
    need(len(exceptional)==len(row["exceptions"]))
    for h in catalog_cached:
        # Identical signals imply the same sum of payouts. Independently
        # select the largest outside alternative and the smallest budget.
        options={}
        ceilings={}
        for k in data:
            for d in range(16):
                z,v=table(h,k,d)
                options[z]=max(w[k][d][15],options.get(z,0))
                ceilings[z]=min(v,ceilings.get(z,v))
        bound=max(options[z]-v for z,v in ceilings.items())
        if bound<r:
            need(h in exceptional)
            rec=exceptional.pop(h)
            stronger=number(rec["bound"])
            need(stronger>=r)
            witness(rec["combination"],"reserve",stronger,h,e,signal,data,w,r)
    need(not exceptional)
    return checks


def verify(doc):
    data=doc["gross"]
    need(sha256(json.dumps(data,sort_keys=True,separators=(",",":")).encode()).hexdigest()==GROSS)
    rows=doc["results"]
    need(len(rows)==6 and all(type(v["effort"]) is int for v in rows) and
         {(v["effort"],v["signal"]) for v in rows}==set(product((0,1),("panel","total","mask"))))
    old=sources()
    results=[]
    for effort in (0,1):
        w={k:internal(panel,effort) for k,panel in data.items()}
        if effort==0:
            for k,game in w.items():
                need(list(old[k+"/15"].worth)==game[15])
        for row in rows:
            if row["effort"]==effort:
                results.append(validate(row,data,w))
    return results


if __name__=="__main__":
    print(verify(json.loads((HERE/"sunk_offer.json").read_bytes())))
