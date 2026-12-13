"""Qualify a real reversible two-file Worker candidate against its real parent."""
import argparse
import json
from pathlib import Path
import sys
import traceback

from hia.platform.worker_private_consumer_source_v2 import qualify as previous
from . import candidate, contract as c, controls
from .commands import Commands

FLAGS = {"actual_candidate_main_differs": True, "real_candidate_and_reference_git": True,
         "legacy_raw_gate_accepts_projection": False, "legacy_raw_gates_changed": False,
         "default_worker_compiled_and_executed_in_both_domains": False,
         "native_consumer_source_routing_implemented": False, "native_worker_profile_accepted": False,
         "production_dispatch_changed": False, "production_activation": False,
         "runtime_error_poisoning_equivalence": False, "debug_source_locations_equivalent": False,
         "ptrace_invoked": False}


def probe(root, commands, name):
    raw = commands.run(name, [sys.executable, "-B", "-m",
        "hia.platform.worker_private_consumer_source_v2.reference_probe", "--reference-root", root],
        cwd=root).stdout
    return c.original.unique_json(raw)


def qualify(output, targets):
    output, targets = Path(output).resolve(), Path(targets).resolve()
    c.require(not output.exists() and not output.is_relative_to(c.ROOT)
              and not targets.is_relative_to(c.ROOT), "Use fresh evidence outside the producer checkout")
    output.mkdir(parents=True)
    targets.mkdir(parents=True, exist_ok=True)
    producer = c.capture(c.ROOT, "reference")
    c.save(output / "producer-before.json", producer)
    commands = Commands(output / "commands", c.ROOT, producer["sources"])
    result = {"schema": "trnm.worker-private-main-split-qualification.v2", "status": "FAIL",
              "scope": dict(FLAGS), "all_actual_source_domains_unchanged": False}
    reference = actual = None
    try:
        preflight = commands.run("producer-preflight", ["bash", "scripts/project-preflight.sh"], timeout=30)
        c.require(c.original.unique_json(preflight.stdout)["result"] == "PASS" and not preflight.stderr,
                  "Producer preflight failed")
        c.original.historical(c.ROOT)
        reference_root = output / "reference-checkout"
        candidate.clone(commands, c.ROOT, reference_root, producer["context"]["head"])
        reference = c.capture(reference_root, "reference")
        c.save(output / "reference-before.json", reference)
        actual_root, actual, binding = candidate.materialize(output, commands, reference)
        command = [sys.executable, "-B", "-m", "unittest", "-v",
                   "hia.tests.test_worker_private_consumer_source_v2",
                   "hia.tests.test_worker_private_main_split_v2"]
        commands.run("reference-source-contract-tests", command, cwd=reference_root)
        commands.run("candidate-split-contract-tests", [sys.executable, "-B", "-m", "unittest", "-v",
                     "hia.tests.test_worker_private_main_split_v2"], cwd=actual_root)
        before_probe = probe(reference_root, commands, "reference-static-probe-before")
        c.save(output / "reference-probe-before.json", before_probe)
        builder_sources = previous.probe_closure(before_probe, reference)
        native = output / "reference-static-build"
        commands.run("unchanged-reference-static-builder", [sys.executable, "-B", "-m",
                     "hia.platform.worker_private_automatic_submission_v2.static_owner", "--output", native],
                     cwd=reference_root)
        reproduction = previous.require_static_build(native, builder_sources)
        after_probe = probe(reference_root, commands, "reference-static-probe-after")
        c.save(output / "reference-probe-after.json", after_probe)
        c.require(after_probe == before_probe, "Real reference builder input closure changed")
        refusal = commands.run("unchanged-raw-main-gate-refuses-actual-candidate", [sys.executable, "-B", "-c",
            "from hia.platform.worker_private_automatic_submission_v2.build_replay import sources; sources()"],
            cwd=actual_root, succeeds=False)
        c.require(refusal.returncode != 0 and ("Frozen native source changed: " + c.MAIN).encode() in refusal.stderr,
                  "The unchanged raw-main gate did not refuse the actual split source")
        negative = controls.run(output / "controls", reference_root, actual_root)
        phases = {}
        for role, root in (("reference", reference_root), ("candidate", actual_root)):
            where = output / (role + "-worker")
            process = commands.run(role + "-complete-default-worker", [sys.executable, "-B", "-m",
                "hia.platform.worker_private_main_split_v2.worker", "--output", where,
                "--target-dir", targets / role, "--role", role], cwd=root, timeout=1800, succeeds=False)
            phases[role] = c.original.unique_json((where / "result.json").read_bytes())
            result["actual_worker_phases"] = phases
            c.require(phases[role]["source_unchanged"] and phases[role].get("all_rosters_executed")
                      and ((process.returncode == 0) == (phases[role]["status"] == "PASS")),
                      "Real Worker phase did not finish its complete roster and source interval")
        c.require({name: row["roster"] for name, row in phases["reference"]["suites"].items()} ==
                  {name: row["roster"] for name, row in phases["candidate"]["suites"].items()},
                  "Actual candidate/reference complete Worker rosters differ")
        c.require(all(row["status"] == "PASS" for row in phases.values()),
                  "At least one actual Worker phase failed; both complete domain results are retained")
        result.update(status="PASS", actual_candidate=actual["context"], actual_reference=reference["context"],
                      source_contract=c.identity((output / "candidate-source-contract.json").read_bytes()),
                      genuine_candidate_bundle=c.identity((output / "actual-candidate.bundle").read_bytes()),
                      reference_static_reproduction=reproduction, negative_controls=negative,
                      actual_worker_phases=phases, historical_union_count=len(binding["historical_raw_bindings"]["sources"]),
                      historical_gate_count=len(binding["historical_raw_bindings"]["legacy_raw_gates"]),
                      unchanged_raw_gate_refuses_actual_candidate=True)
        result["scope"]["default_worker_compiled_and_executed_in_both_domains"] = True
    except Exception as error:
        result["failure"] = repr(error)
        (output / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        try:
            producer_after = c.capture(c.ROOT, "reference")
            c.save(output / "producer-after.json", producer_after)
            unchanged = producer == producer_after
            for role, before in (("reference", reference), ("candidate", actual)):
                if before is None:
                    unchanged = False
                    continue
                after = c.capture(Path(before["context"]["root"]), role)
                c.save(output / (role + "-after.json"), after)
                unchanged = unchanged and before == after
            result["all_actual_source_domains_unchanged"] = unchanged
            if not unchanged:
                result["status"] = "FAIL"
        except Exception as error:
            result.update(status="FAIL", final_source_failure=repr(error))
        result["commands"] = commands.records
        c.save(output / "result.json", result)
    c.require(result["status"] == "PASS", "Actual source-domain qualification failed")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--target-dir", type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.output, args.target_dir)
    print(json.dumps({key: result[key] for key in ("schema", "status", "actual_candidate", "actual_reference", "scope")},
                     sort_keys=True))


if __name__ == "__main__":
    main()
