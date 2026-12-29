#!/usr/bin/env python3
"""Compose strict declared provenance admission with a real fourth parent arm.

The unchanged V2 runner completes its original decision and selected next use
before the retained parent executes on the identical later batch. The fourth
arm measures an observation; it never revises the earlier selection.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

import dev_native_head_evaluation as native
import dev_native_head_next_use_pair as pair
import dev_native_head_provenance_admission_v2 as provenance

PROFILE = "trnm-native-head-provenance-pair-profile-v3"
COMPLETION = "trnm-native-head-provenance-pair-completion-v3"
GUARD = "trnm-native-head-provenance-pair-dispatch-guard-v3"
SCOPE = "local-research-strict-declared-provenance-paired-next-use"
ENTRYPOINT = "dev_native_head_provenance_pair_v3.py"
FINISH = "PROVENANCE_PAIR_COMPLETION.json"
FAILURE = "PROVENANCE_PAIR_EXECUTION_FAILURE.json"
ORDER = "parent-evaluation-candidate-evaluation-selected-next-use-parent-next-use"
FALSE_FLAGS = dict(provenance.FALSE_FLAGS, **pair.FLAGS)
BASELINE_SOURCES = dict(provenance.BASELINE_SOURCES, **{
    "dev_native_head_provenance_admission_v2.py":
        "195865ec8829f43cb3cae9ba1d1dfdaf511ed6ec7084b6e55028daead0a5ac53",
    "dev_native_head_next_use_pair.py":
        "73e52d4ec8ed018b402cc20e10d498011df30034af1fba5f0810bccfa214c7dc",
    "dev_owned_wait4_timeval.py":
        "79996cac255461c3b51ccc07397b8cbf16259f250097a04f07c20e6f01d64998",
    "w1_owned_process_collector_v1.py":
        "781dcb4a9c9807652a278f74464e521fc85546ed4c6c9549ceab54bbe414ddaf",
})


def encoded(value):
    return native.canonical(value) + b"\n"


def _source_bytes():
    base = Path(__file__).resolve().parent
    for module, name in ((native, "dev_native_head_evaluation.py"),
                         (native.owned, "dev_owned_evaluation.py"),
                         (pair, "dev_native_head_next_use_pair.py"),
                         (provenance, "dev_native_head_provenance_admission_v2.py")):
        native.require(Path(module.__file__).resolve() == base / name,
                       "V3 imports must use the pinned adjacent sources")
    sources = {name: native.owned.read_bytes(base / name, 2 * 1024 * 1024)
               for name in (ENTRYPOINT, *BASELINE_SOURCES)}
    for name, pin in BASELINE_SOURCES.items():
        native.require(native.sha(sources[name]) == pin, "V3 exact baseline source differs: " + name)
    return sources


def plan(admission_raw, expected_admission_sha256):
    # V2 rejects aliases and cross-partition provenance before any dispatch.
    strict = provenance.plan(admission_raw, expected_admission_sha256)
    paired = pair.plan(admission_raw, expected_admission_sha256)
    return dict(schema=PROFILE, scope=SCOPE, admission_sha256=expected_admission_sha256,
                provenance_profile=strict, pair_plan=paired, execution_order=ORDER,
                reader_source_sha256={name: native.sha(raw) for name, raw in _source_bytes().items()},
                **FALSE_FLAGS)


def validate_profile(admission_raw, admission_pin, profile_raw, profile_pin):
    native.hex_pin(profile_pin, "independent V3 profile")
    native.require(native.sha(profile_raw) == profile_pin, "V3 profile bytes differ")
    expected = plan(admission_raw, admission_pin)
    native.require(native.canonical(native.owned.decode(profile_raw)) == native.canonical(expected),
                   "V3 frozen input profile differs")
    return expected


def _guard(admission_raw, build_raw, profile_raw, strict_raw, paired_raw):
    return dict(schema=GUARD, scope=SCOPE, status="FROZEN_BEFORE_LOCAL_DISPATCH",
                admission_sha256=native.sha(admission_raw),
                build_manifest_sha256=native.sha(build_raw), profile_sha256=native.sha(profile_raw),
                provenance_profile_sha256=native.sha(strict_raw), pair_plan_sha256=native.sha(paired_raw),
                execution_order=ORDER, **FALSE_FLAGS)


def _review(root, admission_pin, profile_pin, *, completed):
    root = Path(root).absolute()
    before = native.inventory(root, excluded=(FINISH,))
    native.require(FAILURE not in before, "failed V3 execution cannot qualify as NoUpdate")
    admission_raw = native.owned.read_bytes(root / "ADMISSION.json", native.MAX_JSON)
    profile_raw = native.owned.read_bytes(root / "V3_PROFILE.json", native.MAX_JSON)
    profile = validate_profile(admission_raw, admission_pin, profile_raw, profile_pin)
    admission = native.validate_admission(native.owned.decode(admission_raw))
    build_raw = native.owned.read_bytes(root / "BUILD_MANIFEST.json", native.MAX_JSON)
    native.validate_build(build_raw, admission)
    strict_raw, paired_raw = encoded(profile["provenance_profile"]), encoded(profile["pair_plan"])
    native.require(native.owned.read_bytes(root / "V2_PROFILE.json", native.MAX_JSON) == strict_raw and
                   native.owned.read_bytes(root / "PAIR_PLAN.json", native.MAX_JSON) == paired_raw,
                   "V3 nested frozen profile bytes differ")
    native.require(native.canonical(native.owned.read_json(root / "DISPATCH_GUARD.json")) ==
                   native.canonical(_guard(admission_raw, build_raw, profile_raw, strict_raw, paired_raw)),
                   "V3 dispatch guard differs")
    for name, raw in _source_bytes().items():
        native.require(native.owned.read_bytes(root / "guard-sources" / name, 2 * 1024 * 1024) == raw,
                       "V3 retained reader source differs")
    strict_root = root / "provenance-v2"
    original = strict_root / "native-v1"
    original_run = native.owned.read_json(original / "RUN.json")
    native.require(original_run["output_directory"] == str(original),
                   "V3 original archive location differs")
    for name, raw in (("V1_ADMISSION.json", admission_raw), ("BUILD_MANIFEST.json", build_raw),
                      ("V2_PROFILE.json", strict_raw)):
        native.require(native.owned.read_bytes(strict_root / name, native.MAX_JSON) == raw,
                       "V3 inner frozen input bytes differ")
    strict_result = provenance.review(strict_root, admission_pin, native.sha(strict_raw))
    counterfactual = root / "parent-next-use"
    parent_output, parent_cost = pair._review_parent_archive(
        counterfactual, admission, admission_raw, build_raw)
    parent_scores = native.score_rows(admission["parent"], admission["next_use_rows"], parent_output)
    later = strict_result["next_use"]
    summary = pair._summarize(profile["pair_plan"], parent_scores, later["scores"])
    native.require(summary["duplicate_rows"] == 0 and
                   summary["component_count"] == len(admission["next_use_rows"]),
                   "V3 strict component count differs")
    identities = pair._cold_processes(original, counterfactual)
    original_cost = dict(cpu_ns=strict_result["total_owned_cpu_ns"],
                         wall_ns=strict_result["total_owned_wall_ns"])
    parent_cost = {key: parent_cost[key] for key in ("cpu_ns", "wall_ns")}
    selected_cost = {key: later[key] for key in ("cpu_ns", "wall_ns")}
    costs = dict(scope=native.owned.CPU_SCOPE, unit="nanoseconds", parent_next_use=parent_cost,
                 selected_next_use=selected_cost, original_three_arm_total=original_cost,
                 paired_next_use_total={key: parent_cost[key] + selected_cost[key] for key in parent_cost},
                 four_arm_total={key: parent_cost[key] + original_cost[key] for key in parent_cost},
                 selected_minus_parent={key: selected_cost[key] - parent_cost[key] for key in parent_cost},
                 component_allocation="NOT_MEASURED", training_storage_network_costs="NOT_MEASURED",
                 execution_order=ORDER)
    native.require(native.inventory(root, excluded=(FINISH,)) == before,
                   "V3 archive changed during readback")
    result = dict(schema=COMPLETION, scope=SCOPE,
                  status="COMPLETED_LOCAL_STRICT_PROVENANCE_PAIRED_NEXT_USE",
                  admission_sha256=admission_pin, profile_sha256=profile_pin,
                  provenance_completion_sha256=before["provenance-v2/" + provenance.FINISH]["sha256"],
                  original_decision=strict_result["local_decision"], selection=strict_result["selection"],
                  selected_arm=strict_result["selection"]["selected_arm"],
                  selected_head_digest=later["head_digest"],
                  parent_head_digest=admission["parent"]["head_digest"],
                  declared_source_pair=admission["source_pair"],
                  component_plan=profile["provenance_profile"]["component_plan"],
                  summary=summary, batch_costs=costs, collector_identities=identities,
                  evidence_kind="same-operator-four-cold-processes-strict-declared-components",
                  artifacts=before, **FALSE_FLAGS)
    if completed:
        native.require(native.canonical(native.owned.read_json(root / FINISH)) == native.canonical(result),
                       "V3 completion replay differs")
    return result


def review(root, admission_pin, profile_pin):
    return _review(root, admission_pin, profile_pin, completed=True)


def execute(admission_path, build_manifest_path, profile_path, output, admission_pin, profile_pin):
    admission_raw = native.owned.read_bytes(admission_path, native.MAX_JSON)
    profile_raw = native.owned.read_bytes(profile_path, native.MAX_JSON)
    profile = validate_profile(admission_raw, admission_pin, profile_raw, profile_pin)
    admission = native.validate_admission(native.owned.decode(admission_raw))
    build_raw = native.owned.read_bytes(build_manifest_path, native.MAX_JSON)
    native.validate_build(build_raw, admission)
    sources = _source_bytes()
    native.require({name: native.sha(raw) for name, raw in sources.items()} == profile["reader_source_sha256"],
                   "V3 source changed before freezing")
    strict_raw, paired_raw = encoded(profile["provenance_profile"]), encoded(profile["pair_plan"])
    root = Path(output).absolute()
    native.require(".." not in root.parts and root.parent.resolve() == root.parent,
                   "unredirected V3 output parent required")
    root.mkdir(mode=0o700, exist_ok=False)
    try:
        (root / "guard-sources").mkdir(mode=0o700)
        for name, raw in (("ADMISSION.json", admission_raw), ("BUILD_MANIFEST.json", build_raw),
                          ("V3_PROFILE.json", profile_raw), ("V2_PROFILE.json", strict_raw),
                          ("PAIR_PLAN.json", paired_raw)):
            native.write_raw_new(root / name, raw)
        for name, raw in sources.items():
            native.write_raw_new(root / "guard-sources" / name, raw)
        native.write_new(root / "DISPATCH_GUARD.json",
                         _guard(admission_raw, build_raw, profile_raw, strict_raw, paired_raw))
        # Only captured paths reach the unchanged V2 runner.
        provenance.execute(root / "ADMISSION.json", root / "BUILD_MANIFEST.json", root / "V2_PROFILE.json",
                           root / "provenance-v2", admission_pin, native.sha(strict_raw))
        original = root / "provenance-v2/native-v1"
        counterfactual = root / "parent-next-use"
        run = pair._prepare_parent_archive(counterfactual, original, admission_raw, build_raw, admission)
        native.measure_arm(counterfactual, admission, run, pair.PARENT_ARM, admission["parent"],
                           admission["next_use_rows"])
        result = _review(root, admission_pin, profile_pin, completed=False)
        native.write_new(root / FINISH, result)
        return result
    except BaseException as error:
        native.write_new(root / FAILURE, dict(schema=COMPLETION + "/failure", scope=SCOPE,
                         status="FAILED_OR_UNKNOWN_NOT_NOUPDATE", error_type=type(error).__name__,
                         error_message=str(error)[:1024], **FALSE_FLAGS))
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("plan")
    prepare.add_argument("--admission", type=Path, required=True)
    prepare.add_argument("--private-output", type=Path, required=True)
    run = commands.add_parser("execute")
    run.add_argument("--admission", type=Path, required=True)
    run.add_argument("--build-manifest", type=Path, required=True)
    run.add_argument("--profile", type=Path, required=True)
    run.add_argument("--output", type=Path, required=True)
    inspect = commands.add_parser("review")
    inspect.add_argument("--output", type=Path, required=True)
    for command in (prepare, run, inspect):
        command.add_argument("--admission-sha256", required=True)
    for command in (run, inspect):
        command.add_argument("--profile-sha256", required=True)
    args = parser.parse_args(argv)
    if args.command == "plan":
        raw = native.owned.read_bytes(args.admission, native.MAX_JSON)
        result = plan(raw, args.admission_sha256)
        path = args.private_output.absolute()
        native.require(".." not in path.parts and path.parent.resolve() == path.parent,
                       "unredirected private V3 profile parent required")
        native.write_new(path, result)
    elif args.command == "execute":
        result = execute(args.admission, args.build_manifest, args.profile, args.output,
                         args.admission_sha256, args.profile_sha256)
    else:
        result = review(args.output, args.admission_sha256, args.profile_sha256)
    print(native.canonical({key: value for key, value in result.items()
                            if key in {"schema", "status", "original_decision", *FALSE_FLAGS}}).decode())
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, KeyError) as error:
        print(native.canonical(dict(schema=COMPLETION + "/refusal", scope=SCOPE,
                                    status="REFUSED_OR_FAILED_NOT_NOUPDATE", error_type=type(error).__name__,
                                    error_message=str(error)[:1024], **FALSE_FLAGS)).decode(), file=sys.stderr)
        raise SystemExit(1) from error
