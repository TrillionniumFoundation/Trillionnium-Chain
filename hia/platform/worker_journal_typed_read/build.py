"""Build the complete typed-read owner from actual HIA products and reviewed ISA."""
from pathlib import Path
import argparse
import ast
import json
import os
import shutil
import struct
import subprocess

from hia.platform.build import new_output
from hia.platform.qualification_preflight import COMMAND, require_audit
from hia.platform.worker_journal_typed_read import contract
from hia.platform.worker_journal_typed_read.authoring.generate_emitter import reference, generate
from hia.platform.worker_journal_read.build import build as build_reader
from hia.platform.worker_journal_read import contract as reader_contract
from hia.platform.worker_journal_ack_decode import build as ack_build
from hia.platform.worker_journal_ingress_decode import build as ingress_build
from hia.platform.worker_journal_ack_decode import qualify as ack_qualify
from hia.platform.worker_journal_ingress_decode import qualify as ingress_qualify
from hia.platform.worker_journal_next_task.contract import verify_renamed_object
from hia.platform.worker_journal_write.contract import elf
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain

HERE = Path(__file__).resolve().parent
ROOT = HIA_ROOT.parent
PLANNER = HIA_ROOT / "src/worker_agent/journal_lines_plan.hepta"
TOOLS = {name: Path("/usr/bin", name).resolve(strict=True)
         for name in ("as", "ld", "readelf", "nm", "objcopy")}

def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2)+"\n")

def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": contract.digest(raw)}

def source_paths():
    paths = {p for p in HERE.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    paths.update(ack_qualify.source_paths())
    paths.update(ingress_qualify.source_paths())
    paths.update(HIA_ROOT/name for name in reader_contract.BUILD_INPUTS)
    paths.update(ROOT/name for name in reader_contract.ROOT_INPUTS)
    paths.update(ROOT/name for name in (
        "hia/platform/elf_object_storage.py", "hia/platform/elf_object_storage.md",
        "hia/tests/test_elf_object_storage.py",
        "hia/src/worker_agent/journal_lines_plan.hepta",
        "hia/src/worker_agent/journal_lines_plan.md",
        "hia/tools/generate_worker_journal_lines_plan.py",
        "hia/tests/test_worker_journal_lines_plan.py",
        "hia/platform/worker_journal_lines_plan/reference.rs",
        "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs",
        "trillionnium/crates/trnm-worker-agent/src/main.rs",
        "trillionnium/crates/trnm-worker-agent/Cargo.toml", "trillionnium/Cargo.lock",
        "hia/components.json", "rust-toolchain.toml"))
    test = ROOT/"hia/tests/test_worker_journal_typed_read.py"
    if test.is_file():
        paths.add(test)
    pending=[p for p in paths if p.suffix==".py"];checked=set()
    def add_module(parts):
        if not parts or parts[0]!="hia":
            return
        for width in range(1,len(parts)+1):
            init=ROOT.joinpath(*parts[:width],"__init__.py")
            if init.is_file() and init not in paths:
                paths.add(init);pending.append(init)
        module=ROOT.joinpath(*parts).with_suffix(".py")
        if module.is_file() and module not in paths:
            paths.add(module);pending.append(module)
    while pending:
        path=pending.pop()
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
        contract.require(path.is_file() and not path.is_symlink(),"Missing source: "+str(path))
    return sorted(paths)

def sources():
    return {p.relative_to(ROOT).as_posix():identity(p) for p in source_paths()}

def inspect_linked(raw,image,kind,components):
    header,rows,symbols,_=elf(raw)
    contract.require(header[1] == (3 if kind=="shared" else 2),"Wrong native product kind")
    segments=[struct.unpack_from("<IIQQQQQQ",raw,header[5]+i*header[9]) for i in range(header[10])]
    contract.require(all((r[1]&3)!=3 for r in segments if r[0]==1),"Writable executable segment")
    stacks=[r for r in segments if r[0]==0x6474e551]
    contract.require(len(stacks)==1 and stacks[0][1]==6,"Native stack must be RW")
    rx,rw=rows[".wjt_read_rx"],rows[".wjt_read_rw"]
    # elf() exposes section addresses as addr, captured explicitly below from
    # the same standard ELF section fields by the local structural reader.
    shaped=contract.sections(raw,require_object=False)
    contract.require(shaped[".wjt_read_rw"]["address"]==shaped[".wjt_read_rx"]["address"]+reader_contract.RX_BYTES,
                     "Embedded reader relative state changed")
    contract.require(rx["data"]+rw["data"]==image,"Linker changed qualified reader bytes")
    text=shaped[".text"]
    entries=symbols(".symtab")
    checked={}
    for name,object_raw in components.items():
        _,original,_,_=elf(object_raw)
        found=[r for r in entries if r["name"]==name and r["section"]]
        contract.require(len(found)==1,"Missing/unresolved genuine HIA symbol: "+name)
        at=found[0]["value"]-text["address"]+text["offset"]
        payload=original[".text"]["data"]
        contract.require(raw[at:at+len(payload)]==payload,"Linker changed genuine HIA instructions: "+name)
        checked[name]={"text_bytes":len(payload),"text_sha256":contract.digest(payload)}
    return {"elf_type":header[1],"rwx":False,"stack":"RW","reader_sha256":contract.digest(image),
            "genuine_hia_text":checked,"dynamic_platform_boundary":True,
            "instruction_semantics_verified_by_this_check":False}

def build(output):
    out=new_output(Path(output))
    pinned_toolchain()
    before=sources();save(out/"source-before.json",before)
    for name in before:
        target=out/"source"/name;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(ROOT/name,target)
    tools={name:identity(path) for name,path in TOOLS.items()}
    preflight=out/"preflight";preflight.mkdir()
    p=subprocess.run(COMMAND,cwd=ROOT,capture_output=True,timeout=30)
    (preflight/"stdout.raw").write_bytes(p.stdout);(preflight/"stderr.raw").write_bytes(p.stderr)
    save(preflight/"receipt.json",{"argv":COMMAND,"cwd":str(ROOT),"exit_code":p.returncode,
        "timed_out":False,"timeout_seconds":30,
        "stdout":{"bytes":len(p.stdout),"sha256":contract.digest(p.stdout)},
        "stderr":{"bytes":len(p.stderr),"sha256":contract.digest(p.stderr)}})
    require_audit(preflight)
    reader_path,reader_proof=build_reader(out/"reader");image=reader_path.read_bytes()
    contract.reader(image)
    expected=reference(image,out/"reference");contract.inspect_object(expected)
    contract.require((HERE/"emitter.hepta").read_bytes()==generate(image),"Typed constructor/source differ")
    request=contract.REQUEST+image
    calls=[]
    with NativeModule(HERE/"emitter.hepta",backend="selfhost",byte_exports=("f0",)) as emitter:
        arguments=[request,b"\xa5"*(len(expected)+17),b"private-constructor-canary"]
        observed=emitter.call("f0",arguments,timeout=60).require_returned()
        contract.require(observed.value==len(expected) and observed.arguments==[request,expected+b"\xa5"*17,arguments[2]],
                         "Actual HIA constructor did not emit the exact typed owner")
        owner=observed.arguments[1][:len(expected)]
        constructor=out/"constructor";constructor.mkdir()
        for index,name in enumerate(("request","output","scratch")):
            (constructor/(name+".before.raw")).write_bytes(arguments[index])
            (constructor/(name+".after.raw")).write_bytes(observed.arguments[index])
        calls.append({"case":"exact","value":observed.value,"abi_status":observed.abi_status})
        for name,supplied,capacity in (("empty",b"",len(expected)),("wrong",b"wrongtag"+image,len(expected)),
                                      ("long",request+b"x",len(expected)),("short-output",request,len(expected)-1)):
            arguments=[supplied,b"\xa5"*capacity,b"private-constructor-canary"]
            observed=emitter.call("f0",arguments,timeout=60).require_returned()
            contract.require(observed.value==0xfffffffe and observed.arguments==arguments,
                             "Constructor refusal changed buffers: "+name)
            calls.append({"case":name,"value":observed.value,"abi_status":observed.abi_status})
        shutil.copy2(emitter.library,constructor/"emitter.so")
        emitter_receipt=emitter.receipt;save(constructor/"build.json",emitter_receipt)
    (out/"owner.o").write_bytes(owner)
    compiler=Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    contract.require(identity(compiler)["sha256"]==contract.COMPILER_SHA256,"Pinned compiler changed")
    receipt,_=build_native(HERE/"emitter.hepta",out/"constructor/emitter.o",backend="selfhost",
        kind="object",byte_exports=("f0",),compiler=str(compiler),compiler_sha256=contract.COMPILER_SHA256)
    contract.require(receipt["object_sha256"]==emitter_receipt["object_sha256"],"Constructor object/execution differ")
    save(out/"constructor/object-build.json",receipt)
    components={};component_proofs={};renames={}
    for name,module in (("wjt_ack",ack_build),("wjt_ingress",ingress_build)):
        _,proof=module.build(out/name,"selfhost");component_proofs[name]=proof
        components[name]=(out/name/"owner.o").read_bytes()
    planner=out/"wjt_plan";planner.mkdir()
    plan_receipt,plan_core=build_native(PLANNER,planner/"owner.o",backend="selfhost",kind="object",
        byte_exports=("f0",),compiler=str(compiler),compiler_sha256=contract.COMPILER_SHA256)
    save(planner/"receipt.json",plan_receipt);save(planner/"core.json",plan_core)
    components["wjt_plan"]=(planner/"owner.o").read_bytes()
    contract.require(contract.digest(components["wjt_plan"])==contract.PLANNER_SHA256,
                     "Exact genuine HIA planner object changed")
    from hepta.hia_agent_assembly import render_assembly
    selected=dict(plan_core);selected["module"]="selfhost_elf"
    wire=render_assembly(selected).encode();(planner/"source.wire").write_bytes(wire)
    produced,invocation=ack_build.held_producer(planner/"producer",wire,compiler)
    contract.require(produced==components["wjt_plan"],"Actual held planner compiler output differs")
    component_proofs["wjt_plan"]={"compiler_receipt":plan_receipt,"compiler_invocation":invocation,
                                "object":identity(planner/"owner.o")}
    objects=[out/"owner.o"]
    for name,raw in components.items():
        source=out/name/"owner.o";target=out/(name+".o")
        argv=[str(TOOLS["objcopy"]),"--redefine-sym","f0="+name,str(source),str(target)]
        p=subprocess.run(argv,capture_output=True,timeout=30)
        (out/(name+"-rename.stdout.raw")).write_bytes(p.stdout)
        (out/(name+"-rename.stderr.raw")).write_bytes(p.stderr)
        contract.require(p.returncode==0 and not p.stdout and not p.stderr,"Scoped HIA symbol rename failed")
        verify_renamed_object(raw,target.read_bytes(),"f0",name)
        renames[name]={"argv":argv,"exit_code":p.returncode,"before":identity(source),"after":identity(target),
                       "all_other_symbol_section_relocation_semantics_preserved":True}
        objects.append(target)
    links={};artifacts={};platform_inputs={}
    for kind,filename in (("shared","owner.so"),("normal","owner.elf")):
        target=out/filename
        argv=[str(TOOLS["ld"]),"-m","elf_x86_64","-z","defs","-z","noexecstack","-z","relro","-z","now",
              "--build-id=none","--hash-style=both","-Bsymbolic-functions",
              "--version-script="+str(HERE/"owned.map"),"-T",str(HERE/"owner_sections.ld"),"-t"]
        argv += ["-shared"] if kind=="shared" else ["-e","_start","--dynamic-linker=/lib64/ld-linux-x86-64.so.2"]
        argv += [str(p) for p in objects]+["-lc","-o",str(target)]
        p=subprocess.run(argv,capture_output=True,timeout=30,env={"PATH":"/usr/bin:/bin","LC_ALL":"C"})
        (out/(kind+"-link.stdout.raw")).write_bytes(p.stdout);(out/(kind+"-link.stderr.raw")).write_bytes(p.stderr)
        links[kind]={"argv":argv,"exit_code":p.returncode,"timeout_seconds":30}
        contract.require(p.returncode==0 and not p.stderr,"Typed owner link failed: "+p.stderr.decode(errors="replace"))
        trace=p.stdout.decode().splitlines()
        contract.require(trace[:len(objects)]==[str(x) for x in objects],"Actual HIA link inputs differ")
        links[kind]["traced_inputs"]=trace
        for name in trace[len(objects):]:
            path=Path(name);contract.require(path.is_absolute() and path.is_file(),"Unaccounted platform input")
            value={"resolved":str(path.resolve(strict=True)),**identity(path)}
            contract.require(name not in platform_inputs or platform_inputs[name]==value,"Platform input changed")
            platform_inputs[name]=value
        artifacts[kind]={"filename":filename,**identity(target),
                         "elf":inspect_linked(target.read_bytes(),image,kind,components)}
        target.chmod(0o500)
        for label,options in (("headers",["-lW"]),("dynamic",["-dW"]),("relocations",["-rW"])):
            check=subprocess.run([str(TOOLS["readelf"]),*options,str(target)],capture_output=True,check=True,timeout=15)
            (out/(kind+"-"+label+".txt")).write_bytes(check.stdout)
        exported=subprocess.check_output([str(TOOLS["nm"]),"-D","--defined-only",str(target)],timeout=15)
        (out/(kind+"-exports.txt")).write_bytes(exported)
        contract.require([line.split()[-1] for line in exported.decode().splitlines()]
                         ==(list(contract.PUBLIC) if kind=="shared" else []),"Typed owner public exports differ")
    after=sources();contract.require(after==before,"Typed owner source changed during build")
    (out/"build-tools").mkdir()
    for name,path in TOOLS.items():
        contract.require(identity(path)==tools[name],"Native build tool changed")
        shutil.copy2(path,out/"build-tools"/name)
    (out/"platform-inputs").mkdir()
    for index,(name,value) in enumerate(sorted(platform_inputs.items())):
        contract.require(identity(name)=={key:value[key] for key in ("bytes","sha256")},"Platform input changed")
        shutil.copy2(name,out/"platform-inputs"/str(index));value["retained"]="platform-inputs/"+str(index)
    proof={"schema":"trnm.worker-journal-typed-read-build.v1","status":"PASS",
           "source_inputs":before,"source_after":after,"build_tools":tools,"reader":reader_proof,
           "reader_sha256":contract.READER_SHA256,"constructor":emitter_receipt,"constructor_calls":calls,
           "owner_object":identity(out/"owner.o"),"components":component_proofs,"renames":renames,
           "artifacts":artifacts,"links":links,"platform_inputs":platform_inputs,
           "runtime_host_business_proxy":False,"runtime_host_language":False,
           "genuine_hia_planner_and_typed_decoders":True,"shared_file_image":True,
           "whole_worker_native":False,"production_activation":False,
           "semantic_qualification_by_this_build":False,"allocator_panic_unwind_equivalence":False}
    save(out/"build.json",proof)
    return out/"owner.elf",proof

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--output",required=True)
    args=parser.parse_args();executable,proof=build(args.output)
    print(json.dumps({"status":proof["status"],"executable":str(executable),"sha256":identity(executable)["sha256"]}))
