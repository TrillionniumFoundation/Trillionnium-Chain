"""Exact collision grouping and finite sorted floor-KKT targets."""
from fractions import Fraction

from common_dyadic_heat_v1.heat_independent_budget import require_budget
from common_dyadic_heat_v1.heat_reference_log_bounds import qadd, qsub, qmul, qdiv
from heat_gate_origin_v1.origin_rational_exp import qcmp, total
from .direct_types import ParsedInput, MAX_STATES
from .direct_arithmetic import rational_order, common_target, artifact_integer


def floor_kkt_sorted(q, delta, budget):
    """Finite threshold split after one stable merge sort; no root finding."""
    b = require_budget(budget)
    order = rational_order(q, b)
    remaining_mass = total(q, b)
    b.require(qcmp(remaining_mass, Fraction(1), b) == 0,
              "producer_kkt_input_mass", "q", "exact frequency simplex")
    found, level, split = None, None, None
    for k in range(len(q)):
        free_mass = qsub(Fraction(1), qmul(Fraction(k), delta, b), b)
        b.require(free_mass.numerator > 0 and remaining_mass.numerator > 0,
                  "producer_kkt_active_mass", "split", "positive remaining mass")
        trial = qdiv(remaining_mass, free_mass, b)
        threshold = qmul(trial, delta, b)
        lower_ok = k == 0 or qcmp(q[order[k - 1]], threshold, b) <= 0
        upper_ok = qcmp(q[order[k]], threshold, b) >= 0
        if lower_ok and upper_ok:
            floor_indices = set(order[:k])
            found = tuple(delta if v in floor_indices else qdiv(value, trial, b)
                          for v, value in enumerate(q))
            level, split = trial, k
            break
        remaining_mass = qsub(remaining_mass, q[order[k]], b)
    b.require(found is not None, "producer_kkt_split", "q", "finite valid threshold split")
    b.require(qcmp(total(found, b), Fraction(1), b) == 0,
              "producer_kkt_saved_mass", "p_star", "exact simplex")
    multipliers = []
    for qv, pv in zip(q, found):
        floor_cmp = qcmp(pv, delta, b)
        slope = qdiv(qv, pv, b)
        multiplier = qsub(level, slope, b)
        b.require(floor_cmp >= 0 and multiplier.numerator >= 0 and
                  (floor_cmp == 0 or multiplier.numerator == 0),
                  "producer_kkt_conditions", "p_star", "feasibility and exact complementary slackness")
        multipliers.append(multiplier)
    return found, {"lambda": level, "floor_prefix_length": split, "sort_order": order,
                   "nonnegative_constraint_multipliers": tuple(multipliers)}


def build_targets(request, budget):
    b = require_budget(budget)
    b.require(type(request) is ParsedInput, "producer_request_type", "request", "decoded bytes")
    groups, masses, class_counts, mapping = [], [], [], []
    vocabulary = request.vocabulary_size
    for row in request.rows:
        b.integer(row.weight)
        if row.weight == 0:
            mapping.append(None)
            continue
        index = None
        for j, state in enumerate(groups):
            same = True
            for left, right in zip(row.inputs, state):
                if qcmp(left, right, b) != 0:
                    same = False
                    break
            if same:
                index = j
                break
        if index is None:
            b.require(len(groups) < MAX_STATES, "producer_positive_state_cap", "groups", "at most 16")
            index = len(groups)
            groups.append(row.inputs); masses.append(0)
            class_counts.append([0] * vocabulary)
        masses[index] = artifact_integer(b.add(masses[index], row.weight), b, "group_weight", True)
        class_counts[index][row.label] = b.add(class_counts[index][row.label], row.weight)
        mapping.append(index)
    weight_sum = b.total(masses)
    b.require(weight_sum > 0, "producer_zero_total_weight", "targets", "mean objective undefined")
    frequencies, optima, witnesses, targets = [], [], [], []
    retain = qsub(Fraction(1), request.plan.tau, b)
    uniform = qdiv(request.plan.tau, Fraction(vocabulary), b)
    for mass, counts in zip(masses, class_counts):
        b.require(b.total(counts) == mass, "producer_class_mass", "groups", "raw integer accounting")
        q = tuple(b.ratio(count, mass) for count in counts)
        optimum, witness = floor_kkt_sorted(q, request.delta, b)
        target = tuple(qadd(qmul(retain, value, b), uniform, b) for value in optimum)
        b.require(qcmp(total(target, b), Fraction(1), b) == 0,
                  "producer_smoothed_mass", "Q_tau", "exact simplex")
        frequencies.append(q); optima.append(optimum); witnesses.append(witness); targets.append(target)
    target = tuple(targets)
    qt, cq = common_target(target, b)
    return {"states": tuple(groups), "group_weights": tuple(masses),
            "raw_to_group": tuple(mapping), "total_weight": weight_sum,
            "class_counts": tuple(tuple(row) for row in class_counts),
            "q": tuple(frequencies), "p_star": tuple(optima), "kkt": tuple(witnesses),
            "target": target, "target_denominator": qt, "target_numerators": cq,
            "mean_objective": "original_integer_weighted_hard_labels",
            "global_optimum_loss_numerically_evaluated": False}
