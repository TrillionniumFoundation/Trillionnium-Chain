"""Prepare source-owned image pins from a complete actual ARM qualification.

This writes only a fresh external two-source candidate. Normal source commit,
fresh native requalification and publication are separate required stages.
"""
import argparse,json,os,re,subprocess
from pathlib import Path
from . import common as c,build as b,image_identity
LOADER="trillionnium/crates/trnm-executor/build_profile_aarch64_native.rs"
IDENTITY=b.PREFIX+"image_identity.py"
def command_streams(qualification,rows):
 """Read the complete successful command record and every original stream."""
 c.need(isinstance(rows,list)and rows,"nonempty complete qualification command roster")
 names=[];observations=[]
 for row in rows:
  name=row.get("name")
  command_name(name)
  c.need(name not in names,"unique canonical qualification command name")
  names.append(name)
  c.need(row.get("returncode")==0 and row.get("timed_out",False)is False,
         "all actual qualification commands succeeded")
  folder=Path(qualification)/"commands"/name
  c.need(c.read_file(folder/"command.json")==c.encoded(row),"complete original command record")
  streams=("stdout","stderr","stdin")if "stdin"in row else("stdout","stderr")
  c.need({p.name for p in folder.iterdir()}=={"command.json",*(s+".raw"for s in streams)},
         "complete original command file roster")
  actual={}
  for stream in streams:
   observed=c.identity(c.read_file(folder/(stream+".raw")))
   c.need(observed==row[stream],"complete original command stream: "+stream)
   actual[stream]=observed
  observations.append({"name":name,"streams":actual})
 return observations

def command_name(name):
 c.need(type(name)is str and re.fullmatch(r"[0-9]{3}-[A-Za-z0-9_.+\-]+",name)is not None,
        "unique canonical qualification command name")
 return name

def expected_commands(output,base,types,dependencies,images,guard_image):
 """Build the complete original command contract without emitting or running a product."""
 from . import qualify as q,original_oracle as oracle
 out=Path(output);archive=out/"native"/b.ARCHIVE_NAME
 c.need(out.is_absolute()and out.resolve()==out,"canonical qualification output")
 c.need(type(base)is dict and type(base.get("RUSTC"))is str and Path(base["RUSTC"]).is_absolute(),
        "explicit original Rust compiler")
 c.need(set(base)<=set(q.EXECUTION_ENVIRONMENT_KEYS)and q.execution_environment(base)==base,
        "exact non-secret base execution environment")
 consumers=("c11-O0","c++17-O0","c11-O2","c++17-O2","rust-O0","rust-O3")
 c.need(set(images)==set(consumers),"all six original consumer image roles")
 result=[]
 def add(label,argv,*,timeout=120,input=None,changes=None):
  name=command_name(f"{len(result)+1:03d}-{label}")
  row={"name":name,"argv":list(map(str,argv)),"cwd":str(c.ROOT),"timeout":timeout,
       "environment":dict(base,**(changes or {}))}
  if input is not None:row["stdin"]=c.identity(input)
  result.append(row)
 def plt(label,path,image):
  targets=image["runtime_targets"]
  c.need(set(targets)==set(b.elf_binding.IMPORTS),"complete image runtime import roles")
  if any(row["route"]!="defined"for row in targets.values()):
   add(label+"-runtime-plt",["objdump","-d","-j",".plt",path],timeout=60)
 add("preflight",["bash","scripts/project-preflight.sh","--dev"])
 add("rustc",[base["RUSTC"],"-vV"])
 add("original-types",["cargo","build","--locked","--offline","--manifest-path",
     "trillionnium/Cargo.toml","-p","trnm-types","--lib","--message-format=json"],
     timeout=600,changes={"CARGO_TARGET_DIR":str(out/"cargo-target"),"CARGO_BUILD_JOBS":"2"})
 for name,opt,assertions,overflow in oracle.CONFIGS:
  argv=[base["RUSTC"],"--edition=2021","-Dwarnings","--check-cfg=cfg(profile_actual)","--check-cfg=cfg(test)",
       "-C","opt-level="+opt,"-C","debug-assertions="+assertions,"-C","overflow-checks="+overflow,
       c.ROOT/b.PREFIX/"oracle.rs","--extern","trnm_types="+str(types)]
  for directory in dependencies:argv+=["-L","dependency="+directory]
  argv+=["-o",out/("original-"+name)]
  add("compile-original-"+name,argv,timeout=240,
      changes={"TRNM_EXECUTOR_SOURCE":str(out/"original-owner/lib.rs")})
 values=q.profiles();rows=q.cases(values)
 original_input="".join(f"{metric:x} "+" ".join(f"{word:016x}"for word in words)+"\n"
                     for words in values for metric in range(50)).encode()
 for name,_,_,_ in oracle.CONFIGS:
  add("actual-original-"+name,[out/("original-"+name)],input=original_input,timeout=240)
 planned=q.compile_consumers(out,archive,add,base)
 c.need(tuple(planned)==consumers,"six retained consumer compile roles")
 for label,path in planned.items():
  plt(label,path,images[label])
  for start in range(0,len(rows),16000):
   add(label+f"-{start:06d}",[path],input=q.request(rows[start:start+16000]),timeout=240)
 stages=((q.U64,3,1),(q.U64,q.U64,4),(1,q.U64,3),
         (0x633db7805e7b0042,0x0b3ec0778c0e0c34,0xbe2e5d8161a9cd09))
 typed_profiles=[]
 for stages_row in stages:
  words=[0]*17;words[12],words[14],words[16]=stages_row;typed_profiles.append(words)
 typed_input="".join("31 "+" ".join(f"{word:016x}"for word in words)+"\n"for words in typed_profiles).encode()
 add("actual-arm-original-typed-entropy",[out/"original-release"],input=typed_input,timeout=240)
 native_report=c.identity(c.read_file(out/"native/result.json"))
 typed_report=c.identity(c.read_file(out/"typed-original-entropy.json"))
 add("archive-and-source-controls",["/usr/bin/python3","-B","-m","unittest",
     "hia.tests.test_executor_profile_aarch64_native","-v"],timeout=240,changes={
     "TRNM_EXECUTOR_PROFILE_ARCHIVE":str(archive),
     "TRNM_EXECUTOR_PROFILE_CONTROL_OUTPUT":str(out/"typed-controls"),
     "TRNM_EXECUTOR_ARM_PROFILE_BUILD_REPORT":str(out/"native/result.json"),
     "TRNM_EXECUTOR_ARM_PROFILE_BUILD_REPORT_SHA256":native_report["sha256"],
     "TRNM_EXECUTOR_ARM_PROFILE_TYPED_ORIGINAL":str(out/"typed-original-entropy.json"),
     "TRNM_EXECUTOR_ARM_PROFILE_TYPED_ORIGINAL_SHA256":typed_report["sha256"]})
 extent=out/"actual-slice-boundaries"
 add("compile-actual-slice-boundaries",["cc","-std=c11","-O2","-Wall","-Wextra","-Werror","-fPIE","-pie",
     c.ROOT/b.PREFIX/"extent_probe.c",archive,"-Wl,-z,relro,-z,now,-z,noexecstack","-o",extent])
 plt("actual-slice-boundaries",extent,guard_image)
 add("run-actual-slice-boundaries",[extent],timeout=240)
 return result

def validate_command_plan(rows,expected):
 c.need(type(rows)is list and type(expected)is list and expected,
        "complete nonempty expected qualification command contract")
 c.need([row.get("name")for row in rows]==[row["name"]for row in expected],
        "complete ordered qualification command roster")
 for row,want in zip(rows,expected):
  command_name(row["name"])
  keys={"name","argv","cwd","timeout","returncode","stdout","stderr"}
  if "stdin"in want:keys.add("stdin")
  c.need(set(row)==keys,"exact successful qualification command fields")
  c.need(type(row["returncode"])is int and row["returncode"]==0,
         "all actual qualification commands succeeded")
  c.need(type(row["timeout"])is int,"literal original command budget")
  for field in("name","argv","cwd","timeout"):
   c.need(row[field]==want[field],"original qualification command differs: "+field)
  c.need(("stdin"in row)==("stdin"in want),"original command input presence")
  if "stdin"in want:c.need(row["stdin"]==want["stdin"],"original command input corpus differs")

def execution_records(output,result,expected):
 """Read every execution record and independently resolve its exact executable."""
 from . import qualify as q
 out=Path(output);names=[row["name"]for row in expected]
 c.need({p.name for p in(out/"commands").iterdir()}==set(names),
        "complete qualification command directory roster")
 c.need({p.name for p in(out/"execution-records").iterdir()}=={n+".json"for n in names},
        "complete execution record directory roster")
 records=result.get("execution_records")
 c.need(type(records)is list and [row.get("name")for row in records]==names,
        "complete ordered execution record roster")
 observed=[]
 for declared,want in zip(records,expected):
  c.need(set(declared)=={"name","bytes","sha256"},"exact execution receipt identity")
  raw=c.read_file(out/"execution-records"/(want["name"]+".json"))
  c.need(c.identity(raw)=={k:declared[k]for k in("bytes","sha256")},"actual execution receipt bytes")
  value=json.loads(raw)
  c.need(set(value)=={"schema","name","argv","cwd","timeout","environment","tool_before",
                     "tool_after","original_record","command_succeeded"},"complete execution receipt fields")
  c.need(value["schema"]=="trnm.executor-profile.aarch64-command-execution.v1"
         and value["command_succeeded"]is True,"actual successful command receipt")
  for field in("name","argv","cwd","timeout","environment"):
   c.need(value[field]==want[field],"actual command execution differs: "+field)
  command_raw=c.read_file(out/"commands"/want["name"]/"command.json")
  c.need(value["original_record"]==c.identity(command_raw),"complete original command record identity")
  actual=q.executable_identity(want["argv"][0],want["environment"],Path(want["cwd"]))
  c.need(actual==value["tool_before"]==value["tool_after"],"actual executable complete physical interval")
  observed.append({"name":want["name"],"receipt":c.identity(raw),"tool":actual})
 return observed

def original_inputs(output,result):
 """Validate the actual retained original owner and reconstruct Cargo link inputs from raw output."""
 from . import original_oracle as oracle
 out=Path(output);declared=result["original"];old=declared["original"]
 c.need(old["commit"]==oracle.COMMIT and old["whole_original_owner_included"]is True
        and old["source"]==str(out/"original-owner/lib.rs"),"genuine original owner role")
 tree=c.git(c.ROOT,"rev-parse",oracle.COMMIT+"^{tree}").decode().strip()
 c.need(old["tree"]==tree,"genuine original owner tree")
 files={}
 for row in c.git(c.ROOT,"ls-tree","-rz",oracle.COMMIT,"--",oracle.PREFIX).split(b"\0"):
  if not row:continue
  meta,name=row.split(b"\t",1);mode,kind,oid=meta.decode().split();name=name.decode()
  c.need(mode=="100644"and kind=="blob"and name.startswith(oracle.PREFIX),"original owner tree entries")
  if not name.endswith(".rs"):continue
  relative=c.relative(name[len(oracle.PREFIX):]);path=out/"original-owner"/relative
  raw,pin=c.read(path)
  import hashlib
  c.need(pin["mode"]==0o644 and hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==oid,
         "actual original Git bytes/mode")
  files[name]={"git_blob":oid,**c.identity(raw)}
 c.need(files==old["files"],"complete original source roster")
 stdout=c.read_file(out/"commands/003-original-types/stdout.raw")
 events=[json.loads(line)for line in stdout.splitlines()if line.startswith(b"{")]
 artifacts=[row for row in events if row.get("reason")=="compiler-artifact"]
 types=[Path(name)for row in artifacts if row.get("target",{}).get("name")=="trnm_types"
        for name in row.get("filenames",[])if name.endswith(".rlib")]
 c.need(len(types)==1,"one actual original Cargo types artifact")
 dependencies={str(Path(name).parent)for row in artifacts for name in row.get("filenames",[])}
 dependencies.add(str(types[0].parent));dependencies.add(str(out/"cargo-target/debug/deps"))
 for directory in dependencies:
  path=Path(directory)
  c.need(path.is_dir()and path.resolve()==path and path.is_relative_to(out/"cargo-target"),
         "actual original Cargo dependency containment")
 c.need(oracle.cargo_identity(types[0],out/"cargo-target")==declared["cargo_types"],
        "complete original Cargo dependency identity")
 c.need(sorted(dependencies)==declared["actual_dependency_directories"],"complete Cargo dependency roster")
 c.need(set(declared["oracles"])=={row[0]for row in oracle.CONFIGS},"all four original configurations")
 for name,opt,assertions,overflow in oracle.CONFIGS:
  path=out/("original-"+name)
  c.need(declared["oracles"][name]=={"path":str(path),**c.identity(c.read_file(path)),
       "opt_level":opt,"debug_assertions":assertions,"overflow_checks":overflow},
       "actual original oracle configuration/image")
 return types[0],sorted(dependencies)

def native_command_streams(output,result):
 native=Path(output)/"native";raw=c.read_file(native/"result.json");value=json.loads(raw)
 c.need(value["status"]=="EMITTED_AND_VALIDATED_ARM_PROFILE_ACTUAL_SLICES_NOT_EXECUTED"
        and value["source_interval_unchanged"]is True and value["source_admission"]==result["source_admission"]
        and value["native"]==result["native"],"complete actual native build receipt")
 obj=native/"profile.o";archive=native/b.ARCHIVE_NAME
 expected=[
  ("preflight",["bash","scripts/project-preflight.sh","--dev"]),
  ("export",["objcopy","--redefine-sym","f0="+b.SYMBOL,"--keep-global-symbol="+b.SYMBOL,native/"actual-slice.o",obj]),
  ("undefined",["nm","--undefined-only",obj]),
  ("symbols",["nm","--defined-only","--extern-only",obj]),
  ("relocations",["readelf","-rW",obj]),
  ("archive",["ar","crsD",archive,obj]),
  ("members",["ar","t",archive])]
 rows=value["commands"]
 c.need(type(rows)is list and [r.get("name")for r in rows]==[name for name,_ in expected],
        "complete ordered native build command roster")
 wanted_files=set()
 for row,(name,argv)in zip(rows,expected):
  c.need(set(row)=={"name","argv","cwd","timeout","returncode","stdout","stderr"}
         and row["argv"]==list(map(str,argv))and row["cwd"]==str(c.ROOT)
         and type(row["timeout"])is int and row["timeout"]==120
         and type(row["returncode"])is int and row["returncode"]==0,
         "exact actual native build command")
  for stream in("stdout","stderr"):
   filename=name+"."+stream+".raw";wanted_files.add(filename)
   c.need(row[stream]=={"path":filename,**c.identity(c.read_file(native/filename))},
          "complete native build command stream")
 c.need({p.name for p in native.iterdir()if p.name.endswith((".stdout.raw",".stderr.raw"))}==wanted_files,
        "complete native build stream roster")
 return {"report":c.identity(raw),"commands":len(rows)}


def method_observations(output,result,expected):
 """Re-read the real four oracle and six consumer streams and compare every original method."""
 import gzip,io
 from . import qualify as q,original_oracle as oracle
 out=Path(output);values=q.profiles();rows=q.cases(values)
 by_label={row["name"][4:]:row for row in expected}
 def stream(label,name="stdout"):
  return c.read_file(out/"commands"/by_label[label]["name"]/(name+".raw"))
 originals={name:q.parse_original(stream("actual-original-"+name),len(values)*50)
            for name,_,_,_ in oracle.CONFIGS}
 c.need(originals["debug"]==originals["release-checked"]
        and originals["release"]==originals["debug-wrapping"],
        "actual original checked/wrapping configuration equivalence")
 wanted=c.encoded({"profiles":values,"observations":originals})
 compressed=c.read_file(out/"original-observations.json.gz")
 with gzip.GzipFile(fileobj=io.BytesIO(compressed))as reader:
  c.need(reader.read(len(wanted)+1)==wanted,"complete original observation archive")
 expected_answers=[]
 for row in rows:
  if "profile"in row:
   name="debug"if row["policy"]else"release"
   answer=originals[name][row["profile"]*50+row["metric"]]
   c.need(answer[0]==q.status(row["input"],row["output"],row["scratch"]),
          "original oracle and frame overflow status")
   expected_answers.append(answer)
  else:
   code=q.status(row["input"],row["output"],row["scratch"])
   expected_answers.append((code,None)if code else originals["debug"][49])
 c.need(result["profiles"]==len(values)and result["methods"]==50
        and result["original_configurations"]==4 and result["actual_consumer_count"]==6
        and result["total_native_calls"]==len(rows)*6,"complete real public-method denominator")
 consumers=("c11-O0","c++17-O0","c11-O2","c++17-O2","rust-O0","rust-O3")
 for label in consumers:
  observed=[]
  for start in range(0,len(rows),16000):
   observed.extend(q.parse_reply(stream(label+f"-{start:06d}"),rows[start:start+16000]))
  c.need(observed==expected_answers,"complete actual "+label+" original comparison")
  c.need(c.read_file(out/(label+"-differences.json"))==c.encoded([]),"complete empty differential")
  row=result["consumers"][label]
  c.need(row["actual_calls"]==len(rows)and row["public_method_cases"]==len(values)*100
         and row["frame_capacity_alignment_controls"]==len(rows)-len(values)*100
         and row["checked_overflow_rejections"]==sum(code==6 for code,_ in observed)
         and row["byte_exact_original_comparison"]is True,"complete actual consumer counters")
 typed=q.parse_original(stream("actual-arm-original-typed-entropy"),4)
 c.need(all(code==0 and type(value)is int for code,value in typed),"actual ARM typed entropy values")
 stages=((q.U64,3,1),(q.U64,q.U64,4),(1,q.U64,3),
         (0x633db7805e7b0042,0x0b3ec0778c0e0c34,0xbe2e5d8161a9cd09))
 typed_expected={"schema":"trnm.profile.arm-original-typed-observations.v1","stages":stages,
        "values":[value for _,value in typed],"machine":result["original_math_environment"]["machine"],
        "original":result["original"]["oracles"]["release"],
        "request":by_label["actual-arm-original-typed-entropy"]["stdin"],
        "stdout":c.identity(stream("actual-arm-original-typed-entropy"))}
 c.need(c.read_file(out/"typed-original-entropy.json")==c.encoded(typed_expected),
        "complete true ARM typed observation record")
 controls=stream("archive-and-source-controls","stderr")
 c.need(re.search(rb"(?m)^Ran 8 tests in ",controls)is not None
        and re.search(rb"(?m)^OK$",controls)is not None and b"skipped"not in controls,
        "all eight actual archive/source controls and three typed bridge methods")
 c.need(stream("run-actual-slice-boundaries")==b"PROFILE_ACTUAL_SLICES_40_PASS\n",
        "all forty actual-slice guard results")
 rust=stream("rustc").decode()
 c.need("release: 1.95.0\n"in rust and "host: aarch64-unknown-linux-gnu\n"in rust,
        "actual original Rust 1.95.0 native AArch64")
 c.need(q.original_math_environment()==result["original_math_environment"],
        "actual original libc/logarithm environment interval")
 return {"profiles":len(values),"methods":50,"configurations":4,"consumers":6,
         "complete_native_calls":len(rows)*6,"actual_slice_boundary_cases":40,
         "original_observations":c.identity(wanted)}


def prepare(qualification,output,compiler,rustfmt):
 c.require_arm()
 path=Path(qualification);raw=c.read_file(path);result=json.loads(raw)
 c.need(result["status"]=="ARM_PROFILE_50_ORIGINAL_METHODS_AND_ACTUAL_SLICES_PASS","actual complete ARM qualification")
 c.need((result["methods"],result["original_configurations"],result["actual_consumer_count"],
         result["source_archive_control_methods"],result["typed_bridge_tests"],result["actual_slice_boundary_cases"])==(50,4,6,8,3,40),"complete original and actual-slice obligations")
 c.need(result["source_after_equal_before"]is True and result["source_modes_after_equal_before"]is True,"complete source interval")
 admission=c.snapshot();c.need(admission==result["source_admission"],"actual unchanged qualification source head")
 c.need(image_identity.STATUS=="UNFROZEN","only the explicit unfrozen image phase")
 native=path.parent/"native";archive=c.read_file(native/b.ARCHIVE_NAME)
 expected=result["native"];b.inspect_archive(archive,expected)
 compiler=c.compiler_root(compiler);api=c.compiler_api(compiler,b.borrowed_extents.TARGET)
 receipt=json.loads(c.read_file(native/"build-receipt.json"));reference_receipt=json.loads(c.read_file(native/"bounded-reference-receipt.json"));core=json.loads(c.read_file(native/"core.json"))
 b.borrowed_extents.verify_emission(c.read_file(native/"actual-slice.o"),receipt,core,c.read_file(native/"bounded-reference.o"),reference_receipt,api,compiler)
 b.elf_binding.single_export_adaptation(c.read_file(native/"actual-slice.o"),b.archive_member(archive),b.SYMBOL)
 c.need(set(result["consumers"])=={"c11-O0","c++17-O0","c11-O2","c++17-O2","rust-O0","rust-O3"},"all six original consumers")
 images={}
 for label,row in result["consumers"].items():
  c.need(row["byte_exact_original_comparison"]is True and row["actual_calls"]>0,"complete actual original comparisons")
  artifact=path.parent/label;observed=b.elf_binding.bind_profile(b.archive_member(archive),artifact,b.SYMBOL)
  c.need(observed==row["image"],"complete retained linked image")
  images[label]=observed
 guard_image=b.elf_binding.bind_profile(b.archive_member(archive),path.parent/"actual-slice-boundaries",b.SYMBOL)
 c.need(guard_image==result["actual_slice_boundary_image"],"complete retained forty-case image")
 types,dependencies=original_inputs(path.parent,result)
 plan=expected_commands(path.parent,result["execution_environment"],types,dependencies,images,guard_image)
 validate_command_plan(result["commands"],plan)
 stream_receipts=command_streams(path.parent,result["commands"])
 execution_receipts=execution_records(path.parent,result,plan)
 native_receipt=native_command_streams(path.parent,result)
 comparisons=method_observations(path.parent,result,plan)
 out=c.fresh_output(output);out.mkdir(parents=True)
 before={name:c.read_file(c.ROOT/name)for name in(IDENTITY,LOADER)}
 source=before[IDENTITY].decode()
 replacements={
  'STATUS="UNFROZEN"':'STATUS="QUALIFIED_FROM_ACTUAL_ARM_RUST_ORACLE"',
  'ARCHIVE={"bytes":0,"sha256":"UNFROZEN"}':'ARCHIVE='+repr(expected["archive"]),
  'OBJECT={"bytes":0,"sha256":"UNFROZEN"}':'OBJECT='+repr(expected["object"]),
  'QUALIFICATION={"bytes":0,"sha256":"UNFROZEN"}':'QUALIFICATION='+repr(c.identity(raw)),
  'SOURCE_HEAD="UNFROZEN"':'SOURCE_HEAD='+repr(admission["head"])}
 for old,new in replacements.items():c.need(source.count(old)==1,"exact image phase preimage");source=source.replace(old,new)
 loader=before[LOADER].decode()
 spans={
  'const QUALIFIED_ARCHIVE_BYTES: usize = 0;':'const QUALIFIED_ARCHIVE_BYTES: usize = '+str(expected["archive"]["bytes"])+';',
  'const QUALIFIED_ARCHIVE_SHA256: &str = "UNFROZEN";':'const QUALIFIED_ARCHIVE_SHA256: &str = "'+expected["archive"]["sha256"]+'";',
  'const QUALIFIED_OBJECT_BYTES: usize = 0;':'const QUALIFIED_OBJECT_BYTES: usize = '+str(expected["object"]["bytes"])+';',
  'const QUALIFIED_OBJECT_SHA256: &str = "UNFROZEN";':'const QUALIFIED_OBJECT_SHA256: &str = "'+expected["object"]["sha256"]+'";'}
 for old,new in spans.items():c.need(loader.count(old)==1,"exact loader identity preimage");loader=loader.replace(old,new)
 formatter=Path(rustfmt);formatter_raw,formatter_pin=c.read(formatter)
 process=subprocess.run([str(formatter),"--edition","2021","--config","skip_children=true","--emit","stdout"],input=loader.encode(),capture_output=True,timeout=60)
 (out/"rustfmt.stdout.raw").write_bytes(process.stdout);(out/"rustfmt.stderr.raw").write_bytes(process.stderr)
 c.need(process.returncode==0 and not process.stderr,"actual formatter must accept the finite source candidate")
 c.need(c.read(formatter)==(formatter_raw,formatter_pin),"formatter complete physical interval")
 files={IDENTITY:source.encode(),LOADER:process.stdout}
 for name,data in files.items():
  p=out/"files"/name;p.parent.mkdir(parents=True,exist_ok=True)
  with p.open("xb")as stream:stream.write(data);stream.flush();os.fchmod(stream.fileno(),0o644);os.fsync(stream.fileno())
 c.revalidate(admission)
 report={"status":"ACTUAL_ARM_IMAGE_TWO_SOURCE_CANDIDATE_NOT_INSTALLED","source_head":admission["head"],
         "qualification":c.identity(raw),"complete_command_streams":stream_receipts,"complete_execution_records":execution_receipts,"native_commands":native_receipt,"original_comparisons":comparisons,"formatter":{"path":str(formatter),"identity":formatter_pin,"argv":[str(formatter),"--edition","2021","--config","skip_children=true","--emit","stdout"],"timeout":60,"returncode":process.returncode},"products":{name:{"before":c.identity(before[name]),"candidate":c.identity(data)}for name,data in files.items()},
         "ordinary_qualified":False,"schedule_co_selection_qualified":False,"requires_normal_source_commit_and_fresh_native_publication":True}
 (out/"report.json").write_bytes(c.encoded(report));return report
if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--qualification",required=True,type=Path);p.add_argument("--output",required=True,type=Path);p.add_argument("--compiler",required=True,type=Path);p.add_argument("--rustfmt",required=True,type=Path);a=p.parse_args()
 print(json.dumps(prepare(a.qualification,a.output,a.compiler,a.rustfmt)))
