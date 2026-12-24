"""Refresh current14 from fresh producers after an explicit journal repair."""
from __future__ import annotations
import argparse,hashlib,json,os,stat,subprocess,traceback
from pathlib import Path
from . import common
from .build import MODULES
from hia.tests import worker_journal_original_v3 as journal

ROOT=common.ROOT
SELF="hia/platform/worker_profiles_current_v1/install_current_journal_v3.py"
BASE="8089632b9307882fdade69e20d951bcdcf6d3d15"
SCHEMA="trnm.worker-four-profiles-current-journal-installation.v1"
CHECKPOINT_SCHEMA="trnm.remote808.journal-repair-publication-checkpoint.v1"
TRANSITION_SCHEMA="trnm.worker-journal.repair-source-transition.v1"
FILES=tuple(sorted(common.CURRENT_REL+"/"+name
                   for names in common.PUBLICATION.values() for name in names))
METADATA=frozenset(name for name in FILES if name.endswith(("_source.json","_binding.rs")))
NATIVE=frozenset(FILES)-METADATA
ADDED_DOMAIN_INPUTS=frozenset((
 SELF,journal.JOURNAL_PATH,journal.READER_PATH,journal.RETAINED_READER_PATH))
require=common.require
identity=common.identity

def frame(value):
 return tuple(getattr(value,name) for name in (
  "st_dev","st_ino","st_mode","st_nlink","st_uid","st_gid",
  "st_size","st_mtime_ns","st_ctime_ns"))

def read(path):
 path=Path(path)
 require(path.is_absolute() and path.resolve(strict=True)==path,
         "Canonical journal-publication input required: "+str(path))
 with path.open("rb") as stream:
  before=os.fstat(stream.fileno())
  require(stat.S_ISREG(before.st_mode) and before.st_nlink==1,
          "Single-link regular journal-publication input required")
  raw=stream.read();after=os.fstat(stream.fileno());named=path.lstat()
 require(frame(before)==frame(after)==frame(named) and len(raw)==before.st_size,
         "Journal-publication input changed while reading")
 return raw,frame(before)

def relative(name):
 require(isinstance(name,str) and name and not Path(name).is_absolute()
         and Path(name).as_posix()==name and ".." not in Path(name).parts,
         "Canonical source-relative path required")
 return name

def ref(path):
 raw,_=read(Path(path));return {"path":str(Path(path)),"identity":identity(raw)}

def fixed(row):
 require(isinstance(row,dict) and set(row)=={"path","identity"},
         "Exact source evidence reference required")
 raw,stamp=read(Path(row["path"]))
 require(identity(raw)==row["identity"],"Source evidence identity differs")
 return raw,stamp

def fixed_json(path,sha):
 row=ref(path);require(row["identity"]["sha256"]==sha,"Source evidence SHA256 differs")
 raw,stamp=fixed(row);return json.loads(raw),row,(raw,stamp)

def capture(names):
 return {name:read(ROOT/relative(name)) for name in sorted(names)}

def source_map(value):
 require(isinstance(value,dict) and value,"Complete source map required")
 for name,pin in value.items():
  relative(name)
  require(isinstance(pin,dict) and set(pin)=={"bytes","sha256"}
          and type(pin["bytes"]) is int and pin["bytes"]>=0
          and isinstance(pin["sha256"],str) and len(pin["sha256"])==64
          and all(c in "0123456789abcdef" for c in pin["sha256"]),
          "Complete source identity required")
 return value

def git(args,output,label):
 env=dict(os.environ,GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0",LC_ALL="C")
 argv=["git","--no-optional-locks","-c","gc.auto=0",*args]
 completed=subprocess.run(argv,cwd=ROOT,env=env,capture_output=True,timeout=30,check=False)
 stdout=output/(label+".stdout.raw");stderr=output/(label+".stderr.raw")
 common.write(stdout,completed.stdout);common.write(stderr,completed.stderr)
 record={"argv":argv,"cwd":str(ROOT),"timeout_seconds":30,"exit_code":completed.returncode,
         "stdout":ref(stdout),"stderr":ref(stderr)}
 common.save(output/(label+".command.json"),record)
 require(completed.returncode==0,"Read-only Git command failed: "+label)
 return completed.stdout,record

def admin(output,label):
 raw,location=git(["rev-parse","--absolute-git-dir"],output,label+"-git-dir")
 git_dir=Path(raw.decode().strip())
 require(git_dir==ROOT/".git" and git_dir.resolve(strict=True)==git_dir and git_dir.is_dir(),
         "The actual808 private Git directory differs")
 raw,head=git(["rev-parse","--verify","HEAD"],output,label+"-head")
 require(raw==(BASE+"\n").encode(),"Journal publication parent differs")
 logical_raw,logical=git(["ls-files","--stage","-z"],output,label+"-logical-index")
 files={}
 for name in ("HEAD","index","config","config.worktree","info/sparse-checkout"):
  path=git_dir/name
  files[name]=None if not path.exists() and not path.is_symlink() else read(path)
 require(all(files[k] is not None for k in ("HEAD","index","config")),
         "Private Git administrative files missing")
 value={"base":BASE,"git_dir":str(git_dir),"logical_index":identity(logical_raw),
        "files":{name:None if row is None else
         {"identity":identity(row[0]),"physical_mode":stat.S_IMODE(row[1][2]),"frame":list(row[1])}
         for name,row in files.items()}}
 return value,{"commands":[location,head,logical],"state":value}

def checkpoint_inputs(value,transition,checkpoint_ref):
 require(value["schema"]==CHECKPOINT_SCHEMA
         and value["status"]=="RETAINED_PUBLICATION_AND_SOURCE_STATE_CAPTURED"
         and value["base"]==BASE and value["worktree"]==str(ROOT)
         and value["all_source_bytes_modes_unchanged"] is True
         and value["raw_and_logical_index_unchanged"] is True,
         "Actual pre-journal publication checkpoint required")
 require(transition["schema"]==TRANSITION_SCHEMA
         and transition["status"]=="SOURCE_TRANSITION_APPLIED_NOT_QUALIFIED"
         and transition["base"]==BASE and transition["worktree"]==str(ROOT)
         and transition["publication_checkpoint"]==checkpoint_ref
         and transition["ordinary_consumer_code_modified"] is True
         and transition["functional_equivalence_claim"] is False,
         "Explicit actual journal source transition required")
 rows=value["retained_publications"]
 require(set(FILES)<=set(rows) and len(FILES)==14 and len(METADATA)==8 and len(NATIVE)==6,
         "Checkpoint omits current14")
 before={}
 for name in FILES:
  row=rows[name]
  require(row["original"]["path"]==str(ROOT/name)
          and row["captured"]["identity"]==row["original"]["identity"]
          and type(row["physical_mode"]) is int and row["physical_mode"]&0o111==0,
          "Exact current14 checkpoint bytes and modes required")
  raw,_=fixed(row["captured"]);actual=read(ROOT/name)
  require(identity(raw)==row["original"]["identity"] and actual[0]==raw
          and stat.S_IMODE(actual[1][2])==row["physical_mode"],
          "Current publication is not its actual retained checkpoint")
  before[name]=actual
 return before

def transition_inputs(checkpoint,transition):
 old_raw,_=fixed(checkpoint["source_manifest"]);old=json.loads(old_raw)
 require(old["schema"]=="trnm.remote808.complete-source-manifest.v1"
         and old["status"]=="VERIFIED" and old["base"]==BASE
         and old["worktree"]==str(ROOT),"Original complete source manifest required")
 previous=source_map(old["files"]);previous_modes=old["physical_modes"]
 new=transition["sources_after"];current=source_map(new["files"]);modes=new["physical_modes"]
 require(set(previous_modes)==set(previous) and set(modes)==set(current)
         and set(previous)<=set(current),"Journal transition removed a retained source")
 require(all(type(mode) is int and 0<=mode<=0o777 for mode in modes.values()),
         "Actual physical source modes required")
 changes=transition["source_changes"]
 allowed={journal.JOURNAL_PATH,journal.READER_PATH,SELF,
  "hia/platform/worker_profiles_current_v1/common.py",
  "hia/platform/worker_profiles_current_v1/qualification_common.py",
  "hia/platform/worker_decisions/static_build.py",
  "hia/platform/worker_clock/static_build.py"}
 delta={name for name in current if name not in previous or current[name]!=previous[name]
        or modes[name]!=previous_modes[name]}
 require(set(changes)==delta==allowed,"Journal source change roster differs")
 for name in sorted(changes):
  before=None if name not in previous else {"identity":previous[name],"mode":previous_modes[name]}
  require(changes[name]=={"before":before,"after":{"identity":current[name],"mode":modes[name]}},
          "Journal transition before/after source binding differs")
 require(previous[journal.JOURNAL_PATH]==journal.PRIOR
         and current[journal.JOURNAL_PATH]==journal.CANDIDATE
         and previous[journal.RETAINED_READER_PATH]==current[journal.RETAINED_READER_PATH]
             ==journal.RETAINED_READER_PIN,"Historical journal source chain differs")
 journal_binding=journal.original_journal_binding(ROOT)
 require(transition["journal_source_transition"]==journal_binding,
         "Actual complete journal inverse differs from the transition")
 captured=capture(current)
 require({name:identity(row[0]) for name,row in captured.items()}==current
         and {name:stat.S_IMODE(row[1][2]) for name,row in captured.items()}==modes,
         "Actual complete post-transition source map/modes differ")
 return captured,changes,journal_binding

def compare_domain(old,new,changes):
 source_map(old);source_map(new)
 require(set(old)<=set(new) and set(new)-set(old)<=ADDED_DOMAIN_INPUTS,
         "Fresh producer lost an old input or added an undeclared input")
 delta={name for name in old if old[name]!=new[name]}
 require(delta<=set(changes),"A producer source changed outside the exact repair")
 for name in delta:
  require(changes[name]["before"] is not None
          and changes[name]["before"]["identity"]==old[name]
          and changes[name]["after"]["identity"]==new[name],
          "Producer source change differs from the journal transition")
 for name in set(new)-set(old):
  if name==journal.RETAINED_READER_PATH:
   require(new[name]==journal.RETAINED_READER_PIN,"Added retained reader differs")
  else:
   require(name in changes and new[name]==changes[name]["after"]["identity"],
           "Added producer input differs from the exact transition")
 return {"retained_count":len(old),"fresh_count":len(new),
         "changed_paths":sorted(delta),"added_paths":sorted(set(new)-set(old)),
         "all_previous_source_names_retained":True}

def generated(produced,baseline,changes):
 result_raw,result_frame=read(produced/"result.json");result=json.loads(result_raw)
 require(result["status"]=="PASS" and result["source_unchanged"] is True
         and result["standalone_and_log_shared_ack_byte_equal"] is True
         and set(result["profiles"])==set(common.PROFILES),
         "Complete actual fresh four-producer result required")
 files={};observed={str(produced/"result.json"):(result_raw,result_frame)};domains={}
 for profile in common.PROFILES:
  directory=produced/profile;manifest=common.verify_generated(profile,directory)
  raw,stamp=read(directory/(profile+"_source.json"))
  require(result["profiles"][profile]["manifest"]==identity(raw)
          and manifest["sources"]==MODULES[profile].sources(),
          "Fresh producer source closure or manifest identity differs")
  old=json.loads(baseline[common.CURRENT_REL+"/"+profile+"_source.json"][0])
  require(old["publication_namespace"]==common.NAMESPACE
          and manifest["publication_namespace"]==common.NAMESPACE,
          "Retained/current publication namespace differs")
  domains[profile]=compare_domain(old["sources"],manifest["sources"],changes)
  for name in common.PUBLICATION[profile]:
   path=directory/name;row=read(path)
   observed[str(path)]=row;files[common.CURRENT_REL+"/"+name]=row[0]
 require(set(files)==set(FILES),"Complete fresh current14 group required")
 require(all(files[name]==baseline[name][0] for name in NATIVE),
         "Actual fresh native archive or linker bytes changed")
 require(all(files[name]!=baseline[name][0] for name in METADATA),
         "The changed source map did not refresh all eight metadata files")
 return files,observed,domains

def checkpoint_admin(value,checkpoint):
 expected=checkpoint["actual_repository_before_after"]
 require(expected["head"]==value["base"]==BASE
         and expected["index_entries"]==value["logical_index"],
         "Actual parent or logical index differs from the pre-repair checkpoint")
 keys={"HEAD":"head_file","index":"raw_index","config":"shared_config",
       "config.worktree":"worktree_config","info/sparse-checkout":"sparse_checkout"}
 for name,key in keys.items():
  old=expected[key];new=value["files"][name]
  require((old is None and new is None) or
          (old is not None and new is not None
           and old["identity"]==new["identity"]
           and old["physical_mode"]==new["physical_mode"]),
          "Actual Git administrative bytes/mode differ from checkpoint: "+name)

def install_bytes(files,baseline,progress):
 descriptors={}
 try:
  for name in sorted(METADATA):
   path=ROOT/name;fd=os.open(path,os.O_RDWR|os.O_NOFOLLOW);descriptors[name]=fd
   require(frame(os.fstat(fd))==baseline[name][1]
           and frame(path.lstat())==baseline[name][1],
           "Publication changed before its descriptor was acquired")
  require(capture(FILES)==baseline,"Current14 changed before the first write")
  for name in sorted(METADATA):
   fd=descriptors[name];raw=files[name]
   require(frame(os.fstat(fd))==baseline[name][1]
           and frame((ROOT/name).lstat())==baseline[name][1],
           "Publication changed before its controlled write")
   progress.append({"path":name,"bytes_written":0,"fsynced":False})
   os.lseek(fd,0,os.SEEK_SET);position=0
   while position<len(raw):
    written=os.write(fd,raw[position:]);require(written>0,"Publication write made no progress")
    position+=written;progress[-1]["bytes_written"]=position
   os.ftruncate(fd,len(raw));os.fsync(fd);progress[-1]["fsynced"]=True
   current=read(ROOT/name)
   require(current[0]==raw and current[1][:6]==baseline[name][1][:6],
           "Publication readback or original inode/mode differs")
 finally:
  for fd in descriptors.values():os.close(fd)

def refresh(produced,checkpoint_path,checkpoint_sha,transition_path,transition_sha,receipt):
 produced=Path(produced).absolute();receipt=Path(receipt).absolute()
 require(produced.resolve(strict=True)==produced and produced.is_dir()
         and ROOT!=produced and ROOT not in produced.parents and produced not in ROOT.parents,
         "Fresh external four-producer directory required")
 require(receipt.parent.resolve(strict=True)==receipt.parent
         and not receipt.exists() and not receipt.is_symlink()
         and ROOT not in receipt.parents and produced not in receipt.parents,
         "New external installation receipt required")
 output=receipt.parent/(receipt.stem+"-journal-v3")
 require(not output.exists() and not output.is_symlink()
         and output not in produced.parents,"New journal installation support output required")
 output.mkdir(mode=0o700)
 report={"schema":SCHEMA,"status":"FAIL","base":BASE,"worktree":str(ROOT),
         "ordinary_worker_executed":False,"node_executed":False,"cargo_executed":False,
         "native_entry_executed":False,"publication_only":True,
         "ordinary_consumer_code_modified":True,"functional_equivalence_claim":False,
         "write_progress":[]}
 try:
  checkpoint,checkpoint_ref,checkpoint_before=fixed_json(checkpoint_path,checkpoint_sha)
  transition,transition_ref,transition_before=fixed_json(transition_path,transition_sha)
  report.update(publication_checkpoint=checkpoint_ref,journal_transition=transition_ref)
  baseline=checkpoint_inputs(checkpoint,transition,checkpoint_ref)
  all_sources,changes,journal_binding=transition_inputs(checkpoint,transition)
  nonpublication={n:v for n,v in all_sources.items() if n not in FILES}
  require(set(FILES)<=set(all_sources),"Complete source domain omits current14")
  history=common.history()
  admin_before,admin_evidence_before=admin(output,"before")
  checkpoint_admin(admin_before,checkpoint)
  report["git_before"]=admin_evidence_before
  files,produced_before,domains=generated(produced,baseline,changes)
  evidence_refs=[checkpoint["source_manifest"],
   *[checkpoint["retained_publications"][name]["captured"] for name in FILES]]
  evidence_before={row["path"]:fixed(row) for row in evidence_refs}
  require(capture(nonpublication)==nonpublication and capture(FILES)==baseline,
          "Complete source/publication interval changed before installation")
  require(journal.original_journal_binding(ROOT)==journal_binding,
          "Journal exact binding changed before installation")
  for path,value in produced_before.items():
   require(read(Path(path))==value,"Fresh produced input changed before installation")
  install_bytes(files,baseline,report["write_progress"])
  installed=capture(FILES)
  require(all(installed[name][0]==files[name] for name in FILES),
          "Installed current14 readback differs")
  require(all(installed[name]==baseline[name] for name in NATIVE),
          "A retained native/linker file changed during metadata refresh")
  require(all(installed[name][1][:6]==baseline[name][1][:6] for name in METADATA),
          "An existing metadata inode/mode changed")
  require(capture(nonpublication)==nonpublication and common.history()==history,
          "Nonpublication source or historical publication changed")
  for profile in common.PROFILES:common.verify_generated(profile,ROOT/common.CURRENT_REL)
  for path,value in produced_before.items():
   require(read(Path(path))==value,"Fresh produced input changed during installation")
  for path,value in evidence_before.items():
   require(read(Path(path))==value,"Retained publication/source evidence changed")
  require(fixed(checkpoint_ref)==checkpoint_before and fixed(transition_ref)==transition_before
          and journal.original_journal_binding(ROOT)==journal_binding,
          "Journal checkpoint, transition, or exact source chain changed")
  admin_after,admin_evidence_after=admin(output,"after")
  require(admin_after==admin_before,"Git administrative bytes, frames, or logical index changed")
  report.update(status="PASS",produced=ref(produced/"result.json"),
   files={Path(name).name:identity(files[name]) for name in FILES},
   publication_paths={name:identity(files[name]) for name in FILES},
   changed_paths=sorted(METADATA),preserved_native_paths=sorted(NATIVE),
   source_domain_changes=domains,journal_source_binding=journal_binding,
   source_count=len(all_sources),nonpublication_source_count=len(nonpublication),
   old_publication={name:{"identity":identity(row[0]),"physical_mode":stat.S_IMODE(row[1][2])}
                    for name,row in baseline.items()},
   complete_old_current14_snapshot_bound=True,eight_metadata_files_refreshed=True,
   six_native_and_linker_files_byte_and_frame_unchanged=True,
   current_metadata_original_inode_and_mode_preserved=True,
   nonpublication_source_unchanged=True,retained_historical_publication_unchanged=True,
   all_old_producer_source_names_retained=True,
   raw_and_logical_index_unchanged=True,head_and_index_unchanged=True,
   produced_and_retained_evidence_intervals_unchanged=True,
   git_after=admin_evidence_after)
 except BaseException as error:
  report["error"]={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
  report["partial_writes_are_not_a_success"]=True
  common.save(receipt,report)
  raise
 common.save(receipt,report)
 return report

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument("--produced",type=Path,required=True)
 parser.add_argument("--publication-checkpoint",type=Path,required=True)
 parser.add_argument("--publication-checkpoint-sha256",required=True)
 parser.add_argument("--journal-transition",type=Path,required=True)
 parser.add_argument("--journal-transition-sha256",required=True)
 parser.add_argument("--receipt",type=Path,required=True)
 args=parser.parse_args()
 result=refresh(args.produced,args.publication_checkpoint,args.publication_checkpoint_sha256,
                args.journal_transition,args.journal_transition_sha256,args.receipt)
 print(json.dumps({"status":result["status"],"files":len(result["files"]),
                   "changed_paths":result["changed_paths"]},sort_keys=True))

if __name__=="__main__":main()
