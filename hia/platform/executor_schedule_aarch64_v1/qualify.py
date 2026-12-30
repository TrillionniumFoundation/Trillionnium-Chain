"""Run the original Schedule corpus and actual-slice ABI on native Linux AArch64."""
from __future__ import annotations
import argparse
from collections import Counter
import json,os,re,shutil,signal,struct,subprocess,time,traceback
from pathlib import Path
from . import common as c,build as native
from hia.platform.executor_schedule_native_v1 import qualify as original_qualification
from hia.tools import qualify_executor_original as original
ROOT=c.ROOT
LOADED=Path(__file__).read_bytes()
COMMAND_ENV_KEYS=("RUSTC","RUSTUP_TOOLCHAIN","PATH","LD_LIBRARY_PATH",
 "CARGO_BUILD_JOBS","RUST_TEST_THREADS","CARGO_TARGET_DIR","CARGO_HOME",
 "TRNM_EXECUTOR_SCHEDULE_AARCH64","TRNM_EXECUTOR_PROFILE_AARCH64",
 "CARGO_FEATURE_HIA_SCHEDULE_AARCH64","CARGO_MANIFEST_DIR","OUT_DIR","HOST","TARGET",
 "TRNM_SCHEDULE_AARCH64_REFERENCE_OBJECT")
ORIGINAL_COMPILE_SCRIPT=("import json,pathlib,sys; from hia.tools import qualify_executor_original as q; "
          "e,a=q.compile_original(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]),sys.argv[3],sys.argv[4]); "
          "print(json.dumps({'executable':str(e),'libraries':a},sort_keys=True))")

def command_tool(argv,cwd,env):
 """Resolve the actual executable with the command's own PATH and cwd."""
 name=str(argv[0]);cwd=Path(cwd)
 if "/"in name:candidates=[Path(name)if Path(name).is_absolute()else cwd/name]
 else:candidates=[(Path(part)if Path(part).is_absolute()else cwd/part)/name for part in env["PATH"].split(os.pathsep)]
 selected=next((path for path in candidates if path.is_file()and os.access(path,os.X_OK)),None)
 c.need(selected is not None,"actual command executable missing")
 selected=selected.resolve(strict=True);_raw,pin=c.read(selected)
 c.need(pin["mode"]&0o111,"actual executable permission required")
 return {"path":str(selected),"identity":pin}

def environment():
 env=original_qualification.environment()
 env.pop("TRNM_SCHEDULE_AARCH64_REFERENCE_OBJECT",None)
 for key in list(env):
  if key.startswith("GIT_"):env.pop(key)
 env.update(PYTHONPATH=str(ROOT),PYTHONDONTWRITEBYTECODE="1",PYTHONNOUSERSITE="1",
            GIT_NO_REPLACE_OBJECTS="1",GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0",GIT_TERMINAL_PROMPT="0")
 return env

def boundary_stdout():
 rows=([("extent",0x80000001)]*3+[("nonempty-null",0x80000002)]*3+
       [("address-wrap",0x80000003)]*3+[("overlap",0x80000004)]*15+
       [("adjacent",1)]*6+[("empty",1)]*6+[("isize-max-address-check",0x80000003)]*3+[("all-empty",1)])
 c.need(len(rows)==40,"complete actual-slice case roster")
 return ("".join(f"case {i:02d} {name} status {code}\n"for i,(name,code)in enumerate(rows,1))+
         "SCHEDULE_ACTUAL_SLICES_40_PASS\n").encode()

def run(output,*,compiler):
 c.require_arm()
 c.need(c.read_file(ROOT/native.PREFIX/"qualify.py")==LOADED,"loaded Schedule qualifier changed")
 c.need(original_qualification.ROOT==ROOT and original_qualification.native.ROOT==ROOT,
        "unchanged original helper must come from the actual source root")
 admission=c.snapshot();compiler=c.compiler_root(compiler);compiler_before=c.git_state(compiler)
 out=c.fresh_output(output);out.mkdir(parents=True);(out/"commands").mkdir()
 env=environment();started=time.monotonic()
 report={"schema":"trnm.executor-schedule.aarch64-native-qualification.v1","status":"FAIL",
         "source_admission":admission,"compiler_before":compiler_before,"commands":[],
         "ordinary_executor_execution_qualified":False,"ordinary_bench_execution_qualified":False,
         "profile_co_selection_qualified":False,"whole_executor_crate_native":False,
         "whole_chain_native":False,"production_activation":False,"core_functions":57,
         "required_ordinary_loader_controls":18,
         "command_environment_before":{k:env[k]for k in COMMAND_ENV_KEYS if k in env}}
 def save(): (out/"report.json").write_bytes(c.encoded(report))
 def command(name,argv,*,data=None,extra=None,timeout=600,cwd=ROOT,expected_error=None):
  c.relative(name);directory=out/"commands"/name;directory.mkdir()
  current=env.copy();current.update(extra or {});argv=list(map(str,argv));begin=time.monotonic()
  row={"name":name,"argv":argv,"cwd":str(cwd),"timeout_seconds":timeout,
       "environment":{k:current[k]for k in COMMAND_ENV_KEYS if k in current}}
  row["tool"]=command_tool(argv,cwd,current)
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
  try:tool_unchanged=command_tool(argv,cwd,current)==row["tool"]
  except (OSError,ValueError):tool_unchanged=False
  row["passed"]=tool_unchanged and not timed_out and (process.returncode==0 if expected_error is None else
       process.returncode!=0 and expected_error.encode()in stderr+stdout)
  report["commands"].append(row);save();c.need(row["passed"],name+" failed; retain complete original streams")
  return stdout
 try:
  command("preflight",["bash","scripts/project-preflight.sh","--dev"],timeout=120)
  command("whitespace",["git","diff","--check"],timeout=120)
  command("publication-controls",[shutil.which("python3",path=env["PATH"]),"-B","-m","unittest","-v",
          "hia.tests.test_executor_schedule_aarch64_publication",
          "hia.tests.test_executor_schedule_aarch64_source"],timeout=240)
  publication_stderr=c.read_file(out/"commands/publication-controls/stderr.raw")
  c.need(re.search(rb"(?m)^Ran 32 tests? in ",publication_stderr)is not None and b"\nOK\n"in publication_stderr,
         "all twenty-six publication and six source controls must actually run")
  report["publication_and_source_controls"]=32
  rustc=Path(env.get("RUSTC",shutil.which("rustc",path=env["PATH"])or"")).absolute()
  rustc_body,rustc_before=c.read(rustc)
  version=command("rustc-version",[rustc,"--version","--verbose"],timeout=30).decode()
  c.need("release: 1.95.0\n"in version and "host: aarch64-unknown-linux-gnu\n"in version,
         "original pinned Rust 1.95.0 native AArch64 required")
  env["RUSTC"]=str(rustc)
  sysroot=Path(command("rustc-sysroot",[rustc,"--print","sysroot"],timeout=30).decode().strip())
  env["LD_LIBRARY_PATH"]=str((sysroot/"lib").resolve(strict=True))
  report["rust_compiler"]={"path":str(rustc),"version":version,"identity":rustc_before}
  built=native.build(out/"native",compiler);report["build_result"]=built;report["native"]=built["native"]
  c.need(built["source_admission"]==admission,"builder and qualifier must use the same actual source interval")
  library=out/"native"/native.ARCHIVE_NAME;archive=c.read_file(library)
  native.inspect_archive(archive,built["native"]);object_raw=native.archive_member(archive)
  link=["-Wl,-z,relro,-z,now,-z,noexecstack"]
  consumers={}
  for label,cc,options in(("c","cc",["-std=c11"]),("cpp","c++",["-std=c++17"])):
   executable=out/(label+"-consumer")
   command(label+"-compile",[cc,*options,"-O2","-Wall","-Wextra","-Werror","-fPIE","-pie",
           ROOT/native.PREFIX/"c_consumer.c",library,*link,"-o",executable],timeout=120)
   consumers[label]=executable
  executable=out/"rust-consumer"
  command("rust-compile",[rustc,"--edition=2021","-Dwarnings","-C","opt-level=2",
          "-C","debug-assertions=yes","-C","overflow-checks=yes","-C","relocation-model=pic",
          "-C","link-arg=-pie","-C","link-arg="+link[0],ROOT/native.PREFIX/"rust_consumer.rs",
          "-L","native="+str(library.parent),"-l","static=trnm_executor_schedule_aarch64_v1","-o",executable],timeout=120)
  consumers["rust"]=executable
  images={}
  for label,path in consumers.items():
   images[label]={"path":str(path),"image":native.elf_binding.bind_schedule(
       object_raw,path,native.SYMBOL,command,label+"-consumer")}
  report["consumers"]=images;report["actual_consumer_count"]=3
  guard=out/"actual-slice-40"
  command("guard40-compile",["cc","-std=c11","-O2","-Wall","-Wextra","-Werror","-fPIE","-pie",
          ROOT/native.PREFIX/"extent_probe.c",library,*link,"-o",guard],timeout=120)
  report["guard_image"]=native.elf_binding.bind_schedule(object_raw,guard,native.SYMBOL,command,"guard40")
  c.need(command("guard40-execution",[guard],timeout=60)==boundary_stdout(),"all actual slice boundary results")
  report["actual_slice_boundary_cases"]=40
  controls=command("native-object-controls",[shutil.which("python3",path=env["PATH"]),"-B","-m","unittest","-v",
           "hia.tests.test_executor_schedule_aarch64_elf"],
           extra={"TRNM_SCHEDULE_AARCH64_REFERENCE_OBJECT":str(out/"native"/"bounded-reference.o")},timeout=240)
  unittest_stderr=c.read_file(out/"commands/native-object-controls/stderr.raw")
  c.need(re.search(rb"(?m)^Ran 15 tests? in ",unittest_stderr)is not None and b"\nOK\n"in unittest_stderr,
         "all fifteen original-object data controls must actually run")
  report["native_object_controls"]=15
  historical=out/"historical-source"
  report["historical_original"]=original_qualification.historical_view(historical);save()
  historical_before={name:c.read(historical/name)[1]for name in report["historical_original"]["materialized_source_map"]}
  original_work=out/"original-build";original_work.mkdir()
  script=ORIGINAL_COMPILE_SCRIPT
  compiled=command("original-compile",[shutil.which("python3",path=env["PATH"]),"-B","-c",script,
                   historical,original_work,shutil.which("cargo",path=env["PATH"]),rustc],timeout=900,cwd=historical)
  original_build=json.loads(compiled);report["original_build"]=original_build
  original_binary=Path(original_build["executable"]);original_before=c.read(original_binary)
  c.need(original_binary.resolve()==original_binary and original_binary.is_relative_to(original_work),
         "original adapter must be the actual owned build output")
  report["original_adapter"]={"path":str(original_binary),"identity":original_before[1]}
  originals,rows=original_qualification.corpus()
  operations=Counter(row[3]for row in originals);strategies=Counter(row[1]for row in originals)
  c.need(set(operations)=={0,1,2} and set(strategies)==set(range(7)),"all three original operations and seven strategies")
  large=[r for r in rows if r["class"]=="large-arena-original-comparison"]
  c.need(len(large)==1 and large[0]["count"]==8192 and large[0]["used"]>1<<20,
         "original 8192-transaction schedule beyond fixed one-MiB span")
  payload=original_qualification.protocol(rows);(out/"native-request.bin").write_bytes(payload)
  report["native_corpus"]={"cases":len(rows),**c.identity(payload),"original_comparison_cases":len(originals),
          "operations":dict(operations),"strategies":dict(strategies),
          "refusal_cases":sum(row["status"]!=0 for row in rows),
          "largest_scratch_bytes":max(row["scratch"]for row in rows),"large_transactions":8192}
  report["operations"]=3;report["strategies"]=7
  original_request=b"".join(struct.pack("<Q",len(row["raw"]))+row["raw"]for row in rows[:len(originals)])
  original_output=command("original-execution",[original_binary],data=original_request,timeout=240)
  answers={}
  for label in("c","rust"):
   response=command(label+"-execution",[consumers[label]],data=payload,timeout=240)
   observed=original_qualification.decode_results(response,rows);answers[label]=observed
   (out/(label+"-observations.json")).write_bytes(c.encoded(observed))
   images[label].update(actual_calls=len(rows),complete_original_corpus=True,borrowed_span_integrity_checked=True)
  c.need([(x["status"],x["output"],x["observed"])for x in answers["c"]]==
         [(x["status"],x["output"],x["observed"])for x in answers["rust"]],"actual C/Rust results differ")
  cpp_rows=rows[:7]+rows[-40:]
  response=command("cpp-execution",[consumers["cpp"]],data=original_qualification.protocol(cpp_rows),timeout=120)
  cpp_answers=original_qualification.decode_results(response,cpp_rows)
  (out/"cpp-observations.json").write_bytes(c.encoded(cpp_answers))
  images["cpp"].update(actual_calls=len(cpp_rows),complete_original_corpus=False,original_cpp_case_roster_preserved=True,
                       borrowed_span_integrity_checked=True)
  report["cpp_cases"]=len(cpp_rows)
  observations,differences=original_qualification.compare_original(
          rows[:len(originals)],answers["c"][:len(originals)],original_output)
  (out/"original-differential.json").write_bytes(c.encoded(observations))
  (out/"reader-high-water-differences.json").write_bytes(c.encoded(differences))
  report["classifications"]=dict(Counter(row["classification"]for row in observations))
  report["original_unsafe_group_cases"]=sum(bool(row["original_conflicts"])for row in differences)
  report["native_abi_execution_qualified"]=True
  c.need({name:c.read(historical/name)[1]for name in historical_before}==historical_before,
         "complete historical Cargo input physical interval changed")
  c.need(c.read(original_binary)==original_before,"original adapter changed")
  for label,path in consumers.items():
   c.need(native.elf_binding.bind_schedule(object_raw,path,native.SYMBOL)==images[label]["image"],"consumer image changed")
  c.need(native.elf_binding.bind_schedule(object_raw,guard,native.SYMBOL)==report["guard_image"],"guard image changed")
  c.need(c.read(rustc)==(rustc_body,rustc_before),"Rust compiler physical interval changed")
  for row in report["commands"]:
   c.need(command_tool(row["argv"],Path(row["cwd"]),row["environment"])==row["tool"],
          "complete command executable physical interval changed")
  c.revalidate(admission);c.need(c.git_state(compiler)==compiler_before,"HIA compiler Git interval changed")
  report.update(source_after_equal_before=True,source_modes_after_equal_before=True,
                original_source_interval_unchanged=True,compiler_interval_unchanged=True)
  report["status"]="ARM_SCHEDULE_ORIGINAL_CORPUS_AND_ACTUAL_SLICES_PASS"
  return report
 except BaseException:
  report["error"]=traceback.format_exc();raise
 finally:
  try:c.revalidate(admission);report["source_interval_unchanged"]=True
  except BaseException:
   report["source_interval_unchanged"]=False;report["status"]="FAIL";report["source_interval_error"]=traceback.format_exc()
  report["elapsed_seconds"]=time.monotonic()-started;save()
  c.need(report["source_interval_unchanged"],"current Schedule source interval changed")

if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",type=Path,required=True);p.add_argument("--compiler",type=Path,required=True);a=p.parse_args()
 r=run(a.output,compiler=a.compiler);print(json.dumps({"status":r["status"],"output":str(a.output)}))
