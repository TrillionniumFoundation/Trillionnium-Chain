"""Qualify supported current native profiles in the original ordinary Worker.

Only the three retained Worker crates are built and tested. All three complete
Worker suites execute for every declared profile; no Node or research target is
part of this controller. Native producer evidence remains a separate input.
"""
from __future__ import annotations
import argparse,json,lzma,os,shutil,sys,time,traceback
from pathlib import Path
from unittest.mock import patch
from . import common
from . import qualification_common_combined4fa as q
from . import check_profiles
from . import parent_combined4fa as parent
def preserve_for_selection(binary,output):
 """Retain the original lossless receipt and an exact regular ELF for selection."""
 retained=q.ack.preserve(binary,output)
 packed=Path(retained["lossless_path"]);raw=packed.with_suffix("")
 q.require(packed.parent==Path(output)/"artifacts" and
           packed.name==retained["original"]["sha256"]+".elf.xz",
           "Lossless artifact receipt does not bind the current output")
 if not raw.exists():
  with lzma.open(packed,"rb") as source,raw.open("xb") as destination:
   shutil.copyfileobj(source,destination,1<<20)
   destination.flush();os.fsync(destination.fileno())
  raw.chmod(0o600)
 q.require(raw.lstat().st_nlink==1 and q.file_identity(raw)==retained["original"]==q.file_identity(binary)
           and q.file_identity(packed)==retained["stored"],
           "Preserved selection ELF or original lossless receipt changed")
 return {**retained,"path":str(raw),"identity":retained["original"]}
def build(commands,cargo,target,env,mode,*,tests=False):
 with patch.object(q.ack,"features",q.features):
  return q.ack.built_artifacts(commands,cargo,target,env,mode,tests=tests)
def needed(inspection):return inspection["journal"]["ack"]["needed"]
def run_mode(commands,cargo,target,base_env,runtime,mode,produced,decision_native,clock_native,rosters,baseline):
 env=q.selected_environment(base_env,mode,target)
 q.retained.rust_tools.check_cargo_context(q.WORKSPACE,env)
 directory=commands.output/mode;directory.mkdir()
 result={"mode":mode,"selected_profiles":{key:env[key] for key,_ in q.SELECTORS.values() if key in env},"suites":{}}
 metadata=[cargo,"metadata","--locked","--offline","--format-version=1","--manifest-path",q.WORKSPACE/"Cargo.toml"]
 if q.features(mode):metadata+=["--features",",".join("trnm-worker-agent/"+name for name in q.features(mode))]
 data=json.loads(commands.run(mode+"-metadata",metadata,env=env,cwd=q.WORKSPACE,timeout=120).stdout)
 q.require(data["workspace_root"]==str(q.WORKSPACE) and data.get("resolve"),"Locked workspace metadata differs")
 result["local_dependency_roster"]=q.decisions.local_dependency_roster(data)
 binaries,_=build(commands,cargo,target,env,mode)
 worker=binaries["trnm-worker-agent"]
 result["worker"]=q.inspect(worker,produced,decision_native,clock_native,mode,"ordinary")
 result["preserved_worker"]=preserve_for_selection(worker,commands.output)
 result["ordinary_build_epoch"]=q.final_selection.capture_worker_ordinary_build(
   q.ROOT,result,str(worker),result["preserved_worker"],commands.records)
 tests,scripts=build(commands,cargo,target,env,mode,tests=True)
 result["cargo_test_worker"]=q.inspect(worker,produced,decision_native,clock_native,mode,"ordinary")
 result["preserved_test_worker"]=preserve_for_selection(worker,commands.output)
 worker_identity=q.file_identity(worker)
 actual_images={str(worker):worker_identity}
 if baseline is not None:
  for label in ("worker","cargo_test_worker"):
   q.require(needed(result[label])==needed(baseline[label]),"Native selection introduced another dynamic dependency")
 for suite in q.SUITES:
  binary=tests[suite];before=q.file_identity(binary)
  actual_images[str(binary)]=before
  role="unit-test" if suite=="trnm-worker-agent" else "integration"
  inspection=q.inspect(binary,produced,decision_native,clock_native,mode,role)
  roster=q.retained.test_roster(commands,mode+"-"+suite,binary,runtime)
  q.require(roster==q.expected_fresh_roster(mode,suite,rosters[suite]),"Exact complete Worker test roster changed")
  if baseline is not None:
   q.require(needed(inspection)==needed(baseline["suites"][suite]["inspection"]),"Test executable added a dynamic dependency")
  # The unchanged helper records all original test lines plus the paired Log
  # observations. It performs no filter, retry, deadline or thread-count edit.
  execution=q.log.execute_suite(commands,mode+"-"+suite,binary,runtime,roster)
  q.require(q.file_identity(binary)==before and q.file_identity(worker)==worker_identity,"Actual Worker/test ELF changed")
  result["suites"][suite]={"roster":roster,"inspection":inspection,"execution":execution,"filtered":False,
                           "preserved":preserve_for_selection(binary,commands.output)}
  q.save(directory/(suite+"-suite.json"),result["suites"][suite])
 clippy=[cargo,"clippy","--locked","--offline","--manifest-path",q.WORKSPACE/"Cargo.toml",
         "-p","trnm-worker-agent","-p","trnm-worker-task-state-boundary","-p","trnm-types",
         "--target-dir",target,"--all-targets"]
 if q.features(mode):clippy+=["--features",",".join("trnm-worker-agent/"+name for name in q.features(mode))]
 observed=commands.run(mode+"-strict-clippy",[*clippy,"--","-D","warnings"],env=env,cwd=q.WORKSPACE,succeeds=False)
 result["strict_clippy"]={"status":"PASS" if observed.returncode==0 else "FAIL","exit_code":observed.returncode}
 result["status"]="PASS" if result["strict_clippy"]["status"]=="PASS" and all(
  row["execution"]["status"]=="PASS" for row in result["suites"].values()) else "FAIL"
 q.require(all(q.file_identity(Path(name))==wanted for name,wanted in actual_images.items()),
           "Actual Worker/test images changed during the completed profile")
 result["actual_image_identities"]=actual_images
 result["actual_worker_path"]=str(worker)
 result["actual_test_paths"]={name:str(value) for name,value in tests.items()}
 result["build_scripts"]=[{"path":str(value),"identity":q.file_identity(value)} for value in scripts]
 result["worker_pipe_selection"]=q.final_selection.audit_worker_mode(
   q.ROOT,result,commands.records,parent.source.fresh_native_refs())
 q.save(directory/"result.json",result)
 q.retained.rust_tools.check_cargo_context(q.WORKSPACE,env)
 return result,scripts
def branch_comparison(profiles):
 baseline=profiles["default"]["suites"]["trnm-worker-agent"]["execution"]["log_branch_observations"]
 q.require(set(baseline)==q.log.EXPECTED_OBSERVATIONS,"Default paired Log branch roster differs")
 rows={}
 for mode,profile in profiles.items():
  observed=profile["suites"]["trnm-worker-agent"]["execution"]["log_branch_observations"]
  rows[mode]={"observed_cases":sorted(observed),"exact_original_observations":observed==baseline}
 return {"status":"PASS" if all(row["exact_original_observations"] for row in rows.values()) else "FAIL",
         "original_observed_cases":sorted(baseline),"profiles":rows}
def qualify(output,targets,produced,decision_native,clock_native,base,baseline_path,baseline_sha,
            source_admission,source_admission_sha,pipe_static,pipe_static_sha):
 parent.source.configure(source_admission,source_admission_sha,pipe_static,pipe_static_sha)
 paths=[Path(p).absolute() for p in (output,targets,produced,decision_native,clock_native,baseline_path)]
 output,targets,produced,decision_native,clock_native,baseline_path=paths
 for p in paths:
  q.require(p.parent.resolve()==p.parent and not p.is_symlink() and not p.is_relative_to(q.ROOT),
            "Qualification outputs/evidence must be canonical external paths")
 q.require(not output.exists() and not targets.exists() and output!=targets,"Fresh output and target roots required")
 parent.preflight_parent_contract(q.ROOT,base,baseline_path,baseline_sha)
 output.mkdir(mode=0o700);targets.mkdir(mode=0o700)
 commands=q.Commands(output);started=time.monotonic()
 result={"schema":"trnm.fixed4fa.worker-qualification.v1","status":"FAIL","profiles":{},
  "output":str(output),"targets":str(targets),"native_producer_root":str(produced),"parent":base,
  "whole_worker_native":False,"whole_node_native":False,"whole_chain_native":False,
  "production_activation":False,"package_retirement_accepted":False,"private_profiles_advertised":False,
  "node_or_research_targets_executed":0,"original_deadlines_and_parallel_tests_unchanged":True}
 native_before=None
 try:
  commands.run("project-original-preflight",["bash","scripts/project-preflight.sh","--dev"],timeout=180)
  cargo,base_env,runtime=q.fixed_toolchain(commands,output)
  q.save(output/"runtime-environment.json",{k:runtime[k] for k in ("PATH","TMPDIR") if k in runtime})
  _,rosters,baseline_identity,parent_binding=parent.verify_parent(q.ROOT,baseline_path,baseline_sha,base,q)
  q.save(output/"remote-parent-binding.json",parent_binding)
  result["parent_baseline_binding"]={"path":str(output/"remote-parent-binding.json"),"identity":q.file_identity(output/"remote-parent-binding.json")}
  result["baseline_report"]={"path":str(baseline_path),"identity":baseline_identity}
  result["original_source_binding"]=parent.source_preservation(commands,base,q)
  result["fresh_worker_pipe_native_refs"]=parent.source.fresh_native_refs()
  result["native_production"]=q.production_contract(produced)
  result["decisions_inputs"]=q.decisions.native_inputs(decision_native)
  result["clock_inputs"]=q.decisions.clock_inputs(clock_native)
  native_before=q.combined_native_snapshot(produced,decision_native,clock_native);q.save(output/"native-before.json",native_before)
  boundary_check=commands.run("audit-path-format-selfhost-u32-mock",
    [sys.executable,"-B","-m","unittest","hia.tests.test_worker_audit_path_format_boundary","-v"],env=base_env,timeout=120)
  boundary_output=boundary_check.stdout+boundary_check.stderr
  q.require(b"Ran 1 test in " in boundary_output and b"\nOK\n" in boundary_output,
            "The Selfhost u32 refusal fixture did not execute its actual nonempty test roster")
  result["audit_path_format_boundary_mock"]={"status":"PASS","fixture_kind":"mock-native-selfhost-u32-boundary",
    "native_hia_executed":False,"tests":1,"calls":10,"return_contract":"Selfhost f0(readbuf,mutbuf,mutbuf)->u32",
    "command_directory":commands.records[-1]["directory"]}
  baseline=None;scripts=[]
  for mode in q.MODES:
   mode_target=targets/mode
   profile,actual_scripts=run_mode(commands,cargo,mode_target,base_env,runtime,mode,
     produced,decision_native,clock_native,rosters,baseline)
   result["profiles"][mode]=profile
   if mode=="default":baseline=profile
   if mode=="all-current":scripts=actual_scripts
   q.require(q.combined_native_snapshot(produced,decision_native,clock_native)==native_before,"Native source images changed during Worker execution")
  q.require(len(scripts)==1,"One actual combined boundary build script required")
  result["branch_comparisons"]=branch_comparison(result["profiles"])
  q.save(output/"branch-comparisons.json",result["branch_comparisons"])
  with patch.object(check_profiles,"q",q):
   result["configuration_controls"]=check_profiles.configuration_controls(
     commands,cargo,targets,base_env,scripts[0],produced,result["profiles"])
   result["elf_controls"]=check_profiles.elf_controls(
     commands,produced,decision_native,clock_native,result["profiles"]["all-current"])
  fmt=commands.run("original-workspace-rustfmt",
    [cargo,"fmt","--manifest-path",q.WORKSPACE/"Cargo.toml","--all","--","--check"],
    env=base_env,cwd=q.WORKSPACE,succeeds=False,timeout=180)
  result["workspace_rustfmt"]={"status":"PASS" if fmt.returncode==0 else "FAIL","exit_code":fmt.returncode}
  final_images={name:wanted for profile in result["profiles"].values()
                for name,wanted in profile["actual_image_identities"].items()}
  q.require(len(final_images)==36 and all(q.file_identity(Path(name))==wanted
            for name,wanted in final_images.items()),"Actual qualification images changed during final controls")
  result["all_actual_worker_and_test_images_unchanged"]=True
  q.save(output/"actual-images-after-controls.json",final_images)
  first_images={profile["ordinary_build_epoch"]["image"]["path"]:
                profile["ordinary_build_epoch"]["image"]["identity"] for profile in result["profiles"].values()}
  q.require(len(first_images)==9 and all(q.file_identity(Path(name))==wanted
            for name,wanted in first_images.items()),"First ordinary Cargo images changed during final controls")
  result["all_first_ordinary_build_images_unchanged"]=True
  q.save(output/"first-ordinary-build-images-after-controls.json",first_images)
  executions=[row["execution"] for profile in result["profiles"].values() for row in profile["suites"].values()]
  result["complete_suite_executions"]=len(executions)
  result["actual_rust_tests"]=sum(row["passed"] for row in executions)
  result["all_nine_profiles_and_twenty_seven_complete_suites_executed"]=len(executions)==27 and all(
    row["complete_roster_executed"] and row["status"]=="PASS" for row in executions)
  result["status"]="PASS" if all(profile["status"]=="PASS" for profile in result["profiles"].values()) and \
    result["branch_comparisons"]["status"]=="PASS" and result["workspace_rustfmt"]["status"]=="PASS" else "FAIL"
 except BaseException as error:
  result["error"]={"type":type(error).__name__,"message":str(error)}
  common.write(output/"failure.txt",traceback.format_exc().encode())
  raise
 finally:
  after=q.sources();q.save(output/"source-after.json",after)
  result["source_unchanged"]=after==commands.expected
  if native_before is not None:
   native_after=q.combined_native_snapshot(produced,decision_native,clock_native)
   q.save(output/"native-after.json",native_after);result["native_inputs_unchanged"]=native_before==native_after
  else:result["native_inputs_unchanged"]=False
  if not result["source_unchanged"] or not result["native_inputs_unchanged"]:result["status"]="FAIL"
  result["commands"]=commands.records;result["elapsed_seconds"]=time.monotonic()-started
  q.save(output/"commands.json",commands.records);q.save(output/"result.json",result)
 q.require(result["status"]=="PASS","Current ordinary Worker qualification did not pass")
 return result
def main():
 parser=argparse.ArgumentParser(description=__doc__)
 for name in ("output","targets","produced","decisions-native","clock-native","baseline-report",
              "source-admission","worker-pipe-static-result"):
  parser.add_argument("--"+name,required=True,type=Path)
 parser.add_argument("--parent",required=True);parser.add_argument("--baseline-report-sha256",required=True)
 parser.add_argument("--source-admission-sha256",required=True)
 parser.add_argument("--worker-pipe-static-result-sha256",required=True)
 args=parser.parse_args()
 result=qualify(args.output,args.targets,args.produced,args.decisions_native,args.clock_native,
                args.parent,args.baseline_report,args.baseline_report_sha256,
                args.source_admission,args.source_admission_sha256,
                args.worker_pipe_static_result,args.worker_pipe_static_result_sha256)
 print(json.dumps({"status":result["status"],"profiles":len(result["profiles"]),
   "actual_rust_tests":result["actual_rust_tests"],"whole_worker_native":False},sort_keys=True))
if __name__=="__main__":main()
