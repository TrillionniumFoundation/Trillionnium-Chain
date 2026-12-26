"""Independent joint upper certificates and population trade-offs on exact public aggregates."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from replay import check

REV = "ee3948defae27f6265beb919ad43afda7513b849"
PINS = {
    "observation_effects": "080cf43d16648215ac34a23e5dbb8d091d3add87399899fd1dd4e629d3ceccd3",
    "budget_results": "92c9db7de6e91873c2205c05e1166cb85d3b5891c11b66db9314b27454aff9dd",
    "equivariant_results": "63b5ff92776462a4aeb60adef1429dfe48c900332988ca446a45a780c30d1429",
    "roster_results": "3569030456be1175e54f4475a6fe246211037c4c95faa8d51996a18c53ae718d",
    "teachers_results": "67efc2466547653a90435797f6cfbf36a74b26bbccb16232ea1207755708702e",
    "quorum_results": "f16fbba2a53b695cc63a6c286c73ce0b95ebd9ee63327753faa913de3a13b811",
    "rotate_results": "653fc7bb4e92e24c49f6ac5e9edfc1a53887f65d5d62dd0c3915d28d4a79f6ab",
}
ORDER = ("claude","gpt","mini","o4")


def read(root,k):
    with (root/(k+".json")).open("rb") as stream:
        data = stream.read(32769)
    check(len(data) <= 32768 and sha256(data).hexdigest() == PINS[k], "input")
    return json.loads(data)


def matrix(actions, n):
    check([] in actions, "no baseline")
    vectors = set()
    for effect in actions:
        previous = -1
        h, a = [0]*n,[0]*n
        for i,x,y in effect:
            check(all(type(q) is int for q in (i,x,y)) and previous < i < n and (x or y),
                  "effect index")
            previous = i
            h[i],a[i] = x,y
        vectors.add(tuple(h+a))
    check(len(vectors) == len(actions), "duplicate")
    return sorted(vectors)


def maxima(group, base):
    pop = len(base)
    count = changing = improving = profiles = 0
    total = [0]*(2*pop)
    check(len(group["effects"]) == len(set(json.dumps(v) for _,v in group["effects"])), "classes")
    for copies, actions in group["effects"]:
        check(type(copies) is int and copies >= 1, "weight")
        count += copies
        profiles += copies*len(actions)
        changing += copies*(len(actions)>1)
        options = matrix(actions,pop)
        peak = [max(sum(v[i:i+pop]) for v in options) for i in (0,pop)]
        improving += copies*(max(peak)>0)
        both = [v for v in options if min(v)>=0 and
                [sum(v[:pop]),sum(v[pop:])] == peak]
        check(both, "no common witness")
        for i,delta in enumerate(both[0]):
            total[i] += copies*delta
    for i,(trials,missing,hits,full) in enumerate(base):
        check(0 <= full+total[pop+i] <= hits+total[i] <= trials-missing, "owner scores")
    result = dict(states=count,active=changing,improvable=improving,scores=profiles,
                  instance=sum(r[2] for r in base)+sum(total[:pop]),
                  instance_full=sum(r[3] for r in base)+sum(total[pop:]))
    check(all(result[k] == group["stats"][k] for k in result if k != "improvable"),
          "projection")
    return result


def panel(teacher, budget, stable, roster, sizes):
    n,miss,h,a = map(sum,zip(*sizes,strict=True))
    check(n == 284 and teacher["sizes"] == [row[0] for row in sizes], "population")
    summary = budget["summary"]
    check(miss == stable["audit"]["absent"] == summary["absent"] == n-roster["summary"]["starts"],
          "missing")
    for mode,rows in roster["results"].items():
        b = rows["all"]
        check([F(b[k]) for k in ("absent","hits","full","reads","queries")] ==
              [miss,h,a,summary["reads"],summary["eligible"]], "read-all")
        for z in rows.values():
            r = {k:F(v) for k,v in z.items()}
            check(r["trial"] == n == sum(r[k] for k in ("absent","missing","wrong","hits")),
                  "decomposition")
            check(r["calls"] == r["reads"]+r["queries"] and
                  r["net"] == r["hits"]-r["calls"]/20 and
                  r["oracle"] == r["hits"]+r["wrong"], "read cost")
    policies = {}
    for mode,rows in budget["results"].items():
        for name,r in rows.items():
            gain, clear = F(r["hit"])-h, F(r["full"])-a
            vec = list(map(F,r["delta"]))
            check(len(vec) == 36 and sum(vec) == gain == F(r["wins"])-F(r["losses"]), "gains")
            check(F(r["calls"]) == summary["eligible"]*(2 if name=="twice" else 1), "budget")
            if name in ("product","additive"):
                policies[mode+"_"+name] = (gain,clear,vec)
            if name in ("even","plain"):
                check(not any(vec) and not clear, "unchanged")
    for name,r in stable["totals"].items():
        vec = list(map(F,stable["delta"][name]))
        check(len(vec)==36 and sum(vec) == r["hits"]-h == r["wins"]-r["losses"] and
              r["calls"] == summary["eligible"], "equivariant")
        if name != "even":
            policies[name] = (sum(vec), F(r["full"]-a), vec)
    return policies


def economics(panels):
    check(len(panels) == 4 and all(set(d) == set(panels[0]) for d in panels)
          and len(panels[0]) == 11, "menus")
    slopes = []
    for d in panels:
        x,y,_ = d["permuted_product"]
        check(x < 0 < y, "trade-off")
        slopes.append(-x/(y-x))
    vectors = {}
    summary = {}
    for k in panels[0]:
        g = sum(item[k][0] for item in panels)
        a = sum(item[k][1] for item in panels)
        vectors[k] = [x for item in panels for x in item[k][2]]
        check(len(vectors[k]) == 144 and g == sum(vectors[k]), "summary")
        summary[k] = [str(g),str(a)]
    x,y = map(F,summary["permuted_product"])
    witnesses = []
    for i,row in enumerate(zip(*vectors.values(),strict=True)):
        if max(row)<0:
            witnesses.append([i//36,1+i%36,str(min(row)),str(max(row))])
    check(all(any(r[0]==i for r in witnesses) for i in range(4)), "loss witness")
    return dict(deltas=summary, equal_price=str(-x/(y-x)),
                all_sources_price=str(max(slopes)), one_by_one=list(map(str,slopes)),
                forced_losses=witnesses)


def voting(t,q,r):
    z = t["panels"]
    for k,v in z.items():
        for method,row in v["results"].items():
            baseline = v["results"]["rule"]
            d = list(map(F,row["delta"]))
            check(len(d)==36 and F(row["hit"]) == F(baseline["hit"])+sum(d), "vote sums")
            good = min(d)>=0 and sum(d)>0 and F(row["full"])>=F(baseline["full"])
            check(row["passed"] == (good and not v["audit"]["missing"] and row["work"]<=v["cap"]),
                  "eligibility")
        check(sum(v["sizes"]) == 284, "trials")
    for a,b in (("draw","random"),("k0","combined"),("k3","k3"),("k12","k12")):
        x, y = q["results"][a], z["o4"]["results"][b]
        check(x["by_owner"]==y["delta"] and all(x[j]==y[j] for j in ("hit","full","work")),
              "reproduction")
    u = r["results"]["combined"]
    n = r["draws"]
    check(sum(u["account_delta"]) == sum(u["hit"]["draws"])-203*n, "rotation")
    for k in ("hit","full","work","called"):
        v = u[k]
        check(len(v["draws"])==n and sum(v["draws"])==v["total"]==n*F(v["average"]),
              "rotation means")
    return {a:[str(sum(F(v["results"][a]["hit"]) for v in z.values())),
               sum(int(v["results"][a]["passed"]) for v in z.values())]
            for a in ("combined","k3","k12","always","random","rule")}


def calculate(root):
    o,b,e,r,t,q,v = [read(root,k) for k in PINS]
    check(len(o["sizes"])==144 and list(map(sum,zip(*o["sizes"],strict=True)))==[1136,63,850,645],
          "denominators")
    upper = {name:maxima(rows,o["sizes"]) for name,rows in o["views"].items()}
    results = []
    for i,name in enumerate(ORDER):
        results.append(panel(*(a["panels"][name] for a in (t,b,e,r)),o["sizes"][36*i:36*i+36]))
    check(upper["six"]["instance"] == sum(x["audit"]["oracle"] for x in e["panels"].values())
          and upper["all"]["instance"] == sum(x["summary"]["hit_ceiling"]
                                                for x in b["panels"].values()), "oracle")
    return dict(revision=REV, pins=PINS, joint=upper, budgets=economics(results),
                voting=voting(t,q,v), consumer=False, settlement=False)


if __name__ == "__main__":
    print(json.dumps(calculate(Path(sys.argv[1])),sort_keys=True,indent=2))
