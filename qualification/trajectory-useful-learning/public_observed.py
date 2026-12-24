"""Audit published task-deletion aggregates only. No per-task reconstruction or admission."""
import argparse
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

import capacity_v3 as history
import public_attribution as prior
import public_inputs_v1 as inventory
import useful_learning_gate as gate


NS = "trajectory-useful-learning/public-observed-deletions-v1"
HEPTA = "835bddb18d66eaad8da9b495942c698816129f13"
PLAN = "30729cc5a18b5ea0ce8111680d40c12f855d832d"
FILES = {
    "attribution/PROTOCOL.md": "69bf7f4f89140d26ea1f77f39a2205f718b06d0eb8cf72bd987bbcb11af34bf3",
    "attribution/results.json": "5be0dc5fc34aeca87882b7da74bc9040d6825e5ed6ed7e699cb7d346a952ac0e",
    "chain_replay.json": "ea58daec779bb3b04d69780a29ebefdf7d59fd8f236d1e1184834065c8248a4d",
}
OLD = "d11f332191d5a3f3183eef43966cd123cac21320ea7632a5bf88ecda49447769"
DOMAINS = ("airline", "retail")
ROLES = ("candidate", "reference")
METRICS = ("joint_margin", "domain_margin", "minimum_arm_change", "task_accuracy", "step_accuracy")
SIGNS = ("positive", "zero", "negative")
EPS = F(1, 2000)  # Half a 0.001 ppm reporting step.
M = gate.SCALE


@dataclass(frozen=True)
class Scope:
    revision: str = HEPTA
    panel: str = prior.HISTORICAL_PANEL
    unit: str = "ppm"
    inventory_root: str = inventory.LOCK
    prior_identities: int = 358
    additional_alpha_ppm: int = 0
    new_independent_groups: int = 0
    new_trial_attempts: int = 0


def _history(scope):
    gate.require(type(scope) is Scope and scope.revision == HEPTA and scope.unit == "ppm",
                 "wrong observed profile or units")
    old = prior._sealed("public_attribution_results.json", OLD)["public_history"]
    gate.require(prior.historical_summary(old["mean_accuracy_ppm"]) == old, "old summary mismatch")
    frozen = history.frozen_prior()
    denied = inventory.load()
    db = prior._sealed("capacity_v3_prior.json", history.PRIOR)
    gate.require(scope.panel == db["panel_digest"] == old["source_panel"]
                 and scope.inventory_root == inventory.LOCK and frozen <= denied
                 and db["training_count"] == old["known_sources"] == 109
                 and db["challenge_count"] == old["task_groups"] == 55
                 and len(frozen) == 109 + 2*55, "historical inventory mismatch")
    gate.integer(scope.prior_identities, len(denied), len(denied), "exposure reset")
    for value in (scope.additional_alpha_ppm, scope.new_independent_groups, scope.new_trial_attempts):
        gate.integer(value, 0, 0, "historical reuse forbidden")
    return old


def _read(base, filename):
    with (base / filename).open("rb") as stream:
        raw = stream.read(65537)
    gate.require(len(raw) <= 65536 and sha256(raw).hexdigest() == FILES[filename],
                 "unrecognized upstream bytes")
    if filename.endswith(".json"):
        return json.loads(raw, parse_float=Decimal)


def _reported(value):
    gate.require(type(value) is Decimal and value.is_finite() and abs(value) <= M
                 and -3 <= value.as_tuple().exponent <= 0, "ppm precision or units")
    return F(value)


def _window(row):
    value = _reported(row["mean_ppm"])
    return value - EPS, value + EPS


def _wire(bounds):
    lo, hi = bounds
    gate.require(lo <= hi, "empty intersection")
    return [str(lo), str(hi)]


def _overlap(left, right):
    gate.require(max(left[0], right[0]) <= min(left[1], right[1]), "inconsistent rounded summaries")


def _hits(mean, n):
    """Every step-weighted count lies on the 1/(2530*n) lattice."""
    lo, hi = _window(mean)
    a = -((-lo * (2530*n)) // M)
    b = hi * (2530*n) // M
    gate.require(a == b, "inconsistent integer hit count")
    return a


def _counts(row, n):
    for name in SIGNS:
        gate.integer(row[name], 0, n, "sign count")
    pos, zero, neg = (row[k] for k in SIGNS)
    gate.require(pos+zero+neg == n, "sign total")
    value = _reported(row["mean_ppm"])
    gate.require((pos or value <= 0) and (neg or value >= 0), "impossible sign")
    return pos, zero, neg


def _aggregate(role):
    groups = [role[k] for k in (*DOMAINS, "overall")]
    totals = []
    for group, n in zip(groups, (33, 76, 109), strict=True):
        gate.integer(group["tasks"], n, n, "task count")
        for field in METRICS:
            _counts(group[field], n)
        hits = _hits(group["step_accuracy"], n)
        gate.integer(group["changed_actions"], abs(hits), n * 2530, "action changes")
        totals.append(hits)
    first, second, full = groups
    gate.require(sum(totals[:2]) == totals[2], "hit total")
    for metric in METRICS:
        for key in SIGNS:
            gate.require(first[metric][key]+second[metric][key] == full[metric][key], "sign subtotals")
        weighted = tuple(sum(block["tasks"]*_window(block[metric])[i] for block in (first, second))/109
                         for i in range(2))
        _overlap(weighted, _window(full[metric]))
    for key in ("masked", "bottleneck_changed", "pass_lost", "pass_gained", "changed_actions",
                "abstentions", "different_accuracy_signs", "opposite_accuracy_signs"):
        gate.require(first[key]+second[key] == full[key], "counter subtotals")
    return totals


def _bound(block, *, local, baseline, untouched, variable, threshold, eval_tasks, affected_airline):
    """Conservative outer bounds for each unnamed joint-margin change, conditional on the report."""
    n = block["tasks"]
    gate.integer(block["bottleneck_changed"], 0, 0, "limiting domain changed")
    gate.require(min(variable, untouched) == baseline and variable != untouched
                 and (variable < untouched) == affected_airline, "wrong initial limiting domain")
    joint = block["joint_margin"]
    count = _counts(local, n)
    gate.require(count == _counts(block["task_accuracy"], n), "task weighting signs")
    gate.require(_counts(block["minimum_arm_change"], n) == (0, n-count[2], count[2]),
                 "wrong negative part")
    gate.require(_counts(joint, n) == (count if affected_airline else (0,n,0))
                 and block["masked"] == (0 if affected_airline else n-count[1]), "masking mismatch")
    _overlap(_window(block["task_accuracy"]), tuple(x * F(eval_tasks,55) for x in _window(local)))
    _overlap(_window(joint), _window(local) if affected_airline else (0,0))
    # With one domain untouched, vary the other domain's accuracy over [0,M].
    single = baseline-min(M-threshold, untouched), baseline-min(-threshold, untouched)
    if not affected_airline:
        gate.require(block["pass_lost"] == block["pass_gained"] == 0, "spurious crossing")
        anon = F(0), F(0)
    else:
        lost, gained = block["pass_lost"], block["pass_gained"]
        gate.integer(lost, 0, count[0] if baseline > 0 else 0, "pass loss")
        gate.integer(gained, 0, count[2] if baseline <= 0 else 0, "pass gain")
        negative = n * _window(block["minimum_arm_change"])[0]
        positive = n * _window(local)[1] - negative
        gate.require(negative <= min(0, gained * baseline) and positive >= max(0, lost * baseline),
                     "insufficient signed mass")
        # Any one task can account for at most the sign-specific mass minus
        # the threshold crossings that must be carried by other tasks.
        lo = negative - max(0, gained-1)*min(baseline,0) if count[2] else F(0)
        hi = positive - max(0, lost-1)*max(baseline,0) if count[0] else F(0)
        anon = max(single[0], lo), min(single[1], hi)
    gate.require(single[0] <= anon[0] <= anon[1] <= single[1], "bounds outside one-domain case")
    _overlap(anon, _window(joint))
    return dict(single_domain_prior_ppm=_wire(single), anonymous_outer_ppm=_wire(anon),
                reported_joint_mean_ppm=str(_reported(joint["mean_ppm"])),
                joint_positive_zero_negative=list(_counts(joint, n)), masked=block["masked"])


def _model(model, label, old):
    means = old["mean_accuracy_ppm"]
    thresholds, domains = [], []
    for s in prior.panel_io.STRATA:
        row = means[s.name]
        q = max(F(row["parent"]), F(row["reference"])) + s.minimum_gain_ppm
        thresholds.append(q)
        domains.append(F(row[label])-q)
    baseline = min(domains)
    for observed, actual in zip([model["full_margin_ppm"], *model["domain_margins_ppm"]],
                                [baseline, *domains], strict=True):
        gate.require(_reported(observed) == F(round(actual*1000),1000), "wrong baseline or unit")
    bound = baseline - M + max(thresholds), baseline + max(thresholds)
    if label == "candidate":
        gate.require(F(old["joint_margin_ppm"]) == baseline
                     and _wire(bound) == old["conditional_removal_ppm"], "prior did not reproduce")
    hit_totals = _aggregate(model)
    out = {}
    for i, d in enumerate(DOMAINS):
        block = model[d]
        item = _bound(block, local=block["domain_margin"], baseline=baseline, untouched=domains[1-i],
                      variable=domains[i], threshold=thresholds[i], eval_tasks=(17,38)[i],
                      affected_airline=(i == 0))
        lo, hi = map(F, item["single_domain_prior_ppm"])
        gate.require(bound[0] <= lo <= hi <= bound[1], "outside model envelope")
        out[d] = dict(**item, total_hit_difference=hit_totals[i])
    full = model["overall"]["joint_margin"]
    gate.require(bound[0] <= _window(full)[0] <= _window(full)[1] <= bound[1], "outside prior")
    return dict(full_margin_ppm=str(baseline), legacy_candidate_baseline_applicable=label == "candidate",
                arbitrary_removal_ppm=_wire(bound), reported_joint_mean_band_ppm=_wire(_window(full)),
                joint_positive_zero_negative=list(_counts(full,109)), total_hit_difference=hit_totals[2],
                by_training_domain=out)


def review(base, scope):
    """Consume exactly the staged public aggregates. Nothing writes to an owner."""
    old = _history(scope)
    _read(base, "attribution/PROTOCOL.md")
    recorded = _read(base, "attribution/results.json")
    receipt = _read(base, "chain_replay.json")
    gate.require(receipt["roots"] == prior.PINS and receipt["gate_decision"] == "Aborted"
                 and receipt["durable_trial_committed"] is False
                 and all(v is None for v in receipt["costs"].values())
                 and set(receipt["costs"]) == set(gate.COST_FIELDS)
                 and len(receipt["checks"]) == 4
                 and all(F(c["alpha"]) == F(1,160) and c["passes"] is False for c in receipt["checks"]),
                 "historical accounting mismatch")
    gate.require(recorded["schema"] == "hepta-public-task-deletion-v1"
                 and recorded["protocol"] == FILES["attribution/PROTOCOL.md"]
                 and recorded["panel"] == scope.panel and set(recorded["models"]) == set(ROLES)
                 and recorded["historical_decision"] == "Aborted" and recorded["replay_only"] is True
                 and recorded["net_margin"] is None and recorded["individual_beneficiary"] is None
                 and all(recorded[k] is False for k in ("adoption_authorized", "reward_authorized",
                     "credit_authorized", "consensus_work_admitted", "production_activation", "costs_measured")),
                 "historical scope mismatch")
    for field, value in [("new_independent_groups",0), ("exposed_training_tasks",109),
                         ("exposed_panel_tasks",55), ("exposed_panel_actions",2530)]:
        gate.integer(recorded[field], value, value, "changed exposure count")
    for d,n,steps in zip(DOMAINS, (33,76), (649,1881), strict=True):
        work = recorded["work"][d]
        gate.require(work["matching_retrained_tasks"] == n
                     and work["matching_retrained_heads"] == work["retrained_stat_calls"] == 3*n
                     and work["removed_replay_rows"] == work["retrained_replay_rows"] == 3*n*steps
                     and work["retrained_stat_rows"] == 2*(n-1)*work["removed_rows"]
                     and work["shard_stat_rows"] == work["removed_rows"], "work count mismatch")
    result = prior._scope()
    result.update(schema=NS, upstream=HEPTA, protocol_revision=PLAN, files=dict(FILES), prior_result=OLD,
                  unit=scope.unit, panel=scope.panel, known_excluded=scope.prior_identities,
                  new_groups_observed=0, additional_alpha_ppm=0, new_trial_attempts=0,
                  historical_decision="Aborted", per_task_verified=False, aggregate_only=True,
                  verified_users=None, individual_values=None, net_value=None, shapley=None,
                  models={label:_model(recorded["models"][label], label, old) for label in ROLES})
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cell_utility", type=Path)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--unit", default="ppm")
    args = parser.parse_args()
    try:
        result = review(args.cell_utility, Scope(revision=args.revision, unit=args.unit))
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(result, sort_keys=True, indent=2))
