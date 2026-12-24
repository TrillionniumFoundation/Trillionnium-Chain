"""Actual source-bound native bounded lexical request status archive."""
from pathlib import Path
import argparse, hashlib, json, os, subprocess, sys
ROOT=Path(__file__).resolve().parents[3]
COMPILER_SHA="87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
SOURCES=('hia/components.json', 'hia/platform/request_status_selected_v1/CONTRACT.md', 'hia/platform/request_status_selected_v1/build_static.py', 'hia/src/types/request_status.hepta', 'hia/tests/native_support.py', 'hia/tests/rust_request_status_reference.rs', 'hia/tests/test_request_status.py', 'hia/toolchain.lock.json', 'hia/tools/toolchain.py', 'rust-toolchain.toml', 'trillionnium/Cargo.lock', 'trillionnium/crates/trnm-types/Cargo.toml', 'trillionnium/crates/trnm-types/build.rs', 'trillionnium/crates/trnm-types/build_request_status.rs', 'trillionnium/crates/trnm-types/src/lib.rs', 'trillionnium/crates/trnm-types/src/request_status/mod.rs', 'trillionnium/crates/trnm-types/src/request_status/models.rs', 'trillionnium/crates/trnm-types/src/request_status/parsing.rs', 'trillionnium/crates/trnm-types/src/request_status/selected.rs', 'trillionnium/crates/trnm-types/src/request_status/transitions.rs')
NATIVE=ROOT/"trillionnium/crates/trnm-types/native"
PINS={'request_status.original.o': (44600, '96e85ead2520906f86fb40ae1069061a965ae8e6f6b16d9812dd58fc23bddbfc'), 'request_status_step.o': (44632, 'c349102f4607ea0cfefaa4f88e0e2c046e0e74b6b245ee4bfc26782905f4b8c2'), 'libtrnm_request_status_selfhost.a': (44884, 'a9467595c6111d74107de948dcd9e5fd7ef96b2ff12a37f1d231afb8514e4f22')}
def ident(p):
    b=p.read_bytes();return len(b),hashlib.sha256(b).hexdigest()
def run(*args):
    return subprocess.check_output([str(x) for x in args],timeout=60)
def build(out,compiler,install):
    out=Path(out).absolute()
    if out.exists() or out.is_relative_to(ROOT) or out.parent.resolve()!=out.parent:raise ValueError("fresh external output required")
    out.mkdir(mode=0o700)
    before={n:ident(ROOT/n) for n in SOURCES}
    subprocess.run(["bash","scripts/project-preflight.sh"],cwd=ROOT,check=True)
    sys.path.insert(0,str(ROOT))
    from hia.tools.toolchain import build_native
    raw=out/"request_status.original.o"
    build_native(ROOT/"hia/src/types/request_status.hepta",raw,byte_exports=("f0",),kind="object",backend="selfhost",compiler=compiler,compiler_sha256=COMPILER_SHA)
    obj=out/"request_status_step.o"
    if run("nm","--undefined-only",raw) or [x.split()[-1] for x in run("nm","-g",raw).decode().splitlines()]!=["f0"]:raise ValueError("original step symbol closure differs")
    run("objcopy","--redefine-sym","f0=trnm_request_status_step_hia_v1",raw,obj)
    if run("nm","--undefined-only",obj) or [x.split()[-1] for x in run("nm","-g",obj).decode().splitlines()]!=["trnm_request_status_step_hia_v1"]:raise ValueError("native symbol closure differs")
    archive=out/"libtrnm_request_status_selfhost.a"
    run("ar","crsD",archive,obj)
    if run("ar","t",archive).decode().splitlines()!=[obj.name] or run("ar","p",archive,obj.name)!=obj.read_bytes():raise ValueError("archive member differs")
    if {x:ident(out/x) for x in PINS}!=PINS or before!={n:ident(ROOT/n) for n in SOURCES}:raise ValueError("actual machine/source interval differs")
    data=archive.read_bytes();encoded=(data.hex()+"\n").encode()
    manifest=("trnm-request-status-selfhost-v1\ncompiler "+COMPILER_SHA+f"\narchive {len(data)} {ident(archive)[1]}\n"+"".join(f"source {nbytes} {sha} {rel}\n" for rel,(nbytes,sha) in before.items())).encode()
    if install:
        for name,payload in [("request_status_selfhost.hex",encoded),("request_status_selfhost.manifest",manifest)]:
            dest=NATIVE/name
            with dest.open("xb") as f:f.write(payload);f.flush();os.fsync(f.fileno())
            if dest.read_bytes()!=payload:raise ValueError("static publication readback differs")
    else:
        if (NATIVE/"request_status_selfhost.hex").read_bytes()!=encoded or (NATIVE/"request_status_selfhost.manifest").read_bytes()!=manifest:raise ValueError("retained archive/source map differs")
    result={"schema":"trnm.request-status-static-v1","status":"EMITTED_NOT_RUNTIME_QUALIFIED","sources":before,"artifacts":PINS,"production_activation":False}
    (out/"receipt.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",required=True);p.add_argument("--compiler",required=True);p.add_argument("--install",action="store_true");a=p.parse_args();build(a.output,a.compiler,a.install)
