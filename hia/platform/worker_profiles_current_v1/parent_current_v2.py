"""Bind a published current-profile parent while preserving the shell source gates.

The retained remote-v16 and shell readers are unchanged. No product or native
entry is executed by this admission module.
"""
from __future__ import annotations
import argparse,json,os,re,stat
from pathlib import Path
from hia.platform.worker_shell_program_v1 import parent_current as shell_parent
from hia.platform.worker_shell_program_v1 import source_preservation as shell_source
COMMIT_SCHEMA="trnm.remote808.source-commit.v1"
CAPTURE_SCHEMA="trnm.remote808.qualification-capture.v1"
BINDING_SCHEMA="trnm.worker-current-profiles.published-parent-binding.v2"
HISTORICAL_PARENT="8089632b9307882fdade69e20d951bcdcf6d3d15"
RETAINED_PINS={
 "hia/platform/worker_profiles_current_v1/common.py": {
  "bytes": 5756,
  "sha256": "f12778b3833caba73ec0063f1a62adf15e4894a5e43244742dc63a5bf9fb57d7"
 },
 "hia/platform/worker_profiles_current_v1/install_current_journal_v3.py": {
  "bytes": 20260,
  "sha256": "dd94143e263e353ccff611d4325bea2ba3adb7df3cbd5ae49cbaba1372a038b6"
 },
 "hia/platform/worker_profiles_current_v1/parent_remote_v16.py": {
  "bytes": 13556,
  "sha256": "25191e8d40c581e9f054f9e57e6c49b50f1e638343f2b9a346042bb5e9341d50"
 },
 "hia/platform/worker_profiles_current_v1/qualification_common.py": {
  "bytes": 24836,
  "sha256": "fbcd236f88952627852dd247e2fcfc60790ff5793b2a3814e4b026e9dbbe8a06"
 },
 "hia/platform/worker_profiles_current_v1/qualify_current_parent_v2.py": {
  "bytes": 12843,
  "sha256": "9e50592275d75ec6a4ab6094e91a8a68d3b64f4448226a261712913cf5cc10c0"
 },
 "hia/platform/worker_profiles_current_v1/qualify_shell_program.py": {
  "bytes": 12868,
  "sha256": "a315d4b3afbdc5f55981272bb147aa9937ef35d61f240152d3167cf12ea0b969"
 },
 "hia/platform/worker_shell_program_v1/parent_current.py": {
  "bytes": 15889,
  "sha256": "8d2d583528c64d3769d174046d9bc6e7b05815de9e63c4825c8ba9c5c4ede0a2"
 },
 "hia/platform/worker_shell_program_v1/source_preservation.py": {
  "bytes": 17697,
  "sha256": "d951009d35509b15de7a12428f3da8778d1f25b35086d647c400a789fae00fd2"
 },
 "hia/tests/worker_journal_original_v2.py": {
  "bytes": 5548,
  "sha256": "ad1c489432e54c57377ec08892dc1952bda929bc211122512e3d01c3af84d24f"
 },
 "hia/tests/worker_journal_original_v3.py": {
  "bytes": 18231,
  "sha256": "08c06b056e3ac6072818b597641ba23356535a1b250c1c9abdad0a4cd2c95719"
 },
 "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs": {
  "bytes": 42158,
  "sha256": "d21b7835b49726447edbe40295663e40a314fb52ad967ad3f90b1fdf52814c15"
 }
}
require=shell_source.require
identity=shell_source.identity
git=shell_parent.git

def reference(row):
 require(isinstance(row,dict) and set(row)=={"path","identity"},"An exact external reference is required")
 pin=row["identity"]
 require(isinstance(pin,dict) and set(pin)=={"bytes","sha256"} and type(pin["bytes"]) is int
   and pin["bytes"]>=0 and isinstance(pin["sha256"],str)
   and re.fullmatch("[0-9a-f]{64}",pin["sha256"]) is not None,"External byte identity differs")
 p=Path(row["path"]);require(p.is_absolute(),"External evidence path must be absolute")
 return p

def fixed(row):
 p=reference(row);require(p.resolve(strict=True)==p,"External parent evidence is aliased")
 before=p.lstat()
 require(stat.S_ISREG(before.st_mode) and before.st_nlink==1,"External parent evidence is not a single regular file")
 raw=p.read_bytes();after=p.lstat()
 fields=("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
 require(all(getattr(before,k)==getattr(after,k) for k in fields) and identity(raw)==row["identity"],
   "External parent evidence changed or differs from its fixed identity")
 return raw

def parent_fields(policy):
 require(isinstance(policy,dict) and policy.get("status")=="BOUND_TO_ACTUAL_CURRENT_CONVERGENCE_PARENT"
   and policy.get("historical_incoming_commit")==HISTORICAL_PARENT,
   "Actual published current-convergence parent remains pending")
 parent=policy.get("actual_parent")
 require(isinstance(parent,dict) and isinstance(parent.get("commit"),str)
   and re.fullmatch("[0-9a-f]{40}",parent["commit"]) is not None
   and isinstance(parent.get("tree"),str) and re.fullmatch("[0-9a-f]{40}",parent["tree"]) is not None
   and parent.get("previous_commit")==HISTORICAL_PARENT and parent["commit"]!=HISTORICAL_PARENT,
   "Actual published parent commit/tree/sole predecessor are required")
 require("source_commit_binding" in parent,"Actual parent source-commit binding has not been supplied")
 reference(parent["source_commit_binding"])
 require(isinstance(parent.get("journal_source_transition"),dict)
   and set(parent["journal_source_transition"])=={"relative_path","identity","blob","mode"},
   "The committed original journal transition must be explicitly bound")
 return parent

def retained_sources(root=None):
 if root is None:
  from . import common
  root=common.ROOT
 root=Path(root)
 require(root.is_absolute() and root.resolve(strict=True)==root,"Canonical current-parent worktree required")
 for name,pin in RETAINED_PINS.items():
  require(identity(shell_source.read(root,name)[0])==pin,"Retained current-parent source changed: "+name)
 policy=shell_source.contract(root);parent_fields(policy)
 return policy

def administrative_state(root):
 values={}
 for name in ("HEAD","index","config","config.worktree","info/sparse-checkout"):
  value=Path(git(root,["rev-parse","--git-path",name]).decode().strip())
  path=value if value.is_absolute() else root/value
  if path.exists():
   path=path.resolve(strict=True);before=path.stat();raw=path.read_bytes();after=path.stat()
   require(stat.S_ISREG(before.st_mode)
     and all(getattr(before,k)==getattr(after,k) for k in
       ("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")),
     "Repository administration changed while reading")
   values[name]={"path":str(path),"identity":identity(raw),"physical_mode":stat.S_IMODE(before.st_mode)}
  else:
   require(not path.is_symlink(),"Dangling repository administration path");values[name]=None
 index=git(root,["ls-files","--stage","-z"])
 status=git(root,["status","--porcelain=v1","-z","--untracked-files=all"])
 return {"head":git(root,["rev-parse","HEAD"]).decode().strip(),
   "tree":git(root,["rev-parse","HEAD^{tree}"]).decode().strip(),
   "index_entries":identity(index),"status":{"identity":identity(status),"hex":status.hex()},
   "raw_administration":values}

def preflight_parent_contract(root,base,baseline_path,expected_sha):
 policy=retained_sources(root);parent=parent_fields(policy)
 require(base==parent["commit"] and expected_sha==parent["qualification"]["identity"]["sha256"],
   "Actual published parent or qualification reference differs")
 require(shell_parent.preflight_parent_contract(root,base,baseline_path,expected_sha)==policy,
   "Retained shell parent policy differs")
 return policy

def committed_sources(root,base,post,capture):
 rows=shell_parent.git_reference.tree_entries(git(root,["ls-tree","-r","-z",base]))
 sources=post["sources"]
 require(isinstance(sources,dict) and sources and sources==capture["sources"]
   and post["qualified_source_count"]==len(sources)
   and capture["facts"]["captured_source_count"]==len(sources),"Actual capture/post complete source roster differs")
 names=sorted(sources)
 for offset in range(0,len(names),128):
  part=names[offset:offset+128];oids=[]
  for name in part:
   shell_source.relative(name);row=sources[name]
   require(set(row)=={"bytes","sha256","mode","blob","posix_mode"} and name in rows
     and rows[name]["kind"]=="blob" and row["mode"] in ("100644","100755")
     and rows[name]["mode"]==row["mode"] and rows[name]["blob"]==row["blob"]
     and type(row["posix_mode"]) is int and 0<=row["posix_mode"]<=0o7777
     and ("100755" if row["posix_mode"]&0o111 else "100644")==row["mode"],
     "Captured complete source Git mode or path differs: "+name)
   if row["blob"] not in oids:oids.append(row["blob"])
  raw=git(root,["cat-file","--batch"],("\n".join(oids)+"\n").encode())
  at=0;pins={}
  for oid in oids:
   end=raw.find(b"\n",at);require(end>=at,"Missing immutable parent blob header")
   header=raw[at:end].decode().split()
   require(len(header)==3 and header[:2]==[oid,"blob"] and header[2].isdigit(),
     "Immutable parent blob header differs")
   length=int(header[2]);begin=end+1;body=raw[begin:begin+length];at=begin+length
   require(len(body)==length and raw[at:at+1]==b"\n","Truncated immutable parent blob");at+=1
   require(shell_source.blob(body)==oid,"Immutable parent Git object bytes differ")
   pins[oid]=identity(body)
  require(at==len(raw),"Unexpected parent blob batch suffix")
  for name in part:
   require(pins[sources[name]["blob"]]=={k:sources[name][k] for k in ("bytes","sha256")},
     "Complete captured source differs from actual committed bytes: "+name)
 return len(sources)

def publication_binding(root,base,policy):
 parent=parent_fields(policy);post_ref=parent["source_commit_binding"]
 post_raw=fixed(post_ref);post=json.loads(post_raw)
 require(post["schema"]==COMMIT_SCHEMA and post["status"]=="PASS"
   and post["commit"]==base==parent["commit"] and post["tree"]==parent["tree"]
   and post["parent"]==parent["previous_commit"]==HISTORICAL_PARENT,
   "Actual source-commit binding does not name this published parent")
 for key in ("all_qualified_sources_match_committed_blobs","all_source_physical_modes_match_capture",
             "original_hooks_enabled"):
  require(post[key] is True,"Actual source-commit proof omitted a complete gate: "+key)
 for key in ("execution_source_index_modified","historical_reports_relabelled","tests_reexecuted"):
  require(post[key] is False,"Actual source-commit scope differs: "+key)
 require(str(root) not in (post["execution_worktree"],post["publication_worktree"]),
   "A new qualification worktree is required")
 capture_ref=post["qualified_capture"];capture_raw=fixed(capture_ref)
 require(capture_raw==shell_parent.committed(root,base,parent["capture"]),
   "Original capture does not equal the actual committed capture")
 capture=json.loads(capture_raw)
 require(capture["schema"]==CAPTURE_SCHEMA and capture["status"]=="PASS"
   and capture["base"]==HISTORICAL_PARENT
   and capture["source_bytes_and_modes_captured"] is True
   and capture["source_index_modified"] is False and capture["tests_reexecuted"] is False
   and capture["historical_reports_relabelled"] is False,
   "Actual complete captured-source provenance differs")
 protected={post["execution_worktree"],post["publication_worktree"],*capture["protected_before_after"]}
 require(all(root!=Path(path) and not root.is_relative_to(Path(path))
   and not Path(path).is_relative_to(root) for path in protected),
   "Parent admission requires a new disjoint worktree")
 for field in ("capture","qualification","worker_source_before","worker_source_after","journal_source_transition"):
  row=parent[field];body=shell_parent.committed(root,base,row)
  require(post["publication_identities"][row["relative_path"]]==identity(body)==row["identity"],
   "Committed report is not bound by the actual source-commit proof")
 count=committed_sources(root,base,post,capture)
 require(fixed(post_ref)==post_raw and fixed(capture_ref)==capture_raw,
   "Original capture/post changed during complete Git verification")
 return post_ref,capture_ref,count

def verify_parent(root,baseline_path,expected_sha,base,current):
 root=Path(root)
 policy=preflight_parent_contract(root,base,baseline_path,expected_sha);parent=parent_fields(policy)
 before=administrative_state(root)
 require(before["head"]==base and before["tree"]==parent["tree"],"Current worktree parent differs")
 # Retain all nine-profile, thirty-parent-object, source-snapshot, original-test
 # and complete archive checks in the previously reviewed shell reader.
 report,rosters,report_identity,retained=shell_parent.verify_parent(
   root,baseline_path,expected_sha,base,current)
 post_ref,capture_ref,count=publication_binding(root,base,policy)
 require(retained["parent_journal_source_binding"]==shell_source.retained_journal_binding(root)
   and retained["parent_journal_functional_change"] is True
   and retained["journal_modified_in_this_cohort"] is False,
   "Actual published journal repair was not retained unchanged")
 after=administrative_state(root)
 require(after==before and retained_sources(root)==policy,
   "Actual parent inputs or worktree administration changed")
 proof={"schema":BINDING_SCHEMA,"status":"BASELINE_PROVENANCE_VERIFIED",
  "parent":base,"parent_tree":parent["tree"],"parent_predecessor":parent["previous_commit"],
  "parent_source_commit_binding":post_ref,"parent_capture":capture_ref,
  "baseline_report":{"path":str(baseline_path),"identity":report_identity},
  "committed_report":parent["qualification"],"committed_capture":parent["capture"],
  "administrative_state_before_after":{str(root):before},"complete_parent_source_count":count,
  "capture_and_reports_exact_committed_bytes":True,
  "all_parent_sources_match_actual_git_blobs_and_modes":True,
  "full_original_report_rewritten_or_rosters_changed":False,
  "retained_shell_parent_binding":retained,
  "parent_journal_source_binding":retained["parent_journal_source_binding"],
  "parent_journal_transition":parent["journal_source_transition"],
  "parent_journal_functional_change":True,"journal_source_bytes_equal_actual_parent":True,
  "journal_modified_in_this_cohort":False,
  "retained_source_preservation":"hia/platform/worker_shell_program_v1/source_preservation.py",
  "retained_module_pins":RETAINED_PINS,
  "actual_parent_qualification_schema":shell_parent.REPORT_SCHEMA,
  "complete_parent_profiles":9,"complete_parent_suites":27,"actual_parent_images":36,
  "tests_executed_by_this_admission":0,"native_entries_executed_by_this_admission":False,
  "whole_worker_native":False,"production_activation":False}
 return report,rosters,report_identity,proof

def source_preservation(commands,base,current):
 policy=retained_sources(current.ROOT)
 require(base==parent_fields(policy)["commit"],"Actual source-preservation parent differs")
 # Keep the complete shell main/lib inverse, retained path attributes,
 # 30->31 complete object bytes, single ACK owner and all original tests.
 result=shell_source.source_preservation(commands,base,current)
 require(retained_sources(current.ROOT)==policy,"Parent policy changed during source preservation")
 return result

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--parent",required=True);p.add_argument("--baseline-report",required=True,type=Path)
 p.add_argument("--baseline-report-sha256",required=True);p.add_argument("--output",required=True,type=Path)
 a=p.parse_args()
 from . import qualification_common as current
 _,_,_,proof=verify_parent(current.ROOT,a.baseline_report,a.baseline_report_sha256,a.parent,current)
 out=a.output
 require(out.is_absolute() and out.parent.resolve(strict=True)==out.parent
   and not os.path.lexists(out) and not out.is_relative_to(current.ROOT),"Fresh external parent proof required")
 raw=(json.dumps(proof,sort_keys=True,indent=2)+"\n").encode()
 fd=os.open(out,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 ref={"path":str(out),"identity":identity(raw)}
 require(fixed(ref)==raw,"Parent proof write readback differs")
 print(json.dumps({"schema":BINDING_SCHEMA,"status":proof["status"],"result":ref,
   "product_execution_performed":False},sort_keys=True))
if __name__=="__main__":main()
