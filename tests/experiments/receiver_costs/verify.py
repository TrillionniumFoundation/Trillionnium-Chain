"""Check every stage counter, matched run and nested native commit interval."""
from collections import defaultdict
import json
from statistics import median
from reproduce import HERE, EARLIER, FILES, check, inputs

ORDER = [(0,1,3,2), (1,2,0,3), (2,3,1,0), (3,0,2,1),
         (1,2,0,3), (3,0,2,1), (0,1,3,2), (2,3,1,0)]
STAGES = ["decode", "admit", "activate", "query", "check", "oracle"]
ARMS = ["w1q1", "w1q8", "w2q1", "w2q8"]


def match(obj):
    n = obj["batch"]
    check(n in (64,256), "batch")
    baseline = json.loads((EARLIER/f"trace-{n}.json").read_bytes())
    check(obj["ids"] == baseline["ids"] and obj["sizes"] == baseline["sizes"], "packet IDs")
    return n


def account(rows, q):
    check(len(rows) == 16 and q in (1,8), "trial length")
    for h,row in enumerate(rows,1):
        check(len(row) == 20 and all(type(x) is int and x>=0 for x in row), "row")
        check(min(row[2:6])>0 and (h<=6 or min(row[6:8])>0), "missing time")
        queries = q if h>=7 else 0
        check(row[12:] == [2*int(h>1),700*(h-1),1,350*h,queries,350*h*queries,
                           h*queries,queries], "history reads")
    totals = list(map(sum,zip(*rows)))
    result = {"link_queries": sum(totals[12:18:2]), "projected_bytes": sum(totals[13:18:2]),
              "query_ancestry": totals[18], "query_bodies": totals[19]}
    for j,clock in enumerate(("wall","cpu")):
        result["path_"+clock] = sum(totals[j:10:2])
        result["with_oracle_"+clock] = sum(totals[j:12:2])
        for i,name in enumerate(STAGES):
            result[name+"_"+clock] = totals[2*i+j]
        result["populated_admit_"+clock] = sum(row[2+j] for row in rows[:10])
        result["empty_admit_"+clock] = sum(row[2+j] for row in rows[10:])
    return result


def paired(before, after, key):
    ratios = [b[key]/a[key] for b,a in zip(before,after)]
    return dict(median=round(median(ratios),5), lower=round(min(ratios),5),
                upper=round(max(ratios),5), faster=sum(r>1 for r in ratios))


def collect(files):
    by = defaultdict(list)
    for i, obj in enumerate(files):
        check(match(obj) == (64 if i<2 else 256) and obj["part"] == 1+i%2, "file order")
        check(len(obj["trials"]) == 16, "trials per file")
        for j,(r,w,q,trial) in enumerate(obj["trials"]):
            check(r == i%2*4+j//4+1 and w in (1,2) and q in (1,8), "rotation")
            name = f"w{w}q{q}"
            check(name == ARMS[ORDER[r-1][j%4]], "arm")
            check(trial["confirmed"] == obj["batch"]*10, "total")
            by[obj["batch"],name].append(account(trial["rows"],q))
    out = {}
    for n in (64,256):
        arms = {arm:by[n,arm] for arm in ARMS}
        summary = {}
        for arm, rows in arms.items():
            check(len(rows)==8, "arm coverage")
            summary[arm] = {k:median(x[k] for x in rows) for k in rows[0]}
        pairs = {}
        for before,after in [(1,0),(3,2),(0,2),(1,3),(1,2)]:
            p, q = ARMS[before], ARMS[after]
            stages = ["path_wall","path_cpu","with_oracle_wall","with_oracle_cpu"]
            if p[-1]!=q[-1]:
                stages.extend(("query_wall","query_cpu"))
            if p[1]!=q[1]:
                stages.extend(("admit_wall","admit_cpu","populated_admit_wall","empty_admit_wall"))
            pairs[p+"_to_"+q] = {k:paired(arms[p],arms[q],k) for k in stages}
        out[str(n)] = {"median_ns_or_counts":summary,"matched_ratios":pairs}
    return out


def diagnostic(sample, auth, n):
    before, after, times, confirmed = sample
    check(confirmed == 10*n and len(times)==12 and min(times)>0, "diagnostic")
    diff = {}
    for section in ("stages","commit"):
        base = before[section]
        later = after[section]
        check(base.keys() == later.keys(), "interval labels")
        for label,(count,wall) in later.items():
            old_count,old_wall = base[label]
            check(old_count <= count and old_wall <= wall, "monotone snapshots")
            diff[label] = count-old_count, wall-old_wall
    check(diff["reorg_step"] == diff["reorg_termination"] == (0,0), "direct extension")
    path = sum(times[:10:2])
    if not auth:
        check(diff["admission_persistence"] == diff["atomic"] == (0,0), "limited diagnostics")
        return {"path_ns":path,"commit_fraction":None}
    a,b = diff["admission_persistence"],diff["atomic"]
    check(a[0] == b[0] == 16, "commit sites")
    check(0<a[1]<=times[2] and 0<b[1]<=times[4], "nested commit times")
    check(diff["execute"][0]==16 and diff["activation"][0]==16, "operations")
    total = a[1]+b[1]
    return {"path_ns":path, "commit_ns":total, "commit_fraction":round(total/path,6),
            "commit_calls":a[0]+b[0], "admission_commit_ns":a[1],"activation_commit_ns":b[1],
            "execute_nested_ns":diff["execute"][1]}


def diagnostics(objects):
    check(len(objects)==8, "diagnostic set")
    out = {}
    for i,obj in enumerate(objects):
        n = match(obj)
        auth, workers = obj["auth"], obj["workers"]
        check(n == (64 if i<4 else 256) and auth is bool(i%4>=2) and workers==i%2+1,
              "diagnostic order")
        check(len(obj["samples"])==3, "diagnostic repetitions")
        arm = f"{n}-{'auth' if auth else 'legacy'}-{workers}"
        out[arm] = [diagnostic(x,auth,n) for x in obj["samples"]]
    return out


def calculate():
    inputs()
    files = [json.loads(p.read_bytes()) for p in FILES]
    extra = [json.loads(line) for line in (HERE/"diagnostics.jsonl").read_bytes().splitlines()]
    return {"matched":collect(files), "diagnostic":diagnostics(extra)}


if __name__ == "__main__":
    check(calculate() == json.loads((HERE/"summary.json").read_bytes()), "summary")
    print("PASS: 64 paired-design and 24 diagnostic runs, all native history counters.")
