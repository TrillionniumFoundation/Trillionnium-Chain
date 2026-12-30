"""Actual native ARM default, directory and child+directory Worker qualification.

The original 16 scans, two typed conversions, two directory selection methods,
all-targets commands, strict Clippy, six complete ELFs and command budgets are
retained. New current source admission is distinct from the external 16-method
candidate suite. Bounded-read/subreaper activation is outside this qualification.
"""
from __future__ import annotations
import argparse,json,os,platform,re,subprocess,sys,traceback,types
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
PREFIX="hia/platform/worker_task_directory_aarch64_consumer_v1/"
FEATURE="worker-task-directory-candidate"
PROFILE="TRNM_WORKER_TASK_DIRECTORY_PROFILE"
NEW_TESTS=("command_runtime_exec::unix::descendant_owner::task_directory_tests::task_directory_native_is_selected_in_the_actual_complete_scan",
"command_runtime_exec::unix::descendant_owner::task_directory_tests::task_directory_expired_deadline_keeps_the_original_error_and_releases_fd")

def own_publisher(root,head):
 root=Path(root);path=root/PREFIX/"publish.py"
 if root!=ROOT or Path(__file__).resolve()!=root/PREFIX/"qualify_ordinary.py" or path.resolve()!=path:raise ValueError("actual committed ordinary source path")
 raw=path.read_bytes()
 env={k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
 env.update(GIT_NO_REPLACE_OBJECTS="1",GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0",GIT_TERMINAL_PROMPT="0")
 p=subprocess.run(["git","--no-replace-objects","--no-lazy-fetch","-C",str(root),"show",head+":"+PREFIX+"publish.py"],env=env,capture_output=True,timeout=120)
 if p.returncode or p.stderr or p.stdout!=raw:raise ValueError("committed own ordinary publisher")
 module=types.ModuleType("_current_arm_directory_ordinary_publisher");module.__file__=str(path)
 exec(compile(raw,str(path),"exec",dont_inherit=True),module.__dict__)
 c=module.own_contract(root,head);c.committed(root,head,PREFIX+"qualify_ordinary.py")
 return module,c

def artifact(command_name,args,env,cwd,output,c):
 exception=None
 try:p=subprocess.run(list(map(str,args)),cwd=cwd,env=env,capture_output=True,timeout=900);rc,out,err=p.returncode,p.stdout,p.stderr
 except subprocess.TimeoutExpired as e:rc,out,err=None,e.stdout or b"",e.stderr or b"";exception="TimeoutExpired"
 except OSError as e:rc,out,err=None,b"",str(e).encode();exception=type(e).__name__
 return {"name":command_name,"argv":list(map(str,args)),"cwd":str(cwd),"timeout_seconds":900,"returncode":rc,"exception":exception,
         "stdout":c.save(output/(command_name+".stdout.raw"),out),"stderr":c.save(output/(command_name+".stderr.raw"),err)},out

def loader_controls(c,gate,root,head,executable,output,command,target,*,child):
 names=c.SOURCES+c.OUTPUTS;original={name:c.read(root/name)[0] for name in names}
 held=gate.cargo_identity(executable,target);role="child" if child else "directory";hex_name,manifest,binding=c.OUTPUT_GROUPS[role]
 source_cases=({"source":c.CRATE+"src/command_runtime_exec.rs",
 "source-binding":"hia/platform/worker_proc_children_consumer_v1/binding.rs",
 "source-adapter":c.CRATE+"src/command_runtime_proc_children_hia.rs",
 "source-tests":c.CRATE+"src/command_runtime_proc_children_tests.rs",
 "source-coexist-producer":"hia/platform/worker_proc_children_consumer_v1/coexist.py",
 "source-coexist-tests":"hia/tests/test_worker_proc_children_coexist.py"} if child else {
 "source-owner":c.CRATE+"src/command_runtime_exec.rs",
 "source-adapter":c.CRATE+"src/command_runtime_task_directory_aarch64_hia.rs",
 "source-representation":c.PREFIX+"directory.rs",
 "source-step":c.NATIVE_PREFIX+"segmented_step.hepta",
 "source-transport":c.NATIVE_PREFIX+"linux_aarch64.S",
 "source-tests":c.PREFIX+"test_source.py"})
 cases=(("accepted",*source_cases,"crlf","uppercase-hex","hex-whitespace","archive-byte","self-consistent-archive","hardlink","symlink","missing-source","missing-row","trailing-row","wrong-host","wrong-target","wrong-endian","wrong-width") if child else
 ("accepted",*source_cases,"manifest-byte","manifest-trailing","archive-byte","hex-whitespace","uppercase-hex","hardlink","symlink","missing-source","source-mode","wrong-host","wrong-target"))
 records=[]
 for name in cases:
  folder=output/name;fixture=folder/"source";out=folder/"out";fixture.mkdir(parents=True);out.mkdir()
  files=dict(original);extra={PROFILE:"aarch64-direct","CARGO_MANIFEST_DIR":str(fixture/c.CRATE),"OUT_DIR":str(out),
   "HOST":"aarch64-unknown-linux-gnu","TARGET":"aarch64-unknown-linux-gnu","CARGO_CFG_TARGET_ENDIAN":"little","CARGO_CFG_TARGET_POINTER_WIDTH":"64"}
  if child:extra[gate.PROFILE]="aarch64-direct";extra["CARGO_FEATURE_WORKER_PROC_CHILDREN_CANDIDATE"]="1"
  error=None
  if name in source_cases:files[source_cases[name]]+=b"\n";error="Worker task directory source binding changed: "+source_cases[name]
  elif name=="manifest-byte":
   v=bytearray(files[manifest]);v[-2]^=1;files[manifest]=bytes(v);error="task-directory complete manifest binding"
  elif name in ("manifest-trailing","trailing-row"):files[manifest]+=b"\n";error="task-directory complete manifest extent"
  elif name=="crlf":files[manifest]=files[manifest].replace(b"\n",b"\r\n");error="task-directory complete manifest extent"
  elif name=="missing-row":files[manifest]=b"\n".join(files[manifest].split(b"\n")[:-2])+b"\n";error="task-directory complete manifest extent"
  elif name in ("archive-byte","self-consistent-archive"):
   v=bytearray.fromhex(files[hex_name].decode());v[-1]^=1;files[hex_name]=v.hex().encode();error="Worker task directory qualified archive identity changed"
   if name=="self-consistent-archive":
    old=c.CHILD_ARCHIVE if child else c.DIRECTORY_ARCHIVE
    a=("archive "+str(old["bytes"])+" "+old["sha256"]+"\n").encode()
    b=("archive "+str(len(v))+" "+c.identity(v)["sha256"]+"\n").encode()
    c.require(files[manifest].count(a)==1,"one exact archive row")
    files[manifest]=files[manifest].replace(a,b);error="task-directory complete manifest binding"
  elif name=="hex-whitespace":files[hex_name]+=b"\n";error="Worker task directory archive hex geometry"
  elif name=="uppercase-hex":files[hex_name]=files[hex_name].upper();error="noncanonical Worker task directory archive hex"
  elif name=="wrong-host":extra["HOST"]="x86_64-unknown-linux-gnu";error="Worker task directory host"
  elif name=="wrong-target":extra["TARGET"]="x86_64-unknown-linux-gnu";error="Worker task directory target"
  elif name=="wrong-endian":extra["CARGO_CFG_TARGET_ENDIAN"]="big";error="Worker task directory endian"
  elif name=="wrong-width":extra["CARGO_CFG_TARGET_POINTER_WIDTH"]="32";error="Worker task directory width"
  for relative,raw in files.items():
   path=fixture/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw);path.chmod(c.SOURCE_MODES.get(relative,0o644))
  source=fixture/(c.CRATE+"src/command_runtime_exec.rs")
  if name=="hardlink":os.link(source,folder/"alias");error="Worker task directory source is nonregular, multiply linked or oversized"
  elif name=="symlink":moved=folder/"linked-input";source.rename(moved);source.symlink_to(moved);error="noncanonical Worker task directory source"
  elif name=="missing-source":source.unlink();error="noncanonical Worker task directory source"
  elif name=="source-mode":source.chmod(0o600);error="Worker task directory source mode changed"
  command(role+"-loader-"+name,[executable],extra=extra,expected_error=error,cwd=fixture/c.CRATE,timeout=60)
  produced={path.name:c.identity(c.read(path)[0]) for path in out.iterdir()}
  expected={"libtrnm_worker_task_directory_aarch64.a":c.DIRECTORY_ARCHIVE}
  if child:expected["libtrnm_worker_proc_children_hia.a"]=c.CHILD_ARCHIVE
  c.require(produced==(expected if error is None else {}),"complete accepted output or empty refusal: "+name)
  records.append({"name":name,"expected_error":error,"outputs":produced})
 c.require(gate.cargo_identity(executable,target)==held,"actual Cargo loader physical interval")
 return {"accepted":1,"refused":len(cases)-1,"cases":records,"actual_cargo_loader":held}

def run(root,head,parent_root,output,target):
 root,parent_root,output,target=map(Path,(root,parent_root,output,target))
 publish,c=own_publisher(root,head)
 c.require(platform.system()=="Linux" and platform.machine()=="aarch64","actual native Linux AArch64 ordinary execution")
 before=publish.verify_existing(root,head,parent_root)
 physical=c.full_physical(root,head);parent_physical=c.full_physical(parent_root,c.PARENT)
 c.require(output.is_absolute() and output.resolve(strict=False)==output and not output.exists() and not output.is_relative_to(root) and not output.is_relative_to(parent_root),"fresh external ordinary output")
 c.require(target.is_absolute() and target.resolve(strict=False)==target and not target.is_relative_to(root) and not target.is_relative_to(parent_root),"independent canonical Cargo target")
 output.mkdir(mode=0o700);c.save(output/"source-before.json",c.encoded(physical));c.save(output/"genuine-parent-before.json",c.encoded(parent_physical))
 gate=c.load(root,head,c.PREFIX+"ordinary_support.py");gate.configure(publish)
 report={"schema":"trnm.worker-task-directory.aarch64-current-ordinary.v1","status":"FAIL","head":head,"genuine_parent":c.PARENT,"commands":[],"source_before":before,
 "whole_worker_qualified":False,"production_activation":False,"other_hia_profiles_qualified":False,"original_scan_tests":list(gate.ADAPTER_TESTS),"original_conversion_tests":list(gate.CONVERSION_TESTS)}
 env=gate.environment(output,target);env.update(CARGO_INCREMENTAL="0",CARGO_PROFILE_DEV_DEBUG="0",CARGO_PROFILE_TEST_DEBUG="0")
 command=gate.command_runner(output,report,env);tools={};pins={};tool_states={};anyhow=None
 try:
  command("preflight",["bash","scripts/project-preflight.sh","--dev"],cwd=root,timeout=120)
  command("committed-source-controls",[sys.executable,"-I","-B","-S",root/c.PREFIX/"test_source.py","--root",root,"--head",head,"--parent-root",parent_root,"--stage","committed","--output",output/"source-controls"],cwd=root,timeout=600)
  control=json.loads(c.read(output/"source-controls/report.json")[0]);c.require(control["tests_run"]==21 and control["failures"]==control["errors"]==control["skipped"]==0,"18 data plus 3 real committed-source controls")
  tools,pins,versions=gate.compiler_inputs(env,command);tool_states={name:gate.state(path.lstat()) for name,path in tools.items()}
  anyhow=gate.anyhow_inputs(Path(env["CARGO_HOME"]));report.update(tool_versions=versions,anyhow_before=anyhow,tools_before=pins)
  native=c.load(root,head,c.NATIVE_PREFIX+"contract.py");proof=c.load(root,head,c.PROOF);reader=c.load(root,head,c.ARCHIVES)
  child_qualifier=c.load(root,head,c.CHILD_PREFIX+"qualify.py");child_producer=c.load(root,head,c.CHILD_PREFIX+"static_build.py")
  directory_members=reader.archive_members(bytes.fromhex(c.read(root/c.OUTPUT_GROUPS["directory"][0])[0].decode()))
  child_members=reader.archive_members(bytes.fromhex(c.read(root/c.OUTPUT_GROUPS["child"][0])[0].decode()))
  variants=(("default",(),False),("directory",(FEATURE,),False),("dual",(FEATURE,gate.FEATURE),True))
  artifacts={};loaders={}
  for label,features,child in variants:
   selected=bool(features);extra={PROFILE:"aarch64-direct"} if selected else {}
   flags=["--features",",".join(features)] if features else []
   required=(*gate.ADAPTER_TESTS,*(NEW_TESTS if selected else ()),*(gate.CONVERSION_TESTS if child else ()))
   command(label+"-all-targets",[tools["cargo"],"test","--locked","--offline","-p","trnm-worker-agent","--all-targets",*flags],selected="aarch64-direct" if child else None,extra=extra,cwd=root/"trillionnium",required_passed=required)
   totals=report["commands"][-1]["rust_execution"]
   c.require(totals["failed"]==totals["ignored"]==totals["filtered"]==totals["measured"]==0,"complete unfiltered all-targets suite")
   command(label+"-strict-clippy",[tools["cargo"],"clippy","--locked","--offline","-p","trnm-worker-agent","--all-targets",*flags,"--","-D","warnings"],selected="aarch64-direct" if child else None,extra=extra,cwd=root/"trillionnium")
   artifacts[label]={}
   for test in (False,True):
    name=label+("-test-artifacts" if test else "-cli-artifacts")
    argv=[tools["cargo"],"test" if test else "build","--locked","--offline","-p","trnm-worker-agent","--bin","trnm-worker-agent",*flags,"--message-format=json"]
    if test:argv.insert(2,"--no-run")
    actual_env=dict(env);actual_env.update(extra)
    if child:actual_env[gate.PROFILE]="aarch64-direct"
    row,raw=artifact(name,argv,actual_env,root/"trillionnium",output,c);report["commands"].append(row)
    c.require(row["returncode"]==0 and row["exception"] is None,"actual complete Cargo artifact build")
    chosen=[];scripts=[];anyhow_rows=[]
    for line in raw.splitlines():
     value=json.loads(line)
     if value.get("reason")!="compiler-artifact":continue
     if value.get("target",{}).get("name")=="anyhow" and "lib" in value.get("target",{}).get("kind",[]):
      c.require(value.get("manifest_path")==str(Path(anyhow["source_root"])/"Cargo.toml"),"actual locked anyhow artifact");anyhow_rows.append(value)
     if value.get("manifest_path")!=str(root/c.CRATE/"Cargo.toml"):continue
     c.require(sorted(value["features"])==sorted(features),"exact ordinary feature roster")
     if value["target"]["kind"]==["custom-build"]:scripts.extend(Path(v) for v in value["filenames"])
     if value["target"]["kind"]==["bin"] and value.get("executable"):chosen.append(Path(value["executable"]))
    c.require(len(chosen)==len(scripts)==len(anyhow_rows)==1,"one actual Worker ELF, loader and locked anyhow")
    path=chosen[0];retained=output/(name+".elf");held,copy=gate.retained_copy(path,target,retained)
    image=proof.elf_parts(proof.regular(retained));linkage={"executable_policy":proof.executable_policy(retained)}
    for symbol,present in ((c.PUBLIC,selected),(c.STEP,selected),(c.BORROWED,selected),(c.CHILD_PUBLIC,child),(c.CHILD_BORROWED,child)):
     symbols=[s for s in image["symbols"] if s["name"]==symbol and s["index"]>0]
     c.require(len(symbols)==int(present),"exact ordinary native symbol selection: "+symbol)
    if selected:
     specifications=((native.MEMBERS[0],native.BORROWED,{"abort"},{native.BORROWED,native.STEP}),(native.MEMBERS[1],native.STEP,{native.BORROWED},{native.BORROWED,native.STEP}),(native.MEMBERS[2],native.PUBLIC,{native.STEP},{native.BORROWED,native.STEP}))
     linkage["directory"]={member:native.bind_object(proof,directory_members[member],retained,symbol,imports,private) for member,symbol,imports,private in specifications}
    if child:
     linkage["child_hia"]=child_qualifier.bind_child_step(proof,child_members["child-arm.o"],retained,c.CHILD_BORROWED)
     linkage["child_adapter"]=child_qualifier.bind_adapter(child_producer,proof,child_members["child-abi.o"],retained)
    c.require(gate.cargo_identity(path,target)==held,"whole actual Cargo ELF interval")
    artifacts[label]["test" if test else "cli"]={"cargo_artifact":held,"complete_retained_elf":copy,"linkage":linkage,"anyhow_artifact":anyhow_rows[0]}
    if selected:loaders[label]=scripts[0]
  report["artifacts"]=artifacts
  report["directory_loader_controls"]=loader_controls(c,gate,root,head,loaders["directory"],output/"directory-loader-controls",command,target,child=False)
  report["child_loader_controls"]=loader_controls(c,gate,root,head,loaders["dual"],output/"child-loader-controls",command,target,child=True)
  cases=(("feature-without-profile",[FEATURE],None),("profile-without-feature",[],"selfhost"),("unsupported-profile",[FEATURE],"direct"),("noncanonical-profile",[FEATURE],"selfhost "))
  for name,features,profile in cases:
   flags=["--features",",".join(features)] if features else []
   error=(PROFILE+" requires "+FEATURE) if not features else (FEATURE+" requires "+PROFILE+"=selfhost without fallback")
   command("directory-"+name,[tools["cargo"],"check","--locked","--offline","-p","trnm-worker-agent",*flags],extra={} if profile is None else {PROFILE:profile},expected_error=error,cwd=root/"trillionnium")
  report["retained_child_profile_refusals"]=gate.profile_refusals(command,tools["cargo"])
  report.update(status="PASS_ORDINARY_AARCH64_DIRECTORY_AND_CHILD_COMPOSITION",original_scan_count=16,original_conversion_count=2,original_directory_selection_count=2,directory_profile_refusals=4,complete_worker_elf_count=6,ordinary_aarch64_directory_qualified=True,ordinary_aarch64_child_composition_qualified=True)
  return report
 except BaseException:report["error"]=traceback.format_exc();raise
 finally:
  try:
   c.require(publish.verify_existing(root,head,parent_root)==before and c.full_physical(root,head)==physical and c.full_physical(parent_root,c.PARENT)==parent_physical,"full current/historical/source/output physical interval")
   if tools:c.require({n:gate.artifact_identity(p) for n,p in tools.items()}==pins and {n:gate.state(p.lstat()) for n,p in tools.items()}==tool_states,"complete Rust tool interval")
   if anyhow is not None:c.require(gate.anyhow_inputs(Path(env["CARGO_HOME"]))==anyhow,"locked anyhow full source interval")
   for row in report["commands"]:
    for stream in ("stdout","stderr"):
     record=row[stream];path=Path(record["path"]);path=path if path.is_absolute() else output/path
     c.require(path.resolve(strict=True).is_relative_to(output) and publish.identity(publish.read_file(path,128<<20))=={k:record[k] for k in ("bytes","sha256")},"complete original command stream readback")
   report["complete_physical_interval_unchanged"]=True
  except BaseException:report["interval_error"]=traceback.format_exc();report["status"]="FAIL";raise
  finally:(output/"report.json").write_bytes(c.encoded(report))

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 for name in ("root","head","parent-root","output","target-dir"):parser.add_argument("--"+name,required=True)
 a=parser.parse_args();r=run(a.root,a.head,a.parent_root,a.output,a.target_dir);print(json.dumps({"status":r["status"],"output":a.output}))
if __name__=="__main__":main()
