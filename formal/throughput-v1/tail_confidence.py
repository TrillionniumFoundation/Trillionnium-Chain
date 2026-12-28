#!/usr/bin/env python3
"""Conditional zero-failure tail planning; never a throughput qualification.

This additive reader does not change existing empirical-percentile thresholds,
run workloads, authenticate sampling independence, or discard failed outcomes.
The exact decision uses (1 - probability_limit)**n <= alpha. Decimal arithmetic
only proposes a reported bound; exact rational comparisons certify its bracket.
"""

import argparse
from collections import Counter
from decimal import Decimal, ROUND_CEILING, localcontext
from fractions import Fraction
import json
from pathlib import Path
import re


SCHEMA = "trnm-throughput-tail-observations-v1"
MAX_TRIALS = 100_000
MAX_METRICS = 32
MAX_INPUT_BYTES = 4 * 1024 * 1024
GRID = 10**12
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
RATIONAL = re.compile(r"[0-9]{1,20}/[1-9][0-9]{0,19}\Z")
DESIGNS = {"fixed-size-iid-declared", "dependence-unknown", "adaptive-stop"}


def require(condition, code):
    if not condition:
        raise ValueError(code)


def probability(value):
    """Read an exact bounded rational; floats and booleans are not parameters."""
    require(type(value) is str and RATIONAL.fullmatch(value), "RATIONAL_REQUIRED")
    result = Fraction(value)
    require(0 < result < 1, "PROBABILITY_RANGE")
    require(max(result.numerator.bit_length(), result.denominator.bit_length()) <= 64,
            "RATIONAL_SIZE")
    return result


def rational(value):
    return {"numerator": value.numerator, "denominator": value.denominator}


def identifier(value):
    require(type(value) is str and IDENTIFIER.fullmatch(value), "IDENTIFIER")
    return value


def count(value, *, positive=False):
    require(type(value) is int and int(positive) <= value <= MAX_TRIALS, "TRIAL_COUNT")
    return value


def at_limit(trials, limit, alpha):
    return (1 - limit)**trials <= alpha


def zero_failure_sample_size(limit, alpha):
    """Smallest fixed sample size, verified using exact integer arithmetic.

    None means the requirement exceeds this reader's explicit planning limit,
    not that no sample size exists. This is not a sequential stopping rule.
    """
    require(type(limit) is Fraction and 0 < limit < 1, "LIMIT")
    require(type(alpha) is Fraction and 0 < alpha < 1, "ALPHA")
    low, high = 0, 1
    while not at_limit(high, limit, alpha):
        low = high
        if high == MAX_TRIALS:
            return None
        high = min(high * 2, MAX_TRIALS)
    while high - low > 1:
        middle = (low + high) // 2
        if at_limit(middle, limit, alpha):
            high = middle
        else:
            low = middle
    return high


def zero_failure_upper(trials, alpha):
    """Certified grid bracket for the one-sided Clopper-Pearson upper bound.

    For X=0 in n independent, identically distributed Bernoulli trials the
    upper endpoint is 1-alpha**(1/n). Empty evidence has no reported endpoint.
    """
    count(trials)
    require(type(alpha) is Fraction and 0 < alpha < 1, "ALPHA")
    if not trials:
        return None
    with localcontext() as context:
        context.prec = 80
        log_alpha = Decimal(alpha.numerator).ln() - Decimal(alpha.denominator).ln()
        proposed = 1 - (log_alpha / Decimal(trials)).exp()
        upper = int((proposed * GRID).to_integral_value(rounding=ROUND_CEILING))
    upper = min(GRID, max(1, upper))
    # The proposal is not trusted. At most two adjacent grid steps are allowed;
    # an unexpected numerical discrepancy refuses rather than weakening a bound.
    for _ in range(3):
        lower_fraction = Fraction(upper - 1, GRID)
        upper_fraction = Fraction(upper, GRID)
        below = (1 - lower_fraction)**trials >= alpha
        above = (1 - upper_fraction)**trials <= alpha
        if below and above:
            return {
                "lower_grid_endpoint": rational(lower_fraction),
                "upper_grid_endpoint": rational(upper_fraction),
                "grid_width": rational(Fraction(1, GRID)),
                "both_endpoint_inequalities_exactly_verified": True,
                "method": "one-sided Clopper-Pearson for zero failures; conditional on fixed IID trials",
            }
        upper += 1 if not above else -1
        require(1 <= upper <= GRID, "BOUND_GRID_RANGE")
    raise ValueError("BOUND_BRACKET_NOT_VERIFIED")


def metric_report(metric, sampling_design):
    require(type(metric) is dict and set(metric) == {
        "id", "alpha", "maximum_failure_probability", "event_definition",
        "planned_unit_ids", "observations",
    }, "METRIC_FIELDS")
    name = identifier(metric["id"])
    alpha = probability(metric["alpha"])
    limit = probability(metric["maximum_failure_probability"])
    event = metric["event_definition"]
    require(type(event) is str and 1 <= len(event) <= 2048, "EVENT_DEFINITION")
    planned = metric["planned_unit_ids"]
    require(type(planned) is list and len(planned) <= MAX_TRIALS, "PLAN_SIZE")
    expected = {identifier(item) for item in planned}
    require(len(expected) == len(planned), "DUPLICATE_PLANNED_UNIT")
    observations = metric["observations"]
    require(type(observations) is list and len(observations) <= len(planned), "OBSERVATION_SIZE")
    seen, groups, outcomes = set(), [], Counter()
    for row in observations:
        require(type(row) is dict and set(row) == {
            "unit_id", "dependence_group", "outcome",
        }, "OBSERVATION_FIELDS")
        unit = identifier(row["unit_id"])
        require(unit in expected, "UNPLANNED_UNIT")
        require(unit not in seen, "DUPLICATE_OBSERVATION_UNIT")
        seen.add(unit)
        group = row["dependence_group"]
        require(group is None or identifier(group), "DEPENDENCE_GROUP")
        groups.append(group)
        outcome = row["outcome"]
        require(type(outcome) is str and outcome in {"met", "missed", "unknown"}, "OUTCOME")
        outcomes[outcome] += 1
    known_groups = [item for item in groups if item is not None]
    missing = sorted(expected - seen)
    blockers = []
    if not planned:
        blockers.append("NO_PLANNED_UNITS")
    if missing:
        blockers.append("INCOMPLETE_PLANNED_DENOMINATOR")
    if outcomes["unknown"]:
        blockers.append("UNKNOWN_OUTCOMES")
    if outcomes["missed"]:
        blockers.append("ZERO_FAILURE_METHOD_INAPPLICABLE")
    if None in groups:
        blockers.append("UNKNOWN_DEPENDENCE_GROUPS")
    if len(set(known_groups)) != len(known_groups):
        blockers.append("REPEATED_DEPENDENCE_GROUPS")
    if sampling_design != "fixed-size-iid-declared":
        blockers.append("FIXED_IID_DESIGN_NOT_DECLARED")
    trials = len(planned)
    minimum = zero_failure_sample_size(limit, alpha)
    bracket = None if blockers else zero_failure_upper(trials, alpha)
    decision = None if blockers else at_limit(trials, limit, alpha)
    return {
        "id": name, "event_definition": event,
        "alpha": rational(alpha), "maximum_failure_probability": rational(limit),
        "planned_units": trials, "observed_units": len(seen),
        "missing_unit_ids": missing,
        "outcomes": {key: outcomes[key] for key in ("met", "missed", "unknown")},
        "retained_original_observations": observations,
        "distinct_declared_dependence_groups": len(set(known_groups)),
        "zero_failure_required_fixed_sample_size": minimum,
        "planning_limit": MAX_TRIALS,
        "planning_limit_exceeded": minimum is None,
        "inference_blockers": blockers,
        "conditional_zero_failure_upper_bound": bracket,
        "conditional_limit_met_by_exact_calculation": decision,
        "independence_verified": False,
        "sampling_plan_authenticated": False,
    }


def summarize(document):
    require(type(document) is dict and set(document) == {
        "schema", "family_id", "family_alpha", "sampling_design", "metrics",
    }, "DOCUMENT_FIELDS")
    require(document["schema"] == SCHEMA, "SCHEMA")
    family = identifier(document["family_id"])
    alpha = probability(document["family_alpha"])
    design = document["sampling_design"]
    require(type(design) is str and design in DESIGNS, "SAMPLING_DESIGN")
    metrics = document["metrics"]
    require(type(metrics) is list and 0 < len(metrics) <= MAX_METRICS, "METRIC_COUNT")
    reports = [metric_report(metric, design) for metric in metrics]
    require(len({row["id"] for row in reports}) == len(reports), "DUPLICATE_METRIC")
    spent = sum((Fraction(row["alpha"]["numerator"], row["alpha"]["denominator"])
                 for row in reports), Fraction(0))
    require(spent <= alpha, "FAMILY_ALPHA_OVERSUBSCRIBED")
    return {
        "schema": "trnm-throughput-tail-report-v1", "family_id": family,
        "scope": "conditional-statistical-arithmetic-only",
        "sampling_design": design, "family_alpha": rational(alpha),
        "allocated_alpha": rational(spent), "unallocated_alpha": rational(alpha - spent),
        "family_rule": "union bound; no independence across metrics required",
        "within_metric_fixed_iid_assumption_authenticated": False,
        "metrics": reports, "qualification": "HOLD_NO_GO",
        "public_throughput_qualified": False, "production_activation": False,
        "limits": [
            "Distinct declared group names do not prove statistical independence.",
            "The plan, event, allocation and sample size must be frozen before observing results.",
            "Reruns, candidate selection and optional stopping need their own preallocated error budget or valid sequential method.",
            "Retained outcomes do not authenticate a complete native attempt census, clocks, resource enforcement or throughput.",
            "An experiment-group event bounds group failure probability, not automatically individual-request p99.",
        ],
    }


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    with args.input.open("rb") as stream:
        raw = stream.read(MAX_INPUT_BYTES + 1)
    require(len(raw) <= MAX_INPUT_BYTES, "INPUT_LIMIT")
    document = json.loads(raw, object_pairs_hook=unique,
                          parse_constant=lambda _: (_ for _ in ()).throw(ValueError("NONFINITE_JSON")))
    print(json.dumps(summarize(document), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
