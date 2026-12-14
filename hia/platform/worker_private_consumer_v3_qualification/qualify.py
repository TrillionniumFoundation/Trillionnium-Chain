"""Repeat the complete ordinary and selected r4 Worker qualification."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
import traceback

from hia.platform.worker_private_main_split_v2.commands import Commands
from hia.platform.worker_private_submission_static_v6 import package
from . import checkout, contract as c


def expected_additions(root):
    raw = c.read_source(root, "hia/platform/worker_private_consumer_v3/consumer_tests.rs")
    names = re.findall(rb"(?m)^fn (private_consumer_[a-z_]+)\(", raw)
    c.require(len(names) == len(set(names)) == 8, "The exact eight new selected Worker tests changed")
    return sorted("private_submission_consumer_tests::" + name.decode() for name in names)


def compare_outcomes(reference, candidate, additions):
    """Equal failures remain failures; incomplete output never becomes a pass."""
    pairs, retained_equal, additional_passed, every_suite_passed = {}, True, True, True
    for name in c.SUITES:
        left, right = reference["suites"][name], candidate["suites"][name]
        old_roster, new_roster = left["roster"], right["roster"]
        expected = additions if name == "trnm-worker-agent" else []
        c.require(len(old_roster) == c.COUNTS["reference"][name]
                  and len(new_roster) == c.COUNTS["candidate"][name]
                  and len(old_roster) == len(set(old_roster))
                  and len(new_roster) == len(set(new_roster))
                  and set(new_roster) == set(old_roster) | set(expected)
                  and not set(old_roster) & set(expected),
                  "Original/selected complete test name relationship differs: " + name)
        a, b = left["execution"], right["execution"]
        complete = a["complete_roster_executed"] and b["complete_roster_executed"]
        original_statuses = {test: ("FAILED" if test in a["failed_names"] else "ok")
                             for test in old_roster} if complete else None
        selected_statuses = {test: ("FAILED" if test in b["failed_names"] else "ok")
                             for test in new_roster} if complete else None
        equal = complete and all(original_statuses[test] == selected_statuses[test] for test in old_roster)
        extra_ok = complete and all(selected_statuses[test] == "ok" for test in expected)
        retained_equal = retained_equal and equal
        additional_passed = additional_passed and extra_ok
        every_suite_passed = every_suite_passed and all(
            observed["status"] == "PASS" and observed["exit_code"] == 0
            and not observed["timed_out"] and observed["complete_roster_executed"]
            and observed["passed"] == len(roster) and observed["failed"] == 0
            and observed["failed_names"] == []
            for observed, roster in ((a, old_roster), (b, new_roster)))
        pairs[name] = {
            "original_count": len(old_roster), "selected_count": len(new_roster),
            "complete_rosters_executed": complete, "original_statuses": original_statuses,
            "selected_statuses": selected_statuses, "original_outcomes_equal": equal,
            "additional_tests": expected, "additional_tests_passed": extra_ok,
            "original_failed": a["failed"], "selected_failed": b["failed"],
            "original_status": a["status"], "selected_status": b["status"],
        }
    return {
        "suites": pairs, "all_400_original_outcomes_equal": retained_equal,
        "all_eight_additions_passed": additional_passed,
        "full_worker_accepted": (reference["status"] == candidate["status"] == "PASS"
                                 and every_suite_passed and retained_equal and additional_passed),
        "identical_original_failure_is_acceptance": False,
    }


def native_inputs(directory):
    data = c.original.unique_json((directory / "static-owner.json").read_bytes())
    names = {"static-owner.json", "owner.a", "owner_sections.ld", "frozen-ack.a", "private-plus-ack.o",
             "native/automatic/custody/v2/v1/automatic/manual/file/owner.elf"}
    names.update("objects/" + name for name in data["member_order"])
    return {name: c.identity(c.read_source(directory, name)) for name in sorted(names)}


def qualify(output, target):
    c.require(Path.cwd().resolve() == c.ROOT, "Run qualification from its actual clean producer root")
    output, target = Path(output).resolve(), Path(target).resolve()
    c.require(not output.exists() and not target.exists()
              and not output.is_relative_to(c.ROOT) and not target.is_relative_to(c.ROOT)
              and not output.is_relative_to(target) and not target.is_relative_to(output),
              "Use fresh separate evidence and Cargo target paths outside the producer")
    output.mkdir(parents=True)
    target.mkdir(parents=True)
    result = {"schema": c.SCHEMA, "status": "FAIL", "production_activation": False,
              "native_owner_bridge": c.MANIFEST_IDENTITY, "full_worker_accepted": False,
              "ptrace_invoked": False, "runtime_failure_relabelled_as_pass": False}
    before = reference = candidate = native_before = None
    commands = None
    try:
        before = c.capture(c.ROOT, "reference")
        c.save(output / "producer-before.json", before)
        commands = Commands(output / "commands", c.ROOT, before["sources"])
        result["qualifier_sources"] = before["qualifier_sources"]
        result["complete_original_worker_binding"] = c.bind_original_worker(c.ROOT)
        result["r4_source_admission"] = c.reference_admission(c.ROOT)
        result["selected_distributed_source_pack"] = c.selected_pack_scope(c.ROOT)
        result["original_source_pack_is_selected_pack_acceptance"] = False
        reference_root = output / "reference-checkout"
        checkout.clone(commands, c.ROOT, reference_root, before["context"]["head"])
        reference = c.capture(reference_root, "reference")
        c.require(reference["sources"] == before["sources"]
                  and reference["git_bindings"] == before["git_bindings"],
                  "Actual reference checkout differs from its clean producer")
        c.save(output / "reference-before.json", reference)
        result["actual_reference"] = reference["context"]
        candidate_root, candidate, proof = checkout.materialize(commands, reference, output)
        result["actual_candidate"] = candidate["context"]
        result["candidate_source_contract"] = proof
        result["reference_source_admission"] = c.effective_admission(reference_root, "reference")
        result["candidate_source_admission"] = c.effective_admission(candidate_root, "candidate")
        native = output / "static-owner"
        reference_commands = Commands(output / "native-commands", reference_root, reference["sources"])
        reference_commands.run("fresh-nineteen-object-owner",
            [sys.executable, "-B", "-m", "hia.platform.worker_private_submission_static_v6.build",
             "--output", native], cwd=reference_root, timeout=240,
             env=c.qualification_environment())
        built = c.original.unique_json((native / "static-owner.json").read_bytes())
        portable = package.static_binding(native, built)
        c.require(portable == c.manifest(reference_root)["static_owner"]
                  and c.identity((native / "owner.a").read_bytes()) == c.ARCHIVE_IDENTITY,
                  "Fresh nineteen-object static owner differs from frozen r4 delivery")
        native_before = native_inputs(native)
        c.save(output / "native-before.json", native_before)
        result["static_owner_reproduction"] = {
            "status": "PASS", "archive": c.ARCHIVE_IDENTITY, "members": len(built["member_order"]),
            "public_entries": len(built["public"]), "native_globals": len(built["defined_globals"]),
            "genuine_hia_objects": len(built["genuine_hia_objects"]), "portable_binding_equal": True,
            "commands": reference_commands.records,
        }
        phases = {}
        for role, root in (("reference", reference_root), ("candidate", candidate_root)):
            phase_output = output / (role + "-worker")
            process = commands.run(role + "-complete-worker-phase", [sys.executable, "-B", "-m",
                "hia.platform.worker_private_consumer_v3_qualification.worker",
                "--output", phase_output, "--target-dir", target, "--role", role, "--native", native],
                cwd=root, env=c.qualification_environment(), timeout=3600,
                succeeds=False, keep_timeout=True)
            receipt = phase_output / "result.json"
            if receipt.is_file():
                phase = c.original.unique_json(receipt.read_bytes())
                expected_domain = reference if role == "reference" else candidate
                c.require(phase.get("schema") == c.SCHEMA and phase.get("role") == role
                          and phase.get("actual_context") == expected_domain["context"]
                          and phase.get("qualifier_sources") == before["qualifier_sources"],
                          "Worker phase receipt belongs to a different actual source domain")
            else:
                phase = {"status": "FAIL", "failure": "Worker phase produced no complete result receipt"}
            observed = commands.records[-1]
            if observed["timed_out"] or process.returncode not in (0, 1):
                phase = {**phase, "status": "FAIL", "phase_process_failure": {
                    "exit_code": process.returncode, "timed_out": observed["timed_out"]}}
            if process.returncode == 1 and phase.get("status") == "PASS":
                phase = {**phase, "status": "FAIL", "phase_process_failure": "Nonzero process with PASS receipt"}
            phases[role] = phase
            c.save(output / "worker-phases.json", phases)
        result["actual_worker_phases"] = phases
        if all(set(phase.get("suites", {})) == set(c.SUITES) for phase in phases.values()):
            comparison = compare_outcomes(phases["reference"], phases["candidate"], expected_additions(c.ROOT))
            c.save(output / "baseline-comparison.json", comparison)
            result["comparison"] = comparison
            result["full_worker_accepted"] = comparison["full_worker_accepted"]
        result["status"] = "PASS" if result["full_worker_accepted"] else "FAIL"
        if result["status"] != "PASS":
            result["failure"] = "A complete ordinary/selected Worker gate failed or did not execute completely."
    except Exception as error:
        result.update(status="FAIL", full_worker_accepted=False, failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        try:
            if before is not None:
                after = c.capture(c.ROOT, "reference")
                c.save(output / "producer-after.json", after)
                c.require(before == after, "Producer sources changed during qualification")
            for role, prior in (("reference", reference), ("candidate", candidate)):
                if prior is not None:
                    after = c.capture(Path(prior["context"]["root"]), role)
                    c.save(output / (role + "-after.json"), after)
                    c.require(prior == after, "Actual " + role + " checkout changed during qualification")
            if native_before is not None:
                after = native_inputs(output / "static-owner")
                c.save(output / "native-after.json", after)
                c.require(native_before == after, "Measured static native reproduction changed")
            result["all_actual_source_domains_unchanged"] = all(
                item is not None for item in (before, reference, candidate, native_before))
        except Exception as error:
            result.update(status="FAIL", full_worker_accepted=False, source_failure=repr(error),
                          all_actual_source_domains_unchanged=False)
        if commands is not None:
            result["commands"] = commands.records
        c.save(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--target-dir", required=True, type=Path)
    args = parser.parse_args()
    result = qualify(args.output, args.target_dir)
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "full_worker_accepted", "production_activation",
    )}, sort_keys=True))
    raise SystemExit(0 if result["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
