"""Standalone source-bound Linux x86-64 borrowed socket nonblocking qualification."""
from __future__ import annotations
import argparse, hashlib, json, os, subprocess, sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
COMPILER_SHA="87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
STD_SHA="0a196515a392a124277b9d5f13e7585e8d3a79beb223f10192d901440c118fd0"
INGRESS_SHA="e8a0c96ac18c53f04143559f8ce93a44e6a1b55b5642a76060b6788ff9e5b964"
PARENT="30b7b5c5ef52f0721d93d7d4fc81be537d00e1c9"
FILES=("step.hepta","linux_x64.S","socket_nonblocking.rs","abi_check.c",
       "rust-std-set-nonblocking-exact.rs","ingress-callers-original.txt","CONTRACT.md","qualify.py")
def identify(p):
 raw=p.read_bytes()
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def run(argv,env,cwd,timeout=120):
 p=subprocess.run(argv,env=env,cwd=cwd,capture_output=True,text=True,check=True,timeout=timeout)
 return p.stdout,p.stderr
def main():
 p=argparse.ArgumentParser()
 for name in ("out","compiler","rustc","original-ingress"):p.add_argument("--"+name,type=Path,required=True)
 a=p.parse_args()
 if not all(x.is_absolute() for x in (a.out,a.compiler,a.rustc,a.original_ingress)):raise ValueError("absolute explicit paths required")
 out=a.out.resolve()
 if out.is_relative_to(ROOT):raise ValueError("external output required")
 out.mkdir()
 if identify(a.compiler)["sha256"]!=COMPILER_SHA:raise ValueError("native compiler differs")
 if identify(a.original_ingress)["sha256"]!=INGRESS_SHA:raise ValueError("original Git ingress bytes differ")
 s=a.original_ingress.read_text().splitlines(keepends=True);excerpts=""
 for needle in ("    listener.set_nonblocking(true)?;","                        socket.set_nonblocking(false)?;"):
  hits=[i for i,l in enumerate(s) if l.rstrip("\n")==needle]
  if len(hits)!=1:raise ValueError("original callsite differs")
  i=hits[0];excerpts+=f"original lines {i-3+1}-{i+4}\n"+"".join(s[i-3:i+4])+"\n"
 if (HERE/"ingress-callers-original.txt").read_text()!=excerpts:raise ValueError("retained callers differ")
 std=a.rustc.parent.parent/"lib/rustlib/src/rust/library/std/src/sys/net/connection/socket/unix.rs"
 if identify(std)["sha256"]!=STD_SHA:raise ValueError("pinned Rust std socket implementation differs")
 raw=std.read_text();i=raw.index("pub fn set_nonblocking(");j=raw.index("\n    }",i)+6
 if (HERE/"rust-std-set-nonblocking-exact.rs").read_text()!=raw[i:j]+"\n":
  raise ValueError("retained exact Rust standard source differs")
 before={f:identify(HERE/f) for f in FILES}
 env=dict(os.environ,PATH=str(a.rustc.parent)+":/usr/bin:/bin",LD_LIBRARY_PATH=str(a.rustc.parent.parent/"lib"))
 rust,_=run([str(a.rustc),"-V"],env,out)
 if not rust.startswith("rustc 1.95.0 "):raise ValueError("pinned Rust 1.95.0 required")
 sys.path.insert(0,str(ROOT))
 from hia.tools.toolchain import build_native
 run(["cc","-c",str(HERE/"abi_check.c"),"-o",str(out/"abi_check.o")],env,out)
 transport=out/"linux_x64.o";run(["cc","-c",str(HERE/"linux_x64.S"),"-o",str(transport)],env,out)
 results={}
 for backend in ("direct","selfhost"):
  obj=out/(backend+".o")
  kw={} if backend=="direct" else {"compiler":a.compiler,"compiler_sha256":COMPILER_SHA}
  receipt,provenance=build_native(HERE/"step.hepta",obj,byte_exports=("f0",),kind="object",backend=backend,**kw)
  (out/(backend+"-receipt.json")).write_text(json.dumps(receipt,indent=2)+"\n")
  (out/(backend+"-provenance.json")).write_text(json.dumps(provenance,indent=2)+"\n")
  exe=out/(backend+"-tests")
  run([str(a.rustc),"--edition=2021","--test",str(HERE/"socket_nonblocking.rs"),"-C","link-arg="+str(obj),
       "-C","link-arg="+str(transport),"-o",str(exe)],env,out)
  stdout,stderr=run([str(exe),"--test-threads=1","--nocapture"],env,out)
  (out/(backend+"-tests.stdout")).write_text(stdout);(out/(backend+"-tests.stderr")).write_text(stderr)
  if "5 passed; 0 failed; 0 ignored" not in stdout:raise ValueError("actual test roster differs")
  trace=out/(backend+"-ioctl.strace")
  test,out_err=run(["strace","-f","-s","0","-e","trace=ioctl","-o",str(trace),str(exe),
                    "exact_one_ioctl_for_each_original_and_hia_boolean_request","--exact","--test-threads=1"],env,out)
  events=[l for l in trace.read_text().splitlines() if "FIONBIO" in l]
  if len(events)!=4 or any("= 0" not in l for l in events) or sum("[1]" in l for l in events)!=2 or sum("[0]" in l for l in events)!=2:
   raise ValueError("original/HIA exact ioctl roster differs")
  results[backend]={"runtime_tests":5,"actual_ioctl_calls":4,"actual_true_calls":2,"actual_false_calls":2,
                    "object":identify(obj),"test_elf":identify(exe),"trace":identify(trace),"test_stdout":identify(out/(backend+"-tests.stdout"))}
 if before!={f:identify(HERE/f) for f in FILES}:raise ValueError("source interval changed")
 report={"status":"PASS_STANDALONE_SOCKET_NONBLOCKING","source_parent":PARENT,
         "original_ingress_sha256":INGRESS_SHA,"rust_std_source_sha256":STD_SHA,
         "compiler_sha256":COMPILER_SHA,"source_identities":before,"actual_backends":results,
         "linux_abi_static_assertions_passed":True,"ordinary_consumer_activated":False,
         "production_activation":False,"whole_node_qualified":False}
 (out/"result.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
 print(json.dumps(report,indent=2))
if __name__=="__main__":main()
