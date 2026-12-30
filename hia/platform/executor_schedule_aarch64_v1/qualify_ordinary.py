"""Qualify the real ordinary Schedule loader and Cargo execution on AArch64."""
from __future__ import annotations
import argparse,json,os,re,shutil,signal,subprocess,time,traceback
from pathlib import Path
from . import common as c,build as native,publish
from .qualify import environment
from .source_roster import SOURCES
ROOT=c.ROOT
FEATURE="hia-schedule-aarch64"
ENVIRONMENT="TRNM_EXECUTOR_SCHEDULE_AARCH64"
PROFILE="aarch64-direct-slices"
LOADED=Path(__file__).read_bytes()

def loader_controls(out,env,rustc,command,report,expected):
 executable=out/"ordinary-loader"
 command("loader-compile",[rustc,"--edition=2021","-Dwarnings","-C","debug-assertions=yes",
         "-C","overflow-checks=yes",ROOT/publish.CRATE/"build.rs","-o",executable],timeout=120)
 fixture=out/"loader-source";fixture.mkdir();baseline={};modes={}
 for name in(*publish.source_names(),*publish.OUTPUTS):
  raw=c.read_file(ROOT/name);path=fixture/name;path.parent.mkdir(parents=True,exist_ok=True)
  mode=(ROOT/name).lstat().st_mode&0o7777;path.write_bytes(raw);path.chmod(mode)
  baseline[name]=raw;modes[name]=mode
 base_env={"HOST":"aarch64-unknown-linux-gnu","TARGET":"aarch64-unknown-linux-gnu",
           "CARGO_MANIFEST_DIR":str(fixture/publish.CRATE),
           "CARGO_FEATURE_HIA_SCHEDULE_AARCH64":"1",ENVIRONMENT:PROFILE}
 controls=[]
 def case(name,error=None,*,changes=None,setup=None,remove=(),extra=None,poisoned=False):
  result_dir=out/(name+"-output");result_dir.mkdir();current={**base_env,"OUT_DIR":str(result_dir)}
  current.update(extra or {})
  for key in remove:current.pop(key,None)
  changes=changes or {}
  try:
   for key,raw in changes.items():(fixture/key).write_bytes(raw)
   if setup:setup()
   if poisoned:(result_dir/native.ARCHIVE_NAME).write_bytes(b"poison")
   command(name,[executable],extra=current,expected_error=error,timeout=60)
   product=result_dir/native.ARCHIVE_NAME
   if error is None:native.inspect_archive(c.read_file(product),expected)
   elif poisoned:c.need(product.read_bytes()==b"poison","loader refusal overwrote existing output")
   else:c.need(not product.exists(),"loader refusal created a native archive")
   controls.append({"name":name,"expected_error":error,"passed":True})
  finally:
   for key,raw in baseline.items():
    path=fixture/key
    if path.is_symlink()or(path.exists()and path.stat().st_nlink!=1):path.unlink()
    if not path.exists()or path.read_bytes()!=raw:path.write_bytes(raw)
    path.chmod(modes[key])
   (fixture/"extra-hardlink").unlink(missing_ok=True)
 case("loader-positive")
 case("loader-profile-without-feature","M06_ARM_PROFILE_REQUIRES_FEATURE",remove=("CARGO_FEATURE_HIA_SCHEDULE_AARCH64",))
 case("loader-feature-without-profile","M06_ARM_FEATURE_REQUIRES_DIRECT_SLICES",remove=(ENVIRONMENT,))
 case("loader-legacy-profile","M06_ARM_FEATURE_REQUIRES_DIRECT_SLICES",extra={ENVIRONMENT:"selfhost"})
 case("loader-feature-value","M06_ARM_FEATURE_VALUE",extra={"CARGO_FEATURE_HIA_SCHEDULE_AARCH64":"2"})
 case("loader-wrong-target","M06_ARM_TARGET_PLATFORM",extra={"TARGET":"x86_64-unknown-linux-gnu"})
 case("loader-wrong-host","M06_ARM_TARGET_PLATFORM",extra={"HOST":"x86_64-unknown-linux-gnu"})
 source=native.PREFIX+"abi.h"
 case("loader-source-change","M06_ARM_SOURCE_MANIFEST",changes={source:baseline[source]+b"\n"})
 case("loader-source-missing","M06_ARM_PATH_METADATA",setup=lambda:(fixture/source).unlink())
 def symlink():(fixture/source).unlink();(fixture/source).symlink_to(ROOT/source)
 case("loader-source-symlink","M06_ARM_LINKED_PATH",setup=symlink)
 case("loader-source-hardlink","M06_ARM_HARDLINKED_SOURCE",setup=lambda:os.link(fixture/source,fixture/"extra-hardlink"))
 manifest,hex_name,binding=publish.NATIVE+publish.MANIFEST,publish.NATIVE+publish.HEX,publish.NATIVE+publish.BINDING
 case("loader-manifest-crlf","M06_ARM_SOURCE_MANIFEST",changes={manifest:baseline[manifest].replace(b"\n",b"\r\n")})
 case("loader-hex-uppercase","M06_ARM_NONCANONICAL_HEX",changes={hex_name:baseline[hex_name].upper()})
 case("loader-hex-trailing","M06_ARM_SOURCE_EXTENT",changes={hex_name:baseline[hex_name]+b"\n"})
 changed=bytearray(bytes.fromhex(baseline[hex_name].decode()));changed[-1]^=1
 case("loader-archive-change","M06_ARM_ARCHIVE_IDENTITY",changes={hex_name:changed.hex().encode()})
 changed_manifest=baseline[manifest].replace(expected["archive"]["sha256"].encode(),c.identity(changed)["sha256"].encode(),1)
 case("loader-archive-manifest-self-consistent","M06_ARM_SOURCE_MANIFEST",
      changes={hex_name:changed.hex().encode(),manifest:changed_manifest})
 case("loader-output-poison","M06_ARM_EXISTING_OUTPUT",poisoned=True)
 case("loader-positive-after-controls")
 c.need(len(controls)==18,"all eighteen original ordinary-loader controls preserved")
 archive=bytes.fromhex(baseline[hex_name].decode());obj=native.archive_member(archive)
 elf,_,_,_=native.elf_binding.object_view(obj,adapted=True,public_name=native.SYMBOL)
 text_offset=elf["sections"][elf["names"].index(".text")][4]
 c.need(archive.count(obj)==1,"unique object body for replacement control")
 altered=bytearray(archive);altered[archive.index(obj)+text_offset]^=1
 fake={"archive":c.identity(altered),"object":c.identity(native.archive_member(altered)),"core_sha256":native.CORE_SHA256}
 source_map=native.capture(fixture,publish.source_names(fixture));source_modes=native.source_modes(fixture,publish.source_names(fixture))
 forged_manifest=publish.manifest_bytes(source_map,bytes(altered),fake,source_modes)
 case("loader-three-products-self-consistent","M06_ARM_SOURCE_OWNED_IMAGE",
      changes={hex_name:altered.hex().encode(),manifest:forged_manifest,binding:publish.binding_bytes(fake)})
 case("loader-binding-extra-line","M06_ARM_BINDING_LINES",changes={binding:baseline[binding]+b"\n"})
 case("loader-source-mode-change","M06_ARM_SOURCE_MANIFEST",
      setup=lambda:(fixture/source).chmod(0o755 if modes[source]==0o644 else 0o644))
 c.need(len(controls)==21,"original eighteen plus three ARM publication controls")
 report["loader_controls"]={"count":len(controls),"original_controls":18,"new_controls":3,
                           "observations":controls,"compiled_script":c.identity(c.read_file(executable))}

def ordinary_consumers(out,command,report,expected,*,bench=False,with_profile=False):
 workspace=ROOT/"trillionnium/Cargo.toml";target=out/"cargo-target"
 obj=native.archive_member(bytes.fromhex(c.read_file(ROOT/publish.NATIVE/publish.HEX).decode()))
 modes=[("default",False,False),("schedule",True,False)]
 profile_module=None;profile_object=None
 if with_profile:
  from hia.platform.executor_profile_aarch64_v1 import publish as pp,build as pb
  required={publish.CRATE+n for n in("build_schedule_native.rs","build_profile_native.rs",
           "build_schedule_aarch64_native.rs","build_profile_aarch64_native.rs")}
  c.need(required<=set(SOURCES)and required<=set(pp.source_names(ROOT)),"combined source rosters must include all four loaders")
  pp.verify_existing(ROOT);profile_module=pb
  profile_object=pb.archive_member(bytes.fromhex(c.read_file(ROOT/pp.NATIVE/pp.HEX).decode()))
  modes=[("default",False,False),("schedule",True,False),("profile",False,True),("combined",True,True)]
 results={}
 typed_tests=("selected_public_operations_execute_native_even_for_empty_domains",
              "reader_high_water_keeps_later_writer_out_of_earlier_reader_group",
              "transaction_indices_preserve_duplicate_ids_and_opaque_payloads")
 for label,schedule,profile in modes:
  feature_names=([FEATURE]if schedule else[])+(["hia-profile-aarch64"]if profile else[])
  features=["--features",",".join(feature_names)]if feature_names else[]
  extra={"CARGO_TARGET_DIR":str(target)}
  if schedule:extra[ENVIRONMENT]=PROFILE
  if profile:extra["TRNM_EXECUTOR_PROFILE_AARCH64"]=PROFILE
  argv=["cargo","test","--locked","--manifest-path",workspace,"-p","trnm-executor",
        "--all-targets","--message-format=json",*features]
  stdout=command(label+"-executor-tests",argv,extra=extra,timeout=1800)
  counts=[int(v)for v in re.findall(rb"test result: ok\. (\d+) passed;",stdout)]
  c.need(counts and sum(counts)>0,"ordinary executor actually ran tests")
  result={"passed_tests":sum(counts),"test_binaries":[],"schedule_selected":schedule,"profile_selected":profile}
  if schedule:
   for name in typed_tests:
    c.need(("test schedule_aarch64_native::tests::"+name+" ... ok").encode()in stdout,"all original typed schedule tests actually ran")
   result["typed_schedule_tests"]=3
  if schedule or profile:
   for line in stdout.splitlines():
    if not line.startswith(b"{"):continue
    event=json.loads(line)
    if event.get("reason")!="compiler-artifact"or not event.get("executable")or event.get("target",{}).get("name")!="trnm_executor":continue
    path=Path(event["executable"])
    c.need(path.resolve()==path and path.is_relative_to(target),"Cargo image belongs to the current actual target")
    row={"path":str(path),**c.identity(c.read_file(path))}
    if schedule:row["schedule_image"]=native.elf_binding.bind_schedule(obj,path,native.SYMBOL,command,label+"-schedule")
    if profile:row["profile_image"]=profile_module.elf_binding.bind_profile(profile_object,path,profile_module.SYMBOL,command,label+"-profile")
    result["test_binaries"].append(row)
   c.need(result["test_binaries"],"actual selected executor image was observed and completely bound")
  command(label+"-executor-clippy",["cargo","clippy","--locked","--manifest-path",workspace,"-p","trnm-executor",
          "--all-targets",*features,"--","-D","warnings"],extra=extra,timeout=1800)
  results[label]=result
 report["ordinary_executor"]=results;report["ordinary_executor_execution_qualified"]=True
 report["profile_co_selection_qualified"]=with_profile
 if bench:
  extra={"CARGO_TARGET_DIR":str(target),ENVIRONMENT:PROFILE}
  dependency_features=["trnm-executor/"+FEATURE]
  if with_profile:extra["TRNM_EXECUTOR_PROFILE_AARCH64"]=PROFILE;dependency_features.append("trnm-executor/hia-profile-aarch64")
  args=["--locked","--manifest-path",workspace,"-p","trnm-bench","--all-targets","--features",",".join(dependency_features)]
  stdout=command("selected-bench-tests",["cargo","test",*args],extra=extra,timeout=1800)
  counts=[int(v)for v in re.findall(rb"test result: ok\. (\d+) passed;",stdout)]
  c.need(counts and sum(counts)>0,"ordinary Bench actually ran tests")
  command("selected-bench-clippy",["cargo","clippy",*args,"--","-D","warnings"],extra=extra,timeout=1800)
  report["ordinary_bench"]={"passed_tests":sum(counts),"dependency_features":dependency_features}
  report["ordinary_bench_execution_qualified"]=True

PROFILE_OUTPUTS=tuple("trillionnium/crates/trnm-executor/native/"+name for name in(
 "executor_profile_aarch64_slices.manifest","executor_profile_aarch64_slices.hex",
 "executor_profile_aarch64_slices_binding.rs"))

def companion_publication(root,head,publisher):
 root=Path(root)
 c.need(root.is_absolute()and root.resolve()==root,"canonical companion publication root")
 names=publisher.source_names(root);outputs=tuple(publisher.OUTPUTS)
 c.need(names==tuple(sorted(set(names)))and set(names)<=set(SOURCES),
        "complete companion execution source closure")
 c.need(outputs==PROFILE_OUTPUTS and not set(outputs)&set(SOURCES),
        "exact three companion outputs without source cycle")
 value=publisher.verify_existing(root,head)
 c.need(tuple(value["sources"])==names and set(value["outputs"])==set(outputs),
        "complete companion publication maps")
 states={}
 for name in outputs:
  raw,state=c.read(root/name)
  c.need(state["mode"]==0o644 and c.identity(raw)==value["outputs"][name],
         "companion publication bytes and mode")
  states[name]=state
 return {"root":str(root),"head":head,"publication":value,"output_states":states}

def run(output,*,bench=False,with_profile=False):
 c.require_arm();c.need(c.read_file(ROOT/native.PREFIX/"qualify_ordinary.py")==LOADED,"loaded ordinary qualifier changed")
 admission=c.snapshot();before=publish.verify_existing(ROOT,admission["head"])
 companion=None;companion_module=None
 if with_profile:
  from hia.platform.executor_profile_aarch64_v1 import publish as companion_module
  companion=companion_publication(ROOT,admission["head"],companion_module)
 out=c.fresh_output(output);out.mkdir(parents=True);(out/"commands").mkdir()
 env=environment();started=time.monotonic()
 report={"schema":"trnm.executor-schedule.aarch64-ordinary-qualification.v1","status":"FAIL",
         "source_admission":admission,"source_before":before,"commands":[],"bench_requested":bench,
         "profile_publication_before":companion,"profile_publication_interval_unchanged":False,
         "profile_co_selection_requested":with_profile,"profile_co_selection_qualified":False,
         "ordinary_executor_execution_qualified":False,"ordinary_bench_execution_qualified":False,
         "whole_executor_crate_native":False,"whole_chain_native":False,"production_activation":False}
 def save():(out/"report.json").write_bytes(c.encoded(report))
 def command(name,argv,*,data=None,extra=None,timeout=600,cwd=ROOT,expected_error=None):
  c.relative(name);directory=out/"commands"/name;directory.mkdir()
  current=env.copy();current.update(extra or {});argv=list(map(str,argv));begin=time.monotonic()
  row={"name":name,"argv":argv,"cwd":str(cwd),"timeout_seconds":timeout,
       "environment":{k:current[k]for k in("RUSTC","RUSTUP_TOOLCHAIN","PATH","LD_LIBRARY_PATH",
       "CARGO_BUILD_JOBS","RUST_TEST_THREADS","CARGO_TARGET_DIR","CARGO_HOME",
       "TRNM_EXECUTOR_SCHEDULE_AARCH64","TRNM_EXECUTOR_PROFILE_AARCH64",
       "CARGO_FEATURE_HIA_SCHEDULE_AARCH64","CARGO_MANIFEST_DIR","OUT_DIR","HOST","TARGET")if k in current}}
  if data is not None:(directory/"stdin.raw").write_bytes(data);row["stdin"]=c.identity(data)
  process=subprocess.Popen(argv,cwd=cwd,env=current,stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL,
                           stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
  timed_out=False
  try:stdout,stderr=process.communicate(data,timeout=timeout)
  except subprocess.TimeoutExpired:
   timed_out=True;os.killpg(process.pid,signal.SIGTERM)
   try:stdout,stderr=process.communicate(timeout=10)
   except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);stdout,stderr=process.communicate(timeout=10)
  except BaseException:
   try:os.killpg(process.pid,signal.SIGKILL)
   except ProcessLookupError:pass
   stdout,stderr=process.communicate(timeout=10)
   for stream,raw in(("stdout",stdout),("stderr",stderr)):(directory/(stream+".raw")).write_bytes(raw)
   raise
  row.update(returncode=process.returncode,timed_out=timed_out,elapsed_seconds=time.monotonic()-begin)
  for stream,raw in(("stdout",stdout),("stderr",stderr)):
   (directory/(stream+".raw")).write_bytes(raw);row[stream]=c.identity(raw)
  row["passed"]=not timed_out and (process.returncode==0 if expected_error is None else
       process.returncode!=0 and expected_error.encode()in stderr+stdout)
  report["commands"].append(row);save();c.need(row["passed"],name+" failed; retain complete original streams")
  return stdout
 try:
  command("preflight",["bash","scripts/project-preflight.sh","--dev"],timeout=120)
  command("whitespace",["git","diff","--check"],timeout=120)
  rustc=Path(env.get("RUSTC",shutil.which("rustc")or"")).absolute();rustc_before=c.read(rustc)
  version=command("rustc-version",[rustc,"--version","--verbose"],timeout=30).decode()
  c.need("release: 1.95.0\n"in version and "host: aarch64-unknown-linux-gnu\n"in version,"native pinned Rust 1.95.0")
  env["RUSTC"]=str(rustc)
  sysroot=Path(command("rustc-sysroot",[rustc,"--print","sysroot"],timeout=30).decode().strip())
  env["LD_LIBRARY_PATH"]=str((sysroot/"lib").resolve(strict=True))
  report["rust_compiler"]={"path":str(rustc),"version":version,"identity":rustc_before[1]}
  expected=before["native"];loader_controls(out,env,rustc,command,report,expected)
  ordinary_consumers(out,command,report,expected,bench=bench,with_profile=with_profile)
  c.need(publish.verify_existing(ROOT,admission["head"])==before,"source/publication changed during ordinary qualification")
  c.need(c.read(rustc)==rustc_before,"Rust compiler physical interval changed")
  c.revalidate(admission);report["source_after_equal_before"]=True
  report["status"]="ARM_SCHEDULE_ORDINARY_EXECUTOR_PASS"
  return report
 except BaseException:
  report["error"]=traceback.format_exc();raise
 finally:
  try:
   c.revalidate(admission)
   if companion_module is not None:
    c.need(companion_publication(ROOT,admission["head"],companion_module)==companion,
           "complete companion publication interval changed")
    report["profile_publication_interval_unchanged"]=True
   report["source_interval_unchanged"]=True
  except BaseException:
   report["source_interval_unchanged"]=False;report["status"]="FAIL";report["source_interval_error"]=traceback.format_exc()
  report["elapsed_seconds"]=time.monotonic()-started;save()
  c.need(report["source_interval_unchanged"],"ordinary source interval changed")

if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",required=True,type=Path)
 p.add_argument("--bench",action="store_true");p.add_argument("--with-profile",action="store_true");a=p.parse_args()
 r=run(a.output,bench=a.bench,with_profile=a.with_profile);print(json.dumps({"status":r["status"],"output":str(a.output)}))
