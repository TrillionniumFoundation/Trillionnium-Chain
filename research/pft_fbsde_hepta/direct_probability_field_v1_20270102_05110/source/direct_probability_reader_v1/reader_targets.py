"""Independent empirical targets; never import producer KKT or Neumann code."""
from fractions import Fraction

from common_dyadic_heat_v1.heat_independent_budget import require_budget
from common_dyadic_heat_v1.heat_reference_log_bounds import qadd, qsub, qmul, qdiv
from heat_gate_origin_v1.origin_rational_exp import qcmp, total

MAX_RAW_ROWS, MAX_ROWS = 128, 16
MAX_DIMENSION, MAX_VOCABULARY, INPUT_BITS = 8, 32, 256


def exact_input(value, budget, field):
    budget.require(type(value) is Fraction, "reader_fraction_type", field,
                   "exact Fraction only; no bool, float or implicit conversion")
    budget.integer(value.numerator, field + ".numerator")
    budget.integer(value.denominator, field + ".denominator")
    budget.require(max(abs(value.numerator).bit_length(), value.denominator.bit_length())
                   <= INPUT_BITS, "reader_input_bits", field, "input width cap")
    return value


def _same_state(left, right, budget):
    for a, c in zip(left, right):
        if qcmp(a, c, budget):
            return False
    return True


def _floor_optimum(q, delta, budget):
    """Independent shrinking-active-set KKT solve, with a full final check."""
    b, vocabulary = budget, len(q)
    active = [v for v in range(vocabulary) if q[v].numerator > 0]
    b.require(bool(active), "reader_empty_target", "q", "positive total mass")
    for _ in range(vocabulary):
        remaining = qsub(Fraction(1), qmul(Fraction(vocabulary - len(active)), delta, b), b)
        mass = total((q[v] for v in active), b)
        level = qdiv(mass, remaining, b)
        candidate = tuple(qdiv(q[v], level, b) if v in active else delta
                          for v in range(vocabulary))
        remove = [v for v in active if qcmp(candidate[v], delta, b) < 0]
        if not remove:
            break
        active = [v for v in active if v not in remove]
    else:
        b.fail("reader_kkt_iteration", "q", "bounded active-set invariant failed")
    b.require(qcmp(total(candidate, b), Fraction(1), b) == 0,
              "reader_kkt_mass", "p_star", "exact simplex")
    for v, value in enumerate(candidate):
        cmp_floor = qcmp(value, delta, b)
        multiplier = qdiv(q[v], value, b)
        b.require(cmp_floor >= 0 and
                  (qcmp(multiplier, level, b) == 0 if cmp_floor > 0
                   else qcmp(multiplier, level, b) <= 0),
                  "reader_kkt_conditions", "p_star", "independent KKT check")
    return candidate


def _gcd(left, right, budget):
    while right:
        _, remainder = budget.divmod(left, right)
        left, right = right, remainder
    return left


def _common_target(target, budget):
    denominator = 1
    for row in target:
        for value in row:
            divisor = _gcd(denominator, value.denominator, budget)
            quotient, remainder = budget.divmod(denominator, divisor)
            budget.require(remainder == 0, "reader_lcm", "target", "exact division")
            denominator = budget.mul(quotient, value.denominator)
    numerators = []
    for row in target:
        saved = []
        for value in row:
            quotient, remainder = budget.divmod(denominator, value.denominator)
            budget.require(remainder == 0, "reader_target_denominator", "target",
                           "canonical common denominator")
            saved.append(budget.mul(value.numerator, quotient))
        budget.require(budget.total(saved) == denominator,
                       "reader_target_mass", "target", "integer row sum")
        numerators.append(tuple(saved))
    return denominator, tuple(numerators)


def rebuild_empirical_targets(states, labels, raw_weights, vocabulary, delta, tau, budget):
    """First-positive-occurrence collision order; hard-label small profile."""
    b = require_budget(budget)
    b.require(type(states) is tuple and 1 <= len(states) <= MAX_RAW_ROWS,
              "reader_rows", "states", "bounded nonempty tuple")
    b.require(type(labels) is tuple and type(raw_weights) is tuple and
              len(labels) == len(states) == len(raw_weights),
              "reader_row_shape", "data", "all original rows, including zero weights")
    b.require(type(vocabulary) is int and 2 <= vocabulary <= MAX_VOCABULARY,
              "reader_vocabulary", "V", "bounded integer, not bool")
    exact_input(delta, b, "delta")
    exact_input(tau, b, "tau")
    b.require(delta.numerator > 0 and
              qcmp(qmul(Fraction(vocabulary), delta, b), Fraction(1), b) < 0,
              "reader_floor", "delta", "0 < V delta < 1")
    b.require(tau.numerator > 0 and qcmp(tau, Fraction(1, 2), b) <= 0,
              "reader_smoothing", "tau", "0 < tau <= 1/2")
    b.require(type(states[0]) is tuple and
              1 <= len(states[0]) <= MAX_DIMENSION,
              "reader_dimension", "states", "bounded tuple state")
    dimension = len(states[0])
    for i, (state, label, weight) in enumerate(zip(states, labels, raw_weights)):
        b.require(type(state) is tuple and len(state) == dimension,
                  "reader_state_shape", str(i), "common dimension")
        for k, value in enumerate(state):
            exact_input(value, b, "state." + str(i) + "." + str(k))
        b.require(type(label) is int and 0 <= label < vocabulary,
                  "reader_label", str(i), "bounded integer class")
        exact_input(weight, b, "weight." + str(i))
        b.require(weight.numerator >= 0, "reader_weight", str(i), "nonnegative")
    groups, masses, class_masses, mapping = [], [], [], []
    for state, label, weight in zip(states, labels, raw_weights):
        if weight.numerator == 0:
            mapping.append(None)
            continue
        found = None
        for j, center in enumerate(groups):
            if _same_state(state, center, b):
                found = j
                break
        if found is None:
            b.require(len(groups) < MAX_ROWS, "reader_distinct_state_limit", "states",
                      "at most 16 positive-weight distinct states")
            found = len(groups)
            groups.append(state)
            masses.append(Fraction(0))
            class_masses.append([Fraction(0) for _ in range(vocabulary)])
        masses[found] = qadd(masses[found], weight, b)
        class_masses[found][label] = qadd(class_masses[found][label], weight, b)
        mapping.append(found)
    weight_sum = total(masses, b)
    b.require(weight_sum.numerator > 0, "reader_zero_weight", "raw_weights",
              "dense v1 refuses undefined mean objective; no trained field")
    q = tuple(tuple(qdiv(value, masses[i], b) for value in row)
              for i, row in enumerate(class_masses))
    for row in q:
        b.require(qcmp(total(row, b), Fraction(1), b) == 0,
                  "reader_frequency_mass", "q", "normalized grouped target")
    optimum = tuple(_floor_optimum(row, delta, b) for row in q)
    one_minus_tau = qsub(Fraction(1), tau, b)
    uniform_part = qdiv(tau, Fraction(vocabulary), b)
    target = tuple(tuple(qadd(qmul(one_minus_tau, value, b), uniform_part, b)
                         for value in row) for row in optimum)
    denominator, numerators = _common_target(target, b)
    return {"positive_states": tuple(groups), "group_weights": tuple(masses),
            "raw_to_group": tuple(mapping), "total_weight": weight_sum, "q": q,
            "p_star": optimum, "target": target, "target_denominator": denominator,
            "target_numerators": numerators, "mean_objective_defined": True}
