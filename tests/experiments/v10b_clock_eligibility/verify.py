"""Reconstruct time guard decisions and the limits of the clock observations."""
from itertools import permutations
import json
from pathlib import Path

D = Path(__file__).resolve().parent
MS = 10**6
RISE = (130,140,150,160,170,180,190,200)
PEAK = (130,140,190,150,160,170,180,200)


def require(ok, why):
    if not ok:
        raise ValueError(why)


def installed_prefix(times, limit):
    return max(0, max(times, default=0) - limit)


def native():
    records = {}
    for mode in ("legacy", "authenticated", "growth"):
        items = [json.loads(x) for x in (D / (mode + ".jsonl")).read_text().splitlines()]
        require(len(items) == 2, "schedules")
        for item, label, plan in zip(items, ("rising", "peak"), (RISE, PEAK)):
            rows = item["rows"]
            require(item["backend"] == mode and item["schedule"] == label and len(rows) == 8,
                    "identities")
            require(len({r[3] for r in rows}) == 8, "tips")
            for h, (height, stamp, t, tip, receipt) in enumerate(rows, 1):
                require((height, stamp) == (h, plan[h-1]), "timestamps")
                require(len(bytes.fromhex(tip)) == 32, "tip")
                recent = sorted(((0,) + plan[:h-1])[-11:])
                require(stamp > recent[len(recent)//2], "strict median")
                require(t == installed_prefix(plan[:h], 120), "time threshold")
                require(receipt == [h, h-1, h >= 7, False, False,
                                    f"{2 * (h-1):0128x}", f"{12:0128x}"], "confirmation")
            records[mode, label] = rows
    for label in ("rising", "peak"):
        require(records["legacy", label] == records["authenticated", label], "equivalent tips")
    for mode in ("legacy", "authenticated", "growth"):
        a, b = records[mode, "rising"], records[mode, "peak"]
        require(a[:2] == b[:2] and all(l[3] != r[3] for l,r in zip(a[2:],b[2:])), "schedules")
    return {"branches": len(records), "blocks": 48, "reopens": 48,
            "peak_prefix_eligibility": [r[2] for r in records["legacy", "peak"]],
            "tip_only_early_seconds": [r[2] - (r[1] - 120) for r in records["legacy", "peak"]],
            "observed_query_pairs": 480, "deferred_pairs": 192, "authority": False}


def interval(s):
    p = s["triples_ns"]
    require(len(p) == 10, "sample")
    require(all(a <= c for a,_,c in p) and
            all(a[2] <= b[0] for a,b in zip(p,p[1:])), "process ordering")
    left = s["first_wall_minus_request_ns"] - p[0][1]
    # Sender/receiver use integer milliseconds. Enlarge by one ms on each end.
    return (left + max(w for _,w,_ in p) - (s["elapsed_ms"] + 1)*MS,
            left + min(w for _,w,_ in p) + MS)


def clocks():
    spawns = json.loads((D / "children.json").read_bytes())
    data = json.loads((D / "brackets.json").read_bytes())
    require([v["node"] for v in spawns] == [1,2,3,4], "nodes")
    require([(r["node"],r["trial"]) for r in data] == [
        (i,j) for i in range(1,5) for j in range(1,5) if (i,j) != (4,1)], "attempts")
    result = {}
    for item in spawns:
        k = item["node"]
        kids = item["rows"]
        require(len(kids) == 9 and all(a > 0 and 0 <= e <= b and c <= d
                                       for a,b,c,d,e in kids), "child ordering")
        within = sum(0 <= c <= d <= a for a,_,c,d,_ in kids)
        rows = [x for x in data if x["node"] == k]
        ref = rows[0]
        for q in rows:
            wall_step = ((q["request_ms"] - ref["request_ms"])*MS
                         + q["first_wall_minus_request_ns"] - ref["first_wall_minus_request_ns"])
            require(wall_step == q["triples_ns"][0][1], "relative origin")
        bounds = [interval(x) for x in rows]
        lo, hi = max(x for x,_ in bounds), min(y for _,y in bounds)
        require(lo <= hi, "incompatible constant wall offsets")
        result[str(k)] = dict(children_within_parent=within, attempts=len(kids),
                              observed_rounds=len(rows), conditional_offset_ns=[lo,hi],
                              largest_local_span_ns=max(c-a for q in rows for a,_,c in q["triples_ns"]))
    width = max(result[i]["conditional_offset_ns"][1] - result[j]["conditional_offset_ns"][0]
                for i,j in permutations(result,2))
    return dict(processes=len(data), calls=len(data)*10, nodes=result,
                conditional_pairwise_separation_ns=width, installed_skew_bound=None)


def report():
    return {"native":native(), "clock":clocks(), "qualification":"HOLD_NO_GO"}


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True, indent=2))
