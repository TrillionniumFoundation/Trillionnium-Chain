"""Source and process contracts for the current ordinary Worker profiles."""
from __future__ import annotations
import hashlib,json,os,re,signal,stat,struct,subprocess,sys,time
from pathlib import Path
from unittest.mock import patch
from . import common
from .build import MODULES
from hia.tests import check_worker_task_lock_consumer as retained
from hia.tests import check_worker_ack_append_consumer as ack
from hia.tests import check_worker_log_append_consumer as log
from hia.tests import check_worker_ingress_flush_update_consumer as ingress
from hia.platform.worker_decisions import qualify as decisions
from . import source_preservation_combined4fa as shell_sources
from hia.platform.final_product_selection_v1 import verify as final_selection
from hia.tests import worker_journal_original_v3 as journal_transition
ROOT=common.ROOT
WORKSPACE=ROOT/"trillionnium"
AGENT=WORKSPACE/"crates/trnm-worker-agent"
BOUNDARY=ROOT/common.BOUNDARY_REL
require=common.require
MODES={
 "default":(),
 "feature-unselected":(),
 "task-lock":("task_lock",),
 "ack":("ack_append",),
 "log-and-ack":("ack_append","log_append"),
 "ingress":("ingress_flush_update",),
 "four-combined":common.PROFILES,
 "decisions":("decisions",),
 "all-current":(*common.PROFILES,"decisions","worker_pipe"),
}
SELECTORS={
 "task_lock":("TRNM_WORKER_TASK_LOCK_PROFILE","worker-task-lock-candidate"),
 "ack_append":("TRNM_WORKER_ACK_APPEND_PROFILE","worker-task-state-candidate"),
 "log_append":("TRNM_WORKER_LOG_APPEND_PROFILE","worker-task-state-candidate"),
 "ingress_flush_update":("TRNM_WORKER_INGRESS_FLUSH_UPDATE_PROFILE","worker-task-state-candidate"),
 "decisions":(decisions.PROFILE,decisions.FEATURE),
 "worker_pipe":("TRNM_WORKER_PIPE_DRAIN_PROFILE","worker-pipe-drain-candidate"),
}
SUITES=tuple(retained.SUITES)
RETAINED_CRATES=("trnm-worker-agent","trnm-worker-task-state-boundary","trnm-types")
REFRESHED=(common.BOUNDARY_REL+"/native/"+name for name in (
 "worker_decisions_source.json","worker_decisions_binding.rs",
 "worker_clock_source.json","worker_clock_binding.rs"))
REFRESHED=frozenset(REFRESHED)
def identity(raw):
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def read(path):
 p=Path(path)
 require(p.is_absolute() and p.resolve(strict=True)==p and stat.S_ISREG(p.lstat().st_mode),
         "Not a canonical regular evidence file: "+str(p))
 before=p.stat()
 with p.open("rb") as f:raw=f.read()
 after=p.stat()
 require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
         (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),
         "File changed while read: "+str(p))
 return raw
def file_identity(path):return identity(read(path))
def save(path,value):common.save(Path(path),value)
def sources():
 result={}
 for module in MODULES.values():
  for name,row in module.sources().items():
   require(name not in result or result[name]==row,"Producer source domains disagree")
   result[name]=row
 paths=set()
 for name in RETAINED_CRATES:
  directory=WORKSPACE/"crates"/name
  paths.update(p for p in directory.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
 for module in tuple(sys.modules.values()):
  name=getattr(module,"__name__","");filename=getattr(module,"__file__",None)
  if name.startswith("hia.") and filename:
   p=Path(filename).resolve()
   if p.suffix==".py" and p.is_relative_to(ROOT):paths.add(p)
 paths.update(ROOT/name for name in ("trillionnium/Cargo.toml","trillionnium/Cargo.lock","hia/toolchain.lock.json"))
 paths.update(ROOT/name for name in shell_sources.required_sources())
 for p in sorted(paths):
  require(p.is_relative_to(ROOT),"Qualification input outside checkout")
  name=p.relative_to(ROOT).as_posix();row=file_identity(p)
  require(name not in result or result[name]==row,"Qualification source domain mismatch")
  result[name]=row
 return dict(sorted(result.items()))
class Commands:
 def __init__(self,output):
  self.output=Path(output);self.records=[];self.expected=sources()
  save(self.output/"source-before.json",self.expected)
 def run(self,name,argv,*,env=None,cwd=ROOT,timeout=900,succeeds=True,keep_timeout=False):
  require(re.fullmatch(r"[a-zA-Z0-9_.-]+",name) is not None,"Invalid command label")
  directory=self.output/"commands"/f"{len(self.records):03d}-{name}"
  directory.mkdir(parents=True,exist_ok=False)
  before=sources();save(directory/"source-before.json",before)
  require(before==self.expected,"Qualified source changed before "+name)
  args=list(map(str,argv));cwd=Path(cwd);started=time.monotonic()
  code=None;timed=False;launch_error=None;process=None
  stdout_path=directory/"stdout.raw";stderr_path=directory/"stderr.raw"
  try:
   with stdout_path.open("xb") as stdout,stderr_path.open("xb") as stderr:
    try:
     process=subprocess.Popen(args,cwd=cwd,env=env,stdout=stdout,stderr=stderr,start_new_session=True)
     try:code=process.wait(timeout)
     except subprocess.TimeoutExpired:
      timed=True;os.killpg(process.pid,signal.SIGTERM)
      try:process.wait(5)
      except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait(10)
      code=124
    except OSError as error:launch_error=repr(error)
    finally:stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
  finally:
   after=sources();save(directory/"source-after.json",after)
   observed_env=os.environ if env is None else env
   keys=("PATH","CARGO_HOME","CARGO_NET_OFFLINE","CARGO_BUILD_JOBS","CARGO_INCREMENTAL",
         "CARGO_PROFILE_DEV_DEBUG","CARGO_TARGET_DIR","RUSTC","RUSTDOC","LD_LIBRARY_PATH",
         "HIA_TOOLCHAIN_ROOT","HIA_NATIVE_COMPILER","TMPDIR")
   record={"name":name,"argv":args,"cwd":str(cwd),"exit_code":code,
    "process_returncode":None if process is None else process.returncode,
    "timed_out":timed,"timeout_seconds":timeout,"wall_seconds":time.monotonic()-started,
    "launch_error":launch_error,"stdout":file_identity(stdout_path),"stderr":file_identity(stderr_path),
    "source_before":file_identity(directory/"source-before.json"),
    "source_after":file_identity(directory/"source-after.json"),"source_unchanged":before==after==self.expected,
    "environment":{k:observed_env[k] for k in keys if k in observed_env},
    "selected_profiles":{k:v for k,v in observed_env.items() if k.startswith("TRNM_") and k.endswith("_PROFILE")}}
   save(directory/"command.json",record);self.records.append({"directory":str(directory),**record})
  require(before==after==self.expected,"Qualified source changed during "+name)
  require(launch_error is None and (not timed or keep_timeout),"Command did not complete: "+str(directory))
  require(not succeeds or code==0,"Command failed; complete original streams: "+str(directory))
  return subprocess.CompletedProcess(args,125 if code is None else code,read(stdout_path),read(stderr_path))
def features(mode):
 require(mode in MODES,"Unknown current Worker profile")
 if mode=="feature-unselected":return sorted({value[1] for value in SELECTORS.values()})
 return sorted({SELECTORS[name][1] for name in MODES[mode]})
def selected_environment(base,mode,target):
 require(mode in MODES,"Unknown profile")
 env={k:v for k,v in base.items() if not (k.startswith("TRNM_") and k.endswith("_PROFILE"))}
 env.update({SELECTORS[name][0]:"selfhost" for name in MODES[mode]})
 env["CARGO_TARGET_DIR"]=str(target);env["CARGO_NET_OFFLINE"]="true"
 observed={k:v for k,v in env.items() if k.startswith("TRNM_") and k.endswith("_PROFILE")}
 require(observed=={SELECTORS[name][0]:"selfhost" for name in MODES[mode]},"Unrelated native selector")
 return env
def fixed_toolchain(commands,output):
 cargo,base,runtime=retained.fixed_toolchain(commands)
 base={k:v for k,v in base.items() if not (k.startswith("TRNM_") and k.endswith("_PROFILE"))}
 base.update(CARGO_NET_OFFLINE="true",RUSTDOC=str(cargo.parent/"rustdoc"),PATH=str(cargo.parent)+":/usr/bin:/bin")
 tmp=Path(output)/"tmp";tmp.mkdir(mode=0o700)
 # Existing tests with explicit absolute paths and lock deadlines remain unchanged.
 base["TMPDIR"]=str(tmp);runtime["TMPDIR"]=str(tmp)
 retained.rust_tools.check_cargo_context(WORKSPACE,base)
 return cargo,base,runtime
def expected_roster(mode,suite,baseline):
 require(mode in MODES and suite in SUITES,'Unknown profile or suite')
 result=set(baseline)
 if suite=="trnm-worker-agent":
  journal_transition._bound()
  require(set(journal_transition.ADDED_TESTS)<=result,
          "Actual published parent omitted a retained journal repair test")
  sets={"task_lock":retained.ADDED_TESTS,"ack_append":ack.ADDED_TESTS,
        "ingress_flush_update":ingress.ADDED_TESTS,"decisions":decisions.ADDED_TESTS}
  require(log.ADDED_TESTS<=result,"Original paired Log tests are missing from the baseline")
  for values in sets.values():require(not (result & values),"Selected-only test appeared in original baseline")
  for profile in MODES[mode]:result.update(sets.get(profile,()))
 return sorted(result)
def baseline_report(path,expected_sha):
 raw=read(path);require(identity(raw)["sha256"]==expected_sha,"Original baseline report identity differs")
 report=json.loads(raw)
 require(report["status"]=="PASS" and report["source_unchanged"] and
         report["native_artifacts_unchanged"] and report["clock_inputs_unchanged"],"Baseline was not complete qualification")
 require(set(report["modes"]["default"]["suites"])==set(SUITES),"Baseline suite roster differs")
 rosters={}
 for suite,row in report["modes"]["default"]["suites"].items():
  require(row["execution"]["status"]=="PASS" and row["execution"]["complete_roster_executed"],"Original suite was not executed")
  roster=row["roster"];require(len(roster)==len(set(roster)),"Duplicate original test name")
  rosters[suite]=sorted(roster)
 return report,rosters,identity(raw)
def restore_adapter(raw,profile):
 text=raw.decode()
 prefix="// Current publication adapter. Original selector and historical bindings remain unchanged.\n"
 require(text.startswith(prefix),"Current adapter marker differs");text=text[len(prefix):]
 text,count=re.subn(r'    assert_eq!\(\s*binding::PUBLICATION_NAMESPACE,\s*"trnm\.worker-four-profiles-current\.v1"\s*,?\s*\);\n',"",text)
 require(count==1,"Current adapter namespace assertion differs")
 text=text.replace('"native/current_profiles_v1/','"native/')
 text=text.replace('/native/current_profiles_v1/ack_append_sections.ld"','/native/ack_append_sections.ld"')
 text=text.replace('/native/current_profiles_v1/task_lock_sections.ld"','/native/task_lock_sections.ld"')
 text=text.replace("cargo::rerun-if-changed="+profile+"_current_build.rs","cargo::rerun-if-changed="+profile+"_build.rs")
 text=text.replace('"ingress_flush_update_current_build.rs"','"ingress_flush_update_build.rs"')
 return text.encode()
def source_preservation(commands,base):
 return shell_sources.source_preservation(commands,base,sys.modules[__name__])
def source_preservation_before_shell(commands,base):
 require(re.fullmatch(r"[0-9a-f]{40}",base) is not None,"Full parent commit required")
 head=commands.run("parent-head",["git","--no-optional-locks","rev-parse","HEAD"]).stdout.decode().strip()
 require(head==base,"Qualification checkout parent differs")
 crate_names=["trillionnium/crates/"+name for name in RETAINED_CRATES]
 rows=commands.run("parent-worker-source",["git","--no-optional-locks","ls-tree","-r","-z",base,"--",*crate_names]).stdout
 original={};changed={}
 for row in rows.split(b"\0"):
  if not row:continue
  meta,name=row.split(b"\t",1);mode,kind,oid=meta.split();name=name.decode()
  require(kind==b"blob" and mode in (b"100644",b"100755"),"Unsupported retained file type")
  raw=read(ROOT/name);canonical=raw
  if name==common.BOUNDARY_REL+"/build.rs":
   for profile in common.PROFILES:
    marker=('#[path = "'+profile+'_current_build.rs"]\n').encode()
    require(canonical.count(marker)==1,"Current module redirect differs")
    canonical=canonical.replace(marker,b"")
  original[name]=oid.decode()
  if name in REFRESHED:changed[name]=identity(raw);continue
  require(hashlib.sha1(b"blob "+str(len(canonical)).encode()+b"\0"+canonical,usedforsecurity=False).hexdigest()==oid.decode(),
          "Retained Worker/boundary/test changed: "+name)
 additional={common.BOUNDARY_REL+"/"+name+"_current_build.rs" for name in common.PROFILES}
 additional.update(common.CURRENT_REL+"/"+name for files in common.PUBLICATION.values() for name in files)
 actual={p.relative_to(ROOT).as_posix() for crate in crate_names for p in (ROOT/crate).rglob("*")
         if p.is_file() and "__pycache__" not in p.parts}
 require(actual==set(original)|additional,"Unreviewed Worker source addition/removal")
 for profile in common.PROFILES:
  old=ROOT/common.BOUNDARY_REL/(profile+"_build.rs")
  new=ROOT/common.BOUNDARY_REL/(profile+"_current_build.rs")
  require(restore_adapter(read(new),profile)==read(old),"Complete current adapter inverse differs")
 history=common.history()
 result={"status":"PASS","parent":base,"retained_files":len(original),"unchanged_old_source_and_test_bodies":True,
         "boundary_build_restored_by_four_path_attributes":True,"four_complete_adapter_inverses":True,
         "permitted_existing_decisions_clock_binding_refreshes":changed,
         "retained_historical_publications":history,"ordinary_consumer_code_modified":False}
 save(commands.output/"original-source-binding.json",result)
 return result
def archive_members(raw):
 require(raw.startswith(b"!<arch>\n"),"Current publication is not an ar archive")
 at=8;long_names=None;result={}
 while at<len(raw):
  header=raw[at:at+60]
  require(len(header)==60 and header[58:60]==b"\x60\n","Malformed archive header")
  name=header[:16].decode("ascii").rstrip();extent=int(header[48:58])
  body=raw[at+60:at+60+extent]
  require(len(body)==extent,"Truncated archive member")
  if name=="//":long_names=body
  elif name not in ("/","/SYM64/"):
   if name.startswith("/") and name[1:].isdigit():
    require(long_names is not None,"Missing archive long-name table")
    start=int(name[1:]);end=long_names.index(b"/\n",start);name=long_names[start:end].decode("ascii")
   else:name=name.removesuffix("/")
   require(name and "/" not in name and name not in result,"Duplicate or unsafe native member")
   result[name]=body
  at+=60+extent+(extent&1)
 require(at==len(raw),"Archive extent differs")
 return result
def object_archive_binding(directory,profile):
 directory=Path(directory);archive=read(directory/("libtrnm_worker_"+profile+"_hia.a"))
 retained_history=common.history()["profiles"][profile]
 require(identity(archive)==retained_history["archive"],"Rebuilt native product differs from retained archive")
 require(archive==bytes.fromhex(read(ROOT/retained_history["archive_hex"]).decode("ascii")),
         "Rebuilt archive is not byte-identical to historical product")
 members=archive_members(archive)
 if profile=="task_lock":paths={name:directory/"native"/name for name in ("adapter.o","path-private.o")}
 elif profile=="ack_append":paths={name:directory/"objects"/name for name,_ in ack.static_build.MEMBERS}
 elif profile=="log_append":paths={name:directory/"objects"/name for name,_ in log.static_build.MEMBERS}
 else:paths={"ingress_update.o":directory/"ingress_update.o"}
 require(set(members)==set(paths),"Native archive member roster differs")
 require(all(read(paths[name])==body for name,body in members.items()),"Native inspection object differs from actual archive member")
 return {"archive":identity(archive),"objects":{name:identity(raw) for name,raw in members.items()},"actual_objects_equal_archive_members":True}
def production_contract(directory):
 directory=Path(directory)
 result=json.loads(read(directory/"result.json"))
 require(result["status"]=="PASS" and result["source_unchanged"] and
         result["standalone_and_log_shared_ack_byte_equal"] and not result["ordinary_worker_executed"],
         "Four actual native producers did not complete")
 require(set(result["profiles"])==set(common.PROFILES),"Native producer roster differs")
 for profile in common.PROFILES:
  object_archive_binding(directory/profile,profile)
  generated=common.verify_generated(profile,directory/profile)
  installed=common.verify_generated(profile,ROOT/common.CURRENT_REL)
  require(generated==installed,"Generated/installed publication differs")
  require(result["profiles"][profile]["manifest"]==file_identity(directory/profile/(profile+"_source.json")),
          "Native result does not bind the actual manifest")
  for name in common.PUBLICATION[profile]:
   require(read(directory/profile/name)==read(ROOT/common.CURRENT_REL/name),"Installed native bytes differ")
 for relative in ("native/append/owner.o","native/append/reader/owner.elf",*("objects/"+name for name,_ in ack.static_build.MEMBERS),*common.PUBLICATION["ack_append"]):
  require(read(directory/"ack_append"/relative)==read(directory/"log_append/ack"/relative),"Shared Ack owner/reader/object/publication differs")
 return result
def native_snapshot(produced,decisions_native,clock_native):
 result={}
 for root in (Path(produced),Path(decisions_native),Path(clock_native)):
  for p in sorted(root.rglob("*")):
   if p.is_file() and (p.suffix in (".o",".a",".elf",".hex",".ld") or p.name.endswith(("_source.json","_binding.rs"))):
    result[str(p)]=file_identity(p)
 return result
def ordinary_mapping(raw,regions):
 header,sections,_,_=ack.elf(raw)
 require(header[9]==56,"ELF load header width differs")
 segments=[struct.unpack_from("<IIQQQQQQ",raw,header[5]+i*56) for i in range(header[10])]
 observations=[]
 for label,address,extent,flags in regions:
  require(extent>0,"Empty native region")
  section=[s for s in sections.values() if s["flags"]==(6 if flags==5 else 3) and
           s["address"]<=address and address+extent<=s["address"]+s["bytes"]]
  require(len(section)==1,"Native region has no unique declared section: "+label)
  covering=[(i,p) for i,p in enumerate(segments) if p[0]==1 and
            p[3]<=address and address+extent<=p[3]+p[5]]
  require(len(covering)==1 and covering[0][1][1]==flags,"Native region has no exact protected load: "+label)
  index,segment=covering[0]
  require(segment[2]+segment[5]<=len(raw) and segment[5]<=segment[6],"Native load extent differs")
  declared=section[0]["offset"]+address-section[0]["address"]
  actual=segment[2]+address-segment[3]
  require(raw[actual:actual+extent]==raw[declared:declared+extent] and actual==declared,
          "Native actual PT_LOAD bytes differ: "+label)
  observations.append({"region":label,"address":address,"bytes":extent,"file_offset":actual,
    "identity":identity(raw[actual:actual+extent]),"segment_index":index,"segment_header_offset":header[5]+index*56,
    "segment_file_offset":segment[2],"segment_file_bytes":segment[5],"segment_alignment":segment[7],
    "segment_flags":flags})
 return observations
def native_regions(raw,produced,selected,inspection):
 _,sections,symbols,_=ack.elf(raw);table=symbols(".symtab");regions=[]
 def unique(rows,name):
  matches=[r for r in rows if r["name"]==name and r["section"]]
  require(len(matches)==1,"Current native symbol missing or duplicated: "+name);return matches[0]
 def object_region(label,path,entry):
  _,original,original_symbols,_=ack.elf(read(path))
  start=unique(table,entry)["value"]-unique(original_symbols(".symtab"),entry)["value"]
  extent=original[".text"]["bytes"];regions.append((label,start,extent,5))
  return start,original,original_symbols
 if "task_lock" in selected:
  for name,flags in ((".wtl_lock_rx",5),(".wtl_lock_rw",6)):
   row=sections[name];regions.append((name,row["address"],row["bytes"],flags))
  object_region("task-lock-path",produced/"task_lock/native/path-private.o","wtl_path_hia")
  start,original,original_symbols=object_region("task-lock-adapter",produced/"task_lock/native/adapter.o","trnm_worker_task_lock_acquire_v1")
  expected=bytearray(original[".text"]["data"]);old_symbols=original_symbols(".symtab")
  relocation=original[".rela.text"]
  require(relocation["entry_bytes"]==24 and relocation["bytes"]==96,"Retained TaskLock relocation roster differs")
  observations=[]
  for at in range(0,relocation["bytes"],24):
   offset,info,addend=struct.unpack_from("<QQq",relocation["data"],at)
   index,kind=info>>32,info&0xffffffff
   require(index<len(old_symbols) and kind in (2,4) and offset+4<=len(expected),"TaskLock relocation shape differs")
   symbol=old_symbols[index]
   if symbol["name"]:
    require(kind==4 and symbol["name"]=="wtl_path_hia" and not symbol["section"],"TaskLock named import differs")
    target=unique(table,symbol["name"])["value"]
   else:
    owner=[name for name,sec in original.items() if sec["index"]==symbol["section"]]
    require(kind==2 and symbol["info"]==3 and owner==[".wtl_lock_rx"],
            "TaskLock anonymous relocation is not the original embedded owner")
    target=sections[".wtl_lock_rx"]["address"]+symbol["value"]
   relative=target+addend-(start+offset)
   require(-(1<<31)<=relative<(1<<31),"TaskLock relocation exceeds rel32")
   struct.pack_into("<i",expected,offset,relative)
   observations.append({"offset":offset,"kind":kind,"addend":addend,"name":symbol["name"],"target":target,"relative":relative})
  require([(r["offset"],r["kind"],r["addend"],r["name"]) for r in observations]==
          [(245,4,-4,"wtl_path_hia"),(306,2,2276,""),(410,2,4324,""),(465,2,4580,"")],
          "Retained TaskLock relocation fields changed")
  text=sections[".text"];at=start-text["address"]
  require(at>=0 and at+len(expected)<=text["bytes"] and text["data"][at:at+len(expected)]==expected,
          "Complete TaskLock adapter text differs after actual relocation")
  inspection["task_lock"]["complete_adapter_text"]={"bytes":len(expected),"sha256":hashlib.sha256(expected).hexdigest(),"relocations":observations}
 if "ack_append" in selected:
  for name,flags in ((".wja_read_rx",5),(".wja_read_rw",6)):
   row=sections[name];regions.append((name,row["address"],row["bytes"],flags))
  for member,_ in ack.static_build.MEMBERS:
   object_region("ack/"+member,produced/"log_append/ack/objects"/member,ack.static_build.TEXT_ENTRIES[member])
 if "log_append" in selected:
  for member,_ in log.static_build.MEMBERS:
   object_region("log/"+member,produced/"log_append/objects"/member,log.static_build.TEXT_ENTRIES[member])
 if "ingress_flush_update" in selected:
  row=inspection["ingress"]["text"];regions.append(("ingress",row["text_address"],row["code"]["bytes"],5))
 return ordinary_mapping(raw,regions)
def decision_selection_inspection(binary,produced,decisions_native,clock_native,selected,role):
 artifact_role="unit-test" if role=="unit-test" else "ordinary"
 if "decisions" in selected or "ack_append" not in selected:
  return decisions.inspect_image(binary,decisions_native,"decisions" in selected,clock_native,
                                 artifact_role=artifact_role)
 # The retained six-member Ack archive owns the same two clock objects.
 # Its selected path must still contain no decision owner. Validate complete
 # clock object bytes, linked text, all three relocations and actual R-X loads.
 raw=read(binary);header,_,symbols,_=ack.elf(raw)
 require(header[1] in (2,3),"Ordinary Worker artifact is not an executable ELF")
 defined={row["name"] for row in symbols(".symtab") if row["section"]}
 expected={row[2] for row in decisions.native.ENTRIES}
 require(not expected & defined,"Unselected decision owner is present in the Ack Worker")
 shared={}
 for ack_name,clock_name in (("clock-adapter.o","adapter.o"),("clock-millis.o","conversion-renamed.o")):
  names=(Path(produced)/"ack_append/objects"/ack_name,
         Path(produced)/"log_append/ack/objects"/ack_name,Path(clock_native)/clock_name)
  values=[read(name) for name in names]
  require(values[0]==values[1]==values[2],"Ack/shared/decision clock object bytes differ")
  shared[ack_name]={"paths":[str(name) for name in names],"identity":identity(values[0])}
 return {"artifact":identity(raw),"selected":False,"objects":[],"artifact_role":artifact_role,
         "required_symbols":sorted(decisions.native.required_symbols(artifact_role)),
         "clock":decisions.clock_native.inspect_linked_text(raw,clock_native),
         "clock_owner":"ack_append","shared_clock_objects":shared,
         "all_unselected_decision_entries_absent":True}
def inspect(binary,produced,decisions_native,clock_native,mode,role):
 selected=set(MODES[mode]) if role in ("ordinary","unit-test") else set()
 produced=Path(produced)
 result={
  "journal":log.inspect_image(binary,produced/"log_append","ack_append" in selected,"log_append" in selected),
  "task_lock":retained.inspect_image(binary,produced/"task_lock/native","task_lock" in selected),
  "ingress":ingress.inspect_image(binary,produced/"ingress_flush_update","ingress_flush_update" in selected),
  "decisions":decision_selection_inspection(binary,produced,decisions_native,clock_native,selected,role)}
 result["current_profile_load_regions"]=native_regions(read(binary),produced,selected,result)
 return result

def combined_native_snapshot(produced,decisions_native,clock_native):
 result=native_snapshot(produced,decisions_native,clock_native)
 refs=shell_sources.fresh_native_refs()
 directory=Path(refs["static_result"]["path"]).parent
 require(directory.is_absolute() and directory.resolve(strict=True)==directory
         and not directory.is_relative_to(ROOT),"Fresh Pipe native output must be external")
 for path in sorted(directory.rglob("*")):
  require(not path.is_symlink(),"Fresh Pipe native output contains a linked path")
  if path.is_file():
   require(stat.S_ISREG(path.lstat().st_mode),"Fresh Pipe native output contains a special file")
   name=str(path);value=file_identity(path)
   require(name not in result or result[name]==value,"Native snapshot source domains disagree")
   result[name]=value
  else:require(path.is_dir(),"Fresh Pipe native output contains a special path")
 return dict(sorted(result.items()))

PIPE_ADDED_TESTS=(
 "command_runtime_exec::native_pipe::tests::empty_pipe_progress_append_and_original_eof_drop",
 "command_runtime_exec::native_pipe::tests::limit_consumes_read_but_preserves_vec_budget_and_owner",
 "command_runtime_exec::native_pipe::tests::nonblocking_preserves_flags_fd_ownership_and_rustix_error_type",
 "command_runtime_exec::native_pipe::tests::stdout_limit_does_not_read_stderr_and_shared_budget_matches",
)
PIPE_TEST_SOURCE="trillionnium/crates/trnm-worker-agent/src/command_runtime_pipe_hia_tests.rs"
PIPE_TEST_PIN={"bytes":7703,"sha256":"07f0df60dfde1fe5a8797d4f13fd16a4eeb18601e08d56468f7d57758b1ed793"}

def expected_fresh_roster(mode,suite,baseline):
 result=expected_roster(mode,suite,baseline)
 require(identity(read(ROOT/PIPE_TEST_SOURCE))==PIPE_TEST_PIN,
         "Complete selected Pipe test source differs")
 require(len(PIPE_ADDED_TESTS)==4 and len(set(PIPE_ADDED_TESTS))==4
         and not set(PIPE_ADDED_TESTS).intersection(result),
         "Selected Pipe tests already appeared in the retained baseline")
 if mode=="all-current" and suite=="trnm-worker-agent":
  result=sorted([*result,*PIPE_ADDED_TESTS])
 return result
