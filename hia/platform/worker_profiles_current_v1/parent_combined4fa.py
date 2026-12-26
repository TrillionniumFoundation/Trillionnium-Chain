"""Separate the actual fixed Git parent from retained complete Worker qualification."""
from __future__ import annotations
import json
from pathlib import Path
from . import source_preservation_combined4fa as source
require=source.require
identity=source.identity
git=source.git
REPORT_SCHEMA="trnm.worker-current-four-profiles-shell-program-consumer.v1"
MODES=("default","feature-unselected","task-lock","ack","log-and-ack",
       "ingress","four-combined","decisions","all-current")
SUITES=("trnm-worker-agent","flush_bounded_runtime","private_submit_stdio")

def preflight_parent_contract(root,base,baseline_path,expected_sha):
    policy,_=source._bound(root)
    reference=source._STATE["refs"]["retained_worker_qualification"]
    require(base==source.BASE and expected_sha==source.pin(reference)["sha256"],
            "Actual Git parent or retained Worker qualification identity differs")
    path=Path(baseline_path)
    require(path.is_absolute() and path.resolve(strict=True)==path
            and source.read(path.parent,path.name)[0]==source.external(reference),
            "External complete retained Worker baseline differs")
    return policy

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
def original_parser_tests(root):
    source._bound(root)
    history=source._STATE["history"]
    name="hia/platform/node_initialization_current_v1/worker_parent_contract_before_marker_create_v1.json"
    raw,mode=history.at(name,"marker19_source_history")
    require(identity(raw)=={"bytes":6009,"sha256":"c8d75267b28d7ef9da0c6e39d7ed5021e8c46437f67b5d4e24af7e939172d22e"}
            and mode==0o644,"Original exact prepared Worker parser report differs")
    names=json.loads(raw)["original_tests"]["ids"]
    require(isinstance(names,list) and names and len(names)==len(set(names)),
            "Original prepared parser roster is invalid")
    history.check()
    return names

def verify_parent(root,baseline_path,expected_sha,base,current):
    root=Path(root)
    policy=preflight_parent_contract(root,base,baseline_path,expected_sha)
    require(tuple(current.MODES)==MODES and tuple(current.SUITES)==SUITES,
            "Original nine modes or complete three suites differ")
    source_binding=source.evidence(root);entries=source.actual_git(root)
    reference=source._STATE["refs"]["retained_worker_qualification"]
    raw=source.external(reference)
    require(source.read(Path(baseline_path).parent,Path(baseline_path).name)[0]==raw,
            "External retained Worker report changed")
    report=json.loads(raw);rosters,images=report_rosters(report,current)
    binding=report["original_source_binding"]
    inherited_tests=list(source.historical.journal.ADDED_TESTS)
    require(len(inherited_tests)==7 and len(set(inherited_tests))==7
            and set(inherited_tests)<=set(rosters["default"]["trnm-worker-agent"])
            and binding["journal_repair_tests_inherited_from_parent"]==inherited_tests
            and binding["retained_journal_source_binding"]==source.historical.retained_journal_binding(root),
            "Retained repaired journal or its seven original tests differ")
    parser=original_parser_tests(root)
    require(set(parser)<=set(rosters["default"]["trnm-worker-agent"]),
            "Retained Worker baseline omitted original parser tests")
    cap=source._STATE["cap"]
    require(cap["actual_artifacts"]["worker_actual_images"]==images
            and cap["facts"]["worker_actual_rust_tests"]==report["actual_rust_tests"],
            "Retained capture and complete actual Worker qualification disagree")
    source._STATE["history"].check();source._bound(root)
    actual_crates={name:row for name,row in entries.items()
                   if any(name.startswith(crate+"/") for crate in source.CRATES)}
    proof={"schema":"trnm.fixed4fa.worker-baseline-binding.v1","status":"PASS",
        "base":base,"tree":source.BASE_TREE,"previous_commit":source.BASE_PREVIOUS,
        "qualification_worktree":str(root),"actual_git_parent":policy["actual_git_parent"],
        "parent_roles":policy["parent_roles"],"source_admission":source._STATE["admission_ref"],
        "qualified_ancestor":source.ANCESTOR,"retained_snapshot":source.SNAPSHOT,
        "retained_native_baseline":policy["retained_native_baseline"],
        "retained_product_baseline":policy["retained_product_baseline"],
        "baseline_report":{"path":str(baseline_path),"identity":identity(raw)},
        "retained_complete_suites":27,"retained_actual_images":36,
        "retained_actual_rust_tests":report["actual_rust_tests"],
        "actual_git_parent_worker_entries":actual_crates,"source_history_binding":source_binding,
        "actual_git_parent_decision_archive_members":30,"retained_decision_archive_members":31,
        "retained_clock_archive_members":2,"ordinary_required_symbols":30,"unit_required_symbols":31,
        "retained_journal_source_binding":binding["retained_journal_source_binding"],
        "journal_repair_tests_inherited_from_parent":inherited_tests,"inherited_cases_added_again":False,
        "original_parser_tests_retained_in_complete_baseline":True,
        "source_only_layers_claimed_as_published_parents":False,
        "retained_snapshot_final_postflight_passed":False,
        "retained_snapshot_usable_as_canonical_parent":False,
        "tests_executed_by_parent_admission":0,"existing_failures_or_cancellation_relabelled":False,
        "parent_qualification_used_as_current":False,"whole_worker_native":False,"production_activation":False}
    return report,rosters["default"],identity(raw),proof

def source_preservation(commands,base,current):
    return source.source_preservation(commands,base,current)
