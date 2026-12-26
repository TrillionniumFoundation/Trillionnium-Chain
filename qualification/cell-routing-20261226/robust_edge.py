"""Independent replay of the fixed 4 x 4 single-hop gain matrices. Standard library only."""
from fractions import Fraction as F
from math import ceil
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

SOURCE = "96b821b54659fec93525a7a8972b2cb4a1b1691b"
PINS = {
    "airline":("0ac929e2b8987c72f1f3337e6abadccddc5db541825798dab44e71e9f5877416",
               "924f247cb7123b119089a2135507c385d03763a10b2fae75d643859e1cbe7245"),
    "retail":("ce401be790c4a3471baffa74e061b273694ac67c48f73abe92a3a5af9ce8ca4f",
              "37ff353423b81c712b09bcbb5758f0e8daaf01672dbf46796dcea5afb005f8bb"),
}
N = range(4)
ARCS = tuple((i,j) for i in N for j in N if i!=j)
SEEDS = list(range(641,673))
BASE = Path(__file__).resolve().parent


def require(v,label):
    if not v:
        raise ValueError(label)


def encode(v):
    return json.dumps(v,sort_keys=True,separators=(",",":")).encode()


def load(folder,domain):
    tables = []
    for prefix,token in zip(("learned_dev_","learned_"),PINS[domain],strict=True):
        source = (Path(folder)/(prefix+domain+".json")).read_bytes()
        require(sha256(source).hexdigest()==token,"pinned")
        obj = json.loads(source)
        require(encode(obj)+b"\n"==source,"canonical")
        tables.append(obj)
    return decode(domain,*tables)


def matrix(m):
    require(len(m)==4 and all(len(r)==4 and all(type(v) is int for v in r) for r in m)
            and not any(m[i][i] for i in N),"4 by 4")
    return [m[i][j] for i,j in ARCS]


def decode(domain,d,r):
    require(r["domain"]==d["domain"]==domain and r["lock"]==PINS[domain][0],"profile")
    require([a["node"] for a in d["primary"]]==list(N) and
            d["versions"][0]=="".join(v["tables"]["safe"] for v in d["primary"]),"receiver")
    require([s["seed"] for s in r["seeds"]]==d["seed"]==SEEDS,"exploration")
    all_t = r["totals"]
    local = all_t["local"]["all"]
    pooled = all_t["pooled"]["all"]
    shape = local["positions"],local["episodes"]
    require(local["requests"]==pooled["requests"]==0,"baseline")
    for k,v in all_t.items():
        z = v["all"]
        require((z["positions"],z["episodes"])==shape,"support")
        require(len(v["teachers"])==4 and all(type(z[a]) is int and
                z[a]==sum(s[a] for s in v["teachers"]) for a in z),"sources")
        require(z["net100"]==100*z["matches"]-z["requests"]==
                sum(t[k] for t in r["tasks"]),"task totals")
    shifts,graphs = [],[]
    for trial,table in zip(r["seeds"],d["versions"],strict=True):
        raw = bytes.fromhex(table)
        require(len(raw)==256 and max(raw)<4,"training table")
        graph = matrix(trial["graph"])
        delta = matrix(trial["edge_net100"])
        require(sum(graph)==trial["requests"]<=shape[0] and
                sum(v>0 for v in graph)==trial["active"],"calls")
        for (i,j),n,z in zip(ARCS,graph,delta,strict=True):
            require(0<=n and (n==0 or j in raw[i*64:(i+1)*64]),"unused edge")
            require(abs(z+n)<=100*n and (z+n)%100==0,"integer utility")
        require(type(trial["net100"]) is int and 0<=trial["matches"]<=shape[0] and
                trial["net100"]==100*trial["matches"]-sum(graph)==local["net100"]+sum(delta),
                "net gains")
        graphs.append(graph)
        shifts.append(delta)
    require(matrix(r["usage"])==[sum(v>0 for v in row) for row in zip(*graphs,strict=True)],
            "popularity")
    require(matrix(r["graphs"]["safe"])==graphs[0] and
            all_t["safe"]["all"]["net100"]==r["seeds"][0]["net100"],"first")
    for (i,j),v,n,z in zip(ARCS,r["links"],graphs[0],shifts[0],strict=True):
        require([i,j,n]==[v["node"],v["to"],v["requests"]] and
                v["gained"]>=0 and v["lost"]>=0 and v["gained"]+v["lost"]<=n and
                z==100*(v["gained"]-v["lost"])-n,"primary ledger")
    return shifts,local["net100"],pooled["net100"]


def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))


def fraction(s):
    require(type(s) is str and 0<len(s)<=192,"number")
    x = F(s)
    require(str(x)==s,"reduced")
    return x


def confirm(rows,budget,proof):
    require(set(proof)=={"x","p","net100"} and type(budget) is int and
            0<=budget<=len(ARCS),"budget")
    x = [fraction(v) for v in proof["x"]]
    p = [fraction(v) for v in proof["p"]]
    value = fraction(proof["net100"])
    require(len(x)==12 and len(p)==len(rows)==32 and
            min(x)>=0 and max(x)<=1 and sum(x)<=budget,"valid policy")
    require(min(p)>=0 and sum(p)==1,"scenario distribution")
    worst = min(dot(row,x) for row in rows)
    # Weighted best filter is simply the sum of its top b positive gains.
    priority = sorted((dot(col,p) for col in zip(*rows,strict=True)),reverse=True)
    bound = sum(max(0,g) for g in priority[:budget])
    require(worst==bound==value,"duality gap")
    return value



def lottery(x,budget):
    """Uniform phase on a unit lattice. Each realized set satisfies the budget."""
    require(len(x)==12 and min(x)>=0 and max(x)<=1 and sum(x)<=budget,"mixture")
    spans = [F(0)]
    for t in x:
        spans.append(spans[-1]+t)
    cuts = sorted({F(1),*(s%1 for s in spans)})
    # The chosen interval is left-closed and right-open. Test a point strictly inside each cell.
    parts = []
    for lo,hi in zip(cuts[:-1],cuts[1:],strict=True):
        u = (lo+hi)/2
        mask = tuple(i for i,(a,z) in enumerate(zip(spans[:-1],spans[1:],strict=True))
                     if a<=u+ceil(a-u)<z)
        require(len(mask)<=budget,"size")
        parts.append((hi-lo,mask))
    require(all(sum(w for w,s in parts if j in s)==x[j] for j in range(12)),"marginals")
    return parts


def policies(rows):
    # Deterministic ties prefer fewer directed links, then lexicographic edge order.
    result = []
    opt = safe = None
    allowed = seen = 0
    floor = min(min(v) for v in rows)*12-1
    informed = [floor]*len(rows)
    for b in range(13):
        for subset in combinations(range(12),b):
            seen += 1
            gains = [sum(row[e] for e in subset) for row in rows]
            for i,g in enumerate(gains):
                informed[i] = max(informed[i],g)
            min_by_node = [min(sum(row[e] for e in subset if ARCS[e][0]==i) for row in rows)
                           for i in N]
            entry = dict(edges=list(subset),net100=min(gains),nodes=min_by_node,
                         tight=[s for s,v in zip(SEEDS,gains,strict=True) if v==min(gains)])
            if opt is None or entry["net100"]>opt["net100"]:
                opt = entry
            if min(min_by_node)>=0:
                allowed += 1
                if safe is None or entry["net100"]>safe["net100"]:
                    safe = entry
        result.append(dict(budget=b,tested=seen,no_loss=allowed,fixed=opt,protected=safe,
                           informed=min(informed),price=opt["net100"]-safe["net100"]))
    require(seen==4096,"enumeration")
    return result


def certify(domain,rows,local,pooled,certificates):
    result = policies(rows)
    last = F(0)
    for b,(proof,best) in enumerate(zip(certificates,result,strict=True)):
        value = confirm(rows,b,proof)
        require(0<=best["protected"]["net100"]<=best["fixed"]["net100"]<=value<=best["informed"]
                and value>=last,"order")
        best["mixed"] = str(value)
        distribution = lottery(list(map(fraction,proof["x"])),b)
        floor = min(sum(row[i] for i in mask) for row in rows for w,mask in distribution)
        best["realized_worst"] = floor
        best["parts"] = len(distribution)
        last = value
    gains = list(map(sum,rows))
    return dict(domain=domain,local=local,pooled=pooled,required=pooled-local,
                open_range=[min(gains),max(gains)],
                best_case=max(sum(max(0,t) for t in row) for row in rows),filters=result)


def main(folder):
    data = json.loads((BASE/"edge_proofs.json").read_bytes())
    require(set(data)==set(PINS),"coverage")
    return dict(source=SOURCE,edges=ARCS,results=[certify(d,*load(folder,d),data[d]) for d in PINS])


if __name__=="__main__":
    print(encode(main(sys.argv[1])).decode())
