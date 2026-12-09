"""Actual native comparison of source-defined private Value template copying."""
from __future__ import annotations
import base64
import hashlib
import json
import random
import struct
import sys
import time
import traceback
from pathlib import Path
from unittest.mock import patch
from .sha_controls import capture as sha_capture,wrapper

ROOT=Path(__file__).resolve().parents[3]
TEST_OWNER=ROOT/"hia/tests/test_model_contribution_literals.py"
EXTRA=(
 "hia/platform/model_contribution_owner/authoring/flat_values.py",
 "hia/platform/model_contribution_owner/literal_controls.py",
 "hia/platform/model_contribution_owner/authoring/literal_values.py",
 "hia/tests/test_model_contribution_literals.py",
 "hia/platform/model_evidence_admission_owner/controller.hepta",
 "hia/platform/model_state_owner/authoring/admission_templates.py",
)

def capture():
    from hia.platform.execution_state.build import identity,regular
    return {**sha_capture(),**{name:identity(regular(ROOT,name).read_bytes()) for name in EXTRA}}

def cases(extent):
    from .authoring.literal_values import templates,HEADER_BASE,HEADER_END
    table,_,_=templates()
    rng=random.Random(8511528);rows=[]
    def add(label,wire_size=512,heap_size=None,target=4096,source=None,expect=False,fill_refusal=False,private_refusal=False):
        if heap_size is None:heap_size=target+extent+80
        if source is None:source=max(heap_size,HEADER_END)+128
        count=max(heap_size+128,HEADER_END+128,source+max(wire_size,8))
        backing=bytearray(rng.randbytes(count))
        backing[HEADER_BASE:HEADER_END]=table
        struct.pack_into("<Q",backing,source,target)
        if backing[HEADER_BASE:HEADER_END]!=table:
            raise ValueError("Control aliases the fixed template authority region")
        rows.append({"label":label,"views":[[source,wire_size],[heap_size+64,0],[0,heap_size]],
            "backing":base64.b64encode(backing).decode(),"digest":None,
            "expected_return":expect,"checked_fill_refusal":fill_refusal,
            "private_domain_refusal":private_refusal})
    boundaries=sorted(set([*range(9),*range(225,234),*range(326,364),*range(422,468)]))
    for n in boundaries:add("wire-boundary-"+str(n),wire_size=n)
    for n in (0,1,1023,1024,3671,3672,4095,4096,4096+extent-1):
        add("heap-short-"+str(n),heap_size=n,fill_refusal=True)
    for target in (4096,4097,4103,8192,65536):
        add("target-"+str(target),heap_size=target+extent+32,target=target,expect=True)
    for target in ((1<<64)-1,(1<<64)-extent,4096+extent+80):
        add("target-refused-"+str(target),heap_size=4096+extent+80,target=target,fill_refusal=True)
    for i in range(16):add("dynamic-random-"+str(i),expect=True)
    for source in (0,64,4096,4608):
        for target in (4096,8192):
            add("overlap-"+str(source)+"-"+str(target),heap_size=12288,target=target,source=source)
    for target in (0,1,1023,3671,4095):
        add("outside-private-domain-"+str(target),heap_size=8192,target=target,private_refusal=True)
    return rows

def qualify_literals(output:Path):
    from hia.tools import toolchain
    toolchain.pinned_toolchain()
    from hia.platform.execution_state.build import declarations,identity
    from hia.platform.execution_state.rust_oracle import need,write_json
    from hia.platform.pq_auth.qualification import supervision
    from hia.tests.native_support import NativeModule
    from hia.tests.test_sha256_words import progress
    from hia.tools.qualify import build_provenance
    from hia.platform.model_evidence_admission_owner.compressor_controls import NATIVE_WORKER,borrowed_ranges_overlap
    from .authoring.literal_values import compose as compact
    output=output.absolute();output.mkdir(mode=0o700)
    before=capture();write_json(output/"source-before.json",before)
    for name,row in before.items():
        target=output/"source-inputs"/name;target.parent.mkdir(parents=True,exist_ok=True)
        raw=(ROOT/name).read_bytes();need(identity(raw)==row,"Source changed during Value capture");target.write_bytes(raw)
    started=time.monotonic_ns();records=[];observations={}
    try:
        prior=(ROOT/"hia/platform/model_evidence_admission_owner/controller.hepta").read_bytes()
        current,proof=compact(prior);(output/"controller.hepta").write_bytes(current)
        (output/"immutable-table.bin").write_bytes(proof.pop("table"))
        write_json(output/"authoring.json",proof)
        need(proof["flat_value_proof"]["original_templates_regenerated_byte_identical"],"Complete original templates not bound")
        old=declarations(prior);new=declarations(current)
        for row in proof["templates"]:
            name=row["function"];rows=cases(row["extent"])
            entry="def f0(s: readbuf, o: mutbuf, w: mutbuf) -> u32:\n    target = ev_r(s, 0, 8)\n    return u32("+name+"(s, w, target))\n"
            for backend in ("direct","selfhost"):
                for variant,available in (("original",old),("compact",new)):
                    active_rows=[item for item in rows if variant=="compact" or not item["private_domain_refusal"]]
                    source=wrapper(entry,available)
                    directory=output/name/backend/variant;directory.mkdir(parents=True)
                    fixture=directory/"source";path=fixture/"src/value.hepta";path.parent.mkdir(parents=True)
                    path.write_bytes(source);(fixture/"components.json").write_text(json.dumps({"schema":"trnm.hia.component-includes.v1","includes":{}},sort_keys=True))
                    with patch.object(toolchain,"HIA_ROOT",fixture):
                        native=NativeModule(path,byte_exports=("f0",),backend=backend,fixture_owner=TEST_OWNER)
                    with native:
                        request={"library":str(native.library),"sha256":native.artifact_sha256,"cases":active_rows}
                        (directory/"module.so").write_bytes(native.library.read_bytes())
                        write_json(directory/"build.json",native.receipt)
                        write_json(directory/"provenance.json",build_provenance(native,{n:r["sha256"] for n,r in before.items()}))
                        write_json(directory/"request.json",request);(directory/"worker.py").write_text(NATIVE_WORKER)
                        completed=supervision.run([sys.executable,"-I","-S","-B","-c",NATIVE_WORKER],
                           cwd=directory,data=json.dumps(request).encode(),execution_seconds=60)
                        for stream in ("stdout","stderr"):(directory/(stream+".raw")).write_bytes(completed[stream])
                        write_json(directory/"supervision.json",completed["receipt"])
                        observed=progress(completed["stdout"],active_rows);write_json(directory/"observations.json",observed)
                        receipt=completed["receipt"]
                        need(receipt["outcome"]=="success" and receipt["exit_code"]==0 and completed["stderr"]==b"","Value native worker failed")
                        need(receipt["cleanup_complete"] and not receipt["killpg_attempts"],"Value worker cleanup incomplete")
                        need(not observed["parse_errors"] and observed["finished"]["completed"]==len(active_rows),"Value observations incomplete")
                        need(observed["ready"]["artifact_sha256"]==native.artifact_sha256 and observed["finished"]["artifact_sha256"]==native.artifact_sha256,"Value native artifact changed")
                        need(observed["finished"]["host_compiler_modules_loaded"]==[],"Host compiler entered Value runtime")
                        answers=observed["cases"]
                        for sent,got in zip(active_rows,answers,strict=True):
                            need({k:got[k] for k in sent}==sent and got["guards_unchanged"],"Value input or guards changed")
                            if got["status"]=="trapped":
                                need(got["signal"]=={"direct":6,"selfhost":4}[backend],"Unexpected Value trap")
                            else:
                                abi=4 if backend=="direct" and borrowed_ranges_overlap(sent) else 0
                                need(got["exit_code"]==0 and got["abi_status"]==abi and got["code"]==(103 if sent["private_domain_refusal"] else 0),"Value return or ABI status differs")
                                if abi:need(got["after_hex"]==base64.b64decode(sent["backing"]).hex(),"Direct alias refusal changed bytes")
                            if sent["private_domain_refusal"]:
                                need(got["status"]=="returned" and got["after_hex"]==base64.b64decode(sent["backing"]).hex(),"Invalid private target wrote memory")
                            if sent["expected_return"]:
                                need(got["status"]=="returned" and got.get("abi_status")==0,"Valid Value construction failed")
                                need(got["after_hex"]!=base64.b64decode(sent["backing"]).hex(),"Value writer did not execute")
                            if sent["checked_fill_refusal"]:
                                need(got["status"]=="trapped" and got["after_hex"]==base64.b64decode(sent["backing"]).hex(),"Complete target fill refused after a write")
                        observations[name,backend,variant]=answers
                        records.append({"function":name,"backend":backend,"variant":variant,"cases":len(active_rows),
                            "status":"PASS","source":identity(source),"artifact":identity((directory/"module.so").read_bytes())})
            for backend in ("direct","selfhost"):
                need(observations[name,backend,"original"]==[row for row in observations[name,backend,"compact"] if not row["private_domain_refusal"]],
                    "Full Value bytes, partial input traps or aliases differ: "+name+"/"+backend)
            for variant in ("original","compact"):
                semantic=lambda answers:[{k:v for k,v in row.items() if k!="signal"} for row in answers if not borrowed_ranges_overlap(row)]
                need(semantic(observations[name,"direct",variant])==semantic(observations[name,"selfhost",variant]),
                     "Value Direct/Selfhost common-domain observations differ")
            print(json.dumps({"event":"immutable-value-group-pass","function":name,"cases_per_variant_backend":len(rows)}),flush=True)
        need(capture()==before,"Value source fence changed");toolchain.pinned_toolchain()
        report={"schema":"trnm.model-contribution-literal-controls.v1","status":"PASS",
            "source_before":before,"source_after":"PASS","native_modules":len(records),
            "native_calls":sum(row["cases"] for row in records),"records":records,
            "private_domain_refusals":30,"private_target_minimum":4096,"immutable_header_range":[1024,3672],
            "complete_original_functions_regenerated_byte_identical":True,
            "full_backing_and_partial_trap_writes_equal":True,
            "source_read_order_and_alias_side_effects_equal":True,
            "first_fill_checks_complete_target_before_any_write":True,
            "full_contribution_stage_qualified":False,"elapsed_ns":time.monotonic_ns()-started}
        write_json(output/"report.json",report);return report
    except BaseException as error:
        after=None;fence_error=None
        try:after=capture();toolchain.pinned_toolchain()
        except BaseException as failure:fence_error=repr(failure)
        write_json(output/"report.json",{"schema":"trnm.model-contribution-literal-controls.v1","status":"FAIL",
            "failure":repr(error),"traceback":traceback.format_exc(),"source_before":before,
            "source_after":{"status":"PASS" if after==before and fence_error is None else "FAIL","inputs":after,"error":fence_error},
            "partial_records":records,"full_contribution_stage_qualified":False,"elapsed_ns":time.monotonic_ns()-started})
        raise
