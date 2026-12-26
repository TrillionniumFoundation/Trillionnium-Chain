"""Independent integer and affine witnesses. Reads a pinned training-only packet and JSON."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from math import floor,ceil
from pathlib import Path
from struct import pack,unpack_from
import sys

from growth_audit import pinned, require

Q=1<<24
WIDTH=24
PINS={
    "hard_arm.json": "461d884c5f40ae733c66912780c9bb367f69f16b7dea7fc8799b6d18b18fcb8d",
    "hard_lock.json": "2036ca5ca7bb77aaa92eaea3f8f5e00fd817eee6f0e794ec901732f357e1f02a",
    "hard_native.json": "abfc56f97de91ea69f65f78f3c03111a2c5c4aa047c2af5e4134a55604fa9e75",
    "hard_score.json": "dc7c1b97139d8a8cbbfae1b8e87db902085a042bdfd42c1bd14d54e6c57258f6",
    "integer_score.json": "46cf6109f4c06293875f602064f83d8faf8a60462b39622c4b7dc9e18240e225"
}
FRAME="1bc88ef2ad672c227404b14d5c919b184c90023157d5b06fd25a7eaafbc6ec4c"


def dot(x,y):
    return sum(i*j for i,j in zip(x,y,strict=True))


def frames(raw):
    require(len(raw)==40324 and raw[:4]==b"HED1","header")
    for start in range(4,len(raw),672):
        w=unpack_from("<24i",raw,start)
        anchor=[]
        incoming=[]
        for n in range(192):
            j=start+96+3*n
            bits=int.from_bytes(raw[j:j+3],"little")
            x=tuple((bits>>i)&1 for i in range(23))+(1,)
            positive=(bits>>23)==1
            if n<64:
                require(positive,"old mask")
                anchor.append((x,0))
            else:
                incoming.append((x,(Q if positive else -Q)-dot(w,x)))
        yield w,anchor,incoming


def project(equations,width):
    """Exact orthogonal row reduction. No normal equations or numerical rank choices."""
    targets={}
    for x,t in equations:
        if x in targets and targets[x]!=t:
            return "C",None
        targets[x]=t
    directions=[]
    for x,t in targets.items():
        row=tuple(map(F,x))
        d=F(t)
        for q,b,norm in directions:
            coef=dot(x,q)/norm
            if coef:
                row=tuple(a-coef*v for a,v in zip(row,q,strict=True))
                d-=b*coef
        square=dot(row,row)
        if not square:
            if d:
                return "D",None
        else:
            directions.append((row,d,square))
    u=tuple(sum((q[j]*b/norm for q,b,norm in directions),F()) for j in range(width))
    require(all(dot(x,u)==b for x,b in equations),"projection")
    return len(directions),u


def rival(rows,u,norm):
    """Exclude any integer rival with strictly lower cost, without grouping columns."""
    # If z beats the integer witness, ||z-u||^2 <= norm - 1 - ||u||^2.
    bound=norm-1-dot(u,u)
    if bound<0:
        return False,0,0
    # Only invoked for saved witnesses with less than two ticks squared in excess.
    # Here a coordinate outside its floor/ceil pair would already spend at least 1.
    require(bound<1,"outside supported certificate")
    choices=[]
    for v in u:
        opts=[((v-i)**2,i) for i in sorted({floor(v),ceil(v)}) if (v-i)**2<=bound]
        if not opts:
            return False,1,0
        choices.append(opts)
    tail=[F()]*(len(choices)+1)
    for i in reversed(range(len(choices))):
        tail[i]=tail[i+1]+min(s for s,_ in choices[i])
    z=[]
    nodes=leaves=0
    def walk(i,spent):
        nonlocal nodes,leaves
        nodes+=1
        if spent+tail[i]>bound:
            return False
        if i==len(choices):
            leaves+=1
            return all(dot(x,z)==b for x,b in rows)
        for cost,a in choices[i]:
            z.append(a)
            if walk(i+1,spent+cost):
                return True
            z.pop()
        return False
    found=walk(0,F())
    return found,nodes,leaves


def legal(w,change,rows):
    q=tuple(v+x for v,x in zip(w,change,strict=True))
    hi=q[-1]+sum(max(x,0) for x in q[:-1])
    lo=q[-1]+sum(min(x,0) for x in q[:-1])
    return (all(type(x) is int for x in change) and dot(change,change)<=Q**2 and
            max(hi,-lo,max(map(abs,q)))<=8*Q and all(dot(x,change)==t for x,t in rows))


def verify(rows,w,claim):
    label,u=project(rows,len(w))
    if u is None:
        require(claim is None,"infeasible claim")
        return label,w,w,{}
    norm=dot(u,u)
    if norm>Q**2:
        require(claim is None,"radius claim")
        return "T",w,w,{}
    require(claim is not None and claim["complete"] is True and claim["result"]=="changed","certificate")
    change=tuple(claim["delta"])
    require(len(change)==len(w) and legal(w,change,rows),"integer constraints")
    cost=dot(change,change)
    require(norm==F(claim["continuous"]) and label==claim["rank"] and cost==claim["norm"] and
            cost-norm==F(claim["excess"]) and cost>0,"cost")
    lower=norm+sum(min((floor(v)-v)**2,(ceil(v)-v)**2) for v in u)
    require(lower<=cost,"lattice bound")
    found,nodes,leaves=rival(rows,u,cost)
    require(not found,"smaller integer solution")
    rounded=tuple(round(z+v)-z for z,v in zip(w,u,strict=True))
    active=tuple(v+x for v,x in zip(w,change,strict=True))
    ok=legal(w,rounded,rows)
    if ok:
        require(rounded==change and not claim["different"],"original")
    else:
        require(claim["different"] and any(dot(x,rounded)!=t for x,t in rows),"rounding")
    result="A" if ok else "R"
    return result,active if ok else w,active,dict(norm=cost,extra=cost-norm,nodes=nodes,
                                                   leaves=leaves,continuous=norm,rank=label,lower=lower)

def audit(folder,packet):
    raw=packet.read_bytes()
    require(sha256(raw).hexdigest()==FRAME,"training-only input")
    data={k:json.loads(pinned(folder,k,v)) for k,v in PINS.items()}
    lock,prior,cert=[data[k+".json"] for k in ("hard_lock","hard_score","integer_score")]
    require(lock["packet"]==FRAME and cert["reference"]==PINS["hard_score.json"],"reference")
    receipts=[data[f][0]["worker"]["result"] for f in ("hard_native.json","hard_arm.json")]
    grouped=Counter()
    first=sha256()
    second=sha256()
    codes=[]
    detail={}
    for index,(w,old,new) in enumerate(frames(raw)):
        for a in (0,4,16,64):
            for n in (1,8,32,128):
                i=len(codes)
                ref=cert["claims"].get(str(i))
                code,before,after,proof=verify(old[:a]+new[:n],w,ref)
                if proof:
                    require(ref["tag"]==lock["order"][index] and ref["grid"]==f"{a}_{n}","grid")
                    detail[str(i)]=proof
                codes.append(code)
                first.update(pack("<24q",*before))
                second.update(pack("<24q",*after))
    require(len(codes)==960 and lock["codes"]=="".join(codes),"requests")
    require(set(detail)==set(cert["claims"]) and cert["verified"]==len(detail) and
            cert["different"]==codes.count("R"),"claims")
    for r in receipts:
        require(r["active"]==lock["active"]==first.hexdigest() and r["packet"]==FRAME,"outcome")
        for t,u,w in zip(codes,r["codes"],r["wide"],strict=True):
            require((w==t if t in "CD" else w=="Y") and (t==u or (t,u)==("D","T")),"native")
    require(second.hexdigest()==cert["active"],"integer result")
    improvements={}
    for key,row in cert["results"].items():
        means=prior["comparison"][key]["means"]["exact"]
        for k,v in row["mean"].items():
            require(F(v)-F(means[k])==F(row["change"][k]),"deltas")
        if row["edits"]:
            improvements[key]=[F(row["change"][k]) for k in ("full","old_full")]
    require(not prior["passed"] and not cert["passed"] and
            cert["results"]["16_128"]["wins"]["joint"]==0,"decision")
    for p in detail.values():
        grouped["cost_excludes_all"]+=p["extra"]<1
        grouped["needs_fractional_test"]+=p["extra"]>=1
        grouped["certified_by_ceil"]+=ceil(p["lower"])==p["norm"]
        grouped["branches"]+=p["nodes"]
        grouped["leaves"]+=p["leaves"]
    return dict(inputs=PINS,packet=FRAME,exact=Counter(codes),changed=len(detail),verified=grouped,
                max_surcharge=max(p["extra"] for p in detail.values()),
                minimum_gap_to_cheaper=min(p["lower"]+1-p["norm"] for p in detail.values()),
                explicit_checks={k:r for k,r in detail.items() if r["extra"]>=1},
                observed_quality_delta=improvements,
                strict_both_domains=sum(min(v)>0 for v in improvements.values()),
                training_replayed=False,projection_verified=True,real_user_utility=False,payment=False)


if __name__=="__main__":
    print(json.dumps(audit(*map(Path,sys.argv[1:])),sort_keys=True,indent=2,default=str))
