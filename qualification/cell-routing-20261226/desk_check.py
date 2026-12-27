"""Check fixed Hepta observations, executions and validation work without importing producer code."""
from collections import Counter,defaultdict
from hashlib import sha256
from itertools import permutations,product
import json
from pathlib import Path
import sys

REVISION = "02efcff2e3a9ce37b68ad48e409a76ad2d477bcc"
PIN = {
    "words": "18bd2268d4fe33dab782a765e246ca4795c46186b2236349c54897cf371cec04",
    "catalog": "7ab1b65279004ed2936392dc272faa03599c64f4791ef30a1ed4f64672061ab5",
    "teachers": "da0f96c4b544525461f9fb406e769d5021540c6a77c0c3b6192f8bba4edceeb9",
    "adjusted": "c055a66723e196d87e7e79c6a0c3e3d538d897f9b541c5fb1ac84724ff347551",
    "s": "897a6c2573697fe874b66f27e32491f4fe8b152519575fa31868208bbebf74e9",
    "q": "6fe55d6969e1897dd3bb8bebaf7f542974498cc3674a245c67388174d7d76316",
    "m": "b6a8ee6e414352fac8686e7b905baf5c5cc016ec68f8ae37b5287cfa33e9807f",
    "raw_policies": "410016474597b98a4e448eca47350b9e88ece55151941e92b6156cf88d6295c0",
    "rank_policies": "05ea183ee26c305befd88385db292145aa5d1648373968836d048280e41f47c6",
    "center_policies": "e541a0a3d9ec1f6b87664a5594a546bdfe103ae67788fdce719aaadc7b147e29",
    "raw_counts": "63251274a851f0270b751100976b73ce852b7818efd79bf42d8532d7d65635a3",
    "center_counts": "8550e14871022061fbf6d2b9d2f86390f942d5ee70a42febb74e58e2fc9e86c1",
    "rank_counts": "035c4c7e6a9013cb1d72ce1a6b5b05bcc95658ad44c8301b2a65abd2330853be",
    "witness": "73bbb3da834d15347bccbe8d64fe9c0f36c10d983761a18e2bf2e08b5b5d17b4",
    "verified": "526c5d4b61b790498ab2d4e153c183c958113342169abd33460f962a56683436"
}
MODES = ("raw","center","rank")
PANELS = ("train","length","novel")
PEERS = ("s","q","m")
PAIRS = list(permutations(range(5),2))


def require(condition,title):
    if not condition:
        raise ValueError(title)


def encode(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")


def digest(x):
    return sha256(encode(x)).hexdigest()


def load(root):
    seen = {}
    for key,pin in PIN.items():
        data = (root/("desk_"+key+".json")).read_bytes()
        require(sha256(data).hexdigest()==pin,key)
        seen[key] = json.loads(data)
    return seen


def need(j):
    return PAIRS[j%20][(j//20)%2]


def worlds(label):
    require(label in PANELS,"panel")
    train = label=="train"
    start = 6 if label=="novel" else 0
    for n in ([1,2] if train else [3,4]):
        for moves in permutations(range(4),n):
            for d,b,f in product(range(4 if train else 1),range(2),range(start,start+6)):
                shift = d if train else f%4
                path = []
                for t,op in enumerate((*moves,4)):
                    side = (b+t)%2
                    spare = (op+1+(shift+t)%4)%5
                    pair = (op,spare)[::1-2*side]
                    path.append(40*f+20*side+PAIRS.index(pair))
                require(tuple(map(need,path))==(*moves,4),"world decode")
                yield tuple(path)


def catalog(files):
    item = files["catalog"]
    cards = [(c,w[a+1],w[b+1]) for w in files["words"] for c in ("green","blue") for a,b in PAIRS]
    require(item["mission"]==PIN["words"] and item["cards"]==digest(cards) and
            len(set(cards))==len(cards)==480 and item["scale"]==65536,"catalog")
    result = {p:list(worlds(p)) for p in PANELS}
    for p,seq in result.items():
        require(len(set(seq))==len(seq),"unique")
        require(item["panels"][p]==dict(count=len(seq),first=len({t[0] for t in seq}),
                                        reached=len(set().union(*map(set,seq))),
                                        visible=sum(map(len,seq)),source=digest(seq)),"order")
    return result


def policy(values,mode):
    require(mode in MODES and len(values)==480 and
            all(len(r)==5 and r[0]==0 and all(type(v) is int and abs(v)<2**31 for v in r)
                for r in values),"observations")
    trains = list(zip(*values[:240],strict=True))
    sums = list(map(sum,trains))
    def score(j,v):
        if mode=="raw":
            return v
        if mode=="center":
            return v*240-sums[j]
        # Double rank with ties, no floating-point comparison.
        return sum((v>x)+(v>=x) for x in trains[j])
    return [max(range(5),key=lambda j:score(j,row[j])) for row in values]


def execute(path,table):
    state,amount = 43,0
    sequence,receipts = [],[]
    for t,j in enumerate(path):
        op = table[j]
        match = op==need(j)
        sequence.append(op)
        if op==4:
            return [path[:t+1],sequence,receipts,match,amount]
        require(type(op) is int and 0<=op<4,"invalid command")
        new = 1+(7+41*op+29*state)%997
        credit = 1+(state+23*op)%101
        receipts.append([op,state,new,credit,path[t+1] if match else None])
        if not match:
            return [path[:t+1],sequence,receipts,False,-1]
        state,amount = new,amount+credit
    raise ValueError("missing stop")


def summary(events):
    broken = [0]*5
    groups = [[0,0,0] for _ in range(6)]
    status = [0]*5
    for visited,commands,receipts,ok,_ in events:
        index = visited[0]//40%6
        if not ok:
            broken[len(commands)-1]+=1
        for j,n in enumerate((1,int(ok),len(receipts),int(not ok and commands[-1]==4),len(commands))):
            status[j]+=n
            if j<3:
                groups[index][j]+=n
    return dict(first_error=broken,groups=groups,totals=status)


def teachers(files,panels):
    left,right = files["teachers"],files["adjusted"]
    docs = {k:files[k] for k in PEERS}
    require(left["catalog"]==right["source"]==PIN["catalog"] and
            left["source"]==right["pinned"]==digest(docs),"teacher files")
    result = {}
    policies = {}
    for mode in MODES:
        tables = {k:policy(docs[k]["values"],mode) for k in PEERS}
        policies[mode] = tables
        proof = left if mode=="raw" else right["results"][mode]
        reports = proof["executed" if mode=="raw" else "reports"]
        patterns = {}
        for p,paths in panels.items():
            masks = [0]*len(paths)
            for j,k in enumerate(PEERS):
                rows = [execute(path,tables[k]) for path in paths]
                stats = summary(rows)
                wins = "".join(str(int(r[3])) for r in rows)
                for i,r in enumerate(rows):
                    masks[i] += int(r[3])<<j
                require(reports[k][p]==dict(stats,wins=wins,transcript=digest(rows)),"teacher execution")
            counts = Counter(masks)
            group = dict(patterns=[counts[m] for m in range(8)],
                         union=[sum(counts[m] for m in counts if m&k) for k in range(8)])
            require(group==proof["coverage"][p],"coverage")
            patterns[p] = group
        result[mode] = patterns
    require(right["policies"]==digest({m:policies[m] for m in MODES[1:]}),"calibration")
    positions = {}
    for k in PEERS:
        rows = [[p,i,execute(paths[i],policies["raw"][k])]
                for p,paths in panels.items() for i in range(0,len(paths),48)]
        turns = [[j,docs[k]["values"][j]] for p,i,event in rows for j in event[0]]
        item = left["live"][k]
        require(item["attempts"]==len(rows)==40 and item["transcript"]==digest(rows) and
                item["forward"]==len(turns),"uncached commands")
        # A replay uses the original quantized scores, not a second model execution.
        positions[k] = [len(rows),len(turns),digest(turns)==item["scores"]]
    return result,positions


def students(files):
    names,table = [],[]
    for m in MODES:
        for cohort,models in sorted(files[m+"_policies"].items()):
            for head,s in sorted(models.items()):
                require(len(s)==480 and set(s)<=set("01234"),"reader")
                names.append([m,cohort,head])
                table.append(list(map(int,s)))
    rec,check = files["witness"],files["verified"]
    require(len(names)==check["policy_count"]==168 and check["names"]==names and
            check["distinct"]==len(set(map(bytes,table)))==123 and
            rec["catalog"]==PIN["catalog"] and rec["inputs"]==digest([names,table]),"student set")
    return names,table


def replay(files,label,paths,names,table):
    receipts = [[] for _ in names]
    chain = sha256()
    sizes = []
    work = [0]*4
    for i,path in enumerate(paths):
        eq = {}
        for j,t in enumerate(table):
            event = execute(path,t)
            receipts[j].append(event)
            key = bytes(event[1])
            prev,ids = eq.setdefault(key,(event,[]))
            require(event==prev,"unshared states")
            ids.append(j)
            work[2]+=1
            work[3]+=len(event[2])
        for event,ids in eq.values():
            chain.update(encode([i,event,ids])+b"\n")
            work[0]+=1
            work[1]+=len(event[2])
        sizes.append(len(eq))
    target = files["witness"]["results"][label]
    require(target["totals"]==work and target["sizes"]==sizes and
            chain.hexdigest()==target["observations"],"execution partition")
    feedback = []
    counts = []
    outputs = {}
    for (mode,cohort,head),reader,rows in zip(names,table,receipts,strict=True):
        result = summary(rows)
        check = files[mode+"_counts"][cohort][head]
        cards = [sum(reader[j]==need(j) for j in range(s,s+40)) for s in range(0,480,40)]
        require(result==check[label] and cards==check["cards"],"student totals")
        counts.append(result["totals"][:3])
        bins = Counter(r[0][0] for r in rows if r[3])
        n = sum(bins.values())
        feedback.append([n,len(bins),n-len(bins),sum(v*(v-1)//2 for v in bins.values()),
                         max(bins.values(),default=0)])
        outputs[mode,cohort,head] = [(int(r[3]),len(r[2])) for r in rows]
    detail = dict(confirmed=work,width=[min(sizes),max(sizes)],feedback=feedback)
    require(target["cases"]==counts and files["verified"]["results"][label]==detail,"student record")
    return dict(totals=work,range=detail["width"],classes=dict(sorted(Counter(sizes).items())),
                transcript=chain.hexdigest(),feedback=digest(feedback)),outputs


def compare(outcomes):
    data = {}
    for mode in MODES:
        rows = {}
        for head in sorted({key[-1] for key in outcomes}):
            variants = {k:outcomes[mode,k,head] for k in "1234567"}
            def score(k):
                return sum(a for a,b in variants[k]),-sum(b for a,b in variants[k]),-int(k)
            best = [max(choices,key=score) for choices in ("124","356")]
            total,minus,_ = score("7")
            parts = []
            for k in best:
                changes = Counter(a-x for (a,b),(x,y) in zip(variants["7"],variants[k],strict=True))
                calls = sum(b-y for (a,b),(x,y) in zip(variants["7"],variants[k],strict=True))
                gain = changes[1]-changes[-1]
                parts.append([int(k),changes[1],changes[-1],calls,100*gain-calls])
            rows[head] = [total,-minus,*parts]
        data[mode] = rows
    return data


def audit(root):
    files = load(root)
    panels = catalog(files)
    coverage,online = teachers(files,panels)
    names,table = students(files)
    work,comparison = {},{}
    for p in PANELS[1:]:
        work[p],values = replay(files,p,panels[p],names,table)
        comparison[p] = compare(values)
    return dict(revision=REVISION,coverage=coverage,uncached=online,work=work,comparisons=comparison)


if __name__=="__main__":
    print(encode(audit(Path(sys.argv[1]))).decode())
