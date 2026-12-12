"""Build the static native initial-root/held-file/V0 release owner."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
from hia.platform.build import inspect_executable, new_output
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain

HERE = Path(__file__).resolve().parent
PREFIX = 4096
CALLS = {"controller":392,"artifact":622,"descriptor":632,"unsigned":642,
         "identity":652,"locator":662,"message":672,"quorum":682,"state":612}
PREFIX_SHA256 = "cc0a05dbac3746f723b45c7d7ce61329aca0dc353eed8b63fa74112ef7da5b38"
UNITS = ("controller","artifact","descriptor","unsigned","identity","locator","message","quorum","state")
SOURCES = {"controller":HERE / "controller.hepta"}
SOURCES.update({name:HIA_ROOT / "src/release_bundle" / (stem+".hepta") for name,stem in (
    ("artifact","artifact_header"),("descriptor","file_descriptor"),("unsigned","unsigned_candidate"),
    ("identity","pq_role_identity"),("locator","pq_signature_set"),("message","pq_signing_message"),
    ("quorum","pq_bundle_callback_quorum"),("state","pq_bundle_checkpoint"))})
BUILD_INPUTS = ("platform/release_held_owner/build.py","platform/build.py","tests/native_support.py",
    "tools/toolchain.py","toolchain.lock.json","qualification/compiler-binding.json",
    "platform/release_held_owner/client.py","platform/release_held_owner/transport.py",
    "tests/release_held_callback.py","tests/rust_release_pq_callback_reference.rs",
    "tests/qualify_release_pq_callback.py","tests/test_release_pq_signing.py")
TOOLS = {name:Path("/usr/bin",name).resolve(strict=True) for name in ("readelf","objcopy","objdump")}


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def tool(name,*args):
    return subprocess.run([str(TOOLS[name]),*map(str,args)],capture_output=True,check=True,
                          env={"PATH":"/usr/bin:/bin","LC_ALL":"C"},timeout=30).stdout


def build(output):
    before={}
    for relative in BUILD_INPUTS:
        path=HIA_ROOT / relative
        if path.is_symlink() or not path.is_file(): raise ValueError("Missing or linked direct build input")
        before[path]=sha256(path.read_bytes())
    pinned_toolchain()
    from hepta.object_symbols import inspect_object_symbols
    output=new_output(Path(output))
    binding=json.loads((HIA_ROOT / "qualification/compiler-binding.json").read_bytes())
    compiler_sha=os.environ["HIA_NATIVE_COMPILER_SHA256"]
    if compiler_sha != binding["compiler_sha256"]: raise ValueError("Use qualified pinned compiler")
    tools_before={name:sha256(path.read_bytes()) for name,path in TOOLS.items()}
    receipts,raw={},{}

    def retain(receipt):
        for row in receipt["chain_migration"]["inputs"]:
            path=HIA_ROOT / row["path"]
            if path in before and before[path]!=row["sha256"]: raise ValueError("Shared build source changed")
            before[path]=row["sha256"]

    for name in UNITS:
        obj=output / (name+".o")
        receipt,_=build_native(SOURCES[name],obj,backend="selfhost",kind="object",byte_exports=("f0",),
            compiler=os.environ["HIA_NATIVE_COMPILER"],compiler_sha256=compiler_sha)
        surface=inspect_object_symbols(obj.read_bytes(),"ELF64",62)
        symbols=[line.split() for line in tool("readelf","-Ws",obj).decode().splitlines() if line.split()[-1:]==["f0"]]
        if (surface["defined"]!={"f0"} or surface["undefined"] or len(symbols)!=1
                or int(symbols[0][1],16)!=0 or symbols[0][3]!="FUNC"
                or b"There are no relocations" not in tool("readelf","-rW",obj)
                or receipt["claims"]["fallback_used"] or receipt["artifact_sha256"]!=sha256(obj.read_bytes())):
            raise ValueError("Native phase is not closed real machine code")
        target=output / (name+".raw")
        tool("objcopy","--only-section=.text","-O","binary",obj,target)
        raw[name]=target.read_bytes()
        if not raw[name]: raise ValueError("Missing machine code")
        receipts[name]=receipt;retain(receipt)
    payload=struct.pack("<9Q",*(len(raw[name]) for name in UNITS))+b"".join(raw[name] for name in UNITS)
    size=PREFIX+sum(map(len,raw.values()))
    with NativeModule(HERE / "emitter.hepta",backend="selfhost",byte_exports=("f0",)) as emitter:
        result=emitter.call("f0",[payload,b"\xa5"*(size+13),b"untouched"]).require_returned()
        if (result.value!=size or result.arguments[0]!=payload or result.arguments[1][size:]!=b"\xa5"*13
                or result.arguments[2]!=b"untouched"):
            raise ValueError("Emitter altered its complete envelope")
        for data,room in ((payload[:-1],size),(payload+b"x",size),(payload,size-1),(bytes(72),size),(b"",size)):
            args=[data,b"\xa5"*room,b"untouched"]
            rejected=emitter.call("f0",args).require_returned()
            if rejected.value!=0xfffffffe or rejected.arguments!=args:
                raise ValueError("Emitter refusal is not atomic")
        receipts["emitter"]=emitter.receipt
    retain(receipts["emitter"])
    image=result.arguments[1][:size];elf=inspect_executable(image)
    cursor=PREFIX
    native_units={}
    for name in UNITS:
        if image[cursor:cursor+len(raw[name])]!=raw[name]: raise ValueError("Emitted phase bytes changed")
        at=CALLS[name]
        if image[at]!=0xe8 or at+5+struct.unpack_from("<i",image,at+1)[0]!=cursor:
            raise ValueError("Dispatch target changed")
        native_units[name]={"offset":cursor,"bytes":len(raw[name]),"sha256":sha256(raw[name]),
                            "object_sha256":receipts[name]["artifact_sha256"]}
        cursor+=len(raw[name])
    normalized=bytearray(image[:PREFIX]);normalized[96:112]=bytes(16)
    for at in CALLS.values(): normalized[at+1:at+5]=bytes(4)
    if sha256(normalized)!=PREFIX_SHA256: raise ValueError("Unreviewed syscall carrier")
    adapter=output / "adapter.raw";adapter.write_bytes(image[176:PREFIX])
    disassembly=tool("objdump","-D","-w","--disassemble-zeroes","-b","binary","-m","i386:x86-64",
        "--stop-address=831",adapter)
    (output / "adapter.disassembly.txt").write_bytes(disassembly)
    if len(re.findall(rb"\bcall\b",disassembly))!=9: raise ValueError("Carrier call count differs")
    if any(p.is_symlink() or sha256(p.read_bytes())!=digest for p,digest in before.items()):
        raise ValueError("Complete source closure changed during construction")
    if any(sha256(TOOLS[name].read_bytes())!=digest for name,digest in tools_before.items()):
        raise ValueError("Build tool changed")
    binary=output / "release-held-owner.elf";binary.write_bytes(image);binary.chmod(0o500)
    proof={"schema":"trnm.release-held-owner.native-build.v1","status":"BUILT",
        "artifact_sha256":sha256(image),"artifact_bytes":size,"elf":elf,"receipts":receipts,
        "source_inputs":{str(p.relative_to(HIA_ROOT)):digest for p,digest in before.items()},
        "build_tools_sha256":tools_before,"normalized_adapter_sha256":PREFIX_SHA256,
        "call_targets":CALLS,"native_units":native_units,"private_mapping_bytes":2363392,"raw_input_maximum":1048576,
        "emitter_atomic_refusals":5,"runtime_host_language":False,"caller_checked_result_accepted":False,
        "scope":"one fresh initial-root, actual held File, original V0 callback, private state update",
        "v0_signatures_bind_cch1":False,"production_authority":False,"production_activation":False}
    (output / "build.json").write_text(json.dumps(proof,sort_keys=True,indent=2)+"\n")
    return binary,proof


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args();binary,proof=build(args.output)
    print(json.dumps({"binary":str(binary),"sha256":proof["artifact_sha256"]},sort_keys=True))
