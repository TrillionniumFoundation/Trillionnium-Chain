"""Quota-limited local entry replays using the original joining fixture and receipts."""
import argparse
import json
from pathlib import Path
import sys

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/"v10b_bootstrap_native"))
import timing
from verify_native import c, case, check, compact, digest, v

PLAN = [[64,100],[64,25],[256,25],[256,100],[256,100],[256,25],[64,25],[64,100],[64,25],[64,100],[256,100],[256,25],[256,25],[256,100],[64,100],[64,25]]
PILOT = ("pilot",64,25,16)
SERIES = [PILOT]+[("r"+str(i),b,p,128) for i,(b,p) in enumerate(PLAN)]
PARTS = ("original","clocks","probes","responses")
TARGET = "367b88d5731f1419a25d8eeef31c9fdd6c7a8999cd502912ea953ce48870f376"


def read(p):
    return json.loads(p.read_bytes())


def header(data):
    prior = read(c.HERE/"observations/full.json")
    check(data["flags"] == prior["flags"] and data["test"] == c.PIN == digest(c.generate()),
          "original observer")
    check(data["build"]["binary"] == TARGET and data["build"]["cargo_json"] ==
          "c1433fe11c7ae3ea5f9d9e94e0223995e845f4f63ecded6fbe045548cbbe92b2" and
          all(data["build"][k]==prior["build"][k] for k in ("linked","rustc","revision","profiles")),
          "same libraries and profile")


def resource(doc,pct):
    check(doc["cpu_percent"]==pct and doc["systemd_exit"]==0 and doc["same"] is True and
          doc["nice"]==10 and doc["limits"]=={"cpu.max":str(pct*1000)+" 100000","pids.max":"256",
          "memory.max":"2147483648","memory.swap.max":"0"}, "read limits")
    s=doc["settings"]
    check(s["CPUQuota"]==str(pct)+"%" and s["MemoryMax"]=="2G" and s["MemorySwapMax"]=="0" and
          s["CPUQuotaPeriodSec"]=="100ms" and s["Nice"]=="10" and s["TasksMax"]=="256" and
          s["NoNewPrivileges"]=="yes" and s["RuntimeMaxSec"]=="500s", "requested limits")
    a,b=doc["before"],doc["after"]
    for m in (a,b):
        check(0<m["mem"]["memory.current"]<=m["mem"]["memory.peak"]<=2**31 and
              0<m["mem"]["pids.current"]<=256, "service resources")
    def delta(field):
        return b["cpu"][field]-a["cpu"][field]
    use=delta("usage_usec")
    n=delta("nr_throttled")
    check(use>0 and 0<=n<=delta("nr_periods") and doc["peak_kib"]>0,"usage")
    return dict(service_cpu_us=use,throttled_periods=n,elapsed_ns=doc["run"]["wall_ns"],
                process_cpu_ns=doc["run"]["cpu_ns"],peak_kib=doc["peak_kib"],
                service_peak_bytes=b["mem"]["memory.peak"])


def packed(root,label,doc,b,n):
    sample,clocks,probes,responses=[json.loads(v.prior.decode(
        (root/(label+"-"+key+".z64")).read_bytes())) for key in PARTS]
    clocks.update(probes=probes,responses=responses)
    raw=compact(dict(history=v.prior.history(n,b),joining=dict(sorted(clocks.items())),sample=sample))
    return case(raw,doc["run"],b,n)["joining"]


def load(root):
    receipt=read(root/"observations.json")
    header(receipt)
    check(receipt["plan"]==PLAN and len(receipt["cases"])==len(SERIES),"complete series")
    prior={(b,n):x for _,b,n,x in timing.v.read(c.HERE/"observations")}
    observations=[]
    for (label,b,pct,n),doc in zip(SERIES,receipt["cases"],strict=True):
        totals=resource(doc,pct)
        x=packed(root,label,doc,b,n)
        check(x["responses"]==prior[(b,n)]["responses"],"replies unchanged")
        observations.append((label,b,pct,n,totals,x))
    return observations


def archive(raw,dest):
    doc=read(raw/"receipt.json")
    header(doc)
    doc.update(plan=read(raw/"plan.json"),cases=[])
    dest.mkdir()
    for label,b,pct,n in SERIES:
        row=read(raw/label/"checked.json")
        resource(row,pct)
        doc["cases"].append(row)
        data=case((raw/label/"native.json").read_bytes(),row["run"],b,n)
        clocks=dict(data["joining"])
        for part,payload in zip(PARTS,(data["sample"],clocks,clocks.pop("probes"),clocks.pop("responses")),strict=True):
            x=compact(payload)
            y=v.prior.encode(x)
            check(len(y)<100000 and v.prior.decode(y)==x,"exact component")
            (dest/(label+"-"+part+".z64")).write_bytes(y)
    (dest/"observations.json").write_bytes(compact(doc))
    return load(dest)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path)
    p.add_argument("directory",type=Path)
    args=p.parse_args()
    obs=archive(args.archive,args.directory) if args.archive else load(args.directory)
    print("verified",len(obs),"quota runs including one pilot")
