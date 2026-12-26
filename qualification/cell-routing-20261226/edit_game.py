"""Price a fixed native edit versus ex ante whole-dialogue mixtures. No state or reward."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

from replay import check

HEPTA = "ddd32d4c41e879def1b7126258b66c7265c5dc9c"
PINS = {"edit_counts":"51f86e2d7f69d7354219e463ad806313cde43fc30fdb04170599c3967c9cc44c",
        "edit_results":"6f747c53756606be0fe141e81ec63665bf8bb5e40004f672ceb449338e22fa63",
        "neuron_runs":"9dc0e3f0402320acd93615f8244a3cc558061b9f9a0253116e14e3c43597140a"}
COLUMNS = ["false_call","miss","imperfect_dialogues"]
METHODS = ["edit","ridge","words","always","never"]


def read(root,name):
    with (root/(name+".json")).open("rb") as f:
        raw = f.read(65537)
    check(len(raw)<=65536 and sha256(raw).hexdigest()==PINS[name],"evidence")
    return json.loads(raw,parse_float=F)


def dot(a,b):
    return sum(u*v for u,v in zip(a,b,strict=True))


def totals(data):
    return [[sum(t) for t in zip(*method,strict=True)] for method in zip(*data,strict=True)]


def validate(doc,scores,runs):
    check(doc["columns"]==COLUMNS and doc["methods"]==METHODS and
          (doc["positions"],doc["dialogs"],doc["held_dialogs"])==(230,78,46),"schema")
    check(len(runs["probe"])==2 and runs["second_profile_replay_identical"] is True and
          all(r["sha256"]==doc["receipt"]==scores["receipt"] and
              r["source"]==scores["sources"]["mentor_probe.rs"] for r in runs["probe"]),"probe")
    primary = scores["panels"]["256_32"]
    check(primary["reasons"]=={"accepted":128} and primary["flips"]==[0,0] and
          scores["cases"]==768 and scores["positions_per_case"]==230,"aggregate")
    raw = doc["counts"]
    check(len(raw)==128,"orders")
    for row in raw:
        check(len(row)==5 and all(len(v)==3 and all(type(x) is int and x>=0 for x in v)
                                  for v in row),"integers")
        neg,pos = row[3][0],row[4][1]
        check(0<neg<=66 and 0<pos<=164 and 46<=neg+pos<=198 and row[3][1]==row[4][0]==0,"population")
        for fp,fn,bad in row:
            check(fp<=neg and fn<=pos and bad<=min(46,fp+fn)
                  and (bad==0)==(fp+fn==0) and fp+fn<=pos+neg-46+bad,"dialogue errors")
    observed = totals(raw)
    for k,m in enumerate(METHODS[:-1]):
        metrics = primary["scores"][m]
        check(observed[k]==[128*metrics["false_call"]["mean"],128*metrics["miss"]["mean"],
                            128*(46-metrics["perfect"]["mean"])],"count mismatch")
        ba = [1-(F(row[k][0],row[3][0])+F(row[k][1],row[4][1]))/2 for row in raw]
        check(abs(sum(ba)/128-metrics["balanced"]["mean"])<F(1,10**12),"balanced mismatch")
    return raw


def solve(a,b):
    n = len(a)
    m = [[F(v) for v in r]+[F(t)] for r,t in zip(a,b,strict=True)]
    for i in range(n):
        p = next((k for k in range(i,n) if m[k][i]),None)
        if p is None:
            return None
        m[i],m[p] = m[p],m[i]
        s = m[i][i]
        m[i] = [v/s for v in m[i]]
        for k in range(n):
            if k!=i and m[k][i]:
                s = m[k][i]
                m[k] = [x-s*y for x,y in zip(m[k],m[i],strict=True)]
    return [row[-1] for row in m]


def equilibrium(matrix):
    # Rows are comparators. Columns are (loss component, omitted orders).
    n,m = len(matrix),len(matrix[0])
    for size in range(1,min(m,n)+1):
        for rows in combinations(range(n),size):
            for cols in combinations(range(m),size):
                sub = [[matrix[i][j] for j in cols] for i in rows]
                def indifference(a):
                    return solve([list(r)+[-1] for r in a]+[[1]*size+[0]],[0]*size+[1])
                primal = indifference(zip(*sub))
                if primal is None or min(primal[:-1])<0:
                    continue
                p = [F(0)]*n
                for i,v in zip(rows,primal[:-1],strict=True):
                    p[i] = v
                value = primal[-1]
                if any(dot(p,c)<value for c in zip(*matrix)):
                    continue
                dual = indifference(sub)
                if dual is None or min(dual[:-1])<0 or dual[-1]!=value:
                    continue
                d = [F(0)]*m
                for j,v in zip(cols,dual[:-1],strict=True):
                    d[j] = v
                if all(dot(r,d)<=value for r in matrix):
                    return p,value,d
    raise ValueError("no certificate")


def differences(raw):
    return [[[a-b for a,b in zip(row[0],col,strict=True)] for col in row[1:]] for row in raw]


def loss_vector(delta,axis,dropped):
    ignore = set(dropped)
    return [sum(r[i][axis] for k,r in enumerate(delta) if k not in ignore)
            for i in range(len(delta[0]))]


def worst(delta,p,budget,axis):
    gains = [dot(p,[d[axis] for d in row]) for row in delta]
    ranked = sorted(range(len(delta)),key=lambda i:(-gains[i],i))
    remove = tuple(sorted(i for i in ranked[:budget] if gains[i]>0))
    return dot(p,loss_vector(delta,axis,remove)),remove


def verify(delta,budget,p,value,support):
    check(len(p)==len(delta[0]) and min(p)>=0 and sum(p)==1,"primal")
    check(min(worst(delta,p,budget,j)[0] for j in range(3))==value,"lower bound")
    check(len(support)>0 and sum(weight for _,_,weight in support)==1,"dual")
    highs = [F(0)]*len(p)
    for j,deleted,weight in support:
        check(weight>0 and 0<=j<3 and len(set(deleted))==len(deleted)<=budget and
              all(type(i) is int and 0<=i<len(delta) for i in deleted),"cut")
        for i,v in enumerate(loss_vector(delta,j,deleted)):
            highs[i] += v*weight
    check(max(highs)==value,"upper bound")
    return highs


def robust(delta,budget):
    check(type(budget) is int and 0<=budget<=len(delta),"budget")
    cuts = [(j,()) for j in range(3)]
    while True:
        matrix = list(zip(*(loss_vector(delta,j,t) for j,t in cuts),strict=True))
        p,v,d = equilibrium(matrix)
        new = [(j,rm) for j in range(3) for w,rm in [worst(delta,p,budget,j)] if w<v]
        if not new:
            break
        check(not set(new)&set(cuts),"repeated violated constraint")
        cuts.extend(new)
    support = [(j,t,a) for (j,t),a in zip(cuts,d,strict=True) if a]
    highs = verify(delta,budget,p,v,support)
    return dict(mix=list(map(str,p)),margin=str(v),columns=len(cuts),
                dual=[dict(axis=j,omitted=t,weight=str(w)) for j,t,w in support],
                upper=list(map(str,highs)))


def simple(delta):
    ratio = [14,0,0,1]
    stats = []
    for j in range(3):
        g = [dot(ratio,[d[j] for d in row]) for row in delta]
        hi = sorted((v for v in g if v>0),reverse=True)
        left = sum(g)
        removed = 0
        while left>0 and removed<len(hi):
            left -= hi[removed]
            removed += 1
        stats.append(dict(total=sum(g),positive=sum(x>0 for x in g),
                          negative=sum(x<0 for x in g),min_remove=removed,
                          margin_before=left+hi[removed-1] if removed else None,margin_after=left))
    return dict(weights=ratio,denominator=sum(ratio),components=stats,
                strict_orders=sum(all(dot(ratio,c)>0 for c in zip(*r)) for r in delta))


def main(root):
    raw = validate(*(read(root,n) for n in PINS))
    delta = differences(raw)
    cases = []
    for k in range(len(raw)+1):
        cert = robust(delta,k)
        cases.append(cert)
        if F(cert["margin"])<=0:
            break
    out = dict(commit=HEPTA,files=PINS,methods=METHODS,axes=COLUMNS,loss=totals(raw),
               simple=simple(delta),robust_by_omissions=cases,orders=len(raw))
    print(json.dumps(out,sort_keys=True,indent=2))


if __name__=="__main__":
    main(Path(sys.argv[1]))
