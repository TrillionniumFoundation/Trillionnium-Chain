"""Exact, offline frozen-eligibility flow for the four-device public benchmark.

No transfer, identity inference, or chain operation. A state is a counterfactual
active set. An offer mask stays fixed for the lifetime of each input.
"""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
import json
from pathlib import Path

from exit_check import BASE,need,number,verify as audit_floors

HERE = Path(__file__).resolve().parent
MASKS = range(1,16)
POS = tuple((s,i) for s in MASKS for i in BASE if i&s)
INDEX = {p:j for j,p in enumerate(POS)}
BAD = "t_seen/15"
RELEASE = tuple(F(int(s==9)) for s,i in POS)
ZERO = tuple(F(0) for _ in POS)


def add(a,b,scale=1):
    return tuple(x+scale*y for x,y in zip(a,b,strict=True))


def margin(w):
    return w[13]-w[12],w[11]-w[3]


def capacity(w):
    return F(sum(margin(w))-w[9],2)


@dataclass(frozen=True)
class Game:
    worth: tuple
    floor: tuple

    def plus(self,other,count):
        return Game(add(self.worth,other.worth,count),add(self.floor,other.floor,count))


def sources():
    prior = json.loads((HERE/"exit_floor.json").read_bytes())
    need(audit_floors(prior)==35)
    prices = json.loads((HERE/"local_price.json").read_bytes())["prices"]
    last = json.loads((HERE/"arrival_fourth.json").read_bytes())["fixed"]
    games = {}
    for name,row in prior["panels"].items():
        if name=="dev":
            v = prices["development"]
        else:
            panel,kind = name.split("_")
            v = (last if panel=="fourth" else prices["tests"][panel])[kind]
        d = number(row["conditional_floor"])
        for a in MASKS:
            w = tuple(F(v["worth"][a&s]) for s in range(16))
            f = tuple(d if a&i and (s&a).bit_count()>=3 else F(0) for s,i in POS)
            games[f"{name}/{a}"] = Game(w,f)
    need(len(games)==105 and capacity(games[BAD].worth)==-1 and games[BAD].floor==ZERO)
    need({k for k,g in games.items() if capacity(g.worth)<0}=={BAD})
    # Feasible continuations that lift just one of the two marginal caps.
    for name,caps in (("t_seen/5",(1,0)),("dev/10",(0,5))):
        w = games[name].worth
        need(w[9]==0 and margin(w)==caps)
    return games


def allocation(game,pay,loss):
    need(len(pay)==32 and loss==max(0,-capacity(game.worth)))
    for (s,i),amount,lower in zip(POS,pay,game.floor,strict=True):
        need(amount>=lower>=0)
        for j in BASE:
            if not s&j:
                need(amount<=pay[INDEX[s|j,i]]+loss)
    for s in MASKS:
        for t in MASKS:
            if s&t==t:
                value = sum(pay[INDEX[s,i]] for i in BASE if i&t)
                need(value==game.worth[t] if s==t else value>=game.worth[t])


def prefix(game,paid):
    r = max(0,-capacity(game.worth))
    for (s,i),amount in zip(POS,paid,strict=True):
        for j in BASE:
            if not s&j:
                need(amount<=paid[INDEX[s|j,i]])
    # Closure covers every coalition with the sharpest one-join loss.
    allocation(game,add(paid,RELEASE,r),r)
    return r


def decode(rows):
    out = {}
    for key,row in rows.items():
        need(type(row) is list and len(row)==32)
        out[key] = tuple(map(number,row))
    return out


def verified(doc):
    games = sources()
    need(set(doc)=={"single","paired"})
    singles,pairs = decode(doc["single"]),decode(doc["paired"])
    need(games.keys()==singles.keys())
    need(set(pairs)=={k for k,g in games.items() if capacity(g.worth)>0} and len(pairs)==48)
    for k,g in games.items():
        prefix(g,singles[k])
        a = int(k.split("/")[1])
        need(all(a&i or x==0 for (_,i),x in zip(POS,singles[k],strict=True)))
        if k in pairs:
            c = capacity(g.worth)
            joined = g.plus(games[BAD],c)
            need(prefix(joined,pairs[k])==0)
            for (_,i),total,alone,bad in zip(POS,pairs[k],singles[k],singles[BAD],strict=True):
                need(total>=alone and total>=c*bad)
                need(a&i or total==c*bad)
    return games,singles,pairs


class Flow:
    """Bounded number of unmatched quantities and a table of paid lower bounds."""
    def __init__(self,doc):
        self.games,self.single,self.pair = verified(doc)
        self.pending = Counter()
        self.game = Game((F(0),)*16,ZERO)
        self.paid = ZERO
        self.closed = False

    def push(self,source,eligible,amount=1):
        need(not self.closed and type(source) is str and type(eligible) is int and eligible in MASKS)
        need(type(amount) in (int,F) and amount>0)
        key = f"{source}/{eligible}"
        need(key in self.games)
        g = self.game.plus(self.games[key],amount)
        pending = self.pending.copy()
        # Start with the new task alone. Each replacement turns two standalone
        # slices into one pair. Old paired slices are never changed.
        increment = add(ZERO,self.single[key],amount)
        if key in self.pair or key==BAD:
            pending[key] += amount
            for k in sorted(self.pair):
                if not pending[BAD]:
                    break
                if not pending[k]:
                    continue
                c = capacity(self.games[k].worth)
                n = min(pending[k],pending[BAD]/c)
                pending[k] -= n
                pending[BAD] -= c*n
                separate = add(self.single[k],self.single[BAD],c)
                increment = add(increment,add(self.pair[k],separate,-1),n)
        paid = add(self.paid,increment)
        need(min(increment)>=0 and prefix(g,paid)==pending[BAD])
        need(all(eligible&i or inc==0 for (_,i),inc in zip(POS,increment,strict=True)))
        self.pending,self.paid,self.game = +pending,paid,g
        return increment

    def close(self):
        need(not self.closed)
        increment = add(ZERO,RELEASE,self.pending[BAD])
        final = add(self.paid,increment)
        allocation(self.game,final,self.pending[BAD])
        self.paid,self.closed = final,True
        return increment


def load():
    return json.loads((HERE/"locked_flow.json").read_bytes())


if __name__=="__main__":
    games,single,paired = verified(load())
    print(len(games),"games,",len(paired),"joint certificates")
