"""Read the actual completed current-profile parent before the shell cohort.

Historical remote-v16 readers remain unchanged. This reader accepts only the
explicit next-parent contract and the committed complete nine-profile evidence.
"""
from __future__ import annotations
import json,re
from pathlib import Path
from hia.platform.worker_profiles_current_v1 import parent_remote_v16 as git_reference
from . import source_preservation as source
require=source.require
identity=source.identity
git=git_reference.git
REPORT_SCHEMA="trnm.worker-current-four-profiles-remote-v16-consumer.v1"
CAPTURE_SCHEMA="trnm.remote808.qualification-capture.v1"
MODES=("default","feature-unselected","task-lock","ack","log-and-ack","ingress","four-combined","decisions","all-current")
SUITES=("trnm-worker-agent","flush_bounded_runtime","private_submit_stdio")
def preflight_parent_contract(root,base,baseline_path,expected_sha):
 policy=source.contract(root);parent=policy["actual_parent"]
 require(base==parent["commit"] and expected_sha==parent["qualification"]["identity"]["sha256"],
   "Actual next parent qualification identity differs")
 p=Path(baseline_path)
 require(p.is_absolute() and p.resolve(strict=True)==p and
   identity(source.original.regular(p))==parent["qualification"]["identity"],
   "External complete parent report differs")
 return policy
def committed(root,base,reference):
 require(set(reference)=={"relative_path","identity","blob","mode"},"Explicit committed source reference required")
 name=source.relative(reference["relative_path"])
 rows=source.tree_entries(git(root,["ls-tree","-z",base,"--",name]))
 require(rows=={name:{k:reference[k] for k in ("mode","blob")}},"Actual parent Git path identity differs")
 raw=git(root,["cat-file","blob",reference["blob"]])
 require(source.blob(raw)==reference["blob"] and identity(raw)==reference["identity"],
   "Actual parent Git bytes differ")
 return raw
def report_rosters(report,current):
 require(report["schema"]==REPORT_SCHEMA and report["status"]=="PASS"
   and set(report["profiles"])==set(MODES),"Actual nine-profile parent qualification required")
 for key in ("source_unchanged","native_inputs_unchanged","all_actual_worker_and_test_images_unchanged",
             "all_nine_profiles_and_twenty_seven_complete_suites_executed",
             "original_deadlines_and_parallel_tests_unchanged"):
  require(report[key] is True,"Actual parent omitted a complete ordinary gate: "+key)
 for key in ("whole_worker_native","whole_node_native","whole_chain_native","production_activation",
             "package_retirement_accepted","private_profiles_advertised"):
  require(report[key] is False,"Actual parent ordinary scope differs: "+key)
 require(report["node_or_research_targets_executed"]==0 and report["complete_suite_executions"]==27,
   "Actual parent qualified another target scope")
 require(report["branch_comparisons"]["status"]==report["workspace_rustfmt"]["status"]==
   report["configuration_controls"]["status"]==report["elf_controls"]["status"]=="PASS",
   "Actual parent ordinary controls did not complete")
 require(report["workspace_rustfmt"]["exit_code"]==0,"Actual parent workspace format failed")
 rosters={};total=0;images={}
 default={suite:report["profiles"]["default"]["suites"][suite]["roster"] for suite in SUITES}
 for mode in MODES:
  profile=report["profiles"][mode]
  require(profile["status"]=="PASS" and profile["mode"]==mode
    and set(profile["suites"])==set(SUITES) and profile["strict_clippy"]=={"status":"PASS","exit_code":0},
    "Actual parent complete profile differs")
  rosters[mode]={}
  for suite in SUITES:
   row=profile["suites"][suite];names=row["roster"];execution=row["execution"]
   require(row["filtered"] is False and len(names)==len(set(names))
     and names==current.expected_roster(mode,suite,default[suite])
     and execution["status"]=="PASS" and execution["complete_roster_executed"] is True
     and execution["exit_code"]==0 and execution["timed_out"] is False
     and execution["failed"]==0 and execution["passed"]==len(names),
     "Actual parent original full test roster or execution differs")
   rosters[mode][suite]=names;total+=len(names)
  require(len(profile["actual_image_identities"])==4
    and not set(images)&set(profile["actual_image_identities"]),"Parent actual ELF roster collides")
  images.update(profile["actual_image_identities"])
 require(total==report["actual_rust_tests"] and len(images)==36,"Parent actual test or ELF total differs")
 return rosters,images
def verify_parent(root,baseline_path,expected_sha,base,current):
 root=Path(root);policy=preflight_parent_contract(root,base,baseline_path,expected_sha)
 parent=policy["actual_parent"];head=git(root,["rev-parse","HEAD"]).decode().strip()
 require(head==base,"Shell checkout is not the exact completed current-profile parent")
 headers=git(root,["cat-file","commit",base]).split(b"\n\n",1)[0].splitlines()
 require([row[5:].decode() for row in headers if row.startswith(b"tree ")]==[parent["tree"]]
   and [row[7:].decode() for row in headers if row.startswith(b"parent ")]==[parent["previous_commit"]],
   "Actual next-parent commit/tree/sole-parent differs")
 raw=committed(root,base,parent["qualification"]);external=source.original.regular(Path(baseline_path))
 require(raw==external,"External baseline differs from the committed complete report")
 report=json.loads(raw);capture=json.loads(committed(root,base,parent["capture"]))
 require(report["parent"]==policy["historical_incoming_commit"]
   and report["original_source_binding"]["parent"]==policy["historical_incoming_commit"]
   and report["original_source_binding"]["ordinary_consumer_code_modified"] is True
   and report["original_source_binding"]["functional_equivalence_claim"] is False
   and report["original_source_binding"]["all_other_parent_worker_source_and_test_bodies_unchanged"] is True
   and report["original_source_binding"]["journal_previous_bytes_match_parent_git"] is True,
   "Actual parent does not bind the completed journal repair before the shell change")
 require(capture["schema"]==CAPTURE_SCHEMA and capture["status"]=="PASS"
   and capture["base"]==policy["historical_incoming_commit"]
   and capture["source_bytes_and_modes_captured"] is True
   and capture["source_index_modified"] is False and capture["tests_reexecuted"] is False
   and capture["historical_reports_relabelled"] is False,"Actual committed qualification capture differs")
 journal_binding=source.retained_journal_binding(root)
 require(report["original_source_binding"]["journal_source_transition"]==journal_binding
   and capture["ordinary_consumer_code_modified"] is True
   and capture["functional_equivalence_claim"] is False,
   "Actual parent qualification/capture omitted the functional journal repair")
 transition_ref=parent["journal_source_transition"]
 transition=json.loads(committed(root,base,transition_ref))
 require(transition["schema"]=="trnm.worker-journal.repair-source-transition.v1"
   and transition["status"]=="SOURCE_TRANSITION_APPLIED_NOT_QUALIFIED"
   and transition["base"]==policy["historical_incoming_commit"]
   and transition["ordinary_consumer_code_modified"] is True
   and transition["functional_equivalence_claim"] is False
   and transition["journal_source_transition"]==journal_binding,
   "Actual parent committed journal transition differs")
 transition_capture=capture["original_reports"]["journal_source_transition"]
 require(transition_capture["original_bytes_preserved"] is True
   and transition_capture["original"]["identity"]==transition_capture["captured"]["identity"]==transition_ref["identity"],
   "Committed journal transition is not the captured original")
 for name,pin in source.JOURNAL_SOURCES.items():
  require({k:capture["sources"][name][k] for k in ("bytes","sha256")}==pin,
    "Actual parent captured journal source differs: "+name)
 require(tuple(current.MODES)==MODES and tuple(current.SUITES)==SUITES,
   "Original nine profiles or three complete suites changed")
 rosters,images=report_rosters(report,current)
 require(capture["facts"]["worker_profiles"]==9 and capture["facts"]["worker_complete_suites"]==27
   and capture["facts"]["worker_actual_final_images"]==36
   and capture["facts"]["worker_actual_rust_tests"]==report["actual_rust_tests"]
   and capture["actual_artifacts"]["worker_actual_images"]==images,
   "Actual capture and Worker complete qualification disagree")
 prior_raw,prior_meta=git_reference.committed(root,git_reference.REPORT_REL,git_reference.REPORT_BLOB)
 require(identity(prior_raw)==git_reference.REPORT_ID,"Retained incoming baseline report changed")
 incoming=json.loads(prior_raw);incoming_rosters,incoming_facts=git_reference.validate_report(incoming)
 repair_tests=set(source.journal.ADDED_TESTS)
 incoming_main=set(incoming_rosters["default"]["trnm-worker-agent"])
 require(len(repair_tests)==7 and not incoming_main.intersection(repair_tests),
   "Historical incoming report already contains a repair test")
 expected_default=dict(incoming_rosters["default"])
 expected_default["trnm-worker-agent"]=sorted(incoming_main|repair_tests)
 require(rosters["default"]==expected_default
   and set(current.decisions.ADDED_TESTS)==set(incoming["selected_added_tests"]),
   "Actual parent default delta must be exactly the seven journal repair tests; other rosters are unchanged")
 original_tests=policy["original_tests"]
 require(set(original_tests["ids"])<=set(rosters["default"]["trnm-worker-agent"]),
   "The original three shell parser tests did not execute in the parent")
 source_maps={}
 report_links={"qualification":"worker_qualification","worker_source_before":"worker_source_before",
               "worker_source_after":"worker_source_after"}
 for field,role in report_links.items():
  pin=parent[field]["identity"];row=capture["original_reports"][role]
  require(row["original_bytes_preserved"] is True
    and row["original"]["identity"]==row["captured"]["identity"]==pin,
    "Captured original Worker report/source bytes differ")
 for label in ("before","after"):
  reference=parent["worker_source_"+label]
  source_maps[label]=json.loads(committed(root,base,reference))
 require(source_maps["before"]==source_maps["after"] and source_maps["before"],
   "Actual parent Worker source interval differs")
 source_map=source_maps["after"]
 require(all(source_map.get(name)==pin for name,pin in source.JOURNAL_SOURCES.items()),
   "Parent Worker source maps omitted the repaired journal or its retained readers")
 require(capture["worker_source_binding"]["parent"]==policy["historical_incoming_commit"]
   and capture["worker_source_binding"]["source_count"]==len(source_map)
   and capture["worker_source_binding"]["all_sources_bound_to_final_union"] is True,
   "Actual captured Worker source domain differs")
 rows=git_reference.tree_entries(git(root,["ls-tree","-r","-z",base]))
 names=sorted(source_map);oids=[]
 for name in names:
  source.relative(name)
  require(name in rows and rows[name]["kind"]=="blob" and rows[name]["mode"] in ("100644","100755"),
    "Actual parent Worker source is absent or nonregular: "+name)
  oids.append(rows[name]["blob"])
 data=git(root,["cat-file","--batch"],("\n".join(oids)+"\n").encode());at=0;source_git={}
 for name,oid in zip(names,oids):
  end=data.index(b"\n",at);header=data[at:end].decode().split()
  require(len(header)==3 and header[0]==oid and header[1]=="blob","Actual parent source batch header differs")
  length=int(header[2]);begin=end+1;body=data[begin:begin+length];at=begin+length
  require(length>=0 and len(body)==length and data[at:at+1]==b"\n","Actual parent source batch payload differs");at+=1
  item=capture["sources"][name]
  require(source.blob(body)==oid and identity(body)==source_map[name]=={k:item[k] for k in ("bytes","sha256")}
    and item["mode"]==rows[name]["mode"] and item["blob"]==oid
    and ("100755" if item["posix_mode"]&0o111 else "100644")==item["mode"],
    "Actual parent Worker source bytes/mode differ from capture and committed Git: "+name)
  source_git[name]={"mode":rows[name]["mode"],"blob":oid,**identity(body)}
 require(at==len(data),"Unexpected actual parent source batch output")
 inverse=source.original.contract(root)
 require([list(row) for row in current.decisions.native.ENTRIES]==inverse["candidate_entries"],
   "Current shell archive entry roster differs from its strict source inverse")
 publication={};native_rel=source.NATIVE
 for kind,prefix,field,archive_name in (
   ("decisions","worker_decisions","decisions_inputs","libtrnm_worker_decisions_hia.a"),
   ("clock","worker_clock","clock_inputs","libtrnm_worker_clock_hia.a")):
  files={};values={}
  for suffix in ("source.json","binding.rs","selfhost.hex"):
   name=native_rel+prefix+"_"+suffix;item=capture["sources"][name]
   reference={"relative_path":name,"identity":{k:item[k] for k in ("bytes","sha256")},
              "blob":item["blob"],"mode":item["mode"]}
   body=committed(root,base,reference)
   require(identity(body)==report[field][prefix+"_"+suffix],"Actual parent publication report differs")
   files[suffix]=reference;values[suffix]=body
  manifest=json.loads(values["source.json"]);archive=source.decode_hex(values["selfhost.hex"])
  require(identity(archive)==manifest["archive"]==report[field][archive_name],
    "Actual parent archive bytes differ from its source-bound report")
  for name,pin in manifest["sources"].items():
   require(name in capture["sources"] and pin=={k:capture["sources"][name][k] for k in ("bytes","sha256")},
     "Parent native source binding leaves its actual captured source union")
  members=current.archive_members(archive)
  require(list(members)==[row["object_name"] for row in manifest["objects"]],
    "Parent archive member order differs from its manifest")
  for row in manifest["objects"]:
   require(identity(members[row["object_name"]])==row["object"]==report[field][row["object_name"]],
     "Parent complete native object differs from its actual report")
  if kind=="decisions":
   require([[row[k] for k in ("role","source","symbol")] for row in manifest["objects"]]==inverse["original_entries"]
     and len(members)==30,"Actual parent must have the original thirty complete decision members")
  else:require(len(members)==2,"Actual parent separate clock archive differs")
  publication[kind]={"files":files,"archive":identity(archive),"object_count":len(members),
                     "all_complete_objects_match_actual_report":True}
 require(git(root,["rev-parse","HEAD"]).decode().strip()==head
   and source.original.regular(Path(baseline_path))==external
   and source.contract(root)==policy,"Actual parent admission inputs changed")
 proof={"schema":"trnm.worker-shell-program.completed-parent-binding.v1","status":"PASS",
   "base":base,"tree":parent["tree"],"previous_commit":parent["previous_commit"],
   "qualification_worktree":str(root),"committed_report":parent["qualification"],
   "committed_capture":parent["capture"],"baseline_report":{"path":str(baseline_path),"identity":identity(raw)},
   "actual_complete_suites":27,"actual_images":36,"actual_rust_tests":report["actual_rust_tests"],
   "source_count":len(source_git),"sources":source_git,"parent_publications":publication,
   "historical_incoming_report":prior_meta,"historical_incoming_facts":incoming_facts,
   "current_module_pins":policy["current_module_pins"],
   "parent_journal_source_binding":journal_binding,"parent_journal_transition":transition_ref,
   "parent_journal_functional_change":True,"journal_modified_in_this_cohort":False,
   "all_recorded_parent_source_bytes_match_committed_git":True,
   "original_parser_tests_retained_in_complete_parent_suite":True,
   "tests_executed_by_parent_admission":0,"existing_failures_or_cancellation_relabelled":False,
   "whole_worker_native":False,"production_activation":False}
 return report,rosters["default"],parent["qualification"]["identity"],proof
