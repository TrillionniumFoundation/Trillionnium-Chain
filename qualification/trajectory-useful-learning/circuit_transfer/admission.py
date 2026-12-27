"""Receipt-only selection with delayed feedback. No Hepta module imports or raw traces."""
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys

NAMES = ("local","pool","vote","clean","strict","double","agree","empty","exact")
TEACHERS = ("claude","gpt","mini","o4")
AREAS = ("airline","retail","mms_issue","mobile_data_issue","service_issue")
PIN = "98983e411f2154e030bada163794bc8c85095202a69bb2ed34b259ce6fc1a3c2"


def check(x):
    if not x:
        raise ValueError("invalid admission panel")


@dataclass(frozen=True)
class Event:
    domain: str
    owner: int
    tick: int
    kind: int
    key: tuple
    upper: int
    hits: tuple
    different: int

    def value(self,k,drop=None):
        code = self.hits[0 if drop is None else drop+1]
        hit = (code>>k)&1
        base = code&1
        return hit,hit*(1-base),base*(1-hit)


def parse(panel):
    check(panel["methods"]==list(NAMES))
    check(set(panel["events"])=={d+"/"+n for d in AREAS for n in TEACHERS})
    result = []
    for name,lines in panel["events"].items():
        domain,teacher = name.split("/")
        i = TEACHERS.index(teacher)
        for t,g,x,upper,h,delta,*exits in lines:
            check(len(exits)==3 and all(type(a) is int and 0<=a<1<<len(NAMES) for a in [h,delta,*exits]))
            check(type(t) is int and 0<=t<=3 and type(g) is int and g in (0,1,2))
            check(len(x)==12 and all(type(a) is int and 0<=a<=3 for a in x))
            check(x[1]<=x[0]<=1 and x[3]<=x[2] and x[4]<=x[2] and x[5]<=2 and max(x[6:])<=1)
            check(upper in (0,1) and upper>=int(h!=0) and not delta&1)
            check(all((v&1)==(h&1) for v in exits))
            check(all(((h>>k)&1)==(h&1) if not (delta>>k)&1 else not ((h>>k)&1 and h&1)
                      for k in range(len(NAMES))))
            exits.insert(i,h)
            result.append(Event(domain,i,t,g,tuple(x),upper,(h,*exits),delta))
    return result


def bucket(e,scope,scale):
    tag = {"local":(e.domain,e.owner),"domain":(e.domain,),"all":()}[scope]
    k = e.key
    flags = (k[0],k[7],int(k[5]==1),k[8],k[9])
    return tag+{"none":(),"five":flags,"full":k}[scale]


def gain(e,k,drop=None):
    _,up,down = e.value(k,drop)
    return up-2*down


def online(events,scope="domain",scale="five"):
    counts = defaultdict(lambda:[0]*len(NAMES))
    pending = defaultdict(list)
    for i,e in enumerate(events):
        pending[e.tick].append((i,e))
    out = [None]*len(events)
    for day,blocks in sorted(pending.items()):
        # Commit choices for everyone in this round before reading their outcomes.
        for i,e in blocks:
            values = counts[bucket(e,scope,scale)]
            out[i] = max(range(len(NAMES)),key=values.__getitem__)
        for _,e in blocks:
            values = counts[bucket(e,scope,scale)]
            for k in range(len(NAMES)):
                values[k] += gain(e,k)
    return out


def evaluate(events,ids):
    v = [0]*8
    for e,k in zip(events,ids,strict=True):
        right,up,down = e.value(k)
        next_row = [1,e.hits[0]&1,right,up,down,up-2*down,int(k!=0),(e.different>>k)&1]
        v = [a+b for a,b in zip(v,next_row,strict=True)]
    check(v[2]-v[1]==v[3]-v[4] and v[3]+v[4]<=v[7]<=v[6]<=v[0])
    return v


def summarize(events,ids):
    separated = defaultdict(lambda:([],[]))
    for e,k in zip(events,ids,strict=True):
        for g in ("all",e.domain,"repeat" if not e.kind else "first",*(("unseen",) if e.kind==2 else ())):
            a,b = separated[g]
            a.append(e)
            b.append(k)
    return {g:evaluate(*v) for g,v in separated.items()}


def upper(events,scope,scale):
    groups = defaultdict(list)
    for e in events:
        groups[bucket(e,scope,scale)].append(e)
    totals = [0]*4
    for v in groups.values():
        utilities = []
        for k in range(len(NAMES)):
            score = [sum(gain(e,k,j) for e in v) for j in (None,0,1,2,3)]
            win = sum(e.value(k)[1] for e in v)
            loss = sum(e.value(k)[2] for e in v)
            check(score[0]==win-2*loss)
            utilities.append([score[0],min(score),0 if loss else win,win-loss])
        totals = [old+max(col) for old,col in zip(totals,zip(*utilities,strict=True),strict=True)]
    return [len(groups),*totals]


def study(events):
    fixed = {n:evaluate(events,[k]*len(events)) for k,n in enumerate(NAMES)}
    without = {n:[sum(e.value(k,j)[0] for e in events) for j in range(4)] for k,n in enumerate(NAMES)}
    rows,limits = {},{}
    for scope in ("local","domain","all"):
        for scale in ("none","five","full"):
            label = scope+"/"+scale
            ids = online(events,scope,scale)
            rows[label] = summarize(events,ids)
            limits[label] = upper(events,scope,scale)
            check(rows[label]["all"][5]<=limits[label][1])
    primary = rows["domain/five"]
    eligible = primary["all"][5]>0 and all(primary[d][5]>=0 for d in AREAS)
    return dict(fixed=fixed,without=without,online=rows,limits=limits,pass_panel=eligible,settlement=False)


def run(path):
    b = Path(path).read_bytes()
    check(sha256(b).hexdigest()==PIN)
    return study(parse(json.loads(b)))


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1]),sort_keys=True,separators=(",",":")))
