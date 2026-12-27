"""Independently derive and execute arithmetic programs in the frozen public batches."""
from fractions import Fraction
from hashlib import sha1, sha256
from itertools import combinations
from pathlib import Path
import ast
import json
import re
import sys

PIN = {"calc_sources":"e88edd7c449d17b9f35bd3406279e04adac3dcfac5167538d9b1ffcce98c7208",
       "calc_stream":"a759543f07d21178459f538f7209ee9207d0646228f916b90211ad4f074c3a3f",
       "calc_sdk":"55f5af1c7fc124359d4e312f4caa6d237981037fa7e29f3d7d237aa8f6efbc22"}
KEYS = ("6b_finetuning","6b_verification","175b_finetuning","175b_verification")
ARMS = ("local","shared","human","combined","modal","silent","drop1","drop2","drop3")
SIZE = 1318
WORDS = dict(zip("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split(),range(21),strict=True))
WORDS.update(zip("thirty forty fifty sixty seventy eighty ninety".split(),range(30,100,10),strict=True))
WORDS.update(twice=2,double=2,triple=3,dozen=12,half=2,quarter=4)
DEC = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?"
CONST = {0,1,2,3,4,5,7,10,12,24,30,52,60,100,365,1000}


def require(ok,reason="invalid record"):
    if not ok:
        raise ValueError(reason)


def encode(x):
    return json.dumps(x,sort_keys=True,separators=(",",":")).encode("ascii")


def locked(path,expected):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest()==expected,"receipt mismatch")
    return json.loads(raw)


def files(root,manifest):
    loaded = {}
    for rel,h,length in manifest["files"]:
        path = root/Path(rel).name
        data = path.read_bytes()
        require(length==len(data) and sha1(b"blob %d\0"%length+data).hexdigest()==h,"dataset")
        loaded[path.stem] = [json.loads(x) for x in data.splitlines()]
    require([len(loaded[k]) for k in ("train","test","example_model_solutions")]==[7473,1319,1319])
    return loaded


def numeric(s):
    t = s.strip()
    require(len(t)<=18 and re.fullmatch("-?"+DEC,t),"number")
    return Fraction(t.replace(",",""))


def target(row):
    body,marker,tail = row["answer"].rpartition("####")
    require(body and marker,"label")
    return numeric(tail)


def slots(row):
    return [Fraction(WORDS[w]) if w in WORDS else numeric(w)
            for w in re.findall(DEC+r"|[a-z]+",row["question"].lower()) if w in WORDS or w[0].isdigit()]


def step(op,a,b):
    if op=="+":
        v = a+b
    elif op=="-":
        v = a-b
    elif op=="*":
        v = a*b
    elif op=="/":
        if b==0:
            return None
        v = a/b
    else:
        raise ValueError("operator")
    return v if max(v.numerator.bit_length(),v.denominator.bit_length())<=128 else None


def perform(plan,x):
    require(type(plan) is list and 1<=len(plan)<=64,"size")
    y,log = [],[]
    def read(pair):
        tag,i = pair
        require(type(i) is int,"index")
        if tag=="c":
            require(i in CONST,"constant")
            return Fraction(i)
        require(tag in ("r","x"),"reference")
        seq = x if tag=="x" else y
        require(0<=i<len(seq),"bounds")
        return seq[i]
    for op,left,right in plan:
        a,b = read(left),read(right)
        v = step(op,a,b)
        log.append([op,str(a),str(b),"invalid" if v is None else str(v)])
        if v is None:
            return None,log
        y.append(v)
    return str(y[-1]),log


def derive(text,values,label):
    """Use an expression tree with token indexing. Never evaluate source text as code."""
    known = {n:["x",values.index(n)] for n in set(values)}
    ops = {ast.Add:"+",ast.Sub:"-",ast.Mult:"*",ast.Div:"/"}
    plan = []
    clauses = re.findall(r"<<([^<>]+)>>",text)
    require(0<len(clauses)<=64 and len(clauses)==text.count("<<")==text.count(">>"),"clauses")
    def leaf(n):
        require(n in known or n in CONST,"unbound")
        return n,(known[n] if n in known else ["c",int(n)])
    for clause in clauses:
        expr,sep,rhs = clause.partition("=")
        require(sep and re.fullmatch(r"[0-9.,+*/()\s-]+",expr) and not re.search(r"[0-9,.]\s+[0-9,.]",expr),"syntax")
        expr = "".join(expr.split())
        require(len(expr)<=160,"length")
        numbers = {}
        def name(match):
            key = "v"+str(len(numbers))
            numbers[key] = numeric(match[0])
            return key
        parsed = ast.parse(re.sub(DEC,name,expr),mode="eval")
        def visit(node):
            if isinstance(node,ast.Name):
                return leaf(numbers[node.id])
            if isinstance(node,ast.UnaryOp):
                require(isinstance(node.op,ast.USub) and isinstance(node.operand,ast.Name),"sign")
                return leaf(-numbers[node.operand.id])
            require(isinstance(node,ast.BinOp) and type(node.op) in ops,"expression")
            op = ops[type(node.op)]
            a,i = visit(node.left)
            b,j = visit(node.right)
            z = step(op,a,b)
            require(z is not None and len(plan)<64,"operation")
            plan.append([op,i,j])
            return z,["r",len(plan)-1]
        got,ref = visit(parsed.body)
        require(ref[0]=="r" and got==numeric(rhs),"result")
        known[got] = ref
    require(got==label,"source target")
    kept = {}
    used = set()
    def retain(i):
        if i in kept:
            return
        kept[i] = plan[i]
        for tag,k in plan[i][1:]:
            if tag=="r":
                retain(k)
            if tag=="x":
                used.add(k)
    retain(len(plan)-1)
    require(len(used)>=2,"inputs")
    positions = {i:n for n,i in enumerate(sorted(kept))}
    def move(t):
        return ["r",positions[t[1]]] if t[0]=="r" else t
    return [[plan[i][0],move(plan[i][1]),move(plan[i][2])] for i in positions]


def origin(data,k):
    if k<0:
        row = data["train"][k]
        text = row["answer"]
    else:
        row = data["test"][k+1]
        history = data["example_model_solutions"][k+1]
        require(row["question"]==history["question"],"pair")
        text,marker,end = history[KEYS[k%4]]["solution"].rpartition("A:")
        require(marker and numeric(end)==target(row),"teacher answer")
    x = slots(row)
    plan = derive(text,x,target(row))
    require(perform(plan,x)[0]==str(target(row)),"source execution")
    return len(x),plan


def allowed(j,arm,k,owner):
    require(type(k) is int and type(owner) is int and arm in ARMS and arm!="silent","source")
    if k<0:
        require(k>=-7473 and owner==-1 and arm in ("human","combined"),"manual")
    else:
        require(k*8//SIZE<j*8//SIZE and k%4==owner and arm!="human","order")
        if arm=="local":
            require(owner==j%4,"local")
        if arm.startswith("drop"):
            require(owner!=(j+int(arm[-1]))%4,"exit")


def sumrows(rows):
    return {a:[sum(v) for v in zip(*(row[a] for row in rows),strict=True)] for a in ARMS}


def subset(rows,who):
    return [v for j,v in enumerate(rows) if j%4==who]


def checked(root,seals,base):
    m,r,sdk = (locked(base/(n+".json"),h) for n,h in PIN.items())
    data = files(root,m)
    rows,cache = [],{}
    require(len(r["rounds"])==len(sdk["batch_receipts"])==8)
    for b,summary in enumerate(r["rounds"]):
        batch = locked(seals/("batch%d.json"%b),summary["seal"])
        require([i for i,_ in batch]==[j for j in range(SIZE) if 8*j//SIZE==b],"sequence")
        sdk_rows = []
        start = len(rows)
        for j,arms in batch:
            x = slots(data["test"][j+1])
            truth = str(target(data["test"][j+1]))
            scores = {}
            for arm,offer in zip(ARMS,arms,strict=True):
                if offer is None:
                    scores[arm] = [1,0,0,0,0,0]
                    continue
                k,who,plan,count,end = offer
                allowed(j,arm,k,who)
                if k not in cache:
                    cache[k] = origin(data,k)
                require(encode([len(x),plan])==encode(cache[k]),"wrong source binding")
                final,trace = perform(plan,x)
                require(type(count) is int and count==len(trace) and end==final,"target execution")
                scores[arm] = [1,1,int(final is not None),int(final==truth),count,int(who>=0 and who!=j%4)]
                if arm in ARMS[:4]:
                    sdk_rows.append([j,arm,final,trace])
            rows.append(scores)
        require(sumrows(rows[start:])==summary["scores"],"batch totals")
        require(sha256(encode(sdk_rows)).hexdigest()==sdk["batch_receipts"][b],"SDK calls")
    total = sumrows(rows)
    require(total==r["total"] and [sumrows(subset(rows,i)) for i in range(4)]==r["receivers"],"totals")
    require({k:total[k][:5] for k in ARMS[:4]}==sdk["counts"],"SDK totals")
    require([sum(total[k][i] for k in ARMS[:4]) for i in (1,4)]==[sdk["runners"],sdk["commands"]])
    return rows,dict(manual=sum(k<0 for k in cache),model=[sum(k>=0 and k%4==i for k in cache) for i in range(4)])


def delta(rows,a,b):
    # Changing from b to a.
    return [sum((r[a][3],r[b][3])==pair for r in rows) for pair in [(1,0),(0,1)]] + [
           sum(r[a][4]-r[b][4] for r in rows)]


def price(pairs):
    """Intersect half-lines gain_i >= cost_i * price with the nonnegative axis."""
    low,high = Fraction(0),None
    for gain,extra in pairs:
        if extra>0:
            limit = Fraction(gain,extra)
            high = limit if high is None else min(high,limit)
        elif extra<0:
            low = max(low,Fraction(gain,extra))
        elif gain<0:
            return None
    if high is not None and low>high:
        return None
    return [str(low),str(high) if high is not None else "inf"]


def intervals(total,arms):
    return {a:price([(total[a][3]-total[b][3],total[a][4]-total[b][4]) for b in arms]) for a in arms}


def detail(rows):
    total = sumrows(rows)
    receivers = [subset(rows,i) for i in range(4)]
    contrasts = {}
    for a,b in (("shared","local"),("shared","modal"),("shared","human"),("combined","human")):
        changes = [delta(group,a,b) for group in receivers]
        overall = delta(rows,a,b)
        contrasts[a+"-"+b] = dict(change=overall,by_owner=changes,
             break_even=price([(overall[0]-overall[1],overall[2])]),
             all_owners=price([(u-v,w) for u,v,w in changes]))
    dropped = []
    for k in range(4):
        d = [delta(group,"shared","drop%d"%((k-i)%4)) if i!=k else [0,0,0]
             for i,group in enumerate(receivers)]
        u,v,w = map(sum,zip(*d,strict=True))
        dropped.append(dict(supplier=k,with_minus_without=[u,v,w],by_owner=d,
                       without=[total["shared"][3]-u+v,total["shared"][4]-w],
                       all_owners=price([(a-b,c) for a,b,c in d])))
    return dict(scores=total,contrasts=contrasts,withdrawals=dropped,
                optimal=intervals(total,ARMS[:6]),models_only=intervals(total,("local","shared","modal","silent")))


def report(root,seals,base):
    rows,used = checked(root,seals,base)
    return detail(rows)|dict(unique_sources=used,sdk_matches=8,production=False,settlement=False)


if __name__=="__main__":
    print(encode(report(*map(Path,sys.argv[1:]))).decode())
