"""Compare exact native growth to the unmodified V10b reference within service limits."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_capacity_service"))
from resource_run import audit,collect,source,unpack,parts,seal,need,read,sha
OLD=HERE.parent/"v10b_growth_cold"
NATIVE="trillionnium/crates/trnm-pon-node/src/store/growth_reference_tests.rs"
TEST_SHA="db1eec8693aa13c9d1f86d6932eeea1556ada8642192bc82b6666ed9ff83c297"
need(sha((OLD/"verify.py").read_bytes())=="1d0c6d4bffcfd21852b3a57b1547755ef970b1caaf0330229e4989c52621037d"
     and sha((OLD/"execution.json").read_bytes())=="df4ff14b288f2623db741adf0eb34acdcf3e993e74e8c7d3f8c7c9e80462c489",
     "prior reference")
spec=importlib.util.spec_from_file_location("original_growth_cold",OLD/"verify.py")
cold=importlib.util.module_from_spec(spec)
spec.loader.exec_module(cold)
REFERENCE=read(OLD/"execution.json")


def fields(text):
    def records(token):
        return [json.loads(line.split(token,1)[1])for line in text.splitlines()if token in line]
    return records("native-growth-progress "),records("native-growth-reference ")


def accounts(h):
    need(0<=h<=257,"native range")
    if h==257:
        return 65537
    return min(4+256*h,65536)


def plan():
    rows=[]
    for h in range(16,257,16):
        lo=h-16
        total=sum(accounts(j)for j in range(lo+1,h+1))
        need(total==16*(4+256*lo)+256*136-4*(h==256),"state count sum")
        rows.append(dict(height=h,active=accounts(h),created=accounts(h)-accounts(lo),state_sum=total))
    need(sum(r["created"]for r in rows)==65532,"before crossing")
    return rows


def prefix(text,clocks,before):
    native,final=fields(text)
    ref,_=fields(REFERENCE["transcript"])
    need(native and len(native)<=16 and native==ref[:len(native)],"historical marker sequence")
    raw=text.encode().splitlines(keepends=True)
    records=[(j,line)for j,line in enumerate(raw)if b"native-growth-progress "in line]
    need(len(records)<=len(clocks),"unmetered line")
    segments=[]
    prev=dict(elapsed_ns=0,resources=before)
    for (j,line),event,r,job in zip(records,clocks[:len(native)],native,plan()[:len(native)],strict=True):
        resources=event["resources"]
        previous=prev["resources"]
        need(event["index"]==j and event["bytes"]==len(line)and event["on_disk"]>0,
             "emitted record")
        need(r["height"]==job["height"]and r["active_accounts"]==job["active"],"growth count")
        cpu=resources["cpu"]["usage_usec"]-previous["cpu"]["usage_usec"]
        elapsed=event["elapsed_ns"]-prev["elapsed_ns"]
        need(cpu>0 and elapsed>0,"positive bracket")
        segments.append(dict(**job,cpu_us=cpu,wall_ns=elapsed,scratch_bytes=event["on_disk"],
                          peak_bytes=resources["mem"]["memory.peak"],
                          block_reads=resources["io_bytes"]["rbytes"]-previous["io_bytes"]["rbytes"],
                          block_writes=resources["io_bytes"]["wbytes"]-previous["io_bytes"]["wbytes"]))
        prev=event
    return segments


def report(row,root=None):
    if root is not None:
        need(sha((root/NATIVE).read_bytes())==TEST_SHA,"pinned source")
    stats,text,clocks=audit(row,539,root)
    verified=cold.verify(dict(transcript=text,gate=row["checked"]["reader"]))
    data,results=fields(text)
    need((data,results)==fields(REFERENCE["transcript"])and len(results)==1,"complete readback")
    receipt=results[0]
    need(row["checked"]["exe"]==REFERENCE["binary_sha256"],"same executable")
    exported=unpack(row["exported"])
    need(json.loads(exported)==receipt,"matching immutable export")
    outcome=row["result"]
    medium=outcome["measurement_fs"]
    need(medium in ("tmpfs","ext2/ext3"),"filesystem")
    if medium=="ext2/ext3":
        need(outcome["low_free"]>=2**31 and not outcome["aborted"],"free space guard")
    need(len(clocks)==18 and all(e["on_disk"]is None for e in clocks[16:]),"16 progress, result, status")
    segments=prefix(text,clocks,outcome["before"])
    need(len(segments)==16,"all 16 progress records")
    service=stats["service"]
    tail_cpu=service["cpu_us"]-sum(p["cpu_us"]for p in segments)
    tail_wall=service["elapsed_ns"]-sum(p["wall_ns"]for p in segments)
    need(tail_cpu>0 and tail_wall>0,"unallocated time including crossing")
    return dict(**stats,medium=medium,low_free=outcome.get("low_free"),original_checks=verified,
                segments=segments,after_256_cpu_us=tail_cpu,after_256_wall_ns=tail_wall,
                root=receipt["after_reopen"]["state_root"],tip=receipt["after_reopen"]["tip"],
                total_post_state_accounts=accounts(257)+sum(p["state_sum"]for p in segments),
                growth_case_passed=True,production=False,qualification="HOLD_NO_GO")


def capture(path):
    return dict(**collect(path),exported=seal(path/"snapshot/native.json"))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    p.add_argument("--capture",type=Path)
    p.add_argument("receipt",type=Path)
    a=p.parse_args()
    row=capture(a.capture)if a.capture else read(a.receipt)
    result=report(row,a.source)
    if a.capture:
        with a.receipt.open("x")as f:
            f.write(source.compact(row))
    print(source.compact(result),end="")
