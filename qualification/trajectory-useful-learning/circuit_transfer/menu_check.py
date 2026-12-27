"""Read the public menu experiment independently, using sample-space solves."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256,sha1
from pathlib import Path
from math import comb
import base64
import sys
import zlib
import json
import numpy as np
from calc_outcome import encode,locked,require

INPUTS = "732651ed67aeb17072a251910fbe40b417f5f63b0fffd55c21f3de036069707d"
REPORT = "3500635979cff6bdd4adf24c185be4ce235f4bf6cc74267a311ea961a042a0e3"
TRAIN = 712
END = 1184
N = 3504


def read(base,root):
    pin = locked(base/"menu_inputs.json",INPUTS)
    info = {}
    for name,h in pin["files"]:
        require(name==Path(name).name)
        raw = (root/name).read_bytes()
        require(sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==h)
        info[name[8:-5]] = json.loads(raw)
    require(len(info)==29)
    return info


def samples(data):
    rows = []
    seen = set()
    for part,n in [("train",1),("dev",4),("test",10)]:
        groups = defaultdict(list)
        for number,label in data["ids"][part]:
            require(number not in seen)
            seen.add(number)
            groups[label].append(number)
        one = []
        for label,ids in groups.items():
            for t,i in enumerate(ids):
                for loc in ([t%4] if n==1 else range(n)):
                    one.append([str(i),loc,label])
        key = lambda r:(sha256(b"massive-528c-93/"+r[0].encode("ascii")).hexdigest(),r[1])
        rows += sorted(one,key=key)
    require(len(rows)==N and len(seen)==1062)
    return np.array(rows,dtype=int).T


def stream(data,model,kind):
    meta = data[model]["streams"][kind]
    packed = bytearray()
    j = 0
    while len(packed)<meta["stored_bytes"]:
        pos,h,b64 = data[model+"_"+kind+"_%02d"%j]
        values = base64.b64decode(b64,validate=True)
        require(pos==len(packed) and sha256(values).hexdigest()==h and len(values)>0)
        packed += values
        j += 1
    require(len(packed)==meta["stored_bytes"] and sha256(packed).hexdigest()==meta["stored_sha256"])
    values = zlib.decompress(packed)
    require(sha256(values).hexdigest()==meta["unpacked_sha256"])
    tag = np.int8 if kind=="features" else "<i4"
    return np.frombuffer(values,dtype=tag).reshape(meta["shape"]).astype(np.int64)


def trace(data,model,cat,calibrate):
    domain = stream(data,model,"domain")
    word = stream(data,model,"action")[:,int(calibrate)]
    if calibrate:
        domain = domain*TRAIN-sum(domain[:TRAIN])
    ids = np.argmax(domain,axis=1)
    counts = Counter(ids[:TRAIN])
    center = defaultdict(lambda:np.zeros(9,dtype=np.int64))
    for j,group in enumerate(ids[:TRAIN]):
        center[group] += word[j]
    out = []
    for j,group in enumerate(ids):
        menu = np.flatnonzero(cat==group)
        logits = word[j]
        if counts[group]>1 and calibrate:
            logits = logits*counts[group]-center[group]
        out.append(int(menu[np.argmax(logits[:len(menu)])]))
    return np.array(out)


def dual(x,subset,y,count):
    u = x[subset]
    t = (np.asarray(y)[:,None]==np.arange(count)).astype(float)
    require(len(t)==len(u))
    a = np.linalg.solve(u@u.T+4*np.eye(len(t)),t)
    w = u.T@a
    require(np.max(np.abs(u.T@(u@w-t)+4*w))<1e-9)
    return x@w


def backprop(x,subset,y,count):
    # Bias as an extra row both times. Independently store the two Adam accumulators.
    random = np.random.default_rng(9300)
    hidden = np.vstack((random.standard_normal((63,32))/np.sqrt(63),np.zeros(32)))
    output = np.vstack((random.standard_normal((32,count))/np.sqrt(32),np.zeros(count)))
    target = np.array(y)[:,None]==np.arange(count)
    store = [[np.zeros_like(r),np.zeros_like(r)] for r in (hidden,output)]
    batch = x[subset]
    for b in range(1,81):
        layer = np.tanh(batch@hidden)
        design = np.column_stack((layer,np.ones(len(batch))))
        diff = design@output-target
        gh = batch.T@((diff@output[:-1].T)*(1-layer**2))
        go = design.T@diff
        for w,g,(mean,var) in zip([hidden,output],[gh,go],store,strict=True):
            g += 4*w
            mean[:] = mean*.9+.1*g
            var[:] = var*.999+.001*g*g
            w -= .02*mean/(1-.9**b)/(np.sqrt(var/(1-.999**b))+1e-8)
    return np.tanh(x@hidden)@output[:-1]+output[-1]


def choose(scores,cat=None,route=None):
    logits = scores-np.arange(scores.shape[1])*1e-10
    if route is not None:
        logits[cat[None,:]!=route[:,None]] = -np.inf
    return logits.argmax(axis=1)


def fit(x,direct,y,cat,lang,ids):
    seen = np.arange(TRAIN)
    parts,ends = {},{}
    actions = dict(direct)
    for source in ("m","s"):
        parts[source] = set(seen[cat[direct[source][:TRAIN]]==cat[y[:TRAIN]]])
        ends[source] = set(seen[direct[source][:TRAIN]==y[:TRAIN]])
    accepted = set.union(*ends.values())
    partial = set.union(*parts.values())
    def arm(key,ok,allok):
        prefix = sorted(ok)
        final = sorted(allok)
        first = dual(x,prefix,cat[y[prefix]],18)
        whole = dual(x,final,cat[y[final]],18)
        second = dual(x,final,y[final],60)
        actions[key] = choose(second,cat,choose(first))
        actions[key+"_whole"] = choose(second,cat,choose(whole))
        actions[key+"_flat"] = choose(second)
        return second
    for k in ("m","s"):
        arm(k+"_fit",parts[k],ends[k])
    arm("supervised",seen,seen)
    for k in range(4):
        take = set(seen[lang[:TRAIN]==k])
        arm(str(k),take&partial,take&accepted)
    loc = np.where(lang<4,lang,ids%4)
    for suffix in ("","_flat","_whole"):
        views = np.stack([actions.pop(str(k)+suffix) for k in range(4)])
        actions["local"+suffix] = views[loc,np.arange(N)]
    prefix,ok = sorted(partial),sorted(accepted)
    r = choose(backprop(x,prefix,cat[y[prefix]],18))
    actions["adam"] = choose(backprop(x,ok,y[ok],60),cat,r)
    actions["common"] = np.full(N,np.bincount(y[ok]).argmax())
    second = arm("union",partial,accepted)
    return actions,second,partial,accepted


def query_cost(arms,truth,cat,accepted,partial,order):
    counts = [0,0,0]
    asked = 0
    stops = 0
    recovered = set(accepted)
    menus = [set(np.flatnonzero(cat==z)) for z in range(18)]
    for i in range(TRAIN):
        if i in accepted:
            continue
        wrong = [int(arms[k][i]) for k in order]
        allowed = []
        for label in wrong:
            d = cat[label]
            if d not in allowed and menus[d].difference(wrong):
                allowed.append(d)
        counts[len(allowed)] += 1
        stops += int(len(allowed)==2 and allowed[0]==cat[truth[i]])
        for d in allowed:
            asked += 1
            if d==cat[truth[i]]:
                recovered.add(i)
                break
    require(recovered==partial and asked==counts[1]+2*counts[2]-stops)
    return dict(checks=asked,options=counts,saved=stops)


def probability(w,l):
    n = w+l
    return min(F(1),F(2*sum(comb(n,j) for j in range(min(w,l)+1)),1<<n))


def report(root,base,seal):
    data = read(base,root)
    prior = locked(base/"menu.json",REPORT)
    expected = locked(seal,prior["receipt"])
    ids,lang,truth = samples(data["panel"])
    cat = np.array(data["panel"]["owners"])
    direct = {k+suffix:trace(data,k,cat,not suffix) for k in ("m","s") for suffix in ("","_raw")}
    x = np.column_stack((stream(data,"m","features")/31,np.ones(N)))
    actions,head,partial,accepted = fit(x,direct,truth[:TRAIN],cat,lang,ids)
    require({k:v[TRAIN:].tolist() for k,v in actions.items()}==expected,"action log")
    train = sorted(accepted)
    correct_menu = choose(head,cat,cat[truth])
    seen = sorted(set(map(int,truth[train])))
    valid = set(seen)
    for j in range(18):
        unseen = [k for k in range(60) if k not in seen and cat[k]==j]
        if unseen:
            valid.add(min(unseen))
    require(set(correct_menu)<=valid and set(actions["union"])<=valid)
    tested = {}
    for pool,mask in [("dev",(np.arange(N)>=TRAIN)&(np.arange(N)<END)),
                      ("new",(np.arange(N)>=END)&(lang>=4)),("seen",(np.arange(N)>=END)&(lang<4))]:
        idx = np.flatnonzero(mask)
        for name,arm in actions.items():
            result = prior["scores"][pool]["rows"][name]
            require(result["correct"]==int(sum(arm[idx]==truth[idx])))
            require(result["domain"]==int(sum(cat[arm[idx]]==cat[truth[idx]])))
        a,b = actions["union"],actions["union_whole"]
        new = (a==truth).astype(int)
        old = (b==truth).astype(int)
        hypothetical = (correct_menu==truth).astype(int)
        require(np.all(hypothetical>=new) and np.all(hypothetical>=old))
        paired = Counter()
        for i in idx:
            paired[int(ids[i])] += int(new[i]-old[i])
        pos,neg = sum(z>0 for z in paired.values()),sum(z<0 for z in paired.values())
        out = tested[pool] = dict(n=len(idx),full=int(new[idx].sum()),whole=int(old[idx].sum()),
               oracle_menu=int(hypothetical[idx].sum()),support=int(np.isin(truth[idx],seen).sum()),
               possible=int(np.isin(truth[idx],sorted(valid)).sum()),labels=len(valid),
               lost_menu=int((hypothetical[idx]-new[idx]).sum()),
               lost_intent=int((1-hypothetical[idx]).sum()),ids=len(paired),adv=pos,loss=neg,
               sign=str(probability(pos,neg)),diffs=sorted(Counter(paired.values()).items()))
        require(out["full"]+out["lost_menu"]+out["lost_intent"]==len(idx))
    gap = tested["new"]["full"]-tested["new"]["whole"]
    costs = {}
    for order in ("ms","sm"):
        d = query_cost(actions,truth,cat,accepted,partial,order)
        costs[order] = dict(d,limit=str(F(gap,d["checks"])))
    return dict(reconstructed=(N-TRAIN)*len(actions),policies=len(actions),first=len(partial),last=len(accepted),
                costs=costs,panels=tested,settlement=False,production=False)


if __name__=="__main__":
    print(encode(report(*map(Path,sys.argv[1:]))).decode())
