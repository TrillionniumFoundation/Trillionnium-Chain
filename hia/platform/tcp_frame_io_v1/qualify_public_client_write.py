"""Actual selected public raw-write adapter compared to both exact Rust originals."""
from __future__ import annotations
import argparse, hashlib, json, os, shutil, subprocess
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
SOURCE="trillionnium/crates/trnm-pon-node/src/ingress"
PARENT="30b7b5c5ef52f0721d93d7d4fc81be537d00e1c9"
ORIGINAL_SHA={
 "public_v2":"925473c9eef8a32eee6fa29bc5b58a52168f83995578c2ef3ca4384a354295b9",
 "public_v3":"9b8abe32fa33e4144b4330e146877518d410941f0c8ba333516245e46a09733a",
}
FUNCTION_SHA="07c6af8e35f76c9580d469efbfb249d0de5262e93443fb830b5a0692c0d2e518"
def ident(path):
 raw=path.read_bytes()
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def function(text,name):
 start=text.index("fn "+name+"(")
 end=text.index("\n}",start)+2
 return text[start:end]
def run(argv,cwd,env,timeout=300):
 p=subprocess.run(argv,cwd=cwd,env=env,capture_output=True,text=True,timeout=timeout,check=True)
 return p.stdout,p.stderr
def main():
 p=argparse.ArgumentParser()
 for name in ("out","cargo","rustc","cargo-home"):p.add_argument("--"+name,type=Path,required=True)
 a=p.parse_args()
 if not all(x.is_absolute() for x in (a.out,a.cargo,a.rustc,a.cargo_home)):
  raise ValueError("explicit absolute tools/output required")
 out=a.out.resolve()
 if out.is_relative_to(ROOT):raise ValueError("external output required")
 out.mkdir()
 env=dict(os.environ,PATH=str(a.rustc.parent)+":/usr/bin:/bin",RUSTC=str(a.rustc),LD_LIBRARY_PATH=str(a.rustc.parent.parent/"lib"),
          CARGO_HOME=str(a.cargo_home),CARGO_TARGET_DIR=str(out/"target"),CARGO_NET_OFFLINE="true",CARGO_BUILD_JOBS="1",
          TRNM_TCP_FRAME_PROFILE="selfhost",GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0")
 env.pop("TRNM_NODE_INIT_IO_PROFILE",None)
 for m,digest in ORIGINAL_SHA.items():
  raw=subprocess.run(["git","--no-optional-locks","show",PARENT+":"+SOURCE+"/"+m+".rs"],cwd=ROOT,env=env,
      capture_output=True,check=True,timeout=30).stdout
  if sha(raw)!=digest:raise ValueError("historical source differs: "+m)
  original=function(raw.decode(),"client_write")
  if sha(original.encode())!=FUNCTION_SHA:raise ValueError("historical function differs")
  current=(ROOT/SOURCE/(m+".rs")).read_text()
  if function(current,"client_write")!=original:raise ValueError("default original function changed")
  if 'super::public_client_write_native(stream, bytes, deadline)' not in current:raise ValueError("selected route missing")
  snapshot=HERE/(m+"-client-write-original.rs")
  if snapshot.read_text()!=original+"\n":raise ValueError("retained snapshot changed")
  shutil.copyfile(snapshot,out/snapshot.name)
 adapter=(ROOT/(SOURCE+".rs")).read_text()
 exact_selected="\n".join(function(adapter,n) for n in ("map_public_client_write_error","public_client_write_native"))+"\n"
 (out/"selected-adapter.rs").write_text(exact_selected)
 shutil.copyfile(HERE/"public-client-write-actual.rs",out/"public-client-write-actual.rs")
 rust,err=run([str(a.rustc),"-V"],ROOT,env)
 if not rust.startswith("rustc 1.95.0 "):raise ValueError("pinned Rust required")
 build,build_err=run([str(a.cargo),"build","-p","trnm-transport","--locked","--offline","--features","hia-tcp-frame-native"],ROOT/"trillionnium",env)
 (out/"cargo.stdout").write_text(build);(out/"cargo.stderr").write_text(build_err)
 target=out/"target/debug";rlib=target/"libtrnm_transport.rlib";elf=out/"public-client-write-tests"
 run([str(a.rustc),"--edition=2021","--test",str(out/"public-client-write-actual.rs"),"--extern","trnm_transport="+str(rlib),
      "-L","dependency="+str(target/"deps"),"-o",str(elf)],out,env)
 symbols,_=run(["nm","-g","--defined-only",str(elf)],out,env)
 required=["trnm_tcp_frame_step_hia_v1","trnm_tcp_frame_timeout_raw_v1","trnm_tcp_frame_recv_raw_v1","trnm_tcp_frame_send_raw_v1"]
 if not all(any(l.split()[-1]==s for l in symbols.splitlines()) for s in required):raise ValueError("selected native symbols missing")
 stdout,stderr=run([str(elf),"--test-threads=1","--nocapture"],out,env)
 (out/"tests.stdout").write_text(stdout);(out/"tests.stderr").write_text(stderr)
 if "9 passed; 0 failed; 0 ignored" not in stdout:raise ValueError("unexpected actual test roster")
 traced=[]
 for test in ("signal_retry_v2","signal_retry_v3","signal_retry_selected"):
  log=out/(test+".strace")
  so,se=run(["strace","-f","-s","0","-e","trace=sendto,rt_sigreturn","-o",str(log),
      str(elf),test,"--exact","--test-threads=1"],out,env)
  lines=log.read_text().splitlines()
  sends=[l for l in lines if "sendto" in l and ("EINTR" in l or "ERESTARTSYS" in l)]
  sigreturns=[l for l in lines if "rt_sigreturn" in l and "EINTR" in l]
  if not sends or not (any("EINTR" in l for l in sends) or sigreturns):
   raise ValueError("actual interrupted send not witnessed: "+test)
  if "1 passed; 0 failed" not in so:raise ValueError("signal test failed under trace")
  traced.append({"test":test,"trace":ident(log),"interrupted_send_rows":len(sends),"eintr_signal_return_rows":len(sigreturns)})
 report={"status":"PASS_ACTUAL_SELECTED_M04_PUBLIC_WRITE","source_reference":PARENT,
  "original_file_sha256":ORIGINAL_SHA,"original_function_sha256":FUNCTION_SHA,
  "actual_selected_adapter":ident(out/"selected-adapter.rs"),"actual_cargo_rlib":ident(rlib),
  "actual_test_elf":ident(elf),"test_harness":ident(out/"public-client-write-actual.rs"),
  "linked_native_symbols":required,"actual_runtime_tests":9,"actual_test_stdout":ident(out/"tests.stdout"),
  "actual_native_interrupted_send_comparisons":traced,"raw_zero_send_transition_tested_separately":True,
  "ordinary_node_runtime_claimed":False,"production_activation":False}
 (out/"result.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
 print(json.dumps(report,indent=2))
if __name__=="__main__":main()
