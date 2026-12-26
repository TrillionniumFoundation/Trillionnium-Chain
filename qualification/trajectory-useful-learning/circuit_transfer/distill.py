"""Reconcile four public label-only receipts and two-player contributions on a fixed pilot."""
from fractions import Fraction as Q
import json
from pathlib import Path
import sys

from growth_audit import pinned, require

BIND = {
    "probe_lock.json": "b3662b39f7fc8b57e45379ea14028ef5890dd64978b6100c7668c21323f46bdb",
    "probe_receipts.json": "1dfe74c36b76ba5d2b58b397e68ebba84e393981a42695d3827298547534af2b",
    "probe_score.json": "9896140769713b595c11031b536896dd60a1c36399dc81f65b86f2b49f342582",
    "guard_score.json": "d92e8d106cf0b8e1578b8c97404ab4b42e65ee58e092b1ace86f7531c547dddf",
}
PLAY = ("reference", "first", "second", "two")
ARMS = PLAY+("self",)
RULES = ("direct", "keep_tools", "keep_reply")
SCENES = ("airline", "retail", "mms_issue", "mobile_data_issue", "service_issue")


def reply_audit(lock, receipt):
    require(receipt["independent_owners"] is False and receipt["lock"] == BIND["probe_lock.json"]
            and receipt["profile"] == "hepta-public-votes-v1", "operator")
    n = lock["probes"]
    require(set(n) == set(SCENES) and all(type(x) is int and x>0 for x in n.values()), "panels")
    packed = sum((x+1)//2 for x in n.values())
    jobs = receipt["jobs"]
    require(len(jobs) == len(set(lock["requests"])) == len(set(lock["votes"])) == 4, "endpoints")
    require(len({r["response"] for r in jobs}) == 4, "repeated output id")
    for i, job in enumerate(jobs):
        require(job["role"] == i and job["terminal"] == "succeeded" and job["code"] == 0 and
                job["complete"] is True and job["request"] == lock["requests"][i] and
                job["bytes"] >= job["payload"] == packed and job["cpu_ns"] > 0, "job")
    return dict(jobs=len(jobs), responses=4*sum(n.values()), unique_owners_established=False,
                **{k:sum(j[k] for j in jobs) for k in ("script_bytes","payload","bytes","cpu_ns")})


def shares(v):
    """Four exact values in empty, A, B, AB order. Baseline is a trained pilot."""
    require(len(v) == 4 and all(isinstance(x,Q) and 0<=x<=1 for x in v), "rates")
    base, a, b, both = v
    interaction = both-a-b+base
    first = (a-base,b-base)
    last = (both-b,both-a)
    avg = tuple(x+interaction/2 for x in first)
    require(sum(avg) == both-base and all(2*z == x+y for x,y,z in zip(first,last,avg)), "conservation")
    return dict(order=avg, final=last, initial=first, interaction=interaction)


def consistency(r, raw, n, tools, outside, replies, reads):
    require(all(type(z) is int and 0<=z<=n for k,z in r.items() if k not in ("full","tools","reads")),
            "counts")
    require(all(0<=Q(r[k])<=1 for k in ("full","tools")) and r["reads"] == reads, "rates and reads")
    require(r["right_reply"]+r["false_tool"] == n-tools and
            r["right_tool"]+r["missed_tool"]+r["wrong_tool"] == tools and
            r["right_tool"] <= tools-outside and r["right_tool"]+r["right_reply"] == r["hits"], "census")
    require(raw["right_reply"]+raw["missed_tool"] == replies, "reply path")
    for role in ("tool","reply"):
        a,b = r["gain_"+role], r["lost_"+role]
        require(r["right_"+role]-raw["right_"+role] == a-b and b<=raw["right_"+role],
                "corrections")
    require(sum(r[k] for k in ("gain_tool","lost_tool","gain_reply","lost_reply")) <= r["changed"],
            "changed")


def pilot(record, published):
    n, tools, outside, replies = (record[k] for k in ("n","tool_n","outside","predicted_reply"))
    require(0<=outside<=tools<=n and 0<=replies<=n and n>0, "support")
    arms = record["arms"]
    require(set(arms) == set(ARMS), "models")
    raw = arms["reference"]["direct"]
    require(raw["changed"] == 0, "pilot")
    for arm, methods in arms.items():
        require(set(methods) == set(RULES), "rules")
        x,y,z = (methods[k] for k in RULES)
        for row,extra in zip((x,y,z),(0,replies,n-replies)):
            consistency(row,raw,n,tools,outside,replies,n if arm=="reference" else n+extra)
        if arm == "reference":
            require(x == y == z, "fixed pilot")
        require([x["full"],x["hits"]] == published[arm], "baseline transfer")
        require(y["lost_tool"] == y["gain_reply"] == z["lost_reply"] == 0 and
                Q(y["tools"]) >= Q(raw["tools"]), "guarantee")
        require(all(Q(y[k])+Q(z[k]) == Q(x[k])+Q(raw[k]) for k in raw if k!="reads"), "partition")
    games = {k:{m:shares([Q(arms[a][k][m]) for a in PLAY]) for m in ("tools","full")} for k in RULES}
    for metric in ("tools","full"):
        for method in ("order","final","initial"):
            a,b,c = (games[k][metric][method] for k in RULES)
            require(all(x==y+z for x,y,z in zip(a,b,c)), "additive credit")
    return games


def tally(pairs):
    summaries = {}
    for m in ("full","tools"):
        rates = [v[m] for v in pairs]
        summaries[m] = dict(assigned=sum(v[0] for v in rates), positive=sum(x>0 for x,y in rates),
                            harmful_last=sum(y<0 for x,y in rates),
                            positive_but_harmful_last=sum(x>0>y for x,y in rates),
                            negative_but_helpful_last=sum(x<0<y for x,y in rates))
    return dict(pairs=len(pairs), by_metric=summaries,
                positive_full_negative_tools=sum(v["full"][0]>0>v["tools"][0] for v in pairs),
                positive_full_harmful_tool_last=sum(v["full"][0]>0>v["tools"][1] for v in pairs),
                last_both_positive=sum(min(v["full"][1],v["tools"][1])>0 for v in pairs))


def read(folder):
    pins = {k:json.loads(pinned(folder,k,v)) for k,v in BIND.items()}
    lock, slips, old, score = (pins[k] for k in BIND)
    require(score["lock"] == old["lock"] == BIND["probe_lock.json"] and
            score["score"] == BIND["probe_score.json"], "parent")
    for name, value in score["files"].items():
        pinned(folder,name,value)
    pages = {t:json.loads(pinned(folder,"guard_"+t+".json",score["papers"]["guard_"+t+".json"]))
             for t in SCENES}
    return lock, slips, old, score, pages


def run(folder):
    lock, slips, old, score, pages = read(folder)
    devices = reply_audit(lock, slips)
    games = {k:[] for k in RULES}
    triples, inventory, checks = {}, [], {}
    census = {k:0 for k in ("n","tool_n","outside")}
    examples = {}
    for t, page in pages.items():
        require(len(page) == 12, "scene")
        for h in range(4):
            tag = f"{t}_{h}"
            published = old["folds"][tag]
            items = []
            for i in range(4):
                if i==h:
                    continue
                name = f"{tag}_{i}"
                info = lock["traces"][name]
                peers = sorted({0,1,2,3}-{i,h})
                require(info["held"]==h and info["pilot"]==i and info["teachers"]==peers and
                        info["removed"]==2 and 0<=info["switched"]+info["peer_disagreement"]<=
                        info["n"]<=lock["probes"][t], "roster")
                entry = page[name]
                played = pilot(entry,published["by_pilot"][str(i)])
                for rule, game in played.items():
                    for ix,teacher in enumerate(peers):
                        vs = {m:(g["order"][ix],g["final"][ix]) for m,g in game.items()}
                        games[rule].append(vs)
                        if vs["full"][0] > 0 and vs["tools"][0] < 0:
                            examples.setdefault(rule+"_trade",dict(group=name,teacher=teacher,values=vs))
                        if vs["full"][0] > 0 > vs["full"][1]:
                            examples.setdefault(rule+"_reversal",dict(group=name,teacher=teacher,values=vs))
                triples[name] = entry["arms"]
                items.append(entry)
            for k in census:
                values = {v[k] for v in items}
                require(len(values)==1,"replica count")
                census[k] += values.pop()
            require(published["n"]==items[0]["n"],"positions")
            def mean(a,k,m):
                return sum(Q(u["arms"][a][k][m]) for u in items)/3
            for a in ARMS:
                for m,value in published["means"][a].items():
                    require(mean(a,"direct",m)==Q(value),"original by fold")
            inventory.append(tag)
            checks[tag] = {a:mean("two","keep_tools","full") > mean(a,"keep_tools","full") and
                           mean("two","keep_tools","tools") >= mean(a,"keep_tools","tools")
                           for a in ("reference","self")}
    require(set(triples)==set(lock["traces"]) and set(inventory)==set(old["folds"]) and
            len(triples)==60 and checks==score["checks"],"scope")
    wins = sum(all(v.values()) for v in checks.values())
    require(wins==score["wins"] and score["passed"]==(wins==20) and
            census==score["totals"] and census["n"]==old["positions"],"decision")
    sums = score["means"]
    for a in ARMS:
        for k in RULES:
            for metric, value in sums[a][k].items():
                require(sum(Q(v[a][k][metric]) for v in triples.values()) == len(triples)*Q(value),
                        "averages")
    verified = {k:tally(rows) for k,rows in games.items()}
    for k in RULES:
        for m in ("full","tools"):
            v = verified[k]["by_metric"][m]
            total = (Q(sums["two"][k][m])-Q(sums["reference"][k][m]))*60
            require(total==v.pop("assigned"),"accounting")
    costs = {}
    for k in RULES:
        rows = [v["two"][k] for v in triples.values()]
        tool = sum(v["gain_tool"]-v["lost_tool"] for v in rows)
        extra = sum(v["lost_reply"]-v["gain_reply"] for v in rows)
        reads = sum(v["reads"] for v in rows)-3*census["n"]
        costs[k] = dict(net_tools=Q(tool,3), extra_false_tools=Q(extra,3), extra_reads=Q(reads,3))
    return dict(pins=BIND, devices=devices, census=census, compared=verified, examples=examples,
                totals=costs, paired_pass=wins, verified_remote_execution=False, payment=False)


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])),default=str,indent=2,sort_keys=True))
