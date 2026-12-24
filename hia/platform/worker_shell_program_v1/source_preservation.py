"""Exact ordinary Worker source admission for the next shell-classifier cohort.

The completed current-profile parent is a required external fact. This source
definition is ineligible while parent_contract.json is pending.
"""
from __future__ import annotations
import hashlib,json,re,stat
from pathlib import Path
from hia.tests import worker_shell_program_integrated_original as original
from hia.tests import worker_journal_original_v3 as journal
PREFIX="hia/platform/worker_shell_program_v1/"
CONTRACT=PREFIX+"parent_contract.json"
MAIN="trillionnium/crates/trnm-worker-agent/src/main.rs"
BOUNDARY="trillionnium/crates/trnm-worker-task-state-boundary"
LIB=BOUNDARY+"/src/lib.rs"
BRIDGE=BOUNDARY+"/src/shell_program.rs"
NATIVE=BOUNDARY+"/native/"
BRIDGE_PIN={"bytes":1895,"sha256":"f519494f6ddd19fe55f2ae8b3546c8f8b683107b2eb803779f04ba508dbc2348"}
OBJECT_PIN={"bytes":7032,"sha256":"1f071ed4c59056eb4f4e25a89de4995b457c9fbf8d8912a627bff3f4f13e2217"}
TEXT_PIN={"bytes":6418,"sha256":"d56ece670a1991cea7029a3984d28a60c6d9af05d68de67f03c5dbd6d826c08a"}
SHELL_ENTRY=("shell_program","hia/src/worker_agent/shell_program.hepta","trnm_worker_shell_program_hia_v1")
TEST_ONLY_POLICY="trnm_worker_adapter_retry_policy_hia_v1"
JOURNAL_SOURCES={'trillionnium/crates/trnm-worker-agent/src/worker_journal.rs': {'bytes': 42158, 'sha256': 'd21b7835b49726447edbe40295663e40a314fb52ad967ad3f90b1fdf52814c15'}, 'hia/tests/worker_journal_original_v3.py': {'bytes': 18231, 'sha256': '08c06b056e3ac6072818b597641ba23356535a1b250c1c9abdad0a4cd2c95719'}, 'hia/tests/worker_journal_original_v2.py': {'bytes': 5548, 'sha256': 'ad1c489432e54c57377ec08892dc1952bda929bc211122512e3d01c3af84d24f'}}
JOURNAL_EXPECTED_BINDING={'added_test_roster': ['worker_journal::task_identity_optimistic_commit_tests::blocked_data_sync_allows_a_later_commit_and_recomputes_the_stale_identity', 'worker_journal::task_identity_optimistic_commit_tests::failed_data_sync_leaves_absent_or_existing_state_unchanged', 'worker_journal::task_identity_optimistic_commit_tests::directory_sync_error_retains_the_published_target_and_releases_ownership', 'worker_journal::task_identity_optimistic_commit_tests::replaced_snapshot_lock_inode_is_refused_before_publication', 'worker_journal::task_identity_optimistic_commit_tests::state_recheck_requires_exact_bytes_and_the_original_inode', 'worker_journal::task_identity_optimistic_commit_tests::prepublication_cleanup_does_not_unlink_a_replacement_temporary', 'worker_journal::task_identity_optimistic_commit_tests::one_wait_budget_spans_acquisitions_rechecks_and_every_conflict_retry'], 'complete_new_to_previous_to_original_source_inverses': True, 'functional_change': 'task-identity-lock-publication-repair', 'functional_equivalence_claim': False, 'input': {'bytes': 42158, 'path': 'trillionnium/crates/trnm-worker-agent/src/worker_journal.rs', 'sha256': 'd21b7835b49726447edbe40295663e40a314fb52ad967ad3f90b1fdf52814c15'}, 'native_entries_executed_by_source_reader': False, 'only_declared_complete_source_versions': True, 'ordinary_consumer_code_modified': True, 'original': {'bytes': 11258, 'path': 'trillionnium/crates/trnm-worker-agent/src/worker_journal.rs', 'sha256': '7a9cb50d12fdfbffcf990cb8cbd896e4c1888d60226a64f9c0681bca47193d08'}, 'previous': {'bytes': 17316, 'path': 'trillionnium/crates/trnm-worker-agent/src/worker_journal.rs', 'sha256': 'ad9d72872e44e5a04a84581584eed4506f0ddd2429716689c57f7a975385facc'}, 'projection_applied': True, 'reader': {'bytes': 18231, 'path': 'hia/tests/worker_journal_original_v3.py', 'sha256': '08c06b056e3ac6072818b597641ba23356535a1b250c1c9abdad0a4cd2c95719'}, 'retained_reader': {'bytes': 5548, 'path': 'hia/tests/worker_journal_original_v2.py', 'sha256': 'ad1c489432e54c57377ec08892dc1952bda929bc211122512e3d01c3af84d24f'}, 'schema': 'trnm.worker-journal-original-v3.v1', 'source_interval_unchanged': True, 'tests_executed_by_source_reader': 0}
REQUIRED=(
 CONTRACT,PREFIX+"source_preservation.py",PREFIX+"parent_current.py",
 "hia/platform/worker_profiles_current_v1/qualify_shell_program.py",
 original.INVERSE_PATH,"hia/tests/worker_shell_program_original.py",
 original.INTEGRATION_PATH,"hia/tests/worker_shell_program_integrated_original.py",
 "hia/src/worker_agent/shell_program.hepta","hia/src/worker_agent/shell_program.md",
 "hia/tests/worker_shell_program_selected.rs","hia/tests/rust_worker_shell_program_native.rs",
 "hia/tests/rust_worker_shell_program_boundary.rs",
 "hia/tests/worker_retry_main_original.py","hia/tests/worker_retry_main_original_before_shell_v1.py",
 "hia/platform/worker_decisions/static_build.py","hia/platform/worker_decisions/qualify.py",
 "hia/platform/worker_clock/static_build.py",*JOURNAL_SOURCES)
MODULE_INPUTS=tuple(sorted(set(REQUIRED)-{CONTRACT}|{
 "hia/platform/worker_profiles_current_v1/qualification_common.py",
 "hia/platform/worker_profiles_current_v1/parent_remote_v16.py",
 "hia/platform/worker_profiles_current_v1/check_profiles.py",
 "hia/platform/worker_clock/build.py","hia/platform/worker_clock/preflight.py",
 "hia/tests/worker_active_retry_original.py",MAIN,LIB,BRIDGE,
 "trillionnium/crates/trnm-worker-agent/src/tests.rs"}))
def require(ok,message):
 if not ok:raise ValueError(message)
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def blob(raw):return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw,usedforsecurity=False).hexdigest()
def relative(name):
 require(isinstance(name,str) and name and not name.startswith("/") and "\\" not in name
   and not any(c in name for c in "\0\n\r") and all(p not in ("",".","..",".git") for p in name.split("/")),
   "Invalid shell source path")
 return name
def read(root,name):
 root=Path(root);path=root/relative(name)
 require(root.is_absolute() and root.resolve(strict=True)==root and path.resolve(strict=True)==path,
   "Aliased shell preservation source")
 before=path.lstat();require(stat.S_ISREG(before.st_mode) and before.st_nlink==1,"Nonregular shell preservation source")
 raw=path.read_bytes();after=path.lstat()
 fields=("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
 require(all(getattr(before,k)==getattr(after,k) for k in fields),"Shell preservation source changed")
 return raw,stat.S_IMODE(before.st_mode)
def retained_journal_binding(root):
 for name,pin in JOURNAL_SOURCES.items():
  require(identity(read(root,name)[0])==pin,"Retained journal repair source differs: "+name)
 require(Path(journal.__file__).resolve()==Path(root)/journal.READER_PATH,
   "Journal v3 reader belongs to another worktree")
 observed=journal.original_journal_binding(Path(root))
 require(observed==JOURNAL_EXPECTED_BINDING,
   "Complete retained journal repair provenance or seven-test roster differs")
 return observed
def required_sources():return REQUIRED
def contract(root,*,ready=True):
 raw,_=read(root,CONTRACT);value=json.loads(raw)
 require(value["schema"]=="trnm.worker-shell-program.actual-parent-contract.v1"
   and value["historical_incoming_commit"]=="8089632b9307882fdade69e20d951bcdcf6d3d15"
   and value["source_inverse"]=={"path":original.INVERSE_PATH,"identity":original.INVERSE_IDENTITY}
   and value["integration_source_inverse"]=={"path":original.INTEGRATION_PATH,"identity":original.INTEGRATION_IDENTITY}
   and value["new_bridge"]=={"path":BRIDGE,"identity":BRIDGE_PIN}
   and value["new_member"]=={"name":"shell_program.o","identity":OBJECT_PIN,"text":TEXT_PIN}
   and value["new_entry"]==list(SHELL_ENTRY) and value["test_only_policy"]==TEST_ONLY_POLICY
   and value["retained_journal_repair"]==JOURNAL_EXPECTED_BINDING
   and value["legacy_reader_capsule"]=={"path":"hia/tests/worker_retry_main_original_before_shell_v1.py",
     "identity":{"bytes":13790,"sha256":"ae78cbe709f200f4952b31b56310165ce34764f59f3e1b3419087bcbcb618e10"}},
   "Shell source contract differs")
 require(identity(read(root,value["legacy_reader_capsule"]["path"])[0])==value["legacy_reader_capsule"]["identity"],
   "Retained complete retry reader capsule differs")
 inverse=original.contract(root)
 require(inverse["candidate_entries"]==inverse["original_entries"]+[list(SHELL_ENTRY)]
   and len(inverse["original_entries"])==30 and value["original_tests"]==inverse["original_tests"],
   "Retained shell entry/test contract differs")
 if ready:
  parent=value["actual_parent"]
  require(value["status"]=="BOUND_TO_ACTUAL_CURRENT_CONVERGENCE_PARENT" and isinstance(parent,dict)
    and re.fullmatch("[0-9a-f]{40}",parent["commit"]) is not None
    and re.fullmatch("[0-9a-f]{40}",parent["tree"]) is not None
    and parent["previous_commit"]==value["historical_incoming_commit"]
    and parent["commit"]!=value["historical_incoming_commit"],
    "Actual completed current-convergence parent has not been bound")
  require(isinstance(value["current_module_pins"],dict)
    and set(value["current_module_pins"])==set(MODULE_INPUTS),
    "Reviewed current module pins are incomplete or recursive")
  for name,pin in value["current_module_pins"].items():
   require(identity(read(root,name)[0])==pin,"Current shell support source differs: "+name)
 else:
  require((value["status"]=="PENDING_ACTUAL_CURRENT_CONVERGENCE_COMMIT" and value["actual_parent"] is None
           and value["current_module_pins"] is None) or
          value["status"]=="BOUND_TO_ACTUAL_CURRENT_CONVERGENCE_PARENT","Unknown source-preparation state")
 return value
def tree_entries(raw):
 result={}
 for row in raw.split(b"\0"):
  if not row:continue
  meta,name=row.split(b"\t",1);mode,kind,oid=meta.decode().split();name=name.decode("utf-8");relative(name)
  require(name not in result and kind=="blob" and mode in ("100644","100755"),"Unsupported or duplicate parent source")
  require(re.fullmatch("[0-9a-f]{40}",oid) is not None,"Parent source Git object differs")
  result[name]={"mode":mode,"blob":oid}
 return result
def decode_hex(raw):
 require(raw.endswith(b"\n") and all(b in b"0123456789abcdef\n" for b in raw),"Noncanonical native archive hex")
 return bytes.fromhex(raw.decode("ascii"))
def source_preservation(commands,base,q):
 root=q.ROOT;policy=contract(root);parent=policy["actual_parent"]
 journal_binding=retained_journal_binding(root)
 require(base==parent["commit"],"Shell source admission names another actual parent")
 head=commands.run("shell-parent-head",["git","--no-optional-locks","rev-parse","HEAD"]).stdout.decode().strip()
 require(head==base,"Shell qualification checkout parent differs")
 crates=["trillionnium/crates/"+name for name in q.RETAINED_CRATES]
 rows=commands.run("shell-parent-worker-source",["git","--no-optional-locks","ls-tree","-r","-z",base,"--",*crates]).stdout
 entries=tree_entries(rows)
 require(journal.JOURNAL_PATH in entries,"Actual parent omitted the repaired journal")
 require(MAIN in entries and LIB in entries and BRIDGE not in entries and BOUNDARY+"/build.rs" in entries,
   "Actual parent source roster does not precede the shell cut")
 refresh={NATIVE+n for n in ("worker_decisions_selfhost.hex","worker_decisions_source.json","worker_decisions_binding.rs",
                             "worker_clock_source.json","worker_clock_binding.rs")}
 refresh.update(q.common.CURRENT_REL+"/"+profile+suffix
   for profile in q.common.PROFILES for suffix in ("_source.json","_binding.rs"))
 restored={};refreshed={};source_before={}
 for name,entry in entries.items():
  raw,mode=read(root,name);source_before[name]={"identity":identity(raw),"mode":mode}
  require(("100755" if mode&0o111 else "100644")==entry["mode"],"Retained source executable mode changed: "+name)
  if name in refresh:
   if blob(raw)!=entry["blob"]:refreshed[name]=identity(raw)
   continue
  canonical=original.recover_source(root,name,raw) if name in (MAIN,LIB) else raw
  require(blob(canonical)==entry["blob"],"Retained Worker source/test bytes changed: "+name)
  if name in (MAIN,LIB):
   restored[name]={"actual":identity(raw),"parent":identity(canonical),"parent_blob":entry["blob"],
                   "complete_parent_bytes_recovered":True}
 bridge,bridge_mode=read(root,BRIDGE)
 require(identity(bridge)==BRIDGE_PIN and bridge_mode&0o111==0,"New typed shell bridge bytes or executable mode differ")
 actual={p.relative_to(root).as_posix() for crate in crates for p in (root/crate).rglob("*")
         if p.is_file() and "__pycache__" not in p.parts}
 require(actual==set(entries)|{BRIDGE},"Unreviewed shell Worker source addition/removal")
 build=read(root,BOUNDARY+"/build.rs")[0]
 for profile in q.common.PROFILES:
  marker=('#[path = "'+profile+'_current_build.rs"]\n').encode()
  require(build.count(marker)==1,"The actual current parent lost its retained build redirection")
  old=read(root,BOUNDARY+"/"+profile+"_build.rs")[0]
  new=read(root,BOUNDARY+"/"+profile+"_current_build.rs")[0]
  require(q.restore_adapter(new,profile)==old,"Original current adapter whole-byte inverse differs")
  q.common.verify_generated(profile,root/q.common.CURRENT_REL)
 inverse=original.contract(root)
 tests=inverse["original_tests"]
 require(identity(read(root,tests["path"])[0])=={k:tests[k] for k in ("bytes","sha256")},
   "Original parser tests changed")
 entries_now=[list(x) for x in q.decisions.native.ENTRIES]
 require(entries_now==inverse["candidate_entries"] and entries_now[:-1]==inverse["original_entries"]
   and q.decisions.native.TEST_ONLY_POLICY==TEST_ONLY_POLICY
   and len(q.decisions.native.required_symbols("ordinary"))==30
   and len(q.decisions.native.required_symbols("unit-test"))==31,
   "Only the shell decision entry may extend the original role roster")
 old_hex=commands.run("shell-parent-decisions-archive",
   ["git","--no-optional-locks","show",base+":"+NATIVE+"worker_decisions_selfhost.hex"]).stdout
 old_manifest_raw=commands.run("shell-parent-decisions-manifest",
   ["git","--no-optional-locks","show",base+":"+NATIVE+"worker_decisions_source.json"]).stdout
 require(blob(old_hex)==entries[NATIVE+"worker_decisions_selfhost.hex"]["blob"]
   and blob(old_manifest_raw)==entries[NATIVE+"worker_decisions_source.json"]["blob"],
   "Actual parent archive/manifest Git object differs")
 old_manifest=json.loads(old_manifest_raw)
 new_hex=read(root,NATIVE+"worker_decisions_selfhost.hex")[0]
 new_manifest=json.loads(read(root,NATIVE+"worker_decisions_source.json")[0])
 old_archive=decode_hex(old_hex);new_archive=decode_hex(new_hex)
 left=q.archive_members(old_archive);right=q.archive_members(new_archive)
 require(identity(old_archive)==old_manifest["archive"] and identity(new_archive)==new_manifest["archive"],
   "Actual old/new decisions archive identity differs")
 require(len(left)==30 and len(right)==31 and list(right)==[*left,"shell_program.o"]
   and all(right[name]==body for name,body in left.items()) and identity(right["shell_program.o"])==OBJECT_PIN,
   "The original thirty complete members or new actual shell object differ")
 require([[row[k] for k in ("role","source","symbol")] for row in old_manifest["objects"]]==inverse["original_entries"]
   and [[row[k] for k in ("role","source","symbol")] for row in new_manifest["objects"]]==entries_now
   and new_manifest["objects"][:-1]==old_manifest["objects"],
   "Retained native entry metadata or object order changed")
 member=new_manifest["objects"][-1]
 require(member["object_name"]=="shell_program.o" and member["object"]==OBJECT_PIN
   and member["code"]==TEXT_PIN and member["imports"]==[]
   and new_manifest["sources"]==q.decisions.native.source_map(),"Actual appended object/source binding differs")
 clock=json.loads(read(root,NATIVE+"worker_clock_source.json")[0])
 require(clock["sources"]==q.decisions.clock_native.source_map()
   and identity(decode_hex(read(root,NATIVE+"worker_clock_selfhost.hex")[0]))==clock["archive"],
   "Clock source metadata or preserved complete archive differs")
 history=q.common.history()
 require(retained_journal_binding(root)==journal_binding,
   "Retained journal source changed during shell admission")
 require({p.relative_to(root).as_posix() for crate in crates for p in (root/crate).rglob("*")
          if p.is_file() and "__pycache__" not in p.parts}==actual,"Worker source roster changed during admission")
 for name,before in source_before.items():
  raw,mode=read(root,name);require({"identity":identity(raw),"mode":mode}==before,"Source changed during shell admission")
 require(read(root,BRIDGE)==(bridge,bridge_mode),"New bridge changed during source admission")
 result={"schema":"trnm.worker-shell-program.parent-source-preservation.v1","status":"PASS","parent":base,
   "retained_files":len(entries),"complete_main_and_library_inverses":restored,
   "only_new_crate_source":BRIDGE,"new_bridge":BRIDGE_PIN,"all_original_test_bytes_unchanged":True,
   "boundary_build_matches_actual_parent_without_removing_path_attributes":True,
   "four_complete_adapter_inverses":True,"permitted_source_bound_publication_refreshes":refreshed,
   "prior_thirty_complete_members_unchanged":True,"decisions_member_count":31,
   "new_member":OBJECT_PIN,"new_member_text":TEXT_PIN,"ordinary_required_symbols":30,"unit_required_symbols":31,
   "retained_historical_publications":history,"ordinary_consumer_code_modified":True,
   "ordinary_change_scope":"exact shell classifier callsite and typed module registration",
   "retained_journal_source_binding":journal_binding,
   "journal_source_bytes_equal_actual_parent":True,"journal_modified_in_this_cohort":False,
   "journal_repair_tests_inherited_from_parent":list(journal.ADDED_TESTS),
   "functional_equivalence_claim":False,
   "generated_binding_equality_still_required_by_native_inputs":True,
   "native_entries_executed_by_this_check":False,"full_worker_qualified_by_this_check":False}
 q.save(commands.output/"original-source-binding.json",result)
 return result
