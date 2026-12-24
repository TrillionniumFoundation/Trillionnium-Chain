"""Replay reported per-action evidence through the V2 gate in memory.

Input is for authorized, de-identified research only. Never ingest prompts or
user IDs. Comparing external pins detects drift, not how the evidence arose.
No durable trial, economic credit or installation occurs in this program.
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import useful_learning_gate as gate


SCHEMA = "hepta.cell-panel.v1"
PROFILE = "chain.cell-panel-replay.v1"
ROLES = ("candidate", "parent", "reference")
FIELDS = ("schema", "models", "training", "calibration", "groups", "costs")
PINS = ("models", "groups", "exposure", "panel")
STRATA = (gate.Stratum("gain", 0), gate.Stratum("retain", -50_000))
MAX_BYTES = 32 * 1024 * 1024
MAX_ACTIONS = 4096
BET_DENOMINATORS = tuple(2**i for i in range(8))


def _unique(pairs):
    result = {}
    for key, value in pairs:
        gate.require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def _refuse(_):
    raise ValueError("integer JSON numbers only")


def load_json(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    gate.require(len(raw) <= MAX_BYTES, "input exceeds byte limit")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                      parse_float=_refuse, parse_constant=_refuse)


def sha256_json(obj):
    data = json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _closed(obj, names):
    gate.require(type(obj) is dict and set(obj) == set(names), "unexpected or missing fields")


def _inventory(values):
    gate.require(type(values) is list and len(values) <= gate.MAX_EXPOSURE_ROOTS,
                 "exposure list required")
    for value in values:
        gate.root(value)
    gate.require(len(values) == len(set(values)), "duplicate source in inventory")
    return sorted(values)


def _check_row(row):
    _closed(row, ("source", "stratum", "target", *ROLES))
    gate.root(row["source"])
    gate.require(row["stratum"] in ("gain", "retain"), "unknown stratum")
    target = row["target"]
    gate.require(type(target) is list and 1 <= len(target) <= MAX_ACTIONS, "target count")
    for role in ("target", *ROLES):
        series = row[role]
        gate.require(type(series) is list and len(series) == len(target), "unpaired actions")
        for action in series:
            gate.integer(action, 0, 15, "action must be an integer in 0..15")
    return {k: row[k] for k in ("source", "stratum", "target")}


def _observation(group, row):
    # Outward rounding can reduce a reported advantage by <2 ppm per group.
    target = row["target"]
    n = len(target)
    losses = []
    for role in ROLES:
        errors = sum(a != b for a, b in zip(row[role], target, strict=True))
        losses.append((errors * gate.SCALE + (n - 1 if role == "candidate" else 0)) // n)
    return gate.Observation(group.group_root, losses[0], tuple(losses[1:]))


def mixture_at_floor(differences, floor, alpha):
    """Fixed-horizon diagnostic only. Compare the exact rational e-value to 1/alpha.

    For b=1,2,...,128 (powers of two), the per-source factor is
    1+(D-floor)/(b*(SCALE+floor)). Products share the largest denominator.
    """
    gate.integer(floor, 1 - gate.SCALE, gate.SCALE, "invalid mixture floor")
    gate.require(0 < alpha < 1 and len(differences) > 0, "mixture comparison")
    for difference in differences:
        gate.integer(difference, -gate.SCALE, gate.SCALE, "invalid difference")
    counts = Counter(differences)
    denominator = BET_DENOMINATORS[-1] * (gate.SCALE + floor)
    numerator = 0
    for b in BET_DENOMINATORS:
        factors = [
            pow(denominator + (value - floor) * (BET_DENOMINATORS[-1] // b), count)
            for value, count in counts.items()
        ]
        # Keep multiplication balanced when arbitrary action counts lead to many distinct ratios.
        while len(factors) > 1:
            factors = [a * b for a, b in zip(factors[::2], factors[1::2])] + (
                factors[-1:] if len(factors) % 2 else [])
        numerator += factors[0]
    return numerator * alpha.numerator > (
        len(BET_DENOMINATORS) * pow(denominator, len(differences)) * alpha.denominator)


def _diagnostics(plan, groups, observations):
    checks = []
    for stratum in plan.strata:
        selected = [row for group, row in zip(groups, observations, strict=True)
                    if group.stratum == stratum.name]
        for index, role in enumerate(ROLES[1:]):
            changes = [row.reference_losses_ppm[index] - row.candidate_loss_ppm
                       for row in selected]
            mean, lower, alpha = gate.paired_lower_bound(plan, 1, changes)
            floor = stratum.minimum_gain_ppm
            checks.append(dict(stratum=stratum.name, reference=role, groups=len(changes),
                               mean_gain_ppm=str(mean), lower_gain_ppm=str(lower),
                               minimum_gain_ppm=floor, alpha=str(alpha), passes=lower > floor,
                               diagnostic_mixture_only=mixture_at_floor(changes, floor, alpha)))
    return checks


def replay(panel, pins=None, caps=None):
    _closed(panel, FIELDS)
    gate.require(panel["schema"] == SCHEMA, "input schema")
    models = panel["models"]
    _closed(models, ROLES)
    for value in models.values():
        gate.root(value)
    gate.require(len(set(models.values())) == len(ROLES), "duplicate model identity")
    training, calibration = (_inventory(panel[k]) for k in ("training", "calibration"))
    rows = panel["groups"]
    gate.require(type(rows) is list and 1 <= len(rows) <= gate.MAX_GROUPS_PER_TRIAL,
                 "group count")
    challenge = sorted((_check_row(row) for row in rows), key=lambda g: g["source"])
    roots = dict(models=sha256_json(models), groups=sha256_json(challenge),
                 exposure=sha256_json(dict(training=training, calibration=calibration)),
                 panel=sha256_json(panel))
    if pins is None:
        pins = {}
    gate.require(type(pins) is dict and set(pins) <= set(PINS), "unknown external pin")
    for name, value in pins.items():
        gate.root(value)
        gate.require(value == roots[name], "external pin mismatch: " + name)

    _closed(panel["costs"], gate.COST_FIELDS)
    missing = []
    for name, value in panel["costs"].items():
        if value is None:
            missing.append(name)
        else:
            gate.integer(value, 0, 2**63 - 1, "resource measurement")
    if caps is not None:
        _closed(caps, gate.COST_FIELDS)
    # The all-zero caps on the diagnostic path can only lead to abort.
    plan = gate.Plan(
        owner_study_scope=gate.digest([PROFILE, "offline-replay"]),
        family_root=gate.digest([SCHEMA, "reported-actions-16"]),
        semantics_root=gate.digest([PROFILE, "group-error-outward-ppm", MAX_ACTIONS]),
        parent_root=models["parent"], reference_roots=(models["parent"], models["reference"]),
        strata=STRATA, total_alpha_ppm=50_000, minimum_groups=2, max_trials=1,
        resource_caps=tuple((name, caps[name] if caps is not None else 0)
                            for name in gate.COST_FIELDS),
    )
    proposal = gate.Proposal(models["candidate"], gate.digest([PROFILE, models["candidate"]]),
                             gate.digest([PROFILE, roots["models"], roots["exposure"]]))
    state = gate.initial_state(plan)
    reserved = gate.reserve_trial(plan, state, gate.digest(state), proposal, training, calibration)
    groups = tuple(gate.Group(gate.digest([PROFILE, row["source"]]), row["source"], row["stratum"])
                   for row in rows)
    pending = gate.admit_challenge(plan, reserved, gate.digest(reserved), groups)
    observations = tuple(_observation(g, row) for g, row in zip(groups, rows, strict=True))
    checks = _diagnostics(plan, groups, observations)
    blocked = []
    if missing:
        blocked.append("incomplete_costs")
    if caps is None:
        blocked.append("no_external_caps")
    if set(pins) != set(PINS):
        blocked.append("incomplete_external_pins")
    if blocked:
        _, receipt = gate.abort_trial(plan, pending, gate.digest(pending),
                                      "incomplete_evaluation", roots["panel"])
    else:
        _, receipt = gate.finish_trial(plan, pending, gate.digest(pending),
                                       observations, panel["costs"])
        gate.require([r["passes"] for r in checks] == [r["passes"] for r in receipt["checks"]],
                     "diagnostic disagrees with V2")
    return dict(schema=PROFILE, roots=roots, matched_pins=sorted(pins),
                costs=panel["costs"], missing_costs=sorted(missing), blocked=blocked,
                checks=checks, gate_decision=receipt["decision"], receipt_digest=gate.digest(receipt),
                resource_failures=receipt.get("resource_failures"), replay_only=True,
                execution_authenticated=False, independence_authenticated=False,
                freeze_order_authenticated=False, durable_trial_committed=False,
                adoption_authorized=False, reward_authorized=False,
                consensus_work_admitted=False, production_activation=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel_path", metavar="PANEL")
    parser.add_argument("--caps", help="independently fixed JSON resource ceilings")
    for name in PINS:
        parser.add_argument("--" + name + "-root", dest=name)
    args = parser.parse_args()
    try:
        result = replay(load_json(args.panel_path), {k: vars(args)[k] for k in PINS if vars(args)[k] is not None},
                        load_json(args.caps) if args.caps is not None else None)
    except (ValueError, OSError, RecursionError) as error:
        parser.error(str(error))
    print(json.dumps(result, sort_keys=True, indent=2))
