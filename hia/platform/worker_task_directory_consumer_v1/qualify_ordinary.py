"""Actual default, directory-selected and child+directory Worker qualification.

Uses the original serial 2400-second command runner, unchanged 16 child-scan
tests and two concrete-error conversions. This namespace does not select or
claim the independent bounded-read/subreaper/AArch64 profiles.
"""
from __future__ import annotations
import argparse,json,os,re,struct,subprocess,traceback
from pathlib import Path
from . import contract as c,coexist
from .native_build import save
from hia.platform.worker_proc_children_consumer_v1 import qualify as gate

FEATURE="worker-task-directory-candidate"
PROFILE="TRNM_WORKER_TASK_DIRECTORY_PROFILE"
NEW_TESTS=("command_runtime_exec::unix::descendant_owner::task_directory_tests::task_directory_native_is_selected_in_the_actual_complete_scan",
"command_runtime_exec::unix::descendant_owner::task_directory_tests::task_directory_expired_deadline_keeps_the_original_error_and_releases_fd")

def private_step_offset(raw):
 """Locate this linked private step without changing the public export guard."""
 text_bytes=gate.executable_text(raw)
 head=struct.unpack_from("<16sHHIQQQIHHHHHH",raw)
 rows=[struct.unpack_from("<IIQQQQIIQQ",raw,head[6]+index*64) for index in range(head[12])]
 def payload(row):
  c.require(row[1]!=8 and row[4]+row[5]<=len(raw),"private step section extent")
  return raw[row[4]:row[4]+row[5]]
 def string(table,offset):
  c.require(0<=offset<len(table) and b"\0" in table[offset:],"private step symbol string")
  return table[offset:table.index(0,offset)]
 names=payload(rows[head[13]])
 texts=[(index,row) for index,row in enumerate(rows) if string(names,row[0])==b".text"]
 c.require(len(texts)==1,"one private step executable text section")
 text_index,text=texts[0]
 tables=[row for row in rows if row[1]==2]
 c.require(len(tables)==1,"one actual unstripped private step symbol table")
 table=tables[0]
 c.require(table[9]==24 and table[5]%24==0 and table[6]<len(rows)
           and 0<table[7]<=table[5]//24 and rows[table[6]][1]==3,"private step symbol table shape")
 names=payload(rows[table[6]]);entries=payload(table);matches=[]
 for offset in range(0,len(entries),24):
  name,info,other,section,address,size=struct.unpack_from("<IBBHQQ",entries,offset)
  if string(names,name)==c.STEP_SYMBOL.encode("ascii"):
   c.require(info==2 and other==2 and size==78 and offset//24<table[7]
             and section==text_index and text[3]<=address
             and address+c.TEXT_PINS[0]["bytes"]<=text[3]+text[5],
             "exact LOCAL HIDDEN FUNC private step identity")
   matches.append(address-text[3])
 c.require(len(matches)<=1,"duplicate private step symbol")
 transport=gate.symbol_offset(raw,c.SYMBOL)
 c.require(bool(matches)==(transport is not None),"private step and public transport must occur together")
 if not matches:return None
 step=matches[0]
 c.require(c.identity(text_bytes[step:step+c.TEXT_PINS[0]["bytes"]])==c.TEXT_PINS[0],
           "complete linked private HIA step text")
 code=text_bytes[transport:transport+c.TEXT_PINS[1]["bytes"]]
 c.require(len(code)==c.TEXT_PINS[1]["bytes"],"complete linked public transport extent")
 displacement=struct.unpack_from("<i",code,192)[0]
 c.require(transport+196+displacement==step,"private step is the sole owned transport relocation target")
 c.require(c.identity(code[:192]+b"\0"*4+code[196:])==c.TEXT_PINS[1],
           "complete transport text except its one owned REL32")
 return step

def physical_snapshot(root):
 names=c.git(root,"ls-files","-z").decode().split("\0");present={};absent=[]
 for name in names:
  if not name:continue
  path=root/name
  if path.exists():present[name]=c.read(path)[1]
  else:c.require(not path.is_symlink(),"unmaterialized symlink");absent.append(name)
 return {"materialized":present,"absent":absent}
def run(root,head,output,target):
 root,output,target=map(Path,(root,output,target))
 c.require(gate.ROOT==root and Path(gate.__file__).resolve()==root/"hia/platform/worker_proc_children_consumer_v1/qualify.py","actual unchanged command helper")
 before=coexist.verify_existing(root,head);physical=physical_snapshot(root)
 c.require(output.is_absolute() and output.resolve()==output and not output.exists() and not output.is_relative_to(root),"fresh external ordinary output")
 c.require(target.is_absolute() and target.resolve()==target and not target.is_relative_to(root),"owned actual Cargo target")
 output.mkdir(mode=0o700)
 save(output/"source-before.json",c.encoded(physical))
 report={"schema":"trnm.worker-task-directory.ordinary-qualification.v1","status":"FAIL","head":head,"commands":[],
 "source_before":before,"whole_worker_qualified":False,"physical_aarch64":False,"production_activation":False,
 "other_hia_profiles_qualified":False,"original_scan_tests":list(gate.ADAPTER_TESTS),"original_conversion_tests":list(gate.CONVERSION_TESTS)}
 env=gate.environment(output,target);env.update(CARGO_INCREMENTAL="0",CARGO_PROFILE_DEV_DEBUG="0",CARGO_PROFILE_TEST_DEBUG="0")
 command=gate.command_runner(output,report,env)
 loader=None
 try:
  command("preflight",["bash","scripts/project-preflight.sh","--dev"],cwd=root,timeout=120)
  tools,tool_pins,versions=gate.compiler_inputs(env,command)
  anyhow=gate.anyhow_inputs(Path(env.get("CARGO_HOME",str(Path.home()/".cargo"))))
  report["tool_versions"]=versions;report["anyhow_before"]=anyhow
  variants=(("default",(),False),("directory",(FEATURE,),False),("dual",(FEATURE,gate.FEATURE),True))
  artifacts={}
  for label,features,child in variants:
   selected=bool(features);extra={PROFILE:"selfhost"} if selected else {}
   flags=["--features",",".join(features)] if features else []
   required=(*gate.ADAPTER_TESTS,*(NEW_TESTS if selected else ()),*(gate.CONVERSION_TESTS if child else ()))
   command(label+"-all-targets",[tools["cargo"],"test","--locked","--offline","-p","trnm-worker-agent","--all-targets",*flags],
    selected="selfhost" if child else None,extra=extra,cwd=root/"trillionnium",required_passed=required)
   totals=report["commands"][-1]["rust_execution"]
   c.require(totals["failed"]==totals["ignored"]==totals["filtered"]==0,"complete unfiltered original Worker suite")
   command(label+"-strict-clippy",[tools["cargo"],"clippy","--locked","--offline","-p","trnm-worker-agent","--all-targets",*flags,"--","-D","warnings"],
    selected="selfhost" if child else None,extra=extra,cwd=root/"trillionnium")
   artifacts[label]={}
   for test in (False,True):
    name=label+("-test-artifacts" if test else "-cli-artifacts")
    argv=[tools["cargo"],"test" if test else "build","--locked","--offline","-p","trnm-worker-agent","--bin","trnm-worker-agent",*flags,"--message-format=json"]
    if test:argv.insert(2,"--no-run")
    actual_env=dict(env);actual_env.update(extra)
    if child:actual_env[gate.PROFILE]="selfhost"
    process=subprocess.run(list(map(str,argv)),cwd=root/"trillionnium",env=actual_env,capture_output=True,timeout=900)
    row={"name":name,"argv":list(map(str,argv)),"cwd":str(root/"trillionnium"),"timeout_seconds":900,"returncode":process.returncode}
    for stream in ("stdout","stderr"):row[stream]=save(output/(name+"."+stream+".raw"),getattr(process,stream))
    report["commands"].append(row);c.require(process.returncode==0,"actual artifact build")
    chosen=[];scripts=[]
    for line in process.stdout.splitlines():
     value=json.loads(line)
     if value.get("reason")!="compiler-artifact" or value.get("manifest_path")!=str(root/c.CRATE/"Cargo.toml"):continue
     c.require(sorted(value["features"])==sorted(features),"actual artifact feature roster")
     if value["target"]["kind"]==["custom-build"]:scripts.extend(Path(v) for v in value["filenames"])
     if value["target"]["kind"]==["bin"] and value.get("executable"):chosen.append(Path(value["executable"]))
    c.require(len(chosen)==1 and len(scripts)==1,"one real complete Worker artifact and loader")
    path=chosen[0];held=gate.cargo_identity(path,target);raw=path.read_bytes()
    c.require(gate.cargo_identity(path,target)==held and {k:held[k] for k in ("bytes","sha256")}==c.identity(raw),"complete Cargo ELF interval")
    text=gate.executable_text(raw);step=private_step_offset(raw);transport=gate.symbol_offset(raw,c.SYMBOL)
    c.require((step is not None)==selected and (transport is not None)==selected,"actual directory feature selection")
    if selected:
     c.require(c.identity(text[step:step+c.TEXT_PINS[0]["bytes"]])==c.TEXT_PINS[0],"complete HIA directory code in ordinary ELF")
     code=text[transport:transport+c.TEXT_PINS[1]["bytes"]]
     displacement=struct.unpack_from("<i",code,192)[0]
     c.require(transport+196+displacement==step,"transport calls only its owned HIA step")
     normalized=code[:192]+b"\0"*4+code[196:]
     c.require(c.identity(normalized)==c.TEXT_PINS[1],"complete original transport with only its link relocation")
    child_offset=gate.symbol_offset(raw,coexist.old.native.SYMBOL)
    c.require((child_offset is not None)==child,"retained child selection")
    if child:
     archive=bytes.fromhex(c.read(root/coexist.old.NATIVE/coexist.old.HEX)[0].decode())
     original_code=coexist.old.native.elf_object(coexist.old.archive_member(archive),coexist.old.native.SYMBOL)
     c.require(text[child_offset:child_offset+len(original_code)]==original_code,"complete unchanged child parser machine text")
    artifacts[label]["test" if test else "cli"]={"elf":save(output/(name+".elf"),raw),"text":save(output/(name+".text.bin"),text),"cargo_artifact":held,
     "step_offset":step,"transport_offset":transport,"child_offset":child_offset}
    if label=="directory":loader=scripts[0]
  report["artifacts"]=artifacts
  c.require(loader is not None,"actual selected loader")
  report["loader_controls"]=loader_controls(root,loader,output/"loader-controls",command,before["directory"]["source_state"],target)
  cases=(("feature-without-profile",[FEATURE],None),("profile-without-feature",[],"selfhost"),("unsupported-profile",[FEATURE],"direct"),("noncanonical-profile",[FEATURE],"selfhost "))
  for name,features,profile in cases:
   flags=["--features",",".join(features)] if features else []
   error=(PROFILE+" requires "+FEATURE) if not features else (FEATURE+" requires "+PROFILE+"=selfhost without fallback")
   command(name,[tools["cargo"],"check","--locked","--offline","-p","trnm-worker-agent",*flags],
    extra={} if profile is None else {PROFILE:profile},expected_error=error,cwd=root/"trillionnium")
  after=coexist.verify_existing(root,head);c.require(after==before,"complete publication physical/source interval")
  c.require(physical_snapshot(root)==physical,"whole materialized/absent source interval")
  c.require({n:gate.artifact_identity(v) for n,v in tools.items()}==tool_pins,"compiler/driver interval")
  c.require(gate.anyhow_inputs(Path(env.get("CARGO_HOME",str(Path.home()/".cargo"))))==anyhow,"original anyhow source interval")
  report.update(status="PASS_ORDINARY_TASK_DIRECTORY_AND_CHILD_COMPOSITION",source_after=after,source_interval_unchanged=True,
   original_scan_count=16,original_conversion_count=2,new_selection_count=2,profile_refusals=4)
  return report
 except BaseException:
  report["error"]=traceback.format_exc();raise
 finally:
  if output.exists():
   (output/"report.json").write_bytes(c.encoded(report))

def loader_controls(root,executable,output,command,snapshot,target):
 names=c.SOURCES+c.OUTPUTS
 original={name:c.read(root/name)[0] for name in names};held=gate.cargo_identity(executable,target)
 source_cases={"source-owner":c.CRATE+"src/command_runtime_exec.rs","source-adapter":c.CRATE+"src/command_runtime_task_directory_hia.rs",
 "source-representation":c.PREFIX+"directory.rs","source-step":c.LEAF+"step.hepta","source-transport":c.LEAF+"linux_x64.S","source-tests":"hia/tests/test_worker_task_directory_consumer.py"}
 cases=("accepted",*source_cases,"manifest-byte","manifest-trailing","archive-byte","hex-whitespace","uppercase-hex","hardlink","symlink","missing-source","source-mode","wrong-host","wrong-target")
 records=[]
 for name in cases:
  folder=output/name;fixture=folder/"source";out=folder/"out";fixture.mkdir(parents=True);out.mkdir()
  files=dict(original);extra={PROFILE:"selfhost","CARGO_MANIFEST_DIR":str(fixture/c.CRATE),"OUT_DIR":str(out),"HOST":"x86_64-unknown-linux-gnu","TARGET":"x86_64-unknown-linux-gnu"}
  error=None
  if name in source_cases:files[source_cases[name]]+=b"\n";error="Worker task directory source binding changed: "+source_cases[name]
  elif name=="manifest-byte":
   value=bytearray(files[c.MANIFEST]);value[-2]^=1;files[c.MANIFEST]=bytes(value);error="task-directory complete manifest binding"
  elif name=="manifest-trailing":files[c.MANIFEST]+=b"\n";error="task-directory complete manifest extent"
  elif name=="archive-byte":
   value=bytearray.fromhex(files[c.HEX].decode());value[-1]^=1;files[c.HEX]=value.hex().encode();error="Worker task directory qualified archive identity changed"
  elif name=="hex-whitespace":files[c.HEX]+=b"\n";error="Worker task directory archive hex geometry"
  elif name=="uppercase-hex":files[c.HEX]=files[c.HEX].upper();error="noncanonical Worker task directory archive hex"
  elif name=="wrong-host":extra["HOST"]="aarch64-unknown-linux-gnu";error="Worker task directory host"
  elif name=="wrong-target":extra["TARGET"]="aarch64-unknown-linux-gnu";error="Worker task directory target"
  for relative,raw in files.items():
   path=fixture/relative;path.parent.mkdir(parents=True,exist_ok=True)
   path.write_bytes(raw);path.chmod(0o755 if relative=="scripts/project-preflight.sh" else 0o644)
  source=fixture/(c.CRATE+"src/command_runtime_exec.rs")
  if name=="hardlink":os.link(source,folder/"alias");error="Worker task directory source is nonregular, multiply linked or oversized"
  elif name=="symlink":moved=folder/"linked-input";source.rename(moved);source.symlink_to(moved);error="noncanonical Worker task directory source"
  elif name=="missing-source":source.unlink();error="noncanonical Worker task directory source"
  elif name=="source-mode":source.chmod(0o600);error="Worker task directory source mode changed"
  command("directory-loader-"+name,[executable],extra=extra,expected_error=error,cwd=fixture/c.CRATE,timeout=60)
  produced={path.name:c.identity(c.read(path)[0]) for path in out.iterdir()}
  expected={"libtrnm_worker_task_directory.a":c.identity(bytes.fromhex(original[c.HEX].decode()))} if error is None else {}
  c.require(produced==expected,"exact loader acceptance or empty refusal outputs: "+name)
  records.append({"name":name,"expected_error":error,"outputs":produced})
 c.require(gate.cargo_identity(executable,target)==held,"actual loader changed during controls")
 return {"accepted":1,"refused":len(cases)-1,"cases":records,"actual_cargo_loader":held}

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 for key in ("root","head","output","target-dir"):parser.add_argument("--"+key,required=True)
 a=parser.parse_args();r=run(a.root,a.head,a.output,a.target_dir);print(json.dumps({"status":r["status"],"output":a.output}))
if __name__=="__main__":main()
