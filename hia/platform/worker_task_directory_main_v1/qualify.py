"""Run the original leaf oracles and the Worker representation/FD comparisons."""
from __future__ import annotations
import argparse,json,os,re,subprocess,traceback
from pathlib import Path
from . import contract as c
from .native_build import save

def transformed_fixture(root,relative,destination):
 original=c.read(Path(root)/relative)[0]
 old=b'#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs"]'
 new=('#[path = '+json.dumps(str(Path(root)/c.RETAINED_PREFIX/"directory.rs"))+']').encode()
 c.require(original.count(old)==1,"one actual retained fixture import")
 derived=original.replace(old,new).replace(b"trnm_node_directory_names_hia_v1",c.SYMBOL.encode())
 inverse=derived.replace(c.SYMBOL.encode(),b"trnm_node_directory_names_hia_v1").replace(new,old)
 c.require(inverse==original,"complete original fixture assertion preservation")
 return save(destination,derived)

def run(context,native_dir,rust_bin,output):
 root,head=context[:2]
 native_dir,rust_bin,output=map(Path,(native_dir,rust_bin,output))
 c.fresh_output(output,context)
 before=c.capture(context);native=c.read(native_dir/"report.json",maximum=128<<20)[0];emission=json.loads(native)
 c.require(emission["status"]=="EMITTED_TWO_MEMBERS_NOT_EXECUTED" and emission["head"]==head and c.same_snapshot(emission["source_before"],before) and c.same_snapshot(emission["source_after"],before),"fresh same-source emission")
 archive=c.read(native_dir/"libtrnm_worker_task_directory.a")[0];c.require(c.inspect_archive(archive)=={k:emission["archive"][k] for k in ("archive","member_order","members")},"complete emitted artifact")
 c.require(not output.exists() and output.is_absolute() and output.resolve()==output and not output.is_relative_to(root),"fresh external qualification")
 output.mkdir(mode=0o700);fixture=output/"owned-filesystem";fixture.mkdir(mode=0o700)
 rustc=rust_bin/"rustc";rust_before=c.read(rustc)[1]
 report={"schema":"trnm.worker-task-directory-main.native-qualification.v1","status":"FAIL","head":head,"commands":[],"source_before":before,
 "ordinary_worker_executed":False,"whole_worker_qualified":False,"physical_aarch64":False,"production_activation":False,"emission":{"path":str(native_dir/"report.json"),**c.identity(native)}}
 def command(label,args,expected_tests=None,env_extra=None):
  env=dict(os.environ);env.update(RUST_TEST_THREADS="1",TRNM_DIRECTORY_NAMES_FIXTURE=str(fixture),TMPDIR=str(fixture))
  if env_extra:env.update(env_extra)
  args=list(map(str,args));r=subprocess.run(args,cwd=root,env=env,capture_output=True,timeout=120)
  row={"name":label,"argv":args,"cwd":str(root),"timeout_seconds":120,"returncode":r.returncode}
  for stream in ("stdout","stderr"):row[stream]=save(output/(label+"."+stream+".raw"),getattr(r,stream))
  report["commands"].append(row);c.require(r.returncode==0,"original qualification command failed: "+label)
  if expected_tests is not None:
   rows=re.findall(rb"^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;",r.stdout,re.M)
   c.require(rows==[tuple(str(v).encode() for v in (expected_tests,0,0,0,0))],"complete original test methods: "+label)
   row["tests_run"]=expected_tests
  return r.stdout
 try:
  version=command("rust-version",[rustc,"--version","--verbose"]).decode()
  c.require("release: 1.95.0\n" in version and "commit-hash: 59807616e1fa2540724bfbac14d7976d7e4a3860\n" in version and "host: x86_64-unknown-linux-gnu\n" in version,"original exact Rust ABI")
  for label,source,count in (("original-wrapper","hia/tests/node_directory_names_wrapper.rs",3),("original-native","hia/tests/node_directory_names_native.rs",11)):
   rs=output/(label+".rs");transformed_fixture(root,source,rs)
   args=[rustc,"--edition=2021","--test","-C","opt-level=1",rs,"-o",output/label]
   if label=="original-native":args+=["-L","native="+str(native_dir),"-l","static=trnm_worker_task_directory"]
   command(label+"-build",args)
   command(label+"-run",[output/label,"--test-threads=1"],count)
  command("worker-adapter-build",[rustc,"--edition=2021","--test","-C","opt-level=1",root/c.RETAINED_PREFIX/"fixtures/adapter_native.rs","-L","native="+str(native_dir),"-l","static=trnm_worker_task_directory","-o",output/"worker-adapter"])
  command("worker-adapter-run",[output/"worker-adapter","--test-threads=1"],6)
  aliases=["-Dtrnm_node_directory_names_step_hia_v1="+c.STEP_SYMBOL,"-Dtrnm_node_directory_names_hia_v1="+c.SYMBOL]
  command("original-step-oracle-build",["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",*aliases,root/"hia/tests/node_directory_names_step.c",native_dir/c.MEMBERS[0],"-o",output/"step-oracle"])
  step=json.loads(command("original-step-oracle-run",[output/"step-oracle"]))
  c.require(step=={"status":"PASS","step_cases":993,"fstat_bytes":144,"name_offset_base":"payload","all_input_and_output_guards":True},"complete original 993-case step oracle")
  command("original-transport-oracle-build",["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",*aliases,root/"hia/tests/node_directory_names_transport.c",native_dir/c.MEMBERS[1],"-o",output/"transport-oracle"])
  transport=json.loads(command("original-transport-oracle-run",[output/"transport-oracle"]))
  c.require(transport=={"status":"PASS","ownership_cases":7,"caller_fd_closed_on_refusal":False},"complete original 7-case transport ownership oracle")
  c.unchanged(context,before);c.require(c.read(rustc)[1]==rust_before,"Rust compiler physical interval")
  c.require(c.read(native_dir/"report.json",maximum=128<<20)[0]==native and c.read(native_dir/"libtrnm_worker_task_directory.a")[0]==archive,"whole native artifact interval")
  report.update(status="PASS_ORIGINAL_LEAF_AND_WORKER_DIRECTORY_FD_CONTROLS",source_after=c.capture(context),
   rust_methods={"original_wrapper":3,"original_native":11,"worker_adapter":6},step_cases=993,transport_ownership_cases=7,
   complete_elves={name:c.read(output/name)[1] for name in ("original-wrapper","original-native","worker-adapter","step-oracle","transport-oracle")})
  return report
 except BaseException:
  report["error"]=traceback.format_exc();raise
 finally:save(output/"report.json",c.encoded(report))

def main():
 parser=argparse.ArgumentParser(description=__doc__);c.add_source_arguments(parser)
 for key in ("native-dir","rust-bin","output"):parser.add_argument("--"+key,required=True,type=Path)
 a=parser.parse_args();r=run(c.arguments_from_cli(a),a.native_dir,a.rust_bin,a.output)
 print(json.dumps({"status":r["status"],"output":str(a.output)}))
if __name__=="__main__":main()
