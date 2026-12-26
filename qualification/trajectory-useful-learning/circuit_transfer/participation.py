"""Receipts-only arithmetic and a conditional single-exit allocation theorem."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
from struct import Struct
import sys


HISTORY = "7b5935222bb7d1ba2c543b18004a7e24d5bafcf4e17f7112ee7b2ada1c391f66"
FUTURE = "e6315dc98bf7160c592be36ed52812642f03918d709ea47b0d0121af4aa8a4ba"
ENTRY = Struct("<IBBH")
N = 15
CASES = 32768
SCALE = 3200


def check(x):
    if not x:
        raise ValueError("inconsistent public credits")


def read(path,pin):
    raw = Path(path).read_bytes()
    check(sha256(raw).hexdigest()==pin)
    return json.loads(raw,parse_float=F)


def panel_price(row,source):
    g = row["mean"]-row["cvar"]/4-(row["calls"]-1)/100
    check(abs(g-row["gain"])<=F(1,10**15))
    scale = SCALE*(330*100 if source=="panel" else 1)
    # For n tasks the reported price times n sits on this lattice:
    # reward tick 1/800, CVaR multiplier 5, charges 1/100, conditional probability ticks 1/33000.
    units = row["gain"]*CASES*scale
    nearest = round(units)
    check(abs(units-nearest)<F(1,1000))
    return F(nearest,scale)


def decode(record,tag):
    users = record["frames"]
    check(len(users)==N)
    pilots,hits = [],[]
    for i,frames in enumerate(users):
        check(len(frames)==1+int(record["advance"]))
        for j,raw in enumerate(frames):
            group,owner,p,k = ENTRY.unpack(bytes.fromhex(raw))
            check((group,owner)==(tag,i) and p<=8)
            if j==0:
                check(k==65535)
                pilots.append(p)
            else:
                check(p==pilots[i] and p<=k<=p+4088)
                hits.append(k)

    def direction(values,remove,capacity,cut):
        n = sum(values)-(values[remove] if remove<N else 0)
        total = (N-int(remove<N))*capacity
        return int(n>=cut)-int(total-n>=cut)

    check(record["advance"]==(direction(pilots,N,8,90)!=0))
    outputs = []
    for j in range(N+1):
        first = direction(pilots,j,8,84 if j<N else 90)
        last = direction(hits,j,4096,50757 if j<N else 54383) if hits else 0
        action = 4*first if first==last else 0
        check(action==record["arms"]["primary" if j==N else "without_"+str(j)])
        outputs.append(action)
    return outputs


def bounds(earned,bonus,replacements):
    n = len(earned)
    check(n>=2 and len(replacements)==n and bonus>=0 and all(x>=0 for x in replacements))
    d = [max(F(),-v) for v in earned]
    # Pay each i at least max(0,earned_i), plus enough to deter any leave-one coalition.
    total = max(bonus,sum(d),max(x+y for x,y in zip(d,replacements)),sum(replacements,F())/(n-1))
    spare = total-sum(d)
    topups = []
    for x,y in zip(d,replacements):
        add = min(spare,total-y-x)
        check(add>=0)
        topups.append(x+add)
        spare -= add
    check(not spare and sum(topups)==total)
    pay = [x+y for x,y in zip(topups,earned)]
    for i,v in enumerate(pay):
        check(v>=max(F(),earned[i]) and
              sum(pay)-v>=sum(earned)-earned[i]+replacements[i])
    return dict(gross=str(total),exclusive=str(total-bonus),support=[str(x) for x in topups],
                possible=total==bonus)


def group(history,future,tag):
    actions = decode(history,tag)
    check(future["choices"]["primary"]==actions[-1])
    check(all(future["choices"]["without_"+str(i)]==actions[i] for i in range(N)))
    q = history["members"]
    check(len(q)==N and all(m["max_total"]>=m["at_zero"] and
          max(0,m["max_total"])==max(0,m["at_zero"]) for m in q))
    check(sum(m["tasks"] for m in q)==history["meter"]["arrivals"])
    check(sum(m["at_zero"] for m in q)==history["scores"]["adaptive"]["at_zero"])
    earned = [F(m["at_zero"],SCALE) for m in q]
    shortfall = sum((max(F(),-v) for v in earned),F())
    report = {}
    for source in ("panel","realized"):
        b = [panel_price(future["distinct"][str(j)][source],source) for j in actions]
        check(len(set(b))==1 and min(b)>=0)
        bonus = b[-1]
        price = bounds(earned,bonus,b[:-1])
        uniform = max(shortfall-bonus,F(0))
        count = -(-shortfall*CASES//bonus) if bonus else None
        report[source] = dict(bonus=str(bonus),shortfall=str(uniform),outside=price,
                        necessary_demand=count,excess=str(sum(earned)+bonus))
    return dict(actions=actions,zero_values=list(map(str,earned)),losses=sum(v<0 for v in earned),
                individual=list(str(F(m["max_total"],SCALE)) for m in q),
                ticks=[m["tick"] for m in q],pool=str(sum(earned)),cover=str(shortfall),max_loss=str(max(F(0),-min(earned))),
                audit=report)


def audit(root):
    history = read(root/"history.json",HISTORY)
    future = read(root/"future.json",FUTURE)
    check(future["history"]==HISTORY and future["cases"]==CASES)
    for x in (history,future):
        check(x["payment"] is False and x["production"] is False)
    cases = {}
    for t,name in enumerate(("normal","inverted","uninformative")):
        cases[name] = group(history[name],future[name],3400+t)
    return dict(sources=[HISTORY,FUTURE],cases=cases,payment=False)


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
