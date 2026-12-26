"""Recalculate the paired measurements and explicit clean restart boundary."""
import json
from pathlib import Path
from statistics import median
from build import (FLAGS, SNAPSHOT, check, digest, patch_text, sha, snapshot, altered)
from measure import ARMS, ORDER, CALLER_FLAGS
from reproduce import HERE, ROOT, PATCH, helpers

NAMES = ("base-off","base-on","instrumented-off","instrumented-on")
SITES = ("admission_persistence","atomic","reorg_step","reorg_termination")
SCHEMAS = ("pon-native-sql-commit-call-observation-v1",
           "pon-native-legacy-reorg-sql-commit-call-observation-v1",
           "pon-native-sql-commit-call-observation-v1",
           "experimental-legacy-sql-commit-call-observation-v1")


def verify_source(folder):
    helper = helpers()
    meta = json.loads((folder/"build.json").read_bytes())
    receipt = json.loads((folder/"receipt.json").read_bytes())
    if folder == HERE:
        check(sha(folder/"receipt.json") ==
              "4996dcef6cf9c807b6bc6ee4dd73068f07012eaa6163ca67aae625fc6087b039","receipt")
    inputs, before = snapshot(ROOT)
    changed = altered(ROOT)
    after = digest("".join(f"{x} {digest(changed[x].encode()) if x in changed else sha(ROOT/x)}\n"
                           for x in inputs).encode())
    check(before == SNAPSHOT == meta["base"]["snapshot"], "reference")
    check(after == meta["instrumented"]["snapshot"] and before != after, "isolated patch")
    check(len(meta["dependencies"]) == 20 and meta["flags"] == FLAGS, "library options")
    check(meta["base"]["binary"] != meta["instrumented"]["binary"], "different libraries")
    check(meta["patch_sha256"] == sha(PATCH) and patch_text(ROOT) == PATCH.read_text(), "diff")
    check(receipt["flags"] == CALLER_FLAGS, "caller flags")
    check(receipt["source"] == {k:digest(v.encode()) for k,v in helper.items()}, "caller inputs")
    check(receipt["stdout_sha256"] == {name:sha(folder/(name+".jsonl"))
          for name in ("reference","checkpoints","64","256")}, "native stdout")


def boundary(refs, rows):
    check(len(rows) == 8 and len(refs) == 2, "restart paths")
    for i, batch in enumerate((64,256)):
        prior = json.loads((HERE.parent/f"history_prefetch/trace-{batch}.json").read_bytes())
        check(refs[i] == [list(v) for v in zip(prior["ids"],prior["sizes"])], "public reference")
        for trial in rows[4*i:4*i+4]:
            check([r[0] for r in trial]==[1,7,11,16], "cutoff")
            for h,old,new,g,g2 in trial:
                parent = refs[i][h-2][0] if h>1 else rows[0][0][1]
                check(old == parent and new == refs[i][h-1][0] and old != new, "tips")
                check(g == h-1 and g2 == h, "generations")
    pilot = json.loads((HERE/"pilot.json").read_bytes())
    check(pilot["reopened_tip"] == refs[0][0][0] and pilot["exit_code"] == 101
          and pilot["expected_generation"] == 0 and pilot["reopened_generation"] == 1, "pilot")
    return 32


def single(sample, n, arm):
    t = sample["totals"]
    check(sample["batch"]==n and sample["enabled"] is (ARMS[arm][1]=="on"), "arm")
    check(sample["confirmed"] == n*10 and len(t)==20 and min(t)>0, "observation")
    check(t[12:] == [30,84000,16,47600,10,40250,115,10], "same history reads")
    for k in ("before","after"):
        check(sample[k]["schema"] == SCHEMAS[arm], "diagnostic scope")
        check(sorted(sample[k]["sites"]) == sorted(SITES), "commit sites")
    before, after = sample["before"]["sites"],sample["after"]["sites"]
    path = dict(path_wall=sum(t[:10:2]),path_cpu=sum(t[1:10:2]),
                admit_wall=t[2], activate_wall=t[4], query_cpu=t[7],
                with_oracle_wall=sum(t[:12:2]), with_oracle_cpu=sum(t[1:12:2]))
    for site in SITES:
        check(before[site]==[0,None,None,0], "fresh counters")
        if arm!=3 or site not in SITES[:2]:
            check(after[site]==[0,None,None,0], "unexpected observation")
    if arm==3:
        for site, idx in zip(SITES,(2,4)):
            calls,wall,cpu,missing = after[site]
            check(calls==16 and 0<wall<=t[idx], "entered site interval")
            check(missing==0 and 0<cpu<=t[idx+1], "complete calling-thread CPU")
            path[site+"_wall"] = wall
            path[site+"_cpu"] = cpu
        for k in ("wall","cpu"):
            value = sum(path[s+"_"+k] for s in SITES[:2])
            path["commit_"+k] = value
            path["fraction_"+k] = value/path["path_"+k]
    return path


def summarize(records, n):
    check(len(records)==32, "paired runs")
    arms = [[] for label in ARMS]
    for i,sample in enumerate(records):
        arm = ORDER[i//4][i%4]
        arms[arm].append(single(sample,n,arm))
    by = {name:{key:round(median(r[key] for r in row),7) for key in row[0]}
          for name,row in zip(NAMES,arms)}
    pairs = {}
    for base,other in ((0,1),(0,2),(0,3),(1,3),(2,3)):
        pair = {}
        for k in ("path_wall","path_cpu","with_oracle_wall","with_oracle_cpu"):
            diff = [100*(y[k]/x[k]-1) for x,y in zip(arms[base],arms[other])]
            pair[k] = {"median_pct":round(median(diff),5),
                       "minimum_pct":round(min(diff),5),"maximum_pct":round(max(diff),5),
                       "larger":sum(v>0 for v in diff)}
        pairs[NAMES[other]+" relative to "+NAMES[base]] = pair
    return {"medians_ns_or_fractions":by, "paired":pairs,
            "wall_commit_fractions":[round(y["fraction_wall"],6) for y in arms[3]]}


def calculate(folder=HERE):
    verify_source(folder)
    def lines(name):
        return [json.loads(line) for line in (folder/(name+".jsonl")).read_bytes().splitlines()]
    return {"clean_reopens":boundary(lines("reference"),lines("checkpoints")),
            "64":summarize(lines("64"),64),"256":summarize(lines("256"),256)}


if __name__ == "__main__":
    import sys
    target = Path(sys.argv[1]).resolve() if len(sys.argv)==2 else HERE
    check(calculate(target)==json.loads((target/"summary.json").read_bytes()), "summary")
    print("PASS: isolated source diff, four arms, 64 timed histories and 32 clean reopen checks.")
