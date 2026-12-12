"""Complete original/native SubmissionRecord qualification with retained ordinary observations."""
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
from hia.platform.worker_journal_log_encode import build as serializer_build
from .authoring import generate_parser
from .qualification.cases import cases, record
from .qualification.observe import normalize_original, unexpected_original, text_file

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
    paths.update(ROOT/"hia"/name for name in {*build.INPUTS,*serializer_build.INPUTS})
    paths.update(ROOT/name for name in (
        "hia/components.json","hia/toolchain.lock.json","rust-toolchain.toml",
        "trillionnium/Cargo.toml","trillionnium/Cargo.lock","tests/fuzz/Cargo.lock",
        "trillionnium/crates/trnm-worker-agent/src/main.rs",
        "trillionnium/crates/trnm-worker-agent/src/commit_salt.rs",
        "hia/platform/worker_journal_next_task/authoring/parser_sources.json",
        "hia/tests/test_worker_journal_submission_decode.py","scripts/project-preflight.sh",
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
    counts={};seen=set();largest=0;pipeline=0
    with gzip.open(path,"xt",encoding="utf-8",compresslevel=3) as stream:
        for row in cases():
            raw=row.pop("raw")
            require(row["name"] not in seen,"Repeated corpus case name")
            seen.add(row["name"]);largest=max(largest,len(raw))
            counts[row["group"]]=counts.get(row["group"],0)+1
            pipeline+=int(row["pipeline"])
            row.update({"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
                        "base64":base64.b64encode(raw).decode("ascii")})
            stream.write(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n")
    return {"cases":len(seen),"groups":counts,"largest_input":largest,
            "pipeline_cases":pipeline,"identity":original.identity(path)}


def corpus_roster(path):
    result={}
    for row in rows(path):
        raw=base64.b64decode(row["base64"],validate=True)
        require(len(raw)==row["bytes"] and hashlib.sha256(raw).hexdigest()==row["sha256"],
                "Retained corpus bytes differ")
        require(row["name"] not in result and isinstance(row["pipeline"],bool),
                "Duplicate/invalid retained corpus case")
        result[row["name"]]={key:row[key] for key in ("bytes","sha256","group","pipeline")}
    return result


def decode_record(row):
    if row["status"]==101:
        expected={"ok":False,"private_utf8":True,"code":101}
        require(row["preserved"] is True and row["normalized"]==expected,
                "Invalid UTF-8 str admission changed caller outputs")
        return expected
    encoded=base64.b64decode(row["result_base64"],validate=True)
    require(hashlib.sha256(encoded).hexdigest()==row["result_sha256"] and len(encoded)>=256,
            "Retained native result bytes differ")
    words=struct.unpack("<32Q",encoded[:256])
    require(list(words)==row["words"] and words[1]==len(encoded),"Native header transport differs")
    if row["status"]:
        require(words[0]==int.from_bytes(b"WJSUBD01","little")
                and words[5]==row["status"] and len(encoded)==256 and words[12:]==(0,)*20,
                "Error published a successful typed wire")
        value={"ok":False,"line":words[2],"column":words[3],"category":words[4],
               "code":words[5],"field":words[10],"length":words[11]}
    else:
        require(words[0]==int.from_bytes(b"WJLOGR01","little") and words[2]==3
                and words[15]==63 and words[1]==256+words[28]
                and words[5] in (0,1) and (words[5] or words[6]==0)
                and all(words[i]==0 for i in (3,4,*range(7,12),*range(29,32))),
                "Native complete SubmissionRecord wire header differs")
        values=[];spans=[]
        for i in range(6):
            at,length=words[16+2*i:18+2*i]
            require(at+length<=words[28],"Typed string exceeds published arena")
            values.append(encoded[256+at:256+at+length].decode("utf-8"));spans.append((at,at+length))
        ordered=sorted((a,z) for a,z in spans if a!=z)
        require(sum(z-a for a,z in spans)==words[28]
                and all(a[1]<=z[0] for a,z in zip(ordered,ordered[1:])),
                "Native published string arena partition differs")
        value={"ok":True,"value":{"ts_unix_ms":str(words[12]|words[13]<<64),
            "task_id":words[14],"worker":values[0],"nonce":words[6] if words[5] else None,
            **dict(zip(("commit_hash","result_hash","salt_hex","commit_cmd","reveal_cmd"),
                       values[1:],strict=True))}}
    require(value==row["normalized"],"Native normalized record differs from actual published bytes")
    return value


def serialized_bytes(row):
    raw=base64.b64decode(row["serializer_result_base64"],validate=True)
    require(row["serializer_status"]==0 and row["same_live_decoder_output_passed_directly"] is True
            and row["serializer_input_sha256"]==row["result_sha256"]
            and hashlib.sha256(raw).hexdigest()==row["serializer_result_sha256"]
            and len(raw)>=16 and raw[:8]==b"WJLOGJ01"
            and int.from_bytes(raw[8:16],"little")==len(raw)-16,
            "Actual native serializer composition transport differs")
    return raw[16:]


def compare(directory,backend,roster):
    expected={name for name,row in roster.items()
              if (backend!="direct" or row["bytes"]+1024<=1<<20)
              and (backend!="pipeline" or row["pipeline"])}
    observed=set();success=0;errors=0;unexpected=0;private_utf8=0
    native=iter(rows(directory/(backend+".jsonl.gz")))
    for actual in rows(directory/"original.jsonl.gz"):
        name=actual["name"]
        require(name in roster and actual["input_sha256"]==roster[name]["sha256"],
                "Original observer input roster differs")
        normal=normalize_original(actual["observation"])
        token=unexpected_original(actual["observation"])
        require(normal==actual["normalized"]
                and actual["unexpected"]==(list(token) if token is not None else None),
                "Original normalized observation differs from actual diagnostic")
        if name not in expected:continue
        candidate=next(native,None)
        require(candidate is not None and candidate["name"]==name and name not in observed
                and candidate["input_sha256"]==actual["input_sha256"],
                "Native observation row/order/input differs")
        require(decode_record(candidate)==normal,"Original/native SubmissionRecord semantics differ: "+name)
        if token is not None:
            kind,bits=token
            require(candidate["words"][6]==kind and (bits is None or candidate["words"][7]==bits),
                    "Original unexpected-token kind/numeric bits differ: "+name)
            unexpected+=1
        if backend=="pipeline":
            require(normal["ok"] and serialized_bytes(candidate)==actual["observation"]["serialized_utf8"].encode("utf-8"),
                    "Actual native decode/serialize differs from original from_str/to_vec: "+name)
        observed.add(name)
        if normal["ok"]:success+=1
        else:errors+=1
        private_utf8+=int(normal.get("private_utf8",False))
    require(observed==expected and next(native,None) is None,"Incomplete native observation roster")
    return {"cases":len(observed),"success":success,"errors":errors,
            "unexpected_token_checks":unexpected,"private_utf8_refusals":private_utf8,"differences":0}


def invoke(directory,kind,library,corpus,*,capacity_cases=None,serializer_library=None):
    name=kind+("-capacity" if capacity_cases is not None else "")
    request={"kind":kind,"library":str(library),"library_sha256":original.identity(library)["sha256"],
             "corpus":str(corpus),"corpus_sha256":original.identity(corpus)["sha256"],
             "output":str(directory/(name+".jsonl.gz"))}
    if capacity_cases is not None:request["capacity_cases"]=capacity_cases
    if serializer_library is not None:
        request.update(serializer_library=str(serializer_library),
                       serializer_library_sha256=original.identity(serializer_library)["sha256"])
    original.save(directory/(name+".request.json"),request)
    stdout,stderr,command=original.run(directory,name,
        [sys.executable,"-I","-S","-B",HERE/"qualification/observe.py"],
        cwd=ROOT,timeout=240,input=json.dumps(request,sort_keys=True,separators=(",",":")).encode())
    require(not stderr,"Unexpected ordinary observer diagnostic: "+name)
    result=json.loads(stdout)
    require(result["status"]=="COMPLETE" and result["kind"]==kind,"Ordinary observer completion differs")
    return result,command


def capacity_cases():
    raw=record((b"0",b"1",b'"worker"',b"null",b'""',b'""',b'""',b'""',b'""'))
    result=[]
    def add(name,data,out,scratch,status):
        result.append({"name":name,"base64":base64.b64encode(data).decode(),
                       "output_capacity":out,"scratch_capacity":scratch,"expected_status":status})
    for out in (0,255,1023):add("empty-short-"+str(out),b"",out,0,100)
    add("empty-exact",b"",1024,0,4)
    for out in (0,255,1023,1024+len(raw)-1):add("value-output-short-"+str(out),raw,out,len(raw),100)
    for scratch in (0,1,len(raw)-1):add("value-scratch-short-"+str(scratch),raw,1024+len(raw),scratch,100)
    add("value-exact",raw,1024+len(raw),len(raw),0)
    add("utf8-refusal",b"\xff",1025,1,101)
    add("utf8-output-capacity-first",b"\xff",1024,1,100)
    add("utf8-scratch-capacity-first",b"\xff",1025,0,100)
    return result


def negative_controls(directory):
    baseline=load(directory/"selfhost/build.json")
    changes=(
        ("source-after",lambda p:p["source_after"].pop(build.SOURCE)),
        ("private-context",lambda p:p.update(private_bytes=1023)),
        ("invented-byte-cap",lambda p:p.update(semantic_input_limit=2048)),
        ("strict-value-substitution",lambda p:p.update(strict_value_substitution=True)),
        ("wrong-object",lambda p:p["object"].update(sha256="0"*64)),
        ("failed-compiler",lambda p:p["compiler_invocation"].update(exit_code=1)),
        ("direct-span-cap-on-selfhost",lambda p:p.update(foreign_span_limit=1<<20)),
        ("whole-worker-claim",lambda p:p.update(whole_worker_native=True)),
        ("str-precondition-removed",lambda p:p.update(utf8_str_precondition_checked=False)),
    )
    before=retained(directory/"selfhost");result=[]
    for name,change in changes:
        candidate=copy.deepcopy(baseline);change(candidate)
        try:build.verify(directory/"selfhost",override=candidate)
        except (ValueError,KeyError,TypeError) as error:
            result.append({"name":name,"refused":True,"reason":str(error),"modified_executable_executed":False})
        else:raise AssertionError("Offline build evidence control accepted: "+name)
    require(retained(directory/"selfhost")==before,"Offline controls changed native evidence")
    before=retained(directory/"serializer")
    candidate=load(directory/"serializer/build.json");candidate["object"]["sha256"]="0"*64
    try:serializer_build.verify(directory/"serializer",override=candidate)
    except (ValueError,KeyError,TypeError) as error:
        result.append({"name":"wrong-serializer-object","refused":True,"reason":str(error),"modified_executable_executed":False})
    else:raise AssertionError("Offline serializer composition object control accepted")
    require(retained(directory/"serializer")==before,"Offline control changed serializer evidence")
    return result


def verify_original(directory,source_root):
    op=load(directory/"build.json")
    require(op["schema"]=="trnm.original-submission-record-build.v2"
            and op["dependency_profile"]==dependency_profile()
            and op["full_lock_sha256"]==original.graph.LOCK_SHA256,
            "Original build current dependency profile differs")
    require_current_locks(source_root)
    require((directory/"dependencies/Cargo.lock").read_bytes()==original.graph.projected_lock()
            and op["projected_lock"]==original.identity(directory/"dependencies/Cargo.lock"),
            "Original retained complete projected lock differs")
    require(op["schema"]=="trnm.original-submission-record-build.v2"
            and op["status"]=="PASS" and op["main"]["sha256"]==original.MAIN_SHA256
            and op["original_type"]["sha256"]==original.TYPE_SHA256
            and op["original_complete_derived_type_unchanged"] is True
            and op["full_worker_suite_run"] is False,
            "Actual original complete type/observer scope differs")
    main=(source_root/"trillionnium/crates/trnm-worker-agent/src/main.rs").read_bytes()
    require(hashlib.sha256(main).hexdigest()==original.MAIN_SHA256,"Captured original defining source differs")
    declarations=re.findall(rb"(?ms)^#\[derive\(Debug, Serialize, Deserialize\)\]\npub\(crate\) struct SubmissionRecord \{.*?^\}\n",main)
    template=(source_root/"hia/platform/worker_journal_submission_decode/qualification/oracle.rs").read_bytes()
    require(len(declarations)==1 and template.count(b"include_original_SubmissionRecord!();")==1
            and declarations[0]==(directory/"SubmissionRecord.rs").read_bytes()
            and template.replace(b"include_original_SubmissionRecord!();",declarations[0])
                ==(directory/"oracle.rs").read_bytes(),
            "Original observer does not contain the complete unchanged captured type")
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
    private=(source_root/"trillionnium/crates/trnm-worker-agent/src/commit_salt.rs").read_bytes()
    callsite=original.automatic_callsite(private)
    require(private==(directory/"commit_salt.rs").read_bytes()
            and callsite==(directory/"journal_automatic_submission.rs").read_bytes()
            and original.identity(directory/"commit_salt.rs")==op["private_journal_source"]
            and original.identity(directory/"journal_automatic_submission.rs")==op["automatic_submission_callsite"]
            and op["private_journal_source"]["sha256"]==original.PRIVATE_JOURNAL_SHA256
            and op["automatic_submission_callsite"]["sha256"]==original.CALLSITE_SHA256
            and op["decoding_operation"]=="serde_json::from_str::<SubmissionRecord>"
            and op["serialization_operation"]=="serde_json::to_vec"
            and op["utf8_str_precondition_checked"] is True
            and op["private_journal_io_replaced"] is False
            and op["clock_acquisition_replaced"] is False
            and op["template_construction_replaced"] is False and op["outer_error_context_composed"] is False,
            "Original private-journal operations/source/scope differ")
    return op



def verify_observer(directory,name,proof,*,capacity=False):
    label=name+("-capacity" if capacity else "")
    request=load(directory/(label+".request.json"))
    command=load(directory/(label+".command.json"))
    library_name="selfhost" if name=="pipeline" else name
    require(request["kind"]==name
            and request["library_sha256"]==proof["libraries"][library_name]["sha256"]
            and request["corpus_sha256"]==proof["corpus"]["identity"]["sha256"]
            and Path(request["output"]).name==label+".jsonl.gz"
            and command["exit_code"]==0 and command["timed_out"] is False
            and command["argv"][1:4]==["-I","-S","-B"]
            and command["argv"][-1].endswith("/worker_journal_submission_decode/qualification/observe.py"),
            "Actual ordinary observer request/command scope differs")
    if capacity:
        require(request["capacity_cases"]==capacity_cases(),"Capacity request inputs differ")
    else:
        require("capacity_cases" not in request,"Ordinary request substituted capacity calls")
    if name=="pipeline":
        require(request["serializer_library_sha256"]==proof["libraries"]["serializer"]["sha256"],
                "Native serializer composition request product differs")
    else:
        require("serializer_library" not in request,"Unexpected serializer in ordinary parse observer")
    require((directory/(label+".stdin.raw")).read_bytes()==json.dumps(request,sort_keys=True,separators=(",",":")).encode()
            and original.identity(directory/(label+".stdin.raw"))==command["stdin"],
            "Actual observer stdin does not contain its retained request")
    for stream in ("stdout","stderr"):
        require(original.identity(directory/(label+"."+stream+".raw"))==command[stream],
                "Actual observer raw command output differs")
    require(not (directory/(label+".stderr.raw")).read_bytes(),"Unexpected observer stderr")
    completion=json.loads((directory/(label+".stdout.raw")).read_bytes())
    expected=(len(capacity_cases()) if capacity else
              proof["corpus"]["cases"] if name=="original" else
              proof["comparisons"][name]["cases"])
    require(completion=={"status":"COMPLETE","kind":name,
                         "capacity_cases" if capacity else "cases":expected},
            "Actual observer completed case count differs")
    if not capacity:
        require(completion==proof["completions"][name],"Recorded completion differs from actual stdout")


def verify(directory):
    directory=Path(directory);proof=load(directory/"qualification.json")
    require_audit(directory,prefix="preflight.")
    require(load(directory/"preflight.command.json")==load(directory/"preflight.receipt.json"),
            "Retained audit preflight command and receipt differ")
    require(proof["schema"]=="trnm.complete-submission-record-qualification.v3"
            and proof["dependency_profile"]==dependency_profile()
            and proof["status"]=="COMPLETE_ORIGINAL_DIRECT_SELFHOST_PASS"
            and proof["source_before"]==proof["source_after"]
            and proof["original_graph_freshly_built"] is True
            and proof["original_type_inserted_unchanged"] is True
            and proof["original_type_sha256"]==original.TYPE_SHA256
            and proof["private_journal_source_sha256"]==original.PRIVATE_JOURNAL_SHA256
            and proof["automatic_submission_callsite_sha256"]==original.CALLSITE_SHA256
            and proof["decoding_operation"]=="serde_json::from_str::<SubmissionRecord>"
            and proof["serialization_operation"]=="serde_json::to_vec"
            and proof["utf8_str_precondition_checked"] is True
            and proof["fresh_native_serializer_composition"] is True
            and proof["selfhost_object_sha256"]==build.OBJECT_SHA256
            and proof["serializer_object_sha256"]==serializer_build.OBJECT_SHA256
            and proof["business_semantics_in_genuine_hia"] is True
            and proof["runtime_host_business_proxy"] is False
            and proof["direct_foreign_span_limit"]==1<<20
            and proof["selfhost_semantic_input_limit"] is None
            and proof["private_journal_io_replaced"] is False
            and proof["clock_acquisition_replaced"] is False
            and proof["template_construction_replaced"] is False
            and proof["outer_error_context_composed"] is False
            and proof["historical_held_gates_changed"] is False
            and proof["independent_dynamic_loader_gate_closed"] is False
            and proof["production_activation"] is False
            and proof["whole_worker_native"] is False and proof["rust_retired"] is False,
            "SubmissionRecord qualification source/operation/scope differs")
    for name,expected in proof["source_before"].items():
        require(original.identity(directory/"source"/name)==expected,"Captured qualification source differs")
    require(retained(directory)==proof["retained"],"Complete SubmissionRecord retained payload roster differs")
    for backend in ("direct","selfhost"):
        require(build.verify(directory/backend)==proof["libraries"][backend],
                "Actual native SubmissionRecord product differs")
    require(serializer_build.verify(directory/"serializer")==proof["libraries"]["serializer"],
            "Fresh composed native log serializer product differs")
    op=verify_original(directory/"original",directory/"source")
    require(op["library"]==proof["libraries"]["original"],"Actual original library binding differs")
    require(original.identity(directory/"cases.jsonl.gz")==proof["corpus"]["identity"],
            "Actual corpus file identity differs")
    roster=corpus_roster(directory/"cases.jsonl.gz")
    groups={}
    for row in roster.values():groups[row["group"]]=groups.get(row["group"],0)+1
    require(len(roster)==proof["corpus"]["cases"]
            and max(r["bytes"] for r in roster.values())==proof["corpus"]["largest_input"]
            and groups==proof["corpus"]["groups"]
            and sum(r["pipeline"] for r in roster.values())==proof["corpus"]["pipeline_cases"],
            "Complete recorded corpus domain differs")
    for backend in ("direct","selfhost","pipeline"):
        require(compare(directory,backend,roster)==proof["comparisons"][backend],
                "Recorded SubmissionRecord semantic comparison differs")
    for name in ("original","direct","selfhost","pipeline"):
        verify_observer(directory,name,proof)
    for backend in ("direct","selfhost"):
        verify_observer(directory,backend,proof,capacity=True)
        expected=capacity_cases();actual=list(rows(directory/(backend+"-capacity.jsonl.gz")))
        require(len(actual)==len(expected)
                and all(a["name"]==e["name"] and a["status"]==e["expected_status"]
                        and (a["status"] not in (100,101) or a.get("preserved") is True)
                        for a,e in zip(actual,expected,strict=True)),
                "Actual ordinary capacity/UTF-8 observations differ")
    require(proof["capacity_calls"]==2*len(capacity_cases())
            and len(proof["offline_controls"])==10
            and len({r["name"] for r in proof["offline_controls"]})==10
            and all(r["refused"] and r["modified_executable_executed"] is False
                    for r in proof["offline_controls"]),
            "Offline evidence-control scope differs")
    return {"status":"INDEPENDENT_COMPLETE_READBACK_PASS","source_files":len(proof["source_before"]),
            "retained_files":len(proof["retained"]),"cases":len(roster),
            "selfhost_cases":proof["comparisons"]["selfhost"]["cases"],
            "direct_cases":proof["comparisons"]["direct"]["cases"],
            "native_pipeline_cases":proof["comparisons"]["pipeline"]["cases"]}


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
        phase="native-serializer-build"
        libraries["serializer"],products["serializer"]=serializer_build.build(directory/"serializer","selfhost")
        phase="original-build"
        libraries["original"],op=original.compile_original(directory/"original")
        phase="corpus"
        corpus=directory/"cases.jsonl.gz";corpus_proof=make_corpus(corpus)
        roster=corpus_roster(corpus)
        phase="ordinary-calls"
        completions={}
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            jobs={name:pool.submit(invoke,directory,name,libraries[name],corpus)
                  for name in ("original","direct","selfhost")}
            for name,future in jobs.items():completions[name]=future.result()[0]
        phase="native-serializer-composition"
        completions["pipeline"]=invoke(directory,"pipeline",libraries["selfhost"],corpus,
                                      serializer_library=libraries["serializer"])[0]
        comparisons={name:compare(directory,name,roster) for name in ("direct","selfhost","pipeline")}
        phase="capacity-contract"
        for name in ("direct","selfhost"):
            invoke(directory,name,libraries[name],corpus,capacity_cases=capacity_cases())
        phase="offline-readback-controls"
        controls=negative_controls(directory)
        after=sources();require(before==after,"SubmissionRecord qualification inputs changed")
        proof={"schema":"trnm.complete-submission-record-qualification.v3",
               "status":"COMPLETE_ORIGINAL_DIRECT_SELFHOST_PASS",
               "dependency_profile":dependency_profile(),
               "source_before":before,"source_after":after,
               "libraries":{name:original.identity(path) for name,path in libraries.items()},
               "corpus":corpus_proof,"completions":completions,"comparisons":comparisons,
               "capacity_calls":2*len(capacity_cases()),"offline_controls":controls,
               "original_type_sha256":original.TYPE_SHA256,
               "private_journal_source_sha256":original.PRIVATE_JOURNAL_SHA256,
               "automatic_submission_callsite_sha256":original.CALLSITE_SHA256,
               "decoding_operation":"serde_json::from_str::<SubmissionRecord>",
               "serialization_operation":"serde_json::to_vec",
               "utf8_str_precondition_checked":True,
               "original_graph_freshly_built":True,"original_type_inserted_unchanged":True,
               "fresh_native_serializer_composition":True,
               "selfhost_object_sha256":build.OBJECT_SHA256,
               "serializer_object_sha256":serializer_build.OBJECT_SHA256,
               "business_semantics_in_genuine_hia":True,"runtime_host_business_proxy":False,
               "direct_foreign_span_limit":1<<20,"selfhost_semantic_input_limit":None,
               "private_journal_io_replaced":False,"clock_acquisition_replaced":False,
               "template_construction_replaced":False,"outer_error_context_composed":False,
               "historical_held_gates_changed":False,"independent_dynamic_loader_gate_closed":False,
               "whole_worker_native":False,"rust_retired":False,"production_activation":False,
               "seconds":time.monotonic()-started}
        proof["retained"]=retained(directory)
        original.save(directory/"qualification.json",proof)
        phase="independent-readback"
        return proof,verify(directory)
    except Exception as error:
        original.save(directory/"failure.json",{"status":"FAIL","phase":phase,
            "error":repr(error),"traceback":traceback.format_exc(),"seconds":time.monotonic()-started})
        raise
