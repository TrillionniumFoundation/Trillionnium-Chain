#!/usr/bin/env python3
"""Build the selected owned Worker group signal archive from actual HIA source."""
import argparse,hashlib,importlib.util,json,os,re,stat,struct,subprocess,sys
from pathlib import Path
PREFIX="trillionnium/crates/trnm-worker-agent/"
NATIVE=PREFIX+"native/"
REQUIRED=tuple(sorted((
 "hia/platform/worker_group_signal_v1/step.hepta",
 "hia/platform/worker_group_signal_v1/linux_x64.S",
 "hia/platform/worker_group_signal_v1/CONTRACT.md",
 "hia/platform/worker_group_signal_v1/static_build.py",
 "hia/tools/toolchain.py","hia/toolchain.lock.json","hia/components.json",
 "trillionnium/Cargo.toml","trillionnium/Cargo.lock",
 "hia/platform/worker_group_signal_v1/abi_check.c",
 PREFIX+"Cargo.toml",PREFIX+"build.rs",PREFIX+"build_worker_group_signal.rs",
 PREFIX+"src/command_runtime_exec.rs",PREFIX+"src/command_runtime_group_signal_hia.rs",
 PREFIX+"src/command_runtime_group_signal_hia_tests.rs")))
COMPILER_SHA256="87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
TOOLCHAIN_SHA256="c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63"
LOCK_SHA256="8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71"
STEP_SYMBOL="trnm_worker_group_signal_step_hia_v1"
PUBLIC_SYMBOLS=(STEP_SYMBOL,"trnm_worker_group_kill_once_v1")
def digest(raw):return hashlib.sha256(raw).hexdigest()
def read(path):
 path=Path(path)
 if not path.is_absolute() or path.resolve(strict=True)!=path:raise ValueError("noncanonical input")
 before=path.lstat()
 if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1:raise ValueError("input must be one regular file")
 raw=path.read_bytes();after=path.lstat()
 if any(getattr(before,k)!=getattr(after,k) for k in ("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")):raise ValueError("input changed while reading")
 return raw,{"bytes":len(raw),"sha256":digest(raw),"mode":stat.S_IMODE(after.st_mode)}
def put(path,raw):
 path=Path(path)
 with path.open("xb") as f:f.write(raw)
 os.chmod(path,0o644)
 if read(path)[0]!=raw:raise ValueError("output readback differs")
 return read(path)[1]
def jb(value):return (json.dumps(value,indent=2,sort_keys=True)+"\n").encode()
def build(root,out,compiler):
 root=Path(root).resolve(strict=True);out=Path(out);compiler=Path(compiler).resolve(strict=True)
 if out.exists() or out.is_symlink():raise FileExistsError(out)
 sources={rel:read(root/rel)[1] for rel in REQUIRED}
 if sources["hia/tools/toolchain.py"]["sha256"]!=TOOLCHAIN_SHA256 or sources["hia/toolchain.lock.json"]["sha256"]!=LOCK_SHA256:raise ValueError("retained HIA toolchain differs")
 compiler_raw,compiler_pin=read(compiler)
 if compiler_pin["bytes"]!=673903 or compiler_pin["sha256"]!=COMPILER_SHA256:raise ValueError("compiler pin differs")
 out.mkdir(parents=True)
 commands=[]
 real_run=subprocess.run
 def logged(argv,*args,**kwargs):
  index=len(commands);row={"argv":[os.fsdecode(x) for x in argv],"cwd":str(kwargs.get("cwd") or Path.cwd())};commands.append(row)
  result=error=None
  try:result=real_run(argv,*args,**kwargs);return result
  except BaseException as e:error=e;raise
  finally:
   obj=result if result is not None else error;row["returncode"]=getattr(obj,"returncode",None)
   for name in ("stdout","stderr"):
    value=getattr(obj,name,b"") or b""
    if isinstance(value,str):value=value.encode()
    path=out/f"command-{index:02}.{name}.raw";pin=put(path,value);row[name]={"path":str(path),**pin}
   if "input" in kwargs:
    value=kwargs["input"];value=value.encode() if isinstance(value,str) else value
    path=out/f"command-{index:02}.stdin.raw";row["stdin"]={"path":str(path),**put(path,value)}
   if error:row["error"]={"type":type(error).__name__,"message":str(error)}
   path=out/f"command-{index:02}.json";row["record"]={"path":str(path),**put(path,jb(row))}
 def run(argv):
  r=logged([str(x) for x in argv],cwd=root,capture_output=True,check=False,timeout=120)
  if r.returncode:raise RuntimeError((argv,r.returncode,r.stderr))
  return r
 subprocess.run=logged
 try:
  spec=importlib.util.spec_from_file_location("worker_group_signal_toolchain",root/"hia/tools/toolchain.py")
  module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
  run(["/usr/bin/x86_64-linux-gnu-gcc-13","-std=c11","-Wall","-Wextra","-Werror","-c",root/"hia/platform/worker_group_signal_v1/abi_check.c","-o",out/"abi-check.o"])
  original=out/"worker-group-signal-step-original.o";step=out/"worker-group-signal-step.o";transport=out/"worker-group-signal-transport.o"
  emission,core=module.build_native(root/"hia/platform/worker_group_signal_v1/step.hepta",original,kind="object",byte_exports=("f0",),backend="selfhost",compiler=compiler,compiler_sha256=COMPILER_SHA256)
  if not emission["claims"]["self_hosted"] or emission["claims"]["python_emitter_used"] or emission["claims"]["fallback_used"] or emission["claims"]["external_linker_used"]:raise ValueError("selfhost emission required")
  if len(core["functions"])!=6:raise ValueError("HIA function roster differs")
  run(["/usr/bin/x86_64-linux-gnu-objcopy","--redefine-sym","f0="+STEP_SYMBOL,original,step])
  run(["/usr/bin/x86_64-linux-gnu-as","--64","-o",transport,root/"hia/platform/worker_group_signal_v1/linux_x64.S"])
  objects={}
  for path in (step,transport):
   reloc=run(["/usr/bin/x86_64-linux-gnu-readelf","-rW",path])
   if b"There are no relocations" not in reloc.stdout:raise ValueError("unexpected native object relocation")
   objects[path.name]=read(path)[1]
  archive=out/"libtrnm_worker_group_signal.a"
  run(["/usr/bin/x86_64-linux-gnu-ar","crsD",archive,step,transport])
  raw,archive_pin=read(archive)
  roster=run(["/usr/bin/x86_64-linux-gnu-ar","t",archive]).stdout.decode().splitlines()
  if roster!=["worker-group-signal-step.o","worker-group-signal-transport.o"]:raise ValueError("archive member roster differs")
  if compiler_raw!=read(compiler)[0] or sources!={rel:read(root/rel)[1] for rel in REQUIRED}:raise ValueError("source/compiler changed during build")
  receipt={"schema":"trnm.worker-group-signal.static-build.v1","status":"PASS_STATIC_BUILD","source_map":sources,"compiler":compiler_pin,"objects":objects,"archive":archive_pin,"members":roster,"public_symbols":list(PUBLIC_SYMBOLS),"whole_worker_qualified":False,"actual_parent":None,"emission":emission,"commands":commands}
  manifest_raw=jb(receipt);manifest=out/"worker_group_signal_manifest.json";manifest_pin=put(manifest,manifest_raw)
  encoded=(raw.hex()+"\n").encode();hexpath=out/"worker_group_signal_archive.hex";hexpin=put(hexpath,encoded)
  lines=["// Generated from the source-bound owned Worker group signal build.","pub const ARCHIVE_BYTES: u64 = "+str(len(raw))+";","pub const ARCHIVE_SHA256: &str = "+json.dumps(digest(raw))+";","pub const MANIFEST_BYTES: u64 = "+str(len(manifest_raw))+";","pub const MANIFEST_SHA256: &str =","    "+json.dumps(digest(manifest_raw))+";","pub const HEX_BYTES: u64 = "+str(len(encoded))+";","pub const HEX_SHA256: &str = "+json.dumps(digest(encoded))+";","pub const SOURCES: &[(&str, u64, u32, &str)] = &["]
  for rel,pin in sorted(sources.items()):
   lines+=["    (","        "+json.dumps(rel)+",","        "+str(pin["bytes"])+",","        "+str(pin["mode"])+",","        "+json.dumps(pin["sha256"])+",","    ),"]
  lines+=["];",""];binding=out/"worker_group_signal_binding.rs";bindpin=put(binding,"\n".join(lines).encode())
  result={"schema":"trnm.worker-group-signal.static-artifacts.v1","status":"PASS","source_map":sources,"archive":{"path":str(archive),**archive_pin},"objects":{name:{"path":str(out/name),**pin} for name,pin in objects.items()},"metadata":{NATIVE+name:{"path":str(out/name),**pin} for name,pin in [("worker_group_signal_manifest.json",manifest_pin),("worker_group_signal_archive.hex",hexpin),("worker_group_signal_binding.rs",bindpin)]},"compiler":compiler_pin,"emission":emission,"commands":commands,"actual_parent":None,"whole_worker_qualified":False}
  put(out/"result.json",jb(result));return result
 finally:subprocess.run=real_run
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--source-root",required=True);p.add_argument("--output",required=True);p.add_argument("--compiler",required=True)
 a=p.parse_args();result=build(a.source_root,a.output,a.compiler)
 print(json.dumps({"status":result["status"],"output":a.output,"objects":result["objects"],"metadata":result["metadata"]},sort_keys=True))
if __name__=="__main__":main()
