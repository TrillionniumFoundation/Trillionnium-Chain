"""Independent receipt validation. Uses no producer code, submissions or task text."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import sys
import json
import yaml

PIN = {
    "diversity_lock.json": "6fa76bfdbdc32f7dbb1e3dbd3b91710d9cf0b033e0685fdf96c095fdd09a6031",
    "diversity_metadata.json": "05a401e1c43881271fcc6f5fb6fc71e1c44843e70912a50589e7830be2a84a14",
    "diversity_sources.json": "309e206f10d4c06b96966b27c53e928bd974143067c05f45767220f75a24aca7",
    "diversity_transfer_multilingual.json": "27bf8e665a9e01051f4ebf5b425288b1bc3f468dd9ad74820e9df1e9de359d2f",
    "diversity_transfer_verified.json": "841abd03362a3a59fcf16ad49bc0d4a7d5255a8d2fafedc203e13e80a542f43f",
    "verified_audit.json": "6e2a4b419d7aeb67f4359f2f461b07e527bae217c2cfe8609d2c278dc4fbe34a",
    "verified_lock.json": "a6f2e1cc406ef247307603025f71535548a250eb5a276e370631169b12124496",
    "verified_transfer_multilingual.json": "347a3d3186577b6981ed247ac81f1cbe9eeeae4810c088eaa21e7d303341752e",
    "verified_transfer_verified.json": "ec3c33967b0680cbd0cd64bbf8e33cea7b45f417f9b57d77cc896a40d1e1e6b0"
}
PAIRED = {"verified":[28,29,30,31,32,33,39,34,35,36,37],
          "multilingual":list(range(41,52))}


def check(ok):
    if not ok:
        raise ValueError("inconsistent handoff receipt")


def read(data,entry):
    b = (data/entry["path"]).read_bytes()
    check(len(b)==entry["bytes"] and sha256(b).hexdigest()==entry["sha256"])
    return b


def receive(root,data):
    receipt = {}
    for k,v in PIN.items():
        b = (root/k).read_bytes()
        check(sha256(b).hexdigest()==v)
        receipt[k] = json.loads(b)
    sources = receipt["diversity_sources.json"]["items"]
    meta = receipt["diversity_metadata.json"]
    audits = receipt["verified_audit.json"]
    rows = {}
    for i in sorted(PAIRED["verified"]+PAIRED["multilingual"]):
        check(meta[i]["path"]==sources[i]["path"].replace("per_instance_details.json","metadata.yaml"))
        x = json.loads(read(data,sources[i]))
        m = yaml.safe_load(read(data,meta[i]))["info"]
        n = len(x)
        check(n==(500 if i<40 else 300))
        r = sum(v["resolved"] for v in x.values())
        c = sum(v["api_calls"] for v in x.values())
        reported = F(str(m["resolved"]))
        ok = abs(F(100*r,n)-reported)<=F(1,20) and abs(F(c,n)-F(str(m["instance_calls"])))<=F(1,2000)
        check(ok==audits[i]["accepted"]==(i!=39))
        check((r,c,reported)==(audits[i]["resolved"],audits[i]["calls"],F(audits[i]["declared_percent"])))
        if i==39:
            check(r==0 and n*reported/100==348)
        rows[i] = x
    return receipt,rows


def outcomes(rows,clients):
    tasks = sorted(rows[clients[0]])
    check(all(sorted(rows[i])==tasks for i in clients))
    return [[(int(rows[i][k]["resolved"]),rows[i][k]["api_calls"]) for i in clients] for k in tasks]


def edges(x):
    # Sum rescue and expense contributions directly in task order.
    n = len(x[0])
    counts = [0]*n
    r = [[0]*n for i in counts]
    cost = [[0]*n for i in counts]
    for row in x:
        for i,(passed,_) in enumerate(row):
            counts[i] += passed
            if not passed:
                for j,(s,c) in enumerate(row):
                    r[i][j] += s
                    cost[i][j] += c
    return counts,r,cost


def make(train,clients):
    wins,benefit,_ = edges(train)
    ids = range(len(clients))
    def select(i,custom):
        return min((j for j in ids if i!=j),
                   key=lambda j:(-benefit[i][j] if custom else 0,-wins[j],clients[j]))
    return tuple([select(i,k) for i in ids] for k in (True,False))


def graphs(hist,path=()):
    # Branch once per distinct label. A residual degree must fit all eligible sources.
    i = len(path)
    left = sum(hist.values())
    if left==0:
        yield path
    elif all(v<=left-(j>=i) for j,v in hist.items()):
        for j in hist:
            if hist[j] and j!=i:
                hist[j] -= 1
                yield from graphs(hist,path+(j,))
                hist[j] += 1


def value(graph,mat):
    return sum(t[j] for t,j in zip(mat,graph,strict=True))


def interval(chosen,options):
    lo,hi = F(0),None
    a,c = chosen
    for b,d in options:
        if d==c and b>a:
            return None
        if d>c:
            lo = max(lo,F(b-a,d-c))
        if d<c:
            x = F(a-b,c-d)
            hi = min(hi,x) if hi is not None else x
    if hi is not None and hi<lo:
        return None
    return [lo,hi]


def replay(pack,rows,domain,mode):
    train_domain, = (k for k in PAIRED if k!=domain)
    ids = {k:[i for i in roster if mode=="diversity" or i not in (39,47)] for k,roster in PAIRED.items()}
    entry = pack[mode+"_transfer_"+domain+".json"]
    lock = pack[mode+"_lock.json"]["transfer_"+domain]["all"]
    check(ids[domain]==entry["clients"] and ids[train_domain]==lock["clients"])
    train = outcomes(rows,ids[train_domain])
    test = outcomes(rows,ids[domain])
    graph,global_top = make(train,ids[train_domain])
    check((graph,global_top)==(lock["learned"],lock["global_top"]))
    first,r,c = edges(test)
    points = {g:(value(g,r),value(g,c)) for g in graphs(Counter(graph))}
    count = len(points)
    check(count==entry["groups"]["all"]["ways"])
    for i,line in enumerate(entry["by_client"]):
        check(first[i]==line["first"])
        for name,M in (("rescued",r),("extra",c)):
            check(F(sum(M[i][g[i]] for g in points),count)==F(line[name+"_same_degrees"]))
            check(M[i][graph[i]]==line[name+"_learned"] and M[i][global_top[i]]==line[name+"_global_top"])
    achieved = points[tuple(graph)]
    a,cost = achieved
    global_point = (value(global_top,r),value(global_top,c))
    dominated = [(p,k,g) for g,(p,k) in points.items() if p>=a and k<=cost and (p,k)!=achieved]
    strict = sum(p>a and k<cost for p,k,g in dominated)
    easiest = min((k,-p,g) for g,(p,k) in points.items() if p>=a)
    winner = min((-p,k,g) for g,(p,k) in points.items())
    ceiling = sum(any(s for s,_ in row)*sum(1-s for s,_ in row) for row in test)
    return dict(graphs=count,observed=achieved,popular=global_point,
                strictly_more=sum(p>a for p,k in points.values()),
                at_least=sum(p>=a for p,k in points.values()),
                dominates=len(dominated),strict_both=strict,cheapest_holding_count=[-easiest[1],easiest[0],easiest[2]],
                best_same=[-winner[0],*winner[1:]],per_source_best=sum(max(t) for t in r),
                per_task_best=ceiling,
                optimal_price_interval=interval(achieved,points.values()),
                winner_price_vs_popular=interval(achieved,[global_point]))


def unknown(pack,rows):
    # One bad column, used only at evaluation. Refit nowhere.
    lock = pack["diversity_lock.json"]["transfer_verified"]["all"]
    test = outcomes(rows,PAIRED["verified"])
    index = PAIRED["verified"].index(39)
    def advantage(row,y):
        bits = [x[0] for x in row]
        bits[index] = y
        def rescue(phi):
            return sum((1-bits[i])*bits[j] for i,j in enumerate(phi))
        return rescue(lock["learned"])-rescue(lock["global_top"])
    base = sum(advantage(v,0) for v in test)
    coeff = [advantage(v,1)-advantage(v,0) for v in test]
    result = []
    for high in (False,True):
        take = set(sorted(range(500),key=coeff.__getitem__,reverse=high)[:348])
        s = sum(advantage(v,int(i in take)) for i,v in enumerate(test))
        check(s==base+sum(coeff[i] for i in take))
        result.append(s)
    return dict(assuming_positives=348,raw=base,coefficient_counts=dict(Counter(coeff)),attainable=result)


def main(folder,dataset):
    pack,rows = receive(Path(folder),Path(dataset))
    out = {mode:{k:replay(pack,rows,k,mode) for k in PAIRED} for mode in ("diversity","verified")}
    out["sensitivity_only"] = unknown(pack,rows)
    return out


if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:]),default=str,indent=2,sort_keys=True))
