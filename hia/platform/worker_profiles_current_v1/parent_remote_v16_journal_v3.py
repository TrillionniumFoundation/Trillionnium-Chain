"""Exact remote-v16 admission with the explicitly bound journal-v3 helper layer.

This module reads Git objects and reports. It does not compile or run products.
The retained current-profile predicates remain independently mandatory.
"""
from __future__ import annotations
import hashlib,json,os,re,stat,subprocess
from pathlib import Path
from hia.tests import worker_journal_original_v3 as journal_reference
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
CURRENT_READER_PATH='hia/platform/worker_profiles_current_v1/parent_remote_v16_journal_v3.py'
CURRENT_RUNNER_PATH='hia/platform/worker_profiles_current_v1/qualify_remote_v16_journal_v3.py'
CURRENT_COMMON_PATH='hia/platform/worker_profiles_current_v1/qualification_common.py'
DECISIONS_PATH='hia/platform/worker_decisions/static_build.py'
RETAINED_PARENT_READER_PATH='hia/platform/worker_profiles_current_v1/parent_remote_v16.py'
RETAINED_PARENT_RUNNER_PATH='hia/platform/worker_profiles_current_v1/qualify_remote_v16.py'
RETAINED_PARENT_READER_PIN={'bytes': 13556, 'sha256': '25191e8d40c581e9f054f9e57e6c49b50f1e638343f2b9a346042bb5e9341d50'}
RETAINED_PARENT_RUNNER_PIN={'bytes': 12759, 'sha256': 'b29cfad3cda291f132a3e49be49b895cf6ef45abca40e14981939bf3c4cd3025'}
CURRENT_RUNNER_PIN={'bytes': 12770, 'sha256': '297b84435fc9fe190a375681452d9d70a8a25aaf4106d019d9e8df5661c42a32'}
JOURNAL_READER_PATH='hia/tests/worker_journal_original_v3.py'
JOURNAL_READER_PIN={'bytes': 18231, 'sha256': '08c06b056e3ac6072818b597641ba23356535a1b250c1c9abdad0a4cd2c95719'}
CURRENT_PARENT_IMPORT=b'from . import parent_remote_v16_journal_v3 as parent'
RETAINED_PARENT_IMPORT=b'from . import parent_remote_v16 as parent'
HELPER_SOURCE_INVERSES={'hia/platform/worker_decisions/static_build.py': {'edits': [{'insert_hex': '2020202066726f6d206869612e746573747320696d706f727420776f726b65725f6a6f75726e616c5f6f726967696e616c5f7632206173206a6f75726e616c5f7265666572656e63650a',
                                                              'offset': 7592,
                                                              'remove': {'bytes': 74,
                                                                         'sha256': 'adbbd1f23dbb8e49f180a9f029c384812bf5173a55fb21eadffe72d86b6205a5'}},
                                                             {'insert_hex': '202020202020202020202020616e642062696e64696e675b2270726f6a656374696f6e5f6170706c696564225d20697320547275652c0a2020202020202020202020202243757272656e74206465636973696f6e73207075626c69636174696f6e20726571756972657320746865206578616374207461736b206964656e74697479206469726563746f72792073796e63207265766973696f6e22290a',
                                                              'offset': 7998,
                                                              'remove': {'bytes': 309,
                                                                         'sha256': '0a343fe10ae03acc4f5d91c7f1899bd199ff706a9e17138f401d04b0e0bf1d11'}},
                                                             {'insert_hex': '2020202070617468732e7570646174652828524f4f54202f206a6f75726e616c5f7265666572656e63652e4a4f55524e414c5f504154482c20524f4f54202f206a6f75726e616c5f7265666572656e63652e5245414445525f5041544829290a',
                                                              'offset': 15040,
                                                              'remove': {'bytes': 161,
                                                                         'sha256': 'e30f5bbf4613c6bb4ab4a12db66d4d0c9d97627992775ab1e653dbece8b4d22c'}}],
                                                   'source': {'bytes': 26752,
                                                              'sha256': '639f680c62f96eff241e5719cf1e0481b39292a9834454f4b3b1541f731c27ba'},
                                                   'target': {'bytes': 26535,
                                                              'sha256': 'b7c84f4d6a0df74f40583324eea5cbeb3850de9c3b7ec5ea6d28f6676902607d'},
                                                   'unchanged': [{'bytes': 7592,
                                                                  'offset': 0,
                                                                  'sha256': '207d7c4e0b6404208d0c98690458d29da99ff767c210487ec70f8cb9a1a35ba9'},
                                                                 {'bytes': 332,
                                                                  'offset': 7666,
                                                                  'sha256': '7f01e4e2222cd7089f83282b87a5828c22f1f23f8703f02b7f26e4ad81032c8d'},
                                                                 {'bytes': 6733,
                                                                  'offset': 8307,
                                                                  'sha256': 'dd969695636d101fb24fdd851167d2703dc2027182b44f90e5618c9e3bc7e1c9'},
                                                                 {'bytes': 11551,
                                                                  'offset': 15201,
                                                                  'sha256': '0fffdb82884e87b8a0612abd04318f632ed5ad0c76befd35f8faac8943909182'}]},
 'hia/platform/worker_profiles_current_v1/qualification_common.py': {'edits': [{'insert_hex': '',
                                                                                'offset': 611,
                                                                                'remove': {'bytes': 71,
                                                                                           'sha256': '43585c139fdb07dffcdb33382c4f191649759d3c2eaff35a5664a845d90e7dd9'}},
                                                                               {'insert_hex': '',
                                                                                'offset': 8038,
                                                                                'remove': {'bytes': 212,
                                                                                           'sha256': '1452225214b5634940800ba8d591c0b8453c1eab9a4bce666bdcf714a3b919dd'}},
                                                                               {'insert_hex': '',
                                                                                'offset': 11011,
                                                                                'remove': {'bytes': 87,
                                                                                           'sha256': 'a1acbd34ac4a669109ce326ab27630c40868463d094fe4bd370ebd343c31e7fe'}},
                                                                               {'insert_hex': '',
                                                                                'offset': 11356,
                                                                                'remove': {'bytes': 275,
                                                                                           'sha256': 'a11e7e02119b70bbad7cb2a2ae8a4911f4413cc99f4e8ffbbf04e5d350e40ba3'}},
                                                                               {'insert_hex': '',
                                                                                'offset': 12858,
                                                                                'remove': {'bytes': 172,
                                                                                           'sha256': '44405a8b6029889b46f5d8afea0d5136a108ab9cd95508161e944a6080569bda'}},
                                                                               {'insert_hex': '20726573756c743d7b22737461747573223a2250415353222c22706172656e74223a626173652c2272657461696e65645f66696c6573223a6c656e286f726967696e616c292c22756e6368616e6765645f6f6c645f736f757263655f616e645f746573745f626f64696573223a547275652c0a',
                                                                                'offset': 13056,
                                                                                'remove': {'bytes': 116,
                                                                                           'sha256': 'd9d77085fe729809945760a73f8c3285a1fd3c08b7afb7cc5716217274681867'}},
                                                                               {'insert_hex': '2020202020202020202272657461696e65645f686973746f726963616c5f7075626c69636174696f6e73223a686973746f72792c226f7264696e6172795f636f6e73756d65725f636f64655f6d6f646966696564223a46616c73657d0a',
                                                                                'offset': 13348,
                                                                                'remove': {'bytes': 314,
                                                                                           'sha256': '9ebb716cdb45ad658136e552b8ecadb15b81e268658ed947312524413eca5d5d'}}],
                                                                     'source': {'bytes': 25355,
                                                                                'sha256': '906096aa0416642f713d0e18d9d5a7f8772fa79cb1febe716b6282679f8be439'},
                                                                     'target': {'bytes': 24316,
                                                                                'sha256': 'b3fb6ee7e3b860168091837926cd2fce09610ff54173497f4b7eeb8531092c70'},
                                                                     'unchanged': [{'bytes': 611,
                                                                                    'offset': 0,
                                                                                    'sha256': 'fe263d265f233f42060f446befd04d28c1f79cd972c59948fc159b095e386560'},
                                                                                   {'bytes': 7356,
                                                                                    'offset': 682,
                                                                                    'sha256': 'ad1fce38f5c02f5727a7cd8568dfcf89612ace76f41b80e71eb4a90b1ceb472b'},
                                                                                   {'bytes': 2761,
                                                                                    'offset': 8250,
                                                                                    'sha256': '5429ba84598bf26bac188982faf9f9231cd2e323396c7cfdf59312efa11f3888'},
                                                                                   {'bytes': 258,
                                                                                    'offset': 11098,
                                                                                    'sha256': '0f5598cde5a83131688ec619ae4b0b13cc9839dc598ea1e10558989c13980e6e'},
                                                                                   {'bytes': 1227,
                                                                                    'offset': 11631,
                                                                                    'sha256': 'f0041d5b456d08afa73928f067981d174704eea47eae148d6c5dc2f63d8bbac4'},
                                                                                   {'bytes': 26,
                                                                                    'offset': 13030,
                                                                                    'sha256': '44e6c238ba9c966020a58d23d7ede447b829dc2d7064fbebb9061ef91471819b'},
                                                                                   {'bytes': 176,
                                                                                    'offset': 13172,
                                                                                    'sha256': '44fcbd20cfe85c81c2f8d3267bdff81d9a3b9ef1f1697fb6bfade6b49c166c01'},
                                                                                   {'bytes': 11693,
                                                                                    'offset': 13662,
                                                                                    'sha256': 'cdb526dd13a2fead93363fa6b04f5161b09b7438e5cc45ff02cac0623baeee61'}]}}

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

def recover_helper_source(name,raw):
 require(name in HELPER_SOURCE_INVERSES,"Undeclared current helper source")
 spec=HELPER_SOURCE_INVERSES[name]
 require(isinstance(raw,bytes) and identity(raw)==spec["source"]
         and spec["target"]==MODULE_PINS[name],"Current helper revision differs: "+name)
 pieces=[];unchanged=[];cursor=0
 for edit in spec["edits"]:
  require(set(edit)=={"offset","remove","insert_hex"} and type(edit["offset"]) is int,
          "Helper inverse edit shape differs")
  at=edit["offset"];removed=edit["remove"]
  require(set(removed)=={"bytes","sha256"} and type(removed["bytes"]) is int
          and removed["bytes"]>=0 and cursor<=at<=len(raw)
          and at+removed["bytes"]<=len(raw),"Helper inverse range differs")
  require(identity(raw[at:at+removed["bytes"]])==removed,"Helper inverse changed region differs")
  encoded=edit["insert_hex"]
  require(isinstance(encoded,str) and len(encoded)%2==0
          and all(c in "0123456789abcdef" for c in encoded),"Helper inverse byte encoding differs")
  kept=raw[cursor:at];unchanged.append({"offset":cursor,**identity(kept)})
  pieces.extend((kept,bytes.fromhex(encoded)));cursor=at+removed["bytes"]
 kept=raw[cursor:];unchanged.append({"offset":cursor,**identity(kept)});pieces.append(kept)
 require(unchanged==spec["unchanged"],"Helper inverse retained regions differ")
 restored=b"".join(pieces)
 require(identity(restored)==MODULE_PINS[name],"Complete retained helper bytes differ")
 return restored

def current_helper_binding(root,current):
 require(Path(__file__).resolve(strict=True)==root/CURRENT_READER_PATH
         and Path(current.__file__).resolve(strict=True)==root/CURRENT_COMMON_PATH
         and Path(current.decisions.native.__file__).resolve(strict=True)==root/DECISIONS_PATH
         and current.ROOT==root,"Loaded current helper belongs to another checkout")
 require(current.journal_transition is journal_reference
         and Path(journal_reference.__file__).resolve(strict=True)==root/JOURNAL_READER_PATH,
         "Loaded journal repair reader differs")
 names=sorted(set(MODULE_PINS)|{CURRENT_READER_PATH,CURRENT_RUNNER_PATH,
  RETAINED_PARENT_READER_PATH,RETAINED_PARENT_RUNNER_PATH,JOURNAL_READER_PATH,
  journal_reference.RETAINED_READER_PATH,journal_reference.JOURNAL_PATH})
 source_before={name:read(root/name) for name in names}
 require(identity(source_before[RETAINED_PARENT_READER_PATH])==RETAINED_PARENT_READER_PIN
         and identity(source_before[RETAINED_PARENT_RUNNER_PATH])==RETAINED_PARENT_RUNNER_PIN,
         "Retained remote-parent reader or original qualifier changed")
 require(identity(source_before[JOURNAL_READER_PATH])==JOURNAL_READER_PIN,
         "Exact journal-v3 reader changed")
 runner=source_before[CURRENT_RUNNER_PATH]
 require(identity(runner)==CURRENT_RUNNER_PIN and runner.count(CURRENT_PARENT_IMPORT)==1,
         "Current journal-parent qualifier differs")
 require(runner.replace(CURRENT_PARENT_IMPORT,RETAINED_PARENT_IMPORT,1)
         ==source_before[RETAINED_PARENT_RUNNER_PATH],
         "Complete current qualifier inverse differs from the original entry")
 require(set(HELPER_SOURCE_INVERSES)=={DECISIONS_PATH,CURRENT_COMMON_PATH},
         "Declared journal helper source roster differs")
 module_values={};transitions={}
 for name,want in MODULE_PINS.items():
  raw=source_before[name];got=identity(raw)
  if name in HELPER_SOURCE_INVERSES:
   restored=recover_helper_source(name,raw)
   require(identity(restored)==want,"Restored helper does not match retained parent-admission pin")
   transitions[name]={"current":got,"prior":want,
    "inverse_identity":identity(json.dumps(HELPER_SOURCE_INVERSES[name],sort_keys=True,separators=(",",":")).encode()),
    "complete_current_to_prior_source_inverse":True,
    "source_inverse_is_not_functional_equivalence_claim":True}
  else:require(got==want,"Unchanged current or remote helper differs: "+name)
  module_values[name]=got
 binding=journal_reference.original_journal_binding(root)
 require(binding["schema"]=="trnm.worker-journal-original-v3.v1"
         and binding["input"]=={"path":journal_reference.JOURNAL_PATH,**journal_reference.CANDIDATE}
         and binding["reader"]=={"path":JOURNAL_READER_PATH,**JOURNAL_READER_PIN}
         and binding["complete_new_to_previous_to_original_source_inverses"] is True
         and binding["ordinary_consumer_code_modified"] is True
         and binding["functional_equivalence_claim"] is False
         and binding["source_interval_unchanged"] is True
         and binding["tests_executed_by_source_reader"]==0
         and binding["native_entries_executed_by_source_reader"] is False,
         "Current journal repair source provenance differs")
 require(len(binding["added_test_roster"])==7
         and binding["added_test_roster"]==list(journal_reference.ADDED_TESTS),
         "Exact seven additional journal tests differ")
 previous=journal_reference.recover_previous_worker_journal(source_before[journal_reference.JOURNAL_PATH])
 committed_previous,previous_git=committed(root,journal_reference.JOURNAL_PATH)
 require(previous==committed_previous and identity(previous)==journal_reference.PRIOR,
         "Recovered previous journal is not the complete actual808 Git source")
 proof={"prior_module_pins":MODULE_PINS,"current_helper_source_transitions":transitions,
  "journal_source_transition":binding,"journal_previous_source_git":previous_git,
  "journal_previous_bytes_match_parent_git":True,
  "retained_parent_reader":{"path":str(root/RETAINED_PARENT_READER_PATH),"identity":RETAINED_PARENT_READER_PIN},
  "retained_parent_runner":{"path":str(root/RETAINED_PARENT_RUNNER_PATH),"identity":RETAINED_PARENT_RUNNER_PIN},
  "current_parent_reader":{"path":str(root/CURRENT_READER_PATH),"identity":identity(source_before[CURRENT_READER_PATH])},
  "current_parent_runner":{"path":str(root/CURRENT_RUNNER_PATH),"identity":CURRENT_RUNNER_PIN},
  "complete_current_runner_to_retained_inverse":True,"ordinary_consumer_code_modified":True,
  "functional_equivalence_claim":False,"new_qualification_claimed":False}
 return module_values,proof,source_before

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
 module_values,current_helper_proof,current_source_before=current_helper_binding(root,current)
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
 proof={"schema":"trnm.worker-current-profiles.remote-v16-journal-parent-binding.v1","status":"PASS","base":BASE,"tree":TREE,"previous_commit":PREVIOUS,
  "qualification_worktree":str(root),"committed_report":report_git,"baseline_report":{"path":str(baseline_path),"identity":REPORT_ID},
  "original_report_paths_preserved":True,"report_facts":facts,"snapshot_pairs":pairs,"sources":source_git,"module_pins":module_values,
  "parent_publications":publication,"all_recorded_parent_source_bytes_match_committed_git":True,"tests_executed":0,
  "existing_failures_or_cancellation_relabelled":False,"whole_worker_native":False,"production_activation":False}
 proof.update(current_helper_proof)
 require({name:read(root/name) for name in current_source_before}==current_source_before,
         "Current journal/helper source interval changed during complete parent admission")
 proof["current_source_interval_unchanged"]=True
 return report,rosters["default"],REPORT_ID,proof
