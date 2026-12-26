"""Bound measured overlap, separate service variation and reproduce aggregates."""
import json
from statistics import median
from receiver_replay import HERE, PARTS, check, digest, originals, validate

KEYS = ("legacy_first", "authenticated_first")


def receipts():
    native, previous, cpu = originals()
    raw = (HERE/"receipt.json").read_bytes()
    check(digest(raw)=="dae9110f1b6748e4a73dddb29c575919b70d1e1d319e0753dac9e3b75bb0a1b0",
          "observed receipt")
    record = json.loads(raw)
    check(record["exit"]==record["stderr_bytes"]==0, "exit")
    for key in ("rustc","flags","node_profile","linked_sha256"):
        check(record[key]==previous[key],"build input "+key)
    check(record["cpu_sha256"]==digest(cpu), "process clock")
    check(record["transfers_sha256"]==digest(native.tx_source()), "transfer fixture")
    check(record["observer_sha256"]==digest((HERE/"observer.rs").read_bytes()), "observer")
    check(record["stdout_sha256"]==digest(b"".join(p.read_bytes() for p in PARTS)), "stdout")


def combine(wall, a, b):
    """Wall = two services minus their intersection plus time outside both."""
    left, right = a[-1]-a[0], b[-1]-b[0]
    overlap = max(0,min(a[-1],b[-1])-max(a[0],b[0]))
    outside = wall-left-right+overlap
    check(outside>=0 and min(left,right)>=overlap, "stage intersection")
    return left+right,overlap,outside,max(left,right)


def trial(arm, rows, commits, count):
    durations = [combine(t,a,b) for t,_,a,b in rows]
    both,overlap,outside,ideal = map(sum,zip(*durations))
    elapsed = sum(x[0] for x in rows)
    check(both-overlap+outside==elapsed, "exact accounting")
    check(ideal<=both<=2*ideal, "frozen service bound")
    if arm%2==0:
        check(overlap==0, "serial overlap")
    output = {
        "wall_ns":elapsed,"process_cpu_ns":sum(x[1] for x in rows),
        "combined_service_ns":both,"overlap_ns":overlap,"outside_ns":outside,
        "perfect_alignment_ns":ideal, "frozen_service_ratio":both/ideal,
        "confirmed_per_wall_second":count*1e9/elapsed,
        "median_height_ns":median(x[0] for x in rows),
        "max_height_ns":max(x[0] for x in rows),
        "active_overlap_heights":sum(x[1]>0 for x in durations),
        "authenticated_commit_ns":sum(x[1]+x[3] for x in commits),
        "populated_wall_ns":sum(x[0] for x in rows[:10]),
        "empty_tail_wall_ns":sum(x[0] for x in rows[10:]),
        "first_confirmation_ns":sum(x[0] for x in rows[:7]),
        "authenticated_longer_heights":sum((b[-1]-b[0])>(a[-1]-a[0]) for _,_,a,b in rows),
    }
    for i,name in enumerate(("legacy","authenticated"),2):
        output[name+"_ns"] = sum(x[i][-1]-x[i][0] for x in rows)
        for j,key in enumerate(("decode","admit","activate","confirm","state")):
            output[name+"_"+key+"_ns"] = sum(x[i][j+1]-x[i][j] for x in rows)
    return output


def pair(serial, concurrent):
    gain = serial["wall_ns"]-concurrent["wall_ns"]
    variation = serial["combined_service_ns"]-concurrent["combined_service_ns"]
    dispatch = serial["outside_ns"]-concurrent["outside_ns"]
    check(gain == concurrent["overlap_ns"]+variation+dispatch, "gain identity")
    return dict(ratio=serial["wall_ns"]/concurrent["wall_ns"],
                cpu_ratio=concurrent["process_cpu_ns"]/serial["process_cpu_ns"],
                gain_ns=gain, overlap_ns=concurrent["overlap_ns"],
                service_change_ns=variation, outside_change_ns=dispatch,
                first_earlier=serial["first_confirmation_ns"]>concurrent["first_confirmation_ns"],
                max_height_lower=serial["max_height_ns"]>concurrent["max_height_ns"])


def middle(items):
    return {k:round(median(v[k] for v in items),6) for k in items[0]}


def describe(pairs):
    ratio = [p["ratio"] for p in pairs]
    return {
        "paired_ratios":[round(x,6) for x in ratio],
        "ratio_median":round(median(ratio),6), "faster":sum(x>1 for x in ratio),
        "ratio_above_two":sum(x>2 for x in ratio),
        "cpu_concurrent_over_serial":round(median(p["cpu_ratio"] for p in pairs),6),
        "process_cpu_higher":sum(p["cpu_ratio"]>1 for p in pairs),
        "first_confirmation_earlier":sum(p["first_earlier"] for p in pairs),
        "max_height_lower":sum(p["max_height_lower"] for p in pairs),
        "sum_ns":{k:sum(p[k] for p in pairs) for k in (
            "gain_ns","overlap_ns","service_change_ns","outside_change_ns")},
    }


def calculate():
    receipts()
    groups = [[] for _ in range(4)]
    for index,path in enumerate(PARTS,1):
        record = json.loads(path.read_bytes())
        validate(record,index)
        for args in record["trials"]:
            groups[args[0]].append(trial(*args))
    check(all(len(x)==8 for x in groups), "arm coverage")
    pairs = [[pair(x,y) for x,y in zip(groups[i],groups[i+1])] for i in (0,2)]
    combined = pairs[0]+pairs[1]
    result = {"paired":describe(combined), "rounds":8, "confirmed_per_run":2560}
    for i,key in enumerate(KEYS):
        result[key] = {"serial":middle(groups[2*i]),"concurrent":middle(groups[2*i+1]),
                       "paired":describe(pairs[i])}
    return result


if __name__ == "__main__":
    check(calculate()==json.loads((HERE/"summary.json").read_bytes()), "summary")
    print("PASS: 32 native two-owner runs, 16 pairs and exact time accounting.")
