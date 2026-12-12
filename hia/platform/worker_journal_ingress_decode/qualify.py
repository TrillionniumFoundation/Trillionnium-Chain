"""Complete original/native MessageIngressRecord qualification with retained ordinary observations."""
from pathlib import Path
import ast
import base64
import concurrent.futures
import copy
import gzip
import hashlib
import json
import os
import re
import tarfile
import tomllib
import struct
import subprocess
import sys
import time
import traceback

from . import build, original
from hia.platform.qualification_preflight import COMMAND, require_audit
from hia.platform.worker_journal_next_task.dependency_profile import profile as dependency_profile, require_current_locks
from .authoring import generate_parser
from .qualification.cases import cases
from .qualification.observe import normalize_original, unexpected_original, text_file, original_response, native_response

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
U64 = (1 << 64)-1


def require(value, message):
    if not value:
        raise ValueError(message)


def load(path):
    def unique(pairs):
        result={}
        for key,value in pairs:
            require(key not in result,"Duplicate evidence JSON key")
            result[key]=value
        return result
    return json.loads(Path(path).read_bytes(),object_pairs_hook=unique)


def source_paths():
    paths={p for p in HERE.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    paths.update(ROOT/"hia"/name for name in build.INPUTS)
    paths.update(ROOT/name for name in (
        "hia/components.json","hia/toolchain.lock.json","rust-toolchain.toml",
        "trillionnium/Cargo.toml","trillionnium/Cargo.lock","tests/fuzz/Cargo.lock",
        "trillionnium/crates/trnm-worker-agent/src/main.rs",
        "hia/platform/worker_journal_next_task/authoring/parser_sources.json",
        "hia/tests/test_worker_journal_ingress_decode.py","scripts/project-preflight.sh",
        "scripts/ci/project_boundary.py","PROJECT_ID","PROJECT_BOUNDARY.json",
        "config/portability-inventory-v1.json"))
    paths.update((ROOT/"trillionnium/crates").glob("*/Cargo.toml"))
    todo=[p for p in paths if p.suffix==".py"];checked=set()
    def add_module(parts):
        if not parts or parts[0]!="hia":
            return
        for width in range(1,len(parts)+1):
            init=ROOT.joinpath(*parts[:width],"__init__.py")
            if init.is_file() and init not in paths:
                paths.add(init);todo.append(init)
        module=ROOT.joinpath(*parts).with_suffix(".py")
        if module.is_file() and module not in paths:
            paths.add(module);todo.append(module)
    while todo:
        path=todo.pop()
        if path in checked:
            continue
        checked.add(path)
        package=list(path.relative_to(ROOT).with_suffix("").parts[:-1])
        for node in ast.walk(ast.parse(path.read_text(),filename=str(path))):
            if isinstance(node,ast.Import):
                for name in node.names:add_module(name.name.split("."))
            elif isinstance(node,ast.ImportFrom):
                prefix=(package[:len(package)-node.level+1] if node.level else [])
                base=prefix+(node.module.split(".") if node.module else [])
                add_module(base)
                for name in node.names:
                    if name.name!="*":add_module(base+name.name.split("."))
    for path in paths:
        require(path.is_file() and not path.is_symlink(),"Missing/linked qualification source: "+str(path))
    return sorted(paths)


def sources():
    return {str(path.relative_to(ROOT)):original.identity(path) for path in source_paths()}


def retained(directory):
    return {str(p.relative_to(directory)):original.identity(p)
            for p in sorted(Path(directory).rglob("*")) if p.is_file()
            and p != Path(directory)/"qualification.json"}


def rows(path):
    with text_file(path,"r") as stream:
        for line in stream:
            yield json.loads(line)


def make_corpus(path):
    counts={};seen=set();largest=0
    with gzip.open(path,"xt",encoding="utf-8",compresslevel=3) as stream:
        for row in cases():
            raw=row.pop("raw")
            require(row["name"] not in seen,"Repeated corpus case name")
            seen.add(row["name"]);largest=max(largest,len(raw))
            counts[row["group"]]=counts.get(row["group"],0)+1
            row.update({"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
                        "base64":base64.b64encode(raw).decode("ascii")})
            stream.write(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n")
    return {"cases":len(seen),"groups":counts,"largest_input":largest,
            "identity":original.identity(path)}


def corpus_roster(path):
    result={}
    for row in rows(path):
        raw=base64.b64decode(row["base64"],validate=True)
        require(len(raw)==row["bytes"] and hashlib.sha256(raw).hexdigest()==row["sha256"],
                "Retained corpus bytes differ")
        require(row["name"] not in result,"Duplicate retained corpus case")
        result[row["name"]]={key:row[key] for key in ("bytes","sha256","group")}
    return result


def decode_record(row):
    encoded=base64.b64decode(row["result_base64"],validate=True)
    require(hashlib.sha256(encoded).hexdigest()==row["result_sha256"],
            "Retained native ingress result bytes differ")
    words,value=native_response(encoded,row["status"])
    require(words==row["words"] and value==row["normalized"],
            "Native ingress normalization differs from actual public wire")
    return value,encoded


def compare(directory,backend,roster):
    expected={name for name,row in roster.items()
              if backend!="direct" or row["bytes"]+2048<=1<<20}
    observed=set();original_seen=set();success=0;errors=0;unexpected=0
    native=iter(rows(directory/(backend+".jsonl.gz")))
    for actual in rows(directory/"original.jsonl.gz"):
        name=actual["name"]
        require(name in roster and name not in original_seen
                and actual["input_sha256"]==roster[name]["sha256"],
                "Original ingress observer input roster differs")
        original_seen.add(name)
        encoded=base64.b64decode(actual["result_base64"],validate=True)
        require(hashlib.sha256(encoded).hexdigest()==actual["result_sha256"],
                "Actual original ingress response bytes differ")
        observation=original_response(encoded);normal=normalize_original(observation)
        token=unexpected_original(observation)
        require(observation==actual["observation"] and normal==actual["normalized"]
                and actual["unexpected"]==(list(token) if token is not None else None),
                "Original normalization differs from actual Rust response")
        if name not in expected:
            continue
        candidate=next(native,None)
        require(candidate is not None and candidate["name"]==name and name not in observed
                and candidate["input_sha256"]==actual["input_sha256"],
                "Native ingress observation row/order/input differs")
        value,published=decode_record(candidate)
        require(value==normal,"Original/native complete ingress semantics differ: "+name)
        if normal["ok"]:
            require(encoded[16:]==published[256:],
                    "Complete original/native WJINGE01 typed wire differs: "+name)
        if token is not None:
            kind,bits=token
            require(candidate["words"][6]==kind and (bits is None or candidate["words"][7]==bits),
                    "Original unexpected token kind/numeric bits differ: "+name)
            unexpected+=1
        observed.add(name)
        if normal["ok"]:success+=1
        else:errors+=1
    require(original_seen==set(roster) and observed==expected and next(native,None) is None,
            "Incomplete complete ingress observation roster")
    return {"cases":len(observed),"success":success,"errors":errors,
            "unexpected_token_checks":unexpected,"differences":0}


def invoke(directory,kind,library,corpus,*,capacity_cases=None):
    name=kind+("-capacity" if capacity_cases is not None else "")
    request={"kind":kind,"library":str(library),"library_sha256":original.identity(library)["sha256"],
             "corpus":str(corpus),"corpus_sha256":original.identity(corpus)["sha256"],
             "output":str(directory/(name+".jsonl.gz"))}
    if capacity_cases is not None:
        request["capacity_cases"]=capacity_cases
    original.save(directory/(name+".request.json"),request)
    stdout,stderr,command=original.run(directory,name,
        [sys.executable,"-I","-S","-B",HERE/"qualification/observe.py"],
        cwd=ROOT,timeout=240,input=json.dumps(request).encode())
    require(not stderr,"Unexpected ordinary observer diagnostic: "+name)
    result=json.loads(stdout)
    require(result["status"]=="COMPLETE" and result["kind"]==kind,
            "Ordinary observer completion differs")
    return result,command


def capacity_cases():
    from .qualification.cases import BASE,encoded
    raw=encoded(BASE)
    result=[]
    def add(name,data,out,scratch,status):
        result.append({"name":name,"base64":base64.b64encode(data).decode(),
                       "output_capacity":out,"scratch_capacity":scratch,"expected_status":status})
    for out in (0,255,2047):
        add("empty-short-"+str(out),b"",out,2048,100)
    add("empty-exact",b"",2048,2048,4)
    for out in (0,255,2047,2048+len(raw)-1):
        add("value-output-short-"+str(out),raw,out,2048+len(raw),100)
    for scratch in (0,2047,2048+len(raw)-1):
        add("value-scratch-short-"+str(scratch),raw,2048+len(raw),scratch,100)
    add("value-exact",raw,2048+len(raw),2048+len(raw),0)
    return result


def negative_controls(directory):
    baseline=load(directory/"selfhost/build.json")
    changes=(
        ("source-after",lambda p:p["source_after"].pop(build.SOURCE)),
        ("private-context",lambda p:p.update(private_bytes=2047)),
        ("invented-byte-cap",lambda p:p.update(semantic_input_limit=2048)),
        ("strict-value-substitution",lambda p:p.update(strict_value_substitution=True)),
        ("wrong-object",lambda p:p["object"].update(sha256="0"*64)),
        ("failed-compiler",lambda p:p["compiler_invocation"].update(exit_code=1)),
        ("direct-span-cap-on-selfhost",lambda p:p.update(foreign_span_limit=1<<20)),
        ("whole-worker-claim",lambda p:p.update(whole_worker_native=True)),
    )
    before=retained(directory/"selfhost")
    result=[]
    for name,change in changes:
        candidate=copy.deepcopy(baseline);change(candidate)
        try:build.verify(directory/"selfhost",override=candidate)
        except (ValueError,KeyError,TypeError) as error:
            result.append({"name":name,"refused":True,"reason":str(error),
                           "modified_executable_executed":False})
        else:raise AssertionError("Offline build evidence control accepted: "+name)
    require(retained(directory/"selfhost")==before,"Offline controls changed original build evidence")
    return result



def verify_original(directory,source_root):
    op=load(directory/"build.json")
    require(op["schema"]=="trnm.original-ingress-record-build.v2"
            and op["dependency_profile"]==dependency_profile()
            and op["full_lock_sha256"]==original.graph.LOCK_SHA256,
            "Original build current dependency profile differs")
    require_current_locks(source_root)
    require((directory/"dependencies/Cargo.lock").read_bytes()==original.graph.projected_lock()
            and op["projected_lock"]==original.identity(directory/"dependencies/Cargo.lock"),
            "Original retained complete projected lock differs")
    require(op["status"]=="PASS" and op["main"]["sha256"]==original.MAIN_SHA256
            and op["original_type"]["sha256"]==original.TYPE_SHA256
            and op["original_complete_derived_type_unchanged"] is True
            and op["full_worker_suite_run"] is False,
            "Actual original complete type/observer scope differs")
    main=(source_root/"trillionnium/crates/trnm-worker-agent/src/main.rs").read_bytes()
    require(hashlib.sha256(main).hexdigest()==original.MAIN_SHA256,"Captured original defining source differs")
    declaration=original.declarations(main)
    template=(source_root/"hia/platform/worker_journal_ingress_decode/qualification/oracle.rs").read_bytes()
    require(template.count(b"/* ORIGINAL_TYPES */")==1
            and declaration==(directory/"OriginalTypes.rs").read_bytes()
            and template.replace(b"/* ORIGINAL_TYPES */",declaration)==(directory/"oracle.rs").read_bytes(),
            "Original observer does not contain both complete unchanged captured types")
    require(original.identity(directory/"oracle.so")==op["library"]
            and original.identity(directory/"oracle.rs")==op["fixture"],
            "Actual original observer/library bytes differ")
    original.graph.check_metadata((directory/"cargo-metadata.stdout.raw").read_bytes())
    for name,record in op["tools"].items():
        require(original.identity(directory/(name+"-retained"))==
                {k:record[k] for k in ("bytes","sha256")},"Retained original compiler differs")
    for label in ("rustc-version","cargo-metadata","cargo-build","rustc-original"):
        command=load(directory/(label+".command.json"))
        require(command["exit_code"]==0 and command["timed_out"] is False
                and original.identity(directory/(label+".stdout.raw"))==command["stdout"]
                and original.identity(directory/(label+".stderr.raw"))==command["stderr"],
                "Actual original command/raw streams differ")
        if label.startswith("cargo-"):
            require("--offline" in command["argv"] and "--locked" in command["argv"],
                    "Original dependency graph was not locked and offline")
    for name,expected in {**op["rlibs"],**op["proc_macros"]}.items():
        require(original.identity(directory/name)==expected,"Actual original dependency differs")
    lock=tomllib.loads((directory/"dependencies/Cargo.lock").read_text())
    locked={(r["name"],r["version"]):r for r in lock["package"]}
    checks=op["complete_serde_sources_checked"]
    require(set(checks)=={"serde","serde_core","serde_derive","serde_json"},
            "Incomplete original Serde source archive roster")
    for name,record in checks.items():
        package=name+"-"+record["version"]
        path=directory/"package-archives"/(package+".crate")
        require(original.identity(path)==record["archive"]
                and record["archive"]["sha256"]==record["package_checksum"]
                    ==locked[(name,record["version"])]["checksum"]
                and record["cached_inputs_equal_complete_locked_archive"] is True,
                "Complete original source archive is not bound to Cargo.lock")
        members={}
        with tarfile.open(path,"r:gz") as archive:
            for member in archive:
                pure=Path(member.name)
                require(not pure.is_absolute() and ".." not in pure.parts
                        and pure.parts and pure.parts[0]==package,
                        "Noncanonical retained original package member")
                if member.isdir():
                    continue
                require(member.isfile() and len(pure.parts)>=2,
                        "Unexpected retained original package member")
                relative=Path(*pure.parts[1:]).as_posix()
                require(relative not in members,"Duplicate retained original package member")
                raw=archive.extractfile(member).read()
                members[relative]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
                if relative.endswith(".rs") or relative=="Cargo.toml":
                    require((directory/"complete-serde-source"/name/relative).read_bytes()==raw,
                            "Captured compiled original source differs from locked archive")
        require(members==record["files"],"Original complete package source inventory differs")
    return op


def verify(directory):
    directory=Path(directory);proof=load(directory/"qualification.json")
    require_audit(directory,prefix="preflight.")
    require(load(directory/"preflight.command.json")==load(directory/"preflight.receipt.json"),
            "Retained audit preflight command and receipt differ")
    require(proof["schema"]=="trnm.complete-ingress-record-qualification.v3"
            and proof["dependency_profile"]==dependency_profile()
            and proof["status"]=="COMPLETE_ORIGINAL_DIRECT_SELFHOST_PASS"
            and proof["source_before"]==proof["source_after"]
            and proof["historical_held_gates_changed"] is False
            and proof["whole_worker_native"] is False and proof["rust_retired"] is False,
            "MessageIngressRecord qualification source/scope differs")
    for name,expected in proof["source_before"].items():
        require(original.identity(directory/"source"/name)==expected,"Captured qualification source differs")
    require(retained(directory)==proof["retained"],"Complete MessageIngressRecord retained payload roster differs")
    for backend in ("direct","selfhost"):
        require(build.verify(directory/backend)==proof["libraries"][backend],
                "Actual native MessageIngressRecord product differs")
    verify_original(directory/"original",directory/"source")
    roster=corpus_roster(directory/"cases.jsonl.gz")
    require(len(roster)==proof["corpus"]["cases"]
            and max(r["bytes"] for r in roster.values())==proof["corpus"]["largest_input"],
            "Complete recorded corpus domain differs")
    for backend in ("direct","selfhost"):
        require(compare(directory,backend,roster)==proof["comparisons"][backend],
                "Recorded MessageIngressRecord semantic comparison differs")
        expected=capacity_cases()
        actual=list(rows(directory/(backend+"-capacity.jsonl.gz")))
        require(len(actual)==len(expected)
                and all(a["name"]==e["name"] and a["status"]==e["expected_status"]
                        and (a["status"]!=100 or a.get("preserved") is True)
                        for a,e in zip(actual,expected,strict=True)),
                "Actual ordinary capacity observations differ")
    require(len(proof["offline_controls"])==8
            and all(r["refused"] and r["modified_executable_executed"] is False
                    for r in proof["offline_controls"]),
            "Offline evidence-control scope differs")
    return {"status":"INDEPENDENT_COMPLETE_READBACK_PASS","source_files":len(proof["source_before"]),
            "retained_files":len(proof["retained"]),"cases":len(roster),
            "selfhost_cases":proof["comparisons"]["selfhost"]["cases"],
            "direct_cases":proof["comparisons"]["direct"]["cases"]}


def qualify(directory):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=False)
    started=time.monotonic();phase="preflight"
    try:
        _,_,preflight=original.run(directory,"preflight",COMMAND,cwd=ROOT,timeout=30)
        original.save(directory/"preflight.receipt.json",preflight)
        require_audit(directory,prefix="preflight.")
        require_current_locks(ROOT)
        before=sources()
        for name,expected in before.items():
            src=ROOT/name;dst=directory/"source"/name;dst.parent.mkdir(parents=True,exist_ok=True)
            dst.write_bytes(src.read_bytes())
            require(original.identity(dst)==expected,"Source changed during capture")
        phase="native-build"
        libraries={};products={}
        for backend in ("direct","selfhost"):
            libraries[backend],products[backend]=build.build(directory/backend,backend)
        phase="original-build"
        libraries["original"],op=original.compile_original(directory/"original")
        phase="corpus"
        corpus=directory/"cases.jsonl.gz";corpus_proof=make_corpus(corpus)
        roster=corpus_roster(corpus)
        phase="ordinary-calls"
        completions={}
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            jobs={name:pool.submit(invoke,directory,name,library,corpus)
                  for name,library in libraries.items()}
            for name,future in jobs.items():
                completions[name]=future.result()[0]
        comparisons={name:compare(directory,name,roster) for name in ("direct","selfhost")}
        phase="capacity-contract"
        for name in ("direct","selfhost"):
            invoke(directory,name,libraries[name],corpus,capacity_cases=capacity_cases())
        phase="offline-readback-controls"
        controls=negative_controls(directory)
        after=sources();require(before==after,"MessageIngressRecord qualification inputs changed")
        proof={"schema":"trnm.complete-ingress-record-qualification.v3",
               "status":"COMPLETE_ORIGINAL_DIRECT_SELFHOST_PASS",
               "dependency_profile":dependency_profile(),
               "source_before":before,"source_after":after,
               "libraries":{name:original.identity(path) for name,path in libraries.items()},
               "corpus":corpus_proof,"completions":completions,"comparisons":comparisons,
               "capacity_calls":2*len(capacity_cases()),"offline_controls":controls,
               "original_type_sha256":original.TYPE_SHA256,
               "typed_wire_magic":"WJINGE01","typed_wire_count":1,
               "original_graph_freshly_built":True,"original_type_inserted_unchanged":True,
               "selfhost_object_sha256":build.OBJECT_SHA256,
               "business_semantics_in_genuine_hia":True,"runtime_host_business_proxy":False,
               "direct_foreign_span_limit":1<<20,"selfhost_semantic_input_limit":None,
               "historical_held_gates_changed":False,"independent_dynamic_loader_gate_closed":False,
               "whole_worker_native":False,"rust_retired":False,"production_activation":False,
               "seconds":time.monotonic()-started}
        proof["retained"]=retained(directory)
        original.save(directory/"qualification.json",proof)
        return proof,verify(directory)
    except Exception as error:
        original.save(directory/"failure.json",{"status":"FAIL","phase":phase,
            "error":repr(error),"traceback":traceback.format_exc(),"seconds":time.monotonic()-started})
        raise
