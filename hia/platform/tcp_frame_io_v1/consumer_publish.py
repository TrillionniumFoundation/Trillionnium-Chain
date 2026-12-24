"""Build and bind the separately selected TCP consumer archive, Linux x86-64 only."""
from __future__ import annotations
import argparse, hashlib, json, os, pathlib, re, subprocess, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
CRATE=ROOT/"trillionnium/crates/trnm-transport"
COMPILER_SHA="87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
SOURCES=[
    "hia/components.json",
    "hia/platform/tcp_frame_io_v1/CONTRACT.md",
    "hia/platform/tcp_frame_io_v1/PUBLIC_CLIENT_WRITE.md",
    "hia/platform/tcp_frame_io_v1/consumer_publish.py",
    "hia/platform/tcp_frame_io_v1/frame_io.rs",
    "hia/platform/tcp_frame_io_v1/ingress-original-exact.rs",
    "hia/platform/tcp_frame_io_v1/ingress-slow-original-exact.rs",
    "hia/platform/tcp_frame_io_v1/linux_x64.S",
    "hia/platform/tcp_frame_io_v1/public-client-write-actual.rs",
    "hia/platform/tcp_frame_io_v1/public_v2-client-write-original.rs",
    "hia/platform/tcp_frame_io_v1/public_v3-client-write-original.rs",
    "hia/platform/tcp_frame_io_v1/qualify.py",
    "hia/platform/tcp_frame_io_v1/qualify_public_client_write.py",
    "hia/platform/tcp_frame_io_v1/step.hepta",
    "hia/toolchain.lock.json",
    "hia/tools/toolchain.py",
    "trillionnium/Cargo.lock",
    "trillionnium/crates/trnm-pon-node/Cargo.toml",
    "trillionnium/crates/trnm-pon-node/src/ingress.rs",
    "trillionnium/crates/trnm-pon-node/src/ingress/public_v2.rs",
    "trillionnium/crates/trnm-pon-node/src/ingress/public_v3.rs",
    "trillionnium/crates/trnm-transport/Cargo.toml",
    "trillionnium/crates/trnm-transport/build.rs",
    "trillionnium/crates/trnm-transport/src/lib.rs",
    "trillionnium/crates/trnm-transport/src/tcp_frame.rs",
]
def ident(path):
    data=path.read_bytes()
    return len(data),hashlib.sha256(data).hexdigest()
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
    if names(obj)!=[("T","f0")]:raise ValueError("unexpected native symbols")
    step=a.out/"tcp_frame_step.o"
    run(["objcopy","--redefine-sym","f0=trnm_tcp_frame_step_hia_v1",str(obj),str(step)])
    if names(step)!=[("T","trnm_tcp_frame_step_hia_v1")]:raise ValueError("renamed native symbol differs")
    asm=a.out/"transport.S"
    asm.write_text((HERE/"linux_x64.S").read_text().replace("tf_timeout_raw","trnm_tcp_frame_timeout_raw_v1").replace("tf_recv_raw","trnm_tcp_frame_recv_raw_v1").replace("tf_send_raw","trnm_tcp_frame_send_raw_v1"))
    transport=a.out/"tcp_frame_transport.o"
    run(["cc","-c",str(asm),"-o",str(transport)])
    if names(transport)!=sorted([("T","trnm_tcp_frame_timeout_raw_v1"),("T","trnm_tcp_frame_recv_raw_v1"),("T","trnm_tcp_frame_send_raw_v1")]):raise ValueError("transport globals differ")
    archive=a.out/"libtrnm_tcp_frame_selfhost.a"
    run(["ar","rcsD",str(archive),str(step),str(transport)])
    if run(["ar","t",str(archive)]).splitlines()!=["tcp_frame_step.o","tcp_frame_transport.o"]:raise ValueError("archive members differ")
    if before!={s:ident(ROOT/s) for s in SOURCES}:raise ValueError("source changed during native emission")
    length,sha=ident(archive)
    manifest="trnm-tcp-frame-selfhost-v1\ncompiler "+COMPILER_SHA+f"\narchive {length} {sha}\n"+ "".join(f"source {before[s][0]} {before[s][1]} {s}\n" for s in SOURCES)
    native=CRATE/"native";native.mkdir(exist_ok=True)
    for dest,payload in [(native/"tcp_frame_selfhost.hex",archive.read_bytes().hex().encode()),(native/"tcp_frame_selfhost.manifest",manifest.encode())]:
        with dest.open("xb") as f:f.write(payload);f.flush();os.fsync(f.fileno())
        if dest.read_bytes()!=payload:raise ValueError("installation readback differs")
    (a.out/"receipt.json").write_text(json.dumps({"build_receipt":receipt,"provenance":provenance,"source_identites":before,"archive":ident(archive),"status":"INSTALLED_NOT_EXECUTED","production_activation":False},indent=2)+"\n")
    print("INSTALLED_NOT_EXECUTED",sha)
if __name__=="__main__":main()
