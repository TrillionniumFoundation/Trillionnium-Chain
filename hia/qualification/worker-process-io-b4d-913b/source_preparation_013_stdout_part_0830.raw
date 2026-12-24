#!/usr/bin/env python3
"""Actual pinned selfhost static reserve-growth publication. No runtime qualification."""
from pathlib import Path
import argparse, hashlib, json, subprocess, sys, os, stat
ROOT=Path(__file__).resolve().parents[3]
SOURCE="hia/platform/sqlite_reserve_growth_v1/step.hepta"
COMPILER_SHA="87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
ARCHIVE="trillionnium/crates/trnm-sqlite-io-boundary/native/reserve_growth_selfhost.hex"
MANIFEST="trillionnium/crates/trnm-sqlite-io-boundary/native/reserve_growth_selfhost.manifest"
PINS={"original.o":{"bytes":9120,"sha256":"86b29a0f92c9ffc911eb89804eaedfaf7b061c23d9a33ceca70b2acb50cac84d"},
      "reserve_growth.o":{"bytes":9152,"sha256":"2061bc3c3d82f9cd6da17c8ef257dabaca2e0331cca5281058aaee6f0a0dc171"},
      "libtrnm_sqlite_reserve_growth_selfhost.a":{"bytes":9400,"sha256":"5a590c281c0100b886245ecaca124d7ef35be67ebfd54013c5578f3c3c141503"}}
SOURCES=(
    'hia/components.json',
    'hia/platform/sqlite_reserve_growth_v1/CONTRACT.md',
    'hia/platform/sqlite_reserve_growth_v1/build_static.py',
    'hia/platform/sqlite_reserve_growth_v1/original_oracle.rs',
    'hia/platform/sqlite_reserve_growth_v1/qualify.py',
    'hia/platform/sqlite_reserve_growth_v1/step.hepta',
    'hia/toolchain.lock.json',
    'hia/tools/toolchain.py',
    'trillionnium/Cargo.lock',
    'trillionnium/crates/trnm-sqlite-io-boundary/Cargo.toml',
    'trillionnium/crates/trnm-sqlite-io-boundary/build.rs',
    'trillionnium/crates/trnm-sqlite-io-boundary/build_reserve_growth.rs',
    'trillionnium/crates/trnm-sqlite-io-boundary/src/ledger.rs',
    'trillionnium/crates/trnm-sqlite-io-boundary/src/ledger_selected.rs',
    'trillionnium/crates/trnm-sqlite-io-boundary/src/ledger_selected_tests.rs',
    'trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs',
    'trillionnium/crates/trnm-sqlite-io-boundary/src/vfs.rs',
)
def identity(data):return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
def source(rel):
 p=ROOT/rel
 if p.resolve()!=p or not p.is_file() or p.stat().st_nlink!=1:raise ValueError("nonregular source "+rel)
 return p.read_bytes()
def command(*args):return subprocess.run(args,check=True,capture_output=True,timeout=30).stdout
def build(output,compiler,install):
 output=Path(output).absolute()
 if output.exists() or output.parent.resolve()!=output.parent or ROOT in output.parents:raise ValueError("fresh external output required")
 output.mkdir(mode=0o700)
 if SOURCES!=tuple(sorted(set(SOURCES))) or ARCHIVE in SOURCES or MANIFEST in SOURCES:raise ValueError("source roster/cycle")
 before={n:identity(source(n)) for n in SOURCES}
 subprocess.run(["bash","scripts/project-preflight.sh"],cwd=ROOT,check=True)
 sys.path.insert(0,str(ROOT))
 from hia.tools.toolchain import build_native
 orig=output/"original.o"
 rec,_=build_native(ROOT/SOURCE,orig,byte_exports=("f0",),kind="object",backend="selfhost",compiler=compiler,compiler_sha256=COMPILER_SHA)
 name="trnm_sqlite_reserve_growth_hia_v1";renamed=output/"reserve_growth.o"
 command("objcopy","--redefine-sym","f0="+name,orig,renamed)
 if command("nm","-g",renamed).decode().split()!=["0000000000000000","T",name] or command("nm","--undefined-only",renamed):raise ValueError("machine symbol closure differs")
 archive=output/"libtrnm_sqlite_reserve_growth_selfhost.a";command("ar","crsD",archive,renamed)
 if command("ar","t",archive).decode().splitlines()!=[renamed.name] or command("ar","p",archive,renamed.name)!=renamed.read_bytes():raise ValueError("archive member identity differs")
 if {n:identity((output/n).read_bytes()) for n in PINS}!=PINS:raise ValueError("native actual archive/object pin differs")
 if {n:identity(source(n)) for n in SOURCES}!=before:raise ValueError("source interval changed")
 raw=archive.read_bytes();hexraw=(raw.hex()+"\n").encode();manifest=("trnm-sqlite-reserve-growth-selfhost-v1\ncompiler "+COMPILER_SHA+"\narchive "+str(len(raw))+" "+identity(raw)["sha256"]+"\n"+"".join(f"source {before[n]['bytes']} {before[n]['sha256']} {n}\n" for n in SOURCES)).encode()
 if install:
  for n,b in ((ARCHIVE,hexraw),(MANIFEST,manifest)):
   p=ROOT/n
   if p.is_symlink():raise ValueError("symlink output")
   tmp=p.with_name(p.name+".new");tmp.write_bytes(b);os.replace(tmp,p)
 else:
  if source(ARCHIVE)!=hexraw or source(MANIFEST)!=manifest:raise ValueError("tracked output differs")
 result={"schema":"trnm.sqlite-reserve-growth-static.v1","status":"INSTALLED_NOT_EXECUTED" if install else "EMITTED_NOT_EXECUTED","compiler_sha256":COMPILER_SHA,"source_count":len(before),"sources":before,"archive":identity(raw),"encoded":identity(hexraw),"manifest":identity(manifest),"artifacts":PINS,"production_activation":False,"whole_node_qualified":False}
 (output/"receipt.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
 print(json.dumps(result,sort_keys=True))
if __name__=="__main__":
 parser=argparse.ArgumentParser();parser.add_argument("--output",required=True);parser.add_argument("--compiler",required=True);parser.add_argument("--install",action="store_true")
 a=parser.parse_args();build(a.output,a.compiler,a.install)
