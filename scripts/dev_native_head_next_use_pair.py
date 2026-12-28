#!/usr/bin/env python3
"""Measure the retained parent on the selected head's later task batch.

This successor keeps the original three-arm archive byte-for-byte in its own
subdirectory. A fourth, distinct cold Linux collector evaluates the parent on
the identical declared next-use rows. The result is paired observed quality
with batch resource costs, never independent customer evidence or a reward.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
from pathlib import Path

import dev_native_head_evaluation as native

PLAN = "trnm-native-head-next-use-pair-plan-v1"
REPORT = "trnm-native-head-next-use-pair-readback-v1"
RULE = "transitive-provenance-equal-unique-next-use-observation-then-component"
PARENT_ARM = "parent_next_use"
FINISH = "PAIR_COMPLETION.json"
FAILURE = "PAIR_EXECUTION_FAILURE.json"
PROVENANCE = ("cluster_id", "source_event_sha256", "outcome_receipt_sha256")
FLAGS = dict(native.FALSE_FLAGS, prospective_plan_authenticated=False,
             provenance_authenticated=False, independent_components_verified=False,
             per_component_costs_measured=False, training_costs_measured=False,
             net_usefulness_established=False, atomic_read_snapshot_verified=False)


def _reader_bytes():
    return native.owned.read_bytes(__file__, 2 * 1024 * 1024)


def _ratio(value):
    return dict(numerator=value.numerator, denominator=value.denominator)


def _components(rows):
    """Use declared identities, not measured predictions, to choose units."""
    parents = list(range(len(rows)))

    def find(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    seen = {}
    for index, row in enumerate(rows):
        for field in PROVENANCE:
            key = field, row[field]
            if key in seen:
                parents[find(index)] = find(seen[key])
            else:
                seen[key] = index
    groups = {}
    for index, row in enumerate(rows):
        groups.setdefault(find(index), []).append(row)
    components = []
    for members in groups.values():
        identities = sorted({(field, row[field]) for row in members for field in PROVENANCE})
        observations = {}
        for row in members:
            key = (row["source_event_sha256"], row["outcome_receipt_sha256"], row["feature_digest"])
            observations.setdefault(key, []).append(row)
        units = []
        for key, aliases in observations.items():
            targets = {row["expected_action_id"] for row in aliases}
            native.require(len(targets) == 1, "same next-use observation has conflicting targets")
            units.append(dict(
                observation_sha256=native.digest(dict(schema=PLAN, observation=key)),
                source_event_sha256=key[0], outcome_receipt_sha256=key[1], feature_digest=key[2],
                expected_action_id=next(iter(targets)),
                task_ids=sorted(row["task_id"] for row in aliases)))
        components.append(dict(
            component_sha256=native.digest(dict(schema=PLAN, identities=identities)),
            identities=identities, units=sorted(units, key=lambda item: item["observation_sha256"])))
    return sorted(components, key=lambda item: item["component_sha256"])


def plan(admission_raw, expected_admission_sha256):
    native.hex_pin(expected_admission_sha256, "independent admission")
    native.require(native.sha(admission_raw) == expected_admission_sha256,
                   "independent admission pin differs")
    admission = native.validate_admission(native.owned.decode(admission_raw))
    return dict(schema=PLAN, admission_sha256=expected_admission_sha256,
                reader_source_sha256=native.sha(_reader_bytes()), grouping_rule=RULE,
                counterfactual_head_digest=admission["parent"]["head_digest"],
                components=_components(admission["next_use_rows"]), **FLAGS)


def _validate_plan(admission_raw, admission_pin, plan_raw, plan_pin):
    native.hex_pin(plan_pin, "independent next-use pair plan")
    native.require(native.sha(plan_raw) == plan_pin, "independent next-use pair plan pin differs")
    expected = plan(admission_raw, admission_pin)
    native.require(native.canonical(native.owned.decode(plan_raw)) == native.canonical(expected),
                   "frozen input-only next-use pair plan differs")
    return expected


def _summarize(planned, parent_scores, selected_scores):
    tasks = [task for group in planned["components"] for unit in group["units"]
             for task in unit["task_ids"]]
    expected = set(tasks)
    native.require(len(tasks) == len(expected), "planned next-use task repeated")
    scores = {}
    for arm, rows in (("parent", parent_scores), ("selected", selected_scores)):
        native.require(len(rows) == len(expected), "paired next-use score count differs")
        scores[arm] = {row["task_id"]: row for row in rows}
        native.require(set(scores[arm]) == expected, "paired next-use task roster differs")
    components = []
    for group in planned["components"]:
        units = []
        parent_correct = selected_correct = original_rows = 0
        for unit in group["units"]:
            aliases = unit["task_ids"]
            original_rows += len(aliases)
            native.require(all(type(scores[arm][task]["correct"]) is bool
                               for arm in ("parent", "selected") for task in aliases),
                           "paired next-use outcome type differs")
            pairs = {(scores["parent"][task]["correct"], scores["selected"][task]["correct"])
                     for task in aliases}
            native.require(len(pairs) == 1, "same next-use observation has inconsistent paired outcomes")
            left, right = next(iter(pairs))
            native.require(type(left) is bool and type(right) is bool,
                           "paired next-use outcome type differs")
            parent_correct += int(left)
            selected_correct += int(right)
            originals = []
            for task in aliases:
                left_row, right_row = scores["parent"][task], scores["selected"][task]
                native.require(left_row["expected_action_id"] == right_row["expected_action_id"] ==
                               unit["expected_action_id"], "paired next-use expected action differs")
                originals.append(dict(
                    task_id=task, parent_predicted_action_id=left_row["predicted_action_id"],
                    selected_predicted_action_id=right_row["predicted_action_id"],
                    parent_action_digest=left_row["action_digest"],
                    selected_action_digest=right_row["action_digest"]))
            units.append(dict(unit, parent_correct=left, selected_correct=right, original_scores=originals))
        count = len(units)
        native.require(count > 0, "empty next-use provenance component")
        components.append(dict(
            component_sha256=group["component_sha256"], identities=group["identities"],
            original_rows=original_rows, unique_observations=count, duplicate_rows=original_rows-count,
            parent_correct=parent_correct, selected_correct=selected_correct,
            parent_correct_rate=_ratio(Fraction(parent_correct, count)),
            selected_correct_rate=_ratio(Fraction(selected_correct, count)),
            paired_correct_gain=_ratio(Fraction(selected_correct-parent_correct, count)), units=units))
    native.require(bool(components), "empty next-use component plan")

    def mean(field):
        values = [Fraction(item[field]["numerator"], item[field]["denominator"]) for item in components]
        return _ratio(sum(values, Fraction()) / len(values))

    return dict(
        component_count=len(components), original_rows=len(tasks),
        unique_observations=sum(item["unique_observations"] for item in components),
        duplicate_rows=sum(item["duplicate_rows"] for item in components),
        equal_component_parent_correct_rate=mean("parent_correct_rate"),
        equal_component_selected_correct_rate=mean("selected_correct_rate"),
        equal_component_correct_gain=mean("paired_correct_gain"), components=components)


def _prepare_parent_archive(root, original, admission_raw, build_raw, admission):
    root.mkdir(mode=0o700, exist_ok=False)
    for name in ("native", "sources", "requests", "profiles", "attempts", "measurements", "work"):
        (root / name).mkdir(mode=0o700)
    (root / "work" / PARENT_ARM).mkdir(mode=0o700)
    native.write_raw_new(root / "ADMISSION.json", admission_raw)
    native.write_raw_new(root / "BUILD_MANIFEST.json", build_raw)
    native.write_raw_new(root / "native/head_snapshot_eval",
                         native.owned.read_bytes(original / "native/head_snapshot_eval",
                                                 512 * 1024 * 1024), mode=0o700)
    for name in native.SOURCES:
        native.write_raw_new(root / "sources" / name,
                             native.owned.read_bytes(original / "sources" / name, 2 * 1024 * 1024))
    run = dict(native.owned.read_json(original / "RUN.json"))
    run["output_directory"] = str(root)
    native.validate_run(run, admission_raw, build_raw)
    native.write_new(root / "RUN.json", run)
    return run


def _review_parent_archive(root, admission, admission_raw, build_raw):
    native.require(native.owned.read_bytes(root / "ADMISSION.json", native.MAX_JSON) == admission_raw and
                   native.owned.read_bytes(root / "BUILD_MANIFEST.json", native.MAX_JSON) == build_raw,
                   "parent next-use archive inputs differ")
    run = native.owned.read_json(root / "RUN.json")
    native.validate_run(run, admission_raw, build_raw)
    native.require(run["output_directory"] == str(root), "parent next-use archive location differs")
    for name in native.SOURCES:
        native.require(native.sha(native.owned.read_bytes(root / "sources" / name, 2 * 1024 * 1024)) ==
                       run["source_sha256"][name], "retained parent next-use source differs")
    native.require(native.sha(native.owned.read_bytes(root / "native/head_snapshot_eval",
                                                      512 * 1024 * 1024)) ==
                   admission["native_executable_sha256"], "parent next-use executable differs")
    return native.review_arm(root, admission, run, PARENT_ARM, admission["parent"],
                             admission["next_use_rows"])


def _cold_processes(original, counterfactual):
    locations = [(original, arm) for arm in native.ARMS] + [(counterfactual, PARENT_ARM)]
    identities = [
        native.owned.read_json(root / "measurements" / arm / "collector/result.json")["collector_identity"]
        for root, arm in locations
    ]
    native.require(len({(item["boot_id"], item["pid"], item["start_ticks"]) for item in identities}) == 4,
                   "paired next-use cold collector identity reused")
    native.require(len({item["boot_id"] for item in identities}) == 1,
                   "paired next-use collectors cross boot domains")
    completed = native.owned.read_json(original / "attempts/next_use.json")["observation"]
    started = native.owned.read_json(
        counterfactual / "measurements" / PARENT_ARM / "OPERATOR_INTENT.json")["started_monotonic_ns"]
    native.require(completed["observed_completed_monotonic_ns"] <= started,
                   "parent counterfactual must follow the completed selected next use")
    return [dict(arm=arm, **identity) for (_, arm), identity in zip(locations, identities, strict=True)]


def _review(root, expected_admission_sha256, expected_plan_sha256, *, completed):
    root = Path(root).absolute()
    before = native.inventory(root, excluded=(FINISH,))
    native.require(FAILURE not in before, "failed paired execution cannot qualify as NoUpdate")
    admission_raw = native.owned.read_bytes(root / "ADMISSION.json", native.MAX_JSON)
    plan_raw = native.owned.read_bytes(root / "PAIR_PLAN.json", native.MAX_JSON)
    planned = _validate_plan(admission_raw, expected_admission_sha256, plan_raw, expected_plan_sha256)
    native.require(native.owned.read_bytes(root / "PAIR_READER.py", 2 * 1024 * 1024) == _reader_bytes(),
                   "retained paired next-use reader differs")
    admission = native.validate_admission(native.owned.decode(admission_raw))
    original = root / "original"
    original_run = native.owned.read_json(original / "RUN.json")
    native.require(original_run["output_directory"] == str(original), "original archive location differs")
    original_completion = native.review(original, expected_admission_sha256)
    native.require(native.owned.read_bytes(original / "ADMISSION.json", native.MAX_JSON) == admission_raw,
                   "original next-use admission differs")
    build_raw = native.owned.read_bytes(original / "BUILD_MANIFEST.json", native.MAX_JSON)
    native.validate_build(build_raw, admission)
    counterfactual = root / "parent-next-use"
    parent_output, parent_cost = _review_parent_archive(counterfactual, admission, admission_raw, build_raw)
    parent_scores = native.score_rows(admission["parent"], admission["next_use_rows"], parent_output)
    later = original_completion["next_use"]
    summary = _summarize(planned, parent_scores, later["scores"])
    identities = _cold_processes(original, counterfactual)
    original_cost = dict(cpu_ns=original_completion["total_owned_cpu_ns"],
                         wall_ns=original_completion["total_owned_wall_ns"])
    parent_cost = {key: parent_cost[key] for key in ("cpu_ns", "wall_ns")}
    selected_cost = {key: later[key] for key in ("cpu_ns", "wall_ns")}
    batch_costs = dict(
        scope=native.owned.CPU_SCOPE, unit="nanoseconds", parent_next_use=parent_cost,
        selected_next_use=selected_cost, original_three_arm_total=original_cost,
        paired_next_use_total={key: parent_cost[key] + selected_cost[key] for key in parent_cost},
        four_arm_total={key: parent_cost[key] + original_cost[key] for key in parent_cost},
        selected_minus_parent={key: selected_cost[key] - parent_cost[key] for key in parent_cost},
        component_allocation="NOT_MEASURED", training_storage_network_costs="NOT_MEASURED",
        execution_order="original-parent-original-candidate-selected-next-use-parent-next-use")
    native.require(native.inventory(root, excluded=(FINISH,)) == before,
                   "paired next-use archive changed during readback")
    result = dict(
        schema=REPORT, scope=native.SCOPE, status="COMPLETED_LOCAL_PAIRED_NEXT_USE_READBACK",
        admission_sha256=expected_admission_sha256, pair_plan_sha256=expected_plan_sha256,
        reader_source_sha256=planned["reader_source_sha256"], declared_source_pair=admission["source_pair"],
        original_completion_sha256=before["original/COMPLETION.json"]["sha256"],
        original_decision=original_completion["selection"]["decision"],
        selected_arm=original_completion["selection"]["selected_arm"],
        selected_head_digest=later["head_digest"], parent_head_digest=admission["parent"]["head_digest"],
        evidence_kind="same-operator-four-cold-processes-declared-disjoint-next-use-batch",
        grouping_rule=RULE, summary=summary, batch_costs=batch_costs,
        collector_identities=identities, artifacts=before, **FLAGS)
    if completed:
        native.require(native.canonical(native.owned.read_json(root / FINISH)) == native.canonical(result),
                       "paired next-use completion replay differs")
    return result


def review(root, expected_admission_sha256, expected_plan_sha256):
    return _review(root, expected_admission_sha256, expected_plan_sha256, completed=True)


def execute(admission_path, build_manifest_path, plan_path, output,
            expected_admission_sha256, expected_plan_sha256):
    admission_raw = native.owned.read_bytes(admission_path, native.MAX_JSON)
    plan_raw = native.owned.read_bytes(plan_path, native.MAX_JSON)
    _validate_plan(admission_raw, expected_admission_sha256, plan_raw, expected_plan_sha256)
    admission = native.validate_admission(native.owned.decode(admission_raw))
    build_raw = native.owned.read_bytes(build_manifest_path, native.MAX_JSON)
    native.validate_build(build_raw, admission)
    root = Path(output).absolute()
    native.require(root.parent.resolve() == root.parent, "unredirected paired output parent required")
    root.mkdir(mode=0o700, exist_ok=False)
    native.write_raw_new(root / "ADMISSION.json", admission_raw)
    native.write_raw_new(root / "PAIR_PLAN.json", plan_raw)
    native.write_raw_new(root / "PAIR_READER.py", _reader_bytes())
    try:
        original = root / "original"
        native.execute(admission_path, build_manifest_path, original, expected_admission_sha256)
        counterfactual = root / "parent-next-use"
        run = _prepare_parent_archive(counterfactual, original, admission_raw, build_raw, admission)
        native.measure_arm(counterfactual, admission, run, PARENT_ARM, admission["parent"],
                           admission["next_use_rows"])
        result = _review(root, expected_admission_sha256, expected_plan_sha256, completed=False)
        native.write_new(root / FINISH, result)
        return result
    except BaseException as error:
        native.write_new(root / FAILURE, dict(
            schema=REPORT + "/failure", scope=native.SCOPE, status="FAILED_OR_UNKNOWN_NOT_NOUPDATE",
            error_type=type(error).__name__, error_message=str(error)[:1024], **FLAGS))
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
    run.add_argument("--pair-plan", type=Path, required=True)
    run.add_argument("--output", type=Path, required=True)
    inspect = commands.add_parser("review")
    inspect.add_argument("--job", type=Path, required=True)
    inspect.add_argument("--private-output", type=Path, required=True)
    for command in (prepare, run, inspect):
        command.add_argument("--admission-sha256", required=True)
    for command in (run, inspect):
        command.add_argument("--pair-plan-sha256", required=True)
    args = parser.parse_args(argv)
    if args.command == "plan":
        result = plan(native.owned.read_bytes(args.admission, native.MAX_JSON), args.admission_sha256)
        native.write_new(args.private_output, result)
    elif args.command == "execute":
        result = execute(args.admission, args.build_manifest, args.pair_plan, args.output,
                         args.admission_sha256, args.pair_plan_sha256)
    else:
        result = review(args.job, args.admission_sha256, args.pair_plan_sha256)
        native.write_new(args.private_output, result)
    print(native.canonical(dict(schema=result["schema"], status="WRITTEN")).decode())


if __name__ == "__main__":
    main()
