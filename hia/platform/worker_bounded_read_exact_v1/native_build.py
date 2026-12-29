"""Build the actual external bounded-read HIA candidate; no source installation."""
import argparse,hashlib,importlib.util,json,os,stat,subprocess,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
PREFIX="hia/platform/worker_bounded_read_exact_v1/"
COMPILER="87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
ROSTER=(PREFIX+"step.hepta",PREFIX+"linux_x64.S",PREFIX+"native_build.py",PREFIX+"adapter.rs",PREFIX+"CONTRACT.md",
        "hia/tools/toolchain.py","hia/toolchain.lock.json","hia/components.json")
def identity(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def read(p):
 p=Path(p);s=p.lstat()
 assert p.resolve()==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1
 b=p.read_bytes();t=p.lstat()
 keys=("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
 assert all(getattr(s,k)==getattr(t,k) for k in keys)
 return b,{**identity(b),"physical":[getattr(t,k) for k in keys]}
def load_captured_toolchain(captured):
 path=ROOT/"hia/tools/toolchain.py"
 spec=importlib.util.spec_from_file_location("bounded_read_toolchain",path)
 module=importlib.util.module_from_spec(spec)
 exec(compile(captured["hia/tools/toolchain.py"][0],str(path),"exec"),module.__dict__)
 return module
def build(out,compiler):
 out=Path(out);assert out.is_absolute() and out.resolve()==out and not out.exists()
 assert not out.is_relative_to(ROOT);out.mkdir(mode=0o700)
 captured={n:read(ROOT/n) for n in ROSTER};cb,cp=read(compiler)
 assert cp["bytes"]==673903 and cp["sha256"]==COMPILER
 report={"schema":"trnm.worker-bounded-read.external-build.v1","status":"FAIL",
         "source_map":{n:r[1] for n,r in captured.items()},"compiler":cp,"commands":[],
         "ordinary_worker_selected":False,"native_execution_qualified":False}
 def run(args):
  args=[str(v) for v in args];p=subprocess.run(args,cwd=ROOT,capture_output=True,timeout=120)
  row={"argv":args,"returncode":p.returncode};i=len(report["commands"])
  for stream in ("stdout","stderr"):
   b=getattr(p,stream);path=out/(str(i)+"."+stream+".raw");path.write_bytes(b)
   row[stream]={"path":str(path),**identity(b)}
  report["commands"].append(row)
  assert p.returncode==0,(args,p.stderr)
  return p.stdout
 try:
  module=load_captured_toolchain(captured)
  before=out/"step.original.o";after=out/"worker-bounded-read-step.o";transport=out/"worker-bounded-read-transport.o"
  emission,core=module.build_native(ROOT/(PREFIX+"step.hepta"),before,kind="object",byte_exports=("f0",),backend="selfhost",compiler=compiler,compiler_sha256=COMPILER)
  claims=emission["claims"]
  assert claims["self_hosted"] and not any(claims[n] for n in ("python_emitter_used","fallback_used","external_linker_used"))
  assert tuple(f["name"] for f in core["functions"])==("f0","xr_decide","xr_ready","xr_reply","xr_vector_progress","xr_publish","xr_read_word","xr_write_word")
  run(["/usr/bin/objcopy","--redefine-sym","f0=trnm_worker_bounded_read_exact_step_hia_v1",before,after])
  run(["/usr/bin/as","--64","-o",transport,ROOT/(PREFIX+"linux_x64.S")])
  for obj in (before,after):
   run(["/usr/bin/objcopy","-O","binary","--only-section=.text",obj,out/(obj.name+".text")])
  assert (out/(before.name+".text")).read_bytes()==(out/(after.name+".text")).read_bytes()
  archive=out/"libtrnm_worker_bounded_read_exact.a"
  run(["/usr/bin/ar","crsD",archive,after,transport])
  assert run(["/usr/bin/ar","t",archive]).decode().splitlines()==[after.name,transport.name]
  for obj in (after,transport):assert run(["/usr/bin/ar","p",archive,obj.name])==obj.read_bytes()
  symbols=run(["/usr/bin/nm","-g","--defined-only",archive]).decode()
  assert sorted(line.split()[-1] for line in symbols.splitlines() if len(line.split())==3)==["trnm_worker_bounded_read_exact_once_v1","trnm_worker_bounded_read_exact_step_hia_v1"]
  assert captured=={n:read(ROOT/n) for n in ROSTER} and (cb,cp)==read(compiler)
  report.update(status="PASS_NATIVE_COMPILED_NOT_QUALIFIED",emission=emission,
     archive={"path":str(archive),**identity(archive.read_bytes())},
     objects={p.name:identity(p.read_bytes()) for p in (after,transport)},source_interval_unchanged=True)
 except BaseException as error:report.update(error=repr(error),traceback=traceback.format_exc())
 (out/"result.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
 print(json.dumps({"status":report["status"],"result":{"path":str(out/"result.json"),**identity((out/"result.json").read_bytes())}},sort_keys=True))
 return report["status"]=="PASS_NATIVE_COMPILED_NOT_QUALIFIED"
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True);p.add_argument("--compiler",type=Path,required=True);a=p.parse_args()
 raise SystemExit(0 if build(a.output,a.compiler) else 1)
