"""Refresh the four current Worker profiles from an actual published DirectoryJoint27 parent.

The original installer and historical refresher remain unchanged. Complete
committed parent and generated publication validation precedes the first write.
Native archives and linker sections remain byte-identical to that real parent.
"""
from __future__ import annotations
import argparse,hashlib,json,os,re,stat,subprocess
from pathlib import Path
from . import common
from .build import MODULES
from . import qualification_common_inherited_v4 as q
from . import parent_inherited_v4 as current_parent
SCHEMA="trnm.worker-four-profiles-inherited-parent-refresh.v4"
def git(*args,input_bytes=None):
 env=dict(os.environ,GIT_OPTIONAL_LOCKS="0",GIT_NO_LAZY_FETCH="1",GIT_NO_REPLACE_OBJECTS="1",GIT_TERMINAL_PROMPT="0")
 observed=subprocess.run(["git","--no-optional-locks","-c","gc.auto=0","-c","maintenance.auto=false",
                          "-C",str(common.ROOT),*args],input=input_bytes,capture_output=True,env=env,timeout=180)
 common.require(observed.returncode==0,"Current-parent Git read failed with lazy fetch disabled: "+
                observed.stderr.decode(errors="replace"))
 return observed.stdout
def administrative_state():
 result={"head":git("rev-parse","HEAD"),"index_entries":git("ls-files","--stage","-z")}
 for name in ("HEAD","index","config","config.worktree","info/sparse-checkout"):
  value=Path(git("rev-parse","--git-path",name).decode().strip())
  path=(value if value.is_absolute() else common.ROOT/value).resolve()
  result[name]=common.read(path) if path.exists() else None
 return result
def parent_publication(parent,proof):
 common.require(re.fullmatch("[0-9a-f]{40}",parent) and proof["base"]==parent
   and proof["schema"]=="trnm.worker-current-inherited-shell.published-parent-binding.v4"
   and proof["status"]=="PASS" and proof["all_recorded_parent_source_bytes_match_committed_git"] is True
   and proof["parent_decision_archive_members"]==31 and proof["parent_clock_archive_members"]==2
   and proof["ordinary_required_symbols"]==30 and proof["unit_required_symbols"]==31
   and proof["old_thirty_to_thirty_one_admission_executed"] is False
   and proof["parent_qualification_used_as_current"] is False,
   "Actual published DirectoryJoint27 inherited-parent proof differs")
 baseline_ref=proof["baseline_report"]
 baseline_raw=q.read(baseline_ref["path"])
 common.require(q.identity(baseline_raw)==baseline_ref["identity"],
   "Actual DirectoryJoint27 external complete Worker baseline changed")
 _,_,_,verified=current_parent.verify_parent(common.ROOT,baseline_ref["path"],
   baseline_ref["identity"]["sha256"],parent,q)
 common.require(verified==proof,
   "Actual DirectoryJoint27 inherited-parent proof does not reproduce from its committed reports and Git sources")
 common.require(proof["retained_journal_source_binding"]==current_parent.source.historical.retained_journal_binding(common.ROOT)
   and len(proof["journal_repair_tests_inherited_from_parent"])==7
   and proof["inherited_cases_added_again"] is False,
   "Inherited refresh must retain the repaired journal and exactly its original seven cases")
 post_ref=proof["source_commit_binding"]
 captured=proof["committed_capture"]
 capture_ref={"path":str(common.ROOT/captured["relative_path"]),"identity":captured["identity"]}
 post_raw=q.read(post_ref["path"]);capture_raw=q.read(capture_ref["path"])
 common.require(q.identity(post_raw)==post_ref["identity"] and q.identity(capture_raw)==capture_ref["identity"],
                "Actual DirectoryJoint27 capture/post bytes changed")
 post=json.loads(post_raw);capture=json.loads(capture_raw)
 common.require(post["schema"]=="trnm.directory-joint27.source-commit.v1" and post["status"]=="PASS"
   and capture["schema"]=="trnm.directory-joint27.qualification-capture.v1" and capture["status"]=="PASS"
   and post["commit"]==parent and post["tree"]==proof["tree"]
   and post["parent"]==capture["base"]==proof["previous_commit"]
   and post["all_qualified_sources_match_committed_blobs"] is True
   and post["all_source_physical_modes_match_capture"] is True
   and post["execution_source_index_modified"] is False
   and post["original_hooks_enabled"] is True
   and post["historical_reports_relabelled"] is False and post["tests_reexecuted"] is False
   and capture["source_bytes_and_modes_captured"] is True
   and capture["source_index_modified"] is False and capture["tests_reexecuted"] is False
   and capture["historical_reports_relabelled"] is False
   and post["sources"]==capture["sources"]
   and post["qualified_source_count"]==len(capture["sources"])
   and post["qualified_capture"]["identity"]==q.identity(capture_raw),
   "Actual DirectoryJoint27 parent source/capture binding differs")
 common.require(q.read(post["qualified_capture"]["path"])==capture_raw,
                "Original qualified DirectoryJoint27 capture differs from its committed copy")
 protected={post["execution_worktree"],post["publication_worktree"],*capture["protected_before_after"]}
 common.require(proof["qualification_worktree"]==str(common.ROOT)
   and all(common.ROOT!=Path(path) and not common.ROOT.is_relative_to(Path(path))
           and not Path(path).is_relative_to(common.ROOT) for path in protected),
   "Inherited refresh requires a new worktree disjoint from all actual DirectoryJoint27 execution/publication trees")
 common.require(git("rev-parse","HEAD").decode().strip()==parent
   and git("rev-parse",parent+"^{tree}").decode().strip()==proof["tree"],
   "Actual DirectoryJoint27 parent HEAD/tree differs")
 expected={name for files in common.PUBLICATION.values() for name in files}
 raw_tree=git("ls-tree","-r","-z",parent,"--",common.CURRENT_REL)
 tree={}
 for row in raw_tree.split(b"\0"):
  if not row:continue
  header,name=row.split(b"\t",1);mode,kind,oid=header.decode().split();name=name.decode()
  rel=Path(name).relative_to(common.CURRENT_REL).as_posix()
  common.require(rel in expected and rel not in tree and kind=="blob" and mode in ("100644","100755"),
                 "Actual parent publication tree contains an unexpected entry")
  tree[rel]={"mode":mode,"blob":oid}
 common.require(set(tree)==expected,"Actual parent current namespace is incomplete")
 oids=[tree[name]["blob"] for name in sorted(tree)]
 raw=git("cat-file","--batch",input_bytes=("\n".join(oids)+"\n").encode())
 at=0;contents={}
 for name in sorted(tree):
  end=raw.find(b"\n",at);common.require(end>=at,"Missing parent blob framing")
  header=raw[at:end].decode().split();at=end+1
  common.require(len(header)==3 and header[0]==tree[name]["blob"] and header[1]=="blob" and header[2].isdigit(),
                 "Actual parent publication blob is absent")
  size=int(header[2]);body=raw[at:at+size];at+=size
  common.require(len(body)==size and raw[at:at+1]==b"\n","Truncated actual parent publication blob");at+=1
  common.require(hashlib.sha1(b"blob "+str(size).encode()+b"\0"+body,usedforsecurity=False).hexdigest()==tree[name]["blob"],
                 "Actual parent publication Git OID differs")
  path=common.CURRENT_REL+"/"+name;row=post["sources"][path];captured=capture["sources"][path]
  common.require(set(row)==set(captured)=={"bytes","sha256","mode","blob","posix_mode"}
    and tree[name]=={key:row[key] for key in ("mode","blob")}
    and row==captured
    and q.identity(body)=={key:row[key] for key in ("bytes","sha256")}
    and type(row["posix_mode"]) is int and 0<=row["posix_mode"]<=0o7777
    and bool(row["posix_mode"]&0o111)==(row["mode"]=="100755"),
    "Parent publication differs from the exact captured and committed source")
  tree[name]["posix_mode"]=row["posix_mode"]
  contents[name]=body
 common.require(at==len(raw),"Unexpected trailing parent publication bytes")
 return contents,tree,{post_ref["path"]:post_raw,capture_ref["path"]:capture_raw,
                       post["qualified_capture"]["path"]:capture_raw,baseline_ref["path"]:baseline_raw}

def refresh_plan(before,generated):
 expected={name for files in common.PUBLICATION.values() for name in files}
 refreshable={name for name in expected if name.endswith(("_source.json","_binding.rs"))}
 common.require(set(before)==set(generated)==expected,"Complete fourteen-file current publication required")
 fixed=expected-refreshable
 common.require(all(before[name]==generated[name] for name in fixed),
                "Current-parent refresh changed a native archive or linker section")
 changed=sorted(name for name in expected if before[name]!=generated[name])
 common.require(set(changed)<=refreshable,"Unreviewed current publication refresh")
 return {"changed":changed,"unchanged_native_or_linker_files":sorted(fixed),
         "files":{name:common.identity(generated[name]) for name in sorted(expected)}}
def source_delta(before,after,generated,changed):
 expected=dict(before)
 for name in changed:
  path=common.CURRENT_REL+"/"+name
  common.require(path in before,"Installed parent publication is absent from full Worker source closure")
  expected[path]=common.identity(generated[name])
 common.require(after==expected,"Source outside the explicit current publication refresh changed")
def replace_existing(path,previous,raw):
 path=Path(path);before=path.stat()
 common.require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and common.read(path)==previous,
                "Parent publication changed before refresh")
 fd=os.open(path,os.O_RDWR|os.O_NOFOLLOW)
 with os.fdopen(fd,"r+b") as stream:
  actual=os.fstat(stream.fileno())
  common.require((actual.st_dev,actual.st_ino,actual.st_mode,actual.st_size,actual.st_mtime_ns,actual.st_ctime_ns)==
                 (before.st_dev,before.st_ino,before.st_mode,before.st_size,before.st_mtime_ns,before.st_ctime_ns)
                 and stream.read()==previous,"Parent publication descriptor changed")
  stream.seek(0);stream.write(raw);stream.truncate();stream.flush();os.fsync(stream.fileno())
 common.require(common.read(path)==raw and stat.S_IMODE(path.stat().st_mode)==stat.S_IMODE(before.st_mode),
                "Refreshed publication byte/mode readback differs")
def install(produced,parent,parent_binding,parent_binding_sha256):
 current_parent.source._bound(common.ROOT)
 produced=Path(produced).absolute();parent_binding=Path(parent_binding).absolute()
 for path in (produced,parent_binding):
  common.require(path.resolve(strict=True)==path and not path.is_relative_to(common.ROOT),
                 "Current-parent producer/proof must remain canonical external evidence")
 proof_raw=q.read(parent_binding);common.require(q.identity(proof_raw)["sha256"]==parent_binding_sha256,
                                               "Actual parent proof identity differs")
 proof=json.loads(proof_raw)
 before_admin=administrative_state()
 parent_files,parent_tree,original_refs=parent_publication(parent,proof)
 producer_raw=common.read(produced/"result.json");producer=json.loads(producer_raw)
 common.require(producer["status"]=="PASS" and producer["source_unchanged"]
   and producer["standalone_and_log_shared_ack_byte_equal"] and producer["ordinary_worker_executed"] is False
   and set(producer["profiles"])==set(common.PROFILES),"Incomplete actual fresh four-profile producer result")
 destination=common.ROOT/common.CURRENT_REL
 common.require(destination.is_dir() and not destination.is_symlink()
   and destination.resolve(strict=True)==destination and {p.name for p in destination.iterdir()}==set(parent_files),
   "Existing current namespace is incomplete or has additional entries")
 for name,raw in parent_files.items():
  path=destination/name
  common.require(common.read(path)==raw
    and stat.S_IMODE(path.stat().st_mode)==parent_tree[name]["posix_mode"]
    and bool(path.stat().st_mode&0o111)==(parent_tree[name]["mode"]=="100755"),
    "Installed current publication differs from the captured parent bytes or physical mode: "+name)
 original_history=common.history();before_sources=q.sources();generated={}
 original_refs.update({str(parent_binding):proof_raw,str(produced/"result.json"):producer_raw})
 for profile in common.PROFILES:
  directory=produced/profile;manifest=common.verify_generated(profile,directory)
  common.require(producer["profiles"][profile]["manifest"]==common.identity(common.read(directory/(profile+"_source.json")))
    and manifest["sources"]==MODULES[profile].sources(),"Fresh producer manifest/source closure differs")
  for name in common.PUBLICATION[profile]:
   generated[name]=common.read(directory/name);original_refs[str(directory/name)]=generated[name]
 plan=refresh_plan(parent_files,generated)
 common.require(q.sources()==before_sources and administrative_state()==before_admin,
                "Source/index changed before the complete refresh validation")
 for path,raw in original_refs.items():common.require(q.read(path)==raw,"Original fresh/parent evidence changed before refresh")
 # Existing file descriptors preserve inode, ownership, ACLs and mode. Unknown
 # or failed execution is never automatically retried against a partial result.
 for name in plan["changed"]:replace_existing(destination/name,parent_files[name],generated[name])
 for name,raw in generated.items():common.require(common.read(destination/name)==raw,"Complete current refresh differs")
 for profile in common.PROFILES:common.verify_generated(profile,destination)
 source_delta(before_sources,q.sources(),generated,plan["changed"])
 common.require(common.history()==original_history,"Retained historical publication changed")
 common.require(administrative_state()==before_admin,"Refresh changed actual parent HEAD/index/config")
 common.require(current_parent.source.historical.retained_journal_binding(common.ROOT)==proof["retained_journal_source_binding"],
                "Current publication refresh changed retained journal source")
 for path,raw in original_refs.items():common.require(q.read(path)==raw,"Original fresh/parent evidence changed during refresh")
 return {"schema":SCHEMA,"status":"PASS","parent":parent,"parent_tree":proof["tree"],
  "parent_baseline_binding":{"path":str(parent_binding),"identity":q.identity(proof_raw)},
  "files":plan["files"],"changed_paths":[common.CURRENT_REL+"/"+name for name in plan["changed"]],
  "unchanged_native_or_linker_files":{name:common.identity(parent_files[name]) for name in plan["unchanged_native_or_linker_files"]},
  "permitted_existing_refreshes":"four source manifests and four typed bindings",
  "complete_parent_namespace_checked_against_actual_git_blobs":True,
  "retained_historical_publication_unchanged":True,"nonpublication_source_unchanged":True,
  "original_parent_head_index_config_unchanged":True,"original_evidence_interval_unchanged":True,
  "source_count_before":len(before_sources),"source_count_after":len(q.sources()),
  "retained_journal_source_binding":proof["retained_journal_source_binding"],
  "parent_journal_functional_change":True,"journal_modified_in_this_cohort":False,
  "ordinary_consumer_code_modified":False,"functional_equivalence_claim":False,
  "parent_shell_change_retained":True,"shell_modified_in_this_cohort":False,
  "prior_thirty_one_decision_members_inherited":True,
  "old_thirty_to_thirty_one_admission_executed":False,
  "ordinary_worker_executed":False,"node_or_research_targets_executed":False,
  "production_activation":False,"package_retirement_accepted":False}
def main():
 parser=argparse.ArgumentParser(description=__doc__)
 for name in ("produced","parent-baseline-binding","receipt"):parser.add_argument("--"+name,required=True,type=Path)
 parser.add_argument("--parent",required=True);parser.add_argument("--parent-baseline-binding-sha256",required=True)
 args=parser.parse_args()
 common.require(args.receipt.is_absolute() and args.receipt.parent.resolve(strict=True)==args.receipt.parent
   and not os.path.lexists(args.receipt) and not args.receipt.is_relative_to(common.ROOT),
   "Fresh external installation receipt required")
 result=install(args.produced,args.parent,args.parent_baseline_binding,args.parent_baseline_binding_sha256)
 common.save(args.receipt,result)
 print(json.dumps({"status":result["status"],"parent":result["parent"],"files":len(result["files"]),
                   "changed_publication_files":len(result["changed_paths"]),"ordinary_worker_executed":False},sort_keys=True))
if __name__=="__main__":main()
