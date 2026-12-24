"""Exact committed remote-v16 admission for the current ordinary Worker profiles.

This module reads Git objects and reports. It does not compile or run products.
The retained current-profile predicates remain independently mandatory.
"""
from __future__ import annotations
import hashlib,json,os,re,stat,subprocess
from pathlib import Path
BASE="8089632b9307882fdade69e20d951bcdcf6d3d15"
TREE="60a252910fc22841509b3d8796042ee73ea687c4"
PREVIOUS="cdd51efb50d261195ba36755d28acd9bb4045483"
REPORT_REL="hia/qualification/worker-audit-format-20261223-c9ac/selfhost-u32-r5/qualification/result.json"
REPORT_ID={"bytes":572522,"sha256":"640a6539d39e51abe90613a055f9cf2b81fa940594dc34eec3c46a83b8bd52ce"}
REPORT_BLOB="f80f7364f62bb9170a436007dff288698eaf9d9b"
SCHEMA="trnm.worker-decisions-complete-retry-markdown-selection-display-index-jsonl-provenance-query-index-validation-lookup-query-offsets-path-format-selfhost-u32-audit-consumer-qualification.v16"
SUITES=("trnm-worker-agent","flush_bounded_runtime","private_submit_stdio")
MODES=("default","feature-unselected","task-lock","ack","log-and-ack","ingress","four-combined","decisions","all-current")
FORMAT_TESTS=frozenset({
 "audit::native_audit_path_format_tests::selected_audit_path_format_preserves_raw_unix_extension_semantics",
 "audit::native_audit_path_format_tests::selected_audit_path_format_preserves_wide_paths_without_a_transport_cap",
 "audit::native_audit_path_format_tests::selected_audit_path_format_reaches_actual_export_before_index_publication"})
PAIR_BLOBS={"source":"34c0312eff921c402411d07c14edda22ad3abe5d",
 "native":"774aa6a3843df1637f9fd6f3c10d2b3fd8dc8d21","clock":"38873b555e995e9afce8bef3668d271e3aa1e769"}
MODULE_PINS={
 "hia/platform/worker_decisions/static_build.py":{"bytes":26535,"sha256":"b7c84f4d6a0df74f40583324eea5cbeb3850de9c3b7ec5ea6d28f6676902607d"},
 "hia/platform/worker_decisions/qualify.py":{"bytes":52092,"sha256":"f35215beed6a40a4d5f231d87f61ce57608fb921cecfc2f93a20b22626ce5f5a"},
 "hia/platform/worker_profiles_current_v1/qualification_common.py":{"bytes":24316,"sha256":"b3fb6ee7e3b860168091837926cd2fce09610ff54173497f4b7eeb8531092c70"},
 "hia/platform/worker_profiles_current_v1/qualify.py":{"bytes":11739,"sha256":"92430086e0a04b647a7416591e2f000554c44754a6d31bb20ddc67f1584156d5"},
 "hia/platform/worker_profiles_current_v1/check_profiles.py":{"bytes":15312,"sha256":"0bc22ccc052212cacbf38a3d57124f386ff26857dc179dabf2b499c9bd8cf798"},
}
def require(ok,message):
 if not ok:raise ValueError(message)
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def blob_id(raw):return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw,usedforsecurity=False).hexdigest()
def read(path):
 p=Path(path);require(p.is_absolute() and p.resolve(strict=True)==p and stat.S_ISREG(p.lstat().st_mode),"Noncanonical remote-parent input")
 a=p.stat();raw=p.read_bytes();b=p.stat()
 require((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns),"Remote-parent input changed while reading")
 return raw
def git(root,args,input=None):
 env=dict(os.environ);env.update(GIT_NO_LAZY_FETCH="1",GIT_NO_REPLACE_OBJECTS="1",GIT_OPTIONAL_LOCKS="0",LC_ALL="C",LANG="C",LANGUAGE="C")
 p=subprocess.run(["git","--no-optional-locks","-c","gc.auto=0","-c","maintenance.auto=false",*args],
                  cwd=root,env=env,input=input,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120)
 require(p.returncode==0,"Read-only parent Git command failed: "+p.stderr.decode("utf-8","replace"))
 return p.stdout
def tree_entries(raw):
 out={}
 for row in raw.split(b"\0"):
  if not row:continue
  meta,name=row.split(b"\t",1);mode,kind,oid=meta.decode().split();name=name.decode("utf-8")
  require(name not in out,"Duplicate parent Git tree path")
  out[name]={"mode":mode,"kind":kind,"blob":oid}
 return out
def committed(root,rel,expected_blob=None):
 require(isinstance(rel,str) and not rel.startswith("/") and all(x not in ("",".","..") for x in rel.split("/")),"Invalid committed relative path")
 rows=tree_entries(git(root,["ls-tree","-z",BASE,"--",rel]))
 require(set(rows)=={rel},"Missing exact committed parent path: "+rel)
 row=rows[rel];require(row["kind"]=="blob" and row["mode"] in ("100644","100755"),"Nonregular committed parent path")
 if expected_blob is not None:require(row["blob"]==expected_blob,"Committed parent blob differs: "+rel)
 raw=git(root,["cat-file","blob",row["blob"]]);require(blob_id(raw)==row["blob"],"Actual Git object bytes differ")
 return raw,{"relative_path":rel,**row,"identity":identity(raw)}
def validate_report(report):
 require(report["schema"]==SCHEMA and report["status"]=="PASS","Expected exact remote v16 PASS schema")
 for name in ("source_unchanged","native_artifacts_unchanged","clock_inputs_unchanged","all_six_full_suites_executed","locked_cargo_commands"):
  require(report.get(name) is True,"Remote baseline omitted a complete gate: "+name)
 for name in ("whole_worker_native","production_activation","package_retirement_accepted","runtime_failure_relabelled_as_pass"):
  require(report.get(name) is False,"Remote baseline scope differs: "+name)
 commands=report["commands"];require(len(commands)==147 and all(x["exit_code"]==0 and x["timed_out"] is False for x in commands),"Remote actual command roster did not pass")
 require(set(report["modes"])=={"default","selfhost"},"Remote mode roster differs")
 rosters={};counts={};actual=0
 for mode in ("default","selfhost"):
  p=report["modes"][mode]
  require(p["status"]=="PASS" and p["strict_clippy"]["status"]=="PASS" and p["strict_clippy"]["exit_code"]==0,"Remote strict profile gate failed")
  require(set(p["suites"])==set(SUITES),"Remote complete suite names differ")
  rosters[mode]={};counts[mode]={}
  for suite in SUITES:
   row=p["suites"][suite];e=row["execution"];names=row["roster"]
   require(len(names)==len(set(names)) and all(isinstance(n,str) for n in names),"Duplicate or invalid remote test name")
   require(e["status"]=="PASS" and e["complete_roster_executed"] is True and e["exit_code"]==0 and e["timed_out"] is False and e["failed"]==0 and e["passed"]==len(names),"Incomplete actual remote suite")
   rosters[mode][suite]=sorted(names);counts[mode][suite]=len(names);actual+=len(names)
 require(counts=={"default":{"trnm-worker-agent":407,"flush_bounded_runtime":5,"private_submit_stdio":5},
                 "selfhost":{"trnm-worker-agent":459,"flush_bounded_runtime":5,"private_submit_stdio":5}} and actual==886,"Remote actual suite counts differ")
 added=set(rosters["selfhost"]["trnm-worker-agent"])-set(rosters["default"]["trnm-worker-agent"])
 require(len(added)==52 and added==set(report["selected_added_tests"]) and FORMAT_TESTS<=added,"Remote selected test delta differs")
 require(set(rosters["default"]["trnm-worker-agent"])<=set(rosters["selfhost"]["trnm-worker-agent"]),"Remote selected baseline lost tests")
 for suite in SUITES[1:]:require(rosters["default"][suite]==rosters["selfhost"][suite],"Remote integration rosters differ")
 journal=set(report["journal_directory_sync_tests_in_both_profiles"])
 require(len(journal)==3 and all(journal<=set(rosters[m]["trnm-worker-agent"]) for m in rosters),"Remote original journal test binding differs")
 mock=report["audit_path_format_boundary_mock"]
 require(mock["status"]=="PASS" and mock["fixture_kind"]=="mock-native-selfhost-u32-boundary" and mock["native_hia_executed"] is False and mock["tests"]==1 and mock["calls"]==10 and mock["return_contract"]=="Selfhost f0(readbuf,mutbuf,mutbuf)->u32","Remote u32 fixture gate differs")
 controls=report["entry_role_controls"]
 require(controls["status"]=="PASS" and len(controls["refusals"])==69 and controls["inputs_unchanged"] is True and controls["mutated_images_executed"] is False,"Remote ELF role controls differ")
 require(report["fmt"]["status"]=="PASS" and report["fmt"]["exit_code"]==0,"Remote original formatter failed")
 return rosters,{"actual_rust_tests":actual,"complete_suites":6,"commands":147,"entry_role_refusals":69,"counts":counts,
                 "selected_added_tests":sorted(added),"format_selected_tests":sorted(FORMAT_TESTS),"journal_tests":sorted(journal)}
def verify_parent(root,baseline_path,expected_sha,base,current):
 root=Path(root);require(root.is_absolute() and root.resolve(strict=True)==root,"Noncanonical qualification root")
 require(base==BASE and expected_sha==REPORT_ID["sha256"],"Actual remote parent or baseline identity differs")
 head=git(root,["rev-parse","HEAD"]).decode().strip();require(head==BASE,"Qualification checkout is not the actual remote parent")
 commit=git(root,["cat-file","commit",BASE])
 headers=commit.split(b"\n\n",1)[0].splitlines()
 require([x[5:].decode() for x in headers if x.startswith(b"tree ")]==[TREE] and
         [x[7:].decode() for x in headers if x.startswith(b"parent ")]==[PREVIOUS],"Remote commit/tree/sole-parent differs")
 report_raw,report_git=committed(root,REPORT_REL,REPORT_BLOB)
 external=read(baseline_path)
 require(identity(external)==REPORT_ID and external==report_raw,"Baseline copy differs from the actual committed remote report")
 report=json.loads(report_raw);rosters,facts=validate_report(report)
 module_values={}
 for name,want in MODULE_PINS.items():
  got=identity(read(root/name));require(got==want,"Current or remote helper differs: "+name);module_values[name]=got
 require(tuple(current.MODES)==MODES and tuple(current.SUITES)==SUITES,"Retained nine profiles/three suites changed")
 require(set(current.decisions.ADDED_TESTS)==set(report["selected_added_tests"]),"Loaded decisions added-test roster differs from actual parent")
 entries=list(current.decisions.native.ENTRIES)
 require(len(entries)==30 and entries[-1]==("audit_path_format","hia/src/worker_agent/audit_path_format.hepta","trnm_worker_audit_path_format_hia_v1"),"Loaded remote decision entry roster differs")
 pairs={};maps={}
 for name,oid in PAIR_BLOBS.items():
  before,bmeta=committed(root,str(Path(REPORT_REL).parent/(name+"-before.json")),oid)
  after,ameta=committed(root,str(Path(REPORT_REL).parent/(name+"-after.json")),oid)
  require(before==after,"Committed baseline snapshot interval differs")
  value=json.loads(before);require(isinstance(value,dict) and value,"Empty committed baseline snapshot")
  pairs[name]={"before":bmeta,"after":ameta,"equal":True,"entries":len(value)};maps[name]=value
 # Bind every recorded source to immutable parent Git bytes, not today's overlay.
 rows=tree_entries(git(root,["ls-tree","-r","-z",BASE]))
 names=sorted(maps["source"]);oids=[]
 for name in names:
  require(isinstance(name,str) and name in rows and rows[name]["kind"]=="blob" and rows[name]["mode"] in ("100644","100755"),"Baseline source is absent from the exact parent: "+str(name))
  oids.append(rows[name]["blob"])
 data=git(root,["cat-file","--batch"],("\n".join(oids)+"\n").encode());at=0
 source_git={}
 for name,oid in zip(names,oids):
  end=data.index(b"\n",at);header=data[at:end].decode().split();require(len(header)==3 and header[0]==oid and header[1]=="blob","Parent batch object header differs")
  length=int(header[2]);begin=end+1;raw=data[begin:begin+length];at=begin+length
  require(data[at:at+1]==b"\n","Parent batch object terminator differs");at+=1
  require(blob_id(raw)==oid and identity(raw)==maps["source"][name],"Committed baseline source identity differs: "+name)
  source_git[name]={"mode":rows[name]["mode"],"blob":oid,**identity(raw)}
 require(at==len(data),"Unexpected parent batch output")
 publication={}
 native_rel="trillionnium/crates/trnm-worker-task-state-boundary/native"
 for kind,prefix in (("native","worker_decisions"),("clock","worker_clock")):
  files={}
  for suffix in ("source.json","binding.rs","selfhost.hex"):
   name=prefix+"_"+suffix;raw,meta=committed(root,native_rel+"/"+name)
   require(identity(raw)==maps[kind][name],"Parent publication differs from actual baseline snapshot: "+name)
   files[name]=meta
   if suffix=="source.json":manifest=json.loads(raw)
   if suffix=="selfhost.hex":encoded=raw
  require(all(c in b"0123456789abcdef\n" for c in encoded),"Parent archive text is not canonical")
  archive=bytes.fromhex(encoded.decode("ascii"));require(identity(archive)==manifest["archive"],"Parent decoded archive differs")
  archive_name="libtrnm_worker_decisions_hia.a" if kind=="native" else "libtrnm_worker_clock_hia.a"
  require(identity(archive)==maps[kind][archive_name],"Parent actual archive snapshot differs")
  if kind=="native":
   require([(x["role"],x["source"],x["symbol"]) for x in manifest["objects"]]==entries,"Parent thirty native objects differ")
  publication[kind]={"files":files,"archive":identity(archive),"object_count":len(manifest["objects"])}
 require(git(root,["rev-parse","HEAD"]).decode().strip()==head and read(baseline_path)==external,"Parent/read input changed during admission")
 proof={"schema":"trnm.worker-current-profiles.remote-v16-parent-binding.v1","status":"PASS","base":BASE,"tree":TREE,"previous_commit":PREVIOUS,
  "qualification_worktree":str(root),"committed_report":report_git,"baseline_report":{"path":str(baseline_path),"identity":REPORT_ID},
  "original_report_paths_preserved":True,"report_facts":facts,"snapshot_pairs":pairs,"sources":source_git,"module_pins":module_values,
  "parent_publications":publication,"all_recorded_parent_source_bytes_match_committed_git":True,"tests_executed":0,
  "existing_failures_or_cancellation_relabelled":False,"whole_worker_native":False,"production_activation":False}
 return report,rosters["default"],REPORT_ID,proof
