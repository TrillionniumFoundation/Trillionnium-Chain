"""Admit an actually published Existing49 Worker parent without replaying its shell change.

The prior 30-to-31 admission stays byte-exact in its original modules. This
entry requires the published 31-member parent and all three original suites.
"""
from __future__ import annotations
import json
from pathlib import Path
from hia.platform.worker_shell_program_v1 import parent_current as retained_parent
from . import source_preservation_inherited_v8 as source

require = source.require
identity = source.identity
git = retained_parent.git
REPORT_SCHEMA = "trnm.worker-current-inherited-shell-program-consumer.v7"
MODES = ("default", "feature-unselected", "task-lock", "ack", "log-and-ack",
         "ingress", "four-combined", "decisions", "all-current")
SUITES = ("trnm-worker-agent", "flush_bounded_runtime", "private_submit_stdio")

def preflight_parent_contract(root, base, baseline_path, expected_sha):
    policy, _ = source._bound(root)
    parent = policy["actual_parent"]
    reference = parent["reports"]["worker_qualification"]
    require(base == parent["commit"] and expected_sha == reference["identity"]["sha256"],
            "actual published Existing49 Worker qualification identity differs")
    path = Path(baseline_path)
    require(path.is_absolute() and path.resolve(strict=True) == path
            and identity(source.read(path.parent, path.name)[0]) == reference["identity"],
            "external actual Existing49 Worker baseline differs")
    return policy

def _git_sources(root, parent, entries, source_map, captured_sources):
    head = git(root, ["rev-parse", "HEAD"]).decode().strip()
    require(head == parent["commit"], "inherited Worker checkout is not its actual Existing49 parent")
    headers = git(root, ["cat-file", "commit", head]).split(b"\n\n", 1)[0].splitlines()
    require([row[5:].decode() for row in headers if row.startswith(b"tree ")] == [parent["tree"]]
            and [row[7:].decode() for row in headers if row.startswith(b"parent ")] == [parent["previous_commit"]],
            "actual Existing49 commit/tree/sole-parent differs")
    rows = retained_parent.git_reference.tree_entries(git(root, ["ls-tree", "-r", "-z", head]))
    for name, expected in entries.items():
        source.relative(name)
        require(name in rows and rows[name]["kind"] == "blob"
                and rows[name]["mode"] == expected["git_mode"] and rows[name]["blob"] == expected["blob"],
                "actual Existing49 committed source/report metadata differs: " + name)
    names = sorted(source_map)
    oids = [rows[name]["blob"] for name in names]
    data = git(root, ["cat-file", "--batch"], ("\n".join(oids) + "\n").encode())
    at = 0
    source_git = {}
    for name, oid in zip(names, oids):
        end = data.index(b"\n", at)
        header = data[at:end].decode().split()
        require(len(header) == 3 and header[0] == oid and header[1] == "blob",
                "actual Existing49 Worker source batch header differs")
        length = int(header[2])
        begin = end + 1
        body = data[begin:begin + length]
        at = begin + length
        require(length >= 0 and len(body) == length and data[at:at + 1] == b"\n",
                "actual Existing49 Worker source batch payload differs")
        at += 1
        item = captured_sources[name]
        require(source.blob(body) == oid and identity(body) == source_map[name]
                == {k: item[k] for k in ("bytes", "sha256")}
                and item["mode"] == rows[name]["mode"] and item["blob"] == oid
                and ("100755" if item["posix_mode"] & 0o111 else "100644") == item["mode"],
                "actual Existing49 Worker bytes/modes differ from its capture and committed Git")
        source_git[name] = {"mode": rows[name]["mode"], "blob": oid, **identity(body)}
    require(at == len(data) and git(root, ["rev-parse", "HEAD"]).decode().strip() == head,
            "actual Existing49 Git source interval differs")
    return source_git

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
    root = Path(root)
    _, io_observed, io_view = source.projection._consumer_view(root)
    existing_reader = io_view.reader
    _, existing_observed, existing_view = existing_reader._consumer_view(root)
    path_reader = existing_view.reader
    _, path_observed, path_view = path_reader._consumer_view(root)
    owner_reader = path_view.reader
    _, owner_observed, names_view = owner_reader._consumer_view(root)
    names_reader = names_view.reader
    prepared, _ = names_reader._read(root, names_reader.PREPARED_WORKER, names_reader.PREPARED_WORKER_PIN)
    original_tests = json.loads(prepared)["original_tests"]["ids"]
    names_view.check()
    owner_reader._interval(root, owner_observed)
    path_view.check()
    path_reader._interval(root, path_observed)
    existing_view.check()
    existing_reader._interval(root, existing_observed)
    io_view.check()
    source.projection._interval(root, io_observed)
    return original_tests

def verify_parent(root, baseline_path, expected_sha, base, current):
    root = Path(root)
    policy = preflight_parent_contract(root, base, baseline_path, expected_sha)
    actual_policy, sources, worker_before, lineage, observed = source.evidence(root)
    require(policy == actual_policy and tuple(current.MODES) == MODES and tuple(current.SUITES) == SUITES,
            "actual Existing49 parent or original Worker suite selection differs")
    parent = policy["actual_parent"]
    reference = parent["reports"]["worker_qualification"]
    raw = source.projection._committed_reference(root, reference, observed)
    external = source.read(Path(baseline_path).parent, Path(baseline_path).name)
    require(raw == external[0], "external baseline differs from committed Existing49 qualification")
    report = json.loads(raw)
    rosters, images = report_rosters(report, current)
    binding = report["original_source_binding"]
    inherited_tests = list(source.historical.journal.ADDED_TESTS)
    require(len(inherited_tests) == 7 and len(set(inherited_tests)) == 7
            and set(inherited_tests) <= set(rosters["default"]["trnm-worker-agent"])
            and binding["journal_repair_tests_inherited_from_parent"] == inherited_tests
            and binding["retained_journal_source_binding"] == source.historical.retained_journal_binding(root),
            "actual Existing49 parent omitted or changed inherited journal cases")
    original_tests = original_parser_tests(root)
    require(set(original_tests) <= set(rosters["default"]["trnm-worker-agent"]),
            "actual Existing49 parent omitted the original shell parser tests")
    cap = json.loads(source.projection._committed_reference(root, parent["reports"]["capture"], observed))
    require(cap["actual_artifacts"]["worker_actual_images"] == images
            and cap["facts"]["worker_actual_rust_tests"] == report["actual_rust_tests"],
            "actual Existing49 capture and complete Worker qualification disagree")
    source_git = _git_sources(root, parent, lineage["git_entries"], worker_before, sources)
    inherited = source.projection._worker_inheritance(root, policy, sources, worker_before, observed)
    source.projection._interval(root, observed)
    require(source.read(Path(baseline_path).parent, Path(baseline_path).name) == external
            and source._bound(root)[0] == policy,
            "actual Existing49 parent admission inputs changed")
    proof = {
        "schema": "trnm.worker-current-inherited-shell.published-parent-binding.v8",
        "status": "PASS", "base": base, "tree": parent["tree"],
        "previous_commit": parent["previous_commit"], "qualification_worktree": str(root),
        "committed_report": reference, "committed_capture": parent["reports"]["capture"],
        "source_commit_binding": parent["source_commit_binding"],
        "baseline_report": {"path": str(baseline_path), "identity": identity(raw)},
        "actual_complete_suites": 27, "actual_images": 36,
        "actual_rust_tests": report["actual_rust_tests"], "source_count": len(source_git),
        "sources": source_git, "parent_lineage": lineage,
        "inherited_source_binding": inherited,
        "parent_decision_archive_members": 31, "parent_clock_archive_members": 2,
        "ordinary_required_symbols": 30, "unit_required_symbols": 31,
        "retained_journal_source_binding": binding["retained_journal_source_binding"],
        "journal_repair_tests_inherited_from_parent": inherited_tests,
        "inherited_cases_added_again": False,
        "all_recorded_parent_source_bytes_match_committed_git": True,
        "original_parser_tests_retained_in_complete_parent_suite": True,
        "old_thirty_to_thirty_one_admission_executed": False,
        "tests_executed_by_parent_admission": 0,
        "existing_failures_or_cancellation_relabelled": False,
        "parent_qualification_used_as_current": False,
        "whole_worker_native": False, "production_activation": False,
    }
    return report, rosters["default"], reference["identity"], proof

def source_preservation(commands, base, current):
    return source.source_preservation(commands, base, current)
