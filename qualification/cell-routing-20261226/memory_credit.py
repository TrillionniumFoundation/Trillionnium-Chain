"""Independent replay of priced subset selection and activation paths on eight optional inputs."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import permutations
import json
from math import factorial, lcm
from pathlib import Path
import sys

SOURCE = "ddcaa111034ccc80f7665541e3dcf7baafa57f11"
PIN = {
    "link_dev_airline.json": "8d453a027e933a102dd15a5d3db076bfabc33fbf5c4206aaddc126a4c372c198",
    "link_packets_airline.json": "432cbc81e60a4525a48009ef1cc7ec402f388ae0610bd10c5172a9194b9840ac",
    "link_dev_retail.json": "a9c3542ea302126b68864a02c7dfca72979d32d8ec44ffea978926a050958750",
    "link_packets_retail.json": "735807a3b22c3382f05e2b1429c9402ddde427ef9928b28d5ad6ef8e486ff639",
    "link_test_airline.json": "e727cfcdc4aa5fde8086e870a38eedb96bfba4ecf50674fc61d08b71c469d9dc",
    "link_test_retail.json": "a396dd73f23d5f2cd32a67a583d7680999400b802883a33b751e968fb50509f9",
    "link_receipts.json": "34f75a32042ed289b0dd0ea86b8ebff3a232202bf690d1d0db181e8ffb609ce8"
}


def check(x,reason):
    if not x:
        raise ValueError(reason)


def encode(c):
    check(len(c)==4 and all(type(j) is int and 0<=j<4 for j in c),"coordinates")
    return sum(j<<(2*i) for i,j in enumerate(c))


def decode(mask):
    return [(mask>>(2*i))&3 for i in range(4)]


def sizes(domain,proof,receipts):
    check(len(proof)==len(receipts)==4,"slots")
    out = []
    for i,(doc,arrived) in enumerate(zip(proof,receipts,strict=True)):
        p = doc["source"]
        check(i==p["slot"]==arrived["j"] and arrived["d"]==domain,"peer")
        k = 15 if domain=="airline" else 16
        check(p["k"]==k and p["dense"]==8*193*(193+k) and
              p["input"]==8+2*p["trials"]+9*p["rows"],"shape")
        m = p["payloads"]
        check(len(m)==4 and all(b["size"]==45+(b["bits"]+7)//8 and
              b["marginal"]==45+(b["marginal_bits"]+7)//8 and
              0<=b["bits"]<=b["marginal_bits"] for b in m),"packet")
        first,l,a,c = [b["size"] for b in m]
        prices = [first,first+l,first+a,first+l+a+c]
        check(prices==doc["charges"] and arrived["armored"]==4*((prices[-1]+2)//3),"cost")
        out.append(prices)
    return out


def states(panel,costs,teachers):
    div = panel["divisors"]
    check(len(div)==teachers and all(type(j) is int and j>0 for j in div),"denominators")
    common = lcm(*div)
    baseline = sum(v[0] for v in costs)
    delta = sum(v[3] for v in costs)-baseline
    check(panel["mandatory"]==baseline and panel["extra"]==delta,"envelope")
    data = {}
    for c,size,grades in panel["rows"]:
        x = encode(c)
        check(x not in data and len(grades)==teachers,"row")
        check(size==sum(v[j] for v,j in zip(costs,c,strict=True))-baseline,"state price")
        weights = []
        for (right,perfect,u),d in zip(grades,div,strict=True):
            check(all(type(n) is int for n in (right,perfect,u)) and
                  0<=perfect<=right and 0<=u<=d,"source")
            weights.append((common//d)*u)
        data[x] = (tuple(weights),size,sum(v[1] for v in grades),sum(v[0] for v in grades))
    check(set(data)==set(range(256)),"state space")
    return data,common


def select(data):
    result = {}
    for j in (0,25,50,75,100):
        sub = [x for x in data if data[x][1]<=j*data[255][1]//100]
        ok = [x for x in sub if all(a>=b for a,b in zip(data[x][0],data[0][0],strict=True))]
        key = lambda x:(-sum(data[x][0]),data[x][1],decode(x))
        result[str(j)] = dict(possible=len(sub),safe=len(ok),main=decode(min(ok,key=key)),
                             free=decode(min(sub,key=key)))
    return result


def decompose(data,scale,pieces):
    # Average over every ordering within this choice of ownership unit.
    n = len(pieces)
    k = len(data[0][0])
    flows = [[0]*(k+3) for _ in pieces]
    edge_counts = {}
    def vec(s):
        return [*data[s][0],*data[s][1:]]
    for order in permutations(range(n)):
        s = 0
        for j in order:
            nxt = s | pieces[j]
            edge_counts[(j,s)] = edge_counts.get((j,s),0)+1
            s = nxt
        check(s==255,"players")
    changes = [0]*7
    for (j,s),freq in edge_counts.items():
        weight = sum(bool(s&p) for p in pieces)
        check(freq==factorial(weight)*factorial(n-weight-1),"order")
        a,b = vec(s),vec(s|pieces[j])
        step = [y-x for x,y in zip(a,b,strict=True)]
        for u,v in enumerate(step):
            flows[j][u] += v*freq
        score = sum(step[:k])
        for u,pred in enumerate((score>0,score<0,min(step[:k])<0,step[-2]>0,step[-2]<0,
                                 step[-1]>0,step[-1]<0)):
            changes[u] += pred
    check(len(edge_counts)==n*2**(n-1),"edges")
    check([sum(col) for col in zip(*flows,strict=True)]==
          [(b-a)*factorial(n) for a,b in zip(vec(0),vec(255),strict=True)],"conservation")
    records = []
    for j,flow in enumerate(flows):
        share = F(sum(flow[:k])*100,scale*k*factorial(n))
        removal = F((sum(data[255][0])-sum(data[255^pieces[j]][0]))*100,scale*k)
        cost = F(flow[k],factorial(n))
        price = share*1024/cost
        records.append(dict(pp=str(share),charged_bytes=str(cost),removed_pp=str(removal),
                            price=str(price),whole=str(F(flow[k+1],factorial(n))),
                            source_sign=[(v>0)-(v<0) for v in flow[:k]]))
    return dict(changes=changes,shares=records)


def masks(target):
    q = target
    while q:
        yield q
        q = (q-1)&target
    yield 0


def order_plan(data,target):
    active = sorted(masks(target))
    total = lambda x:sum(data[x][0])
    loss = {v:max(0,max(a-b for a,b in zip(data[0][0],data[v][0],strict=True))) for v in active}
    single = {v:[v^(1<<j) for j in range(8) if v>>j&1] for v in active}
    # First minimize the worst absolute drop below the original baseline.
    drop = {0:0}
    for v in active[1:]:
        drop[v] = max(loss[v],min(drop[u] for u in single[v]))
    # Only now optimize accumulated score with the optimal drop as a hard cap.
    # Keeping only a lexicographic (loss, sum) path per earlier vertex need
    # not be correct when a later loss dominates several earlier alternatives.
    best = {0:(0,())}
    for v in active[1:]:
        if loss[v]<=drop[target]:
            options = [(best[u][0]+total(0)-total(v),best[u][1]+((v^u).bit_length()-1,))
                       for u in single[v] if u in best]
            if options:
                best[v] = min(options)
    return best[target][1],drop[target]


def grouped(data,target):
    # Minimize the largest atomic bundle under source-wise nondecreasing transitions.
    cert = {0:(0,())}
    for v in sorted(masks(target))[1:]:
        choices = [(max((u^v).bit_count(),cert[u][0]),cert[u][1]+(v^u,)) for u in masks(v)
                   if u in cert and all(a>=b for a,b in zip(data[v][0],data[u][0],strict=True))]
        if choices:
            cert[v] = min(choices)
    return cert.get(target)


def replay(data,scale,plan):
    baseline = data[0][0]
    vertex = 0
    worst = 0
    peak_step = 0
    path = []
    for part in plan:
        check(part and not vertex&part,"route")
        prior = vertex
        vertex |= part
        drop = max(a-b for a,b in zip(baseline,data[vertex][0],strict=True))
        loss = max(a-b for a,b in zip(data[prior][0],data[vertex][0],strict=True))
        gain = sum(data[vertex][0])-sum(baseline)
        worst = max(worst,drop)
        peak_step = max(peak_step,loss)
        path.append([vertex,data[vertex][1],str(F(100*gain,len(baseline)*scale))])
    return dict(path=path,worst_pp=str(F(100*worst,scale)),largest_step_pp=str(F(100*peak_step,scale)))


def frontier(data,scale):
    # For each line, intersect every half-space in the nonnegative price axis.
    div = scale*len(data[0][0])
    lines = {x:(sum(v[0])-sum(data[0][0]),v[1]) for x,v in data.items()}
    out = []
    for x,(val,cost) in lines.items():
        low,high = F(0),None
        for gain,spent in lines.values():
            if spent<=cost and gain>val:
                high = F(-1)
                break
            if spent==cost:
                continue
            q = F(100*1024*(val-gain),div*(cost-spent))
            if spent>cost:
                low = max(low,q)
            else:
                high = q if high is None else min(q,high)
            if high is not None and low>high:
                break
        if high is None or low<=high:
            out.append((low,high,x))
    check(len(out)>0,"empty")
    out.sort(key=lambda z:(z[0],-data[z[2]][1],z[2]))
    check(out[0][0]==0 and out[-1][1] is None,"ends")
    stop = F(0)
    for low,high,_ in out:
        check(low<=stop,"price gap")
        if high is not None:
            stop = max(stop,high)
    return [[decode(x),str(a),None if b is None else str(b)] for a,b,x in out]


def run(where):
    files = {}
    for n,h in PIN.items():
        b = (where/n).read_bytes()
        check(sha256(b).hexdigest()==h,n)
        files[n] = json.loads(b)
    out = dict(source=SOURCE,active=False,payments=False)
    for d in ("airline","retail"):
        costs = sizes(d,files[f"link_packets_{d}.json"],files["link_receipts.json"][d])
        dev = files[f"link_dev_{d}.json"]
        test = files[f"link_test_{d}.json"]
        panels = [states(dev,costs,3),states(test,costs,4)]
        choices = select(panels[0][0])
        check(choices==dev["budget"]==test["budget"],"development")
        check(dev["stats"]==test["stats"] and dev["weights"]==test["weights"],"heads")
        out[d] = {}
        for stage,(data,scale) in zip(("dev","test"),panels,strict=True):
            fine = decompose(data,scale,[1<<i for i in range(8)])
            coarse = decompose(data,scale,[3<<(2*i) for i in range(4)])
            price = frontier(data,scale)
            support = {q:any(v["main"]==c for c,_,_ in price) for q,v in choices.items()}
            out[d][stage] = dict(links=fine,peers=coarse,front=price,supported=support)
        for name,target in (("half",encode(choices["50"]["main"])),("all",255)):
            (dev_data,unit),(test_data,other) = panels
            sequence,value = order_plan(dev_data,target)
            single = [1<<i for i in sequence]
            reference = replay(dev_data,unit,single)
            check(F(reference["worst_pp"])==F(100*value,unit),"drop")
            group = grouped(dev_data,target)
            detail = dict(target=decode(target),order=sequence,dev=reference,test=replay(test_data,other,single),
                          group=None)
            if group is not None:
                size,parts = group
                before = replay(dev_data,unit,parts)
                check(before["largest_step_pp"]=="0","atomic")
                detail["group"] = dict(max_width=size,masks=parts,dev=before,
                                       test=replay(test_data,other,parts))
            out[d][name] = detail
    return json.loads(json.dumps(out))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),separators=(",",":"),sort_keys=True))
