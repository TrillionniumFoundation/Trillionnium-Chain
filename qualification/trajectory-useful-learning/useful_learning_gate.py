"""Offline paired-episode evidence, with no execution, reward or consensus right.

The existing owner must pin and durably compare-and-swap each returned state before
disclosing a challenge or starting another trial. Independence, genuine model
execution, authorization and controller identity are external assumptions.
"""

from copy import deepcopy
from dataclasses import asdict, dataclass, is_dataclass
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, localcontext
from fractions import Fraction
import hashlib
import json


SCALE = 1_000_000
MAX_EXPOSURE_ROOTS = 131_072
MAX_GROUPS_PER_TRIAL = 65_536
SCHEMA = "trajectory-useful-learning-research-v2"
COST_FIELDS = (
    "training_cpu_ns", "evaluation_cpu_ns", "serving_p95_ns",
    "transferred_bytes", "resident_bytes", "retained_byte_seconds",
)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def integer(value, lower, upper, reason):
    require(type(value) is int and lower <= value <= upper, reason)


def root(value):
    require(
        type(value) is str and len(value) == 64
        and all(c in "0123456789abcdef" for c in value) and value != "0" * 64,
        "invalid commitment",
    )


def digest(value):
    if is_dataclass(value):
        value = asdict(value)
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256((SCHEMA + "\0" + raw).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Stratum:
    name: str
    # Negative floors encode a preregistered retention/noninferiority margin.
    minimum_gain_ppm: int


@dataclass(frozen=True)
class Plan:
    owner_study_scope: str
    family_root: str
    semantics_root: str
    parent_root: str
    reference_roots: tuple
    strata: tuple
    total_alpha_ppm: int
    minimum_groups: int
    max_trials: int
    resource_caps: tuple

    def validate(self):
        for value in (self.owner_study_scope, self.family_root, self.semantics_root, self.parent_root):
            root(value)
        require(type(self.reference_roots) is tuple, "reference tuple required")
        require(1 <= len(self.reference_roots) <= 8, "reference count")
        require(len(set(self.reference_roots)) == len(self.reference_roots), "duplicate reference")
        require(self.parent_root in self.reference_roots, "actual parent reference required")
        for value in self.reference_roots:
            root(value)
        require(type(self.strata) is tuple and 1 <= len(self.strata) <= 8, "stratum count")
        names = []
        for stratum in self.strata:
            require(type(stratum) is Stratum, "stratum type")
            require(
                type(stratum.name) is str and 1 <= len(stratum.name) <= 64
                and all(c.isascii() and (c.isalnum() or c in "_-") for c in stratum.name),
                "stratum name",
            )
            integer(stratum.minimum_gain_ppm, -SCALE, SCALE, "gain floor")
            names.append(stratum.name)
        require(len(set(names)) == len(names), "duplicate stratum")
        require(any(s.minimum_gain_ppm >= 0 for s in self.strata), "positive-gain objective required")
        integer(self.total_alpha_ppm, 1, 100_000, "total alpha")
        integer(self.minimum_groups, 2, MAX_GROUPS_PER_TRIAL, "minimum groups")
        integer(self.max_trials, 1, 10_000, "trial limit")
        require(type(self.resource_caps) is tuple, "resource cap tuple required")
        require(tuple(k for k, _ in self.resource_caps) == COST_FIELDS, "complete ordered cost caps required")
        for _, cap in self.resource_caps:
            integer(cap, 0, 2**63 - 1, "resource cap")


@dataclass(frozen=True)
class Proposal:
    candidate_root: str
    # Pinned by the artifact owner: existing exact BA normal form for supported
    # integer families, a byte identity only for arbitrary model families.
    update_digest: str
    root_work_id: str


@dataclass(frozen=True)
class Group:
    group_root: str
    exposure_root: str
    stratum: str


@dataclass(frozen=True)
class Observation:
    group_root: str
    candidate_loss_ppm: int
    # One group aggregate per model, in exact reference_roots order.
    reference_losses_ppm: tuple


def initial_state(plan, previously_exposed=()):
    plan.validate()
    for value in previously_exposed:
        root(value)
    require(len(set(previously_exposed)) == len(previously_exposed), "duplicate prior exposure")
    require(len(previously_exposed) <= MAX_EXPOSURE_ROOTS, "exposure capacity")
    return {
        "schema": SCHEMA, "plan_digest": digest(plan), "next_trial": 1,
        "candidate_roots": [], "update_keys": [],
        "exposure_roots": sorted(previously_exposed),
        "pending": None, "terminal_digests": [],
    }


def checked_state(plan, state, expected_head):
    plan.validate()
    root(expected_head)
    require(digest(state) == expected_head, "stale or substituted owner head")
    require(set(state) == set(initial_state(plan)), "state fields")
    require(state["schema"] == SCHEMA and state["plan_digest"] == digest(plan), "state context")
    integer(state["next_trial"], 1, plan.max_trials + 1, "trial sequence")
    spent = state["next_trial"] - 1
    for name in ("candidate_roots", "update_keys", "exposure_roots", "terminal_digests"):
        values = state[name]
        require(type(values) is list and len(set(values)) == len(values), "state list")
        for value in values:
            root(value)
    require(len(state["candidate_roots"]) == spent == len(state["update_keys"]), "spent trial identity")
    require(len(state["exposure_roots"]) <= MAX_EXPOSURE_ROOTS, "exposure capacity")
    require(len(state["terminal_digests"]) + int(state["pending"] is not None) == spent, "terminal sequence")
    if state["pending"] is not None:
        require(state["pending"]["trial"] == spent, "pending sequence")
        exposed = set(state["exposure_roots"])
        for name in ("training_roots", "calibration_roots"):
            values = state["pending"][name]
            require(type(values) is list, "pending source list")
            for value in values:
                root(value)
            require(set(values) <= exposed, "pending known-source exposure missing")


def reserve_trial(plan, state, expected_head, proposal, training_roots=(), calibration_roots=()):
    """Freeze the complete candidate before requesting the owner's challenge."""
    checked_state(plan, state, expected_head)
    require(state["pending"] is None, "pending trial must finish or abort")
    require(state["next_trial"] <= plan.max_trials, "trial budget exhausted")
    require(type(proposal) is Proposal, "proposal type")
    for value in asdict(proposal).values():
        root(value)
    require(proposal.candidate_root != plan.parent_root, "unchanged candidate")
    key = digest([plan.family_root, plan.parent_root, proposal.update_digest])
    require(proposal.candidate_root not in state["candidate_roots"], "candidate already exposed")
    require(key not in state["update_keys"], "duplicate contribution regardless of root-work alias")
    training = set(training_roots)
    calibration = set(calibration_roots)
    for value in training | calibration:
        root(value)
    require(not training & calibration, "training/calibration overlap")
    # Known source material stays exposed after this reservation is aborted or
    # completed. Candidate adaptation may depend on any earlier training or
    # calibration label, not just the current pending candidate's inputs.
    exposed = set(state["exposure_roots"]) | training | calibration
    require(len(exposed) <= MAX_EXPOSURE_ROOTS, "exposure capacity")
    result = deepcopy(state)
    result["exposure_roots"] = sorted(exposed)
    result["next_trial"] += 1
    result["candidate_roots"].append(proposal.candidate_root)
    result["update_keys"].append(key)
    result["pending"] = {
        "trial": state["next_trial"], "proposal": asdict(proposal), "update_key": key,
        "groups": None, "training_roots": sorted(training),
        "calibration_roots": sorted(calibration),
    }
    return result


def admit_challenge(plan, state, expected_head, groups):
    """Register exposure after candidate freeze; persist before disclosing data."""
    checked_state(plan, state, expected_head)
    pending = state["pending"]
    require(pending is not None, "no pending trial")
    require(pending["groups"] is None, "challenge already frozen")
    training = set(pending["training_roots"])
    calibration = set(pending["calibration_roots"])
    require(1 <= len(groups) <= MAX_GROUPS_PER_TRIAL, "group count")
    counts = {s.name: 0 for s in plan.strata}
    exposed = set(state["exposure_roots"])
    # Neither prior nor declared sources change while walking this challenge.
    unavailable = exposed | training | calibration
    fresh = set()
    for group in groups:
        require(type(group) is Group and group.stratum in counts, "group stratum")
        root(group.group_root)
        root(group.exposure_root)
        roots = {group.group_root, group.exposure_root}
        require(not roots & fresh, "duplicate episode or source exposure")
        require(not roots & unavailable, "nonfresh evaluation group")
        fresh.update(roots)
        counts[group.stratum] += 1
    require(all(n >= plan.minimum_groups for n in counts.values()), "insufficient independent groups")
    require(len(exposed | fresh) <= MAX_EXPOSURE_ROOTS, "exposure capacity")
    result = deepcopy(state)
    result["exposure_roots"] = sorted(exposed | fresh)
    result["pending"]["groups"] = [asdict(g) for g in sorted(groups, key=lambda g: g.group_root)]
    return result


def paired_lower_bound(plan, trial, differences_ppm):
    """Conservatively rounded one-sided Hoeffding lower bound, in loss ppm."""
    plan.validate()
    n = len(differences_ppm)
    integer(trial, 1, plan.max_trials, "trial sequence")
    require(n >= plan.minimum_groups, "insufficient independent groups")
    for difference in differences_ppm:
        integer(difference, -SCALE, SCALE, "bounded paired difference")
    comparisons = len(plan.strata) * len(plan.reference_roots)
    alpha = Fraction(plan.total_alpha_ppm, SCALE * trial * (trial + 1) * comparisons)
    with localcontext() as context:
        context.prec = 64
        context.rounding = ROUND_CEILING
        inverse = Decimal(alpha.denominator) / Decimal(alpha.numerator)
        logarithm = inverse.ln().next_plus()
        radius = (Decimal(2) * logarithm / Decimal(n)).sqrt().next_plus() * Decimal(SCALE)
        context.rounding = ROUND_FLOOR
        mean = Decimal(sum(differences_ppm)) / Decimal(n)
        lower = mean - radius
        return mean, lower, alpha


def finish_trial(plan, state, expected_head, observations, costs):
    """Check complete reported observations; actual owner admission stays external."""
    checked_state(plan, state, expected_head)
    pending = state["pending"]
    require(pending is not None, "no pending trial")
    require(pending["groups"] is not None, "challenge has not been admitted")
    require(set(costs) == set(COST_FIELDS), "complete measured costs required")
    for value in costs.values():
        integer(value, 0, 2**63 - 1, "measured resource must be a nonnegative integer")
    expected = {g["group_root"]: g for g in pending["groups"]}
    require(len(observations) == len(expected), "complete observation count")
    rows = {}
    for observation in observations:
        require(type(observation) is Observation, "observation type")
        require(observation.group_root in expected and observation.group_root not in rows, "observation identity")
        integer(observation.candidate_loss_ppm, 0, SCALE, "candidate loss")
        require(type(observation.reference_losses_ppm) is tuple, "reference loss tuple")
        require(len(observation.reference_losses_ppm) == len(plan.reference_roots), "reference coverage")
        for value in observation.reference_losses_ppm:
            integer(value, 0, SCALE, "reference loss")
        rows[observation.group_root] = observation
    checks = []
    for stratum in plan.strata:
        selected = [rows[key] for key, group in expected.items() if group["stratum"] == stratum.name]
        for index, reference in enumerate(plan.reference_roots):
            differences = [row.reference_losses_ppm[index] - row.candidate_loss_ppm for row in selected]
            mean, lower, alpha = paired_lower_bound(plan, pending["trial"], differences)
            checks.append({
                "stratum": stratum.name, "reference_root": reference,
                "independent_groups_claimed": len(selected), "mean_gain_ppm": str(mean),
                "lower_gain_ppm": str(lower), "alpha": str(alpha),
                "minimum_gain_ppm": stratum.minimum_gain_ppm,
                "passes": lower > stratum.minimum_gain_ppm,
            })
    resource_failures = [name for name, cap in plan.resource_caps if costs[name] > cap]
    passes = all(check["passes"] for check in checks) and not resource_failures
    receipt = {
        "schema": SCHEMA + "/outcome", "plan_digest": digest(plan),
        "reservation_digest": digest(pending), "trial": pending["trial"],
        "proposal": pending["proposal"], "checks": checks, "costs": dict(costs),
        "resource_failures": resource_failures,
        "observations_digest": digest([asdict(rows[key]) for key in sorted(rows)]),
        "decision": "EligibleForOwnerReview" if passes else "NoUpdate",
        "installed_parent_root": plan.parent_root,
        "scope": "reported-independent-group-statistics-only",
        "execution_authenticated": False, "independence_authenticated": False,
        "reward_authorized": False, "consensus_work_admitted": False,
        "production_activation": False,
    }
    result = deepcopy(state)
    result["pending"] = None
    result["terminal_digests"].append(digest(receipt))
    return result, receipt


def abort_trial(plan, state, expected_head, reason, owner_evidence_root):
    """An incomplete attempt permanently consumes its exposure and alpha allocation."""
    checked_state(plan, state, expected_head)
    require(state["pending"] is not None, "no pending trial")
    require(reason in ("execution_failed", "incomplete_evaluation", "consent_withdrawn", "cancelled"), "abort reason")
    root(owner_evidence_root)
    receipt = {
        "schema": SCHEMA + "/abort", "plan_digest": digest(plan),
        "reservation_digest": digest(state["pending"]), "trial": state["pending"]["trial"],
        "decision": "Aborted", "reason": reason, "owner_evidence_root": owner_evidence_root,
        "installed_parent_root": plan.parent_root, "reward_authorized": False,
        "consensus_work_admitted": False, "production_activation": False,
    }
    result = deepcopy(state)
    result["pending"] = None
    result["terminal_digests"].append(digest(receipt))
    return result, receipt
