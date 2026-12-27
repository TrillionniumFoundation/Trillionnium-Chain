"""Compare the two explicit routes using unchanged native test functions."""
import argparse
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import zlib

import generate_lease as a
import setup_lease
from generate_lease import check

CASES=(
    "store::append_readback_tests::direct_append_cancellation_at_each_callback_leaves_no_partial_publication",
    "store::append_readback_tests::direct_append_keeps_complete_rows_events_state_and_cold_reopen",
    "store::native_authenticated_tests::native_authenticated_cancellation_rolls_back_all_persistent_components",
    "store::native_authenticated_tests::controlled_final_readback_cancels_inside_transaction_without_corruption_or_partial_rows",
    "store::native_authenticated::post_write_readback::tests::actual_admission_reuses_graphs_and_keeps_original_state_packet_and_reopen",
    "store::native_authenticated::history_arithmetic::tests::every_history_progress_boundary_keeps_cancellation_identity_and_retry",
)
LABEL="LEASE_OBSERVATION "
MODE="TRNM_DEV_LEASE_TEST_MODE"


def binary(stream):
    items=[json.loads(line) for line in stream.read_bytes().splitlines()]
    check(items[-1]==dict(reason="build-finished",success=True),"test build")
    linked=[t for t in items if t["reason"]=="compiler-artifact" and t["target"]["name"]=="trnm_pon_node"
            and t["profile"]["test"] and t.get("executable")]
    check(len(linked)==1,"single test target")
    return Path(linked[0]["executable"]),linked[0]["profile"]


def encode(data):
    return base64.b64encode(zlib.compress(data,9)).decode("ascii")


def raw(part):
    return zlib.decompress(base64.b64decode(part,validate=True)).decode("ascii")


def events(record):
    check(record["exit"]==0 and record["wall_ns"]>0,"completed native case")
    trace=raw(record["stderr"]).splitlines()
    out=raw(record["stdout"])
    check("test "+record["test"]+" ... ok" in out and "1 passed; 0 failed;" in out,"selected original test")
    check("/" not in out and all(r.startswith(LABEL) for r in trace),"only test observations")
    rows=[json.loads(s[len(LABEL):]) for s in trace]
    for r in rows:
        check(len(r)==11 and all(type(k)==int and k>=0 for k in r) and
              r[0]==1 and r[1] in (0,1) and r[2]>0,"one routed walk")
        if record["mode"]==1:
            check(r[3:]==[0]*8,"control uses uninstrumented checkout")
        else:
            check(r[7:]==[int(k>0) for k in r[3:7]],"lazy checkout even on cancellation")
            if r[1]:
                h=r[5]
                check(r[3:7]==[2*h+1,h+1,h,h+1],"all required reads")
    return rows


def verify(data):
    check(data["patch"]==a.PATCHED and
          all(re.fullmatch("[0-9a-f]{64}",data[k]) for k in ["binary","cargo_json"]),"test provenance")
    profile=data["profile"]
    check(profile["test"] and profile["debug_assertions"] and profile["overflow_checks"],"test assertions")
    result=[]
    check(len(data["cases"])==len(CASES)*2,"all comparisons")
    for i,name in enumerate(CASES):
        pair=data["cases"][i*2:i*2+2]
        check([(c["test"],c["mode"]) for c in pair]==[(name,1),(name,2)],"tested pair")
        left,right=map(events,pair)
        check([r[:3] for r in left]==[r[:3] for r in right],"identical callbacks and outcomes")
        result.append(dict(case=name,walks=len(right),uncompleted=sum(not z[1] for z in right),
                           visits=sum(z[2] for z in right),calls=sum(sum(z[3:7]) for z in right),
                           checkouts=sum(sum(z[7:]) for z in right)))
    check(result[0]["uncompleted"]>0,"actual append cancellation inside a routed walk")
    return result


def run(source,stream,output):
    check(setup_lease.pins(source.resolve(),True)==a.PATCHED,"isolated route")
    exe,profile=binary(stream)
    check(not output.exists(),"separate test receipts")
    data=dict(binary=sha256(exe.read_bytes()).hexdigest(),profile=profile,patch=a.PATCHED,
              cargo_json=sha256(stream.read_bytes()).hexdigest(),cases=[])
    for name in CASES:
        for mode in (1,2):
            with tempfile.TemporaryDirectory(dir=output.parent) as work:
                begin=time.perf_counter_ns()
                p=subprocess.run([exe,"--exact",name,"--nocapture","--test-threads=1","--color=never"],
                                 capture_output=True,cwd=work,timeout=300,stdin=subprocess.DEVNULL,
                                 env={MODE:str(mode),"LANG":"C","TMPDIR":work,"RAYON_NUM_THREADS":"2"})
                wall=time.perf_counter_ns()-begin
            row=dict(test=name,mode=mode,exit=p.returncode,wall_ns=wall,
                     stdout=encode(p.stdout),stderr=encode(p.stderr))
            data["cases"].append(row)
            output.write_text(json.dumps(data,sort_keys=True,separators=(",",":"))+"\n")
            print(name,mode,p.returncode,len(events(row)),flush=True)
    check(data["binary"]==sha256(exe.read_bytes()).hexdigest(),"unchanged test target")
    print(json.dumps(verify(data),indent=2))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    p.add_argument("--stream",type=Path)
    p.add_argument("--output",type=Path,default=a.HERE/"native.json")
    args=p.parse_args()
    if args.source:
        run(args.source,args.stream,args.output.resolve())
    else:
        print(json.dumps(verify(json.loads(args.output.read_bytes())),indent=2))
