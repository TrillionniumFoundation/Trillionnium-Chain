"""Canonical all-time Y/Z and coupled b/f result serialization."""
from direct_probability_field_v1.direct_contract import integer_wire, rational_wire
from .alltime_types import RESULT_SCHEMA, PROFILE


def alltime_wire(context, query, geometry, fields, coupling, budget):
    b = budget
    gate, semantic = geometry["gate"], fields["semantic"]
    def rat(v): return rational_wire(v, b)
    def integer(v): return integer_wire(v, b)
    def vector(values): return tuple(rat(v) for v in values)
    def matrix(rows): return tuple(vector(row) for row in rows)
    def boxes(lower, upper): return tuple({"lower": rat(a), "upper": rat(c)} for a, c in zip(lower, upper))
    def matrix_boxes(lower, upper): return tuple(boxes(a, c) for a, c in zip(lower, upper))
    return {
        "schema": RESULT_SCHEMA, "numeric_profile": PROFILE,
        "query_id": query.query_id, "query_sha256": query.sha256,
        "task_sha256": context.task_sha256, "dataset_sha256": context.dataset_sha256,
        "candidate_sha256": context.candidate_sha256, "encoder_sha256": context.encoder_sha256,
        "time": rat(query.moment), "exp_bits": query.exp_bits, "gate_bits": query.gate_bits,
        "geometry": {
            "w0": rat(geometry["w0"]), "w": rat(geometry["w"]), "D": rat(geometry["D"]),
            "lambda": rat(geometry["lambda"]), "sigma": rat(geometry["sigma"]), "nu": rat(geometry["nu"]),
            "effective_scale": rat(geometry["effective_scale"]),
            "coordinate_scale": rat(geometry["coordinate_scale"]),
            "effective_inputs": vector(geometry["effective_inputs"]),
            "canonical_centers": matrix(geometry["canonical_centers"]),
            "source_context_mutated": False,
        },
        "kernel": {
            "minimum_distance": rat(gate["minimum_distance"]),
            "shifted_arguments": vector(gate["shifted_arguments"]),
            "exp_intervals": tuple({"lower": rat(v["lower"]), "upper": rat(v["upper"]),
                                    "branch": v["branch"], "taylor_terms": v["taylor_terms"]}
                                   for v in gate["exp_intervals"]),
            "exp_branches": gate["exp_branches"], "gate_denominator": integer(gate["gate_denominator"]),
            "gate_numerators": tuple(integer(v) for v in gate["gate_numerators"]),
            "lr_selected_indices": gate["lr_selected_indices"],
            "ideal_gate_enclosures": boxes(gate["ideal_gate_lower"], gate["ideal_gate_upper"]),
            "gate_row_l1_error_upper": rat(gate["gate_row_l1_error_upper"]),
        },
        "semantic": {
            "probability_denominator": integer(semantic["probability_denominator"]),
            "probability_numerators": tuple(integer(v) for v in semantic["probability_numerators"]),
            "ideal_probability_enclosures": boxes(semantic["ideal_probability_lower"], semantic["ideal_probability_upper"]),
            "readout_column_spans": vector(semantic["readout_column_spans"]),
            "simplex_verified": True, "floor_verified": True, "floor": rat(context.delta),
        },
        "control": {
            "approximation": vector(fields["control_approx"]),
            "ideal_enclosures": boxes(fields["ideal_control_lower"], fields["ideal_control_upper"]),
            "mean_centers": vector(fields["mean_centers"]),
            "center_coordinate_spans": vector(fields["center_coordinate_spans"]),
        },
        "Z": {
            "control_approximation": matrix(fields["control_z_approx"]),
            "ideal_control_enclosures": matrix_boxes(fields["ideal_control_z_lower"], fields["ideal_control_z_upper"]),
            "semantic_approximation": matrix(fields["semantic_z_approx"]),
            "ideal_semantic_enclosures": matrix_boxes(fields["ideal_semantic_z_lower"], fields["ideal_semantic_z_upper"]),
            "meaning": "sigma_times_ideal_field_spatial_Jacobian",
            "derivative_of_rounded_query_program": False,
        },
        "coupled_system": {
            "H": matrix(coupling["coupling"]),
            "H_semantic_approximation": vector(coupling["coupled_semantic_approx"]),
            "ideal_H_semantic_enclosures": boxes(coupling["ideal_coupled_semantic_lower"], coupling["ideal_coupled_semantic_upper"]),
            "forward_drift_approximation": vector(coupling["forward_drift_approx"]),
            "ideal_forward_drift_enclosures": boxes(coupling["ideal_forward_drift_lower"], coupling["ideal_forward_drift_upper"]),
            "backward_driver_approximation": vector(coupling["backward_driver_approx"]),
            "ideal_backward_driver_enclosures": boxes(coupling["ideal_backward_driver_lower"], coupling["ideal_backward_driver_upper"]),
            "bsde_sign_convention": coupling["bsde_sign_convention"],
            "Y_row_order": "control_then_semantic",
            "H_bound_to_query_bytes": True,
        },
        "argmax": semantic["argmax"],
        "scope": {
            "all_time_interval_zero_through_saved_T": True, "semantic_and_control_field": True,
            "actual_saved_readout_used": True, "ideal_field_outward_bounds": True,
            "pointwise_coupled_drift_and_driver": True, "floating_exp_used": False,
            "time_integration_used": False, "gradient_used": False,
            "full_fbsde_trajectory_computed": False, "arbitrary_prescribed_terminal_problem_solved": False,
            "encoder_execution_authenticated": False, "external_data_authenticated": False,
            "native_execution": False, "economic_credit_authorized": False,
        },
    }
