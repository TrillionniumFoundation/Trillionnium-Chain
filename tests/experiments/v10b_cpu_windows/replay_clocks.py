"""Finite consequences of outer measurements, dispatch balances and published matrix limits."""
import argparse
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

from window_math import check, envelope
from workflow_scope import inspect

D = Path(__file__).resolve().parent
E = D.parent
sys.path.insert(0,str(E/"v10b_growth_metering"))
import meter
import boundary
import resource_run as rr

FILES = {
    "v10b_capacity_service/preallocated.json":"16c48d3426bc8113b4152fad579275a0f9a5557fd2c5756536fc7a53ec7cb083",
    "v10b_capacity_service/interrupted.json":"de88ed690609d445a66bc5d4080e0e778c53f6207e272a015c547e35562e7e85",
    "v10b_growth_metering/record_tmpfs.json":"f6a92586155d58876fadcbee088fb7bb4155d2f46d91766e3dc0d58ef56d97c1",
    "v10b_original_cpu/records.json":"92c2fe813900d9f9957393f9e78a369651ee247d41d1c45e859573f916c64932",
    "v10b_workspace_cpu/workspace.json":"72c87d3ebef8980c2e06afa91187d5be1f8206be8abb4bb4da6afd94451a600b",
    "v10b_cpu_quota/test.json":"7bd0e167b9af46eb3ea0618090e16036f528c5c9d454e51ccc7b3fc051c66bc7",
    "v10b_cpu_quota/release.json":"d4ac0a6469f7720327d8bee257edc14e216e2ec63befac02af6baf109de33ce2",
    "v10b_cpu_quota/workspace.json":"c8aaa62f845985acc7b5caa4d6c389ac1b507d223b51e942f6f95649c0bf2891"
}
NP = 10**9


def to_ns(seconds):
    v = Decimal(seconds)*NP
    check(v == int(v), "nanosecond precision")
    return int(v)


def cap_data(row):
    # The printed duration at each height is cumulative within one and the same process.
    log = rr.unpack(row["log"]).decode()
    start, = re.findall(r"initialized real 65515-key test genesis in ([0-9.]+)s",log)
    times = re.findall(r"actual admitted height (\d+), elapsed ([0-9.]+)s",log)
    check([int(h) for h,t in times] == list(range(1,21)), "all 20 height clocks")
    full = {0:0, **{int(i):to_ns(t)-to_ns(start) for i,t in times}}
    hidden = {k:full[k] for k in [0,16,20]}
    exact, coarse = envelope(full), envelope(hidden)
    for metric, data in exact.items():
        a,b = data["peak"]
        lo,hi = coarse[metric]["peak"]
        check(lo <= a == b <= hi, "known intervals fit coarse projections")
    return dict(genesis_ns=to_ns(start), after_genesis_ns=list(full.values()), exact=exact,
                hypothetical_coarsening_0_16_20=coarse)


def observation(row, count):
    # External samples after emission are ordered. They are not internal phase timers.
    job = row["result"]
    before = job["before"]["cpu"]["usage_usec"]
    events = rr.parts(rr.unpack(row["events"]))[:count]
    text = rr.unpack(row["log"]).splitlines()
    positions = [[0,0,0]]
    for i,e in enumerate(events,1):
        marker = json.loads(text[e["index"]].split(b"native-growth-progress ")[1])
        check(marker["height"]==16*i,"fixed progress positions")
        positions.append([16*i,e["elapsed_ns"],e["resources"]["cpu"]["usage_usec"]-before])
    total = dict(cpu_us=job["after"]["cpu"]["usage_usec"]-before, wall_ns=job["elapsed_ns"])
    tail = dict(cpu_us=total["cpu_us"]-positions[-1][2],wall_ns=total["wall_ns"]-positions[-1][1])
    check(min(tail.values())>0 and len(positions)==count+1, "positive residual")
    trace = {}
    for index,label in [(1,"wall_ns"),(2,"cpu_us")]:
        by_height = {x[0]:x[index] for x in positions}
        endpoints = {0:0,count*16:positions[-1][index]}
        aligned = [by_height[i]-by_height[i-16] for i in range(16,count*16+1,16)]
        trace[label] = dict(measured_aligned_16=[min(aligned),max(aligned)],
                            all_points=envelope(by_height,index==1), endpoints=envelope(endpoints,index==1))
    return dict(status=[job["exit"],row["checked"]["reader_exit"]], samples=positions,
                enclosing_service=total, after_last_marker=tail, intervals=trace)


def collect(repo):
    check(sha256((D/"PLAN.md").read_bytes()).hexdigest() ==
          "39d22c274176bf3cffa5d1d0fce8187eeb9e14684cbbf4f8e6e805a253bccf4b","plan")
    for path,stamp in FILES.items():
        check(sha256((E/path).read_bytes()).hexdigest()==stamp,"input "+path)
    # Keep the historical helpers' two different modules named verify isolated.
    cpu = json.loads(subprocess.check_output([sys.executable,"-B",D/"owner_rows.py"]))
    first, failed, done, original = [rr.read(E/p) for p in list(FILES)[:4]]
    selected = [r["name"] for r in original["runs"]["test"]["tests"]]
    selected.extend([first["result"]["test"],done["result"]["test"]])
    control = boundary.report()
    raw = meter.report(done)
    check(raw["growth_case_passed"] and raw["medium"] == "tmpfs" and
          control["growth"]["selector_539"]=="FAIL_DISK_FULL", "retained outcomes")
    check(all(x["checked"]["exe"]==cpu["images"]["release"] for x in (first,failed,done)), "same release")
    cap = cap_data(first)
    growth = observation(done,16)
    failed_case = observation(failed,12)
    for a,b,v in zip(growth["samples"][:-1], growth["samples"][1:], raw["segments"],strict=True):
        check(b[0]==v["height"] and b[1]-a[1]==v["wall_ns"] and b[2]-a[2]==v["cpu_us"], "known records")
    check(growth["after_last_marker"]==dict(cpu_us=raw["after_256_cpu_us"],wall_ns=raw["after_256_wall_ns"]),
          "end crossing and other work")
    check(failed_case["enclosing_service"]["wall_ns"]==control["growth"]["elapsed_ns"], "interrupted")
    one = control["quarter_core_preallocated"]
    two = raw["service"]
    seconds = 180*60
    combined = one["cpu_us"]+two["cpu_us"]
    pressure = dict(enclosing_463=one, enclosing_539=two, nominal_seconds=seconds,
                    growth_over_ns=two["elapsed_ns"]-seconds*NP, sum_group_cpu_us=combined,
                    serial_sum_wall_ns=one["elapsed_ns"]+two["elapsed_ns"],
                    cpu_fraction_if_same_demand=str(Fraction(combined,seconds*10**6)),
                    nominal_quarter_excess_us=combined-seconds*250_000)
    check(pressure["growth_over_ns"]>0 and pressure["nominal_quarter_excess_us"]>0,
          "conditional budget comparison")
    old = D/"records"/"matrix.json"
    if repo is None:
        check(sha256(old.read_bytes()).hexdigest() ==
              "f039baf47f6921b2c3424806b2b212986f0dc5ccbf6133b769deb2474513f50c","stored matrix")
    matrix = inspect(repo,selected) if repo is not None else rr.read(old)
    bundle = dict(sources=FILES, selectors=selected, capacity=cap, growth= growth,
                  interrupted=failed_case, conditional_budget=pressure,
                  hosted_results_in_this_sample=0,production=False,qualification="HOLD_NO_GO")
    return {"matrix.json":matrix,"windows.json":bundle,"receipts.json":cpu}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo",type=Path)
    parser.add_argument("--out",type=Path)
    opt = parser.parse_args()
    check(not opt.out or opt.repo,"source required to emit new files")
    result = collect(opt.repo)
    if opt.out:
        opt.out.mkdir()
    for name,item in result.items():
        data = (json.dumps(item,sort_keys=True,separators=(",",":"))+"\n").encode()
        if opt.out:
            (opt.out/name).write_bytes(data)
        else:
            check((D/"records"/name).read_bytes()==data,name)
    print("verified original receipt readers and extrema" + (" with V10b source" if opt.repo else " using saved matrix"))
