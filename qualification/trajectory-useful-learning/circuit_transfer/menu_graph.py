"""Paired leave-source-out graph selection for menu decisions, independent of the student."""
from pathlib import Path
from hashlib import sha256
import sys
import os
import numpy as np
import menu_check as m
from calc_outcome import encode,locked,require

PIN = "73d7f6f1c25ef36c94e9fbc4baec28b08d579277f6624b269cdd77a564927206"
NODES = range(4)
DROPS = range(-1,4)
FULL = [14,13,11,7]
RING = [2,4,8,1]
TWO = [6,12,9,3]


def keep(edges,drop):
    return edges if drop<0 else edges&~(1<<drop)


def choices(k):
    return [s for s in range(16) if not s&(1<<k) and s.bit_count()<=2]


def pick(scores,k):
    def priority(t):
        return (-min(scores[keep(t,d)] for d in DROPS),-scores[t],t.bit_count(),t)
    return min(choices(k),key=priority)


def data(root,base):
    records = m.read(base,root)
    ids,lang,labels = m.samples(records["panel"])
    cat = np.array(records["panel"]["owners"])
    views = [m.trace(records,q,cat,True) for q in "ms"]
    passed = (views[0][:m.TRAIN]==labels[:m.TRAIN])|(views[1][:m.TRAIN]==labels[:m.TRAIN])
    good = np.r_[np.flatnonzero(passed),np.arange(m.TRAIN,m.END)]
    require(passed.sum()==55 and len(good)==527 and len(set(ids[good]))==173)
    test = slice(m.END,None)
    x = np.column_stack((m.stream(records,"m","features")/31,np.ones(m.N)))
    feat = x[good]
    action = labels[good]
    targets = np.hstack((np.eye(18)[cat[action]],np.eye(60)[action]))
    owner = np.where(lang[test]<4,lang[test],ids[test]%4)
    return (feat,targets,action,ids[good],lang[good],cat,x[test]),(owner,labels[test],lang[test])


def predict(score,cat):
    return m.choose(score[:,18:],cat,m.choose(score[:,:18]))


def solve(u,t):
    g = 4*np.eye(u.shape[1])+u.T@u
    h = u.T@t
    return np.linalg.solve(g,h),np.linalg.solve(g,np.eye(u.shape[1])),g,h


def check_without(g,h,w,inverse,x,y,rows,at,cat):
    r = x[rows]
    label = y[rows]
    v = inverse@r.T
    correction = np.linalg.solve(np.eye(len(rows))-r@v,r@w-label)
    later = w+v@correction
    fresh = np.linalg.solve(g-r.T@r,h-r.T@label)
    diff = float(np.abs(later-fresh).max())
    require(diff<1e-10)
    actual = predict(x[at]@later,cat)
    require(np.array_equal(actual,predict(x[at]@fresh,cat)))
    return actual,diff


def private_selection(inputs):
    x,t,y,ids,loc,cat,xt = inputs
    acc = [{k:0 for k in choices(i)} for i in NODES]
    leaks = [{k:0 for k in choices(i)} for i in NODES]
    trials = err = count = 0
    fits = {}
    for mask in range(1,16):
        train = np.flatnonzero((mask>>loc)&1)
        w,inv,g,h = solve(x[train],t[train])
        fits[mask] = w
        if mask==15:
            continue
        for identifier in np.unique(ids[train]):
            group = train[ids[train]==identifier]
            a,diff = check_without(g,h,w,inv,x,t,group,group,cat)
            err = max(err,diff)
            trials += 1
            for j,row in enumerate(group):
                k = int(loc[row])
                e = mask^(1<<k)
                acc[k][e] += int(a[j]==y[row])
                count += 1
                if len(group)==1:
                    leaks[k][e] += int(a[j]==y[row])
                else:
                    answer,d = check_without(g,h,w,inv,x,t,[row],[row],cat)
                    leaks[k][e] += int(answer[0]==y[row])
                    err = max(err,d)
                    trials += 1
    require(count==len(x)*7)
    selected = [pick(acc[k],k) for k in NODES]
    naive = [pick(leaks[k],k) for k in NODES]
    def string_keys(table):
        return [{str(e):v for e,v in row.items()} for row in table]
    table = dict(local=[int(sum(loc==k)) for k in NODES],held=string_keys(acc),single=string_keys(leaks),selected=selected,
                 leaked=naive,solves=trials,checks=count,error=err)
    return fits,table


def output(x,weights,cat):
    values = x@weights
    return predict(values,cat),m.choose(values[:,18:])


def published(base,seal,inputs,evaluation,fits):
    x,t,y,ids,loc,cat,xt = inputs
    who,labels,lang = evaluation
    prev = locked(base/"menu_label.json",PIN)
    expected = locked(seal,prev["receipt"])
    seen = np.arange(len(x))>=55
    single = (ids%4==loc)&seen
    names = {"four_none":seen,"pick_none":single,"pick_whole":single|~seen,"none_whole":~seen,
             "four_whole":np.ones(len(x),dtype=bool),"quarter_whole":np.ones(len(x),dtype=bool)}
    count = 0
    for key,only in names.items():
        xx,tt = x.copy(),t.copy()
        if key=="quarter_whole":
            xx[seen] *= 0.5
            tt[seen] *= 0.5
        w = solve(xx[only],tt[only])[0]
        if key=="four_whole":
            require(np.allclose(w,fits[15],atol=1e-10,rtol=0))
        for suffix,answer in zip(["","_flat"],output(xt,w,cat),strict=True):
            name = key+suffix
            require(answer.tolist()==expected[name],name)
            require(int(sum(answer==labels))==prev["results"][name]["total"])
            count += len(answer)
    return expected,count


def assemble(edges,drop,who,outputs):
    chosen = np.zeros_like(who)
    for receiver in NODES:
        mask = (1<<receiver)|keep(edges[receiver],drop)
        at = who==receiver
        chosen[at] = outputs[mask][at]
    return chosen


def snapshot(path,table):
    pin = {k:table[k] for k in ["local","held","single","selected","leaked"]}
    if path:
        with path.open("xb") as stream:
            stream.write(encode(pin))
            stream.flush()
            os.fsync(stream.fileno())
    return sha256(encode(pin)).hexdigest()


def report(root,base,seal,freeze=None):
    inputs,evaluation = data(root,base)
    fits,table = private_selection(inputs)
    mark = snapshot(freeze,table)
    expected,count = published(base,seal,inputs,evaluation,fits)
    x,t,y,ids,loc,cat,xt = inputs
    who,truth,langs = evaluation
    outputs = {k:output(xt,w,cat)[0] for k,w in fits.items()}
    empty = [0]*4
    local = assemble(empty,-1,who,outputs)
    require(local.tolist()==expected["local"])
    count += len(truth)
    paths = {}
    for name,edges in dict(learned=table["selected"],leaked=table["leaked"],ring=RING,
                           two=TWO,all=FULL,local=empty).items():
        cases = {}
        for d in DROPS:
            ans = assemble(edges,d,who,outputs)
            if name=="all":
                require(ans.tolist()==expected["out"+str(d)])
                count += len(truth)
            ok = ans==truth
            more = ok.astype(int)-(truth==local)
            arcs = [keep(e,d) for e in edges]
            rows = sum(table["local"][j] for e in arcs for j in NODES if (1<<j)&e)
            nedge = sum(a.bit_count() for a in arcs)
            cases[str(d)] = dict(total=int(ok.sum()),fresh=int(ok[langs>=4].sum()),
                diff=int(more.sum()),by_owner=[int(more[who==i].sum()) for i in NODES],
                novel_change=[int(more[(who==i)&(langs>=4)].sum()) for i in NODES],
                arcs=nedge,packets=nedge*28289,wire=rows*68,new=int((more>0).sum()),lost=int((more<0).sum()))
        paths[name] = dict(edges=edges,cases=cases,floor=min(r["diff"] for r in cases.values()),
                         personal_min=min(min(r["by_owner"]) for r in cases.values()))
    primary = paths["learned"]
    passed = primary["floor"]>0 and primary["personal_min"]>=0 and all(
        primary["cases"]["-1"]["total"]>paths[k]["cases"]["-1"]["total"] for k in ("ring","two"))
    return dict(table=table,sealed=mark,paths=paths,replayed_actions=count,
        explore=paths["all"]["cases"]["-1"]["wire"],passed=passed,production=False,settlement=False)


if __name__=="__main__":
    print(encode(report(*map(Path,sys.argv[1:]))).decode())
