"""Build the two import-free stock kernels into an exact private ELF."""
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
SIZE = 123582
PREFIX = 4272
IMAGE = "04a8a396d7ea9ad1a2eaea7a335753a52cc26bc2a83e322d89a31fbbf51de42a"
ASSEMBLY = "7798d89ac8be176004ed3fb0f133b4b54ba3047e2de9b90345f58b13a95f69f3"
CARRIER = "dbf0d92bf938f5779d10fa6e54bb654e79eb3a46db3188e17f662c9b9a52d228"
STOCK = (
    ("src/release_bundle/raw_artifact_sha256.hepta", 74732,
     "ae23506c860b6b738a99561ab90e708d03346e6facb705ebd5d09283b50532c0",
     "5a9c7b95a85e8ad1e57c4f63a3adb9cb6d2ce486c076ec18c6606f97f0478b5b",
     "37c1c851572b01cdce7e26bb75c7aa74973bbf0d480ca6cfaffcd85b12496eb0",
     "ba426daec274c57f44908f19f6b131ea239316571b1b8aba3b6fcb03b835224e"),
    ("src/data_availability/cell_sealed_content_sha512_stream.hepta", 44578,
     "66a05325111e06b2d53b4a7e89dbaa5a24c9a395fd8a8ce70b4b42136f5cee7e",
     "824e0604b31c9ea372f71a8cabbed251ed3c803111fae08a6302bf481ec75072",
     "101d5a3abfa9ab17e01f2f648dda06a72568d41fca9b0b9ab1c289fc620d8fd5",
     "89fd2912bdc72a8120de04a331b9c4f5a3a591448f23d651f49e8968977eb7e0"),
)
SYSCALLS = {0x2b,0x190,0x269,0x286,0x32d,0x35a,0x3b7,0x3dc,0x3f6,0x431,0x48e}
STOCK_CALLS = {0xd2:0x1000,0x10a:0x133ec,0x1f0:0x133ec,0x231:0x1000,
               0x2c4:0x1000,0x2fc:0x133ec}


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
    if (len(data),digest(data),sites,calls) != (1170,CARRIER,SYSCALLS,STOCK_CALLS):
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
    emitter = HIA_ROOT / "src/data_availability/cell_sealed_verifier_stream_elf.hepta"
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
            leaf = directory / f"verifier-{backend}.elf"
            leaf.write_bytes(blob)
            leaf.chmod(0o500)
            out[backend] = leaf
    if any(p.read_bytes()!=raw for p,raw in closure.items()):
        raise ValueError("held verifier source closure changed during build")
    return out
