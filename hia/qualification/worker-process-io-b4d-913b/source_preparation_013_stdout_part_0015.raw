"""Emit the separate selected source-bound ordinary M05 QoS static archive."""
from __future__ import annotations
import argparse, hashlib, json, os, subprocess, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
CRATE=ROOT/"trillionnium/crates/trnm-mempool"
COMPILER_SHA="87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
QUALIFIED_STEP_OBJECT_SHA="e170ee6eb70835cc0fe904c3abaa4f61d9e4c1cb174ed384f2ac431a89477502"
SOURCES = (
    "hia/components.json",
    "hia/platform/mempool_qos_consumer_v1/CONTRACT.md",
    "hia/platform/mempool_qos_consumer_v1/consumer_publish.py",
    "hia/src/mempool/lane_quota.hepta",
    "hia/tests/native_support.py",
    "hia/tests/rust_mempool_pop_reference.rs",
    "hia/tests/rust_mempool_quota_reference.rs",
    "hia/tests/rust_mempool_snapshot_reference.rs",
    "hia/tests/test_mempool_quota.py",
    "hia/toolchain.lock.json",
    "hia/tools/toolchain.py",
    "trillionnium/Cargo.lock",
    "trillionnium/crates/trnm-mempool/Cargo.toml",
    "trillionnium/crates/trnm-mempool/build.rs",
    "trillionnium/crates/trnm-mempool/src/lib.rs",
    "trillionnium/crates/trnm-mempool/src/qos_native.rs",
    "trillionnium/crates/trnm-mempool/src/qos_native_tests.rs",
    "trillionnium/crates/trnm-pon-node/Cargo.toml",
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
    receipt,provenance=build_native(ROOT/"hia/src/mempool/lane_quota.hepta",obj,byte_exports=("f0",),kind="object",
        backend="selfhost",compiler=a.compiler,compiler_sha256=COMPILER_SHA)
    if ident(obj)[1]!=QUALIFIED_STEP_OBJECT_SHA or names(obj)!=[("T","f0")]:
        raise ValueError("exact existing M05 object differs")
    step=a.out/"mempool_qos_step.o"
    run(["objcopy","--redefine-sym","f0=trnm_mempool_qos_step_hia_v1",str(obj),str(step)])
    if names(step)!=[("T","trnm_mempool_qos_step_hia_v1")]:raise ValueError("step symbol differs")
    archive=a.out/"libtrnm_mempool_qos_selfhost.a"
    run(["ar","rcsD",str(archive),str(step)])
    if run(["ar","t",str(archive)]).splitlines()!=["mempool_qos_step.o"]:raise ValueError("archive member differs")
    if before!={s:ident(ROOT/s) for s in SOURCES}:raise ValueError("source interval changed")
    size,sha=ident(archive)
    manifest="trnm-mempool-qos-selfhost-v1\ncompiler "+COMPILER_SHA+f"\narchive {size} {sha}\n"+"".join(f"source {before[s][0]} {before[s][1]} {s}\n" for s in SOURCES)
    native=CRATE/"native";native.mkdir(exist_ok=True)
    for dest,payload in [(native/"mempool_qos_selfhost.hex",archive.read_bytes().hex().encode()),(native/"mempool_qos_selfhost.manifest",manifest.encode())]:
        with dest.open("xb") as f:f.write(payload);f.flush();os.fsync(f.fileno())
        if dest.read_bytes()!=payload:raise ValueError("installation readback differs")
    (a.out/"receipt.json").write_text(json.dumps({"build_receipt":receipt,"provenance":provenance,"source_identities":before,"original_step":ident(obj),"step":ident(step),"archive":ident(archive),"status":"INSTALLED_NOT_EXECUTED","production_activation":False},indent=2)+"\n")
    print("INSTALLED_NOT_EXECUTED",sha)
if __name__=="__main__":main()
