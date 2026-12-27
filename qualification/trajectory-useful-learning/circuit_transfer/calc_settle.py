"""Independently rebuild the public boards and solve simultaneous price constraints."""
from fractions import Fraction as F
from hashlib import sha1,sha256
from itertools import product
import json
from math import sqrt
from pathlib import Path
import re
import sys
import zlib
import numpy as np

from calc_outcome import locked,require,encode,DEC

PIN = "22eb43be2e21963dcf6537eb96b2d0c47cb4955779582f49ff99b5e10175c243"
OWNERS = range(4)


def features(body,q):
    out = np.zeros(257)
    out[256] = 1
    for mark,text in (("b",body),("q",q)):
        seq = re.findall(DEC+r"|[a-z]+|%",text.lower())
        seq = ["#" if item[0].isdigit() else item for item in seq]
        names = set(seq)
        for k in range(1,len(seq)):
            names.add(seq[k-1]+" "+seq[k])
        if mark=="b":
            names.add("width%d"%seq.count("#"))
        for name in sorted(names):
            key = zlib.crc32((mark+" "+name).encode("ascii"))
            out[key & 255] += (1 if key<2**31 else -1)/sqrt(len(names))
    return out


def payoff(row):
    v = [F(t.replace(",","")) for t in re.findall(DEC,row["Body"])]
    if len(v)<2:
        return [0]*4
    a,b = sorted(v[:2])
    goal = F(row["Answer"])
    return [int(b-a==goal),int(b+a==goal),int(b*a==goal),int(a!=0 and b==a*goal)]


def arrangement(name,rows):
    ids = list(range(len(rows)))
    if name=="source":
        return ids
    if name=="reverse":
        return ids[::-1]
    require(name=="shuffled")
    return sorted(ids,key=lambda k:sha256(rows[k]["Body"].encode()).hexdigest())


def replay(ids,x,y):
    n,d = x.shape
    require(n==1000 and d==257 and sorted(ids)==list(range(n)))
    by_mask = {}
    for mask in range(16):
        prior = []
        earned,cost = [0]*4,[0]*4
        for offset in range(0,n,125):
            now = ids[offset:offset+125]
            if prior:
                # Refit directly from retained rows, no received moment packets.
                u = x[prior]
                w = np.linalg.solve(np.eye(d)+u.T@u,u.T@y[prior])
                scores = np.round(x[now]@w,12)
                choices = np.argmax(scores,axis=1)
            else:
                choices = np.zeros(len(now),dtype=int)
            for j,k in zip(now,choices,strict=True):
                earned[j%4] += int(y[j,k])
                if offset<875 and (mask>>(j%4))&1:
                    prior.append(j)
                    cost[j%4] += 3
        by_mask[mask] = [earned,cost]
    baseline = by_mask[0][0]
    require(sum(baseline)==232 and sum(by_mask[15][1])==2625)
    return by_mask


def exposure(table,mask,drop):
    states = [mask]
    if drop:
        states.extend(mask^(1<<i) for i in OWNERS if mask&(1<<i))
    cases = []
    for v in table.values():
        for a in states:
            gain,cost = v[a]
            cases.append([(gain[i]-v[0][0][i],cost[i]) for i in OWNERS])
    return cases


def compress(lines):
    floor = {}
    for v,n in lines:
        require(n>=0)
        floor[n] = min(v,floor.get(n,v))
    return [(v,n) for n,v in sorted(floor.items())]


def threshold(lines):
    if any(v<0 for v,n in lines):
        return None
    finite = [F(v,n) for v,n in lines if n]
    return str(min(finite)) if finite else "inf"


def add(points):
    return (sum(z[0] for z in points),sum(z[1] for z in points))


def transfers(minima):
    # Return integer transfers in units used for the minima. Positive means receipt.
    if sum(minima)<0:
        return None
    result = [max(0,-v) for v in minima]
    need = sum(result)
    for i,surplus in enumerate(minima):
        paid = min(max(0,surplus),need)
        need -= paid
        result[i] -= paid
    require(sum(result)==0 and min(a+b for a,b in zip(minima,result,strict=True))>=0)
    return result


def certificate(cases):
    separate = [compress(r[i] for r in cases) for i in OWNERS]
    coherent = compress(add(r) for r in cases)
    # Independent choice of a worst state for each owner. Minima are added after choosing.
    robust = compress(add(points) for points in product(*separate))
    limits = [threshold(coherent),threshold([z for v in separate for z in v]),threshold(robust)]
    result = {}
    for rate in (0,1):
        worst = [min(200*g-rate*n for g,n in options) for options in separate]
        total = min(200*g-rate*n for g,n in coherent)
        require(sum(worst)==min(200*g-rate*n for g,n in robust)<=total)
        money = transfers(worst)
        if money is not None:
            require(all(200*g-rate*n+money[i]>=0 for row in cases for i,(g,n) in enumerate(row)))
        result[str(rate)] = [total,worst,sum(worst),money]
    return dict(limit=limits,units200=result)


def certify(x,y,rows,ref,mode):
    table = {}
    for name,panel in ref["panels"].items():
        parts = replay(arrangement(name,rows),x,y)
        table[name] = parts
        truth = panel["results"]
        require(parts[15][0]==truth[mode]["receiver"] and parts[0][0]==truth["base"]["receiver"],"full")
        if mode=="joint":
            require([parts[1<<i][0][i] for i in OWNERS]==truth["local"]["receiver"],"local")
            for i in OWNERS:
                row = parts[15^(1<<i)][0].copy()
                row[i] = parts[15][0][i]
                require(row==truth["drop%d"%i]["receiver"],"external-only exit")
    certs = {name:{str(mask):certificate(exposure(table,mask,drop)) for mask in range(16)}
             for name,drop in (("fixed",False),("withdraw",True))}
    return dict(raw={k:[rows[i] for i in range(16)] for k,rows in table.items()},certificates=certs)


def report(path,base):
    raw = path.read_bytes()
    require(sha1(b"blob %d\0"%len(raw)+raw).hexdigest()=="aad093525105c6331581d7082250b9c22578271e")
    rows = json.loads(raw,parse_float=str)
    ref = locked(base/"calc_actions.json",PIN)
    labels = np.asarray([payoff(v) for v in rows],dtype=np.float64)
    require(labels.max(axis=1).sum()==445)
    data = {}
    for mode in ("joint","body"):
        x = np.stack([features(v["Body"],v["Question"] if mode=="joint" else "") for v in rows])
        data[mode] = certify(x,labels,rows,ref,mode)
    return data|dict(predictions=96000,real_transfer=False,settlement=False)


if __name__=="__main__":
    print(encode(report(*map(Path,sys.argv[1:]))).decode())
