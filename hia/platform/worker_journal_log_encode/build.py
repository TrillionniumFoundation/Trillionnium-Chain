"""Source-bound genuine HIA worker log record compiler and independent build readback."""
from pathlib import Path
import fcntl
import hashlib
import json
import os
import subprocess
import time

from hia.platform.worker_journal_write.contract import elf, require
from hia.tools.toolchain import HIA_ROOT, checked_source, build_native, pinned_toolchain
from .original import identity, save, run

SOURCE = "src/worker_agent/journal_log_record_encode.hepta"
SOURCE_SHA256 = "1009c472273fd8390e4105f9ea3177c857d5969e73eb0f3ad1deca3dba253aa7"
COMPOSED_SHA256 = "ac8552e9972be7966a249853e5c38caa9546072575bbf7bb78cd0586bee4c866"
CORE_SHA256 = "91fb61320cbb84e12edc3f6c9364bd709669d4d876ed84bb94dbe3e6a97e713e"
WIRE_SHA256 = "ed7e8ece06cb3ef98dc5578f9b578c78d6c0b33729085cb7d178ec4248abb4de"
OBJECT_SHA256 = "6a7dabc0c92aa98daaae75b0da9a95ae82787599d89f9c74669050cf9ef0242d"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
TOOLCHAIN_REVISION = "f33d8da316de8fdf27b504371f1a5310997ff548"
INPUTS = {
    SOURCE:SOURCE_SHA256,
    "src/worker_agent/journal_ack_record_encode.hepta":"33612fd1e2a379d8ac7776771d6fc356d3856d943d60927c2649e6ab7f17c790",
    "src/bench/text.hepta":"70ece596e813feb515afe8c3abd08122fe6c44ef85bc80f47d17bc071ec5350d",
    "src/bench/workload.hepta":"8f5a2b5c819521a4e4a53336e547f6648f278d95a561cef68470b387083f76a3",
    "src/codec/json_primitives.hepta":"63d136da127f7b2dd619535712c2eeb43bf0dbfb4e69be245a626d5bdecf915f",
}
INCLUDES = [
    {"source":"src/worker_agent/journal_ack_record_encode.hepta","functions":["ja_read","ja_mget","ja_mput","ja_reserve","ja_word","ja_digits","ja_string"]},
    {"source":"src/bench/text.hepta","functions":["bt_u64","bt_u128"]},
    {"source":"src/codec/json_primitives.hepta","functions":["value_utf8","value_word"]},
]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":")).encode()


def check_receipt(receipt, backend):
    require(receipt["ok"] is True, "Actual HIA compiler did not succeed")
    m=receipt["chain_migration"]
    require(m["backend"]==backend and m["source_sha256"]==SOURCE_SHA256
            and m["composed_source_sha256"]==COMPOSED_SHA256 and m["core_sha256"]==CORE_SHA256
            and m["toolchain_revision"]==TOOLCHAIN_REVISION and m["whole_chain_native"] is False,
            "worker log record source/Core/native backend provenance differs")
    captured={r["path"]:r["sha256"] for r in m["inputs"]}
    require(len(captured)==len(m["inputs"]) and set(captured)=={*INPUTS,"components.json"}
            and all(captured[n]==value for n,value in INPUTS.items()),
            "Exact HIA worker log record dependency closure differs")
    if backend=="selfhost":
        require(receipt["schema"]=="trnm.hia.selfhost-build.v1"
                and receipt["kind"]=="object" and receipt["exports"]==["f0"]
                and receipt["object_sha256"]==OBJECT_SHA256
                and receipt["compiler_sha256"]==COMPILER_SHA256
                and receipt["compiler_wire_sha256"]==WIRE_SHA256
                and receipt["borrowed_entry_profile"]=="legacy-f0-private-buffers"
                and receipt["claims"]["self_hosted"] is True
                and receipt["claims"]["python_emitter_used"] is False
                and receipt["claims"]["fallback_used"] is False,
                "worker log record actual fixed selfhost compiler contract differs")
    return captured


def held_producer(directory,wire,compiler):
    raw=compiler.read_bytes()
    require(sha(raw)==COMPILER_SHA256,"Exact worker log record native compiler required")
    directory.mkdir()
    (directory/"native-compiler.elf").write_bytes(raw)
    (directory/"compiler.stdin.raw").write_bytes(wire)
    fd=os.memfd_create("trnm-log-encode-compiler",os.MFD_ALLOW_SEALING)
    try:
        at=0
        while at<len(raw):
            count=os.write(fd,raw[at:]);require(count>0,"Short fixed compiler capture");at+=count
        os.fchmod(fd,0o500)
        fcntl.fcntl(fd,getattr(fcntl,"F_ADD_SEALS",1033),15)
        seals=fcntl.fcntl(fd,getattr(fcntl,"F_GET_SEALS",1034))
        require(seals==15,"Fixed native compiler capture is not sealed")
        argv=["/proc/self/fd/"+str(fd)]
        started=time.monotonic()
        try:
            p=subprocess.run(argv,input=wire,capture_output=True,timeout=30,
                             cwd=HIA_ROOT.parent,env={"PATH":""},pass_fds=(fd,))
            stdout,stderr,code,timed_out=p.stdout,p.stderr,p.returncode,False
        except subprocess.TimeoutExpired as error:
            stdout,stderr,code,timed_out=error.stdout or b"",error.stderr or b"",None,True
        for name,data in (("stdout",stdout),("stderr",stderr)):
            (directory/("compiler."+name+".raw")).write_bytes(data)
        proof={"argv":argv,"cwd":str(HIA_ROOT.parent),"environment":{"PATH":""},
               "pass_fds":[fd],"seals":seals,"compiler_sha256":sha(raw),
               "timeout_seconds":30,"timed_out":timed_out,"exit_code":code,
               "seconds":time.monotonic()-started,"stdin_sha256":sha(wire),
               "stdout_sha256":sha(stdout),"stderr_sha256":sha(stderr)}
        save(directory/"compiler.receipt.json",proof)
        require(code==0 and not timed_out and not stderr,"Actual held HIA compilation failed")
        return stdout,proof
    finally:
        os.close(fd)


def inspect_selfhost(raw):
    require(len(raw)==78736 and sha(raw)==OBJECT_SHA256,"Fixed genuine worker log record object differs")
    header,sections,symbols,_=elf(raw)
    entries=symbols(".symtab")
    exports=[r for r in entries if r["section"] and r["info"]>>4==1]
    require(header[1]==1 and not [r for r in entries if r["section"]==0 and r["name"]]
            and len(exports)==1 and exports[0]["name"]=="f0"
            and exports[0]["value"]==0 and exports[0]["bytes"]==78
            and not any(s["type"] in (4,9) for s in sections.values()),
            "Genuine worker log record object imports/relocations/entry differ")
    return {"bytes":len(raw),"sha256":sha(raw),"text_bytes":len(sections[".text"]["data"]),
            "text_sha256":sha(sections[".text"]["data"]),"imports":[],"relocations":[],
            "entry":"f0","entry_offset":0,"runtime_host_business_proxy":False}


def build(directory,backend):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=False)
    from .authoring.generate_encoder import generate
    require((HIA_ROOT/SOURCE).read_text()==generate(),"worker log record authored HIA output differs")
    checked,raw,_,_,inputs=checked_source(HIA_ROOT/SOURCE)
    core=checked.as_dict()
    require(sha(raw)==COMPOSED_SHA256 and sha(canonical(core))==CORE_SHA256,
            "Genuine worker log record composed source/Core differs")
    (directory/"composed.hepta").write_bytes(raw);save(directory/"core.json",core)
    for path,data in inputs:
        relative=path.relative_to(HIA_ROOT);dst=directory/"source"/relative
        dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(data)
    kwargs={}
    if backend=="selfhost":
        kwargs={"compiler":os.environ["HIA_NATIVE_COMPILER"],"compiler_sha256":COMPILER_SHA256}
    obj=directory/"owner.o"
    receipt,compiled=build_native(HIA_ROOT/SOURCE,obj,byte_exports=("f0",),
                                  kind="object",backend=backend,**kwargs)
    require(compiled==core,"worker log record Core changed during native compilation")
    captured=check_receipt(receipt,backend);save(directory/"receipt.json",receipt)
    proof={"schema":"trnm.genuine-worker-log-record-encode-build.v1","status":"PASS","backend":backend,
           "source_inputs":captured,"source_after":captured.copy(),"compiler_receipt":receipt,
           "private_bytes":128,"public_header_bytes":16,
           "scratch_minimum":"128 bytes","output_minimum":"16 + exact encoded JSON byte length",
           "semantic_input_limit":None,
           "foreign_span_limit":(1 << 20) if backend=="direct" else None,
           "semantic_output_limit":None,"newline_emitted":False,"atomic_output_refusal":True,
           "input_magic":"WJLOGR01","output_magic":"WJLOGJ01",
           "record_types":["WorkerEvent","ProgressRecord","SubmissionRecord"],
           "clock_acquisition_replaced":False,"template_construction_replaced":False,
           "append_io_replaced":False,"whole_worker_native":False,"rust_retired":False}
    if backend=="selfhost":
        from hepta.hia_agent_assembly import render_assembly
        selected=dict(core);selected["module"]="selfhost_elf"
        wire=render_assembly(selected).encode()
        require(sha(wire)==WIRE_SHA256,"worker log record native compiler wire differs")
        (directory/"source.wire").write_bytes(wire)
        compiler=Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
        produced,invocation=held_producer(directory/"producer",wire,compiler)
        require(produced==obj.read_bytes(),"Actual held compiler output differs from built object")
        proof["compiler_invocation"]=invocation
        proof["object_shape"]=inspect_selfhost(produced)
    export_map=(Path(__file__).resolve().parent/"owned.map").read_bytes()
    require(export_map==b"{\n  global: f0;\n  local: *;\n};\n","Exact private component export map differs")
    (directory/"owned.map").write_bytes(export_map)
    linker=Path("/usr/bin/ld").resolve(strict=True)
    (directory/"linker-retained").write_bytes(linker.read_bytes())
    argv=[linker,"-m","elf_x86_64","-shared","-z","defs","-z","noexecstack",
          "-z","relro","-z","now","--build-id=none","--hash-style=both",
          "--version-script="+str(directory/"owned.map"),obj,
          "-lc","-o",directory/"owner.so"]
    stdout,stderr,link=run(directory,"link",argv,cwd=HIA_ROOT.parent,timeout=30)
    require(not stdout and not stderr,"Unexpected worker log record shared link output")
    from hepta.elf_shared_abi import inspect_owned_shared_elf
    inspect_owned_shared_elf((directory/"owner.so").read_bytes(),("f0",))
    if backend=="selfhost":
        _,a,_,_=elf(obj.read_bytes());_,z,_,_=elf((directory/"owner.so").read_bytes())
        require(a[".text"]["data"]==z[".text"]["data"],
                "Linker changed genuine worker log record instruction bytes")
    require(all(sha((HIA_ROOT/n).read_bytes())==v for n,v in captured.items()),
            "worker log record source changed during emission")
    proof.update({"object":identity(obj),"library":identity(directory/"owner.so"),
                  "linker":{"path":str(linker),**identity(linker)},"link_command":link,
                  "export_map":identity(directory/"owned.map")})
    save(directory/"build.json",proof)
    require(verify(directory)==proof["library"],"worker log record build readback differs")
    return directory/"owner.so",proof


def verify(directory,*,override=None):
    directory=Path(directory)
    proof=json.loads((directory/"build.json").read_bytes()) if override is None else override
    receipt=json.loads((directory/"receipt.json").read_bytes())
    backend=proof["backend"]
    require(backend in ("direct","selfhost") and proof["schema"]=="trnm.genuine-worker-log-record-encode-build.v1"
            and proof["status"]=="PASS" and proof["compiler_receipt"]==receipt,
            "worker log record native build receipt binding differs")
    captured=check_receipt(receipt,backend)
    require(proof["source_inputs"]==proof["source_after"]==captured
            and proof["private_bytes"]==128 and proof["public_header_bytes"]==16
            and proof["scratch_minimum"]=="128 bytes"
            and proof["output_minimum"]=="16 + exact encoded JSON byte length"
            and proof["semantic_input_limit"] is None
            and proof["foreign_span_limit"]==((1 << 20) if backend=="direct" else None)
            and proof["semantic_output_limit"] is None and proof["newline_emitted"] is False
            and proof["atomic_output_refusal"] is True and proof["input_magic"]=="WJLOGR01"
            and proof["output_magic"]=="WJLOGJ01"
            and proof["record_types"]==["WorkerEvent","ProgressRecord","SubmissionRecord"]
            and proof["clock_acquisition_replaced"] is False
            and proof["template_construction_replaced"] is False and proof["append_io_replaced"] is False
            and proof["whole_worker_native"] is False and proof["rust_retired"] is False,
            "worker log record build source/scope differs")
    for n,expected in captured.items():
        require(sha((directory/"source"/n).read_bytes())==expected,"Captured HIA source differs: "+n)
    manifest=json.loads((directory/"source/components.json").read_bytes())
    require(manifest["includes"][SOURCE]==INCLUDES,"worker log record explicit function selection differs")
    raw=(directory/"composed.hepta").read_bytes()
    require(sha(raw)==COMPOSED_SHA256,"Captured composed worker log record source differs")
    pinned_toolchain()
    from hepta.hia_agent_assembly import assemble_program,render_assembly
    core=json.loads((directory/"core.json").read_bytes())
    require(assemble_program(raw).as_dict()==core and sha(canonical(core))==CORE_SHA256,
            "Captured Core does not derive from exact genuine worker log record source")
    require(identity(directory/"owner.o")==proof["object"]
            and identity(directory/"owner.so")==proof["library"]
            and identity(directory/"linker-retained")=={k:proof["linker"][k] for k in ("bytes","sha256")},
            "worker log record actual native artifact/linker differs")
    require((directory/"owned.map").read_bytes()==b"{\n  global: f0;\n  local: *;\n};\n"
            and identity(directory/"owned.map")==proof["export_map"],
            "Retained private worker log record export map differs")
    link=json.loads((directory/"link.command.json").read_bytes())
    require(link==proof["link_command"] and link["exit_code"]==0 and link["timed_out"] is False
            and identity(directory/"link.stdout.raw")==link["stdout"]
            and identity(directory/"link.stderr.raw")==link["stderr"]
            and not (directory/"link.stdout.raw").read_bytes()
            and not (directory/"link.stderr.raw").read_bytes(),
            "Actual worker log record linker invocation differs")
    if backend=="selfhost":
        selected=dict(core);selected["module"]="selfhost_elf"
        wire=render_assembly(selected).encode()
        require(sha(wire)==WIRE_SHA256 and wire==(directory/"source.wire").read_bytes(),
                "Captured actual worker log record compiler wire differs")
        producer=directory/"producer"
        invocation=json.loads((producer/"compiler.receipt.json").read_bytes())
        require(invocation==proof["compiler_invocation"] and invocation["exit_code"]==0
                and invocation["timed_out"] is False and invocation["seals"]==15
                and invocation["compiler_sha256"]==COMPILER_SHA256
                and sha((producer/"native-compiler.elf").read_bytes())==COMPILER_SHA256
                and (producer/"compiler.stdin.raw").read_bytes()==wire
                and not (producer/"compiler.stderr.raw").read_bytes(),
                "Actual held worker log record compiler invocation differs")
        for stream in ("stdin","stdout","stderr"):
            require(sha((producer/("compiler."+stream+".raw")).read_bytes())==invocation[stream+"_sha256"],
                    "Actual worker log record compiler stream differs")
        obj=(directory/"owner.o").read_bytes()
        require(obj==(producer/"compiler.stdout.raw").read_bytes()
                and inspect_selfhost(obj)==proof["object_shape"],"worker log record actual fixed compiler output differs")
        _,a,_,_=elf(obj);_,z,_,_=elf((directory/"owner.so").read_bytes())
        require(a[".text"]["data"]==z[".text"]["data"],"worker log record shared instruction bytes differ")
    return proof["library"]
