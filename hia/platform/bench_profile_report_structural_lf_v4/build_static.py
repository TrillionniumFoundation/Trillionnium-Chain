"""Reemit unchanged derived profile and isolated structural LF report objects."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
ROOT = Path(__file__).resolve().parents[3]
COMPILER_SHA = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
PINS = {
    "profile.original.o": (93576, "758eeb1666f824fa4e444b6a080bc11f3693541d2545e0e0f5699b712c3b5748"),
    "profile_profile_native.o": (93608, "1df29340e1f9b87687e4b3cdaf917e9888f082b6d22bc439c638ba2cae5ffe8d"),
    "report.original.o": (284160, "a5fec8d67d8cd7add94e5f874fb1f46716ef7fe4d1a10eaf678f6e6230d78ff5"),
    "profile_report_native.o": (284192, "b8b9281f21f179685d8f219f9cf729ede61bd9fbe0460b12ec0a9821126a8ff7"),
    "libtrnm_bench_profile_report_hia.a": (378186, "c63cc7cb9fd523fa22cbb070b1c6cce07ea1781361a164e943955ae621909639"),
}
def identity(data):
    return len(data), hashlib.sha256(data).hexdigest()
def check(path):
    if path.is_symlink() or identity(path.read_bytes()) != PINS[path.name]:
        raise ValueError("static artifact identity differs: " + path.name)
def command(*args):
    return subprocess.run(args,check=True,capture_output=True,timeout=30).stdout
def build(output, compiler):
    output=Path(output).absolute()
    if output.exists() or output.is_symlink() or ROOT in output.parents or output.parent.resolve()!=output.parent:
        raise ValueError("output must be new external directory")
    output.mkdir(mode=0o700)
    subprocess.run(["bash","scripts/project-preflight.sh"],cwd=ROOT,check=True)
    sys.path.insert(0,str(ROOT))
    from hia.tools.toolchain import build_native
    receipts={}; members=[]
    for module in ("profile","report"):
        original=output/f"{module}.original.o"
        source=ROOT/"hia/src/bench/profile.hepta" if module=="profile" else ROOT/"hia/src/experimental/bench_report_structural_lf_v1.hepta"
        receipt,_=build_native(source,original,byte_exports=("f0",),kind="object",backend="selfhost",compiler=compiler,compiler_sha256=COMPILER_SHA)
        check(original)
        renamed=output/f"profile_{module}_native.o"
        symbol=f"trnm_bench_profile_{module}_native_v1"
        command("objcopy","--redefine-sym",f"f0={symbol}",original,renamed);check(renamed)
        if command("nm","-g",renamed).decode().split()!=["0000000000000000","T",symbol] or command("nm","--undefined-only",renamed):
            raise ValueError("native object symbol closure differs")
        receipts[module]={k:receipt[k] for k in ("compiler_sha256","compiler_wire_sha256","object_sha256","chain_migration")}
        members.append(renamed)
    archive=output/"libtrnm_bench_profile_report_hia.a"
    command("ar","crsD",archive,*members);check(archive)
    if command("ar","t",archive).decode().splitlines()!=[p.name for p in members] or any(command("ar","p",archive,p.name)!=p.read_bytes() for p in members):
        raise ValueError("native archive member identity differs")
    expected=ROOT/"trillionnium/crates/trnm-bench/native/profile_report_structural_lf_v4_selfhost.hex"
    if expected.is_symlink() or expected.read_bytes()!=(archive.read_bytes().hex()+"\n").encode():
        raise ValueError("tracked static archive identity differs")
    public=dict(schema="trnm.bench.profile-report-structural-lf.static.v4", artifacts=PINS, receipts=receipts,status="emitted_not_executed",production_activation=False)
    (output/"receipt.json").write_text(json.dumps(public,sort_keys=True,indent=2)+"\n")
    print(json.dumps(public,sort_keys=True))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",required=True);p.add_argument("--compiler",required=True)
    a=p.parse_args();build(a.output,a.compiler)
