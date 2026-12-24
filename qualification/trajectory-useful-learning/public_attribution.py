"""Diagnostic signed marginal intervals on fixed coalitions. No effect or reward API."""
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys
from threading import Lock

from checkpoint_owner import PERMISSIONS
from panel_scenarios import HISTORICAL_PANEL
import public_census as census
import replay_cell_panel as panel_io
import useful_learning_gate as gate

# Use the repository's exact selected-coalition oracle and admission rules.
HERE = Path(__file__).resolve().parent
FORMAL = HERE.parents[1] / "formal" / "pon-nakamoto-v1"
sys.path.insert(0, str(FORMAL))
try:
    import adopted_attribution as adopted
    import model_attribution as model
finally:
    sys.path.pop(0)


NS = "trajectory-useful-learning/public-attribution-v1"
M = gate.SCALE
PINS = dict(panel=HISTORICAL_PANEL,
            models="4b80c090e2237b287b06bf222c3b55e0189851b91c419989148b77eb8e4925c9",
            groups="4a3749f8c24c3ea7d43f643f0807f89977a9ff90942bb029bd87d8bd6b652909",
            exposure="48e02d3ba88491437515056bc61bd5b3fcafd6255617a42675ce6224be92a541")
MEANS = "dcf41384bbded9684141900733f6726380e16265466506c707403a62869b781a"
CENSUS = "96cec947e674321a2456c418020a7535e2fd2c4b5698d172b90e686ad92483e0"
SCENARIOS = "6ba81af38ea40b7621e27dea4418b404c1cbf598b21026a7c2130f3ebb7ca5b2"


def _scope():
    return dict(schema=NS, replay_only=True, costs_measured=False, credit_authorized=False,
                adoption_authorized=False, source_truth_authenticated=False,
                external_payment_executed=False, **PERMISSIONS)


def _sealed(name, expected):
    raw = (HERE / name).read_bytes()
    gate.require(sha256(raw).hexdigest() == expected, "changed input summary")
    return json.loads(raw)


def _checked(interval, lower):
    gate.require(type(interval) is tuple and len(interval) == 2
                 and all(type(x) in (int, Fraction) for x in interval)
                 and lower <= interval[0] <= interval[1] <= M, "invalid ppm interval")
    return tuple(map(Fraction, interval))


def _difference(a, b):
    return a[0] - b[1], a[1] - b[0]


def _wire(pair):
    gate.require(pair[0] <= pair[1], "empty interval")
    return list(map(str, pair))


def _envelope(table, mask):
    # For player i the coefficients of coalitions containing i are positive.
    # Flip all other endpoints to maximize or minimize their signed Shapley value.
    groups = []
    for i in range(len(table).bit_length() - 1):
        bit = 1 << i
        if not mask & bit:
            continue
        shares = []
        for end in (0, 1):
            corner = [value[end if k & bit else 1-end] for k, value in enumerate(table)]
            shares.append(adopted._restricted_shapley(corner, mask)[i])
        groups.append(dict(bit=i, leave_one_out=_wire(_difference(table[mask], table[mask ^ bit])),
                           shapley=_wire(shares)))
    return dict(selected_value=_wire(table[mask]), gain_vs_empty=_wire(_difference(table[mask], table[0])),
                groups=groups)


def intervals(values, mask, *, penalties=None):
    """Exact rational ppm. Penalties require separate ex ante utility-unit bounds."""
    gate.require(type(values) is tuple and 2 <= len(values) <= 1 << model.MAX_GROUPS
                 and len(values).bit_count() == 1, "one interval per coalition")
    gate.integer(mask, 1, len(values)-1, "nonempty selected coalition")
    values = tuple(_checked(v, -M) for v in values)
    net = None
    if penalties is not None:
        gate.require(type(penalties) is tuple and len(penalties) == len(values), "penalty coverage")
        table = tuple(_difference(v, _checked(c, 0)) for v, c in zip(values, penalties, strict=True))
        net = _envelope(table, mask)
    return dict(**_scope(), mask=mask, unit="ppm", gross=_envelope(values, mask),
                conditional_net=net, penalty_assumed=penalties is not None)


def historical_summary(means):
    """Check aggregate means against all four published differences. Never infer membership."""
    saved = _sealed("panel_scenarios.json", SCENARIOS)
    gate.require(saved["source_panel"] == HISTORICAL_PANEL, "historical panel mismatch")
    gate.require(type(means) is dict and set(means) == {"gain", "retain"}, "strata")
    # Differences alone would permit a common shift of all three scores.
    gate.require(panel_io.sha256_json(means) == MEANS, "absolute accuracy mismatch")
    floor = {s.name: s.minimum_gain_ppm for s in panel_io.STRATA}
    scores = {}
    for name, row in means.items():
        gate.require(type(row) is dict and set(row) == set(panel_io.ROLES), "accuracy fields")
        scores[name] = {}
        for role, value in row.items():
            gate.require(type(value) is str and len(value) <= 96, "exact macro accuracy")
            parsed = Fraction(value)
            gate.require(str(parsed) == value and 0 <= parsed <= M, "invalid macro accuracy")
            scores[name][role] = parsed
    for entry in saved["comparisons"]:
        row = scores[entry["stratum"]]
        gate.require(row["candidate"] - row[entry["reference"]] == Fraction(entry["exact_mean_ppm_fraction"]),
                     "historical comparison")
    threshold = {k: max(row["parent"], row["reference"]) + floor[k] for k, row in scores.items()}
    observed = min(scores[k]["candidate"] - threshold[k] for k in scores)
    # Holding both reference scores fixed, a model with no observed outcomes
    # could have either zero or perfect accuracy on both strata.
    bound = max(threshold.values())
    unknown = (-bound, M-bound)
    return dict(**_scope(), scope="historical-aggregate-only", source_panel=HISTORICAL_PANEL,
                task_groups=saved["groups_reported"], known_sources=saved["known_sources"],
                new_groups_observed=0, mean_accuracy_ppm=deepcopy(means),
                joint_margin_ppm=str(observed), unknown_model_margin_ppm=_wire(unknown),
                conditional_removal_ppm=_wire(_difference((observed, observed), unknown)),
                conditional_net=None, verified_participants=None, individual_values=None,
                observed_removal_models=0, historical_gate="Aborted", cost_fields_missing=len(gate.COST_FIELDS))


def historical_panel(panel):
    """The previous public synthetic-agent history. Return no per-task or source records."""
    gate.require(panel_io.sha256_json(panel) == HISTORICAL_PANEL, "wrong historical panel")
    check = panel_io.replay(panel, PINS)
    gate.require(check["gate_decision"] == "Aborted" and set(check["missing_costs"]) == set(gate.COST_FIELDS)
                 and all(not x["passes"] for x in check["checks"]), "historical gate drift")
    means = {}
    for name, size in (("gain", 17), ("retain", 38)):
        rows = [row for row in panel["groups"] if row["stratum"] == name]
        gate.require(len(rows) == size, "changed group count")
        means[name] = {}
        for role in panel_io.ROLES:
            groups = [Fraction(M * sum(a == b for a, b in zip(r[role], r["target"], strict=True)),
                               len(r["target"])) for r in rows]
            means[name][role] = str(sum(groups) / size)
    return historical_summary(means)


def census_controls():
    """Read saved non-authoritative summary only. No identity or counterfactual imputation."""
    saved = _sealed("public_census_results.json", CENSUS)
    gate.require(saved["schema"] == census.NS, "census schema")
    out = []
    for case in (*saved["native"], saved["biased_stop"], saved["favorable_stop"]):
        result = case["final"]
        n = result["population_per_stratum"]
        lo, hi = [Fraction(x, n) for x in result["margin_sum_bounds_ppm"]]
        # D(B) lies in [-M,M]. With the same references D(A)-D(B) also
        # lies in [-M,M], since changing a candidate can move each mean by at most M.
        out.append(dict(checkpoint=result["checkpoint"], decision=result["decision"],
                        joint_margin_ppm=_wire((lo, hi)),
                        conditional_removal_ppm=_wire((max(-M, lo-M), min(M, hi+M))),
                        conditional_net=None, individual_values=None, observed_removal_models=0))
    gate.require(saved["withdrawn"]["after_withdrawal"] == "refused", "withdrawn input")
    return dict(**_scope(), input_sha256=CENSUS, controls=out, withdrawn="refused")


class AdapterAudit:
    """Serialized synthetic session on a single sealed plan. No state survives restart."""

    def __init__(self, raw, selection, *, active, prediction_limit):
        groups, mask = adopted._selected_plan(raw, selection)
        gate.require(mask > 0, "empty selection")
        sources = {s for g in groups for s in g["sources"]}
        gate.require(type(active) is tuple and active == tuple(sorted(sources)), "active source coverage")
        gate.integer(prediction_limit, 1, model.MAX_PREDICTION_ROWS, "prediction budget")
        plan = model.verify_attribution_plan(raw, selection.plan_digest)
        gate.integer(plan["tasks"]["rows"], 1, model.MAX_PREDICTION_ROWS, "row count")
        self._charge = plan["tasks"]["rows"] * (1 << len(groups))
        gate.integer(self._charge, 1, model.MAX_PREDICTION_ROWS, "per-attempt bound")
        self._raw, self._selection, self._mask = raw, selection, mask
        self._sources, self._limit = sources, prediction_limit
        self._lock = Lock()
        self._withdrawn = set()
        self._attempts = {}
        self._accepted = 0
        self._last = None

    def withdraw(self, source):
        gate.root(source)
        gate.require(source in self._sources, "unknown source")
        # Even an unselected group is used by the full-table verifier.
        with self._lock:
            self._withdrawn.add(source)
            self._last = None

    def snapshot(self):
        with self._lock:
            return self._snapshot()

    def _snapshot(self):
        count = len(self._attempts)
        return dict(**_scope(), plan=self._selection.plan_digest, candidate=self._selection.candidate_artifact,
                    mask=self._mask, attempts=count, charged_prediction_rows=count * self._charge,
                    limit=self._limit, verified_requests=self._accepted,
                    duplicate_verifications=max(0, self._accepted - 1),
                    distinct_verified_tables=int(self._accepted > 0),
                    withdrawn_sources=len(self._withdrawn), durable=False, current=deepcopy(self._last))

    def verify(self, operation, rows, claimed):
        with self._lock:
            return self._verify(operation, rows, claimed)

    def _verify(self, operation, rows, claimed):
        gate.root(operation)
        gate.require(not self._withdrawn, "revoked table")
        rows, claimed = json.loads(model.canonical([rows, claimed]))
        digest = gate.digest([rows, claimed])
        if operation in self._attempts:
            gate.require(self._attempts[operation] == digest, "changed or refused request")
            return self._snapshot()
        gate.require((len(self._attempts)+1)*self._charge <= self._limit, "budget spent")
        # Charge the full reserved verification bound even when replay later refuses.
        self._attempts[operation] = None
        report = adopted.describe_selection(self._raw, self._selection, rows, claimed)
        table = claimed["bounded_optimum"]["table"]
        values = [M * Fraction(*map(int, entry["value"])) for entry in table]
        audit = intervals(tuple((x, x) for x in values), self._mask)
        for player in audit["gross"]["groups"]:
            record = report["groups"][player["bit"]]
            exact = M * Fraction(*map(int, record["signed_shapley"]))
            gate.require(player["shapley"] == _wire((exact, exact)), "restricted Shapley drift")
            player.update(group=record["group"], distinct_sources=record["distinct_sources"],
                          collapsed_aliases=record["collapsed_aliases"], diagnostic_cap=record["diagnostic_cap"])
        self._last = audit
        self._attempts[operation] = digest
        self._accepted += 1
        return self._snapshot()
