"""Offline consistency checks for a frozen PN5 paired design, before observations."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from pn5_paired import R

# With no observations these checks are necessarily pending. Keep every one in
# the output. Unknown failure codes remain blockers under newer repository rules.
PENDING = {
    "NO_CONTINUOUS_OPERATOR_TRIPLE", "PRESSURE_PHASE_INCOMPLETE",
    "V4_ARITHMETIC_SLO_UNMET", "FIXED_TRIPLE_COVERAGE_GAP",
    "MISSING_TIMELY_CELL_FOR_FIXED_TRIPLE", "RECORDED_START_SPAN_BELOW_72H",
    "UNRESOLVED_RECONCILIATION",
}


def inspect(manifest, profile, registration, plan, root, pin, fetch):
    """Compute necessary conditions only. Never synthesize an observation."""
    side = dict(schema=R.C.SIDECAR, profile=profile, monitoring=[], pressure_observations=[])
    base = R.review(manifest, [], side, registration, [], root, fetch)
    R.W.exact_keys(plan, {"schema", "registration_sha256", "pairs"}, "PLAN")
    if (plan["schema"] != "local-pn5-pairs-v1" or R.H(plan) != R.W.digest(pin, "PIN")
            or plan["registration_sha256"] != root):
        raise ValueError("PLAN_BINDING")
    reasons = set(base["failure_codes"]) - PENDING
    # A reconciliation may refer to a predeclared future receipt. It is still
    # required for actual credit. Never waive an absent preregistration object.
    missing = base["unavailable"]
    if set(missing) == {"reconciliation_target"}:
        reasons.discard("OBJECT_MISSING_OR_DIGEST_MISMATCH")
    ops = set(base["fixed_operators"])
    versions = set(base["registered_cell_versions"].values())
    tasks = {t["id"]: t for t in manifest["schedule"]}
    cohorts = {c["id"]: c for c in manifest["cohorts"]}
    interrupted = set(base["repair"]["registered_pairs"])
    declared = base["declared"]["v4"]
    by_group = Counter()
    targets = {(op, ref, kind) for op in ops for ref in versions
               for kind in ("cell_retrieval", "replica_repair")}
    for key, t in tasks.items():
        if key in interrupted:
            by_group[t["operator"], t["cohort"], t["window"]] += 1
        else:
            targets.discard((t["operator"], t["expected"].get("manifest_sha256"),
                             cohorts[t["cohort"]]["kind"]))
    if targets:
        reasons.add("NO_UNINTERRUPTED_VERSION_SLOT")
    groups = []
    for g in declared["cohorts"]:
        policy = cohorts[g["cohort"]]
        count = g["scheduled"]
        failed = by_group[g["operator"], g["cohort"], g["window"]]
        cap = count - failed
        timely = (count * policy["minimum_timely_ppm"] + 999_999) // 1_000_000
        tail = policy["minimum_tail_samples_per_operator_per_window"]
        problems = []
        if not g["minimum_campaign_schedule_span_met"]:
            problems.append("SCHEDULE_SPAN_BELOW_72H")
        if not g["sample_floor_met"]:
            problems.append("GROUP_SAMPLE_FLOOR")
        if cap < timely:
            problems.append("GROUP_TIMELY_CEILING")
        if cap < tail:
            problems.append("GROUP_TAIL_CEILING")
        reasons.update(problems)
        if failed or problems:
            groups.append(dict(operator=g["operator"], cohort=g["cohort"], window=g["window"],
                               scheduled=count, planned_interruptions=failed, best_case_successes=cap,
                               required_timely=timely, required_tail=tail, errors=problems))
    control = R.W.WanJointControlContext(manifest)
    required = {(op, ref) for op in ops for ref in versions}
    used, pairs = set(), []
    other_exclusions = set(control.operators) - ops
    for p in R.C.array(plan["pairs"], "PAIRS", 6):
        R.W.exact_keys(p, {"lost", "read", "repair", "ms", "io", "funding"}, "PAIR")
        lost, read, repair = p["lost"], p["read"], p["repair"]
        a, b = tasks[read], tasks[repair]
        policy = cohorts[a["cohort"]]
        if (policy["kind"] != "cell_retrieval" or cohorts[b["cohort"]]["kind"] != "replica_repair"
                or lost not in ops or {read, repair} & used):
            raise ValueError("PLAN_PAIR")
        used.update((read, repair))
        bound, _, _ = (R.W.v2_integer(p[k], k) for k in ("ms", "io", "funding"))
        x, y = a["expected"], b["expected"]
        due = b["scheduled_unix_ms"] - a["scheduled_unix_ms"]
        survivors = ops - {lost}
        forbidden = set(x["forbidden_source_operators"])
        other_exclusions.intersection_update(forbidden)
        problems = []
        slot = (lost, x["manifest_sha256"])
        if slot not in required or any(x[k] != y[k] for k in R.CELL):
            problems.append("PAIR_VERSION_OR_LOSS_SLOT")
        required.discard(slot)
        if repair in interrupted:
            problems.append("PAIR_REQUIRES_INTERRUPTED_REPAIR")
        if a["operator"] not in survivors or b["operator"] not in ops or lost not in forbidden:
            problems.append("PAIR_OPERATOR_ASSIGNMENT")
        floor = policy["success_criteria"]["minimum_source_operators"]
        if not control.retrieval_allowed(survivors, forbidden, floor):
            problems.append("PAIR_SURVIVORS_CANNOT_SUPPLY")
        if not 0 <= due <= bound:
            problems.append("PAIR_SCHEDULE_OUTSIDE_LIMIT")
        reasons.update(problems)
        pairs.append(dict(read=read, repair=repair, lost=lost, scheduled_gap_ms=due,
                          slack_after_scheduled_repair_ms=bound - due, errors=problems))
    if required or len(pairs) != 6:
        reasons.add("PAIR_COVERAGE_INCOMPLETE")
    return dict(R.C.DISABLED, schema="local-pn5-design-check-v1", arithmetic_only=True,
                local_checks_met=False, design_consistent=not reasons, blockers=sorted(reasons),
                pending_campaign_checks=sorted(PENDING.intersection(base["failure_codes"])),
                registration_sha256=root, pairs_sha256=pin, profile_sha256=R.H(profile),
                fixed_operators=sorted(ops), groups_checked=len(declared["cohorts"]),
                scheduled=len(tasks), observations_read=0, declared_duration_ms=declared["declared_duration_ms"],
                scheduled_timely_upper_bound=len(tasks) - len(interrupted),
                affected_groups=groups, missing_version_slots=sorted(targets),
                paired_slots=pairs, unassigned_pairs=sorted(required),
                common_extra_exclusions=sorted(other_exclusions) if len(pairs) == 6 else [],
                physical_origin_loss_verified=False, unavailable_objects=missing)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    inputs = ("manifest", "profile", "registration", "pairs")
    for field in inputs:
        cli.add_argument(field)
    cli.add_argument("--registration-sha256", required=True)
    cli.add_argument("--pairs-sha256", required=True)
    cli.add_argument("--objects", type=Path, required=True)
    args = cli.parse_args()
    try:
        raw = {k: R.W.bounded(getattr(args, k)) for k in inputs}
        out = inspect(*(R.W.decode(raw[k]) for k in inputs),
                      args.registration_sha256, args.pairs_sha256,
                      lambda key: R.W.bounded(args.objects / key))
        out["raw_input_sha256"] = {k: sha256(v).hexdigest() for k, v in raw.items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError) as exc:
        out = dict(R.C.DISABLED, local_checks_met=False, design_consistent=False, input_error=str(exc))
    print(json.dumps(out, sort_keys=True, indent=2))
    return 0 if out["design_consistent"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
