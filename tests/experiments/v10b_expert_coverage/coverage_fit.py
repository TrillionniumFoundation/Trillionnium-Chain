"""Fit support specialists, rank pairs and choose a router using two fitting partitions only."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import combinations,permutations
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent/"v10b_routed_training"
PIN = {
    HERE/"DESIGN.md":"f1771ab961f7ee4b7c0833134a16575e200d9f5e122974149286260af43ac0ea",
    PREVIOUS/"source_rows.py":"04e06bcfd677d608a5c6c9ce3f635651e766fffc1653eaf80c4f0c23a1cac1d5",
    PREVIOUS/"fit.py":"5ccb82e930e2cf13b3339a5628ec9f061b2d915c46d66162098b907f46ef33c2",
}
for pathname,h in PIN.items():
    if sha256(pathname.read_bytes()).hexdigest()!=h:
        raise ValueError(pathname.name)
sys.path.insert(0,str(PREVIOUS))
from fit import fold_ids,np,ratio
from source_rows import Corpus,NAMES,check,compact,digest,default_repo

PAIRS = list(combinations(range(1,8),2))


def masses(rows):
    n = Counter(r["file"] for r in rows)
    return [Fraction(1,len(n)*n[r["file"]]) for r in rows]


def accuracy(rows,pred):
    return sum((v for r,k,v in zip(rows,pred,masses(rows),strict=True) if r["label"]==k),Fraction())


def errors(rows,pred):
    return {j for j,(r,label) in enumerate(zip(rows,pred,strict=True)) if r["label"]!=label}


def coverage(rows,pred):
    misses = errors(rows,pred[0])
    weights = masses(rows)

    def files(idx):
        return {rows[i]["file"] for i in idx}

    total = len(files(misses))
    fixed = [misses-errors(rows,p) for p in pred]
    details = []
    for j,k in PAIRS:
        both = fixed[j]|fixed[k]
        covered = len(files(both))
        mass = sum((weights[i] for i in both),Fraction())
        prop = Fraction(covered,total) if total else Fraction(1)
        details.append([covered,len(both),ratio(mass),ratio(prop)])
    return dict(errors=len(misses),error_files=total,
                all_recoverable_files=len(files(set.union(*fixed))),pairs=details)


def ranking(a,b):
    def objective(index):
        mass1,cover1 = (Fraction(*v) for v in a["pairs"][index][2:])
        mass2,cover2 = (Fraction(*v) for v in b["pairs"][index][2:])
        return min(cover1,cover2),cover1+cover2,min(mass1,mass2),mass1+mass2
    return max(range(len(PAIRS)),key=objective)


def compare(rows,actual,base):
    changes = Counter()
    for row,p,q in zip(rows,actual,base,strict=True):
        changes[row["file"]] += int(row["label"]==p)-int(row["label"]==q)
    return sum(x>0 for x in changes.values()),sum(x<0 for x in changes.values())


def fit_trial(src,name):
    import evaluation_bundle as e
    from evaluation import CONTROL_ORDER
    from experiments.model_loop import train,quantize
    parent = src.parent(name)
    data = src.rows(name,"train")
    calib = src.rows(name,"calibration")
    base = np.array(parent["base"],dtype=np.int64)
    x = np.array([r["x"] for r in data],dtype=np.int64)
    labels = np.array([r["label"] for r in data],dtype=np.int64)
    xc = np.array([r["x"] for r in calib],dtype=np.int64)
    for rows in (data,calib):
        e.partition_manifest(rows)
    check(all(not ({r[k] for r in data}&{r[k] for r in calib})
              for k in ("file","id","source_content_sha256")),"fit separation")
    calls = []

    def step(tag,features,target,initial,weights=None,n=120):
        calls.append([tag,len(target),n])
        w = quantize(train(features,target,n,initial=initial,weight=weights))
        check(np.max(abs(w))<=32767,"export")
        return w

    def pool(xx,yy,rows,tag,start):
        sizes = Counter(r["file"] for r in rows)
        counts = Counter(yy)
        nfiles = Counter({r["file"]:r["label"] for r in rows}.values())
        same_file = np.array([counts[r["label"]]/(nfiles[r["label"]]*sizes[r["file"]]) for r in rows])
        anchor = step(tag+"/0",xx,yy,start,np.where(yy==1,1.,8.))
        missed = (xx@anchor.T).argmax(1)!=yy
        residual = np.where(missed,8.,1.)
        weights = [None]+[np.where(yy==k,4.,1.) for k in range(3)]+[same_file,residual,residual*same_file]
        return [anchor]+[step(tag+"/"+str(i),xx,yy,start,w) for i,w in enumerate(weights,1)]

    bank = pool(x,labels,data,"all",base/1024)
    folds = fold_ids(data)
    held = np.full((8,len(labels)),-1,dtype=np.int64)
    for i in range(5):
        test = folds==i
        observed = [row for row,used in zip(data,~test) if used]
        check({r["file"] for r in observed}.isdisjoint(r["file"] for row,r in zip(test,data) if row)
              and set(labels[~test])=={0,1,2},"held file isolation")
        local = pool(x[~test],labels[~test],observed,"fold"+str(i),None)
        for k,matrix in enumerate(local):
            held[k,test] = (x[test]@matrix.T).argmax(1)
    check(np.min(held)>=0,"every held row")
    static = [(xc@matrix.T).argmax(1).tolist() for matrix in bank]
    head = coverage(data,held.tolist())
    val = coverage(calib,static)
    winner = ranking(head,val)
    group = (0,)+PAIRS[winner]
    selected = held[list(group)]
    desired = (selected==labels).argmax(0)
    target_mass = np.bincount(desired,minlength=3)
    natural = target_mass[desired].astype(np.float64)
    boost = np.where(desired==0,1.,4.)
    sizes = Counter(row["file"] for row in data)
    grouped = natural/np.array([sizes[r["file"]] for r in data])
    coefficients = [None,natural,natural*boost,grouped,grouped*boost]
    routes = [step("route/"+str(i),x,desired,None,c) for i,c in enumerate(coefficients)]
    order = [None]*5

    def outputs(matrix):
        choices = (xc@matrix.T).argmax(1).tolist()
        p = [static[group[j]][i] for i,j in enumerate(choices)]
        return choices,p,accuracy(calib,p)

    for i in group:
        for sign in (1,-1):
            candidates = [(perm,(sign*bank[i])[list(perm)]) for perm in permutations(range(3))]
            perm,matrix = max(candidates,key=lambda item:outputs(item[1])[2])
            routes.append(matrix)
            order.append([i,sign,list(perm)])
    records = []
    for j,matrix in enumerate(routes):
        ids,p,value = outputs(matrix)
        w,l = compare(calib,p,static[0])
        records.append(dict(router=j,source=order[j],accuracy=ratio(value),wins=w,losses=l,
                           use=[ids.count(k) for k in range(3)]))
    best = max(records,key=lambda item:(Fraction(*item["accuracy"]),item["wins"],-item["losses"]))
    deltas = [bank[i]-base for i in group]
    check(max(np.max(abs(x)) for x in deltas)<=32767,"exact base decomposition")
    model = dict(parent,deltas=[d.tolist() for d in deltas],router=routes[best["router"]].tolist())
    controls = e.control_models(parent,model,calib,bank[1].tolist())
    original = {k:e.macro_accuracy(calib,e.predict_rows(controls[k],calib)) for k in CONTROL_ORDER}
    single = [accuracy(calib,p) for p in static]
    gate = max(CONTROL_ORDER,key=original.get)
    calibration = e.predict_rows(model,calib)
    check(calibration==outputs(routes[best["router"]])[1],"exact route")
    value = e.macro_accuracy(calib,calibration)
    check(value==Fraction(*best["accuracy"]),"calibration parity")
    major = step("same_budget",x,labels,base/1024,None,n=5400)
    long = dict(parent,base=major.tolist())
    longer = e.macro_accuracy(calib,e.predict_rows(long,calib))
    proposal = value>max(max(original.values()),max(single),longer) and sum(n>0 for n in best["use"])>=2
    check(len(calls)==54 and sum(m*t for _,m,t in calls[:-1])==5400*len(data),"fixed fit budget")
    report = dict(name=name,parent=e.artifact_id(parent),n=len(data),files=len(sizes),calibration=len(calib),
                  held=head,held_predictions=digest(compact(held.tolist())),folds=np.bincount(folds).tolist(),
                  validation=val,group=list(group),target_counts=target_mass.tolist(),
                  pair_index=winner,routers=records,selected_router=best["router"],
                  single_scores=list(map(ratio,single)),selected_control=gate,
                  controlled_scores={k:ratio(v) for k,v in original.items()},
                  selected_artifact=e.artifact_id(model),control_artifacts={k:e.artifact_id(v)
                                                                         for k,v in controls.items()},
                  long_accuracy=ratio(longer),recommend=proposal,examples_each=5400*len(data),
                  call_digest=digest(compact(calls)),anchor_matrix=digest(compact(bank[0].tolist())))
    return report,(parent,model,controls,long,bank,data,calib)


def generate(repo):
    src = Corpus(repo)
    receipts = []
    frozen = {}
    for trial in NAMES:
        record,frozen[trial] = fit_trial(src,trial)
        receipts.append(record)
    check(len(src.inventory())==10,"fit files only")
    return dict(study=PIN[HERE/"DESIGN.md"],pairs=PAIRS,inputs=src.inventory(),trials=receipts),frozen


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,default=default_repo())
    p.add_argument("--model",choices=NAMES)
    args = p.parse_args()
    metadata,fitted = generate(args.repo.resolve())
    if args.model:
        from contract_wire import canonical
        sys.stdout.buffer.write(canonical(fitted[args.model][1]))
    else:
        sys.stdout.buffer.write(compact(metadata))
