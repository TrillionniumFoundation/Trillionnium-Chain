"""Independent rational certificate verification. No optimizer or training imports."""
from fractions import Fraction
import json
from pathlib import Path
from hashlib import sha256

ROOT = Path(__file__).resolve().parent
BASE = (1,2,4,8)


def need(condition):
    if not condition:
        raise ValueError("invalid retention certificate")


def number(value):
    need(type(value) is str)
    q = Fraction(value)
    need(str(q)==value and q>=0)
    return q


def verify_row(active, value, row, target=None):
    floor = number(row["floor"])
    budget = number(row["budget"])
    need(number(row["gap"])==budget-value[active])
    if target is not None:
        need(floor==target)
    else:
        need(budget==value[active])
    payments = row["retained"]
    need(len(payments)==4)
    for bit, payment in zip(BASE, payments, strict=True):
        if bit&active:
            need(number(payment)>=floor)
        else:
            need(payment is None)
    need(sum(number(q) for q in payments if q is not None)==budget)
    for m in range(1,16):
        if m&~active:
            continue
        need(sum(number(payments[j]) for j,b in enumerate(BASE) if m&b)>=value[m])
    keys = ("dual", "obstruction") if target is None else ("dual",)
    for key in keys:
        used, price, singles = [0]*4, 0, 0
        seen = set()
        for m,q in row[key]:
            need(type(m) is int and 1<=m<=15 and not m&~active and m not in seen)
            seen.add(m)
            coeff = number(q)
            need(coeff>0)
            for j,b in enumerate(BASE):
                if b&m:
                    used[j] += coeff
            price += coeff * (floor if m in BASE else value[m])
            if m in BASE:
                singles += coeff
        need(used==[int(bool(active&b)) for b in BASE] and price==budget)
        if key=="obstruction":
            need(singles>0)


def verify(report):
    files = {"local_price.json":"57778dd60914fdc53ccaeba564b3c1a4b7393da70ffaac38a30427e91f5d253b",
             "arrival_fourth.json":"ee94c2dbe9730d95a71490f5ff53099b326be608f6886344d85dc35a9c8c5d33"}
    need(report["input_sha256"]==files)
    source = []
    for path,pin in files.items():
        buf = (ROOT/path).read_bytes()
        need(sha256(buf).hexdigest()==pin)
        source.append(json.loads(buf))
    old = source[0]["prices"]
    panels = {"dev":old["development"]}
    for k in ("v","t","fourth"):
        pair = source[1]["fixed"] if k=="fourth" else old["tests"][k]
        for w in ("new","seen"):
            panels[k+"_"+w] = pair[w]
    need(report["panels"].keys()==panels.keys())
    rows = 0
    for name,data in panels.items():
        value = data["worth"]
        item = report["panels"][name]
        states = item["states"]
        need(set(states)=={"15","14","13","11","7"})
        floors,zero,one = [],[],[]
        for key,row in states.items():
            t = int(key)
            need(row["value"]==value[t])
            verify_row(t,value,row["at_zero"],0)
            verify_row(t,value,row["at_one"],1)
            zero.append(number(row["at_zero"]["gap"]))
            one.append(number(row["at_one"]["gap"]))
            if row["maximum"] is None:
                need(zero[-1]>0)
            else:
                verify_row(t,value,row["maximum"])
                floors.append(number(row["maximum"]["floor"]))
            rows += 1
        need(max(zero)==number(item["worst_zero"]))
        need(max(one)==number(item["worst_one"]))
        need(item["conditional_floor"]==(str(min(floors)) if len(floors)==5 else None))
        nets = [sum(a["owners"]) for a in data["best" if name=="dev" else "cases"]]
        need(nets==item["fixed_graphs"])
        need(item["deficit_at_zero"]==[str(number(states["15"]["at_zero"]["budget"])-n) for n in nets])
    return rows


if __name__=="__main__":
    print(verify(json.loads((ROOT/"exit_floor.json").read_bytes())), "verified states")
