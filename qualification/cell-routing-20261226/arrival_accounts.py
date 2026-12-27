"""Irreversible aggregate credits with arrivals and a bounded number of later departures."""
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import sys

from coalition_data import body,guard

MEMBERS = (1,2,4)
COLUMNS = {"seen":range(4),"new":range(4,10),"all":range(10)}
RECORD = "64210f5bc0189bfb17103cb0a50db4993cac1d4fd724b26a4e716e8b22056081"


def reachable(state,remaining):
    # First permit any further arrivals. Then at most remaining exits of current members.
    # Exits of later arrivals cannot enlarge this set since we could skip those arrivals.
    guard(type(state) is int and 0<=state<=7 and type(remaining) is int and 0<=remaining<=3,"state")
    return [t for t in range(8) if (state&~t).bit_count()<=remaining]


def envelope(cap,remaining):
    guard(len(cap)==8 and cap[0]==0 and all(type(x) is int and x>=0 for x in cap),"caps")
    witnesses = [min(reachable(s,remaining),key=lambda t:(cap[t],t)) for s in range(8)]
    paid = [cap[w] for w in witnesses]
    for s in range(8):
        guard(paid[s]<=cap[s] and all(paid[s]<=paid[s|m] for m in MEMBERS),"monotonicity")
    return paid,witnesses


def accounting(delta):
    guard(len(delta)==8 and delta[0]==0 and all(type(x) is int for x in delta),"net gains")
    cap = [max(0,v) for v in delta]
    reserve = [envelope(cap,j) for j in range(4)]
    for j in range(1,4):
        guard(all(reserve[j][0][s]<=reserve[j-1][0][s^m] for s in range(8)
                  for m in MEMBERS if s&m),"departure transition")
    guard(reserve[3][0]==[0]*8,"unlimited exits")
    paths = []
    for order in permutations(MEMBERS):
        active = 0
        credit = 0
        rows = []
        for m in order:
            prior = active
            active|=m
            credit+=max(0,delta[active]-delta[prior])
            rows.append([active,credit,max(0,credit-cap[active]),
                         reserve[0][0][active],reserve[1][0][active]])
        paths.append(["".join(map(str,order)),rows])
    return dict(gain=delta,cap=cap,guaranteed=[r[0] for r in reserve],minimizers=[r[1] for r in reserve],
                paths=paths,peak=max(row[2] for _,trace in paths for row in trace),
                final=[trace[-1][2] for _,trace in paths],
                delayed=[s for s in range(8) if cap[s]>reserve[0][0][s]])


def summarize(records):
    reports = {}
    guard(set(records)=={"direct","guarded"},"policies")
    for key,items in records.items():
        guard(set(items)=={str(v) for v in range(8)},"masks")
        raw = [items[str(i)]["language"] for i in range(8)]
        guard(all(len(r)==10 and all(type(x) is int and x>=0 for x in r) for r in raw),"usage")
        changes = [[v-w for v,w in zip(row,raw[0],strict=True)] for row in raw]
        report = {name:accounting([sum(row[j] for j in indices) for row in changes])
                  for name,indices in COLUMNS.items()}
        report["language"] = changes
        report["hidden_loss"] = [i for i,row in enumerate(changes) if sum(row)>0 and min(row)<0]
        reports[key] = report
    return reports


def reconcile(result,folder):
    """The already published comparisons include eight direct subsets on v and two on t."""
    for key,file,pin in [
        ("v","massive_prior.json","88162d464e066a5ddfa7b9acac157130179ac99d2b9c899894caf1f145d7ef96"),
        ("t","massive_match.json","2c470ec020b44f42744cf832e7c401ff2fe70b31f8e9423317e28d3729e3745f")]:
        b = (folder/file).read_bytes()
        guard(sha256(b).hexdigest()==pin,"Cited comparison")
        original = json.loads(b)["results"]
        pred = result["outcomes"][key]["direct"]
        for i in (range(8) if key=="v" else [0,7]):
            method = ("source"+str(i) if i else "prior") if key=="v" else ("R" if i else "P")
            guard(pred[str(i)]==dict(digest=original[method]["actions"],language=original[method]["test"]),
                  "independent comparison")


def analyze(path,folder):
    raw = path.read_bytes()
    guard(sha256(raw).hexdigest()==RECORD,"verified input")
    result = json.loads(raw)
    reconcile(result,folder)
    return {k:summarize(v) for k,v in result["outcomes"].items()}


if __name__=="__main__":
    sys.stdout.buffer.write(body(analyze(Path(sys.argv[1]),Path(sys.argv[2])))+b"\n")
