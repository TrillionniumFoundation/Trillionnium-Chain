"""Build the import-free stock cursor kernel into an exact private ELF."""
from hashlib import sha256
from pathlib import Path
import os
import struct
import subprocess

from hia.platform.bench.main_build import exact_native_text
from hia.platform.build import inspect_executable
from hia.platform.integer_model_handoff.build import disassemble
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, build_native, checked_source

PLATFORM = Path(__file__).resolve().parent
COMPILER = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
SIZE = 9996
PREFIX = 4272
IMAGE = "2f68794eafc497edd2316d2a2c3f338e240ac1e821651c911e5f634580f0f479"
ASSEMBLY = "67e5a6a5a9e0a471e6bb16b30904ef67c712bdedd4c6697d091404eb5923ba98"
CARRIER = "4c13f6b23a5cb69d139fd65fd4fc533d6f6116d63f2fbce70892c6b139dbdfdf"
STOCK = (
    ("src/data_availability/cell_sealed_member_cursor.hepta", 5724,
     "78812a8e8659428029b86a37471f6a7aad33c5c89ffca6fc059cffcb934b3bfd",
     "71edd2a0f7ecf403afc278e30e74dfa4185efc44ad84cc2596699aa34e0ad40e",
     "6ea2366bf3079c676fc2659307c5c68227902b8e6532a46e1d0e53a8eccd7030",
     "0d25f36432ea21a2110b7fde06f73f43b28246e1e2f554541eeb7a57bcbf0c17"),
)
SYSCALLS = {0x2b,0x19e,0x275,0x2fb,0x328,0x385,0x3a2,0x3b6,0x3e8,0x41b}
STOCK_CALLS = {0x2d7:0x1000}



def digest(raw):
    return sha256(raw).hexdigest()


def exact_binary(argv):
    result = subprocess.run(argv, check=True, capture_output=True, timeout=15)
    if result.stderr or result.stdout:
        raise ValueError(f"unexpected static carrier reconstruction output: {argv}")


def reference(directory):
    original = PLATFORM / "fixture_linux_x64.S"
    if digest(original.read_bytes()) != ASSEMBLY:
        raise ValueError("changed reviewed exact carrier listing")
    obj = directory / "carrier.o"
    raw = directory / "carrier.text"
    exact_binary(["as","--64",original,"-o",obj])
    relocations = subprocess.run(["readelf","-r",obj],check=True,capture_output=True,timeout=10)
    if relocations.stderr or b"There are no relocations in this file." not in relocations.stdout:
        raise ValueError("fixed carrier has unresolved relocation")
    exact_binary(["objcopy","-O","binary","--only-section=.text",obj,raw])
    data = raw.read_bytes()
    rows = disassemble(raw)
    calls = {i:int(dst,16) for i,op,dst in rows if op == "call" and int(dst,16) >= 4096}
    sites = {i for i,op,_ in rows if op == "syscall"}
    if (len(data),digest(data),sites,calls) != (1055,CARRIER,SYSCALLS,STOCK_CALLS):
        raise ValueError("fixed carrier bytes, syscall or stock call roster changed")
    if any(op in ("sysenter","int","int3") for _,op,_ in rows):
        raise ValueError("unexpected carrier control transfer")
    ident = b"\x7fELF\x02\x01\x01"+bytes(9)
    header = struct.pack("<16sHHIQQQIHHHHHH",ident,2,62,1,0x4000b0,64,0,0,64,56,2,0,0,0)
    load = struct.pack("<IIQQQQQQ",1,5,0,0x400000,0x400000,SIZE,SIZE,4096)
    stack = struct.pack("<IIQQQQQQ",0x6474e551,6,0,0,0,0,0,16)
    return (header+load+stack+data).ljust(PREFIX,b"\0")


def build(directory):
    directory.mkdir()
    compiler = os.environ["HIA_NATIVE_COMPILER"]
    if os.environ["HIA_NATIVE_COMPILER_SHA256"] != COMPILER:
        raise ValueError("expected pinned stock Selfhost compiler")
    emitter = HIA_ROOT / "src/data_availability/cell_sealed_reader_session_elf.hepta"
    closure = {p:raw for leaf in (emitter, *(HIA_ROOT / s[0] for s in STOCK))
               for p,raw in checked_source(leaf)[-1]}
    listing = PLATFORM / "fixture_linux_x64.S"
    closure[listing] = listing.read_bytes()
    ref = reference(directory)
    kernels = []
    for i,(source,n,obj_sha,text_sha,wire_sha,composed_sha) in enumerate(STOCK):
        obj = directory / f"kernel-{i}.o"
        receipt,_ = build_native(HIA_ROOT/source,obj,kind="object",backend="selfhost",
            byte_exports=("f0",),compiler=compiler,compiler_sha256=COMPILER)
        raw = obj.read_bytes()
        text = exact_native_text(raw)
        if (len(text),digest(raw),digest(text),receipt["compiler_wire_sha256"],
            receipt["chain_migration"]["composed_source_sha256"]) != (
                n,obj_sha,text_sha,wire_sha,composed_sha) or receipt["claims"]["fallback_used"]:
            raise ValueError("stock frozen streaming kernel changed")
        path = directory / f"kernel-{i}.text"
        path.write_bytes(text)
        if any(op in ("syscall","sysenter","int","int3") for _,op,_ in disassemble(path)):
            raise ValueError("stock streaming kernels must be syscall-free")
        kernels.append(text)
    text = b"".join(kernels)
    out = {}
    for backend in ("direct","selfhost"):
        with NativeModule(emitter,byte_exports=("f0",),backend=backend) as native:
            for bad, cap in ((text[:-1],SIZE),(text+b"x",SIZE),(text,SIZE-1)):
                args = (bad,b"q"*cap,b"scratch")
                result = native.call("f0",args).require_returned()
                if (result.abi_status,result.value,tuple(result.arguments)) != (0,4294967294,args):
                    raise ValueError("unexpected native packer refusal")
            old = (text,b"q"*(SIZE+1),b"scratch")
            result = native.call("f0",old).require_returned()
            blob = result.arguments[1][:SIZE]
            if ((result.abi_status,result.value,tuple(result.arguments)) !=
                (0,SIZE,(text,ref+text+b"q",b"scratch")) or digest(blob) != IMAGE
                or inspect_executable(blob)["load_flags"] != "RX"):
                raise ValueError("wrong exact HIA static carrier")
            leaf = directory / f"reader-{backend}.elf"
            leaf.write_bytes(blob)
            leaf.chmod(0o500)
            out[backend] = leaf
    if any(p.read_bytes()!=raw for p,raw in closure.items()):
        raise ValueError("held reader source closure changed during build")
    return out
