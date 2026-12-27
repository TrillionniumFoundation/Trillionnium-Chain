"""Replay old named selectors. Preserve owner timestamps and enclosing group counters."""
import base64
import json
from pathlib import Path
import sys
import zlib
from window_math import check, idle_threshold


D = Path(__file__).resolve().parent
E = D.parent
sys.path.insert(0,str(E/"v10b_cpu_quota"))
import verify_limits as q
from verify import summary as baseline
import replay as workspace

BURST = 2_000_000_000
RESERVE = 100_000_000


def unpack(r):
    if "log" in r:
        raw = q.raw(r["log"])
    else:
        raw = zlib.decompress(base64.b64decode(r["transcript"], validate=True))
    return [json.loads(line) for line in raw.decode().split(" ... ",1)[1].splitlines()
            if line.startswith("{") and "actual_cpu_flow_after" in line]


def derive(row, checked):
    before = row["actual_cpu_flow_before"]
    after = row["actual_cpu_flow_after"]
    paid = after["paid_cpu_debit_ns"]
    credited = after["credited_refill_ns"]
    lost = after["discarded_refill_ns"]
    left = after["stored_credit_ns"]
    elapsed = int(row["dispatch_elapsed_ns"])
    check(before["stored_credit_ns"] == BURST and
          before["credited_refill_ns"] == before["discarded_refill_ns"] == 0, "fresh account")
    check((paid,credited,left,elapsed,row["authenticated_backend"]) ==
          tuple(checked[k] for k in ("paid_ns","refill_ns","left_ns","dispatch_ns","authenticated")),
          "same native sample")
    check(BURST + credited - paid == left and left >= RESERVE, "settled visible balance")
    total_offer_floor = 4*(credited+lost)
    check(total_offer_floor > elapsed, "dispatch excludes part of watermark interval")
    idle = idle_threshold(BURST-left,1)
    check(idle == 4*(paid-credited), "full balance restoration")
    return [int(row["authenticated_backend"]),paid,credited,lost,left,elapsed,
            total_offer_floor-elapsed,idle,elapsed+idle]


def native():
    old = q.c.read(E/"v10b_original_cpu"/"records.json")
    original = baseline(old)
    wide = q.c.read(E/"v10b_workspace_cpu"/"workspace.json")
    replay = workspace.summary()
    quota = q.summary()
    for dirname, data in [("original_cpu",original),("workspace_cpu",replay),("cpu_quota",quota)]:
        check(data == q.c.read(E/("v10b_"+dirname)/"summary.json"), "original reader "+dirname)
    outputs = []
    outer = []
    def process(tag, serial, pct, items, checks):
        for selector, (raw,verified) in enumerate(zip(items,checks,strict=True),1):
            summaries = unpack(raw)
            payment = 0
            for diag,sample in zip(summaries,verified,strict=True):
                stats = derive(diag,sample)
                payment += stats[1]
                outputs.append([tag,serial,pct,selector]+stats)
            if pct:
                bc, ac = raw["before"]["cpu"], raw["after"]["cpu"]
                cpu = ac["usage_usec"]-bc["usage_usec"]
                check(1000*cpu>=payment and raw["same_cgroup"] and
                      raw["limits"]["cpu.max"] == str(1000*pct)+" 100000", "outer account")
                outer.append([tag,serial,pct,selector,cpu,raw["elapsed_ns"],len(verified),payment])
    for name in ["release","test","workspace"]:
        first = wide["cpu"] if name == "workspace" else old["runs"][name]["tests"]
        data = replay["cpu"] if name == "workspace" else original["dispatches"][name]
        process(name,-1,0,first,[data[:2],data[2:],[],[]])
        files = q.c.read(q.D/(name+".json"))
        for i,(source,service) in enumerate(zip(files,quota["profiles"][name],strict=True)):
            check(service["pilot"] is (name=="workspace" and i==0),"pilot")
            process(name,i,service["cpu_percent"],source["rows"],
                    [v["dispatches"] for v in service["selectors"]])
    check(len(outputs)==48 and len(outer)==52, "visible epochs and selectors")
    def span(rows,index):
        values = [x[index] for x in rows]
        return [min(values),max(values)]
    result = {}
    for mode in ["baseline","pilot","25","100"]:
        def key(row):
            return "baseline" if row[1]<0 else "pilot" if row[:2]==["workspace",0] else str(row[2])
        owned = [x for x in outputs if key(x)==mode]
        groups = [x for x in outer if key(x)==mode]
        charged = [x for x in groups if x[6] > 0]
        result[mode] = dict(dispatches=len(owned),payment_ns=span(owned,5),
                            outside_dispatch_min_ns=span(owned,10),idle_to_full_ns=span(owned,11),
                            dispatch_and_idle_ns=span(owned,12),group_selectors=len(groups),
                            selectors_with_owner_rows=len(charged),paid_ns=sum(row[5] for row in owned),
                            corresponding_service_us=sum(row[4] for row in charged) if groups else None)
    return dict(images=q.binary_ids(), groups=result, baseline_invocations=original["named_cases"],
                workspace_invocations=replay["named_invocations"], baseline_hosted=original["hosted"],
                workspace_hosted=replay["hosted"], fixture_state=data[0]["state"],fixture_parent=data[0]["parent"],
                owner_rows=outputs,service_rows=outer)


if __name__ == "__main__":
    print(json.dumps(native(),sort_keys=True))
