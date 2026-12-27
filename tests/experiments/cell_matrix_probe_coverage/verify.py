"""Independent row-oriented numeric extraction and exact counting by support signatures."""
from collections import Counter
from fractions import Fraction
from itertools import combinations
from math import comb,isfinite
from pathlib import Path
from random import Random
import json
import struct
import sys

from probe_sets import SETS,LEGACY,ONE,EXTENDED

HERE=Path(__file__).resolve().parent
DEVICE=HERE.parent/"cell_matrix_device_switch"
sys.path.insert(0,str(HERE.parent/"cell_matrix_weight_profiles"))
from samples import Profile,need,sha

TYPES=("normal32","normal16")
N=1024


def bits(values):
    return sum(1<<v for v in values)


def expand(intervals):
    return bits({c for a,b in intervals for c in range(a,b+1)})


def draw():
    r=Random(284)
    for _ in range(1024):
        seen=0
        while seen.bit_count()<16:
            seen|=1<<int(1024*r.random())
        yield seen


def exact(req,cap):
    # Binomial counting over the blocks of columns with each membership signature.
    blocks=Counter(sum((1<<j) for j,m in enumerate(req) if m>>i&1) for i in range(N))
    dp={(0,0):1}
    for membership,amount in sorted(blocks.items(),reverse=True):
        choose=[comb(amount,j) for j in range(1,min(cap,amount)+1)]
        nxt=dp.copy()
        for (found,size),total in dp.items():
            for j,n in enumerate(choose[:cap-size],1):
                key=(found|membership,size+j)
                nxt[key]=nxt.get(key,0)+total*n
        dp=nxt
    return [dp.get(((1<<len(req))-1,j),0) for j in range(cap+1)]


def solve(obligations,facts):
    all_masks=set(obligations)
    need(0 not in all_masks,"distinct input weights")
    minimum={m for m in all_masks if not any((n&m)==n for n in all_masks-{m})}
    required=[expand(row) for row in facts["required"]]
    need(set(required)==minimum and len(required)==len(minimum),"minimal supports")
    win=lambda x:all(m&x for m in minimum)
    cols=facts["optimal"]
    need(win(bits(cols)) and len(set(cols))==len(cols),"minimal witness")
    if not win(bits(LEGACY)):
        addons={c for c in range(N) if win(bits(LEGACY)|(1<<c))}
    else:
        addons=set()
    need(bits(addons)==expand(facts["additional_to_legacy"]),"single additional choices")
    need(facts["empirical_16_of_1024"]==sum(map(win,draw())),"seeded 16-draw result")
    counts=exact(required,150)
    n=len(cols)
    need(not any(counts[:n]) and counts[n]==facts["optimal_subsets"],"exact minimum")
    for key,prob in facts["uniform_success"].items():
        k=int(key)
        expected=Fraction(counts[k],comb(N,k)) if k<N else Fraction(1)
        need(round(float(expected),12)==prob,"coverage probability")
    need(facts["first_at_95pct"]==next(k for k,x in enumerate(counts) if 20*x>=19*comb(N,k)),
         "first 95 percent")
    return minimum


def oracle(p,files):
    letter="e" if p.width==2 else "f"
    rows=[r for member in files[:3] for r in struct.iter_unpack("<1024"+letter,member[88:])]
    need(len(rows)==384 and all(all(map(isfinite,row)) for row in rows),"finite tensor")
    packed=struct.Struct("<384"+letter).pack
    return [packed(*col) for col in zip(*rows)]


def profile(kind,facts):
    p=Profile(kind)
    family={f"G{g}":f for g,f in p.gens.items()}
    family.update({f"V{k}":p.variant(k) for k in range(1,17)})
    ids=[sha(b"".join(f)) for f in p.gens.values()]
    need(ids==facts["originals"],"known generation payloads")
    for source in ("handoff","staging"):
        base=json.loads((DEVICE/f"{source}.json").read_bytes())
        need(ids==base["results"][kind]["releases"],"device release references")
    outputs={name:oracle(p,x) for name,x in family.items()}
    probes=[sha(b"".join(outputs[f"G{g}"][c] for c in LEGACY)) for g in p.gens]
    need(probes==facts["legacy"],"historical probe values")
    for key,group in SETS.items():
        if key!="legacy":
            expected=[sha(b"".join(outputs[f"G{g}"][c] for c in group)) for g in p.gens]
            need(expected==facts["reference_outputs"][key],"reference columns in order")
    prior=json.loads((DEVICE/"summary.json").read_bytes())
    old=[row for row in prior["results"] if row["kind"]==kind]
    need(len(old)==6 and all(probes[row["versions"][1]-2]==row["probe"] for row in old),
         "device summary of the legacy panel")
    first=family["G2"]
    later=family["G6"]
    need(first[:4]==later[:4] and first[-1]!=later[-1],"runtime-only change")
    zeros=bytes([0]*(p.width-1)+[128])
    nzero=0
    for row in outputs.values():
        nzero+=sum(1 for col in row for i in range(0,len(col),p.width) if col[i:i+p.width]==zeros)
    need(nzero==facts["negative_zero_occurrences"]==0,"zero signs on these inputs")
    pairsets={}
    for a,b in combinations(family,2):
        x,y=outputs[a],outputs[b]
        changed={c for c in range(N) if x[c]!=y[c]}
        pairsets[a,b]=bits(changed)
        if a[0]==b[0]=="G":
            amount,support=facts["pairs"][a+"/"+b]
            w=p.width
            fo="<"+("e" if w==2 else "f")
            cnt=sum(sum(a0!=b0 for a0,b0 in zip(struct.iter_unpack(fo,x[c]),struct.iter_unpack(fo,y[c])))
                    for c in changed)
            need(cnt==amount and bits(changed)==expand(support),"all column and cell counts")
    obligations={}
    for case,card in facts["panels"].items():
        names=list(family)[:6 if case=="history" else 22]
        pairs=list(combinations(names,2))
        req=[pairsets[k] for k in pairs if pairsets[k]]
        need([(x,y) for x,y in pairs if not pairsets[x,y]]==[("G2","G6")],"classes")
        need(card["equal_weights"]==["G2=G6"],"runtime distinction")
        need(len(set(family[k] for k in names))==len(names)==card["releases"]==card["labels"],
             "complete payload identities")
        metadata={tuple(z[:88] for z in family[k][:3])+family[k][3:] for k in names}
        need(len(metadata)==card["metadata_classes"]==6 and len(pairs)==card["pairs"],"metadata")
        need(card["supported_column_counts"]==[list(x) for x in sorted(Counter(t.bit_count() for t in req).items())],
             "column counts")
        need(card["weights"]==len(names)-1 and
             card["legacy_unresolved"]==sum(not (t&bits(LEGACY)) for t in req),"resolution")
        for key,choice in SETS.items():
            distinct=len({b"".join(outputs[k][j] for j in choice) for k in names})
            need(distinct==card["projected_classes"][key],"direct one-hot results")
        obligations[case]=solve(req,card)
    fmt="<"+("e" if p.width==2 else "f")
    diffs=[a!=b for a,b in zip(struct.iter_unpack(fmt,p.old[0][88:]),struct.iter_unpack(fmt,p.new[0][88:]))]
    windows=[bits({i%N for i in range(start,start+32) if diffs[i]}) for start in range(N)]
    observed={k:sum(bool(t&bits(cols)) for t in windows) for k,cols in SETS.items()}
    counts=[list(x) for x in sorted(Counter(t.bit_count() for t in windows).items())]
    need(observed==facts["windows"]["detected"] and counts==facts["windows"]["changed"],"rolling update")
    return obligations


def main():
    r=json.loads((HERE/"coverage.json").read_bytes())
    data={kind:profile(kind,r[kind]) for kind in TYPES}
    for case,cols in (("history",ONE),("with_siblings",EXTENDED)):
        f=r["shared"][case]
        solve(set.union(*(d[case] for d in data.values())),f)
        need(list(cols)==f["optimal"],"joint panel")
        print(case,f["optimal"],"exact minimizers",f["optimal_subsets"],"random 16",f["uniform_success"]["16"])
    for d in range(1,33):
        columns={c for c in range(1024) if c%32<33-d}
        need(len(columns)==32*(33-d),"width")
        for start in range(1024):
            need(sum((start+i)%1024 in columns for i in range(32))==33-d,"contiguous bound")
    print("PASS two precisions, 462 pairs, 2,048 public windows and 32 conditional bounds")


if __name__=="__main__":
    main()
