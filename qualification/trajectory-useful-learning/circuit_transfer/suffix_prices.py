"""Three independent mix axes. Values are counts over the declared finite task bundles."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

PINS = {
    "projection_score.json": "35291f5be49afee3fffd4403305ea0592e2f011003dd7a0153b6ea75d3fc35a4",
    "shared_all_bp_lock.json": "4c7542bc802351a88d4c91d54b3e6ddaebaf72e8663308e4f6291a3672fdc7e1",
    "shared_joint_lock.json": "4c1ab80f5202cce91478f17bbdc75cc03e3407ca65b6db5a2db06a5dd2373ab5",
    "suffix_all_bp.json": "a5a76d8d5738f5d3b54ac8180beb5038beed7ae14db66056ed939a7e1b807608",
    "suffix_joint.json": "22899d0a22d63f9c236b2e942b7b26960a0551903bc0ad7062e6cd428044cbed",
    "suffix_report.json": "bcf9ba1a17293ea0b3c88acf498eaf2f24ec9810abe3988493cda609a700f6ce"
}
ARMS = {"joint":1,"all_bp":4}
MARKS = ["bar","colon"]
KEYS = [d+"_"+n for d,n in product(("airline","retail"),("claude","gpt","mini","o4"))]


def check(ok):
    if not ok:
        raise ValueError("inconsistent public edit evidence")


def read(root,file):
    data = (root/file).read_bytes()
    check(sha256(data).hexdigest()==PINS[file])
    return json.loads(data)


def bits(p):
    def parse(s):
        check(type(s) is str and len(s)==32 and set(s)<={"0","1"})
        return int(s,2)
    old,new = parse(p["changed"]),parse(p["new"])
    check((new & ~old)==0 and p["before"]==0)
    return old,new


def reconcile(d,s,lock,ref,method):
    check(sorted(d)==sorted(lock)==sorted(ref)==KEYS)
    for k in KEYS:
        check(d[k]["colon"]["sha256"]==lock[k][method]["grid"][ARMS[method]]["sha256"])
    for f,g in product(MARKS,repeat=2):
        for suffix,name in [("","original"),("_guard","guard")]:
            a = [d[k][f+suffix] for k in KEYS]
            m = s[name][f]
            check(sum(x["language"]["changed"] for x in a)==m["older"])
            check(sum(x["anchor"] for x in a)==m["anchor"])
            check(sum(x["suffix_guard"] for x in a)==m["matched"])
            for r,k in zip(a,KEYS):
                t = r["test"][g]
                check(t["rows"]==ref[k]["ridge"]["total"] and 0<=t["correct"]<=t["valid"]<=t["rows"])
                check(0<=r["language"]["changed"]<=r["language"]["tokens"]==329)
            for metric in ("correct","valid"):
                check(sum(t["test"][g][metric] for t in a)==m[g][metric])
            for i,metric in enumerate(("changed","new")):
                check(sum(bits(x["probe"][g])[i].bit_count() for x in a)==m[g][metric])
    for f in MARKS:
        for i,metric in enumerate(("changed","new")):
            flips = dict.fromkeys(("00","01","10","11"),0)
            for k in KEYS:
                a,b = (bits(d[k][f+w]["probe"][f])[i] for w in ("","_guard"))
                for j in range(32):
                    flips[str((a>>j)&1)+str((b>>j)&1)] += 1
            check(flips==s["flips"][f+"_"+metric])


def point(row,f,q,r):
    # q is matched action traffic. r is matched probe traffic. They can differ.
    other = MARKS[1-MARKS.index(f)]
    def blend(w,v):
        return w*v(f)+(1-w)*v(other)
    return (blend(q,lambda m:row["test"][m]["correct"]),
            row["language"]["changed"]+blend(r,lambda m:bits(row["probe"][m])[0].bit_count()),
            blend(r,lambda m:bits(row["probe"][m])[1].bit_count()))


def table(d,f,floor):
    check(0<=floor<=1)
    rows = {}
    for k,q,r in product(KEYS,sorted({floor,F(1)}),sorted({floor,F(1)})):
        a,b = [point(d[k][f+w],f,q,r) for w in ("","_guard")]
        rows["|".join((k,str(q),str(r)))] = tuple(y-x for x,y in zip(a,b))
    return rows


def interval(rows,alpha):
    # c-alpha*h-beta*n >= 0. Solve both sides including n=0.
    check(alpha>=0 and bool(rows))
    lo,hi = F(0),None
    lower = upper = None
    for tag,(c,h,n) in sorted(rows.items()):
        b = c-alpha*h
        if n<0 and F(b,n)>lo:
            lower,lo = tag,F(b,n)
        if n>0 and (hi is None or F(b,n)<hi):
            upper,hi = tag,F(b,n)
        if n==0 and b<0:
            return dict(feasible=False,obstruction=tag,gap=b)
    if hi is not None and lo>hi:
        return dict(feasible=False,lower=lower,upper=upper,min=lo,max=hi)
    check(all(c-alpha*h-lo*n>=0 for c,h,n in rows.values()))
    if lo>0:
        c,h,n = rows[lower]
        check(n<0 and c-alpha*h-lo*n==0)
    return dict(feasible=True,min=lo,max=hi,lower=lower,upper=upper)


def minimum_floor(d,f,a,b):
    check(min(a,b)>=0)
    rows = table(d,f,F(0))
    floor = F(0)
    binding = None
    for k in KEYS:
        def value(q,r):
            c,h,n = rows[k+"|"+str(q)+"|"+str(r)]
            return c-a*h-b*n
        full = value(1,1)
        loss = max(F(0),full-value(0,1))+max(F(0),full-value(1,0))
        check(full+value(0,0)==value(1,0)+value(0,1))
        if full<0:
            return dict(feasible=False,obstruction=k,gap=full)
        if loss and 1-full/loss>floor:
            floor = 1-full/loss
            binding = k
    def ok(p):
        return min(c-a*h-b*n for c,h,n in table(d,f,p).values())>=0
    check(ok(floor) and (not floor or not ok(floor*F(9999,10000))))
    return dict(feasible=True,floor=floor,binding=binding)


def certificate(d,f):
    full = table(d,f,F(1))
    total = tuple(map(sum,zip(*full.values())))
    winner = {}
    # Worst gain under one concrete relative price, no market interpretation.
    for floor in (F(1),F(99,100),F(9,10),F(1,2),F(0)):
        rows = table(d,f,floor)
        winner[str(floor)] = {str(a):interval(rows,a) for a in (F(0),F(1,10),F(1))}
    return dict(matched_total=total,matched=full,
                minimum_floor_at_alpha_one={str(b):minimum_floor(d,f,F(1),F(b)) for b in (0,1,2,4,8)},matched_pooled={
                 str(a):interval({"pooled":total},a) for a in (F(0),F(1,10),F(1))},
                groupwise=winner,
                matched_alpha_beta_one={k:c-h-n for k,(c,h,n) in full.items()})


def main(root):
    ref = read(root,"projection_score.json")
    report = read(root,"suffix_report.json")
    out = {}
    ridge = sum(v["ridge"]["correct"] for v in ref.values())
    for method in ARMS:
        d = read(root,"suffix_"+method+".json")
        lock = read(root,"shared_"+method+"_lock.json")
        reconcile(d,report[method],lock,ref,method)
        out[method] = {f:certificate(d,f) for f in MARKS}
    # Only for an ideal typed policy with no incremental routing cost.
    best = max(report[m][g][f][f]["correct"] for m,g,f in product(ARMS,("original","guard"),MARKS))
    out["conditional_typed_reference"] = dict(ridge=ridge,best_matched=best,
                                              guaranteed_count_gap_at_zero_price=ridge-best)
    return out


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1])),default=str,sort_keys=True,indent=2))
