"""Cost decomposition on verified records. Slot regrouping is a conditional replay."""
import argparse
from collections import Counter
from pathlib import Path
from audit import HERE, check, inventory, unpack, verify


def plan(work, limit):
    # Minimize the number of contiguous nonempty batches, with strict deadline.
    best = [0]
    for end in range(1,len(work)+1):
        best.append(min([1+best[start] for start in range(end)
                         if sum(work[start:end])<limit]+[len(work)+1]))
    return None if best[-1]>len(work) else best[-1]


def group(steps, digits):
    requested = [e for e in steps if e["selected"]==digits and e["action"] in ("ingest","resume")]
    calls = [y for e in requested for y in e["events"] if y[0]=="copy" and y[4]=="ok"]
    expected = [13*int(s)+j for s in digits for j in range(13)]
    # A failed call can leave a complete verified object. Do not assign a cost
    # to such an object by treating the error as a successful write.
    if [y[1] for y in calls]!=expected:
        return None
    costs = [sum(y[2] for y in calls if y[1]//13==int(s)) for s in digits]
    return (costs,plan(costs,110_000_000))


def summary(run,cohort):
    steps = run["steps"]
    counts = Counter()
    times = Counter()
    for e in steps:
        counts["errors"] += bool(e["code"])
        counts["new_prefix"] += e["action"]=="resume" and e["selected"]!="012345"
        times["sync"] += e.get("sync",[[],0])[1]
        name = e["action"]
        if name=="resume" and e["selected"]!="012345":
            name = "ingest"
        times[name] += e["us"]
        for stage,i,us,left,status in e["events"]:
            if status=="ok":
                counts[stage]+=1
            else:
                counts["past_command"] += left<us
                print("  terminal",e["action"],e["selected"],stage,i,status,
                      "call_us",us,"left_at_start_us",left)
    # Original calls crossing the public writer boundary, on successful calls
    # only. The count excludes open/reopen, clocks, failures and internal I/O.
    writes = 2*counts["copy"] + counts["metadata"] + counts["rebuild"]
    if run["complete"]:
        n = 1 if cohort else 4
        check(counts["metadata"]==7*n and counts["rebuild"]==13*n
              and counts["lineage"]==2*n,"full read schedule")
    lengths = [[e["action"],e["selected"],*e["sync"][0]] for e in steps if "sync" in e]
    print("  db_wal_lengths",lengths)
    print(" ",run["base"],run["trial"],run["complete"],"ok_write_calls",writes,
          "errors",counts["errors"],"new_requests",counts["new_prefix"],
          "total_us",sum(times.values()),"phases_us",dict(times))
    for digits in (("0","1","4","5") if cohort else ("014","5","23")):
        if (g:=group(steps,digits)) is not None:
            print("   ",digits,"ok_copy_us",g[0],"sum_us",sum(g[0]),"min_groups_at_fixed_cost",g[1])


def first_read(steps):
    rows = []
    for x in steps:
        rows.append(x)
        if x["action"]=="reopen" and x["selected"]=="0145" and not x["code"]:
            break
    else:
        print("    no first reopened read")
        return
    times = Counter()
    calls = Counter()
    for x in rows:
        times["sync"] += x.get("sync",[[],0])[1]
        times["elapsed"] += x["us"]
        if x["action"] in ("ingest","resume"):
            calls["imports"] += 1
            times["import"] += x["us"]
            for tag,i,us,left,result in x["events"]:
                calls[tag] += 1
                times[tag] += us
                if tag=="copy" and result=="ok":
                    calls["copy_ok"] += 1
            if x["code"]:
                calls["errors"] += 1
        elif x["action"]=="inspect":
            times["inspect"] += x["us"]
        elif x["action"]=="reopen":
            times["reopen"] += x["us"]
        else:
            times["hold" if x["selected"]=="014" else "rebuild"] += x["us"]
    # The residual is measured overhead on this trace, including failed
    # requests, validation outside cache_shard and the process envelopes.
    total = times["elapsed"] + times["sync"]
    residual = total-times["copy"]-times["reuse"]-times["rebuild"]-times["reopen"]-times["hold"]
    check(residual>=times["sync"]+times["inspect"]+times["cache"],"request accounting")
    print("   first_read_us",total,"children",len(rows),"flushes",sum("sync" in e for e in rows),
          "import_calls",dict(calls),"timings_us",dict(times),"setup_including_sync_us",residual)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--replica",type=Path,default=HERE.parent/"cell_v10b_passive_replica")
    p.add_argument("files",type=Path,nargs="*")
    args = p.parse_args()
    inputs = inventory(args.replica)
    for f in args.files or [HERE/"records"/(k+tag+".txt") for k in ("ai395","desktop") for tag in ("","-cohort")]:
        verify(f,*inputs)
        print("COST",f.name,"includes process envelopes and post-exit fsync")
        obj = unpack(f)
        for run in obj["runs"]:
            summary(run,"cohort" in obj or "matrix" in obj)
            first_read(run["steps"])


if __name__=="__main__":
    main()
