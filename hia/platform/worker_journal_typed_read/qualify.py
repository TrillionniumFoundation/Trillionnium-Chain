"""Fresh complete typed read comparisons and ordinary owned C/C++ consumers."""
from pathlib import Path
import argparse
import json
import os
import shutil
import struct
import subprocess
import time
from . import build, contract, fixtures, observe, original

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]

def protocol_cases():
    yield "empty",b"",(),0
    for length in (1,7,8,15,16,23,24,31):
        yield "short-header-"+str(length),bytes(length),(),64
    for kind in (0,3,(1<<64)-1):
        yield "unknown-kind-"+str(kind),struct.pack("<4Q",kind,0,0,0),(),64
    for word in (2,3):
        values=[1,0,0,0];values[word]=1
        yield "reserved-"+str(word),struct.pack("<4Q",*values),(),64
    for length in (0,1,2):
        yield "short-path-"+str(length),struct.pack("<4Q",1,3,0,0)+b"x"*length,(),64
    for length in (1<<63,(1<<64)-1):
        yield "resource-length-"+str(length),struct.pack("<4Q",1,length,0,0),(),71
    yield "extra-argument",b"",("extra",),64

def protocols(directory,original_binary,native_binary):
    directory=Path(directory);directory.mkdir()
    result=[]
    for name,wire,args,expected in protocol_cases():
        target=directory/name;target.mkdir()
        a,ae,ap=observe.execute(target,"original",original_binary,wire,args=args)
        z,ze,zp=observe.execute(target,"native",native_binary,wire,args=args)
        contract.require(ap["exit_code"]==zp["exit_code"]==expected and not ap["timed_out"] and not zp["timed_out"]
                         and not a and not z and not ae and not ze,"Ordinary protocol differs: "+name)
        result.append({"name":name,"exit_code":expected,"status":"PASS"})
    observe.save(directory/"report.json",result)
    return result

def persistent(directory,cases,original_binary,native_binary):
    directory=Path(directory);directory.mkdir()
    selected=("ack-minimal","ingress-minimal","ack-first-typed-error","ingress-filesystem-missing",
              "ack-all-unicode-blank","ingress-alignment-15")
    selected_rows=[next(row for row in cases if row["name"]==name) for name in selected]
    request=b"";kinds=[]
    for row in selected_rows:
        case=json.loads((directory.parent/"cases"/row["name"]/"case.json").read_bytes())
        request+=observe.request(row["kind"],bytes.fromhex(case["path_hex"]));kinds.append(row["kind"])
    a,ae,ap=observe.execute(directory,"original",original_binary,request)
    z,ze,zp=observe.execute(directory,"native",native_binary,request)
    contract.require(ap["exit_code"]==zp["exit_code"]==0 and not ae and not ze
                     and not ap["timed_out"] and not zp["timed_out"],"Persistent ordinary typed read failed")
    expected=observe.original_stream(a,kinds);actual=observe.native_stream(z,kinds);result=[]
    for row,one,two in zip(selected_rows,expected,actual,strict=True):
        target=directory.parent/"cases"/row["name"]
        case=json.loads((target/"case.json").read_bytes());raw=(target/"source.raw").read_bytes()
        value=observe.compare(case,one,two,raw)
        contract.require(value["ok"]==row["comparison"]["ok"],"Persistent result changed")
        result.append({"name":row["name"],"comparison":value})
    report={"status":"PASS","requests":len(result),"results":result}
    observe.save(directory/"report.json",report)
    return report

def consumers(directory,native_library,original_binary):
    directory=Path(directory);directory.mkdir()
    result=[]
    ack1=b'{"ts_unix_ms":340282366920938463463374607431768211455,"task_id":9,"status":"alpha","commit_tx_hash":"","run_id":"run"}'
    ack2=b'{"ts_unix_ms":0,"task_id":10,"status":"beta","reveal_tx_hash":"hash","reason_code":""}'
    ingress1=fixtures.ingress_cases.encoded({**fixtures.ingress_cases.FULL,"created_at_unix_ms":(1<<128)-1})
    ingress2=fixtures.INGRESS
    for name,compiler,standard,optimization in (
        ("c11-O0","cc","c11","-O0"),("c11-O2","cc","c11","-O2"),
        ("cpp17-O0","c++","c++17","-O0"),("cpp17-O2","c++","c++17","-O2")):
        target=directory/name;target.mkdir()
        paths=[]
        for label,raw in (("ack",b" \n"+ack1+b"\n"+ack2+b"\n"),
                          ("ingress",b"\n"+ingress1+b"\n"+ingress2+b"\r\n")):
            path=target/(label+".jsonl");path.write_bytes(raw);path.chmod(0o600);paths.append(path)
        wire=b"".join(observe.request(kind,os.fsencode(path)) for kind,path in enumerate(paths,1))
        observed,stderr,receipt=observe.execute(target,"original-values",original_binary,wire)
        contract.require(receipt["exit_code"]==0 and not receipt["timed_out"] and not stderr,
                         "Actual original consumer values failed")
        for kind,(phase,payload) in enumerate(observe.original_stream(observed,[1,2]),1):
            contract.require(phase==0 and struct.unpack_from("<Q",payload)[0]==2,
                             "Original consumer fixture must contain two successful DTOs")
            (target/("expected-"+str(kind)+".bin")).write_bytes(payload)
        tool=Path(shutil.which(compiler) or compiler).resolve(strict=True)
        tool_identity=build.identity(tool);shutil.copy2(tool,target/"compiler-retained")
        binary=target/"caller"
        argv=[str(tool),"-std="+standard,optimization,"-D_POSIX_C_SOURCE=200809L",
              "-Wall","-Wextra","-Wconversion","-Werror","-I",str(HERE),str(HERE/"caller.c"),
              str(native_library),"-Wl,-z,defs,-z,noexecstack,-z,relro,-z,now",
              "-Wl,-rpath,"+str(Path(native_library).parent),"-o",str(binary)]
        started=time.monotonic()
        p=subprocess.run(argv,capture_output=True,timeout=60)
        (target/"compile.stdout.raw").write_bytes(p.stdout);(target/"compile.stderr.raw").write_bytes(p.stderr)
        compiled={"argv":argv,"exit_code":p.returncode,"timeout_seconds":60,"timed_out":False,
            "seconds":time.monotonic()-started,"compiler":{"path":str(tool),**tool_identity},
            "stdout":build.identity(target/"compile.stdout.raw"),"stderr":build.identity(target/"compile.stderr.raw")}
        observe.save(target/"compile.json",compiled)
        contract.require(p.returncode==0 and not p.stdout and not p.stderr,"Ordinary public consumer build failed: "+name)
        binary.chmod(0o500)
        args=[str(p) for p in paths]+[str(target/"expected-1.bin"),str(target/"expected-2.bin")]
        stdout,stderr,executed=observe.execute(target,"consumer",binary,b"",args=args)
        contract.require(executed["exit_code"]==0 and not executed["timed_out"] and not stderr,
                         "Ordinary owned public consumer failed: "+name)
        observation=json.loads(stdout)
        contract.require(observation=={"status":"PASS","ordinary_public_calls":18,"kinds":2},
                         "Ordinary consumer call coverage differs")
        contract.require(build.identity(tool)==tool_identity,"Consumer compiler changed")
        row={"name":name,**observation,"compiler":tool_identity,"binary":build.identity(binary)}
        observe.save(target/"report.json",row);result.append(row)
    observe.save(directory/"report.json",result)
    return result

def qualify(output):
    out=Path(output);out.mkdir(parents=True,exist_ok=False)
    started=time.monotonic();before=build.sources()
    observe.save(out/"source-before.json",before)
    for name in before:
        target=out/"source"/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,target)
    native,native_proof=build.build(out/"native")
    original_binary,original_proof=original.compile_original(out/"original")
    (out/"cases").mkdir()
    seen=set();results=[];groups={}
    for case in fixtures.ordinary_cases():
        contract.require(case["name"] not in seen,"Duplicate typed fixture name")
        seen.add(case["name"]);groups[case["group"]]=groups.get(case["group"],0)+1
        comparison=observe.paired(out/"cases"/case["name"],case,original_binary,native)
        results.append({"name":case["name"],"kind":case["kind"],"group":case["group"],"comparison":comparison})
    for case in fixtures.full_domain_cases():
        contract.require(case["name"] not in seen,"Duplicate full-domain fixture name")
        seen.add(case["name"]);groups[case["group"]]=groups.get(case["group"],0)+1
        comparison=observe.paired(out/"cases"/case["name"],case,original_binary,native)
        results.append({"name":case["name"],"kind":case["kind"],"group":case["group"],"comparison":comparison})
    protocol=protocols(out/"protocol",original_binary,native)
    stream=persistent(out/"stream",results,original_binary,native)
    public=consumers(out/"consumers",out/"native/owner.so",original_binary)
    after=build.sources();observe.save(out/"source-after.json",after)
    contract.require(after==before==native_proof["source_inputs"],"Typed read source changed during qualification")
    proof={"schema":"trnm.worker-journal-typed-read-qualification.v2","status":"PASS",
           "dependency_profile":original.dependency_profile(),
           "source_inputs":before,"source_after":after,"native":native_proof,"original":original_proof,
           "closed_types":["AckRecord","MessageIngressRecord"],"case_pairs":len(results),
           "cases":results,"groups":groups,"ordinary_protocol_pairs":len(protocol),"protocol":protocol,
           "persistent_stream_pairs":1,"persistent_stream_requests":stream["requests"],
           "consumer_executions":len(public),"consumer_calls":sum(row["ordinary_public_calls"] for row in public),
           "consumers":public,"seconds":time.monotonic()-started,
           "genuine_hia_planner_and_typed_decoders":True,"runtime_host_business_proxy":False,
           "runtime_host_language":False,"whole_worker_native":False,"production_activation":False,
           "historical_loader_hold_resolved":False,"independent_dynamic_loader_qualification":False,
           "allocator_panic_unwind_equivalence":False}
    observe.save(out/"qualification.json",proof)
    from .verification import verify
    checked=verify(out);observe.save(out/"verification.json",checked)
    return proof

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--output",required=True)
    args=parser.parse_args();proof=qualify(args.output)
    print(json.dumps({key:proof[key] for key in ("status","case_pairs","ordinary_protocol_pairs",
        "persistent_stream_requests","consumer_executions","consumer_calls","seconds")},sort_keys=True))
