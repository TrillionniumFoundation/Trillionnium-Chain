"""Actual ordinary Worker subreaper and existing-carrier composition qualification.

Runs the original serial Cargo command gate with its 2400-second execution
budget, retains complete ELF images and every raw stream, and binds the entire
locally materialized source interval. Run with the same UID's physical Worker
qualification slot exclusively; isolated compilation/native construction can
proceed separately. This consumer does not qualify the unchanged shared libc
authority or whole-Worker migration.
"""
import argparse,hashlib,json,os,pathlib,re,subprocess,sys,time,traceback
from hia.platform.worker_subreaper_consumer_v1 import provenance,source_contract
from . import subreaper as sub
from . import coexist as current_coexist
from hia.platform.worker_proc_children_consumer_v1 import publish as child,coexist,qualify as gate
from hia.platform.worker_proc_identity_consumer_v1 import publish as identity

R=pathlib.Path(__file__).resolve().parents[3]

def native_readers(context):
 return current_coexist.verify_existing(*context)

def run(root,head,baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,output,*,target=None):
 assert pathlib.Path(root)==R
 context=(R,head,baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root)
 B=pathlib.Path(output).absolute()
 T=pathlib.Path(target).absolute() if target is not None else B/"cargo-target"
 assert R.resolve()==R and B.resolve()==B and T.resolve()==T
 assert not B.exists() and not B.is_relative_to(R) and not T.is_relative_to(R)
 assert not T.is_symlink() and (not T.exists() or T.is_dir())
 B.mkdir(parents=True)
 report={"schema":"trnm.worker-subreaper-current-profile-ordinary-qualification.v1","status":"FAIL",
  "commands":[],"whole_worker_qualified":False,"old_shared_qualified":False,
  "current_16_scan_two_conversion_controls_required":True,"committed_source_verified":False,
  "cargo_target_directory":str(T),"materialized_root":str(R)}
 try:
  before=native_readers(context)
  names=source_contract.git(R,"ls-files","-z","--cached","--others","--exclude-standard").decode().split("\0")
  names=sorted({n for n in names if n and (R/n).is_file()})
  physical={n:provenance.pin(R/n) for n in names}
  (B/"source-before.json").write_text(json.dumps(physical,sort_keys=True,indent=2)+"\n")
  head=source_contract.git(R,"rev-parse","HEAD")
  env=gate.environment(B,T)
  for key in ("TRNM_WORKER_SUBREAPER_IMAGE","LD_LIBRARY_PATH","RUSTC_BOOTSTRAP"):env.pop(key,None)
  env["CARGO_INCREMENTAL"]="0";original_command=gate.command_runner(B,report,env)
  def command(*args,**kwargs):
   try:return original_command(*args,**kwargs)
   finally:
    if report["commands"]:
     row=report["commands"][-1]
     raw=(B/row["stdout"]["path"]).read_bytes()
     matches=re.findall(rb"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;",raw,re.M)
     if matches:row["actual_all_result_summaries"]=[{"status":v[0].decode(),**{name:int(v[i+1]) for i,name in enumerate(("passed","failed","ignored","measured","filtered"))}} for v in matches]
  command("preflight",["bash","scripts/project-preflight.sh","--dev"],timeout=120)
  tools,pins,versions=gate.compiler_inputs(env,command)
  ordinary="command_runtime_exec::native_subreaper::tests::ordinary_subreaper_keeps_one_image_and_releases_each_result"
  features=["worker-proc-children-candidate","worker-subreaper-candidate"]
  callback="command_runtime_exec::native_subreaper::tests::ordinary_pidfd_callback_matches_selection_and_immutable_image"
  assert len(gate.ADAPTER_TESTS)==16 and len(gate.CONVERSION_TESTS)==2
  required=(*gate.ADAPTER_TESTS,*gate.CONVERSION_TESTS,ordinary,callback)
  report["required_current_tests"]=list(required)
  subenv={"TRNM_WORKER_SUBREAPER_PROFILE":"selfhost"}
  base=[tools["cargo"],"test","--locked","--offline","-p","trnm-worker-agent"]
  for selected in (False,True):
   label="selected" if selected else "default"
   flags=["--features","worker-subreaper-candidate"] if selected else []
   needed=(*gate.ADAPTER_TESTS,*((ordinary,callback) if selected else ()))
   command(label+"-all-targets",[*base,"--all-targets",*flags],extra=subenv if selected else {},cwd=R/"trillionnium",required_passed=needed)
   observed=report["commands"][-1]["rust_execution"]
   assert observed["failed"]==observed["ignored"]==observed["filtered"]==0
   command(label+"-strict-clippy",[tools["cargo"],"clippy","--locked","--offline","-p","trnm-worker-agent","--all-targets",*flags,"--","-D","warnings"],extra=subenv if selected else {},cwd=R/"trillionnium")
  command("dual-all-targets",[*base,"--all-targets","--features",",".join(features)],selected="selfhost",extra=subenv,cwd=R/"trillionnium",required_passed=required)
  totals=report["commands"][-1]["rust_execution"]
  assert totals["failed"]==totals["ignored"]==totals["filtered"]==0
  command("dual-strict-clippy",[tools["cargo"],"clippy","--locked","--offline","-p","trnm-worker-agent","--all-targets","--features",",".join(features),"--","-D","warnings"],selected="selfhost",extra=subenv,cwd=R/"trillionnium")
  def images(label,selected_features,profiles):
   selected_flags=["--features",",".join(selected_features)] if selected_features else []
   argv=[str(tools["cargo"]),"test","--locked","--offline","-p","trnm-worker-agent","--all-targets","--no-run",*selected_flags,"--message-format=json"]
   e={**env,**profiles}
   if "worker-proc-children-candidate" in selected_features:e[gate.PROFILE]="selfhost"
   start=time.monotonic();p=subprocess.run(argv,cwd=R/"trillionnium",env=e,capture_output=True,timeout=900)
   (B/(label+".stdout.raw")).write_bytes(p.stdout);(B/(label+".stderr.raw")).write_bytes(p.stderr)
   row={"name":label,"argv":argv,"timeout_seconds":900,"seconds":time.monotonic()-start,"returncode":p.returncode,"executable_tests":False,"streams":{n:provenance.pin(B/(label+"."+n+".raw")) for n in ("stdout","stderr")}}
   report.setdefault("artifact_builds",[]).append(row);assert p.returncode==0
   image=bytes.fromhex((R/sub.OUTPUTS[1]).read_text().strip())
   archive=bytes.fromhex(child.read_file(R/child.NATIVE/child.HEX).decode())
   code=child.native.elf_object(child.archive_member(archive),child.native.SYMBOL)
   saved=[];directory=B/"images"/label;directory.mkdir(parents=True)
   for line in p.stdout.splitlines():
    message=json.loads(line)
    if message.get("reason")!="compiler-artifact" or message.get("manifest_path")!=str(R/child.CRATE/"Cargo.toml") or not message.get("executable"):continue
    assert sorted(message["features"])==sorted(selected_features)
    path=pathlib.Path(message["executable"]);pin=gate.cargo_identity(path,T)
    raw=path.read_bytes();assert {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}=={k:pin[k] for k in ("bytes","sha256")}
    assert gate.cargo_identity(path,T)==pin
    text=gate.executable_text(raw);is_worker=message["target"]["kind"]==["bin"]
    selected_sub="worker-subreaper-candidate" in selected_features
    selected_child="worker-proc-children-candidate" in selected_features
    assert raw.count(image)==(1 if is_worker and selected_sub else 0)
    offset=gate.symbol_offset(raw,child.native.SYMBOL)
    if is_worker and selected_child:assert offset is not None and text[offset:offset+len(code)]==code and text.count(code)==1
    else:assert offset is None and code not in text
    target=directory/path.name
    with target.open("xb") as f:f.write(raw)
    target.chmod(0o500)
    saved.append({"cargo_artifact":str(path),"cargo_identity":pin,"target":message["target"],"profile":message["profile"],"features":message["features"],"retained":str(target),"identity":provenance.pin(target),"complete_subreaper_image_occurrences":raw.count(image),"child_symbol":child.native.SYMBOL,"child_text_offset":offset,"complete_child_text_occurrences":text.count(code)})
   assert len(saved)==4 and sum(x["target"]["kind"]==["bin"] for x in saved)==2
   row["artifacts"]=saved
  images("default-images",[],{})
  images("selected-images",["worker-subreaper-candidate"],subenv)
  images("dual-images",features,subenv)
  profiles={
   "worker-proc-identity-candidate":"TRNM_WORKER_PROC_IDENTITY_PROFILE",
   "worker-collector-candidate":"TRNM_WORKER_COLLECTOR_PROFILE",
   "worker-pipe-drain-candidate":"TRNM_WORKER_PIPE_DRAIN_PROFILE",
   "worker-pidfd-candidate":"TRNM_WORKER_PIDFD_PROFILE",
   "worker-waitid-candidate":"TRNM_WORKER_WAITID_PROFILE",
   "worker-group-signal-candidate":"TRNM_WORKER_GROUP_SIGNAL_PROFILE"}
  cases=[(n.removeprefix("worker-").removesuffix("-candidate"),[n]) for n in profiles]
  cases.append(("all-six",list(profiles)))
  for label,selected in cases:
   extra={**subenv,**{profiles[n]:"selfhost" for n in selected}}
   command("coexist-"+label,[*base,"--bin","trnm-worker-agent","--features",",".join([*features,*selected]),"command_runtime_exec::"],selected="selfhost",extra=extra,cwd=R/"trillionnium",required_passed=required)
   assert report["commands"][-1]["rust_execution"]["ignored"]==0
  all_features=[*features,*profiles];all_profiles={**subenv,**{v:"selfhost" for v in profiles.values()}}
  command("all-six-strict-clippy",[tools["cargo"],"clippy","--locked","--offline","-p","trnm-worker-agent","--all-targets","--features",",".join(all_features),"--","-D","warnings"],selected="selfhost",extra=all_profiles,cwd=R/"trillionnium")
  images("all-six-images",all_features,all_profiles)
  after=native_readers(context);current={n:provenance.pin(R/n) for n in names}
  assert before==after and current==physical and source_contract.git(R,"rev-parse","HEAD")==head
  assert {n:gate.artifact_identity(p) for n,p in tools.items()}==pins
  (B/"source-after.json").write_text(json.dumps(current,sort_keys=True,indent=2)+"\n")
  for row in report["commands"]:
   for stream in ("stdout","stderr"):
    saved=row[stream];raw=(B/saved["path"]).read_bytes()
    assert {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}=={k:saved[k] for k in ("bytes","sha256")}
  report.update(status="PASS",committed_source_verified=True,source_count=len(names),source_interval_unchanged=True,head=head.decode().strip(),head_unchanged=True,
   default_and_selected_all_targets_qualified=True,dual_feature_all_targets_qualified=True,
   six_individual_and_all_six_filtered_owner_qualified=True,
   ordinary_all_target_denominator=totals,original_2400_second_execution_budget=True,artifact_compile_budget_seconds=900,
   serial_test_threads=1,source_before=before,source_after=after,versions=versions,tools=pins,
   cases=[{"label":label,"features":[*features,*selected],"profiles":{gate.PROFILE:"selfhost",**subenv,**{profiles[n]:"selfhost" for n in selected}}} for label,selected in cases])
 except BaseException as e:report.update(error=repr(e),traceback=traceback.format_exc())
 
 if "physical" in locals():
  try:
   interval={n:provenance.pin(R/n) for n in names}
   (B/"source-after-final.json").write_text(json.dumps(interval,sort_keys=True,indent=2)+"\n")
   if interval!=physical:
    report.update(status="FAIL",source_interval_unchanged=False)
    report["interval_error"]="complete ordinary source identity changed"
  except BaseException as error:
   report.update(status="FAIL",source_interval_unchanged=False,interval_error=repr(error))
 (B/"report.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
 return report

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 for name in ("root","baseline-root","source-parent-root","incoming-root",
              "publication-parent-root","subreaper-root","output"):
  parser.add_argument("--"+name,type=pathlib.Path,required=True)
 parser.add_argument("--head",required=True)
 parser.add_argument("--target-dir",type=pathlib.Path)
 args=parser.parse_args()
 report=run(args.root,args.head,args.baseline_root,args.source_parent_root,
            args.incoming_root,args.publication_parent_root,args.subreaper_root,args.output,
            target=args.target_dir)
 print(json.dumps({"status":report["status"],"commands":len(report["commands"]),
                   "whole_worker_qualified":False,"old_shared_qualified":False}))
 raise SystemExit(0 if report["status"]=="PASS" else 1)

if __name__=="__main__":
 main()
