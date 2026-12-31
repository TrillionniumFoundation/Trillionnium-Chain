"""Source-bound native publication and transactional installation of M14 query admission."""
from pathlib import Path
import argparse,hashlib,json,os,stat,subprocess,sys,tempfile,traceback
ROOT=Path(__file__).resolve().parents[3]
COMPILER_SHA="87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
SOURCES=["config/hia-migration-additions-v2.json","hia/components.json","hia/platform/confirmation_query_v1/CONTRACT.md","hia/platform/confirmation_query_v1/build_static.py","hia/platform/confirmation_query_v1/native_abi_controls.py","hia/platform/confirmation_query_v1/qualify.py","hia/platform/confirmation_query_v1/query.hepta","hia/toolchain.lock.json","hia/tools/check_migration.py","hia/tools/toolchain.py","trillionnium/Cargo.lock","trillionnium/crates/trnm-pon-node/Cargo.toml","trillionnium/crates/trnm-pon-node/src/store.rs","trillionnium/crates/trnm-pon-node/src/store/confirmation_query_tests.rs","trillionnium/crates/trnm-pon-node/src/store/growth/confirmation.rs","trillionnium/crates/trnm-protocol/Cargo.toml","trillionnium/crates/trnm-protocol/build.rs","trillionnium/crates/trnm-protocol/src/confirmation_query/mod.rs","trillionnium/crates/trnm-protocol/src/confirmation_query/selected.rs","trillionnium/crates/trnm-protocol/src/confirmation_query/tests.rs","trillionnium/crates/trnm-protocol/src/lib.rs"]
PINS={
 "confirmation_query.original.o":(7512,"7ca1acfc938feb70511f1bdca69956e0ba70ccccce6504a81a43bf91c62cb1b7"),
 "confirmation_query.o":(7544,"a47ae41d3b5abf25ed9e632f731f9a9a7f2f7042c7524fedfdcb45dbc07cd0a1"),
 "libtrnm_confirmation_query_selfhost.a":(7798,"2f085e7ed36c983034f1430c61b92f81e9bf3a4617e39c5ce39fd487df479c06"),
}
BASE="trillionnium/crates/trnm-protocol/native/"
OUTPUTS=(BASE+"confirmation_query_selfhost.hex",BASE+"confirmation_query_selfhost.manifest")
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def encoded_json(value):return (json.dumps(value,sort_keys=True,indent=2)+"\n").encode()
def signature(s):return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def state(path):
 path=Path(path);assert path.is_absolute() and path.resolve(strict=True)==path
 for parent in (path,*path.parents):assert not parent.is_symlink()
 before=path.lstat();assert stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=8*1024*1024
 with path.open("rb") as f:
  assert signature(os.fstat(f.fileno()))==signature(before)
  raw=f.read(8*1024*1024+1);assert signature(os.fstat(f.fileno()))==signature(before)
 after=path.lstat();assert signature(before)==signature(after) and len(raw)==before.st_size
 return {"raw":raw,"identity":{**identity(raw),"mode":stat.S_IMODE(after.st_mode)},"physical":signature(after)}
def read(path):
 row=state(path);return row["raw"],row["identity"]
def optional_state(path):
 if os.path.lexists(path):return state(path)
 for parent in path.parents:
  if os.path.lexists(parent):assert parent.is_dir() and not parent.is_symlink()
 return None
def public_state(row):return None if row is None else {k:row[k] for k in ("identity","physical")}
def snapshot():
 assert SOURCES==sorted(set(SOURCES))
 return {name:read(ROOT/name)[1] for name in SOURCES}
def encoded(rows,archive):
 assert list(rows)==SOURCES
 return ("trnm-confirmation-query-selfhost-v1\ncompiler "+COMPILER_SHA+f"\narchive {len(archive)} {identity(archive)['sha256']}\n"+"".join(f"source {row['bytes']} {row['sha256']} {row['mode']:04o} {name}\n" for name,row in rows.items())).encode()
def verify_payloads(payloads,rows):
 assert set(payloads)==set(OUTPUTS)
 text=payloads[OUTPUTS[0]]
 assert text.endswith(b"\n") and len(text)==PINS["libtrnm_confirmation_query_selfhost.a"][0]*2+1
 archive=bytes.fromhex(text[:-1].decode());assert text==(archive.hex()+"\n").encode()
 assert (len(archive),identity(archive)["sha256"])==PINS["libtrnm_confirmation_query_selfhost.a"]
 assert payloads[OUTPUTS[1]]==encoded(rows,archive)
 return identity(archive)
def verify_existing():
 before=snapshot();raws={name:read(ROOT/name) for name in OUTPUTS}
 assert all(pin["mode"]==0o644 for _,pin in raws.values())
 archive=verify_payloads({name:raw for name,(raw,_) in raws.items()},before)
 assert snapshot()==before
 return {"sources":before,"outputs":{name:pin for name,(_,pin) in raws.items()},"native_archive":archive}
def temporary(parent,raw,mode):
 fd,name=tempfile.mkstemp(prefix=".confirmation-query-",dir=parent);path=Path(name)
 try:
  with os.fdopen(fd,"wb") as f:
   f.write(raw);f.flush();os.fchmod(f.fileno(),mode);os.fsync(f.fileno())
  got=state(path);assert got["raw"]==raw and got["identity"]["mode"]==mode
  return path,got
 except BaseException as error:
  raise RuntimeError("temporary query preparation failed at "+str(path)) from error
def install_payloads(payloads,sources,output):
 """Prepare both files, compare each destination, and preserve conflicting writers."""
 output=Path(output);assert output.is_absolute() and output.is_dir() and not output.is_relative_to(ROOT)
 verify_payloads(payloads,sources);assert snapshot()==sources
 baseline={name:optional_state(ROOT/name) for name in OUTPUTS}
 journal={"status":"PREPARING","before":{n:public_state(v) for n,v in baseline.items()},
          "expected":{n:{**identity(v),"mode":0o644} for n,v in payloads.items()},
          "written":[],"unchanged":[],"rollback":[],"conflicts":[],"source_inputs":sources}
 staged={};written=[];owners={};verified=None
 def save():
  raw=encoded_json(journal)
  with (output/"install-journal.json").open("wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 def matches_ours(name,current):
  return name in owners and current is not None and current["identity"]==journal["expected"][name] and current["raw"]==payloads[name] and current["physical"]==owners[name]
 def cleanup():
  for name,(path,expected) in staged.items():
   if not os.path.lexists(path):continue
   try:
    if state(path)!=expected:
     journal["conflicts"].append({"path":str(path),"kind":"prepared-file-changed"});continue
    path.unlink()
   except BaseException as error:journal["conflicts"].append({"path":str(path),"kind":"prepared-cleanup","error":str(error)})
 try:
  save()
  for index,name in enumerate(OUTPUTS):
   previous=baseline[name]
   if previous is not None:
    with (output/("install-previous-"+str(index)+".raw")).open("xb") as f:f.write(previous["raw"])
   destination=ROOT/name;destination.parent.mkdir(parents=True,exist_ok=True)
   assert destination.parent.resolve(strict=True)==destination.parent
   path,prepared=temporary(destination.parent,payloads[name],0o644)
   staged[name]=(path,prepared)
  assert snapshot()==sources
  assert {name:optional_state(ROOT/name) for name in OUTPUTS}==baseline,"publication destination changed during preparation"
  journal["prepared"]={n:{"path":str(p),**public_state(s)} for n,(p,s) in staged.items()}
  journal["status"]="PREPARED";save()
  for name in OUTPUTS:
   destination=ROOT/name
   assert optional_state(destination)==baseline[name],"publication destination compare-and-swap refused: "+name
   path,prepared=staged[name];assert state(path)==prepared,"prepared publication changed"
   if baseline[name] is not None and baseline[name]["raw"]==payloads[name] and baseline[name]["identity"]==journal["expected"][name]:
    journal["unchanged"].append(name);continue
   os.replace(path,destination);written.append(name);journal["written"].append(name)
   installed=state(destination)
   assert installed["raw"]==payloads[name] and installed["identity"]==journal["expected"][name] and installed["physical"][:-1]==prepared["physical"][:-1],"renamed publication ownership differs"
   owners[name]=installed["physical"]
   journal.setdefault("installed_owners",{})[name]=public_state(installed)
   save()
  verified=verify_existing();assert verified["sources"]==sources and snapshot()==sources
  journal["status"]="PASS_INSTALLED_AND_COMPLETE_READER_VERIFIED";journal["verified"]=verified
  cleanup();assert not journal["conflicts"],"prepared publication cleanup conflict"
  save();return journal
 except BaseException as error:
  original={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
  journal["original_failure"]=original
  with (output/"install-original-failure.json").open("xb") as f:f.write(encoded_json(original))
  for name in reversed(written):
   destination=ROOT/name
   try:
    current=optional_state(destination)
    if not matches_ours(name,current):
     journal["conflicts"].append({"path":name,"kind":"written-destination-changed","observed":public_state(current)});continue
    previous=baseline[name]
    if previous is None:
     assert optional_state(destination)==current
     destination.unlink();assert optional_state(destination) is None
    else:
     recovery,recovery_state=temporary(destination.parent,previous["raw"],previous["identity"]["mode"])
     assert optional_state(destination)==current,"rollback compare-and-swap refused"
     assert state(recovery)==recovery_state
     assert recovery_state["physical"][3:5]==previous["physical"][3:5],"rollback owner identity differs"
     os.replace(recovery,destination)
     assert read(destination)==(previous["raw"],previous["identity"])
    journal["rollback"].append({"path":name,"restored_bytes_and_mode":True,"restored_uid_gid":True,"prior_inode_recreation_claimed":False})
   except BaseException as rollback_error:
    journal["conflicts"].append({"path":name,"kind":"rollback","error":str(rollback_error),"traceback":traceback.format_exc()})
  cleanup()
  journal["status"]="FAILED_WITH_RETAINED_CONFLICTS" if journal["conflicts"] else "FAILED_AND_OWN_WRITES_ROLLED_BACK"
  save();raise RuntimeError("confirmation query installation failed; original failure and rollback retained at "+str(output)) from error
def build(output,compiler,install=False):
 import signal,time
 output=Path(output).absolute();compiler=Path(compiler)
 assert not output.exists() and not output.is_relative_to(ROOT) and output.parent.resolve()==output.parent
 output.mkdir(mode=0o700)
 report={"schema":"trnm.confirmation-query-static.v2","status":"FAIL","commands":[],"installed":False,"production_activation":False}
 def save(name,value):
  raw=value if isinstance(value,bytes) else encoded_json(value)
  with (output/name).open("xb") as f:f.write(raw)
  return identity(raw)
 def run(name,argv,timeout=60):
  began=time.monotonic();expired=False
  with (output/(name+".stdout.raw")).open("xb") as stdout,(output/(name+".stderr.raw")).open("xb") as stderr:
   p=subprocess.Popen(list(map(str,argv)),cwd=ROOT,stdout=stdout,stderr=stderr,start_new_session=True)
   try:rc=p.wait(timeout=timeout)
   except subprocess.TimeoutExpired:
    expired=True
    for signum,bound in ((signal.SIGTERM,5),(signal.SIGKILL,15)):
     try:os.killpg(p.pid,signum)
     except ProcessLookupError:pass
     try:rc=p.wait(timeout=bound);break
     except subprocess.TimeoutExpired:continue
    else:raise RuntimeError("query native command did not terminate")
  raw=(output/(name+".stdout.raw")).read_bytes();err=(output/(name+".stderr.raw")).read_bytes()
  report["commands"].append({"name":name,"argv":list(map(str,argv)),"returncode":rc,"timeout_seconds":timeout,"timed_out":expired,"seconds":time.monotonic()-began,"stdout":identity(raw),"stderr":identity(err)})
  assert rc==0 and not expired,(name,rc);return raw
 try:
  before=snapshot();report["sources"]=before
  run("preflight",["bash","scripts/project-preflight.sh"],120)
  sys.path.insert(0,str(ROOT));from hia.tools.toolchain import build_native
  receipt,core=build_native(ROOT/"hia/platform/confirmation_query_v1/query.hepta",output/"confirmation_query.original.o",byte_exports=("f0",),kind="object",backend="selfhost",compiler=compiler,compiler_sha256=COMPILER_SHA)
  save("emission.json",receipt);save("core.json",core)
  obj=output/"confirmation_query.o";run("rename",["objcopy","--redefine-sym","f0=trnm_confirmation_query_step_hia_v1",output/"confirmation_query.original.o",obj])
  assert not run("undefined",["nm","--undefined-only",obj])
  assert [line.split()[-1] for line in run("exports",["nm","-g","--defined-only",obj]).decode().splitlines()]==["trnm_confirmation_query_step_hia_v1"]
  archive=output/"libtrnm_confirmation_query_selfhost.a";run("archive",["ar","crsD",archive,obj])
  assert run("members",["ar","t",archive]).decode().splitlines()==[obj.name]
  assert run("member",["ar","p",archive,obj.name])==obj.read_bytes()
  assert {name:(len((output/name).read_bytes()),identity((output/name).read_bytes())["sha256"]) for name in PINS}==PINS
  assert snapshot()==before
  raw=archive.read_bytes();payloads={OUTPUTS[0]:(raw.hex()+"\n").encode(),OUTPUTS[1]:encoded(before,raw)}
  verify_payloads(payloads,before)
  staged=output/"publication"
  for name,data in payloads.items():
   path=staged/name;path.parent.mkdir(parents=True,exist_ok=True)
   with path.open("xb") as f:f.write(data)
   path.chmod(0o644);assert read(path)==(data,{**identity(data),"mode":0o644})
  if install:
   report["installation"]=install_payloads(payloads,before,output)
   report["installed"]=True
  assert snapshot()==before
  report.update(status="EMITTED_SOURCE_BOUND_NOT_RUNTIME_QUALIFIED",outputs={n:{**identity(v),"mode":0o644} for n,v in payloads.items()},archive=identity(raw),artifacts={name:identity((output/name).read_bytes()) for name in PINS},candidate_publication_root=str(staged),source_interval_unchanged=True,root_outputs_required_for_pure_build=False)
 except BaseException as error:
  report.update(error=str(error),traceback=traceback.format_exc())
  if (output/"install-journal.json").exists():report["installation"]=json.loads((output/"install-journal.json").read_bytes())
 save("result.json",report);return report
def main():
 parser=argparse.ArgumentParser()
 parser.add_argument("--output");parser.add_argument("--compiler")
 parser.add_argument("--install",action="store_true");parser.add_argument("--verify-existing",action="store_true")
 args=parser.parse_args()
 if args.verify_existing:
  if args.output or args.compiler or args.install:parser.error("--verify-existing is a separate read-only operation")
  try:print(json.dumps({"status":"PASS_EXISTING_SOURCE_BOUND_PUBLICATION","publication":verify_existing(),"native_execution_claimed":False},sort_keys=True));return 0
  except BaseException as error:print(json.dumps({"status":"FAIL_EXISTING_SOURCE_BOUND_PUBLICATION","error":str(error),"traceback":traceback.format_exc()},sort_keys=True));return 1
 if not args.output or not args.compiler:parser.error("native build requires --output and --compiler")
 report=build(args.output,args.compiler,args.install);print(json.dumps(report,sort_keys=True))
 return 0 if report["status"]=="EMITTED_SOURCE_BOUND_NOT_RUNTIME_QUALIFIED" else 1
if __name__=="__main__":raise SystemExit(main())
