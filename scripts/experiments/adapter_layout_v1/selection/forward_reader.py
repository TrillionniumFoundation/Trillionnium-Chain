"""Reconcile all frozen forward decisions and aggregate counts without model code."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import math

HERE = Path(__file__).resolve().parent
PINS = {"forward.py":"23d79d8adfa2b6af8755dbeeaed3c29dd56d016b1e7e4bf98062b8667c456556",
        "forward.json":"ec8ee4fdba4dd590839fd5e995375454499f74570fe7471f6f1c80583afe448d",
        "FORWARD.md":"558d78aad13441be24d7fd0b8dcf0bfe94a612003e8ec33c4a650b0c932b9833",
        "mean_guard.py":"e3abaf2444643d14fbca1c7cb1f55b318d5d473fefcb2ec27010fc5c3af4b13f"}
NAMES = ("ordinary","half","boundary","near","reverse","stationary")


def require(ok,label):
    if not ok:
        raise ValueError(label)


def reference(q,base):
    # Independent transition probabilities, with the ratio evaluated directly.
    layer = [1.]
    out = dict(adopt=0.,retain=0.,unresolved=0.,rows=0.)
    for n in range(1,257):
        if n%8==1:
            out["rows"] += 8*sum(layer)
        grow = [0.]*(n+1)
        for s,value in enumerate(layer):
            grow[s] += (1-q)*value
            grow[s+1] += q*value
        if n%8==0:
            for s,mass in enumerate(grow):
                if not mass:
                    continue
                score = 0.5**s * ((1-base/2)/(1-base))**(n-s)
                if score>=640:
                    out["adopt"] += mass
                elif score<=0.05:
                    out["retain"] += mass
                else:
                    continue
                grow[s] = 0.
        layer = grow
    out["unresolved"] = sum(layer)
    return out


def stream(row,labels):
    require(len(row)==(7 if labels else 5) and all(type(v) is int for v in row),"stream")
    a,b,c,d,e = row[:5]
    require({a,c,e} <= {0,1} and b in range(8,257,8) and d in range(8,257,8)
            and (a or b==256) and (c or d==256),"unlabelled cost")
    out = Counter(n=1,mean=a,mean_rows=b,clipped=c,clipped_rows=d,full=e,full_rows=256)
    if labels:
        key,n = row[5:]
        require(key in {-1,0,1} and n in range(8,257,8) and (key or n==256),"label cost")
        out.update(direction_adopt=int(key==1),direction_retain=int(key==-1),
                   direction_unresolved=int(key==0),direction_rows=n)
    return out


def read(data):
    require(data["schema"]=="forward-comparison-v1" and data["generator"]==27419031
            and data["plan"]==PINS["FORWARD.md"] and data["guard"]==PINS["mean_guard.py"]
            and all(data[k] is False for k in ("operator_evaluation","hepta_execution",
                                               "production_activation")),"scope")
    totals = {label:Counter() for label in NAMES}
    sequence = [(i,j) for i in range(32) for j in range(1 if i%2 else 5)]
    require(len(sequence)==len(data["cases"]),"population")
    by_setting, boundaries = [], {}
    for (i,j),case in zip(sequence,data["cases"],strict=True):
        name = NAMES[j] if i%2==0 else "stationary"
        require((case["index"],case["setting"],case["name"])==(i,j,name)
                and 0 <= case["dense_error"] <= 1.e-10 and len(case["streams"])==128,"setting")
        q,q0 = case["q"],case["q0"]
        label = case["direction_reference"]
        if i%2:
            require(q==0 and q0 is None and label is None,"stationary")
        else:
            require(0 < q0 < 0.19 and q0 == boundaries.setdefault(i,q0)
                    and q == (0.,q0/2,q0,q0+.01,.20)[j],"boundary")
            calculated = reference(q,q0)
            require(set(calculated)==set(label)
                    and all(abs(v-label[k])<1.e-9 for k,v in calculated.items()),"label probability")
        stats = Counter()
        for row in case["streams"]:
            stats.update(stream(row,label is not None))
        by_setting.append(dict(index=i,setting=name,**stats))
        totals[name].update(stats)
        if label is not None:
            totals[name].update({"reference_"+k:v/16 for k,v in label.items()})
    return dict(groups=totals,candidates=by_setting)


def load():
    raw = {}
    for filename,pin in PINS.items():
        raw[filename]=(HERE/filename).read_bytes()
        require(sha256(raw[filename]).hexdigest()==pin,"archive mismatch")
    return json.loads(raw["forward.json"])


if __name__=="__main__":
    print(json.dumps(read(load()),indent=2,allow_nan=False))
