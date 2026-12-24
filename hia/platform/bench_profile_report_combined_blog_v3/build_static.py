"""Reemit isolated combined BLOG profile and unchanged stateless report objects."""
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
    "profile.original.o": (104280, "88a32e35c80514348f811c0838b7013b777bb8f130b231a66e73a7105ee43383"),
    "profile_profile_native.o": (104312, "6bd1c9cd8979c52e442d38af0c4e5979b07ea1f9e24147811c2bd9e189e0d0d5"),
    "report.original.o": (283128, "cc22b2ae0f374fc8e9cd16c9bd7aa75e5ddf3fdc13217eebcf007a3c608f8c7f"),
    "profile_report_native.o": (283160, "557cc76fd4d06fded8eb747bd4d42d86a209d696edaa05c75ebab0cc6d2e561d"),
    "libtrnm_bench_profile_report_hia.a": (387858, "d0494658d91ca4027494f5ea5442d41f4728d93eee22af37de13b5f6e8d13daf"),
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
        source=ROOT/"hia/src/experimental/bench_profile_ln3_combined_blog_v1.hepta" if module=="profile" else ROOT/"hia/src/bench/report.hepta"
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
    expected=ROOT/"trillionnium/crates/trnm-bench/native/profile_report_combined_blog_v3_selfhost.hex"
    if expected.is_symlink() or expected.read_bytes()!=(archive.read_bytes().hex()+"\n").encode():
        raise ValueError("tracked static archive identity differs")
    public=dict(schema="trnm.bench.profile-report-combined-blog.static.v3", artifacts=PINS, receipts=receipts,status="emitted_not_executed",production_activation=False)
    (output/"receipt.json").write_text(json.dumps(public,sort_keys=True,indent=2)+"\n")
    print(json.dumps(public,sort_keys=True))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",required=True);p.add_argument("--compiler",required=True)
    a=p.parse_args();build(a.output,a.compiler)
