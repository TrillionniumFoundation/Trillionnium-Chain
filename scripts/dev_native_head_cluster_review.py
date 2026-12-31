"""Group declared shared provenance before summarizing native head comparisons.

The separate plan depends on frozen input identities, never observed scores.
This reader neither changes V1 Selection nor authenticates users or useful work.
"""
import argparse
from fractions import Fraction
from pathlib import Path

import dev_native_head_evaluation as native


PLAN = "trnm-native-head-provenance-cluster-plan-v1"
REPORT = "trnm-native-head-provenance-cluster-review-v1"
RULE = "transitive-cluster-event-outcome-links-equal-unique-observation-then-component"
FLAGS = dict(native.FALSE_FLAGS, prospective_plan_authenticated=False,
             provenance_authenticated=False, independent_components_verified=False,
             risk_budget_consumed=False, net_usefulness_established=False,
             atomic_read_snapshot_verified=False)


def _components(admission):
    return input_components(admission["evaluation_rows"])


def input_components(rows, *, check_targets=True):
    """Shared input grouping; a label-free caller must validate row shapes first."""
    parents = list(range(len(rows)))

    def find(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    seen = {}
    for index, row in enumerate(rows):
        for field in ("cluster_id", "source_event_sha256", "outcome_receipt_sha256"):
            key = field, row[field]
            if key in seen:
                parents[find(index)] = find(seen[key])
            else:
                seen[key] = index
    groups = {}
    for index, row in enumerate(rows):
        groups.setdefault(find(index), []).append(row)
    result = []
    for members in groups.values():
        partitions = {row["partition"] for row in members}
        native.require(len(partitions) == 1, "provenance component crosses future/retention")
        identities = sorted({(field, row[field]) for row in members for field in
                             ("cluster_id", "source_event_sha256", "outcome_receipt_sha256")})
        observations = {}
        for row in members:
            key = row["source_event_sha256"], row["outcome_receipt_sha256"], row["feature_digest"]
            observations.setdefault(key, []).append(row)
        units = []
        for key, aliases in observations.items():
            if check_targets:
                native.require(len({row["expected_action_id"] for row in aliases}) == 1,
                               "same provenance observation has conflicting targets")
            units.append(dict(observation_sha256=native.digest(dict(schema=PLAN, observation=key)),
                              task_ids=sorted(row["task_id"] for row in aliases)))
        result.append(dict(
            component_sha256=native.digest(dict(schema=PLAN, identities=identities)),
            partition=next(iter(partitions)), identities=identities,
            units=sorted(units, key=lambda unit: unit["observation_sha256"])))
    return sorted(result, key=lambda component: component["component_sha256"])


def plan(admission_raw, expected_admission_sha256):
    native.hex_pin(expected_admission_sha256, "independent admission")
    native.require(native.sha(admission_raw) == expected_admission_sha256,
                   "independent admission pin differs")
    admission = native.validate_admission(native.owned.decode(admission_raw))
    return dict(schema=PLAN, admission_sha256=expected_admission_sha256,
                reader_source_sha256=native.sha(native.owned.read_bytes(__file__)),
                grouping_rule=RULE, components=_components(admission), **FLAGS)


def _ratio(value):
    return dict(numerator=value.numerator, denominator=value.denominator)


def _summarize(planned, selection):
    scores = {arm: {row["task_id"]: row for row in selection[arm + "_scores"]}
              for arm in ("parent", "candidate")}
    components, by_partition = [], {"future": [], "retention": []}
    for component in planned["components"]:
        changes = []
        total_rows = 0
        for unit in component["units"]:
            aliases = unit["task_ids"]
            total_rows += len(aliases)
            pairs = {(scores["parent"][task]["correct"], scores["candidate"][task]["correct"])
                     for task in aliases}
            native.require(len(pairs) == 1, "same observation has inconsistent paired outcomes")
            parent, candidate = next(iter(pairs))
            native.require(type(parent) is bool and type(candidate) is bool, "paired outcome type differs")
            changes.append(int(candidate) - int(parent))
        gain = Fraction(sum(changes), len(changes))
        by_partition[component["partition"]].append(gain)
        components.append(dict(component_sha256=component["component_sha256"],
                               partition=component["partition"], original_rows=total_rows,
                               unique_observations=len(changes), duplicate_rows=total_rows-len(changes),
                               paired_correct_gain=_ratio(gain)))
    return dict(components=components, partitions={
        name: dict(component_count=len(values),
                   equal_component_correct_gain=_ratio(sum(values, Fraction()) / len(values)))
        for name, values in by_partition.items()})


def review(job, expected_admission_sha256, plan_raw, expected_plan_sha256):
    """Replay the original real archive, then add a non-authorizing summary."""
    native.hex_pin(expected_plan_sha256, "independent cluster plan")
    native.require(native.sha(plan_raw) == expected_plan_sha256, "independent cluster plan pin differs")
    job = Path(job).absolute()
    before = native.inventory(job, excluded=())
    completion = native.review(job, expected_admission_sha256)
    admission_raw = native.owned.read_bytes(job / "ADMISSION.json", native.MAX_JSON)
    planned = plan(admission_raw, expected_admission_sha256)
    native.require(native.canonical(native.owned.decode(plan_raw)) == native.canonical(planned),
                   "frozen input-only cluster plan differs")
    summary = _summarize(planned, completion["selection"])
    native.require(native.inventory(job, excluded=()) == before, "native archive changed during cluster readback")
    return dict(schema=REPORT, status="CONSISTENT_NATIVE_PROVENANCE_COMPONENT_SUMMARY",
                admission_sha256=expected_admission_sha256, cluster_plan_sha256=expected_plan_sha256,
                reader_source_sha256=planned["reader_source_sha256"],
                native_completion_sha256=before["COMPLETION.json"]["sha256"],
                native_selection=completion["selection"]["decision"], grouping_rule=RULE,
                summary=summary, cost_scope="original-owned-cold-process-only-no-per-component-allocation",
                total_owned_cpu_ns=completion["total_owned_cpu_ns"], **FLAGS)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    prepare = subparsers.add_parser("plan")
    prepare.add_argument("--admission", type=Path, required=True)
    inspect = subparsers.add_parser("review")
    inspect.add_argument("--job", type=Path, required=True)
    inspect.add_argument("--cluster-plan", type=Path, required=True)
    inspect.add_argument("--cluster-plan-sha256", required=True)
    for command in (prepare, inspect):
        command.add_argument("--admission-sha256", required=True)
        command.add_argument("--private-output", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "plan":
        result = plan(native.owned.read_bytes(args.admission, native.MAX_JSON), args.admission_sha256)
    else:
        result = review(args.job, args.admission_sha256,
                        native.owned.read_bytes(args.cluster_plan, native.MAX_JSON), args.cluster_plan_sha256)
    native.write_new(args.private_output, result)
    print(native.canonical(dict(schema=result["schema"], status="WRITTEN")).decode())


if __name__ == "__main__":
    main()
