"""Independent arithmetic for public telecom learning, routing and read cost receipts."""
from fractions import Fraction as Q
import json
from pathlib import Path
import sys

from growth_audit import NAMES, inspect, pinned, require, totals

LOCK = "26db724248e56572740303b2ba9a9c87a6572e4b93f8961b080195125e559bae"
SCORE = "7cc8c0790612ef364e59bb8ac8a445da77078f4a2b14fca8beceac64ed459066"
TOPICS = dict(mms_issue=[49,16,49], mobile_data_issue=[59,19,36], service_issue=[64,21,29])
RULES = ("fixed_sum", "fixed_vote", "track_sum", "track_vote", "once")
SINGLE = ("local", "source", "pool", "reply")


def bank(row, repeat, n, episodes, outside, fan):
    v = {k: Q(x) for k, x in row.items()}
    require(v["positions"] == v["multiplications_single"] == n and
            v["episodes"] == v["verified"] == episodes, "positions")
    require(v["multiplications_full"] == n*fan, "multiple read count")
    routed = v["routed"]
    require(routed.denominator == 1 and episodes <= n-routed <= min(n, 3*episodes)
            and v["multiplications_once"] == routed+fan*(n-routed), "one routing count")
    for k in RULES:
        x = v[k+"_hits"]
        require(0 <= x <= n-outside and (repeat*x).denominator == 1, "hit count")
        require(all(0 <= v[k+"_"+stat] <= 1 for stat in ("full", "tools")), "accuracy")
    for k, base in (("once","fixed_sum"), ("track_sum","fixed_sum"), ("track_vote","fixed_vote")):
        a, b, c = (v[k+"_"+s] for s in ("corrected", "lost", "changed"))
        require(all(x >= 0 and (repeat*x).denominator == 1 for x in (a,b,c)) and
                a+b <= c <= n and v[k+"_hits"]-v[base+"_hits"] == a-b, "change balance")
    return v


def price(added_hits, added_reads):
    require(added_reads > 0, "incremental exposure")
    return dict(added_hits=added_hits, added_reads=added_reads, feasible=added_hits > 0,
                strict_upper=Q(added_hits)/added_reads if added_hits > 0 else None)


def adjudicate(row, fan, ntest):
    n, tools, o, count = (row[k] for k in ("n", "tools", "outside", "episodes"))
    require(all(type(v) is int for v in (n, tools, o, count)) and
            0 <= o <= tools <= n and count == ntest*4 and count <= n, "census")
    std = row["controls"]
    require(set(std) == set(SINGLE) and std["reply"]["hits"] == n-tools and
            Q(std["reply"]["tools"]) == 0, "reply census")
    for item in std.values():
        require(type(item["hits"]) is int and 0 <= item["hits"] <= n-o and
                all(0 <= Q(item[k]) <= 1 for k in ("full","tools")), "control")
    a = bank(row["selected"], 4, n, count, o, fan)
    b = bank(row["random"], 48, n, count, o, fan)
    require(a["routed"] == b["routed"], "same episodes")
    pool = Q(std["pool"]["full"])
    vote, fixed = a["track_vote_full"], a["fixed_sum_full"]
    gates = dict(single_random=fixed>b["fixed_sum_full"], single_pool=fixed>pool,
                 vote_random=vote>b["track_vote_full"], vote_pool=vote>pool,
                 vote_static=vote>a["fixed_vote_full"])
    gates.update(primary=all(gates[k] for k in ("single_random","single_pool")),
                 secondary=all(gates[k] for k in ("vote_random","vote_pool","vote_static")))
    require(gates == row["flags"], "flags")
    # Same number of reads cancels at any common price.
    prices, pairing = {}, {}
    for k in ("track_vote", "track_sum", "once"):
        reads = a["multiplications_once" if k=="once" else "multiplications_full"]
        for side, v in (("selected",a), ("random",b)):
            prices[side+"_"+k] = price(v[k+"_hits"]-std["pool"]["hits"], reads-n)
        pairing[k] = a[k+"_hits"]-b[k+"_hits"]
    return dict(prices=prices, pairing=pairing, fan=fan, flags=gates)


def verify(lock, score):
    require(score["lock"] == LOCK, "lock")
    assignments, rows = lock["assignments"], score["results"]
    cases, traces, sources = {}, [], {}
    for t, parts in TOPICS.items():
        hashes = set()
        for h in NAMES:
            key = t+"_"+h
            r = assignments[key]
            require(r["topic"] == t and r["target"] == h and r["parts"] == parts and
                    r["sources"] == [k for k in NAMES if k != h], "holdout")
            hashes.add(r["split"])
            counts = r["counts"]
            require(len(counts) == 24 and all(type(x) is int and x>0 for x in counts), "leaves")
            for j, src in enumerate(r["sources"]):
                cut = counts[8*j:8*j+8]
                require(sources.setdefault((t,src), cut) == cut, "identity")
            runs = [inspect(x, 8, i) for i,x in enumerate(r["traces"])]
            require(len(runs) == 4, "replications")
            traces.extend(runs)
            fan = Q(sum(x["components"] for x in runs), 4)
            cases[key] = adjudicate(rows[key], fan, parts[-1])
        require(len(hashes) == 1, "common partition")
    require(set(rows) == set(assignments) == set(cases) and set(lock["cohort"]) == set(NAMES), "cases")
    for h in NAMES:
        observed = [rows[t+"_"+h] for t in TOPICS]
        expected = dict(rows=sum(x["n"] for x in observed),
                        outside=sum(x["outside"] for x in observed), episodes=456)
        require(expected == lock["cohort"][h], "source totals")
    counts = {k: sum(x[k] for x in rows.values()) for k in ("episodes","outside","n","tools")}
    require(counts == score["counts"], "sums")
    require(set(score["means"]) == set(SINGLE) | {"selected", "random"}, "arms")
    for method, avg in score["means"].items():
        objects = [(v["controls"] if method in SINGLE else v)[method] for v in rows.values()]
        require(all(u.keys() == avg.keys() for u in objects), "summary keys")
        for k, value in avg.items():
            require(sum(Q(u[k]) for u in objects) == len(rows)*Q(value), "summary arithmetic")
    one = next(iter(cases.values()))
    wins = {k: sum(r["flags"][k] for r in cases.values()) for k in one["flags"]}
    require(wins == score["wins"] and {k:wins[k]==len(rows) for k in ("primary","secondary")}
            == score["gates"], "decisions")
    aggregate = {}
    for arm in one["prices"]:
        bills = [v["prices"][arm] for v in cases.values()]
        summary = price(sum(v["added_hits"] for v in bills), sum(v["added_reads"] for v in bills))
        good = [v["strict_upper"] for v in bills if v["feasible"]]
        summary.update(positive=len(good), uniform_upper=min(good) if len(good)==len(bills) else None)
        aggregate[arm] = summary
    contrasts = {}
    for arm in one["pairing"]:
        deltas = [v["pairing"][arm] for v in cases.values()]
        contrasts[arm] = dict(delta=sum(deltas), wins=sum(x>0 for x in deltas),
                              losses=sum(x<0 for x in deltas))
    return dict(inputs=dict(lock=LOCK, score=SCORE), counts=counts, wins=wins, trials=totals(traces),
                pooled=aggregate, same_reads=contrasts, by_holdout=cases,
                independent_service_evidence=False, payment_permitted=False)


def run(folder):
    lock = json.loads(pinned(folder, "tele_lock.json", LOCK))
    score = json.loads(pinned(folder, "tele_score.json", SCORE))
    for key, digest in lock["files"].items():
        pinned(folder, key, digest)
    return verify(lock, score)


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), default=str, sort_keys=True, indent=2))
