"""Versioned trusted post-exec readiness carrier for exact reemitted HIA ingress ELFs."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import struct
import subprocess
from hia.platform.node_authenticated_ingress.build import build as original_build, identity, ROOT, NATIVE, ADAPTER

MODULE = "hia/platform/node_authenticated_ingress/"
SOURCES = (MODULE + "ready_entry_v1.S", MODULE + "ready_build_v1.py", ADAPTER,
           "trillionnium/crates/trnm-pon-node/src/native_process_owner_fence.rs",
           "trillionnium/crates/trnm-pon-node/src/ingress/hia_classical_auth_tests.rs")
NAMES = ("authenticated_request", "test_only_hang", "test_only_io")

def require(condition, message):
    if not condition:
        raise ValueError(message)

def carrier(original: bytes, entry: bytes) -> bytes:
    h = struct.unpack_from("<16sHHIQQQIHHHHHH", original)
    require(h[0][:7] == b"\x7fELF\x02\x01\x01" and h[1:4] == (2,62,1)
            and h[4:14] == (0x4000b0,64,0,0,64,56,2,0,0,0), "unexpected exact flat ELF header")
    load = struct.unpack_from("<IIQQQQQQ", original,64)
    stack = struct.unpack_from("<IIQQQQQQ", original,120)
    require(load == (1,5,0,0x400000,0x400000,len(original),len(original),4096)
            and stack == (0x6474e551,6,0,0,0,0,0,16), "unexpected original load/stack layout")
    require(0 < len(entry) <= 256, "entry carrier cap")
    result = bytearray(original + entry)
    struct.pack_into("<Q", result,24,0x400000+len(original))
    struct.pack_into("<QQ",result,96,len(result),len(result))
    reverse = bytearray(result[:len(original)])
    struct.pack_into("<Q",reverse,24,0x4000b0)
    struct.pack_into("<QQ",reverse,96,len(original),len(original))
    require(bytes(reverse)==original,"original exact full ELF reversal differs")
    return bytes(result)

def run(argv, out, label):
    r=subprocess.run([str(x) for x in argv],capture_output=True,timeout=60,check=False,env=dict(os.environ,LC_ALL="C"))
    (out/(label+".stdout.raw")).write_bytes(r.stdout)
    (out/(label+".stderr.raw")).write_bytes(r.stderr)
    require(r.returncode==0 and not r.stderr, label+" failed")
    return r.stdout

def build(out: Path, *, install: bool=False, verify_constants: bool=True):
    out=out.absolute();require(not out.exists() and not out.is_relative_to(ROOT),"fresh external output required")
    out.mkdir(mode=0o700)
    from hia.platform.build import INPUTS as PINNED_INPUTS
    before={name:identity((ROOT/name).read_bytes()) for name in set(SOURCES)|{"hia/"+x for x in PINNED_INPUTS}}
    original=original_build(out/"original")
    require(original["status"]=="PASS" and original["fixed_artifacts_byte_equal_to_actual_compilation"],
            "original exact native reemission required")
    for mapping in (original["source_inputs"], original["native"]["source_inputs"]):
        for name, observed in mapping.items():
            require(identity((ROOT/name).read_bytes()) == observed, "original actual source pin changed: "+name)
            require(name not in before or before[name] == observed, "conflicting source pin: "+name)
            before[name]=observed
    obj=out/"entry.o";entry=out/"entry.text"
    run(["as","--64","-o",obj,ROOT/(MODULE+"ready_entry_v1.S")],out,"assemble")
    relocs=run(["readelf","-rW",obj],out,"relocations")
    require(b"There are no relocations" in relocs,"undeclared entry relocation")
    run(["objcopy","-O","binary","-j",".text",obj,entry],out,"extract")
    body=entry.read_bytes()
    images={}
    for name in NAMES:
        old=(ROOT/(NATIVE+name+".elf")).read_bytes()
        raw=carrier(old,body)
        file=out/(name+"_ready_v1.elf");file.write_bytes(raw);file.chmod(0o500)
        require(file.read_bytes()==raw,"actual readback differs")
        images[name]={"original":identity(old),"ready":identity(raw)}
    if verify_constants:
        adapter=(ROOT/ADAPTER).read_text()
        request=images["authenticated_request"]["ready"]
        require(f'const READY_IMAGE_BYTES: usize = {request["bytes"]};' in adapter and
                f'const READY_IMAGE_SHA256: &str = "{request["sha256"]}";' in adapter,"embedded ready identity differs")
    for name in NAMES:
        file=out/(name+"_ready_v1.elf")
        # Test actual marker independently even for malformed request / intentional hang.
        proc=subprocess.Popen([str(file)],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        try:
            import select
            require(select.select([proc.stderr],[],[],2)[0],"no actual entry readiness")
            require(proc.stderr.read(1)==b"R","actual entry byte differs")
        finally:
            proc.kill();proc.wait()
    require(before=={name:identity((ROOT/name).read_bytes()) for name in before},"source interval changed")
    report={"schema":"trnm.node-authenticated-ingress-entry-ready-v1","status":"EMITTED_NOT_NODE_QUALIFIED",
            "source_inputs":before,"original_build_status":original["status"],
            "carrier":identity(body),"images":images,"entry_marker":identity(b"R"),
            "original_complete_elf_reconstructable":True,"production_activation":False}
    (out/"manifest.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    if install:
        require(verify_constants,"cannot install without exact ready identity verification")
        for name in NAMES:
            dest=ROOT/(NATIVE+name+"_ready_v1.elf")
            require(not dest.exists(),"ready publication destination exists")
            dest.write_bytes((out/(name+"_ready_v1.elf")).read_bytes())
        dest=ROOT/(NATIVE+"entry_ready_v1_manifest.json")
        require(not dest.exists(),"ready manifest publication exists")
        dest.write_bytes((out/"manifest.json").read_bytes())
    print(json.dumps(images,sort_keys=True))
    return report
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",required=True,type=Path)
    p.add_argument("--install",action="store_true");p.add_argument("--discover",action="store_true")
    a=p.parse_args();build(a.output,install=a.install,verify_constants=not a.discover)
