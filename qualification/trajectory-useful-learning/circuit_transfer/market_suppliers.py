"""Directed permission masks, endogenous feedback and per-recipient marginal utility."""
from collections import Counter
from fractions import Fraction as Q
from hashlib import sha256
from itertools import permutations
from pathlib import Path
import json
import sys

from market_data import HERE,PLAN,TOPICS,blob,require
from market_replay import NODES,at_price,replay,review

CHECK="b1081ae442eac16cff320e2e9ad6e6879a37b5f7e7667aafa052060a1964bb5e"
RULES=("all","rotate","choose","residual")
STATES=range(16)


def units(triplet):
    ok,calls,pulls=triplet
    require(all(type(x) is int for x in triplet) and 0<=ok<=1584<=calls<=3168 and
            pulls in (0,32,64,96),"service counters")
    return 640*ok-128*calls-65*(pulls//32)


def analysis(table):
    require(len(table)==16 and all(len(t)==4 for t in table),"power set")
    value=[[units(v) for v in row] for row in table]
    total=[sum(v) for v in value]
    delta=[x-total[0] for x in total]
    average=[[0]*4 for _ in NODES]
    paths=Counter()
    for order in permutations(NODES):
        state=0
        negative=0
        for p in order:
            successor=state+(1<<p)
            for i in NODES:
                average[p][i]+=value[successor][i]-value[state][i]
            negative+=delta[successor]<delta[state]
            state=successor
        paths[negative]+=1
    require(sum(paths.values())==24,"orders")
    rows=[]
    drops=[]
    for p in NODES:
        without=15-(1<<p)
        last=delta[15]-delta[without]
        own_last=value[15][p]-value[without][p]
        added=[(s,delta[s+(1<<p)]-delta[s]) for s in STATES if not s&(1<<p)]
        require(len(added)==8,"edges")
        # Count how many permutations have exactly this predecessor set.
        weights=(6,2,2,6)
        phi=sum(average[p])
        require(phi==sum(d*weights[s.bit_count()] for s,d in added),"permutation weights")
        harmful=[(d,p,s) for s,d in added if d<0]
        drops.extend(harmful)
        rows.append(dict(mean=Q(phi,24*640),last=Q(last,640),
                         others_mean=Q(phi-average[p][p],24*640),others_last=Q(last-own_last,640),
                         by_receiver=[Q(k,24*640) for k in average[p]],decreases=len(harmful),
                         reversal=phi>0>last))
    for j in NODES:
        require(sum(r["by_receiver"][j] for r in rows)==Q(value[15][j]-value[0][j],640),"local efficiency")
    require(sum(r["mean"] for r in rows)==Q(delta[15],640),"efficiency")
    best=max(STATES,key=lambda s:delta[s])
    return dict(steps=32,bad=len(drops),worst=min(drops,default=None),
                orders={str(i):paths[i] for i in range(5)},rows=rows,
                gains_640=delta,best=[s for s in STATES if delta[s]==delta[best]],
                all=Q(delta[15],640),opportunity=Q(delta[best]-delta[15],640))


def execute(sets):
    numbers=Counter()
    results={}
    for tag in TOPICS:
        records={}
        for rule in RULES:
            raw=[]
            wires=sha256()
            for mask in STATES:
                rebuilt,_=replay(sets[tag],rule,int(tag[-1]),mask)
                row=[]
                for p in rebuilt["parts"]:
                    row.append([p["ok"],p["calls"],p["pulls"]])
                    require(units(row[-1])==640*at_price(p),"valuation")
                    wires.update(bytes.fromhex(p["seal"]))
                    wires.update(bytes.fromhex(p["wire"]))
                raw.append(row)
                numbers.update({k:rebuilt["total"][k] for k in ("calls","n","bytes","pulls")})
            summary=analysis(raw)
            numbers.update(dict(edges=32,harmful=summary["bad"],
                                favorable=sum(r["mean"]>0 for r in summary["rows"]),
                                opposite=sum(r["reversal"] for r in summary["rows"]),
                                last_negative=sum(r["last"]<0 for r in summary["rows"]),
                                outer_loss=sum(r["others_last"]<0 for r in summary["rows"]),
                                all_best=int(15 in summary["best"]),strict_gain=int(summary["all"]>0)))
            records[rule]=dict(table=raw,digest=wires.hexdigest(),summary=summary)
        require(all(v["table"][0]==records["all"]["table"][0] for v in records.values()),"baseline")
        for p in NODES:
            require(all(v["table"][1<<p]==records["all"]["table"][1<<p] for v in records.values()),
                    "only one possible source")
        results[tag]=records
    passed=numbers["harmful"]==numbers["opposite"]==0
    return dict(counts=dict(numbers),results=results,passed=passed,anchor=CHECK,plan=PLAN)


def main(folder,source):
    check,sets=review(folder,source)
    require(sha256(blob(check)).hexdigest()==CHECK and (HERE/"market_check.json").read_bytes()==blob(check),
            "prior certification")
    return execute(sets)


if __name__=="__main__":
    print(json.dumps(main(*map(Path,sys.argv[1:])),default=str,sort_keys=True,separators=(",",":")))
