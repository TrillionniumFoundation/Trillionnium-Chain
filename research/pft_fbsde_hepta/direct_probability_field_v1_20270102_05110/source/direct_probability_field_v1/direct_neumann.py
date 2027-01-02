"""Fixed L signed integer Neumann recurrence and actual dyadic readout."""
from common_dyadic_heat_v1.heat_independent_budget import require_budget
from .direct_types import MAX_STATES, MAX_VOCABULARY
from .direct_arithmetic import absolute, largest_remainder, artifact_integer


def neumann_integer_matrix(cq, qt, a, qg, order, budget):
    """Algebra-only primitive; no Gaussian source or empirical-task assertion."""
    b = require_budget(budget)
    b.require(type(cq) is tuple and 1 <= len(cq) <= MAX_STATES and
              type(cq[0]) is tuple and 2 <= len(cq[0]) <= MAX_VOCABULARY,
              "producer_neumann_target_shape", "Cq", "fixed bounded dimensions")
    count, vocabulary = len(cq), len(cq[0])
    b.require(all(type(row) is tuple and len(row) == vocabulary for row in cq),
              "producer_neumann_target_shape", "Cq", "complete rows before copying")
    artifact_integer(qt, b, "Qt", True); b.integer(qg)
    b.require(qt > 0 and qg > 0 and qg.bit_length() <= 129 and
              type(order) is int and 0 <= order <= 128,
              "producer_neumann_parameters", "Qt/Qg/L", "fixed positive grid and degree")
    b.start("neumann_dyadic_grid_check", qg.bit_length())
    power_two = b.finish("neumann_dyadic_grid_check", (qg & (qg - 1)) == 0)
    b.require(power_two, "producer_neumann_grid", "Qg", "positive power-two grid")
    b.require(type(a) is tuple and len(a) == count and
              all(type(row) is tuple and len(row) == count for row in a),
              "producer_neumann_gate_shape", "A", "complete square gate")
    f = []
    for i, row in enumerate(a):
        remaining, coefficients = qg, []
        for j, value in enumerate(row):
            b.integer(value)
            b.require(0 <= value <= remaining, "producer_neumann_gate_entry", "A", "remaining row mass")
            remaining = b.sub(remaining, value)
            coefficients.append(b.sub(qg if i == j else 0, value))
        b.require(remaining == 0, "producer_neumann_gate_sum", "A", "exact row sum")
        norm = b.total(absolute(value, b) for value in coefficients)
        b.require(b.compare(b.mul(3, norm), qg) <= 0,
                  "producer_neumann_norm", "F", "verified signed row norm")
        f.append(tuple(coefficients))
    current = tuple(tuple(value for value in row) for row in cq)
    b.require(len(current) == count and all(len(row) == vocabulary for row in current),
              "producer_neumann_target_shape", "Cq", "complete target matrix")
    for row in current:
        for value in row:
            artifact_integer(value, b, "Cq", True)
            b.require(value <= qt, "producer_neumann_initial_entry", "Cq", "bounded by Qt")
        b.require(b.total(row) == qt,
                  "producer_neumann_initial_mass", "Cq", "nonnegative exact target")
    scale, denominator = 1, qt
    trace = [{"level": 0, "denominator_bits": qt.bit_length(), "row_mass_verified": True}]
    products, active_level = 0, 0
    try:
        for level in range(1, order + 1):
            active_level = level
            next_scale = b.mul(scale, qg)
            next_denominator = b.mul(next_scale, qt)
            updated = []
            for i in range(count):
                row = []
                for v in range(vocabulary):
                    accumulator = 0
                    for j in range(count):
                        product = b.mul(f[i][j], current[j][v])
                        products += 1
                        accumulator = b.add(accumulator, product)
                        b.require(b.compare(b.mul(2, absolute(accumulator, b)), next_denominator) <= 0,
                                  "producer_neumann_partial_bound", "FU", "signed prefix bound")
                    value = b.add(b.mul(next_scale, cq[i][v]), accumulator)
                    b.require(b.compare(b.mul(2, absolute(value, b)),
                                        b.mul(3, next_denominator)) <= 0,
                              "producer_neumann_amplitude", "U", "3D/2 bound")
                    row.append(value)
                b.require(b.total(row) == next_denominator,
                          "producer_neumann_row_mass", "U", "exact row sum D_l")
                updated.append(tuple(row))
            current, scale, denominator = tuple(updated), next_scale, next_denominator
            trace.append({"level": level, "denominator_bits": denominator.bit_length(),
                          "row_mass_verified": True})
    except Exception as error:
        error.neumann_progress = {"completed_levels": len(trace) - 1, "active_level": active_level,
                                  "completed_dense_products": products,
                                  "completed_level_trace": tuple(trace),
                                  "last_complete_denominator_bits": denominator.bit_length()}
        raise
    return {"numerators": current, "denominator": denominator,
            "completed_levels": order, "completed_dense_products": products,
            "level_trace": tuple(trace), "gaussian_origin_verified_here": False}


def build_readout(request, targets, basic, matrix_plan, gates, budget):
    b = require_budget(budget)
    solved = neumann_integer_matrix(targets["target_numerators"], targets["target_denominator"],
                                    gates["numerators"], gates["denominator"],
                                    request.plan.neumann_order, b)
    current, denominator = solved["numerators"], solved["denominator"]
    qb = basic["readout_denominator"]
    trace, products = list(solved["level_trace"]), solved["completed_dense_products"]
    saved, selections = [], []
    try:
        for row in current:
            for numerator in row:
                b.require(numerator >= 0 and
                          b.compare(b.mul(numerator, request.delta.denominator),
                                    b.mul(request.delta.numerator, denominator)) >= 0,
                          "producer_neumann_final_floor", "B[L]", "actual final simplex floor")
            probabilities = tuple(b.ratio(value, denominator) for value in row)
            output, details = largest_remainder(probabilities, qb, b)
            for value in output:
                artifact_integer(value, b, "Z", True)
                b.require(value >= basic["floor_numerator"],
                          "producer_saved_floor", "Z", "actual dyadic readout")
            b.require(b.total(output) == qb, "producer_saved_mass", "Z", "exact saved simplex")
            saved.append(output)
            selections.append(details["selected_indices"])
    except Exception as error:
        error.readout_progress = {"completed_saved_rows": len(saved),
                                  "completed_neumann_levels": solved["completed_levels"],
                                  "completed_dense_products": products,
                                  "completed_level_trace": tuple(trace)}
        raise
    return {"numerators": tuple(saved), "denominator": qb,
            "completed_neumann_levels": request.plan.neumann_order,
            "completed_dense_products": products, "level_trace": tuple(trace),
            "final_common_denominator_bits": denominator.bit_length(),
            "lr_selected_indices": tuple(selections), "actual_floor_verified": True,
            "signed_intermediate_products_counted": True, "matrix_inverse_used": False,
            "gradient_steps": 0, "independent_reader_performed": False}
