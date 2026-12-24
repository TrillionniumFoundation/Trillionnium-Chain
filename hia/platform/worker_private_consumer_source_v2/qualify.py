"""Qualify separate real candidate/reference sources and unchanged archive reproduction."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys
import traceback

from . import contract as c
from . import controls, snapshot

FLAGS = {
    "candidate_source_is_actual_raw": True, "reference_source_is_actual_raw": True,
    "historical_raw_bindings_unchanged": True, "identity_inverse_only": True,
    "worker_runtime_selection": False, "worker_error_abi_equivalence": False,
    "clock_unwind_poisoning_equivalence": False, "original_full_test_suite_executed": False,
    "ptrace_invoked": False, "production_activation": False,
}


def capsule(candidate, reference, history, inverse):
    result = {"schema": c.SCHEMA, "candidate": candidate, "reference": reference,
              "historical": history, "inverse": inverse,
              "original_main_origin": {"commit": c.ORIGINAL_COMMIT, "rust_tree": c.ORIGINAL_RUST_TREE,
                  "path": c.MAIN, "payload": c.MAIN_IDENTITY, "retained_path": c.RETAINED},
              "domain_comparison": c.compare_domains(candidate["sources"], reference["sources"]),
              "scope": FLAGS}
    c.validate_capsule(result, candidate, reference, history, inverse)
    return result


def probe_closure(proof, reference):
    c.require(proof["schema"] == "trnm.worker-private-reference-probe.v2"
              and proof["root"] == reference["context"]["root"] and proof["root_override_used"] is False,
              "Reference probe domain differs")
    sources = c.validate_map(proof["unchanged_static_builder_sources"])
    c.require(len(sources) == 360, "Frozen complete static-builder input roster differs")
    imported = c.validate_map(proof["actual_imported_reference_sources"])
    for name, value in {**sources, **imported}.items():
        c.require(reference["sources"].get(name) == value, "Reference snapshot omitted an actual input: " + name)
    expected_bindings = {kind: {"bytes": c.RAW_BINDINGS[kind + "_binding.rs"][0],
                                "sha256": c.RAW_BINDINGS[kind + "_binding.rs"][1]}
                         for kind in c.COUNTS}
    c.require(proof["raw_historical_typed_bindings_reproduced"] == expected_bindings,
              "Unchanged historical binding reproduction differs")
    return sources


def require_static_build(output, expected_sources):
    output = Path(output)
    manifest = c.unique_json((output / "static-owner.json").read_bytes())
    before = c.unique_json((output / "source-before.json").read_bytes())
    after = c.unique_json((output / "source-after.json").read_bytes())
    c.require(before == after == expected_sources == manifest["sources"],
              "Unchanged builder source interval differs from the actual reference")
    c.require(manifest["schema"] == "trnm.worker-private-automatic-owner-static.v2"
              and manifest["status"] == "PASS" and manifest["archive"] == c.STATIC_ARCHIVE
              and manifest["dynamic_reference"] == c.DYNAMIC_IMAGE
              and manifest["archive_reproducible"] is True and manifest["fallback_used"] is False
              and manifest["production_dispatch_changed"] is False
              and manifest["production_activation"] is False and manifest["whole_worker_native"] is False
              and len(manifest["members"]) == len(manifest["member_order"]) == 16
              and set(manifest["members"]) == set(manifest["member_order"])
              and len(manifest["genuine_hia_objects"]) == 11 and len(manifest["public"]) == 6
              and manifest["runtime_imports"] == ["__errno_location", "calloc", "clock_gettime", "free"],
              "Unchanged complete static-owner reproduction differs")
    c.require(c.identity((output / "owner.a").read_bytes()) == c.STATIC_ARCHIVE
              and (output / "owner.a").read_bytes() == (output / "owner-repeated.a").read_bytes()
              and c.identity((output / "native/owner.so").read_bytes()) == c.DYNAMIC_IMAGE,
              "Actual reproduced static archive differs")
    for name, expected in manifest["members"].items():
        c.require(c.identity((output / "objects" / name).read_bytes()) == expected
                  and (output / "objects" / name).read_bytes() == (output / "recovered" / name).read_bytes(),
                  "Actual reproduced archive member differs: " + name)
    return {"archive": manifest["archive"], "dynamic_reference": manifest["dynamic_reference"],
            "static_manifest": c.identity((output / "static-owner.json").read_bytes()),
            "source_count": len(before), "member_count": len(manifest["members"]),
            "genuine_hia_objects": len(manifest["genuine_hia_objects"]),
            "public": manifest["public"], "runtime_imports": manifest["runtime_imports"],
            "actual_archive_readback": True, "unchanged_builder": True,
            "semantic_qualification_reexecuted": False}


def qualify(output):
    output = Path(output).resolve()
    candidate, reference = c.ROOT, output / "reference-checkout"
    c.require(not output.is_relative_to(candidate), "Keep source evidence outside the candidate checkout")
    output.mkdir(parents=True, exist_ok=False)
    commands = snapshot.Commands(output / "commands")
    result = {"schema": "trnm.worker-private-consumer-source-qualification.v2", "status": "FAIL",
              "scope": FLAGS, "candidate_reference_both_unchanged": False}
    before_candidate = before_reference = None
    try:
        preflight = c.unique_json(commands.run("candidate-preflight", ["bash", "scripts/project-preflight.sh"],
                                              cwd=candidate, timeout=30))
        c.require(preflight["result"] == "PASS" and preflight["packages"] == 28
                  and preflight["mode"] == "--dev" and preflight["remote_policy_mutated"] is False,
                  "Actual candidate preflight differs")
        before_candidate = snapshot.capture(candidate, "candidate")
        c.save(output / "candidate-before.json", before_candidate)
        prefix = "hia/platform/worker_private_consumer_source_v2/"
        c.require({prefix + name for name in c.PACKAGE_FILES} | {c.TEST} <= before_candidate["sources"].keys(),
                  "Candidate did not bind the complete new source contract and tests")
        history_candidate = c.historical(candidate)
        c.save(output / "historical-candidate-before.json", history_candidate)
        retained = c.read_source(candidate, c.RETAINED)
        snapshot.require_origin_payload(candidate, retained)
        before_reference = snapshot.materialize(candidate, reference, commands)
        c.save(output / "reference-before.json", before_reference)
        snapshot.require_origin_payload(reference, retained)
        history_reference = c.historical(reference)
        c.save(output / "historical-reference-before.json", history_reference)
        c.require(history_candidate == history_reference, "Raw historical source domains differ")
        c.save(output / "historical-source-union.json", history_reference["sources"])
        inverse = c.identity_inverse(c.read_source(candidate, c.MAIN), c.read_source(reference, c.MAIN), retained)
        source_capsule = capsule(before_candidate, before_reference, history_reference, inverse)
        c.save(output / "source-capsule.json", source_capsule)
        probe_before = snapshot.probe(reference, candidate, commands, "reference-source-probe-before")
        c.save(output / "reference-probe-before.json", probe_before)
        builder_sources = probe_closure(probe_before, before_reference)
        native = output / "reference-static-build"
        commands.run("unchanged-static-builder", [sys.executable, "-B", "-m",
                     "hia.platform.worker_private_automatic_submission_v2.static_owner", "--output", native],
                     cwd=reference, timeout=240)
        reproduction = require_static_build(native, builder_sources)
        probe_after = snapshot.probe(reference, candidate, commands, "reference-source-probe-after")
        c.save(output / "reference-probe-after.json", probe_after)
        c.require(probe_before == probe_after, "Reference source probe changed across actual native build")
        negative = controls.run(output / "controls", candidate, reference, history_reference,
                                inverse, source_capsule, native / "owner.a")
        c.require(set(negative) == controls.NAMES and all(row["status"] == "REJECTED" for row in negative.values()),
                  "Source/reference/inverse control roster differs")
        history_candidate_after = c.historical(candidate)
        history_reference_after = c.historical(reference)
        c.save(output / "historical-candidate-after.json", history_candidate_after)
        c.save(output / "historical-reference-after.json", history_reference_after)
        c.require(history_candidate_after == history_reference_after == history_reference,
                  "Raw historical sources changed during reference qualification")
        result.update({"status": "PASS", "source_capsule": c.identity((output / "source-capsule.json").read_bytes()),
                       "candidate_commit": before_candidate["context"]["head"],
                       "reference_commit": before_reference["context"]["head"],
                       "original_main_commit": c.ORIGINAL_COMMIT,
                       "candidate_source_count": len(before_candidate["sources"]),
                       "reference_source_count": len(before_reference["sources"]),
                       "historical_source_union_count": c.UNION_COUNT,
                       "reference_reproduction": reproduction, "controls": negative,
                       "reference_git_history": "genuine shared Git objects; original body origin separately verified",
                       "reference_context_is_original_commit": False})
    except Exception as error:
        result["failure"] = repr(error)
        (output / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        try:
            same_candidate = same_reference = False
            if before_candidate is not None:
                after_candidate = snapshot.capture(candidate, "candidate")
                c.save(output / "candidate-after.json", after_candidate)
                same_candidate = after_candidate == before_candidate
            if before_reference is not None:
                after_reference = snapshot.capture(reference, "reference")
                c.save(output / "reference-after.json", after_reference)
                same_reference = after_reference == before_reference
            result["candidate_reference_both_unchanged"] = same_candidate and same_reference
            if not result["candidate_reference_both_unchanged"]:
                result["status"] = "FAIL"
        except Exception as error:
            result["status"], result["final_source_failure"] = "FAIL", repr(error)
            (output / "final-source-failure.txt").write_text(traceback.format_exc())
        result["commands"] = commands.records
        c.save(output / "result.json", result)
    c.require(result["status"] == "PASS" and result["candidate_reference_both_unchanged"],
              "Versioned private consumer source qualification failed")
    return result


def readback(output):
    """Read retained records and actual artifacts; run no compiler or runtime."""
    output = Path(output).resolve(strict=True)
    result = c.unique_json((output / "result.json").read_bytes())
    c.require(result["status"] == "PASS" and result["candidate_reference_both_unchanged"] is True,
              "Source qualification was not complete")
    c.require(result["scope"] == FLAGS, "Retained qualification scope differs")
    candidate = c.unique_json((output / "candidate-before.json").read_bytes())
    reference = c.unique_json((output / "reference-before.json").read_bytes())
    c.require(candidate == c.unique_json((output / "candidate-after.json").read_bytes())
              and reference == c.unique_json((output / "reference-after.json").read_bytes()),
              "Retained candidate/reference interval differs")
    history = c.unique_json((output / "historical-reference-before.json").read_bytes())
    c.require(history == c.historical(output / "controls/copied-historical-inputs"),
              "Retained raw historical inputs differ")
    for name in ("historical-candidate-before.json", "historical-candidate-after.json", "historical-reference-after.json"):
        c.require(history == c.unique_json((output / name).read_bytes()), "Retained historical source interval differs")
    raw_capsule = (output / "source-capsule.json").read_bytes()
    value = c.unique_json(raw_capsule)
    c.require(c.identity(raw_capsule) == result["source_capsule"], "Retained source capsule changed")
    c.validate_capsule(value, candidate, reference, history, value["inverse"])
    before = c.unique_json((output / "reference-probe-before.json").read_bytes())
    c.require(before == c.unique_json((output / "reference-probe-after.json").read_bytes()),
              "Retained unchanged-builder probe differs")
    reproduced = require_static_build(output / "reference-static-build", probe_closure(before, reference))
    c.require(reproduced == result["reference_reproduction"], "Retained actual archive reproduction differs")
    for row in result["commands"]:
        folder = output / "commands" / c.canonical(row["name"])
        saved = c.unique_json((folder / "command.json").read_bytes())
        c.require(saved == {key: value for key, value in row.items() if key != "name"}
                  and saved["exit_code"] == 0 and saved["timed_out"] is False
                  and saved["tool_before"] == saved["tool_after"],
                  "Retained source command differs")
        for stream in ("stdout", "stderr"):
            c.require(c.identity((folder / (stream + ".raw")).read_bytes()) == saved[stream],
                      "Retained source command stream differs")
    controls_result = c.unique_json((output / "controls/controls.json").read_bytes())
    c.require(controls_result == result["controls"] and set(controls_result) == controls.NAMES
              and all(row["status"] == "REJECTED" for row in controls_result.values()),
              "Retained source controls differ")
    for name, row in controls_result.items():
        folder = output / "controls" / name
        c.require(c.unique_json((folder / "result.json").read_bytes()) == row
                  and row["expected_error_fragment"] in row["actual_error"],
                  "Retained individual source refusal differs")
        detail = row["detail"]
        if isinstance(detail, dict) and "copied_path" in detail:
            c.require(c.identity((folder / "before.raw").read_bytes()) == detail["before"]
                      and c.identity((folder / "mutated.raw").read_bytes()) == detail["mutated"],
                      "Retained raw source control bytes differ")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--readback", action="store_true")
    args = parser.parse_args()
    result = readback(args.output) if args.readback else qualify(args.output)
    import json
    print(json.dumps({key: result[key] for key in ("status", "candidate_commit", "reference_commit",
                     "candidate_source_count", "reference_source_count", "historical_source_union_count",
                     "candidate_reference_both_unchanged")}, sort_keys=True))


if __name__ == "__main__":
    main()
