"""Resource and result checks for the original preallocated full-capacity case."""
from collections import defaultdict
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_account_cost_limits"))
import inputs as source
from inputs import need,unpack,parts,seal,sha,read,prior
GATE="scripts/ci/check_required_native_test.py"
GATE_DIGEST="6f211d1a23521e9960df94ebd6de63c6c9733489d795eb7d2d4eaac1b790db28"


def collect(folder):
    return dict(result=read(folder/"result.json"),events=seal(folder/"events.jsonl"),
                checked=read(folder/"checked.json"),log=seal(folder/"raw.log"))


def audit(row,index,root=None):
    need(index in (463,539),"case")
    service=source.service(row,index,25)
    c=row["checked"]
    test=row["result"]["test"]
    need(c["settings"]["RuntimeMaxSec"]=={463:"12800s",539:"17200s"}[index]
         and c["settings"]["TimeoutStopSec"]=="15s" and c["settings"]["KillMode"]=="control-group",
         "trial cap")
    text=unpack(row["log"]).decode()
    need(text.count("running 1 test\n")==text.count("test result:")==1 and
         re.findall(r"^test (\S+) \.\.\. ",text,re.M)==[test],"one name")
    match=re.search(r"\ntest result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; "
                    r"1703 filtered out; finished in (\d+\.\d+)s\n\n\Z",text)
    need(match and float(match[1])>0,"release harness")
    if root is not None:
        need(sha((root/GATE).read_bytes())==GATE_DIGEST,"original reader")
        with tempfile.TemporaryDirectory() as output:
            path=Path(output)/"test.log"
            path.write_bytes(unpack(row["log"]))
            got=subprocess.check_output([sys.executable,"-B",GATE,path,"--test",test],cwd=root)
            need(json.loads(got)==c["reader"],"source receipt")
    clocks=parts(unpack(row["events"]))
    before,after=row["result"]["before"],row["result"]["after"]
    need(len(clocks)>0 and service["elapsed_ns"]/1e9+0.01>=float(match[1]),"elapsed")
    points=[before]+[item["resources"] for item in clocks]+[after]
    need(all(a["mem"]["memory.peak"]<=b["mem"]["memory.peak"]for a,b in zip(points,points[1:])),
         "peak progression")
    io={k:after["io_bytes"][k]-before["io_bytes"][k]for k in before["io_bytes"]}
    stats=dict(service=service,harness_s=float(match[1]),samples=len(clocks),io_delta=io,
               cpu_fraction=round(service["cpu_us"]*1000/service["elapsed_ns"],8))
    return stats,text,clocks


def capacity(row,root=None):
    stats,text,clocks=audit(row,463,root)
    lines=text.splitlines()
    def one(pattern):
        result=re.findall(pattern,text,re.M)
        need(len(result)==1,"one terminal field")
        return result[0]
    meta={"463":source.META["463"],"checker":row["checked"]["reader"],
          "genesis":one(r"^authenticated full capacity: initialized (.*)$"),
          "final":one(r"^authenticated full capacity: (accepted.*)$")}
    phases,marks=[],[]
    for q in clocks:
        line=lines[q["index"]]
        if "pon_capacity_phase_v1 " in line:
            phases.append(json.loads(line.split("pon_capacity_phase_v1 ")[1]))
            marks.append(q)
    here=prior.capacity(phases,meta)
    ref=parts(source.RAW["capacity"])
    earlier=prior.capacity(ref,source.META)
    need(meta["genesis"].split(" in ")[0]==source.META["genesis"].split(" in ")[0] and
         meta["final"].split(", elapsed ")[0]==source.META["final"].split(", elapsed ")[0],
         "same origin and end state description")
    need([{k:v for k,v in x.items()if k!="elapsed_seconds"}for x in phases]==
         [{k:v for k,v in x.items()if k!="elapsed_seconds"}for x in ref],"original 218 markers")
    need(stats["harness_s"]+0.01>=here["total_seconds"] and stats["samples"]==219,"scope")
    groups=defaultdict(list)
    for idx in range(0,len(marks),2):
        a,b=marks[idx:idx+2]
        delta=b["resources"]["cpu"]["usage_usec"]-a["resources"]["cpu"]["usage_usec"]
        need(delta>=0,"clock")
        groups[phases[idx]["phase"]].append([phases[idx]["height"],delta,b["elapsed_ns"]-a["elapsed_ns"]])
    phases={}
    for name,pairs in sorted(groups.items()):
        phases[name]=dict(calls=len(pairs),bracket_cpu_us=sum(p[1] for p in pairs),
                          bracket_elapsed_ns=sum(p[2] for p in pairs),
                          native_s=here["phases_seconds"][name],
                          earlier_native_s=earlier["phases_seconds"][name])
    need(sum(p["bracket_cpu_us"]for p in phases.values())<=stats["service"]["cpu_us"] and
         sum(p["bracket_elapsed_ns"]for p in phases.values())<=stats["service"]["elapsed_ns"],
         "disjoint outer brackets")
    return dict(**stats,original=here,earlier=earlier,phase_brackets=phases,
                native_elapsed_ratio=round(here["total_seconds"]/earlier["total_seconds"],6),
                qualification="HOLD_NO_GO",production=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--collect",type=Path)
    p.add_argument("--source",type=Path)
    p.add_argument("--records",type=Path,default=HERE)
    a=p.parse_args()
    file=a.records/"preallocated.json"
    data=collect(a.collect) if a.collect else read(file)
    result=capacity(data,a.source)
    output=a.records/"summary.json"
    if a.collect:
        with file.open("x")as f:
            f.write(source.compact(data))
        with output.open("x")as f:
            f.write(json.dumps(result,sort_keys=True,indent=2)+"\n")
    else:
        need(result==read(output),"published summaries")
    print(json.dumps(result,sort_keys=True))
