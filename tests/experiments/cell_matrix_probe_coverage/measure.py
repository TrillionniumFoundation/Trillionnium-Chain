"""Reproduce one-hot outputs from finite public tensors and solve column coverage exactly."""
from collections import Counter
from itertools import combinations
from math import comb
from pathlib import Path
from fractions import Fraction
from array import array
from random import Random
import sys

from probe_sets import LEGACY,SETS

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"cell_matrix_weight_profiles"))
from samples import Profile,sha,need,compact

TYPES=("normal32","normal16")
C=1024
ROWS=384


def runs(xs):
    result=[]
    for n in sorted(xs):
        if result and result[-1][-1]==n-1:
            result[-1][-1]=n
        else:
            result.append([n,n])
    return result


def transpose(raw,w):
    # The output of a one-hot query is exactly one column in row order.
    result=[]
    for c in range(C):
        col=bytearray(ROWS*w)
        for i in range(w):
            col[i::w]=raw[c*w+i::C*w]
        result.append(bytes(col))
    return result


def canonical(raw,w):
    bits=array("H" if w==2 else "I")
    bits.frombytes(raw)
    if sys.byteorder=="big":
        bits.byteswap()
    sign=1<<(8*w-1)
    count=bits.count(sign)
    if count:
        for i,x in enumerate(bits):
            if x==sign:
                bits[i]=0
        if sys.byteorder=="big":
            bits.byteswap()
        return bits.tobytes(),count
    return raw,0


def frontier(support):
    candidates=sorted(set(support),key=lambda x:(len(x),sorted(x)))
    keep=[]
    for s in candidates:
        if s and not any(t<=s for t in keep):
            keep.append(s)
    return keep


def successful(sets,k):
    # Inclusion-exclusion on a missed obligation. All k-subsets are equally likely.
    count=0
    for n in range(len(sets)+1):
        for group in combinations(sets,n):
            used=set().union(*group)
            count+=(-1)**n*comb(C-len(used),k)
    return count


def solve(support):
    essential=frontier(support)
    # Keep a shortest, then lexicographically earliest representative per union.
    representatives={0:()}
    for c in range(C):
        hit=sum(1<<i for i,s in enumerate(essential) if c in s)
        for known,cols in list(representatives.items()):
            if (known|hit)==known:
                continue
            best=representatives.get(known|hit)
            trial=cols+(c,)
            if best is None or (len(trial),trial)<(len(best),best):
                representatives[known|hit]=trial
    optimal=representatives[(1<<len(essential))-1]
    k=len(optimal)
    extra=[s for s in essential if s.isdisjoint(LEGACY)]
    extra_choices=[c for c in range(C) if extra and all(c in s for s in extra)]
    need(successful(essential,k)>0 and successful(essential,k-1)==0,"minimum count")
    probs={str(n):round(float(Fraction(successful(essential,n),comb(C,n))),12)
           for n in (1,4,16,17,32,64,128,1024)}
    first95=next(n for n in range(C+1) if 20*successful(essential,n)>=19*comb(C,n))
    return dict(required=[runs(s) for s in essential],optimal=list(optimal),
                optimal_subsets=successful(essential,k),additional_to_legacy=runs(extra_choices),
                uniform_success=probs,first_at_95pct=first95)


def class_counts(seq):
    return {name:len({tuple(cols[c] for c in choices) for cols in seq.values()})
            for name,choices in SETS.items()}


def panels16():
    r=Random(284)
    for _ in range(1024):
        chosen=set()
        while len(chosen)<16:
            chosen.add(int(r.random()*1024))
        yield sorted(chosen)


def profile(kind):
    p=Profile(kind)
    w=p.width
    names={f"G{i}":x for i,x in p.gens.items()}
    names.update({f"V{k}":p.variant(k) for k in range(1,17)})
    raw={n:b"".join(f[88:] for f in x[:3]) for n,x in names.items()}
    negzero=0
    cols={}
    legacy={}
    for name,values in raw.items():
        norm,minus=canonical(values,w)
        negzero+=minus
        col=transpose(values,w)
        legacy[name]=sha(b"".join(col[c] for c in LEGACY))
        cols[name]=col if minus==0 else transpose(norm,w)
    supports={}
    panels={}
    for panel,labels in (("history",list(names)[:6]),("with_siblings",list(names))):
        family=[(a,b,frozenset(c for c in range(C) if cols[a][c]!=cols[b][c]))
                for a,b in combinations(labels,2)]
        for a,b,d in family:
            need(bool(d)==(raw[a]!=raw[b]),"numeric versus byte class")
        equal=[a+"="+b for a,b,s in family if not s]
        cases=[s for a,b,s in family if s]
        support=frontier(cases)
        supports[panel]=support
        identical_metadata=lambda i:(tuple(f[:88] for f in names[i][:3]),*names[i][3:])
        random_success=[len({tuple(cols[i][c] for c in sel) for i in labels})==len(labels)-1
                        for sel in panels16()]
        need(all(ok==all(not mask.isdisjoint(proposal) for mask in support)
                 for ok,proposal in zip(random_success,panels16())),"direct random projections")
        panels[panel]=dict(labels=len(labels),pairs=len(family),equal_weights=equal,
                           empirical_16_of_1024=sum(random_success),
                           metadata_classes=len(set(map(identical_metadata,labels))),
                           releases=len({names[i] for i in labels}),
                           weights=len({raw[i] for i in labels}),
                           supported_column_counts=sorted(Counter(map(len,cases)).items()),
                           projected_classes=class_counts({i:cols[i] for i in labels}),
                           legacy_unresolved=sum(s.isdisjoint(LEGACY) for s in cases),
                           **solve(cases))
    table={}
    for left,right in combinations(list(names)[:6],2):
        changed=[i for i,(a,b) in enumerate(zip(cols[left],cols[right])) if a!=b]
        count=sum(cols[left][k][j:j+w]!=cols[right][k][j:j+w]
                  for k in changed for j in range(0,ROWS*w,w))
        table[f"{left}/{right}"]=[count,runs(changed)]
    first,second=(canonical(blob[88:],w)[0] for blob in (p.old[0],p.new[0]))
    # Every possible start modulo the row, including a span crossing a row boundary.
    windows=[]
    for start in range(C):
        touched={q%C for q in range(start,start+32) if
                 first[q*w:(q+1)*w]!=second[q*w:(q+1)*w]}
        windows.append(touched)
    return dict(panels=panels,pairs=table,negative_zero_occurrences=negzero,
                originals=[sha(b"".join(f)) for f in p.gens.values()],
                legacy=[legacy[f"G{n}"] for n in p.gens],
                reference_outputs={key:[sha(b"".join(cols[f"G{g}"][c] for c in group))
                                        for g in p.gens] for key,group in SETS.items() if key!="legacy"},
                windows=dict(changed=sorted(Counter(map(len,windows)).items()),
                detected={key:sum(not s.isdisjoint(choice) for s in windows) for key,choice in SETS.items()})),supports


def measure():
    result={}
    strict={}
    for kind in TYPES:
        result[kind],strict[kind]=profile(kind)
    result["shared"]={panel:solve([mask for k in TYPES for mask in strict[k][panel]])
                       for panel in strict[TYPES[0]]}
    for panel,card in result["shared"].items():
        req=[s for k in TYPES for s in strict[k][panel]]
        card["empirical_16_of_1024"]=sum(all(not s.isdisjoint(q) for s in req) for q in panels16())
    return result


if __name__=="__main__":
    print(compact(measure()).decode())
