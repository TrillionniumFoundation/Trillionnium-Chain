"""Construct the new ordinary image through real retained HIA emitters.

This producer has its own source epoch. It does not call, modify, or claim
acceptance by the old libc-gated full install/shared publishers.
"""
from pathlib import Path
import argparse
import json
import os
import struct
import shutil
import sys

from hia.platform.build import new_output
from hia.platform.worker_proc_identity import build as reader
from hia.platform.worker_subreaper_install import build as installation
from hia.platform.worker_subreaper_shared import contract as shared
from hia.platform.worker_subreaper_shared.authoring import generate_emitter as shared_author
from hia.platform.worker_subreaper_shared.build import held_producer
from hia.platform.worker_subreaper_consumer_v1 import authoring, libc_profile, provenance
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, pinned_toolchain, build_native

HERE = Path(__file__).resolve().parent
ROOT = HIA_ROOT.parent
OWN = ("CONTRACT.md", "authoring.py", "constructor.py", "emitter.hepta",
       "libc_profile.py", "provenance.py", "unwind_return_linux_x64.S",
       "pidfd_callback_linux_x64.S")


def require(ok, message):
    if not ok:
        raise ValueError("Ordinary subreaper construction: " + message)


def identity(raw):
    return {"bytes":len(raw), "sha256":shared.digest(raw)}


def save(path, value):
    Path(path).write_text(json.dumps(value,sort_keys=True,indent=2)+"\n")


def source_pin(path):
    return provenance.pin(path)


def production_inputs():
    """Declare sources and actual tools before the first native emission."""
    from hia.tools.toolchain import compose_source
    from hepta.hia_agent_assembly import render_assembly
    from hepta.object_symbols import inspect_object_symbols
    from hepta.elf_shared_abi import inspect_owned_shared_elf
    from hepta.hia_program import scalar_value_valid
    toolchain, _ = pinned_toolchain()
    names = set("hia/"+name for name in shared.BUILD_INPUTS)
    names |= {"hia/platform/worker_subreaper_consumer_v1/"+name for name in OWN}
    for module in (reader,installation):
        names |= {"hia/"+name for name in getattr(module,"BUILD_INPUTS",())}
    for entry in (HIA_ROOT/"src/worker_agent/proc_identity.hepta",
                  reader.HERE/"emitter.hepta",installation.HERE/"emitter.hepta",
                  shared_author.HERE/"emitter.hepta",HERE/"emitter.hepta"):
        _, composed = compose_source(entry)
        names |= {path.relative_to(ROOT).as_posix() for path,_ in composed}
    # Compiler source and loaded Python entrypoints are production tooling.
    # Capture every regular Python source in the exact pinned compiler tree so
    # lazy imports are declared before emission, rather than added afterwards.
    tools = {path for path in toolchain.rglob("*.py") if path.is_file()}
    tools |= {Path(sys.executable).resolve(strict=True),
              Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)}
    for name in ("as","readelf","objcopy","objdump","ld","nm"):
        located = shutil.which(name)
        require(located is not None,"missing actual production tool: "+name)
        tools.add(Path(located).resolve(strict=True))
    return names,tools


def emit(source, directory, cases):
    """Use actual selfhost F0 calls and retain all buffers, object and compiler."""
    directory.mkdir()
    rows = []
    with NativeModule(source,byte_exports=("f0",),backend="selfhost") as module:
        for name,request,capacity,expected in cases:
            args = [request, b"\xa5"*capacity, b"ordinary-sub-reaper-canary"]
            result = module.call("f0",args).require_returned()
            call = directory / name
            call.mkdir()
            for index,label in enumerate(("request","output","scratch")):
                (call/(label+".before.raw")).write_bytes(args[index])
                (call/(label+".after.raw")).write_bytes(result.arguments[index])
            row = {"name":name,"status":result.status,"process_exit_code":result.returncode,
                   "abi_status":result.abi_status,"value":result.value,"stderr":result.stderr}
            save(call/"receipt.json",row)
            if expected is None:
                require((result.abi_status,result.value,result.arguments) ==
                        (0,0xfffffffe,args), "actual atomic constructor refusal: "+name)
            else:
                want = [request,expected+b"\xa5"*(capacity-len(expected)),args[2]]
                require((result.abi_status,result.value,result.arguments) ==
                        (0,len(expected),want), "actual complete constructor bytes: "+name)
            rows.append(row)
        receipt,document = module.receipt,module.document
        require(not receipt["claims"]["fallback_used"] and
                not receipt["claims"].get("python_emitter_used",False),
                "fallback construction is forbidden")
        (directory/"emitter.so").write_bytes(module.library.read_bytes())
    save(directory/"emitter.receipt.json",receipt)
    save(directory/"emitter.core.json",document)
    compiler = Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    obj_receipt,obj_document = build_native(
        source,directory/"emitter.o",byte_exports=("f0",),kind="object",backend="selfhost",
        compiler=str(compiler),compiler_sha256=shared.COMPILER_SHA256)
    require(obj_document == document and
            obj_receipt["object_sha256"] == receipt["object_sha256"],
            "independent fresh object differs from executed emitter")
    save(directory/"emitter-object.receipt.json",obj_receipt)
    from hepta.hia_agent_assembly import render_assembly
    selected = dict(document)
    selected["module"] = "selfhost_elf"
    wire = render_assembly(selected).encode()
    (directory/"emitter.wire").write_bytes(wire)
    actual,producer = held_producer(directory,wire,compiler)
    require(actual == (directory/"emitter.o").read_bytes(),
            "held compiler did not reproduce actual object")
    save(directory/"calls.json",rows)
    return {"source":source.relative_to(ROOT).as_posix(),
            "receipt":receipt,"object_receipt":obj_receipt,
            "held_compiler":producer,"calls":rows,
            "shared":identity((directory/"emitter.so").read_bytes()),
            "object":identity(actual)}


def build(output):
    out = new_output(Path(output))
    pinned_toolchain()
    selected_libc = libc_profile.current()
    initial_names,tool_paths = production_inputs()
    initial = {name:source_pin(ROOT/name) for name in sorted(initial_names)}
    tools_before = provenance.capture(tool_paths)
    save(out/"source-before.json",initial)
    save(out/"tools-before.json",tools_before)
    require((HERE/"emitter.hepta").read_bytes() == authoring.generate(),
            "checked-in ordinary HIA source differs")
    # The existing proc reader has no libc-selection bypass. It runs normally.
    reader_paths,reader_proof = reader.build(out/"reader")
    frozen = reader_paths["proc-identity"].read_bytes()
    require(identity(frozen) == {"bytes":installation.READER_BYTES,
                                 "sha256":installation.READER_SHA256},
            "retained native proc reader differs")
    bridged = installation.bridge_reader(frozen)
    install_images = {}
    install_cases = []
    for profile,settings in installation.PROFILES.items():
        directory = out/("install-reference-"+profile)
        directory.mkdir()
        prefix = bytearray(installation.reference(directory,profile=profile))
        struct.pack_into("<Q",prefix,24,0x4000b0)
        struct.pack_into("<QQ",prefix,96,installation.PREFIX+len(frozen),
                         installation.PREFIX+len(frozen))
        expected = bytes(prefix)+bridged
        require(shared.digest(expected) == installation.IMAGE_SHA256_BY_PROFILE[profile][0],
                "unchanged complete install comparison image differs")
        request = struct.pack("<QQ",settings["mode"],len(frozen))+frozen
        install_cases.append((profile,request,len(expected)+17,expected))
    valid = install_cases[0][1]
    size = installation.PREFIX+len(frozen)
    for index,(request,capacity) in enumerate((
            (b"",size),(bytes(16),size),(valid[:-1],size),(valid+b"x",size),
            (valid,size-1),(struct.pack("<QQ",2,len(frozen))+frozen,size),
            (struct.pack("<QQ",0,len(frozen)-1)+frozen[:-1],size),
            (struct.pack("<QQ",0,2**64-1),size))):
        install_cases.append(("refusal-"+str(index),request,capacity,None))
    install_proof = emit(installation.HERE/"emitter.hepta",out/"install-emission",install_cases)
    for profile in installation.PROFILES:
        actual = (out/"install-emission"/profile/"output.after.raw").read_bytes()[:size]
        require(shared.digest(actual) == installation.IMAGE_SHA256_BY_PROFILE[profile][0],
                "actual install image changed")
        install_images[profile] = actual
        (out/(profile+"-prior-install.elf")).write_bytes(actual)
    shared_cases = []
    for profile,image in install_images.items():
        expected,_ = shared_author.reference(image,profile=profile)
        request = shared_author.REQUEST+image
        shared_cases.append((profile,request,shared.IMAGE_BYTES+17,expected))
    request = shared_cases[0][1]
    for name,raw,capacity in (
            ("empty",b"",shared.IMAGE_BYTES),("short",request[:-1],shared.IMAGE_BYTES),
            ("long",request+b"x",shared.IMAGE_BYTES),
            ("tag",b"wrongtag"+request[8:],shared.IMAGE_BYTES),
            ("capacity",request,shared.IMAGE_BYTES-1),
            ("invalid-before-capacity",b"wrongtag"+request[8:],0)):
        shared_cases.append((name,raw,capacity,None))
    shared_proof = emit(shared_author.HERE/"emitter.hepta",out/"shared-emission",shared_cases)
    shared_images = {}
    ordinary_cases = []
    derivations = {}
    for profile in installation.PROFILES:
        actual = (out/"shared-emission"/profile/"output.after.raw").read_bytes()[:shared.IMAGE_BYTES]
        shared.inspect_image(actual,profile=profile)
        shared_images[profile] = actual
        (out/(profile+"-prior-shared.elf")).write_bytes(actual)
        expected,patches = authoring.reference(actual,profile=profile)
        derivations[profile] = {
            "prior":identity(actual),"new":identity(expected),
            "patches":[{"at":p["at"],"old_hex":p["old"].hex(),"new_hex":p["new"].hex()} for p in patches],
            "changed_offsets":[i for i,(a,b) in enumerate(zip(actual,expected,strict=True)) if a != b],
            "once_page_exact":actual[shared.STATE:] == expected[shared.STATE:],
        }
        ordinary_cases.append((profile,authoring.REQUEST+actual,authoring.IMAGE_BYTES+17,expected))
    valid = ordinary_cases[0][1]
    negative = [
        ("empty",b"",authoring.IMAGE_BYTES),("short",valid[:-1],authoring.IMAGE_BYTES),
        ("long",valid+b"x",authoring.IMAGE_BYTES),
        ("tag",b"wrongtag"+valid[8:],authoring.IMAGE_BYTES),
        ("capacity",valid,authoring.IMAGE_BYTES-1),
        ("zero-capacity",valid,0),
    ]
    for index,patch in enumerate(authoring.geometry()):
        altered = bytearray(valid)
        altered[8+patch["at"]] ^= 1
        negative.append(("preimage-"+str(index),bytes(altered),authoring.IMAGE_BYTES))
    ordinary_cases += [(name,raw,capacity,None) for name,raw,capacity in negative]
    ordinary_proof = emit(HERE/"emitter.hepta",out/"ordinary-emission",ordinary_cases)
    images = {}
    for profile in installation.PROFILES:
        raw = (out/"ordinary-emission"/profile/"output.after.raw").read_bytes()[:authoring.IMAGE_BYTES]
        require(identity(raw) == derivations[profile]["new"],"actual ordinary image differs")
        path = out/(profile+"-ordinary-subreaper.elf")
        path.write_bytes(raw)
        path.chmod(0o500)
        images[profile] = {"path":str(path),**identity(raw)}
    names = set(initial)
    produced_inputs = {}
    for name,digest in reader_proof["source_inputs"].items():
        produced_inputs["hia/"+name] = digest
    for proof in (install_proof,shared_proof,ordinary_proof):
        for row in proof["receipt"]["chain_migration"]["inputs"]:
            name = "hia/"+row["path"]
            require(name not in produced_inputs or produced_inputs[name] == row["sha256"],
                    "producer input changed between stages")
            produced_inputs[name] = row["sha256"]
    require(set(produced_inputs) <= names,
            "actual emitter read an input not declared before emission")
    after = {name:source_pin(ROOT/name) for name in sorted(names)}
    require(all(after[name] == pin for name,pin in initial.items()),
            "initial source changed during construction")
    require(all(after[name]["sha256"] == digest for name,digest in produced_inputs.items()),
            "actual produced source binding changed")
    for name in names:
        target = out/"source"/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes())
        require(identity(target.read_bytes()) ==
                {k:after[name][k] for k in ("bytes","sha256")}, "source copy differs")
    libc_profile.require_current(selected_libc)
    tools_after = provenance.verify(tools_before)
    save(out/"tools-after.json",tools_after)
    save(out/"source-after.json",after)
    proof = {
        "schema":"trnm.worker-subreaper-consumer-construction.v1",
        "status":"PASS","source_root":str(ROOT),"output":str(out),
        "libc_profile":selected_libc,
        "old_libc_selector_unchanged":True,
        "old_full_shared_publisher_qualified_current_libc":False,
        "initial_sources":initial,"produced_source_hashes":produced_inputs,
        "tools_before":tools_before,"tools_after":tools_after,
        "physical_interval_excludes_atime":True,
        "source_after":after,"reader":reader_proof,
        "install_emission":install_proof,"shared_emission":shared_proof,
        "ordinary_emission":ordinary_proof,"derivations":derivations,
        "images":images,"selected_image":images[selected_libc["profile"]],
        "ordinary_runtime_qualified":False,
        "whole_worker_native":False,"production_activation":False,
    }
    save(out/"report.json",proof)
    return proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    proof = build(args.output)
    print(json.dumps({"status":proof["status"],"images":proof["images"],
                      "ordinary_runtime_qualified":False},sort_keys=True))
