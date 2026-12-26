"""Reconcile service accounting, exact selectors and the budget owned by each dispatch."""
import argparse
from pathlib import Path
import json
import re
import subprocess
import sys
import tempfile
import collect_limits as col

D = col.D
c = col.capture
need = c.need
from replay import NAMES,dispatch,raw

POLICY = {"CPUAccounting":"yes","CPUQuotaPeriodSec":"100ms","MemoryAccounting":"yes",
          "MemoryMax":"2G","MemorySwapMax":"0","TasksAccounting":"yes","TasksMax":"256",
          "Nice":"10","KillMode":"control-group","RuntimeMaxSec":"280s",
          "TimeoutStopSec":"15s","NoNewPrivileges":"yes"}


def binary_ids():
    original = c.read(D.parent/"v10b_original_cpu"/"records.json")
    workspace = c.read(D.parent/"v10b_workspace_cpu"/"workspace.json")
    need(original["commit"] == workspace["commit"] == c.REV,"source")
    out = {k:r["binary_sha256"] for k,r in original["runs"].items()}
    out["workspace"] = workspace["build"]["binaries"]["node"]["sha256"]
    need(len(set(out.values())) == 3, "distinct profiles")
    return out


def row(r,name,pct,filter_count,sequence,source):
    limits = {"cpu.max":f"{1000*pct} 100000","memory.max":"2147483648","memory.swap.max":"0",
              "pids.max":"256"}
    need(r["test"] == name and r["limits"] == limits and r["same_cgroup"] is True and
         r["exit"] == r["reader_exit"] == 0,"effective controls")
    start = r["before"]["cpu"]
    stop = r["after"]["cpu"]
    need(set(stop) == set(start) and all(stop[k]>=start[k]>=0 for k in stop),"counter order")
    delta = {k:stop[k]-start[k] for k in stop}
    need(0 < r["elapsed_ns"] and delta["usage_usec"] > 0 and
         r["after"]["mem"]["memory.peak"] >= r["before"]["mem"]["memory.peak"] > 0,"telemetry")
    need(r["reader"] == dict(result="PASS",scope="named-libtest-execution-only",test=name,
                             executed_tests=1), "reader")
    need(r["sha256"] == r["log"]["sha256"], "receipt")
    data = raw(r["log"])
    prefix = "test "+name+" ... "
    text = data.decode()
    need(text.count(prefix) == text.count("running 1 test\n") == text.count("test result:") == 1,
         "one execution")
    need(re.search(r"^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; "+
                   str(filter_count)+r" filtered out;",text,re.M), "roster")
    if source:
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp)/"out.log"
            log.write_bytes(data)
            gate = subprocess.check_output([sys.executable,"-B","scripts/ci/check_required_native_test.py",
                                            str(log),"--test",name],cwd=source)
            need(json.loads(gate) == r["reader"],"pinned libtest reader")
    lines = text.split(prefix,1)[1].splitlines()
    values = [json.loads(line) for line in lines if line.startswith("{")]
    need(len(values) == 3*len(sequence),"diagnostic count")
    ds = [dispatch(*values[i:i+3]) for i in range(0,len(values),3)]
    need([x["authenticated"] for x in ds] == sequence, "selector order")
    need(sum(x["paid_ns"] for x in ds) <= 1000*delta["usage_usec"], "dispatch containment")
    return dict(wall_ns=r["elapsed_ns"],service_cpu_us=delta["usage_usec"],
                throttled_periods=delta["nr_throttled"],periods=delta["nr_periods"],
                service_peak_bytes_so_far=r["after"]["mem"]["memory.peak"],dispatches=ds)


def profile(name,services,source=None):
    need(len(services) == len(col.ORDER[name]),"replicates")
    arms = []
    for i,(s,pct) in enumerate(zip(services,col.ORDER[name])):
        need(s["systemd_exit"] == 0 and s["exe"] == binary_ids()[name] and
             s["settings"] == dict(POLICY,CPUQuota=f"{pct}%") and len(s["rows"]) == 4, "unit")
        rows = [row(r,n,pct,1803 if name=="workspace" else 1703,seq,source)
                for r,n,seq in zip(s["rows"],NAMES,([False,True],[True],[],[]))]
        arms.append(dict(cpu_percent=pct,pilot=(i==0 and name=="workspace"),selectors=rows))
    return arms


def summary(source=None):
    if source:
        need(subprocess.check_output(["git","rev-parse","HEAD"],cwd=source,text=True).strip() ==
             c.REV and not subprocess.check_output(["git","status","--porcelain"],cwd=source),
             "clean V10b")
    data = {k:profile(k,c.read(D/(k+".json")),source) for k in col.ORDER}
    units = [x for rows in data.values() for x in rows]
    cases = [case for u in units for case in u["selectors"]]
    ds = [v for case in cases for v in case["dispatches"]]
    need(len(units)==13 and len(cases)==52 and len(ds)==39,"denominator")
    need(len({(v["state"],v["parent"]) for v in ds}) == 1,"fixture identity")
    sample = [v for v in units if not v["pilot"]]
    need(sum(v["cpu_percent"]==25 for v in sample)==6 and len(sample)==12,"contrast")
    return dict(profiles=data,native_dispatches=len(ds),named_executions=len(cases),
                raw_services=len(units),controlled_services=len(sample),hosted=False,
                production=False,original_public_service_campaign=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path)
    args = parser.parse_args()
    print(json.dumps(summary(args.source.resolve() if args.source else None),indent=2,sort_keys=True))
