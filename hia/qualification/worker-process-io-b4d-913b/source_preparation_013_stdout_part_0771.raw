"""Emit the separate selected Linux x86-64 borrowed peer-address archive."""
from __future__ import annotations
import argparse, hashlib, json, os, subprocess, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
CRATE=ROOT/"trillionnium/crates/trnm-transport"
COMPILER_SHA="87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
QUALIFIED_STEP_OBJECT_SHA="291128789e2fe06c0c5ec4355cd9683f4dd58b6291959a5fe04cdbd0e76fd43f"
SOURCES = (
    "hia/components.json",
    "hia/platform/socket_peer_addr_v1/CONSUMER.md",
    "hia/platform/socket_peer_addr_v1/CONTRACT.md",
    "hia/platform/socket_peer_addr_v1/abi_check.c",
    "hia/platform/socket_peer_addr_v1/consumer_publish.py",
    "hia/platform/socket_peer_addr_v1/external_guards.rs",
    "hia/platform/socket_peer_addr_v1/ingress-caller-original.txt",
    "hia/platform/socket_peer_addr_v1/linux_x64.S",
    "hia/platform/socket_peer_addr_v1/original-binding.json",
    "hia/platform/socket_peer_addr_v1/replay.rs",
    "hia/platform/socket_peer_addr_v1/socket_peer_addr.rs",
    "hia/platform/socket_peer_addr_v1/stdlib-conversion-original.rs",
    "hia/platform/socket_peer_addr_v1/stdlib-cvt-original.rs",
    "hia/platform/socket_peer_addr_v1/stdlib-ipv4-original.rs",
    "hia/platform/socket_peer_addr_v1/stdlib-ipv6-original.rs",
    "hia/platform/socket_peer_addr_v1/stdlib-peer-original.rs",
    "hia/platform/socket_peer_addr_v1/stdlib-sockname-original.rs",
    "hia/platform/socket_peer_addr_v1/stdlib-v4-original.rs",
    "hia/platform/socket_peer_addr_v1/stdlib-v6-original.rs",
    "hia/platform/socket_peer_addr_v1/step.hepta",
    "hia/platform/socket_peer_addr_v1/verify_original.py",
    "hia/toolchain.lock.json",
    "hia/tools/toolchain.py",
    "trillionnium/Cargo.lock",
    "trillionnium/crates/trnm-pon-node/Cargo.toml",
    "trillionnium/crates/trnm-pon-node/src/ingress.rs",
    "trillionnium/crates/trnm-transport/Cargo.toml",
    "trillionnium/crates/trnm-transport/build.rs",
    "trillionnium/crates/trnm-transport/build_socket_peer_addr.rs",
    "trillionnium/crates/trnm-transport/src/lib.rs",
    "trillionnium/crates/trnm-transport/src/socket_peer_addr.rs",
)
def ident(path):
    data=path.read_bytes();return len(data),hashlib.sha256(data).hexdigest()
def run(argv):
    p=subprocess.run(argv,check=True,capture_output=True,text=True,timeout=60)
    return p.stdout
def names(path):
    return sorted(tuple(row.split()[-2:]) for row in run(["nm","-g",str(path)]).splitlines())
def main():
    p=argparse.ArgumentParser();p.add_argument("--compiler",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    if not a.out.is_absolute() or a.out.is_relative_to(ROOT) or not a.compiler.is_absolute():
        raise ValueError("fresh external output and explicit compiler required")
    if ident(a.compiler)[1]!=COMPILER_SHA:raise ValueError("compiler differs")
    a.out.mkdir()
    before={s:ident(ROOT/s) for s in SOURCES}
    sys.path.insert(0,str(ROOT))
    from hia.tools.toolchain import build_native
    obj=a.out/"step.o"
    receipt,provenance=build_native(HERE/"step.hepta",obj,byte_exports=("f0",),kind="object",
        backend="selfhost",compiler=a.compiler,compiler_sha256=COMPILER_SHA)
    if ident(obj)[1]!=QUALIFIED_STEP_OBJECT_SHA or names(obj)!=[("T","f0")]:
        raise ValueError("native step differs from directly qualified exact selfhost object")
    step=a.out/"socket_peer_addr_step.o"
    run(["objcopy","--redefine-sym","f0=trnm_socket_peer_addr_step_hia_v1",str(obj),str(step)])
    if names(step)!=[("T","trnm_socket_peer_addr_step_hia_v1")]:raise ValueError("step symbol differs")
    asm=a.out/"transport.S"
    source=(HERE/"linux_x64.S").read_text()
    asm.write_text(source.replace("pa_getpeername_raw","trnm_socket_peer_addr_getpeername_raw_v1"))
    transport=a.out/"socket_peer_addr_transport.o"
    run(["cc","-c",str(HERE/"abi_check.c"),"-o",str(a.out/"abi_check.o")])
    run(["cc","-c",str(asm),"-o",str(transport)])
    if names(transport)!=[("T","trnm_socket_peer_addr_getpeername_raw_v1")]:raise ValueError("transport symbol differs")
    archive=a.out/"libtrnm_socket_peer_addr_selfhost.a"
    run(["ar","rcsD",str(archive),str(step),str(transport)])
    if run(["ar","t",str(archive)]).splitlines()!=["socket_peer_addr_step.o","socket_peer_addr_transport.o"]:
        raise ValueError("archive members differ")
    if before!={s:ident(ROOT/s) for s in SOURCES}:raise ValueError("source interval changed")
    length,sha=ident(archive)
    manifest="trnm-socket-peer-addr-selfhost-v1\ncompiler "+COMPILER_SHA+f"\narchive {length} {sha}\n"+ "".join(f"source {before[s][0]} {before[s][1]} {s}\n" for s in SOURCES)
    native=CRATE/"native";native.mkdir(exist_ok=True)
    for dest,payload in [(native/"socket_peer_addr_selfhost.hex",archive.read_bytes().hex().encode()),(native/"socket_peer_addr_selfhost.manifest",manifest.encode())]:
        with dest.open("xb") as f:f.write(payload);f.flush();os.fsync(f.fileno())
        if dest.read_bytes()!=payload:raise ValueError("installation readback differs")
    (a.out/"receipt.json").write_text(json.dumps({"build_receipt":receipt,"provenance":provenance,
      "source_identities":before,"qualified_original_step":ident(obj),"step":ident(step),"transport":ident(transport),
      "archive":ident(archive),"status":"INSTALLED_NOT_EXECUTED","production_activation":False},indent=2)+"\n")
    print("INSTALLED_NOT_EXECUTED",sha)
if __name__=="__main__":main()
