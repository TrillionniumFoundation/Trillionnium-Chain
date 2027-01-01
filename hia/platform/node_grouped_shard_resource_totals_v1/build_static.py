#!/usr/bin/env python3
"""Actual pinned selfhost static grouped-shard-resource-totals publication. No runtime qualification."""
from pathlib import Path
import argparse, hashlib, json, subprocess, sys, os, stat
if not __debug__ or os.environ.get("PYTHONOPTIMIZE"):raise RuntimeError("Optimized Python is forbidden")
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[3]
SOURCE="hia/platform/node_grouped_shard_resource_totals_v1/step.hepta"
COMPILER_SHA="87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
ARCHIVE="trillionnium/crates/trnm-sqlite-io-boundary/native/grouped_shard_resource_totals_selfhost.hex"
MANIFEST="trillionnium/crates/trnm-sqlite-io-boundary/native/grouped_shard_resource_totals_selfhost.manifest"
PINS={'grouped_shard_resource_totals.o': {'bytes': 6024, 'sha256': '85b8fe45806f35a3fa72d09d1b9560ccf9853ebf6eb51f86b937d0ecccce018c'}, 'libtrnm_node_grouped_shard_resource_totals_selfhost.a': {'bytes': 6302, 'sha256': '8852832bc3db55b2f2e1ea5f0ded5b3ed029407dcd48c2843f34afb2d0c4c794'}, 'original.o': {'bytes': 5976, 'sha256': '1dcb8fb35e9894ae4be0ab3674fc75ce693f8d5c9399a5c1107ad86d1be1fc74'}}
SOURCES=('hia/components.json', 'hia/platform/node_grouped_shard_resource_totals_v1/CONTRACT.md', 'hia/platform/node_grouped_shard_resource_totals_v1/arithmetic_cases.rs.in', 'hia/platform/node_grouped_shard_resource_totals_v1/build_static.py', 'hia/platform/node_grouped_shard_resource_totals_v1/step.hepta', 'hia/toolchain.lock.json', 'hia/tools/toolchain.py', 'trillionnium/Cargo.lock', 'trillionnium/Cargo.toml', 'trillionnium/crates/trnm-data-availability/src/cell/erasure/custody.rs', 'trillionnium/crates/trnm-pon-node/Cargo.toml', 'trillionnium/crates/trnm-pon-node/src/lib.rs', 'trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan.rs', 'trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/engine.rs', 'trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/mod.rs', 'trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/resource_totals_hia.rs', 'trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/types.rs', 'trillionnium/crates/trnm-pon-node/src/store/storage_service/version_grouped_shard_v3_tests.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/Cargo.toml', 'trillionnium/crates/trnm-sqlite-io-boundary/build.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/build_grouped_shard_resource_totals.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/build_grouped_shard_resource_totals_aarch64.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/grouped_shard_resource_totals.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs')
def identity(data):return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
def source(rel):
 p=ROOT/rel
 if p.resolve()!=p or not p.is_file() or p.stat().st_nlink!=1:raise ValueError("nonregular source "+rel)
 return p.read_bytes()
def command(*args):return subprocess.run(args,check=True,capture_output=True,timeout=30).stdout
def build(output,compiler):
 output=Path(output).absolute()
 if output.exists() or output.parent.resolve()!=output.parent or ROOT in output.parents:raise ValueError("fresh external output required")
 output.mkdir(mode=0o700)
 if SOURCES!=tuple(sorted(set(SOURCES))) or ARCHIVE in SOURCES or MANIFEST in SOURCES:raise ValueError("source roster/cycle")
 before={n:identity(source(n)) for n in SOURCES}
 subprocess.run(["bash","scripts/project-preflight.sh"],cwd=ROOT,check=True)
 sys.path.insert(0,str(ROOT))
 from hia.tools.toolchain import build_native
 import hia.tools.toolchain as actual_toolchain
 if Path(actual_toolchain.__file__).resolve(strict=True)!=ROOT/"hia/tools/toolchain.py":raise ValueError("foreign source toolchain")
 orig=output/"original.o"
 rec,_=build_native(ROOT/SOURCE,orig,byte_exports=("f0",),kind="object",backend="selfhost",compiler=compiler,compiler_sha256=COMPILER_SHA)
 name="trnm_node_grouped_shard_resource_totals_hia_v1";renamed=output/"grouped_shard_resource_totals.o"
 command("objcopy","--redefine-sym","f0="+name,orig,renamed)
 if command("nm","-g",renamed).decode().split()!=["0000000000000000","T",name] or command("nm","--undefined-only",renamed):raise ValueError("machine symbol closure differs")
 archive=output/"libtrnm_node_grouped_shard_resource_totals_selfhost.a";command("ar","crsD",archive,renamed)
 if command("ar","t",archive).decode().splitlines()!=[renamed.name] or command("ar","p",archive,renamed.name)!=renamed.read_bytes():raise ValueError("archive member identity differs")
 if {n:identity((output/n).read_bytes()) for n in PINS}!=PINS:raise ValueError("native actual archive/object pin differs")
 if {n:identity(source(n)) for n in SOURCES}!=before:raise ValueError("source interval changed")
 raw=archive.read_bytes();hexraw=(raw.hex()+"\n").encode();manifest=("trnm-node-grouped-shard-resource-totals-selfhost-v1\ncompiler "+COMPILER_SHA+"\narchive "+str(len(raw))+" "+identity(raw)["sha256"]+"\n"+"".join(f"source {before[n]['bytes']} {before[n]['sha256']} {n}\n" for n in SOURCES)).encode()
 for n,b in ((ARCHIVE,hexraw),(MANIFEST,manifest)):
  with (output/Path(n).name).open("xb") as stream:stream.write(b)
 result={"schema":"trnm.node-grouped-shard-resource-totals-static.v1","status":"EMITTED_NOT_EXECUTED","compiler_sha256":COMPILER_SHA,"source_count":len(before),"sources":before,"archive":identity(raw),"encoded":identity(hexraw),"manifest":identity(manifest),"artifacts":PINS,"production_activation":False,"whole_node_qualified":False}
 (output/"receipt.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
 print(json.dumps(result,sort_keys=True))
if __name__=="__main__":
 parser=argparse.ArgumentParser();parser.add_argument("--output",required=True);parser.add_argument("--compiler",required=True)
 a=parser.parse_args();build(a.output,a.compiler)
