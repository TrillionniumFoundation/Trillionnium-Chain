"""Independently price two complementary features with replicated source evidence."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations, product
import json
from pathlib import Path
import sys

SOURCE = "b96a72aaaf81f0392f546173c8ccea46cef9a498"
PINS = {
    "online_lock.json": "ef22373c54cc65a4729e82aeefb50a99350032fa3d00ae27916dc22d80e39f4f",
    "online_sessions_541.json": "855fd5062f6aaeb30a5de7271ce926c5a5669edd6e4534c8ddb721a882911463",
    "online_sessions_542.json": "c45762cd382ceb4c3d2138de54201cb197866dbeea6a6725874924144bdd5f66",
    "online_sessions_543.json": "971b060b33932297b9e571568cc13b51bbdfb89de159bc32d96a86ee7252dd8c",
    "online_sources.json": "ee0dcad3252c2833fbf3c1ad9ed9b1127c1f06058a10fe4e2cd958fa2e305ec9",
    "online_id.json": "5e611eec4b7e4bf6412ae572cad1a6d5b94b8735abaa8a0b997ca52896283596",
    "online_dev.json": "4b073f79492e46856f57f285a62765f3952b908e0c465622896736b617ddcab3",
    "online_long.json": "54eb9a0fe9c9c44722ba01eaeafa170d204e2bcf5947471bc8e5ceaf19b7fb11",
    "online_retry.json": "d579d7b8e12f31bf98a3cef71e099434789e372df832069ee880a455ac558963",
    "online_lattice.json": "45f073d18aa6bfd39d425b48417845190a95ecf10df61f815c6e48e06047d969"
}
SEEDS = (541,542,543)
PANELS = ("id","dev","long","retry")
WIDTHS = (1,4,16,64)
COORD = (1368,1369)
FIELDS = "tasks success match stopped steps calls attempts writes transient errors no_change duplicate bad_close outside".split()


def check(condition,why):
    if not condition:
        raise ValueError(why)


def encode(x):
    return json.dumps(x,sort_keys=True,separators=(",",":")).encode()


def source(folder):
    docs = {}
    for f,pin in PINS.items():
        blob = (folder/f).read_bytes()
        check(sha256(blob).hexdigest()==pin,"upstream bytes")
        docs[f[:-5]] = json.loads(blob)
    return docs


def validate(row):
    counts,bits,trace = row
    check(len(counts)==len(FIELDS) and all(type(v) is int and v>=0 for v in counts),"metrics")
    t,w,match,stop,steps,calls,tries,writes,failed,errors,noop,dup,close,out = counts
    check(t==stop==256 and match==w and w<=t and steps==calls+t+failed and
          tries==writes+failed and writes<=calls and errors==noop==dup==close==out==0,"executions")
    check(len(bits)==64 and len(trace)==64 and format(int(bits,16),"064x")==bits and int(bits,16).bit_count()==w and
          format(int(trace,16),"064x")==trace,"bitmap")
    return (w,calls,tries),int(bits,16)


def role(row):
    seed,kind,edits = row
    check(type(seed) is int and seed in SEEDS and kind=="pair","family")
    present = [k for k,d in edits]
    check(present==sorted(set(present)) and all(type(k) is int and k in COORD and
          type(v) is int and 0<v<2**48 for k,v in edits),"support")
    return seed,sum(1<<COORD.index(k) for k in present)


def lattice(docs):
    lock = docs["online_lock"]
    data = docs["online_lattice"]
    check(set(data["tests"])==set(PANELS) and len(data["choices"])==12,"scope")
    ids = {p:data["tests"][p]["ids"] for p in PANELS}
    check(ids["long"]==ids["retry"] and len(set(ids.values()))==3,"pairing")
    all_codes = set(data["choices"])
    known = {}
    table = {}
    for code,row in data["choices"].items():
        check(sha256(encode(row)).hexdigest()[:16]==code,"state name")
        seed,mask = role(row)
        check((seed,mask) not in known,"repeated role")
        known[seed,mask] = code
        if mask in (0,3):
            check(lock["models"][code]["state"]==row and
                  lock["models"][code]["affected"]==0,"state lock")
        for p,panel in data["tests"].items():
            host = docs["online_"+p]
            check(panel["ids"]==host["ids"] and host["fields"]==FIELDS and
                  set(panel["summary"])==all_codes,"trial contract")
            v = panel["summary"][code]
            if mask in (0,3):
                check(host["summary"][code]==v,"trace replay")
            rates,bits = validate(v)
            check(p=="retry" or v[0][8]==0,"only paired faults")
            check(table.setdefault(p,{}).setdefault(mask,(rates,bits))==(rates,bits),"seed mismatch")
    check(len(known)==len(SEEDS)*4,"complete")
    for seed in SEEDS:
        for i in (0,1):
            single = data["choices"][known[seed,1<<i]][2]
            check(single==[data["choices"][known[seed,3]][2][i]],"state identity")
    for p,rows in table.items():
        for a,b in combinations(range(4),2):
            if a&b==a:
                check(rows[a][1]&~rows[b][1]==0,"not nested")
        if p=="retry":
            check(all(rows[m][1]==table["long"][m][1] for m in range(4)),"same success ids")
    return known,{p:[rows[i][0] for i in range(4)] for p,rows in table.items()}


def counts(docs,known):
    ledger = docs["online_sources"]
    episodes = {}
    for seed in SEEDS:
        sessions = docs[f"online_sessions_{seed}"]
        for width in WIDTHS:
            log = sessions[f"active_{width}"]
            check(len(log)==8,"streams")
            for i,(m,passes,asked,sent,_,code) in enumerate(log):
                check(known[seed,3]==code,"full output")
                state = dict(docs["online_lock"]["models"][code]["state"][2])
                entries = ledger[f"{seed}_{width}_{i}"]
                check(len(entries)==64,"slots")
                seen = Counter()
                bitmap = 0
                for j,update in enumerate(entries):
                    if not update:
                        check(update==[],"empty payload")
                        continue
                    check(len(update)==1,"single coordinate")
                    k,v = update[0]
                    check(type(k) is type(v) is int and state.get(k)==v,"qualified bound")
                    seen[k] += 1
                    bitmap |= 1<<j
                check(set(seen)==set(COORD) and int(asked,16)==int(sent,16)==bitmap and
                      (int(passes,16)^bitmap)==(1<<64)-1,"slot matching")
                for field in ("queries","proposals","coords"):
                    check(m[docs["online_lock"]["metrics"].index(field)]==bitmap.bit_count(),"event sum")
                size = tuple(seen[k] for k in COORD)
                check(episodes.setdefault((width,i),size)==size,"seed multiplicity")
    check(len(ledger)==len(episodes)*len(SEEDS),"extra slots")
    return episodes


def gains(rates,call=F(0),attempt=F(0)):
    def value(row):
        return row[0]-call*row[1]-attempt*row[2]
    return tuple(value(row)-value(rates[0]) for row in rates)


def allocation(v,n,m):
    _,a,b,t = v
    c = t-a-b
    # Total share by role. Divide by its multiplicity for each exchangeable source.
    random = a+c*F(m,n+m)
    grouped = a+c*F(1,2)
    leave = [t-b if n==1 else 0,t-a if m==1 else 0]
    return dict(random=[random,t-random],grouped=[grouped,t-grouped],exit=leave)


def deficit(v,n,m,x):
    _,a,b,t = map(F,v)
    x = F(x)
    y = t-x
    return max(0,a-x/n,b-y/m,t-x/n-y/m)


def radius(v,n,m):
    """Minimum worst coalition shortfall among all nonnegative efficient payments."""
    check(n>0 and m>0 and v[0]==0 and v[3]>=0,"game")
    _,a,b,t = map(F,v)
    lines = [(F(0),F(0)),(-F(1,n),a),(F(1,m),b-t/m),(F(1,m)-F(1,n),t-t/m)]
    candidates = {F(0),t}
    for (p,q),(r,s) in combinations(lines,2):
        if p!=r:
            x = (s-q)/(p-r)
            if 0<=x<=t:
                candidates.add(x)
    return min((deficit((0,a,b,t),n,m,x),x) for x in candidates)


def survive(v,n,m,drop=F(1,2)):
    # Scenario, not a fitted outage frequency.
    u,w = 1-drop**n,1-drop**m
    return u*w,u*(1-w)*v[1]+(1-u)*w*v[2]+u*w*v[3]


def tariff(rates):
    # Range of one price (the other set to zero) where the full set weakly wins.
    bounds = []
    for j in (1,2):
        lo,hi = F(0),None
        for z in range(3):
            cost = rates[3][j]-rates[z][j]
            gain = rates[3][0]-rates[z][0]
            if cost>0:
                x = F(gain,cost)
                hi = min(x,hi) if hi is not None else x
            elif cost<0:
                lo = max(lo,F(gain,cost))
            else:
                check(gain>=0,"equal cost")
        check(lo==0 and (hi is None or lo<=hi),"nonempty")
        bounds.append(hi)
    return bounds


def price(v,n,m):
    a = allocation(v,n,m)
    loss,x = radius(v,n,m)
    check(sum(a["random"])==sum(a["grouped"])==v[3],"budget")
    return dict(**a,min_gap=loss,first_at_min=x,
                random_gap=deficit(v,n,m,a["random"][0]),
                grouped_gap=deficit(v,n,m,a["grouped"][0]),
                half_loss_scenario=list(survive(v,n,m)))


def analyze(docs):
    known,rates = lattice(docs)
    counts_by_stream = counts(docs,known)
    types = sorted(set(counts_by_stream.values()))
    out = {}
    for panel,z in rates.items():
        v = gains(z)
        r = {f"{n}_{m}":price(v,n,m) for n,m in types}
        groups = {}
        for width in WIDTHS:
            rows = [r["%d_%d"%counts_by_stream[width,j]] for j in range(8)]
            groups[width] = dict(no_core=sum(a["min_gap"]>0 for a in rows),
                                 exit_totals=[sum(a["exit"]) for a in rows],
                                 maximal_gap=max(a["min_gap"] for a in rows),
                                 minimal_gap=min(a["min_gap"] for a in rows))
        out[panel] = dict(rates=z,values=v,interaction=v[3]-v[1]-v[2],
                          full_price_ceiling=tariff(z),groups=groups,classes=r)
    return dict(frozen=SOURCE,streams=[[w,i,*counts_by_stream[w,i]] for w,i in sorted(counts_by_stream)],
                panels=out)


def render(output):
    return json.dumps(output,sort_keys=True,default=str,separators=(",",":"))


if __name__=="__main__":
    print(render(analyze(source(Path(sys.argv[1])))))
