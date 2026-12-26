"""Sharp attainable lower and upper batch values over all quota permutations."""
from collections import Counter
from fractions import Fraction as F
from itertools import accumulate
import json
import sys
from quota_dual import cases,need
from quota_batch import blocks


def improve(d,key,value,code):
    old = d.get(key)
    if old is None or value<old[0]:
        d[key] = value,code


def costs(q,rows,full,part,ceiling,mult=None):
    # At fixed quantile 'mult', minimize the negative of a linearized upper objective.
    # Otherwise choose a minimum sum with at most full tail members and one fraction.
    need(len(q) in (2,3) and sum(q)==len(rows),"split")
    x,y,z = q if len(q)==3 else (q[0],0,q[1])
    d = {(0,0,0,0):(0,0)}
    for n,row in enumerate(rows):
        cur = {}
        for (i,j,k,p),(base,seq) in d.items():
            for s,r in enumerate(row):
                label = 2 if s==1 and len(q)==2 else s
                if (i,j,n-i-j)[label]>=(x,y,z)[label]:
                    continue
                a,b,code = i+(s==0),j+(s==1 and len(q)==3),3*seq+s
                if mult is not None:
                    val = base-4*r-20*min(0,r-mult)
                    improve(cur,(a,b,0,0),val,code)
                    continue
                regular = base+4*r
                improve(cur,(a,b,k,p),regular,code)
                if r<=ceiling:
                    if k<full:
                        improve(cur,(a,b,k+1,p),regular+20*r,code)
                    if part and not p:
                        improve(cur,(a,b,k,1),regular+part*r,code)
        d = cur
    need(d and all((i,j)==(x,y) for i,j,k,p in d),"quota DP")
    return {(k,p):v for (i,j,k,p),v in d.items()}


def decode(z,q):
    seq = []
    for _ in range(sum(q)):
        z,s = divmod(z,3)
        seq.append(s)
    need(z==0 and Counter(seq)==Counter(dict(enumerate(q))),"assignment")
    return "".join(map(str,reversed(seq)))


def minimum(base,splits,f):
    full,part = divmod(f,20)
    need(base==sorted(base),"sorted")
    bound = base[(f-1)//20] if len(base)*20>=f else 199
    dp = {(0,0):(0,[])}
    for q,rows in splits:
        table = costs(q,rows,full,part,bound)
        cur = {}
        for (a,b),(v,seq) in dp.items():
            for (k,h),(w,t) in table.items():
                if k+a<=full and h+b<=bool(part):
                    improve(cur,(k+a,h+b),v+w,seq+[t])
        dp = cur
    prefix = list(accumulate(base,initial=0))
    options = []
    for (k,h),(v,seq) in dp.items():
        rest = full-k
        fraction = part*(1-h)
        if rest+bool(fraction)<=len(base):
            z = 4*prefix[-1]+20*prefix[rest]
            if fraction:
                z += fraction*base[rest]
            options.append((z+v,seq))
    return min(options)


def maximum(base,splits,f):
    allrows = [row for q,rows in splits for row in rows]
    rank = (f-1)//20
    lo = sorted(base+[min(row) for row in allrows])[rank]
    hi = sorted(base+[max(row) for row in allrows])[rank]
    support = sorted(set(base).union(v for row in allrows for v in row))
    options = []
    for v in support:
        if not lo<=v<=hi:
            continue
        seq = []
        obj = v*f+sum(4*r+20*min(0,r-v) for r in base)
        for q,rows in splits:
            w,c = costs(q,rows,0,0,0,v)[0,0]
            seq.append(c)
            obj -= w
        options.append((obj,seq))
    return max(options)


def reconstruct(base,splits,codes):
    rewards = list(base)
    witness = []
    for (q,rows),c in zip(splits,codes,strict=True):
        label = decode(c,q)
        rewards.extend(row[int(j)] for j,row in zip(label,rows,strict=True))
        witness.append(label)
    rewards.sort()
    k,p = divmod(len(rewards),20)
    v = 4*sum(rewards)+20*sum(rewards[:k])+p*rewards[k]
    return v,witness


def extremes(base,splits,retries):
    f = len(base)+sum(sum(q) for q,_ in splits)
    result = {}
    for name,fn in (("low",minimum),("high",maximum)):
        val,seq = fn(base,splits,f)
        actual,witness = reconstruct(base,splits,seq)
        need(actual==val,"unattainable")
        result[name] = dict(J=F(val-8*(f+retries),800*f),split_slots=witness)
    return result


def run(*args):
    obj = {}
    for key,_,view,plans,_,grade in cases(*args):
        obj[key] = {}
        for name,plan in plans.items():
            w,win,base,split = blocks(view,plan)
            obj[key][name] = extremes(base,split,grade["scores"][name]["retries"])
    return obj


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),default=str,sort_keys=True,indent=2))
