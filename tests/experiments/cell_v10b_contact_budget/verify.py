"""Enumerate actual label masks, independently price each frame and check all transitions."""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
OLD = HERE.parent/"cell_v10b_pipe_handoff"
spec = importlib.util.spec_from_file_location("reference",OLD/"verify.py")
ref = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ref)
FROZEN = ("69b8d87e9f09dc957f1677df24daf76494f1a9e847386180ecc74b250f85c918",
          "580dbf19b29e18b29d93befbef601565960ccbf32db58b7f9b9b8dd190041c4c",
          "9c0e8994b4bb2861510b86945e3dac8cf9704f39b3e65e65ceadc93f703795b1")
PROFILES = [(8399,8354),(8445,8354),(8446,8354),(12668,12531),(12669,12530),(12669,12531)]
STRATEGIES = ["pair","cheap","coverage","offline"]


def check(x,label):
    if not x:
        raise ValueError(label)


def groups(m):
    return tuple((m&x).bit_count() for x in (3,12,48))


def rates(m):
    return tuple((0,4223,8399)[n] for n in groups(m))


def mask(ids):
    v = sum(1<<i for i in ids)
    check(v<64 and v.bit_count()==len(ids),"distinct")
    return v


def plans(b,r,late=8399):
    # Explicit physical subsets, including upper rather than lower labels.
    # A two-label request to one site costs less than two separate requests.
    result = {}
    for x in range(64):
        if x.bit_count()*4177>r or sum(rates(x))>b:
            continue
        if any(fee>cap for fee,cap in zip(rates(x),(8399,4223,4300),strict=True)):
            continue
        future = {}
        for site in range(3):
            due = []
            for y in range(64):
                if y & ~(3<<(2*site)) or y&x or (x|y).bit_count()!=4:
                    continue
                if sum(rates(y))<=late:
                    due.append(sum(rates(x))+sum(rates(y)))
            if due:
                future[site] = min(due)
        result[x] = future
    return result


def frames(phase,k,site,views,prior,expected):
    out,calls,cpu,wall,logical = phase
    check(min(cpu,wall)>0 and calls[0]==["V",3,"",40,4+len(ref.wire(views[k]))],"role")
    check(calls[1]==["L",3,"",40,13 if k==32 else 7],"cost directory")
    selected = []
    total = 0
    for method,i,hex_tail,tx,rx in calls[2:]:
        args = bytes.fromhex(hex_tail)
        check(i in range(3) and (k==32 or i==site) and args[0]==9,"live supplier")
        if method=="S":
            check(len(args)==2 and args[1]//2==i and (tx,rx)==(42,4181),"single")
            selected.append(args[1])
        else:
            check(method=="D" and args==bytes([9]) and (tx,rx)==(41,8358),"pair")
            selected.extend((2*i,2*i+1))
        total += tx+rx
    delta = mask(selected)
    check(not prior&delta and sum(rates(delta))==total,"no duplicate")
    after = prior|delta
    check(mask(out[1])==after,"received")
    complete = after.bit_count()==4
    if complete:
        check(out[0]=="loaded" and out[2:]==expected["C"],"complete original child")
    else:
        check(out[0]==("pending" if k==32 else "late"),"pause")
    check(logical==156478+4177*after.bit_count()+16384*complete,"case storage")
    return after,total


def first_cost(mask):
    return sum(rates(mask))


def verify(args):
    _,views,_,expected = ref.original(args.experiments)
    recorded = defaultdict(dict)
    times = defaultdict(list)
    counts = Counter()
    for site,pin in enumerate(FROZEN):
        body = (args.records/f"{site}.json").read_bytes()
        check(args.records.resolve()!=HERE/"records" or sha256(body).hexdigest()==pin,"record")
        d = json.loads(body)
        for src in [HERE/"run.py",HERE/"contact.py",OLD/"consumer.py",OLD/"exercise.py",OLD/"pipes.py",
                    OLD.parent/"cell_v10b_recovery_io/repair.py"]:
            check(sha256(src.read_bytes()).hexdigest()==d["code"][src.name],"source")
        check(d["later"]==site and [v[0] for v in d["ready"]]==[3,0,1,2],"active services")
        seed = d["seed"]
        check(seed[:3]==[21,"P",["loaded",0,7,0,*expected["P"]]] and seed[4:6]==[37,156478],"seed")
        check(seed[3]==[["V",3,0,40,310],["L",3,0,40,6],["M",0,0,40,11451],["M",1,0,40,11451],
                        ["D",0,506,47,33968],["D",1,506,47,33968]],"seed framing")
        check(len(d["rows"])==24,"profile count")
        for b,r,policy,one,two,parent in d["rows"]:
            key = b,r,policy
            check(key not in recorded[site] and (b,r) in PROFILES and policy in STRATEGIES,"unique")
            x,f = frames(one,32,site,views,0,expected)
            z,h = frames(two,799,site,views,x,expected)
            done = z.bit_count()==4
            check(parent[:4]==[799,"P",["loaded",7,0,0,*expected["P"]],[["V",3,0,40,311]]],
                  "parent reopened")
            check(parent[5]==two[4] and parent[4]==37+z.bit_count()+done,"stable")
            charged = sum(a[-1]+a[-2] for a in one[1]+two[1]+parent[3])
            check(charged==f+h+1152,"views and availability")
            for frame in one[1]+two[1]+parent[3]:
                counts[frame[0]] += 1
            counts["all"] += charged
            counts["data"] += (f+h)
            counts["crs1"] += z.bit_count()*4177
            counts["loaded"] += done
            counts["unfinished"] += not done
            counts["pending_B"] += (not done)*z.bit_count()*4177
            times["first"].append(one[3])
            times["loaded" if done else "late"].append(two[3])
            times["parent"].append(parent[-1])
            recorded[site][key] = (x,done,f+h)
    print("first cap, carry cap, policy, first per-site choices, completions, data-frame totals, unfinished payload B")
    for b,r in PROFILES:
        feasible = plans(b,r)
        best = max(len(f) for f in feasible.values())
        clairvoyant = len(set().union(*(set(row) for row in feasible.values())))
        check(best==2+int(b>=12669 and r>=12531) and clairvoyant==2+int(b>=8446),"frontiers")
        for p in STRATEGIES:
            rows = [recorded[i][b,r,p] for i in range(3)]
            if p!="offline":
                check(len({x for x,_,_ in rows})==1,"same past selects same first slots")
            done = sum(s for _,s,_ in rows)
            if p=="coverage":
                opt = min((-len(v),max(v.values(),default=0),first_cost(k))
                          for k,v in feasible.items())
                check(done==best and (-done,max(f for _,s,f in rows if s),first_cost(rows[0][0]))==opt,"online optimum")
            if p=="offline":
                check(done==clairvoyant,"future coverage")
            for site,(x,success,price) in enumerate(rows):
                check(x in feasible and success==(site in feasible[x]),"feasible choice")
                check(price==feasible[x].get(site,first_cost(x)),"exact expenditure")
                if p=="offline":
                    check(price==min((v[site] for v in feasible.values() if site in v),default=0),
                          "least cost given future")
                if p in ("pair","cheap"):
                    poss = [k for k in feasible if p!="pair" or 1 not in groups(k)]
                    check((-x.bit_count(),first_cost(x))==min((-k.bit_count(),first_cost(k)) for k in poss),
                          "quantity and cost")
            discard = sum(x.bit_count()*4177 for x,s,_ in rows if not s)
            print(b,r,p,[groups(x) for x,_,_ in rows],done,[f for _,_,f in rows],discard)
    # Separate sensitivity calculation. These additional caps are modeled.
    checks = 0
    for b in (0,4222,4223,8398,8399,8445,8446,12621,12622,12668,12669):
        for r in (0,4176,4177,8353,8354,12530,12531):
            for end in (0,4222,4223,8398,8399):
                possible = plans(b,r,end)
                online = any(len(m)==3 for m in possible.values())
                ahead = len(set().union(*(set(m) for m in possible.values())))==3
                all_three = b>=12669 and r>=12531 and end>=4223
                advice = b>=8446 and r>=8354 and end>=8399
                check((online,ahead)==(all_three,all_three or advice),"all-source deadline")
                checks += 1
    print("independent threshold checks",checks)
    print("query totals excluding seed",dict(counts))
    print("wall median ms",[(k,len(v),round(median(v)/1e6,3)) for k,v in times.items()])


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--experiments",type=Path,default=ref.DEFAULT)
    parser.add_argument("--records",type=Path,default=HERE/"records")
    verify(parser.parse_args())
