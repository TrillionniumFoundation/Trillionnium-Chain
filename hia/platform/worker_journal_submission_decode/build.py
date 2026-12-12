"""Source-bound genuine HIA SubmissionRecord compiler and independent build readback."""
from pathlib import Path
import fcntl
import hashlib
import json
import os
import subprocess
import time

from hia.platform.worker_journal_write.contract import elf, require
from hia.platform.worker_journal_ack_decode.build import INCLUDES as ACK_PARSER_INCLUDES
from hia.tools.toolchain import HIA_ROOT, checked_source, build_native, pinned_toolchain
from .original import identity, save, run

SOURCE = "src/worker_agent/journal_submission_record_decode.hepta"
SOURCE_SHA256 = "b7bf2ff52bc648030bd3fa4280bffce52e374ce2bcd174f6657d22fe535a9919"
COMPOSED_SHA256 = "a65fce01fec160246502f55a73e64ea195d0d886bd6ce8a1889b957f8b2a4ee6"
CORE_SHA256 = "5950364b23f4a8f513b81e5e8a9b1f5430843bd251e2dc3435512bd55f1cd2e1"
WIRE_SHA256 = "dcde2bb1a8448efeb654dda4a183a4f24a156bfa16467030732b56cfe38c9021"
OBJECT_SHA256 = "ca29ec04296c31a516a53ecfc8058ebf35a66531f856687a357e560e179465a2"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
TOOLCHAIN_REVISION = "f33d8da316de8fdf27b504371f1a5310997ff548"
INPUTS = {
    SOURCE: SOURCE_SHA256,
    "src/worker_agent/journal_ack_record_decode.hepta": "d6ecfebb8aa4d8e68351a453af962ad236983060c1a74db0b2f321473fa207bc",
    "src/worker_agent/journal_state_parse.hepta": "364a0e8b58fb40ccafd3e8875f341ab44420252fad6d07bd834d552c48699c2c",
    "src/codec/json_number.hepta": "c02560bebfabee74def99d26b2308f044b0598c9a3e07ac85c9a709e5cd3e0dd",
    "src/crypto/sha256_stream.hepta": "a9963eb3bf233d699b8739999a8b3740e4fef755ef7e3a679ae31788987f13fe",
    "src/math/binary64.hepta": "c88559a356bf721ed4a124d9c88f232ef11a12d1a9669f0eb77b6f83022dd8e0",
    "src/codec/json_primitives.hepta": "63d136da127f7b2dd619535712c2eeb43bf0dbfb4e69be245a626d5bdecf915f",
}
INCLUDES = [
    {"source":"src/worker_agent/journal_ack_record_decode.hepta","functions":["ak_u128"]},
    *ACK_PARSER_INCLUDES,
    {"source":"src/codec/json_primitives.hepta","functions":["value_utf8"]},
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
            "SubmissionRecord source/Core/native backend provenance differs")
    captured={r["path"]:r["sha256"] for r in m["inputs"]}
    require(len(captured)==len(m["inputs"]) and set(captured)=={*INPUTS,"components.json"}
            and all(captured[n]==value for n,value in INPUTS.items()),
            "Exact HIA SubmissionRecord dependency closure differs")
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
                "SubmissionRecord actual fixed selfhost compiler contract differs")
    return captured


def held_producer(directory,wire,compiler):
    raw=compiler.read_bytes()
    require(sha(raw)==COMPILER_SHA256,"Exact SubmissionRecord native compiler required")
    directory.mkdir()
    (directory/"native-compiler.elf").write_bytes(raw)
    (directory/"compiler.stdin.raw").write_bytes(wire)
    fd=os.memfd_create("trnm-submission-compiler",os.MFD_ALLOW_SEALING)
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
    require(len(raw)==275216 and sha(raw)==OBJECT_SHA256,"Fixed genuine SubmissionRecord object differs")
    header,sections,symbols,_=elf(raw)
    entries=symbols(".symtab")
    exports=[r for r in entries if r["section"] and r["info"]>>4==1]
    require(header[1]==1 and not [r for r in entries if r["section"]==0 and r["name"]]
            and len(exports)==1 and exports[0]["name"]=="f0"
            and exports[0]["value"]==0 and exports[0]["bytes"]==78
            and not any(s["type"] in (4,9) for s in sections.values()),
            "Genuine SubmissionRecord object imports/relocations/entry differ")
    return {"bytes":len(raw),"sha256":sha(raw),"text_bytes":len(sections[".text"]["data"]),
            "text_sha256":sha(sections[".text"]["data"]),"imports":[],"relocations":[],
            "entry":"f0","entry_offset":0,"runtime_host_business_proxy":False}


def build(directory,backend):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=False)
    from .authoring.generate_parser import generate
    require((HIA_ROOT/SOURCE).read_text()==generate(),"SubmissionRecord authored HIA output differs")
    checked,raw,_,_,inputs=checked_source(HIA_ROOT/SOURCE)
    core=checked.as_dict()
    require(sha(raw)==COMPOSED_SHA256 and sha(canonical(core))==CORE_SHA256,
            "Genuine SubmissionRecord composed source/Core differs")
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
    require(compiled==core,"SubmissionRecord Core changed during native compilation")
    captured=check_receipt(receipt,backend);save(directory/"receipt.json",receipt)
    proof={"schema":"trnm.genuine-submission-record-build.v2","status":"PASS","backend":backend,
           "source_inputs":captured,"source_after":captured.copy(),"compiler_receipt":receipt,
           "private_bytes":1024,"public_header_bytes":256,
           "scratch_minimum":"input byte length","output_minimum":"1024 + input byte length",
           "semantic_input_limit":None,"unknown_depth_limit":None,
           "foreign_span_limit":(1 << 20) if backend=="direct" else None,
           "strict_value_substitution":False,"utf8_str_precondition_checked":True,
           "private_utf8_status":101,"successful_wire_magic":"WJLOGR01",
           "successful_record_kind":3,"error_wire_magic":"WJSUBD01",
           "private_journal_io_replaced":False,"clock_acquisition_replaced":False,
           "template_construction_replaced":False,"whole_worker_native":False,"rust_retired":False}
    if backend=="selfhost":
        from hepta.hia_agent_assembly import render_assembly
        selected=dict(core);selected["module"]="selfhost_elf"
        wire=render_assembly(selected).encode()
        require(sha(wire)==WIRE_SHA256,"SubmissionRecord native compiler wire differs")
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
    require(not stdout and not stderr,"Unexpected SubmissionRecord shared link output")
    from hepta.elf_shared_abi import inspect_owned_shared_elf
    inspect_owned_shared_elf((directory/"owner.so").read_bytes(),("f0",))
    if backend=="selfhost":
        _,a,_,_=elf(obj.read_bytes());_,z,_,_=elf((directory/"owner.so").read_bytes())
        require(a[".text"]["data"]==z[".text"]["data"],
                "Linker changed genuine SubmissionRecord instruction bytes")
    require(all(sha((HIA_ROOT/n).read_bytes())==v for n,v in captured.items()),
            "SubmissionRecord source changed during emission")
    proof.update({"object":identity(obj),"library":identity(directory/"owner.so"),
                  "linker":{"path":str(linker),**identity(linker)},"link_command":link,
                  "export_map":identity(directory/"owned.map")})
    save(directory/"build.json",proof)
    require(verify(directory)==proof["library"],"SubmissionRecord build readback differs")
    return directory/"owner.so",proof


def verify(directory,*,override=None):
    directory=Path(directory)
    proof=json.loads((directory/"build.json").read_bytes()) if override is None else override
    receipt=json.loads((directory/"receipt.json").read_bytes())
    backend=proof["backend"]
    require(backend in ("direct","selfhost") and proof["schema"]=="trnm.genuine-submission-record-build.v2"
            and proof["status"]=="PASS" and proof["compiler_receipt"]==receipt,
            "SubmissionRecord native build receipt binding differs")
    captured=check_receipt(receipt,backend)
    require(proof["source_inputs"]==proof["source_after"]==captured
            and proof["private_bytes"]==1024 and proof["public_header_bytes"]==256
            and proof["scratch_minimum"]=="input byte length"
            and proof["output_minimum"]=="1024 + input byte length"
            and proof["semantic_input_limit"] is None and proof["unknown_depth_limit"] is None
            and proof["foreign_span_limit"]==((1 << 20) if backend=="direct" else None)
            and proof["strict_value_substitution"] is False
            and proof["utf8_str_precondition_checked"] is True and proof["private_utf8_status"]==101
            and proof["successful_wire_magic"]=="WJLOGR01" and proof["successful_record_kind"]==3
            and proof["error_wire_magic"]=="WJSUBD01"
            and proof["private_journal_io_replaced"] is False
            and proof["clock_acquisition_replaced"] is False and proof["template_construction_replaced"] is False
            and proof["whole_worker_native"] is False and proof["rust_retired"] is False,
            "SubmissionRecord build source/scope differs")
    for n,expected in captured.items():
        require(sha((directory/"source"/n).read_bytes())==expected,"Captured HIA source differs: "+n)
    manifest=json.loads((directory/"source/components.json").read_bytes())
    require(manifest["includes"][SOURCE]==INCLUDES,"SubmissionRecord explicit function selection differs")
    raw=(directory/"composed.hepta").read_bytes()
    require(sha(raw)==COMPOSED_SHA256,"Captured composed SubmissionRecord source differs")
    pinned_toolchain()
    from hepta.hia_agent_assembly import assemble_program,render_assembly
    core=json.loads((directory/"core.json").read_bytes())
    require(assemble_program(raw).as_dict()==core and sha(canonical(core))==CORE_SHA256,
            "Captured Core does not derive from exact genuine SubmissionRecord source")
    require(identity(directory/"owner.o")==proof["object"]
            and identity(directory/"owner.so")==proof["library"]
            and identity(directory/"linker-retained")=={k:proof["linker"][k] for k in ("bytes","sha256")},
            "SubmissionRecord actual native artifact/linker differs")
    require((directory/"owned.map").read_bytes()==b"{\n  global: f0;\n  local: *;\n};\n"
            and identity(directory/"owned.map")==proof["export_map"],
            "Retained private SubmissionRecord export map differs")
    link=json.loads((directory/"link.command.json").read_bytes())
    require(link==proof["link_command"] and link["exit_code"]==0 and link["timed_out"] is False
            and identity(directory/"link.stdout.raw")==link["stdout"]
            and identity(directory/"link.stderr.raw")==link["stderr"]
            and not (directory/"link.stdout.raw").read_bytes()
            and not (directory/"link.stderr.raw").read_bytes(),
            "Actual SubmissionRecord linker invocation differs")
    if backend=="selfhost":
        selected=dict(core);selected["module"]="selfhost_elf"
        wire=render_assembly(selected).encode()
        require(sha(wire)==WIRE_SHA256 and wire==(directory/"source.wire").read_bytes(),
                "Captured actual SubmissionRecord compiler wire differs")
        producer=directory/"producer"
        invocation=json.loads((producer/"compiler.receipt.json").read_bytes())
        require(invocation==proof["compiler_invocation"] and invocation["exit_code"]==0
                and invocation["timed_out"] is False and invocation["seals"]==15
                and invocation["compiler_sha256"]==COMPILER_SHA256
                and sha((producer/"native-compiler.elf").read_bytes())==COMPILER_SHA256
                and (producer/"compiler.stdin.raw").read_bytes()==wire
                and not (producer/"compiler.stderr.raw").read_bytes(),
                "Actual held SubmissionRecord compiler invocation differs")
        for stream in ("stdin","stdout","stderr"):
            require(sha((producer/("compiler."+stream+".raw")).read_bytes())==invocation[stream+"_sha256"],
                    "Actual SubmissionRecord compiler stream differs")
        obj=(directory/"owner.o").read_bytes()
        require(obj==(producer/"compiler.stdout.raw").read_bytes()
                and inspect_selfhost(obj)==proof["object_shape"],"SubmissionRecord actual fixed compiler output differs")
        _,a,_,_=elf(obj);_,z,_,_=elf((directory/"owner.so").read_bytes())
        require(a[".text"]["data"]==z[".text"]["data"],"SubmissionRecord shared instruction bytes differ")
    return proof["library"]
