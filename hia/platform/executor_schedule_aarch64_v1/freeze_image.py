"""Freeze two source-owned image identities from complete native Schedule evidence.

The candidate is written outside the repository. A normal source commit and a
fresh native publication remain necessary before ordinary Cargo selection.
"""
import argparse,json,math,os,re,shutil,stat,struct,subprocess
from collections import Counter
from pathlib import Path
from . import common as c,build as b,image_identity
LOADER="trillionnium/crates/trnm-executor/build_schedule_aarch64_native.rs"
IDENTITY=b.PREFIX+"image_identity.py"

def read_command_receipts(directory,rows,expected):
 """Bind a complete ordered command plan to every original byte stream."""
 directory=Path(directory)
 c.need(directory.is_absolute()and directory.resolve(strict=True)==directory
        and stat.S_ISDIR(directory.lstat().st_mode),"canonical complete command directory")
 c.need(type(expected)is list and expected and type(rows)is list,"nonempty exact native command plan")
 names=[spec["name"]for spec in expected]
 c.need(len(names)==len(set(names))and all(type(n)is str and re.fullmatch("[a-z0-9][a-z0-9-]*",n)for n in names),
        "distinct canonical native command names")
 c.need(len(rows)==len(expected)and all(type(row)is dict for row in rows)
        and [row.get("name")for row in rows]==names,"complete ordered native command roster")
 observed={"directory":str(directory),"directory_state":list(c.physical(directory.lstat())),
           "names":names,"command_directories":{},"files":{},"tools":{}}
 c.need(set(p.name for p in directory.iterdir())==set(names),"complete command directory roster")
 streams={}
 base={"name","argv","cwd","timeout_seconds","environment","returncode","timed_out","elapsed_seconds","stdout","stderr","passed","tool"}
 def identity(value):
  c.need(type(value)is dict and set(value)=={"bytes","sha256"}and type(value["bytes"])is int
         and 0<=value["bytes"]<=256<<20 and type(value["sha256"])is str
         and re.fullmatch("[0-9a-f]{64}",value["sha256"]),"canonical complete command stream identity")
 for row,spec in zip(rows,expected):
  has_input="stdin"in spec
  c.need(set(spec)=={"name","argv","cwd","timeout_seconds","environment","tool"}|({"stdin"}if has_input else set()),
         "complete expected command fields")
  c.need(set(row)==base|({"stdin"}if has_input else set()),"exact actual command fields and stdin presence")
  for key in("argv","cwd","environment","tool"):
   c.need(row[key]==spec[key]and type(row[key])is type(spec[key]),"exact command "+key)
  c.need(type(row["argv"])is list and row["argv"]and all(type(x)is str for x in row["argv"]),
         "complete original command argv")
  c.need(type(row["environment"])is dict and all(type(k)is str and type(v)is str for k,v in row["environment"].items()),
         "complete typed command environment")
  c.need(type(row["timeout_seconds"])is int and row["timeout_seconds"]==spec["timeout_seconds"]>0,
         "original native command budget")
  c.need(type(row["returncode"])is int and row["returncode"]==0 and row["timed_out"]is False
         and row["passed"]is True,"actual native command success")
  elapsed=row["elapsed_seconds"]
  c.need(type(elapsed)in(int,float)and math.isfinite(elapsed)and elapsed>=0,"finite actual command duration")
  tool=row["tool"]
  c.need(type(tool)is dict and set(tool)=={"path","identity"}and type(tool["path"])is str,
         "complete actual command tool identity")
  actual=c.read(Path(tool["path"]))[1]
  c.need(actual==tool["identity"],"actual command executable bytes and physical interval")
  if tool["path"]in observed["tools"]:c.need(observed["tools"][tool["path"]]==actual,"shared tool interval changed")
  observed["tools"][tool["path"]]=actual
  folder=directory/row["name"]
  c.need(folder.resolve(strict=True)==folder and stat.S_ISDIR(folder.lstat().st_mode),"canonical command subdirectory")
  filenames={"stdout.raw","stderr.raw"}|({"stdin.raw"}if has_input else set())
  c.need(set(p.name for p in folder.iterdir())==filenames,"complete original command stream directory")
  observed["command_directories"][row["name"]]={"physical":list(c.physical(folder.lstat())),"names":sorted(filenames)}
  current={}
  for name in sorted(filenames):
   key=name.removesuffix(".raw");identity(row[key]);raw,pin=c.read(folder/name)
   c.need(c.identity(raw)==row[key],"complete retained command stream bytes")
   if key=="stdin":c.need(type(spec["stdin"])is bytes and raw==spec["stdin"],"exact original command input")
   current[key]=raw;observed["files"][str(folder/name)]=pin
  streams[row["name"]]=current
 revalidate_command_receipts(observed)
 return streams,observed

def revalidate_command_receipts(observed):
 directory=Path(observed["directory"])
 c.need(directory.resolve(strict=True)==directory and list(c.physical(directory.lstat()))==observed["directory_state"],
        "command directory interval changed")
 c.need(set(p.name for p in directory.iterdir())==set(observed["names"]),"command directory roster changed")
 for name,row in observed["command_directories"].items():
  path=directory/name
  c.need(path.resolve(strict=True)==path and list(c.physical(path.lstat()))==row["physical"]
         and sorted(p.name for p in path.iterdir())==row["names"],"command subdirectory interval changed")
 for name,row in observed["files"].items():c.need(c.read(Path(name))[1]==row,"complete command stream interval changed")

 for name,row in observed["tools"].items():c.need(c.read(Path(name))[1]==row,"complete command tool interval changed")


def native_command_plan(root,out,result,images):
 """Rebuild the exact producer plan from committed code and actual artifacts."""
 from . import qualify as q
 root=Path(root);out=Path(out)
 c.need(root==c.ROOT==q.ROOT and root.resolve(strict=True)==root,"actual current qualification source root")
 initial=result["command_environment_before"]
 c.need(type(initial)is dict and "PATH"in initial and set(initial)<=set(q.COMMAND_ENV_KEYS)
        and all(type(k)is str and type(v)is str for k,v in initial.items()),"complete initial command environment")
 c.need("TRNM_SCHEDULE_AARCH64_REFERENCE_OBJECT"not in initial,"reference object must be command-owned")
 python=shutil.which("python3",path=initial["PATH"]);cargo=shutil.which("cargo",path=initial["PATH"])
 c.need(python is not None and cargo is not None,"actual original Python and Cargo commands")
 rustc=Path(result["rust_compiler"]["path"])
 c.need(rustc.is_absolute()and c.read(rustc)[1]==result["rust_compiler"]["identity"],"complete original Rust compiler interval")
 resolved=initial.get("RUSTC",shutil.which("rustc",path=initial["PATH"])or"")
 c.need(Path(resolved).absolute()==rustc,"original compiler environment binding")
 sysroot_raw=c.read_file(out/"commands/rustc-sysroot/stdout.raw")
 sysroot=Path(sysroot_raw.decode().strip())
 c.need(sysroot.is_absolute()and sysroot.resolve(strict=True)==sysroot,"actual native compiler sysroot")
 after={**initial,"RUSTC":str(rustc),"LD_LIBRARY_PATH":str((sysroot/"lib").resolve(strict=True))}
 plan=[]
 def add(name,argv,timeout,*,env=None,cwd=None,data=None):
  spec={"name":name,"argv":list(map(str,argv)),"cwd":str(root if cwd is None else cwd),
        "timeout_seconds":timeout,"environment":dict(after if env is None else env)}
  spec["tool"]=q.command_tool(spec["argv"],Path(spec["cwd"]),spec["environment"])
  if data is not None:spec["stdin"]=data
  plan.append(spec)
 add("preflight",["bash","scripts/project-preflight.sh","--dev"],120,env=initial)
 add("whitespace",["git","diff","--check"],120,env=initial)
 add("publication-controls",[python,"-B","-m","unittest","-v",
     "hia.tests.test_executor_schedule_aarch64_publication","hia.tests.test_executor_schedule_aarch64_source"],240,env=initial)
 add("rustc-version",[rustc,"--version","--verbose"],30,env=initial)
 add("rustc-sysroot",[rustc,"--print","sysroot"],30,env={**initial,"RUSTC":str(rustc)})
 library=out/"native"/b.ARCHIVE_NAME;link=["-Wl,-z,relro,-z,now,-z,noexecstack"]
 for label,cc,options in(("c","cc",["-std=c11"]),("cpp","c++",["-std=c++17"])):
  add(label+"-compile",[cc,*options,"-O2","-Wall","-Wextra","-Werror","-fPIE","-pie",
      root/b.PREFIX/"c_consumer.c",library,*link,"-o",out/(label+"-consumer")],120)
 add("rust-compile",[rustc,"--edition=2021","-Dwarnings","-C","opt-level=2",
     "-C","debug-assertions=yes","-C","overflow-checks=yes","-C","relocation-model=pic",
     "-C","link-arg=-pie","-C","link-arg="+link[0],root/b.PREFIX/"rust_consumer.rs",
     "-L","native="+str(library.parent),"-l","static=trnm_executor_schedule_aarch64_v1","-o",out/"rust-consumer"],120)
 def plt(label,image,artifact):
  targets=image["runtime_targets"]
  c.need(set(targets)==set(b.elf_binding.IMPORTS),"complete already validated runtime imports")
  if any(row["route"]!="defined"for row in targets.values()):
   add(label+"-runtime-plt",["objdump","-d","-j",".plt",artifact],60)
 for label in("c","cpp","rust"):plt(label+"-consumer",images[label],out/(label+"-consumer"))
 guard=out/"actual-slice-40"
 add("guard40-compile",["cc","-std=c11","-O2","-Wall","-Wextra","-Werror","-fPIE","-pie",
     root/b.PREFIX/"extent_probe.c",library,*link,"-o",guard],120)
 plt("guard40",images["guard40"],guard)
 add("guard40-execution",[guard],60)
 add("native-object-controls",[python,"-B","-m","unittest","-v","hia.tests.test_executor_schedule_aarch64_elf"],240,
     env={**after,"TRNM_SCHEDULE_AARCH64_REFERENCE_OBJECT":str(out/"native/bounded-reference.o")})
 historical=out/"historical-source";original_work=out/"original-build"
 add("original-compile",[python,"-B","-c",q.ORIGINAL_COMPILE_SCRIPT,historical,original_work,cargo,rustc],900,cwd=historical)
 original_binary=Path(result["original_adapter"]["path"])
 c.need(original_binary.resolve(strict=True)==original_binary and original_binary.is_relative_to(original_work)
        and c.read(original_binary)[1]==result["original_adapter"]["identity"],"complete original Rust adapter artifact")
 originals,rows=q.original_qualification.corpus();cpp_rows=rows[:7]+rows[-40:]
 payload=q.original_qualification.protocol(rows)
 operations=Counter(row[3]for row in originals);strategies=Counter(row[1]for row in originals)
 corpus={"cases":len(rows),**c.identity(payload),"original_comparison_cases":len(originals),
         "operations":dict(operations),"strategies":dict(strategies),
         "refusal_cases":sum(row["status"]!=0 for row in rows),"largest_scratch_bytes":max(row["scratch"]for row in rows),
         "large_transactions":8192}
 c.need(c.encoded(result["native_corpus"])==c.encoded(corpus),"complete actual original input corpus binding")
 c.need(c.read_file(out/"native-request.bin")==payload,"complete actual native request file")
 original_request=b"".join(struct.pack("<Q",len(row["raw"]))+row["raw"]for row in rows[:len(originals)])
 add("original-execution",[original_binary],240,data=original_request)
 for label in("c","rust"):add(label+"-execution",[out/(label+"-consumer")],240,data=payload)
 add("cpp-execution",[out/"cpp-consumer"],120,data=q.original_qualification.protocol(cpp_rows))
 return plan,originals,rows,cpp_rows



def verify_build_commands(native,result,observed):
 """Read every original seven-command build stream without rerunning tools."""
 built=result["build_result"];raw,pin=c.read(native/"result.json")
 c.need(raw==c.encoded(built),"complete original native build report")
 c.need(built["status"]=="EMITTED_AND_VALIDATED_ARM_SCHEDULE_ACTUAL_SLICES_NOT_EXECUTED"
        and built["source_interval_unchanged"]is True
        and built["source_admission"]==result["source_admission"]and built["native"]==result["native"],
        "complete unchanged native build admission")
 observed["files"][str(native/"result.json")]=pin
 obj=native/"schedule.o";archive=native/b.ARCHIVE_NAME
 expected=[
  ("preflight",["bash","scripts/project-preflight.sh","--dev"]),
  ("export",["objcopy","--redefine-sym","f0="+b.SYMBOL,"--keep-global-symbol="+b.SYMBOL,native/"actual-slice.o",obj]),
  ("undefined",["nm","--undefined-only",obj]),
  ("symbols",["nm","--defined-only","--extern-only",obj]),
  ("relocations",["readelf","-rW",obj]),
  ("archive",["ar","crsD",archive,obj]),
  ("members",["ar","t",archive])]
 commands=built["commands"]
 c.need(type(commands)is list and len(commands)==len(expected)and all(type(row)is dict for row in commands)
        and [row.get("name")for row in commands]==[row[0]for row in expected],
        "complete ordered original seven-command build roster")
 outputs={}
 for row,(name,argv)in zip(commands,expected):
  c.need(set(row)=={"name","argv","cwd","timeout","returncode","stdout","stderr"},
         "complete original build command fields")
  c.need(row["argv"]==list(map(str,argv))and row["cwd"]==str(c.ROOT)
         and type(row["timeout"])is int and row["timeout"]==120
         and type(row["returncode"])is int and row["returncode"]==0,"original build command argv, cwd and budget")
  outputs[name]={}
  for stream in("stdout","stderr"):
   identity=row[stream];filename=name+"."+stream+".raw"
   c.need(type(identity)is dict and set(identity)=={"path","bytes","sha256"}and identity["path"]==filename
          and type(identity["bytes"])is int and identity["bytes"]>=0
          and type(identity["sha256"])is str and re.fullmatch("[0-9a-f]{64}",identity["sha256"]),
          "complete canonical original build stream identity")
   data,pin=c.read(native/filename)
   c.need(c.identity(data)=={k:identity[k]for k in("bytes","sha256")},"complete original build stream bytes")
   observed["files"][str(native/filename)]=pin;outputs[name][stream]=data
 c.need(sorted(line.split()[-1]for line in outputs["undefined"]["stdout"].decode().splitlines())==list(b.elf_binding.IMPORTS),
        "complete original build runtime imports")
 c.need([line.split()[-1]for line in outputs["symbols"]["stdout"].decode().splitlines()]==[b.SYMBOL],
        "complete original build sole public symbol")
 c.need(outputs["members"]["stdout"]==b"schedule.o\n","complete original build archive member output")
 revalidate_command_receipts(observed)
 return outputs

def verify_native_commands(root,out,result,images):
 from . import qualify as q
 plan,originals,rows,cpp_rows=native_command_plan(root,out,result,images)
 streams,observed=read_command_receipts(out/"commands",result["commands"],plan)
 def retained(name,expected):
  path=out/name;raw,pin=c.read(path)
  c.need(raw==expected,"complete recomputed original evidence: "+name)
  observed["files"][str(path)]=pin
 c.need(streams["guard40-execution"]["stdout"]==q.boundary_stdout(),"complete actual 40-case boundary output")
 for name,count,field in(("publication-controls",32,"publication_and_source_controls"),
                          ("native-object-controls",15,"native_object_controls")):
  stderr=streams[name]["stderr"]
  c.need(type(result[field])is int and result[field]==count
         and re.search(("(?m)^Ran "+str(count)+" tests? in ").encode(),stderr)is not None
         and b"\nOK\n"in stderr,"complete original executed unittest roster")
 version=streams["rustc-version"]["stdout"].decode()
 c.need(version==result["rust_compiler"]["version"]and "release: 1.95.0\n"in version
        and "host: aarch64-unknown-linux-gnu\n"in version,"complete original Rust version output")
 compiled=json.loads(streams["original-compile"]["stdout"])
 c.need(c.encoded(compiled)==c.encoded(result["original_build"])
        and compiled["executable"]==result["original_adapter"]["path"],"complete original Rust compilation output")
 answers={}
 for label in("c","rust"):
  answers[label]=q.original_qualification.decode_results(streams[label+"-execution"]["stdout"],rows)
  retained(label+"-observations.json",c.encoded(answers[label]))
 c.need([(x["status"],x["output"],x["observed"])for x in answers["c"]]==
        [(x["status"],x["output"],x["observed"])for x in answers["rust"]],"actual C/Rust original results differ")
 cpp=q.original_qualification.decode_results(streams["cpp-execution"]["stdout"],cpp_rows)
 c.need(len(cpp_rows)==47 and type(result["cpp_cases"])is int and result["cpp_cases"]==47,
        "complete original C++ case roster")
 retained("cpp-observations.json",c.encoded(cpp))
 observations,differences=q.original_qualification.compare_original(
   rows[:len(originals)],answers["c"][:len(originals)],streams["original-execution"]["stdout"])
 retained("original-differential.json",c.encoded(observations))
 retained("reader-high-water-differences.json",c.encoded(differences))
 c.need(result["classifications"]==dict(Counter(row["classification"]for row in observations)),
        "complete original differential classification")
 unsafe=sum(bool(row["original_conflicts"])for row in differences)
 c.need(type(result["original_unsafe_group_cases"])is int and result["original_unsafe_group_cases"]==unsafe,
        "complete original reader-high-water observation")
 retained("native-request.bin",q.original_qualification.protocol(rows))
 revalidate_command_receipts(observed)
 return observed


def prepare(qualification,output,compiler,rustfmt):
 c.require_arm()
 path=Path(qualification);raw,report_pin=c.read(path);result=json.loads(raw)
 c.need(c.encoded(result)==raw,"canonical complete native qualification report")
 c.need(result["status"]=="ARM_SCHEDULE_ORIGINAL_CORPUS_AND_ACTUAL_SLICES_PASS",
        "complete actual ARM Schedule qualification")
 c.need((result["core_functions"],result["operations"],result["strategies"],result["actual_consumer_count"],
         result["actual_slice_boundary_cases"])==(57,3,7,3,40),"complete original scheduler and slice obligations")
 corpus=result["native_corpus"]
 c.need(corpus["large_transactions"]==8192 and corpus["largest_scratch_bytes"]>1<<20
        and {int(k)for k in corpus["operations"]}=={0,1,2}
        and {int(k)for k in corpus["strategies"]}==set(range(7)),"complete original corpus domain")
 c.need(result["source_after_equal_before"]is True and result["source_modes_after_equal_before"]is True
        and result["original_source_interval_unchanged"]is True and result["compiler_interval_unchanged"]is True,
        "complete original, current and compiler intervals")
 admission=c.snapshot();c.need(admission==result["source_admission"],"actual unchanged qualification source head")
 c.need(image_identity.STATUS=="UNFROZEN","only the explicit unfrozen image phase")
 native=path.parent/"native";archive=c.read_file(native/b.ARCHIVE_NAME);expected=result["native"]
 b.inspect_archive(archive,expected);object_raw=b.archive_member(archive)
 api=c.load_api();compiler=c.compiler_root(compiler)
 target_pin,_target_lock=api._direct_target_contract("aarch64-unknown-linux-gnu")
 api._direct_target_checkout(target_pin,compiler)
 receipt=json.loads(c.read_file(native/"build-receipt.json"))
 reference_receipt=json.loads(c.read_file(native/"bounded-reference-receipt.json"));core=json.loads(c.read_file(native/"core.json"))
 b.borrowed_extents.verify_emission(c.read_file(native/"actual-slice.o"),receipt,core,
       c.read_file(native/"bounded-reference.o"),reference_receipt,api,compiler)
 b.elf_binding.single_export_adaptation(c.read_file(native/"actual-slice.o"),object_raw,b.SYMBOL)
 c.need(set(result["consumers"])=={"c","cpp","rust"},"all three actual consumers")
 verified_images={}
 for label,row in result["consumers"].items():
  artifact=path.parent/(label+"-consumer")
  c.need(row["path"]==str(artifact) and row["borrowed_span_integrity_checked"]is True,"exact consumer artifact")
  if label in("c","rust"):
   c.need(row["complete_original_corpus"]is True and row["actual_calls"]==corpus["cases"],"complete C/Rust corpus")
  else:
   c.need(row["original_cpp_case_roster_preserved"]is True and row["actual_calls"]==result["cpp_cases"]==47,
          "unchanged original C++ case roster")
  bound=b.elf_binding.bind_schedule(object_raw,artifact,b.SYMBOL)
  c.need(bound==row["image"],"complete retained linked image");verified_images[label]=bound
 guard_bound=b.elf_binding.bind_schedule(object_raw,path.parent/"actual-slice-40",b.SYMBOL)
 c.need(guard_bound==result["guard_image"],"complete retained actual-slice guard image")
 verified_images["guard40"]=guard_bound
 command_observation=verify_native_commands(c.ROOT,path.parent,result,verified_images)
 command_observation["files"][str(path)]=report_pin
 verify_build_commands(native,result,command_observation)
 revalidate_command_receipts(command_observation)
 out=c.fresh_output(output);out.mkdir(parents=True)
 before={name:c.read_file(c.ROOT/name)for name in(IDENTITY,LOADER)}
 source=before[IDENTITY].decode()
 replacements={'STATUS="UNFROZEN"':'STATUS="QUALIFIED_FROM_ACTUAL_ARM_RUST_ORACLE"',
   'ARCHIVE={"bytes":0,"sha256":"UNFROZEN"}':'ARCHIVE='+repr(expected["archive"]),
   'OBJECT={"bytes":0,"sha256":"UNFROZEN"}':'OBJECT='+repr(expected["object"]),
   'QUALIFICATION={"bytes":0,"sha256":"UNFROZEN"}':'QUALIFICATION='+repr(c.identity(raw)),
   'SOURCE_HEAD="UNFROZEN"':'SOURCE_HEAD='+repr(admission["head"])}
 for old,new in replacements.items():
  c.need(source.count(old)==1,"exact image phase preimage");source=source.replace(old,new)
 loader=before[LOADER].decode()
 spans={'const QUALIFIED_ARCHIVE_BYTES: usize = 0;':'const QUALIFIED_ARCHIVE_BYTES: usize = '+str(expected["archive"]["bytes"])+';',
   'const QUALIFIED_ARCHIVE_SHA256: &str = "UNFROZEN";':'const QUALIFIED_ARCHIVE_SHA256: &str = "'+expected["archive"]["sha256"]+'";',
   'const QUALIFIED_OBJECT_BYTES: usize = 0;':'const QUALIFIED_OBJECT_BYTES: usize = '+str(expected["object"]["bytes"])+';',
   'const QUALIFIED_OBJECT_SHA256: &str = "UNFROZEN";':'const QUALIFIED_OBJECT_SHA256: &str = "'+expected["object"]["sha256"]+'";'}
 for old,new in spans.items():
  c.need(loader.count(old)==1,"exact loader image preimage");loader=loader.replace(old,new)
 formatter=Path(rustfmt);formatter_raw,formatter_pin=c.read(formatter)
 argv=[str(formatter),"--edition","2021","--config","skip_children=true","--emit","stdout"]
 process=subprocess.run(argv,input=loader.encode(),capture_output=True,timeout=60)
 (out/"rustfmt.stdout.raw").write_bytes(process.stdout);(out/"rustfmt.stderr.raw").write_bytes(process.stderr)
 c.need(process.returncode==0 and not process.stderr,"actual formatter accepts both image identity edits")
 c.need(c.read(formatter)==(formatter_raw,formatter_pin),"formatter physical interval")
 files={IDENTITY:source.encode(),LOADER:process.stdout}
 for name,data in files.items():
  p=out/"files"/name;p.parent.mkdir(parents=True,exist_ok=True)
  with p.open("xb")as stream:
   stream.write(data);stream.flush();os.fchmod(stream.fileno(),0o644);os.fsync(stream.fileno())
 c.revalidate(admission)
 revalidate_command_receipts(command_observation)
 report={"status":"ACTUAL_ARM_SCHEDULE_IMAGE_TWO_SOURCE_CANDIDATE_NOT_INSTALLED","source_head":admission["head"],
   "qualification":c.identity(raw),"complete_original_command_observation":command_observation,
   "complete_original_command_count":len(result["commands"]),"formatter":{"path":str(formatter),"identity":formatter_pin,
      "argv":argv,"timeout":60,"returncode":process.returncode},
   "products":{name:{"before":c.identity(before[name]),"candidate":c.identity(data)}for name,data in files.items()},
   "ordinary_qualified":False,"profile_co_selection_qualified":False,
   "requires_normal_source_commit_and_fresh_native_publication":True}
 (out/"report.json").write_bytes(c.encoded(report));return report

if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--qualification",required=True,type=Path);p.add_argument("--output",required=True,type=Path)
 p.add_argument("--compiler",required=True,type=Path);p.add_argument("--rustfmt",required=True,type=Path);a=p.parse_args()
 print(json.dumps(prepare(a.qualification,a.output,a.compiler,a.rustfmt)))
