"""Independent arithmetic re-execution on frozen external choices and simple controls."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha1
from pathlib import Path
import json
import re
import sys

from calc_outcome import DEC,PIN,encode,files,locked,numeric,origin,perform,require,slots

PIN_RESULT = "6b5495381b6a506e685b531be7ec383b1287ca551b327a358df7d49c21a4d9e7"
ARMS = ("nearest","write","single","linear","residual","human","shared","vote")
PLAIN = ("first","sum","difference","product","ratio")


def simple(body):
    numbers = [numeric(x) for x in re.findall(DEC,body)]
    if len(numbers)<2:
        return len(numbers),[None]*5
    a,b = numbers[:2]
    values = [a,a+b,abs(a-b),a*b,max(a,b)/min(a,b) if min(a,b) else None]
    return len(numbers),[str(v) if v is not None else None for v in values]


def summarize(z,other):
    return [sum(z),sum(x>y for x,y in zip(z,other,strict=True)),sum(x<y for x,y in zip(z,other,strict=True))]


def chosen(records,j,plan,cache,terms,truth):
    picks,short,broad = plan
    require(len(picks)==8 and len(short)<=5 and len(broad)<=21 and len(set(broad))==len(broad))
    require(broad[:len(short)]==short and len(broad)-len(short)<=16)
    require(len({i%4 if i>=0 else -1 for i in short})==len(short))
    require((short[0] if short else None)==picks[0])
    require(picks[5]==next((i for i in short if i<0),None) and picks[6]==next((i for i in short if i>=0),None))
    require(all(i in short or i is None and not short for i in picks[:5]))
    require(picks[7] in broad or not broad and picks[7] is None)
    outcomes = {}
    unique = {}
    for k in broad:
        require(type(k) is int and -7473<=k<1154,"source range")
        if k not in cache:
            cache[k] = origin(records,k)
        n,program = cache[k]
        require(n==len(terms),"width")
        key = encode(program)
        if key not in unique:
            value,log = perform(program,terms)
            unique[key] = (int(value==truth),len(log))
        outcomes[k] = unique[key]
    actions = {a:outcomes.get(i,(0,0)) for a,i in zip(ARMS,picks,strict=True)}
    actions["oracle5"] = (int(any(outcomes[i][0] for i in short)),0)
    actions["oracle_union"] = (int(any(outcomes[i][0] for i in broad)),0)
    return actions,len(unique)


def replay(root,base,path,folder):
    receipt = locked(base/"calc_transfer.json",PIN_RESULT)
    source = files(root,locked(base/"calc_sources.json",PIN["calc_sources"]))
    raw = path.read_bytes()
    require(sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==receipt["source"])
    dataset = json.loads(raw,parse_float=str)
    require(len(dataset)==len({a["Body"] for a in dataset})==1000)
    truths = [str(F(a["Answer"])) for a in dataset]
    got = {}
    cache = {}
    for name,h in receipt["sealed"].items():
        plans = locked(folder/(name+".json"),h)
        checks,counts = [],[]
        for j,(entry,plan) in enumerate(zip(dataset,plans,strict=True)):
            query = entry["Body"]+(" "+entry["Question"] if name=="full" else "")
            record,n = chosen(source,j,plan,cache,slots({"question":query}),truths[j])
            checks.append(record)
            counts.append(n)
        require(sum(counts)==receipt[name]["unique_programs"] and max(counts)==receipt[name]["peak"])
        success = {k:[t[k][0] for t in checks] for k in checks[0]}
        for k,row in receipt[name]["methods"].items():
            require([row["correct"],row["new"],row["lost"]]==summarize(success[k],success["nearest"]))
            if k in ARMS:
                require(row["calls"]==sum(v[k][1] for v in checks))
                require(row["attempts"]==sum(v[k][1]>0 for v in checks))
        got[name] = success
    return dataset,truths,got,len(cache)


def report(root,base,path,folder):
    data,truths,got,n = replay(root,base,path,folder)
    result = got["full"]
    plain = [simple(r["Body"]) for r in data]
    groups = {"all":range(len(data)),"two":[],"three":[],"other":[]}
    for j,(width,_) in enumerate(plain):
        groups[{2:"two",3:"three"}.get(width,"other")].append(j)
    outputs = {name:[int(row[i]==t) for (_,row),t in zip(plain,truths,strict=True)] for i,name in enumerate(PLAIN)}
    stats = {}
    for key,ids in groups.items():
        table = {k:sum(v[i] for i in ids) for k,v in (outputs|result).items()}
        stats[key] = dict(n=len(ids),scores=table,uniform=str(F(sum(table[k] for k in PLAIN[1:]),4)))
    miss = {name:sum(a and not b for a,b in zip(ok,result["oracle_union"],strict=True)) for name,ok in outputs.items()}
    additions = [int(any(outputs[k][j] for k in PLAIN[1:])) for j in range(len(data))]
    together = sum(a or b for a,b in zip(additions,result["oracle_union"],strict=True))
    return dict(sources=n,panels=stats,vs_write={k:summarize(v,result["write"]) for k,v in (outputs|result).items()},
            out_of_pool=miss,any_arithmetic=sum(additions),union_if_oracle=together,
            full_vs_body={k:summarize(result[k],got["body"][k]) for k in ARMS},
            simple_stronger=max(stats["all"]["scores"][k] for k in PLAIN)>sum(result["write"]),
            settlement=False,production=False)


if __name__=="__main__":
    print(encode(report(*map(Path,sys.argv[1:]))).decode())
