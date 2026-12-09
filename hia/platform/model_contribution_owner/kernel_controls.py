"""Actual original complete-branch results against both native compute backends."""
from __future__ import annotations
import json,struct,time
from pathlib import Path
from unittest.mock import patch
from hia.platform.execution_state.rust_oracle import need,write_json
from hia.platform.execution_state.build import identity
from hia.platform.model_evidence_admission_owner.kernel_controls import (
    cases as prior_cases,check_answer as check_prior_answer,run_batch)
from .build import REPOSITORY,check_sources
from .authoring.layouts import DEVELOPMENT_ROSTER

TEST_OWNER=REPOSITORY/"hia/tests/test_model_contribution_owner.py"

def private_input(row):
    context=bytes.fromhex(row["context_hex"]);witness=bytes.fromhex(row["witness_hex"])
    data=context+witness
    wire=b"MCP00001"+struct.pack("<7Q",33,1,16,row["height"],16,len(data),64)+data
    result=bytearray(2048);result[:min(512,len(wire))]=wire[:512]
    intermediate=bytes.fromhex(row["intermediate_hex"])
    need(len(intermediate)==1143,"Actual original intermediate Value layout differs")
    result[512:512+len(intermediate)]=intermediate
    struct.pack_into("<Q",result,1800,row["mask_from_actual_original_view_scan"])
    return bytes(result)

def cases(builder,materials,private_rows):
    old,old_raw=prior_cases(builder.baseline,materials)
    # The merged graph gives the exact 32-byte root span to the original State
    # root function. It is exercised by complete State histories, not mislabeled
    # as an unknown model-kernel output span.
    rows=[{**row,"group":"prior"} for row in old if row["name"]!="unknown-output-span-32"]
    table=builder.tables["freeze"];raw_size=len((builder.output/"freeze-table.raw").read_bytes())
    def work(size=131072):
        result=bytearray(b"\xa5"*size)
        if size>=4096+len(table):result[4096:4096+len(table)]=table
        return bytes(result)
    def add(name,data,capacity=8192,*,status=0,kind="freeze",expected=None,material=None,workspace=None):
        rows.append({"name":name,"args":(data,b"Q"*capacity,work() if workspace is None else workspace),
            "status":status,"expected":expected,"kind":kind,"material":material,"group":"freeze"})
    for row in private_rows:
        need(row["complete_original_tag24_body_called"] and not row["native_pq_enabled"],
             "Private expectation is not an actual original complete-branch observation")
        need(tuple(row["development_roster"])==DEVELOPMENT_ROSTER,"Actual original development roster differs")
        need(row["status"] in (0,1300,1301),"Private freeze probes did not reach original freeze")
        add(row["name"],private_input(row),status=row["status"],material=row)
    expected_roster=b"".join(bytes.fromhex(x) for x in private_rows[0]["development_roster"])
    add("fixed-roster-probe",b"",128,kind="probe",expected=expected_roster)
    add("probe-input-not-empty",b"x",128,status=103,kind="shape")
    add("probe-short-work",b"",128,status=102,kind="shape",workspace=work(131071))
    sample=private_input(next(row for row in private_rows if row["status"]==0))
    for n in (0,2047,2049):add("freeze-input-"+str(n),bytes(n),status=103,kind="shape")
    add("freeze-short-work",sample,status=102,kind="shape",workspace=work(131071))
    bad=bytearray(sample);struct.pack_into("<Q",bad,1800,16)
    add("mask-outside-private-domain",bytes(bad),status=103,kind="decoded-refusal")
    bad=bytearray(sample);bad[160:192]=bytes(32)
    add("unknown-private-author",bytes(bad),status=103,kind="decoded-refusal")
    for offset in (1121,1203,1304):
        bad=bytearray(sample);bad[offset]=ord("G")
        add("malformed-private-metadata-"+str(offset),bytes(bad),status=103,kind="decoded-refusal")
    bad_work=bytearray(work());bad_work[4096:4099]=b"\xff\0\0"
    add("invalid-freeze-table-distance",sample,status=103,kind="decoded-refusal",workspace=bytes(bad_work))
    bad=bytearray(sample);struct.pack_into("<Q",bad,32,16)
    add("phase-before-invalid-compressed-table",bytes(bad),status=1300,kind="shape",workspace=bytes(bad_work))
    return rows,old_raw,raw_size

def expected_descriptors(wire):
    """Parse the actual original typed wire, independently of template authoring."""
    need(wire[:4]==b"JVT1","Original typed Value magic differs")
    rows=[]
    def number(at):
        need(at+4<=len(wire),"Truncated typed Value integer")
        return struct.unpack_from("<I",wire,at)[0]
    def visit(at,parent=0,key_at=0,key_size=0):
        need(at+5<=len(wire),"Truncated typed Value node")
        ordinal=len(rows)+1;rows.append((at,parent,key_at,key_size,0))
        tag=wire[at];size=number(at+1);end=at+5+size
        need(end<=len(wire),"Typed Value node exceeds result")
        if tag in (7,8):
            count=number(at+5);cursor=at+9
            for _ in range(count):
                if tag==8:
                    length=number(cursor);cursor+=4;key=cursor;cursor+=length
                    need(cursor<=end,"Typed Value key exceeds object")
                    cursor=visit(cursor,ordinal,key,length)
                else:cursor=visit(cursor,ordinal)
            need(cursor==end,"Typed container does not consume its payload")
        return end
    need(visit(4)==len(wire),"Trailing typed Value bytes")
    return rows

def check_answer(row,answer,old_raw,raw_size):
    if row["group"]=="prior":
        return check_prior_answer(row,answer,old_raw)
    before=row["args"];after=answer["buffers"];out=after[1];work=after[2]
    if row["status"]:
        need(out==before[1],"Refused freeze published bytes: "+row["name"])
        if row["kind"]=="shape" or row["status"]==1300:
            need(work==before[2],"Early shape/phase refusal changed scratch: "+row["name"])
    elif row["kind"]=="probe":
        need(out==row["expected"],"Actual source roster probe differs")
    elif row["kind"]=="freeze":
        original=row["material"];wire=bytes.fromhex(original["output_hex"])
        refs,size,count,table=struct.unpack_from("<4Q",out);extent=table+40*count
        need(refs==1 and size==len(wire) and table%8==0 and 32+size<=table<=39+size and extent<=8192,
             "Complete private contribution Value framing differs")
        need(out[32:32+size]==wire,"Fresh original complete contribution bytes differ: "+row["name"])
        descriptors=expected_descriptors(wire)
        need(count==len(descriptors) and out[table:extent]==b"".join(struct.pack("<5Q",*x) for x in descriptors),
             "Complete private contribution descriptors differ")
        need(out[32+size:table]==bytes(table-32-size),"Private Value alignment padding differs")
        need(out[extent:]==before[1][extent:],"Freeze wrote outside its complete result Value")
        canonical=bytes.fromhex(original["canonical_plan_hex"])
        need(work[98304:98304+len(canonical)]==canonical,"Fresh original complete canonical frozen plan differs")
    if row["kind"]!="shape" and row["status"]!=1300:
        allowed=[(0,1208),(24576,24576+raw_size),(81920,81920+5736),(98304,106496),
                 (120256,120544),(120640,120768),(120800,120968),(120992,121040)]
        expected=bytearray(before[2])
        for start,end in allowed:expected[start:end]=work[start:end]
        need(bytes(expected)==work,"Freeze wrote outside its proved scratch regions: "+row["name"])

def qualify_kernel(builder,materials,private_rows,output:Path):
    from hia.tools import toolchain
    from hia.tools.qualify import build_provenance
    from hia.tests.native_support import NativeModule
    output.mkdir(mode=0o700);started=time.monotonic_ns()
    check_sources(builder.all_inputs,builder.original)
    rows,old_raw,raw_size=cases(builder,materials,private_rows)
    source=(builder.output/"compute.hepta").read_bytes()
    results={};records=[]
    for backend in ("direct","selfhost"):
        root=output/backend;root.mkdir();fixture=root/"source";entry=fixture/"src/complete_compute.hepta"
        entry.parent.mkdir(parents=True);entry.write_bytes(source)
        (fixture/"components.json").write_text(json.dumps({"schema":"trnm.hia.component-includes.v1","includes":{}},sort_keys=True))
        with patch.object(toolchain,"HIA_ROOT",fixture):
            native=NativeModule(entry,byte_exports=("f0",),backend=backend,fixture_owner=TEST_OWNER)
        with native:
            write_json(root/"build.json",native.receipt)
            write_json(root/"provenance.json",build_provenance(native,{name:row["sha256"] for name,row in builder.all_inputs.items()}))
            (root/"module.so").write_bytes(native.library.read_bytes());answers=[]
            for at in range(0,len(rows),8):
                batch=run_batch(native,rows[at:at+8],root/("batch-%03d"%(at//8)))
                for sent,answer in zip(rows[at:at+8],batch,strict=True):
                    check_answer(sent,answer,old_raw,raw_size)
                answers.extend(batch)
            results[backend]=answers
            records.append({"backend":backend,"cases":len(rows),"status":"PASS","artifact":identity((root/"module.so").read_bytes())})
    need(results["direct"]==results["selfhost"],"Complete compute Direct/Selfhost observations differ")
    check_sources(builder.all_inputs,builder.original)
    report={"schema":"trnm.model-contribution-private-kernel-control.v1","status":"PASS",
        "source":identity(source),"source_after":"PASS","backends":records,"cases_per_backend":len(rows),
        "prior_model_cases":sum(row["group"]=="prior" for row in rows),
        "actual_original_complete_contributions":len(private_rows),
        "new_shape_or_refusal_cases":sum(row["group"]=="freeze" for row in rows)-len(private_rows),
        "complete_canonical_frozen_plans_compared":True,"all_result_descriptor_bytes_compared":True,
        "all_nonresult_bytes_retained":True,"private_scratch_regions_checked":True,
        "source_table_unchanged":True,"caller_material_grants_installed_authority":False,
        "elapsed_ns":time.monotonic_ns()-started}
    write_json(output/"report.json",report);return report
