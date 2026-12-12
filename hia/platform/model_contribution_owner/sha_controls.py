"""Full-backing native differential controls for the two fixed SHA arenas."""
from __future__ import annotations
import base64
import copy
import hashlib
import json
import random
import re
import struct
import sys
import time
import traceback
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
TEST_OWNER=ROOT/"hia/tests/test_model_contribution_sha.py"
DEPENDENCIES=(
 "hia/platform/model_contribution_owner/authoring/shared_sha.py",
 "hia/platform/model_contribution_owner/sha_controls.py",
 "hia/tests/test_model_contribution_sha.py",
 "hia/platform/model_evidence_admission_owner/root.hepta",
 "hia/platform/model_evidence_admission_owner/kernel.hepta",
 "hia/platform/model_evidence_admission_owner/compressor_controls.py",
 "hia/platform/model_evidence_admission_owner/authoring/compress_fallback.py",
 "hia/platform/model_evidence_owner/authoring/block_liveness.py",
 "hia/platform/model_state_owner/authoring/structured_ssa.py",
 "hia/platform/execution_state/build.py",
 "hia/platform/execution_state/rust_oracle.py",
 "hia/platform/pq_auth/qualification/supervision.py",
 "hia/tests/native_support.py","hia/tests/test_sha256_schedule.py",
 "hia/tests/test_sha256_words.py","hia/src/crypto/sha256_stream.hepta",
 "hia/tools/toolchain.py","hia/tools/qualify.py","hia/toolchain.lock.json",
 "hia/qualification/compiler-binding.json",
)

def capture():
    from hia.platform.execution_state.build import regular,identity
    return {p:identity(regular(ROOT,p).read_bytes()) for p in DEPENDENCIES}

def closed(entry, available):
    from hia.platform.execution_state.build import declarations
    own=declarations(entry); selected={}
    todo=[n.decode() for n in re.findall(rb'"function":"([A-Za-z_][A-Za-z_0-9]*)"',entry)]
    while todo:
        name=todo.pop()
        if name in own or name in selected:continue
        if name not in available:raise ValueError("Missing exact SHA helper: "+name)
        selected[name]=available[name]
        todo.extend(n.decode() for n in re.findall(rb'"function":"([A-Za-z_][A-Za-z_0-9]*)"',available[name]))
    return entry+b"".join(selected[n] for n in sorted(selected))

def wrapper(text,available):
    from hia.platform.model_state_owner.authoring.structured_ssa import compile_source,signatures
    api=signatures(b"".join(available.values()).decode());api.pop("f0",None)
    return closed(compile_source(text,api,
                                 "trnm_model_contribution_sha_control_v1").encode(),available)

def reference_words(kernel):
    from hepta.hia_agent_assembly import assemble_program,render_assembly
    from hia.platform.execution_state.build import declarations
    from .authoring.shared_sha import continuation
    program=assemble_program(kernel).as_dict()
    original=next(f for f in program["functions"] if f["name"]=="tr_sha_compress")
    common=copy.deepcopy(original);common["name"]="mco_reference_words"
    common["entry"]="reference_entry";common["blocks"]=continuation(original,"b7")
    params=[{"name":"reference_work","type":"mutbuf"},{"name":"reference_index","type":"u64"}]
    common["params"]=params
    common["blocks"].insert(0,{"id":"reference_entry","params":copy.deepcopy(params),"ops":[],
        "term":{"op":"jump","target":"b7","args":[p["name"] for p in params]}})
    program["functions"].append(common)
    # Admission checks the complete original helper dependency closure.
    encoded=render_assembly(program).encode()
    return declarations(encoded)["mco_reference_words"]

def translation_negatives(kernel):
    from hepta.hia_agent_assembly import assemble_program
    from .authoring.shared_sha import continuation,translate,verify_translation
    original=next(f for f in assemble_program(kernel).as_dict()["functions"] if f["name"]=="tr_sha_compress")
    old=copy.deepcopy(original);old["name"]="mco_translation_control";old["entry"]="b7"
    old["blocks"]=continuation(original,"b7");old["params"]=copy.deepcopy(old["blocks"][0]["params"])
    good,_=translate(old);verify_translation(old,good)
    variants=[]
    bad=copy.deepcopy(good);bad["blocks"][0]["ops"].pop(0);variants.append(("deleted-original-operation",bad))
    bad=copy.deepcopy(good);bad["blocks"][0]["ops"].reverse();variants.append(("changed-evaluation-order",bad))
    bad=copy.deepcopy(good);bad["blocks"][0]["term"]["cond"]="v47";variants.append(("changed-condition",bad))
    bad=copy.deepcopy(good);bad["effects"]=["read"];variants.append(("relaxed-effects",bad))
    bad=copy.deepcopy(good)
    op=next(op for b in bad["blocks"] for op in b["ops"] if op["op"]=="int.add.wrap" and op["out"][0]["name"].startswith("mco_address_"))
    op["args"].reverse();variants.append(("changed-address-operands",bad))
    bad=copy.deepcopy(good)
    op=next(op for b in bad["blocks"] for op in b["ops"] if op["op"]=="buffer.store")
    op["args"][2]=op["args"][1];variants.append(("changed-store-value",bad))
    bad=copy.deepcopy(good)
    op=next(op for b in bad["blocks"] for op in b["ops"] if op["op"]=="call")
    op["attrs"]["function"]="tr_sha_init";variants.append(("changed-called-helper",bad))
    records=[]
    for name,after in variants:
        try:verify_translation(old,after)
        except (ValueError,IndexError) as error:records.append({"name":name,"status":"REFUSED","reason":str(error)})
        else:raise AssertionError("Unsafe SHA transform accepted: "+name)
    return records

def arena_cases():
    rng=random.Random(1311681208);rows=[]
    def add(label,extent,count,wire_size=8,alias=False):
        work=bytearray(rng.randbytes(extent))
        source=0 if alias and extent>=8 else extent+32
        backing=work+bytearray(128)
        backing[source:source+8]=struct.pack("<Q",count)
        valid=extent>=132256 and count<=131136 and wire_size>=8
        digest=hashlib.sha256(backing[:count]).hexdigest() if valid else None
        rows.append({"label":label,"views":[[source,wire_size],[extent+64,0],[0,extent]],
          "backing":base64.b64encode(backing).decode(),"digest":None,
          "root_digest":digest,"expected_code":32 if valid else 4294967293})
    for n in (0,1,2,7,8,55,56,57,63,64,65,127,128,129,255,256,511,512,1023,4096,65536,131135,131136):
        add("arena-message-"+str(n),132288,n)
    for size in (0,131135,131136,131167,131168,132255):
        add("arena-short-"+str(size),size,0)
    for n in (131137,(1<<64)-1):
        add("arena-refused-input-"+str(n),132288,n)
    for n in (0,1,7):
        add("arena-short-header-"+str(n),132288,0,wire_size=n)
    add("arena-header-alias",132288,64,alias=True)
    return rows

def words_cases(base):
    rng=random.Random(5121024);rows=[]
    def add(label,work):
        extent=len(work);prefix=bytes([0x5a])*base
        backing=prefix+work+bytes(128);total=base+extent
        row={"label":label,"views":[[total+32,1],[total+64,0],[base,extent]],
             "backing":base64.b64encode(backing).decode(),"digest":None,"translated_base":base}
        rows.append(row)
    for size in (0,511,512,519,520,639,640,647,648,1023,1024,1087,1088,1168,1208):
        add("words-short-"+str(size),rng.randbytes(size))
    for index in range(32):
        add("words-arbitrary-state-and-keys-"+str(index),rng.randbytes(1208))
    shifted=copy.deepcopy(rows)
    for row in shifted:
        at,size=row["views"][2];row["views"][2]=[0,at+size]
    return rows,shifted

def _qualify_sha(output:Path):
    from hia.tools import toolchain
    toolchain.pinned_toolchain()
    from hepta.hia_agent_assembly import assemble_program
    from hia.platform.execution_state.build import declarations,identity
    from hia.platform.execution_state.rust_oracle import need,write_json
    from hia.platform.pq_auth.qualification import supervision
    from hia.tests.native_support import NativeModule
    from hia.tests.test_sha256_schedule import compression_cases,streaming_alias_cases,ENTRY
    from hia.tests.test_sha256_words import progress
    from hia.tools.qualify import build_provenance
    from hia.platform.model_evidence_admission_owner.compressor_controls import NATIVE_WORKER,borrowed_ranges_overlap
    from .authoring.shared_sha import merge
    output=output.absolute()
    started=time.monotonic_ns();before=capture()
    root=(ROOT/"hia/platform/model_evidence_admission_owner/root.hepta").read_bytes()
    kernel=(ROOT/"hia/platform/model_evidence_admission_owner/kernel.hepta").read_bytes()
    shared,proof=merge(root,kernel)
    (output/"merged-compute.hepta").write_bytes(shared)
    write_json(output/"authoring.json",proof)
    negatives=translation_negatives(kernel);write_json(output/"negative-controls.json",negatives)
    old={**declarations(root),**declarations(kernel)}
    new=declarations(shared)
    stream=declarations((ROOT/"hia/src/crypto/sha256_stream.hepta").read_bytes())
    stream_entry=b"hia-asm.v1 hepta.hia.program.v8 trnm_mco_sha_stream\n"+stream["f0"]
    arena_entry="def f0(s: readbuf, o: mutbuf, w: mutbuf) -> u32:\n    count: usize = usize(rac_read_le(s, 0, 8))\n    return sha256_arena(w, count)\n"
    groups=[]
    for label,rows,entries in (
        ("compression",compression_cases(),(closed(ENTRY.encode(),old),closed(ENTRY.encode(),new))),
        ("stream",streaming_alias_cases(),(closed(stream_entry,{**stream,**old}),closed(stream_entry,{**stream,**new}))),
        ("arena",arena_cases(),(wrapper(arena_entry,old),wrapper(arena_entry,new)))):
        groups.append((label,rows,copy.deepcopy(rows),entries))
    old["mco_reference_words"]=reference_words(kernel)
    for base in (0,131168):
        original_rows,shifted_rows=words_cases(base)
        a=wrapper("def f0(s: readbuf, o: mutbuf, w: mutbuf) -> u32:\n    return u32(mco_reference_words(w, 16))\n",old)
        b=wrapper("def f0(s: readbuf, o: mutbuf, w: mutbuf) -> u32:\n    return u32(mco_sha_words(w, 16, "+str(base)+"))\n",new)
        groups.append(("words-base-"+str(base),original_rows,shifted_rows,(a,b)))
    records=[];observations={}
    for label,original_rows,shifted_rows,entries in groups:
        for backend in ("direct","selfhost"):
            for variant,source,rows in zip(("original","shared"),entries,(original_rows,shifted_rows),strict=True):
                directory=output/label/backend/variant;directory.mkdir(parents=True)
                fixture=directory/"source";entry=fixture/"src/sha.hepta";entry.parent.mkdir(parents=True)
                entry.write_bytes(source)
                (fixture/"components.json").write_text(json.dumps({"schema":"trnm.hia.component-includes.v1","includes":{}},sort_keys=True))
                assemble_program(source)
                with patch.object(toolchain,"HIA_ROOT",fixture):
                    native=NativeModule(entry,byte_exports=("f0",),backend=backend,fixture_owner=TEST_OWNER)
                with native:
                    request={"library":str(native.library),"sha256":native.artifact_sha256,"cases":rows}
                    (directory/"module.so").write_bytes(native.library.read_bytes())
                    write_json(directory/"build.json",native.receipt)
                    write_json(directory/"provenance.json",build_provenance(native,{name:v["sha256"] for name,v in before.items()}))
                    write_json(directory/"request.json",request);(directory/"worker.py").write_text(NATIVE_WORKER)
                    completed=supervision.run([sys.executable,"-I","-S","-B","-c",NATIVE_WORKER],
                         cwd=directory,data=json.dumps(request).encode(),execution_seconds=60)
                    for name in ("stdout","stderr"):(directory/(name+".raw")).write_bytes(completed[name])
                    write_json(directory/"supervision.json",completed["receipt"])
                    parsed=progress(completed["stdout"],rows);write_json(directory/"observations.json",parsed)
                    receipt=completed["receipt"]
                    need(receipt["outcome"]=="success" and receipt["exit_code"]==0 and completed["stderr"]==b"","Native SHA worker failed: "+str(directory))
                    need(receipt["cleanup_complete"] and not receipt["killpg_attempts"],"Native SHA cleanup incomplete")
                    need(not parsed["parse_errors"] and parsed["finished"]["completed"]==len(rows),"Native SHA observations incomplete")
                    need(parsed["ready"]["artifact_sha256"]==native.artifact_sha256 and parsed["finished"]["artifact_sha256"]==native.artifact_sha256,"Native SHA artifact identity changed")
                    need(parsed["finished"]["host_compiler_modules_loaded"]==[],"Host compiler entered observation process")
                    answers=parsed["cases"]
                    need(len(answers)==len(rows),"SHA case inventory differs")
                    for sent,got in zip(rows,answers,strict=True):
                        need({key:got[key] for key in sent}==sent and got["guards_unchanged"],"SHA input or guard changed")
                        if got["status"]=="trapped":
                            need(got["signal"]=={"direct":6,"selfhost":4}[backend],"Unexpected native trap")
                        else:
                            abi=4 if backend=="direct" and borrowed_ranges_overlap(sent) else 0
                            need(got["exit_code"]==0 and got["abi_status"]==abi,"Native borrowed ABI differs")
                            if abi:
                                need(got["code"]==0 and got["after_hex"]==base64.b64decode(sent["backing"]).hex(),"Direct alias refusal changed memory")
                        if label=="arena" and sent["views"][0][1]>=8 and got.get("abi_status",0)==0:
                            need(got["status"]=="returned" and got["code"]==sent["expected_code"],"Original arena return differs")
                            if sent["root_digest"] is not None:
                                after=bytes.fromhex(got["after_hex"]);at=sent["views"][2][0]+131136
                                need(after[at:at+32].hex()==sent["root_digest"],"Arena digest differs")
                            else:need(got["after_hex"]==base64.b64decode(sent["backing"]).hex(),"Arena refusal wrote bytes")
                        if sent["digest"] is not None and got.get("abi_status",0)==0:
                            need(got["status"]=="returned" and got["code"]==0,"Known SHA returned failure")
                            digest=(b"".join(v.to_bytes(4,"big") for v in struct.unpack("<8Q",bytes.fromhex(got["state_hex"]))).hex()
                                    if label=="compression" else got["output_hex"][:64])
                            need(digest==sent["digest"],"Known SHA digest differs")
                    observations[label,backend,variant]=answers
                    records.append({"group":label,"backend":backend,"variant":variant,"cases":len(rows),"status":"PASS",
                                    "source":identity(source),"artifact":identity((directory/"module.so").read_bytes())})
        # The shifted baseline receives a native subspan.  Its complete backing
        # store is identical; views and duplicate state_hex are retained raw,
        # while equality compares the entire backing instead of those two views.
        def semantic(row,cross_backend=False):
            omit={"views","state_hex"} if label.startswith("words-base-") else set()
            if cross_backend:omit.add("signal")
            return {k:v for k,v in row.items() if k not in omit}
        for backend in ("direct","selfhost"):
            need([semantic(x) for x in observations[label,backend,"original"]]==[
                 semantic(x) for x in observations[label,backend,"shared"]],
                 "SHA full backing, return or trap differs: "+label+"/"+backend)
        for variant in ("original","shared"):
            direct=[semantic(x,True) for x in observations[label,"direct",variant] if not borrowed_ranges_overlap(x)]
            selfhost=[semantic(x,True) for x in observations[label,"selfhost",variant] if not borrowed_ranges_overlap(x)]
            need(direct==selfhost,"SHA Direct/Selfhost common-domain observation differs: "+label+"/"+variant)
        print(json.dumps({"event":"shared-sha-group-pass","group":label,"cases_per_variant_backend":len(original_rows)}),flush=True)
    need(capture()==before,"Shared SHA source fence changed")
    toolchain.pinned_toolchain()
    report={"schema":"trnm.model-contribution-shared-sha-controls.v1","status":"PASS",
      "source_before":before,"source_after":"PASS","negative_controls":negatives,
      "groups":[{"name":name,"cases":len(rows)} for name,rows,_,_ in groups],
      "native_modules":len(records),"native_calls":sum(r["cases"] for r in records),"records":records,
      "both_backends":True,"complete_backing_bytes_equal":True,"partial_trap_writes_compared":True,
      "root_input_padding_digest_and_work_layout_unchanged":True,
      "base_translation_arbitrary_u64_keys_states_and_schedule":True,
      "direct_alias_refusal_preserved":True,"selfhost_overlap_is_authorized_public_borrow":False,
      "full_contribution_stage_qualified":False,"elapsed_ns":time.monotonic_ns()-started}
    write_json(output/"report.json",report);return report


def qualify_sha(output:Path):
    from hia.tools.toolchain import pinned_toolchain
    pinned_toolchain()
    output=output.absolute();output.mkdir(mode=0o700)
    before=capture()
    (output/"source-before.json").write_text(json.dumps(before,sort_keys=True,indent=2)+"\n")
    for name in before:
        destination=output/"source-inputs"/name;destination.parent.mkdir(parents=True,exist_ok=True)
        raw=(ROOT/name).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=before[name]["sha256"]:
            raise ValueError("Source changed during SHA capture")
        destination.write_bytes(raw)
    started=time.monotonic_ns()
    try:
        result=_qualify_sha(output)
        if result["source_before"]!=before:raise ValueError("SHA source capture drift")
        return result
    except BaseException as error:
        after=None;fence_error=None
        try:after=capture();pinned_toolchain()
        except BaseException as failure:fence_error=repr(failure)
        report={"schema":"trnm.model-contribution-shared-sha-controls.v1","status":"FAIL",
          "failure":repr(error),"traceback":traceback.format_exc(),"source_before":before,
          "source_after":{"status":"PASS" if after==before and fence_error is None else "FAIL",
                          "inputs":after,"error":fence_error},
          "full_contribution_stage_qualified":False,"elapsed_ns":time.monotonic_ns()-started}
        (output/"report.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
        raise
