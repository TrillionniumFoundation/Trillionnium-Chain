"""Full-vocabulary floor KKT with only the observed positive-label columns."""
from fractions import Fraction
from common_dyadic_heat_v1.heat_independent_budget import require_budget
from common_dyadic_heat_v1.heat_reference_log_bounds import qadd, qsub, qmul, qdiv
from heat_gate_origin_v1.origin_rational_exp import qcmp, total
from .sparse_types import ParsedInput, MAX_STATES, MAX_ACTIVE, MAX_VOCABULARY
from .sparse_arithmetic import rational_order, common_sparse_target, artifact_integer


def floor_kkt_sparse(q, vocabulary_size, delta, budget):
    """Finite sorted threshold search; the V-C missing zero coordinates remain."""
    b = require_budget(budget)
    b.require(type(q) is tuple and 1 <= len(q) <= MAX_ACTIVE and
              type(vocabulary_size) is int and len(q) <= vocabulary_size <= MAX_VOCABULARY,
              "sparse_kkt_shape", "q/V", "bounded support in full vocabulary")
    order = rational_order(q, b)
    b.require(delta.numerator > 0 and
              qcmp(qmul(Fraction(vocabulary_size), delta, b), Fraction(1), b) < 0 and
              all(value.numerator >= 0 for value in q),
              "sparse_kkt_domain", "q/delta", "nonnegative frequencies and strict floor")
    remaining = total(q, b)
    b.require(qcmp(remaining, Fraction(1), b) == 0,
              "sparse_kkt_frequency_mass", "q", "complete positive-label frequency mass")
    inactive = vocabulary_size - len(q)
    answer = level = split = None
    for k in range(len(q)):
        fixed_count = b.add(inactive, k)
        free_mass = qsub(Fraction(1), qmul(Fraction(fixed_count), delta, b), b)
        b.require(free_mass.numerator > 0 and remaining.numerator > 0,
                  "sparse_kkt_free_mass", "split", "positive active mass")
        trial = qdiv(remaining, free_mass, b)
        threshold = qmul(trial, delta, b)
        lower_ok = k == 0 or qcmp(q[order[k - 1]], threshold, b) <= 0
        upper_ok = qcmp(q[order[k]], threshold, b) >= 0
        if lower_ok and upper_ok:
            floored = set(order[:k])
            answer = tuple(delta if v in floored else qdiv(value, trial, b)
                           for v, value in enumerate(q))
            level, split = trial, k
            break
        remaining = qsub(remaining, q[order[k]], b)
    b.require(answer is not None, "sparse_kkt_split", "q", "finite valid threshold")
    full_mass = qadd(total(answer, b), qmul(Fraction(inactive), delta, b), b)
    b.require(qcmp(full_mass, Fraction(1), b) == 0,
              "sparse_kkt_full_mass", "p_star", "complete V-column simplex")
    multipliers = []
    for frequency, probability in zip(q, answer):
        comparison = qcmp(probability, delta, b)
        multiplier = qsub(level, qdiv(frequency, probability, b), b)
        b.require(comparison >= 0 and multiplier.numerator >= 0 and
                  (comparison == 0 or multiplier.numerator == 0),
                  "sparse_kkt_conditions", "p_star", "exact feasibility/complementarity")
        multipliers.append(multiplier)
    return answer, {"lambda": level, "active_floor_prefix": split, "sort_order": order,
                    "inactive_floor_count": inactive, "multipliers": tuple(multipliers)}


def build_targets(request, budget):
    b = require_budget(budget)
    b.require(type(request) is ParsedInput, "sparse_request_type", "request", "decoded originals")
    labels = []
    for row in request.rows:
        if row.weight == 0:
            continue
        found = False
        for label in labels:
            if b.compare(row.label, label) == 0:
                found = True
                break
        if not found:
            b.require(len(labels) < MAX_ACTIVE, "sparse_active_cap", "labels", "at most 32")
            labels.append(row.label)
    b.start("full_label_id_sort", 16)
    active = b.finish("full_label_id_sort", tuple(sorted(labels)))
    b.require(bool(active), "sparse_zero_total_weight", "labels", "positive support")
    groups, masses, counts, mapping = [], [], [], []
    for row in request.rows:
        if row.weight == 0:
            mapping.append(None)
            continue
        group = None
        for index, state in enumerate(groups):
            if all(qcmp(left, right, b) == 0 for left, right in zip(row.inputs, state)):
                group = index
                break
        if group is None:
            b.require(len(groups) < MAX_STATES, "sparse_state_cap", "groups", "at most 16")
            group = len(groups)
            groups.append(row.inputs); masses.append(0); counts.append([0] * len(active))
        column = None
        for index, label in enumerate(active):
            if b.compare(row.label, label) == 0:
                column = index
                break
        b.require(column is not None, "sparse_support_coverage", "label", "all positive raw labels")
        masses[group] = artifact_integer(b.add(masses[group], row.weight), b, "group_weight", True)
        counts[group][column] = artifact_integer(b.add(counts[group][column], row.weight),
                                                 b, "class_count", True)
        mapping.append(group)
    total_weight = artifact_integer(b.total(masses), b, "W", True)
    b.require(total_weight > 0, "sparse_zero_total_weight", "dataset", "mean objective undefined")
    inactive = request.vocabulary_size - len(active)
    retain = qsub(Fraction(1), request.plan.tau, b)
    uniform = qdiv(request.plan.tau, Fraction(request.vocabulary_size), b)
    beta = qadd(qmul(retain, request.delta, b), uniform, b)
    frequencies, optima, witnesses, targets = [], [], [], []
    for mass, row in zip(masses, counts):
        b.require(b.total(row) == mass, "sparse_class_mass", "counts", "exact raw accounting")
        q = tuple(b.ratio(value, mass) for value in row)
        optimum, witness = floor_kkt_sparse(q, request.vocabulary_size, request.delta, b)
        target = tuple(qadd(qmul(retain, value, b), uniform, b) for value in optimum)
        full_mass = qadd(total(target, b), qmul(Fraction(inactive), beta, b), b)
        b.require(qcmp(full_mass, Fraction(1), b) == 0,
                  "sparse_target_full_mass", "Q_tau", "complete probability")
        frequencies.append(q); optima.append(optimum); witnesses.append(witness); targets.append(target)
    qt, cq, inactive_cq = common_sparse_target(tuple(targets), beta, inactive, b)
    return {"states": tuple(groups), "group_weights": tuple(masses), "raw_to_group": tuple(mapping),
            "total_weight": total_weight, "active_label_ids": active, "inactive_count": inactive,
            "class_counts": tuple(tuple(row) for row in counts), "q": tuple(frequencies),
            "p_star": tuple(optima), "kkt": tuple(witnesses), "target": tuple(targets),
            "target_denominator": qt, "active_target_numerators": cq,
            "inactive_target_numerator": inactive_cq, "beta": beta,
            "mean_objective": "original_integer_weighted_hard_labels",
            "full_vocabulary_target_allocated": False}
