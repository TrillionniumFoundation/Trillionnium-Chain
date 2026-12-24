"""Actual source-bound native scalar market reputation archive."""
from pathlib import Path
import argparse, hashlib, json, os, subprocess, sys
ROOT=Path(__file__).resolve().parents[3]
COMPILER_SHA="87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
SOURCES=('hia/components.json', 'hia/platform/market_reputation_selected_v1/CONTRACT.md', 'hia/platform/market_reputation_selected_v1/build_static.py', 'hia/src/types/market_reputation.hepta', 'hia/tests/test_market_reputation.py', 'hia/toolchain.lock.json', 'hia/tools/toolchain.py', 'trillionnium/Cargo.lock', 'trillionnium/crates/trnm-types/Cargo.toml', 'trillionnium/crates/trnm-types/build.rs', 'trillionnium/crates/trnm-types/src/lib.rs', 'trillionnium/crates/trnm-types/src/market_reputation.rs', 'trillionnium/crates/trnm-types/src/market_reputation_selected.rs')
NATIVE=ROOT/"trillionnium/crates/trnm-types/native"
PINS={"market_reputation.original.o":(2120,"f4115442b40f7996defb7c63645a551267c5fe810edc11fd68c31539bafe91ff"),"market_reputation.o":(2080,"da4c4b8ad4f07492161d648a60518d63954326d8f22d3404001ce94937d0d29c"),"libtrnm_market_reputation_selfhost.a":(2374,"8edf74ed0cc76a6cc455dfe598eb7b3010140c33e1ef5b8aa007829ff4b71718")}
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
    raw=out/"market_reputation.original.o"
    build_native(ROOT/"hia/src/types/market_reputation.hepta",raw,kind="object",backend="selfhost",compiler=compiler,compiler_sha256=COMPILER_SHA)
    obj=out/"market_reputation.o"
    run("objcopy","--redefine-sym","reputation_score_bps=trnm_market_reputation_score_hia_v1","--redefine-sym","reputation_tier=trnm_market_reputation_tier_hia_v1",raw,obj)
    if run("nm","--undefined-only",obj) or [x.split()[-1] for x in run("nm","-g",obj).decode().splitlines()]!=["trnm_market_reputation_score_hia_v1","trnm_market_reputation_tier_hia_v1"]:raise ValueError("native symbol closure differs")
    archive=out/"libtrnm_market_reputation_selfhost.a"
    run("ar","crsD",archive,obj)
    if run("ar","t",archive).decode().splitlines()!=[obj.name] or run("ar","p",archive,obj.name)!=obj.read_bytes():raise ValueError("archive member differs")
    if {x:ident(out/x) for x in PINS}!=PINS or before!={n:ident(ROOT/n) for n in SOURCES}:raise ValueError("actual machine/source interval differs")
    data=archive.read_bytes();encoded=(data.hex()+"\n").encode()
    manifest=("trnm-market-reputation-selfhost-v1\ncompiler "+COMPILER_SHA+f"\narchive {len(data)} {ident(archive)[1]}\n"+"".join(f"source {nbytes} {sha} {rel}\n" for rel,(nbytes,sha) in before.items())).encode()
    if install:
        for name,payload in [("market_reputation_selfhost.hex",encoded),("market_reputation_selfhost.manifest",manifest)]:
            dest=NATIVE/name
            with dest.open("xb") as f:f.write(payload);f.flush();os.fsync(f.fileno())
            if dest.read_bytes()!=payload:raise ValueError("static publication readback differs")
    else:
        if (NATIVE/"market_reputation_selfhost.hex").read_bytes()!=encoded or (NATIVE/"market_reputation_selfhost.manifest").read_bytes()!=manifest:raise ValueError("retained archive/source map differs")
    result={"schema":"trnm.market-reputation-static-v1","status":"EMITTED_NOT_RUNTIME_QUALIFIED","sources":before,"artifacts":PINS,"production_activation":False}
    (out/"receipt.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",required=True);p.add_argument("--compiler",required=True);p.add_argument("--install",action="store_true");a=p.parse_args();build(a.output,a.compiler,a.install)
