"""Independent ideal Gaussian row bounds for the actual saved dyadic gate matrix."""
from fractions import Fraction

from common_dyadic_heat_v1.heat_independent_budget import require_budget
from common_dyadic_heat_v1.heat_reference_log_bounds import qadd, qsub, qmul, qdiv
from heat_gate_origin_v1.origin_rational_exp import (
    stable_exp_bounds, qcmp, qmin, qmax, qabs, total,
)
from .reader_targets import exact_input, MAX_ROWS, MAX_DIMENSION

MAX_GATE_BITS = 128


def _derived_input(value, budget, field):
    budget.require(type(value) is Fraction, "reader_derived_rational", field, "exact Fraction")
    budget.integer(value.numerator, field + ".numerator")
    budget.integer(value.denominator, field + ".denominator")
    budget.require(max(abs(value.numerator).bit_length(), value.denominator.bit_length())
                   <= 8192, "reader_derived_width", field, "derived artifact width")
    return value


def validate_integer_rows(rows, nrows, ncols, denominator, budget, field):
    b = budget
    b.require(type(rows) is tuple and len(rows) == nrows,
              "reader_integer_shape", field, "complete tuple rows")
    for i, row in enumerate(rows):
        b.require(type(row) is tuple and len(row) == ncols,
                  "reader_integer_shape", field + "." + str(i), "complete tuple columns")
        remaining = denominator
        for j, value in enumerate(row):
            b.integer(value, field + "." + str(i) + "." + str(j))
            b.require(0 <= value <= remaining, "reader_probability_integer",
                      field, "nonnegative row with bounded remaining mass")
            remaining = b.sub(remaining, value)
        b.require(remaining == 0, "reader_probability_mass", field, "exact row sum")


def squared_distance(left, right, budget):
    result = Fraction(0)
    for a, c in zip(left, right):
        difference = qsub(a, c, budget)
        result = qadd(result, qmul(difference, difference, budget), budget)
    return result


def verify_gaussian_matrix(states, scale, gate_numerators, gate_bits, exp_bits, budget):
    """Conditional on supplied exact states; no producer error estimate is consumed."""
    b = require_budget(budget)
    b.require(type(states) is tuple and 1 <= len(states) <= MAX_ROWS,
              "reader_origin_rows", "states", "bounded nonempty state tuple")
    b.require(type(states[0]) is tuple and 1 <= len(states[0]) <= MAX_DIMENSION,
              "reader_origin_dimension", "states", "bounded dimension")
    dimension = len(states[0])
    for i, row in enumerate(states):
        b.require(type(row) is tuple and len(row) == dimension,
                  "reader_origin_shape", str(i), "common dimension")
        for j, value in enumerate(row):
            exact_input(value, b, "origin.state." + str(i) + "." + str(j))
    _derived_input(scale, b, "scale")
    b.require(scale.numerator > 0, "reader_gaussian_scale", "scale", "positive rational")
    b.require(type(gate_bits) is int and 0 <= gate_bits <= MAX_GATE_BITS,
              "reader_gate_bits", "gate_bits", "bounded dyadic exponent")
    b.require(type(exp_bits) is int and 1 <= exp_bits <= 128,
              "reader_exp_bits", "exp_bits", "frozen exp profile")
    denominator = b.power_two(gate_bits)
    count = len(states)
    validate_integer_rows(gate_numerators, count, count, denominator, b, "A")
    row_errors, lower_masses, upper_masses = [], [], []
    branches = {"zero_anchor": 0, "proved_tail": 0, "finite_taylor": 0}
    for i, state in enumerate(states):
        intervals = []
        for center in states:
            argument = qmul(scale, squared_distance(state, center, b), b)
            interval = stable_exp_bounds(argument, exp_bits, b)
            branches[interval["branch"]] += 1
            intervals.append(interval)
        lower_mass = total((v["lower"] for v in intervals), b)
        upper_mass = total((v["upper"] for v in intervals), b)
        b.require(qcmp(lower_mass, Fraction(1), b) >= 0,
                  "reader_exact_diagonal", "normalizer", "diagonal exp(0)=1 anchor")
        row_error = Fraction(0)
        for j, interval in enumerate(intervals):
            lower = qdiv(interval["lower"], upper_mass, b)
            upper = qmin(Fraction(1), qdiv(interval["upper"], lower_mass, b), b)
            saved = b.ratio(gate_numerators[i][j], denominator)
            error = qmax(qabs(qsub(saved, lower, b), b),
                         qabs(qsub(saved, upper, b), b), b)
            row_error = qadd(row_error, error, b)
        row_errors.append(qmin(Fraction(2), row_error, b))
        lower_masses.append(lower_mass)
        upper_masses.append(upper_mass)
    error = Fraction(0)
    for value in row_errors:
        error = qmax(error, value, b)
    return {"e_phi": error, "row_l1_error_upper": tuple(row_errors),
            "lower_normalizers": tuple(lower_masses),
            "upper_normalizers": tuple(upper_masses),
            "gate_denominator": denominator, "gate_bits": gate_bits,
            "exp_bits": exp_bits, "exp_branches": branches,
            "source": "recomputed_exact_states_scale_and_actual_A",
            "query_scope": "positive_weight_training_states_at_time_zero",
            "producer_reported_error_used": False, "floating_exp_used": False,
            "encoder_execution_authenticated": False, "external_data_authenticated": False}


def derive_heat_model(states, scale, ell, sigma, horizon, nu, budget):
    """Canonical derivation from actual saved xi/a/physics, not stored c/log values."""
    b = require_budget(budget)
    b.require(type(states) is tuple and 1 <= len(states) <= MAX_ROWS and
              type(states[0]) is tuple and 1 <= len(states[0]) <= MAX_DIMENSION,
              "reader_heat_states", "states", "bounded nonempty common state domain")
    dimension = len(states[0])
    for i, state in enumerate(states):
        b.require(type(state) is tuple and len(state) == dimension,
                  "reader_heat_states", str(i), "common dimension")
        for j, value in enumerate(state):
            exact_input(value, b, "heat.state." + str(i) + "." + str(j))
    _derived_input(scale, b, "scale")
    b.require(scale.numerator > 0, "reader_physical_positive", "scale", "strict positive")
    for name, value in (("ell", ell), ("sigma", sigma), ("T", horizon), ("nu", nu)):
        exact_input(value, b, name)
        b.require(value.numerator > 0, "reader_physical_positive", name, "strict positive")
    width = qadd(qmul(ell, ell, b), qmul(qmul(sigma, sigma, b), horizon, b), b)
    center_factor = qmul(Fraction(2), qmul(scale, width, b), b)
    log_factor = qsub(qmul(Fraction(2), qmul(qmul(scale, scale, b), width, b), b), scale, b)
    centers, log_masses = [], []
    for state in states:
        centers.append(tuple(qmul(center_factor, value, b) for value in state))
        norm = total((qmul(value, value, b) for value in state), b)
        log_masses.append(qmul(log_factor, norm, b))
    return {"family": "rational_log_mass_gaussian_heat_t0_v1", "time": Fraction(0),
            "w0": width, "lambda": qdiv(qmul(sigma, sigma, b), nu, b),
            "canonical_centers": tuple(centers), "canonical_log_masses": tuple(log_masses),
            "t0_rbf_algebra_verified": True, "transformed_fields_saved_explicitly": False,
            "derivation_source": "actual_saved_states_scale_and_physics",
            "positive_rational_mass_profile": False, "trajectory_execution_verified": False}
