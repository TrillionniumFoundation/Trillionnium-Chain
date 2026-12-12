"""Independent inert readback of complete typed-read evidence; no product execution."""
from pathlib import Path
import collections
import json
import struct
from . import build, contract, observe
from hia.platform.elf_object_storage import verify_retained
from hia.platform.worker_journal_ack_decode import build as ack_build
from hia.platform.worker_journal_ingress_decode import build as ingress_build
from hia.platform.worker_journal_ingress_decode import qualify as ingress_qualify
from hia.platform.worker_journal_next_task.dependency_profile import profile as dependency_profile, require_current_locks
from hia.platform.worker_journal_next_task.contract import verify_renamed_object
from hia.platform.worker_journal_write.contract import elf

def load(path):
    def unique(pairs):
        result={}
        for name,value in pairs:
            contract.require(name not in result,"Duplicate evidence JSON key")
            result[name]=value
        return result
    return json.loads(Path(path).read_bytes(),object_pairs_hook=unique)

def same_record(left,right):
    return json.dumps(left,sort_keys=True,separators=(",",":"),allow_nan=False)==\
           json.dumps(right,sort_keys=True,separators=(",",":"),allow_nan=False)

def summary_shape(proof):
    contract.require(proof["schema"]=="trnm.worker-journal-typed-read-qualification.v2"
                     and proof.get("dependency_profile")==dependency_profile()
                     and proof["status"]=="PASS"
                     and proof["closed_types"]==["AckRecord","MessageIngressRecord"],
                     "Typed qualification identity/scope differs")
    rows=proof["cases"];names=[row["name"] for row in rows]
    contract.require(len(names)==len(set(names))==proof["case_pairs"] and len(names)>=400,
                     "Typed integration case roster/count differs")
    required={"ack-exact64mib-string","ingress-exact64mib-100000-records",
              "ack-record-limit-100000","1-record-cap-before-json","2-record-cap-before-json",
              "1-utf8-before-record-cap","2-utf8-before-record-cap",
              "1-incomplete-before-record-cap","2-incomplete-before-record-cap",
              "1-exact-byte-blank","2-exact-byte-blank",
              "1-byte-cap-before-incomplete-json","2-byte-cap-before-incomplete-json",
              "1-wide-unicode-string","2-wide-unicode-string"}
    contract.require(required<=set(names) and {row["kind"] for row in rows}=={1,2}
                     and dict(collections.Counter(row["group"] for row in rows))==proof["groups"],
                     "Full-domain typed coverage differs")
    contract.require(proof["ordinary_protocol_pairs"]==20==len(proof["protocol"])
                     and proof["persistent_stream_pairs"]==1 and proof["persistent_stream_requests"]==6
                     and proof["consumer_executions"]==4==len(proof["consumers"])
                     and proof["consumer_calls"]==72
                     and all(row["ordinary_public_calls"]==18 and row["kinds"]==2
                             and row["status"]=="PASS" for row in proof["consumers"]),
                     "Ordinary stream/public ABI coverage differs")
    contract.require(proof["genuine_hia_planner_and_typed_decoders"] is True
                     and all(proof[name] is False for name in (
                         "runtime_host_business_proxy","runtime_host_language","whole_worker_native",
                         "production_activation","historical_loader_hold_resolved",
                         "independent_dynamic_loader_qualification","allocator_panic_unwind_equivalence")),
                     "Typed qualification claims exceed evidence")
    return True

def verify_build(directory):
    directory=Path(directory);proof=load(directory/"build.json")
    contract.require(proof["schema"]=="trnm.worker-journal-typed-read-build.v1"
                     and proof["status"]=="PASS" and proof["source_inputs"]==proof["source_after"]
                     ==load(directory/"source-before.json"),"Typed build receipt/source binding differs")
    for name,expected in proof["source_inputs"].items():
        contract.require(build.identity(directory/"source"/name)==expected,"Captured build source differs: "+name)
    image=(directory/"reader/owner.elf").read_bytes();contract.reader(image)
    owner=(directory/"owner.o").read_bytes();contract.inspect_object(owner)
    contract.require(build.identity(directory/"owner.o")==proof["owner_object"]
                     and verify_retained(directory/"reference/object-storage")==owner
                     and (directory/"reference/reference.o").read_bytes()==
                         (directory/"reference/object-storage/assembled.o").read_bytes(),
                     "Retained exact emitted object/raw reference/storage receipt differ")
    constructor=directory/"constructor"
    request=contract.REQUEST+image
    contract.require((constructor/"request.before.raw").read_bytes()==request
                     ==(constructor/"request.after.raw").read_bytes()
                     and (constructor/"output.before.raw").read_bytes()==b"\xa5"*(len(owner)+17)
                     and (constructor/"output.after.raw").read_bytes()==owner+b"\xa5"*17
                     and (constructor/"scratch.before.raw").read_bytes()==b"private-constructor-canary"
                     ==(constructor/"scratch.after.raw").read_bytes(),
                     "Actual HIA constructor observation differs")
    receipt=load(constructor/"build.json");object_receipt=load(constructor/"object-build.json")
    contract.require(receipt==proof["constructor"]
                     and receipt["compiler_sha256"]==object_receipt["compiler_sha256"]==contract.COMPILER_SHA256
                     and receipt["object_sha256"]==object_receipt["object_sha256"]
                     ==build.identity(constructor/"emitter.o")["sha256"]
                     and receipt["chain_migration"]["source_sha256"]==
                         proof["source_inputs"]["hia/platform/worker_journal_typed_read/emitter.hepta"]["sha256"],
                     "Actual HIA constructor compiler/source binding differs")
    contract.require([r["case"] for r in proof["constructor_calls"]]==
                     ["exact","empty","wrong","long","short-output"]
                     and proof["constructor_calls"][0]["value"]==len(owner)
                     and all(r["value"]==0xfffffffe for r in proof["constructor_calls"][1:]),
                     "Actual constructor admission/refusal roster differs")
    components={}
    for name,module in (("wjt_ack",ack_build),("wjt_ingress",ingress_build)):
        module.verify(directory/name)
        contract.require(load(directory/name/"build.json")==proof["components"][name],
                         "Genuine DTO build proof differs")
        components[name]=(directory/name/"owner.o").read_bytes()
    planner=directory/"wjt_plan";plan=(planner/"owner.o").read_bytes()
    components["wjt_plan"]=plan
    contract.require(contract.digest(plan)==contract.PLANNER_SHA256
                     and build.identity(planner/"owner.o")==proof["components"]["wjt_plan"]["object"],
                     "Exact genuine planner object differs")
    producer=planner/"producer";invocation=load(producer/"compiler.receipt.json")
    plan_receipt=load(planner/"receipt.json")
    contract.require(invocation==proof["components"]["wjt_plan"]["compiler_invocation"]
                     and plan_receipt==proof["components"]["wjt_plan"]["compiler_receipt"]
                     and invocation["exit_code"]==0 and invocation["timed_out"] is False
                     and invocation["seals"]==15 and invocation["compiler_sha256"]==contract.COMPILER_SHA256
                     and contract.digest((producer/"native-compiler.elf").read_bytes())==contract.COMPILER_SHA256
                     and (producer/"compiler.stdout.raw").read_bytes()==plan
                     and (producer/"compiler.stdin.raw").read_bytes()==(planner/"source.wire").read_bytes()
                     and not (producer/"compiler.stderr.raw").read_bytes()
                     and plan_receipt["object_sha256"]==contract.PLANNER_SHA256
                     and plan_receipt["compiler_sha256"]==contract.COMPILER_SHA256,
                     "Actual held genuine planner production differs")
    for stream in ("stdin","stdout","stderr"):
        contract.require(contract.digest((producer/("compiler."+stream+".raw")).read_bytes())==
                         invocation[stream+"_sha256"],"Planner actual compiler stream differs")
    from hepta.hia_agent_assembly import render_assembly
    core=load(planner/"core.json");selected=dict(core);selected["module"]="selfhost_elf"
    contract.require(render_assembly(selected).encode()==(planner/"source.wire").read_bytes(),
                     "Planner captured Core/compiler wire differs")
    for name,raw in components.items():
        renamed=(directory/(name+".o")).read_bytes()
        verify_renamed_object(raw,renamed,"f0",name)
        proof_row=proof["renames"][name]
        contract.require(proof_row["exit_code"]==0
                         and proof_row["before"]==build.identity(directory/name/"owner.o")
                         and proof_row["after"]==build.identity(directory/(name+".o"))
                         and proof_row["all_other_symbol_section_relocation_semantics_preserved"] is True
                         and not (directory/(name+"-rename.stdout.raw")).read_bytes()
                         and not (directory/(name+"-rename.stderr.raw")).read_bytes(),
                         "Scoped exact symbol rename receipt differs")
    for kind,filename in (("shared","owner.so"),("normal","owner.elf")):
        raw=(directory/filename).read_bytes();expected=proof["artifacts"][kind]
        contract.require({k:expected[k] for k in ("bytes","sha256")}==build.identity(directory/filename)
                         and expected["elf"]==build.inspect_linked(raw,image,kind,components),
                         "Complete linked typed owner differs")
        _,_,symbols,_=elf(raw)
        exports=sorted(r["name"] for r in symbols(".dynsym") if r["section"] and r["info"]>>4==1)
        contract.require(exports==(list(contract.PUBLIC) if kind=="shared" else []),"Public native export set differs")
        link=proof["links"][kind]
        contract.require(link["exit_code"]==0 and not (directory/(kind+"-link.stderr.raw")).read_bytes()
                         and (directory/(kind+"-link.stdout.raw")).read_text().splitlines()==link["traced_inputs"],
                         "Actual complete link trace differs")
    for name,expected in proof["build_tools"].items():
        contract.require(build.identity(directory/"build-tools"/name)==expected,"Retained native build tool differs")
    for expected in proof["platform_inputs"].values():
        contract.require(build.identity(directory/expected["retained"])==
                         {k:expected[k] for k in ("bytes","sha256")},"Retained native platform input differs")
    return proof

def verify_original(directory,source_root):
    directory=Path(directory);proof=load(directory/"original-build.json")
    contract.require(proof.get("schema")=="trnm.original-worker-journal-typed-read.v2"
                     and proof.get("dependency_profile")==require_current_locks(source_root)==dependency_profile()
                     and proof["status"]=="PASS" and proof["original_operation_bodies_unchanged"] is True
                     and proof["primitive_oracle_executed"] is False
                     and proof["original_complete_worker_suite_run"] is False
                     and proof["unchanged_operations"]==
                         ["read<AckRecord>","read<MessageIngressRecord>","decode<T>","read_raw"],
                     "Original typed-read scope differs")
    for path,key in (("read-reference","artifact"),("reference.rs","driver"),
                     ("worker_journal.rs","projected_journal"),("OriginalTypes.rs","original_types")):
        contract.require(build.identity(directory/path)==proof[key],"Original read artifact/source differs")
    graph=directory/"locked-graph";g=load(graph/"build.json")
    ingress_qualify.verify_original(graph,source_root)
    contract.require(same_record(g,proof["locked_graph"]) and g["full_lock_sha256"]==proof["full_lock_sha256"],
                     "Exact original locked graph binding differs")
    for group in ("rlibs","proc_macros"):
        for name,expected in g[group].items():
            contract.require(build.identity(graph/name)==expected,"Original compiled locked dependency differs")
    for name,expected in g["parser_sources"].items():
        contract.require(build.identity(graph/"parser-source"/name)==expected,"Original parser/derive input differs")
    for name,record in g["complete_serde_sources_checked"].items():
        archive=graph/"package-archives"/(name+"-"+record["version"]+".crate")
        contract.require(build.identity(archive)==record["archive"]
                         and record["archive"]["sha256"]==record["package_checksum"]
                         and record["cached_inputs_equal_complete_locked_archive"] is True,
                         "Original complete locked package archive differs")
        for relative,expected in record["files"].items():
            if relative.endswith(".rs") or relative=="Cargo.toml":
                contract.require(build.identity(graph/"complete-serde-source"/name/relative)==expected,
                                 "Captured complete original Serde source differs")
    command=load(directory/"compile-read.command.json")
    contract.require(same_record(command,proof["compiler_command"]) and type(proof["compiler_command"]["exit_code"]) is int
                     and type(command["exit_code"]) is int and command["exit_code"]==0
                     and command["timed_out"] is False and command["timeout_seconds"]==60,
                     "Actual original read compiler command differs")
    for stream in ("stdout","stderr"):
        contract.require(build.identity(directory/("compile-read."+stream+".raw"))==command[stream]
                         and not (directory/("compile-read."+stream+".raw")).read_bytes(),
                         "Actual original compiler output differs")
    return proof

def _run_receipt(directory,label,binary):
    proof=load(directory/(label+".receipt.json"))
    contract.require(proof["binary"]==binary and proof["timeout_seconds"]==60 and proof["timed_out"] is False,
                     "Ordinary executable/budget binding differs")
    for stream in ("stdin","stdout","stderr"):
        contract.require(build.identity(directory/(label+"."+stream+".raw"))==proof[stream],
                         "Ordinary retained stream differs")
    return proof

def verify(directory,*,override=None):
    directory=Path(directory);proof=load(directory/"qualification.json") if override is None else override
    summary_shape(proof)
    before=proof["source_inputs"]
    contract.require(before==proof["source_after"]==load(directory/"source-before.json")
                     ==load(directory/"source-after.json"),"Source interval binding differs")
    for name,expected in before.items():
        contract.require(build.identity(directory/"source"/name)==expected,"Retained qualification source differs")
    native=verify_build(directory/"native");original=verify_original(directory/"original",directory/"source")
    contract.require(native==proof["native"] and original==proof["original"]
                     and native["source_inputs"]==before,"Top-level actual native/original binding differs")
    for row in proof["cases"]:
        case=directory/"cases"/row["name"]
        contract.require(observe.readback(case)==row["comparison"],"Retained complete typed case differs")
        _run_receipt(case,"original",original["artifact"])
        _run_receipt(case,"native",{k:native["artifacts"]["normal"][k] for k in ("bytes","sha256")})
    from .qualify import protocol_cases
    expected_protocol=[]
    for name,wire,args,code in protocol_cases():
        path=directory/"protocol"/name
        for label,binary in (("original",original["artifact"]),
                             ("native",{k:native["artifacts"]["normal"][k] for k in ("bytes","sha256")})):
            receipt=_run_receipt(path,label,binary)
            contract.require(receipt["exit_code"]==code and receipt["argv"][1:]==list(args)
                             and (path/(label+".stdin.raw")).read_bytes()==wire
                             and not (path/(label+".stdout.raw")).read_bytes()
                             and not (path/(label+".stderr.raw")).read_bytes(),"Ordinary protocol readback differs")
        expected_protocol.append({"name":name,"exit_code":code,"status":"PASS"})
    contract.require(proof["protocol"]==expected_protocol==load(directory/"protocol/report.json"),
                     "Protocol roster differs")
    stream=load(directory/"stream/report.json");kinds=[];expected_wire=b""
    for row in stream["results"]:
        case=load(directory/"cases"/row["name"]/"case.json");kinds.append(case["kind"])
        expected_wire+=observe.request(case["kind"],bytes.fromhex(case["path_hex"]))
    for label,binary in (("original",original["artifact"]),
                         ("native",{k:native["artifacts"]["normal"][k] for k in ("bytes","sha256")})):
        receipt=_run_receipt(directory/"stream",label,binary)
        contract.require(receipt["exit_code"]==0
                         and (directory/"stream"/(label+".stdin.raw")).read_bytes()==expected_wire
                         and not (directory/"stream"/(label+".stderr.raw")).read_bytes(),"Persistent actual input differs")
    a=observe.original_stream((directory/"stream/original.stdout.raw").read_bytes(),kinds)
    z=observe.native_stream((directory/"stream/native.stdout.raw").read_bytes(),kinds)
    contract.require(stream["status"]=="PASS" and stream["requests"]==proof["persistent_stream_requests"]==len(a),
                     "Persistent stream count differs")
    for row,left,right in zip(stream["results"],a,z,strict=True):
        path=directory/"cases"/row["name"]
        value=observe.compare(load(path/"case.json"),left,right,(path/"source.raw").read_bytes())
        contract.require(value==row["comparison"],"Persistent complete result differs")
    public=load(directory/"consumers/report.json")
    contract.require(public==proof["consumers"],"Ordinary consumer roster differs")
    for row in public:
        path=directory/"consumers"/row["name"];compiled=load(path/"compile.json")
        receipt=_run_receipt(path,"consumer",row["binary"])
        contract.require(receipt["exit_code"]==0 and not (path/"consumer.stderr.raw").read_bytes()
                         and json.loads((path/"consumer.stdout.raw").read_bytes())==
                             {"status":"PASS","ordinary_public_calls":18,"kinds":2}
                         and load(path/"report.json")==row and compiled["exit_code"]==0
                         and compiled["timed_out"] is False and compiled["timeout_seconds"]==60
                         and build.identity(path/"compiler-retained")==row["compiler"]
                         and build.identity(path/"caller")==row["binary"],
                         "Actual C/C++ ordinary owned calls differ")
        for side in ("stdout","stderr"):
            contract.require(build.identity(path/("compile."+side+".raw"))==compiled[side]
                             and not (path/("compile."+side+".raw")).read_bytes(),"C/C++ compiler stream differs")
        source=_run_receipt(path,"original-values",original["artifact"])
        contract.require(source["exit_code"]==0 and not (path/"original-values.stderr.raw").read_bytes(),
                         "Original values for C/C++ consumer differ")
        for kind,(phase,payload) in enumerate(observe.original_stream((path/"original-values.stdout.raw").read_bytes(),[1,2]),1):
            contract.require(phase==0 and (path/("expected-"+str(kind)+".bin")).read_bytes()==payload,
                             "C/C++ expected values are not exact original observations")
    return {"status":"PASS","source_inputs":len(before),"case_pairs":proof["case_pairs"],
            "ordinary_protocol_pairs":proof["ordinary_protocol_pairs"],
            "consumer_calls":proof["consumer_calls"],"native_code_executed_by_readback":False,
            "historical_loader_hold_resolved":False,"independent_dynamic_loader_qualification":False}
