"""Independent scalar gates, complete-row count recomputation and saved-result checks."""
from fractions import Fraction
import math

from pft_probability_types_v1 import (
    PROFILE, canonical, fields, integer, matrix, rational, rational_record, real, require, sha,
)
from pft_probability_contract_v1 import same_basis
from pft_probability_arithmetic_v1 import check_saved_count_update, coefficient_retention


def scalar_gates(base, t, rows):
    centers, masses = base["centers"], base["masses"]
    width = real(base["ell2"] + base["sigma"]**2 * (base["T"]-t))
    require(width > 0, "SCALAR_HEAT_WIDTH")
    logs = [math.log(mass) if mass else -math.inf for mass in masses]
    output = []
    for x in rows:
        logits = []
        for center, log_mass in zip(centers, logs):
            distance = real(math.fsum((a-b)**2 for a, b in zip(x, center)))
            logit = log_mass - 0.5*(distance/width)
            require(log_mass == -math.inf or math.isfinite(logit), "SCALAR_LOGIT_RANGE")
            logits.append(logit)
        maximum = max(logits)
        values = [math.exp(logit-maximum) for logit in logits]
        total = real(math.fsum(values))
        require(total > 0, "SCALAR_GATE_TOTAL")
        p = [real(value/total) for value in values]
        require(all(x >= 0 for x in p) and abs(math.fsum(p)-1) <= 1e-12, "SCALAR_GATE_NORMALIZATION")
        output.append(p)
    return width, output


def scalar_query(base, query, include_z):
    width, gates = scalar_gates(base, query["t"], query["x"])
    centers, b = base["centers"], base["readout"]
    k, d, v = len(b), len(centers[0]), len(b[0])
    output = {"probabilities": []}
    if include_z:
        output["probability_z"] = []
    for p in gates:
        values = [real(math.fsum(p[j]*b[j][o] for j in range(k))) for o in range(v)]
        require(min(values) > 0, "SCALAR_PROBABILITY_DOMAIN")
        output["probabilities"].append(values)
        if include_z:
            center = [math.fsum(p[j]*centers[j][i] for j in range(k)) for i in range(d)]
            z = [[real(base["sigma"]/width * math.fsum(
                p[j]*(b[j][o]-values[o])*(centers[j][i]-center[i]) for j in range(k)))
                  for i in range(d)] for o in range(v)]
            output["probability_z"].append(z)
    return output


def point_check(actual, expected):
    fields(actual, set(expected), "POINT_VALUE_KEYS")
    comparisons, maximum = 0, 0.0

    def visit(a, b):
        nonlocal comparisons, maximum
        if type(b) is list:
            require(type(a) is list and len(a) == len(b), "POINT_VALUE_SHAPE")
            for x, y in zip(a, b):
                visit(x, y)
        else:
            x, y = real(a), real(b)
            difference = abs(x-y)
            require(difference <= PROFILE["point_absolute_tolerance"] +
                    PROFILE["point_relative_tolerance"]*max(abs(x), abs(y)), "POINT_VALUE_MISMATCH")
            comparisons += 1
            maximum = max(maximum, difference)
    for name in expected:
        visit(actual[name], expected[name])
    return {"status": "verified", "scalar_values_compared": comparisons, "maximum_absolute_error": maximum,
            "absolute_tolerance": PROFILE["point_absolute_tolerance"],
            "relative_tolerance": PROFILE["point_relative_tolerance"],
            "scope": "declared query points under independent stdlib scalar evaluation"}


def packet_values(packet, manifest, ctx, shard=None):
    names = {"parent_internal_sha256", "dataset_sha256", "partition_sha256", "sample_rows",
             "total_weight", "values"}
    if shard is not None:
        names |= {"shard_id", "ordered_row_contents_sha256", "report"}
    fields(packet, names, "COUNT_PACKET_FIELDS")
    require(packet["parent_internal_sha256"] == ctx["parent_internal_sha256"]
            and packet["dataset_sha256"] == manifest["bindings"]["dataset"]
            and packet["partition_sha256"] == manifest["bindings"]["partition"], "COUNT_PACKET_BINDING")
    rows = len(ctx["rows"]) if shard is None else len(shard["ordered_sample_ids"])
    require(integer(packet["sample_rows"], 1, 256) == rows, "COUNT_PACKET_ROWS")
    if shard is not None:
        require(packet["shard_id"] == shard["shard_id"]
                and packet["ordered_row_contents_sha256"] == shard["ordered_row_contents_sha256"],
                "COUNT_PACKET_SHARD_BINDING")
    require(real(packet["total_weight"]) >= 0, "COUNT_PACKET_WEIGHT")
    values = matrix(packet["values"], ctx["k"], ctx["v"], max_rows=64, max_columns=32)
    require(all(x >= 0 for row in values for x in row), "COUNT_PACKET_NEGATIVE")
    return values


def interval_record(intervals):
    return [[[str(lo), str(hi)] for lo, hi in row] for row in intervals]


def count_recompute(result, manifest, ctx, arithmetic):
    k, v, rows = ctx["k"], ctx["v"], ctx["rows"]
    raw_packets = result["per_shard_counts"]
    require(type(raw_packets) is list and len(raw_packets) == len(ctx["shards"]), "SHARD_RESULT_COUNT")
    packet_matrices = [packet_values(packet, manifest, ctx, shard)
                       for packet, shard in zip(raw_packets, ctx["shards"])]
    global_values = packet_values(result["global_counts"], manifest, ctx)
    _, gates = scalar_gates(ctx["base"], 0.0, [row["x"] for row in rows])
    gate_by_id = dict(zip((row["sample_id"] for row in rows), gates))
    weight = arithmetic.total(arithmetic.f(row["weight"]) for row in rows)
    b = [[arithmetic.f(x) for x in row] for row in ctx["base"]["readout"]]
    global_intervals = [[(0, 0) for _ in range(v)] for _ in range(k)]
    accumulated_errors = [[Fraction() for _ in range(v)] for _ in range(k)]
    shard_records, maximum, l1 = [], Fraction(), Fraction()
    atol, rtol = (Fraction(str(PROFILE[key])) for key in
                  ("count_normalized_absolute_tolerance", "count_normalized_relative_tolerance"))

    def difference_bound(pair, saved):
        low, high = arithmetic.interval_fractions(pair)
        error = max(abs(arithmetic.sub(saved, low)), abs(arithmetic.sub(saved, high)))
        limit = arithmetic.add(atol, arithmetic.mul(rtol, max(abs(saved), high)))
        require(error <= limit, "COUNT_SOURCE_NORMALIZED_ITEM_ERROR")
        return error

    for shard, packet, values in zip(ctx["shards"], raw_packets, packet_matrices):
        intervals = [[(0, 0) for _ in range(v)] for _ in range(k)]
        shard_weight = arithmetic.total(arithmetic.f(ctx["row_by_id"][sample]["weight"])
                                        for sample in shard["ordered_sample_ids"])
        for sample in shard["ordered_sample_ids"]:
            row = ctx["row_by_id"][sample]
            products = [arithmetic.mul(arithmetic.f(g), b[j][row["label"]])
                        for j, g in enumerate(gate_by_id[sample])]
            denominator = arithmetic.total(products)
            require(denominator > 0, "REFERENCE_LIKELIHOOD_NOT_POSITIVE")
            alpha = arithmetic.div(arithmetic.f(row["weight"]), weight) if weight else Fraction()
            for j, product in enumerate(products):
                responsibility = arithmetic.div(product, denominator)
                contribution = arithmetic.mul(alpha, responsibility)
                interval = arithmetic.outward_unit(contribution)
                column = row["label"]
                intervals[j][column] = arithmetic.interval_add(intervals[j][column], interval)
        observed_weight = arithmetic.f(packet["total_weight"])
        if not weight:
            require(observed_weight == 0 and all(x == 0 for row in values for x in row), "ZERO_WEIGHT_NONZERO_COUNTS")
        else:
            error = abs(arithmetic.div(arithmetic.sub(observed_weight, shard_weight), weight))
            require(error <= atol + rtol, "SHARD_WEIGHT_TOTAL_MISMATCH")
        shard_maximum, shard_l1 = Fraction(), Fraction()
        for j in range(k):
            for o in range(v):
                saved = arithmetic.div(arithmetic.f(values[j][o]), weight) if weight else Fraction()
                error = difference_bound(intervals[j][o], saved)
                shard_maximum, shard_l1 = max(shard_maximum, error), arithmetic.add(shard_l1, error)
                accumulated_errors[j][o] = arithmetic.add(accumulated_errors[j][o], error)
                global_intervals[j][o] = arithmetic.interval_add(global_intervals[j][o], intervals[j][o])
        shard_records.append({"shard_id": shard["shard_id"], "normalized_count_intervals": interval_record(intervals),
                              "maximum_item_error_bound": rational_record(shard_maximum),
                              "l1_error_bound": rational_record(shard_l1)})
    exact_global_weight = arithmetic.f(result["global_counts"]["total_weight"])
    if not weight:
        require(exact_global_weight == 0 and all(x == 0 for row in global_values for x in row),
                "GLOBAL_ZERO_WEIGHT_NONZERO_COUNTS")
    else:
        require(abs(arithmetic.div(exact_global_weight-weight, weight)) <= atol + rtol,
                "GLOBAL_WEIGHT_TOTAL_MISMATCH")
    aggregation_l1 = Fraction()
    for j in range(k):
        for o in range(v):
            current = Fraction()
            exact_sum = Fraction()
            for values in packet_matrices:
                value = arithmetic.f(values[j][o])
                exact_sum = arithmetic.add(exact_sum, value)
                current = arithmetic.f(arithmetic.rne(arithmetic.add(current, value)))
            raw = arithmetic.f(global_values[j][o])
            require(current == raw, "GLOBAL_RAW_MERGE_OPERATION_ORDER")
            saved = arithmetic.div(raw, weight) if weight else Fraction()
            direct_error = difference_bound(global_intervals[j][o], saved)
            aggregation = arithmetic.div(abs(raw-exact_sum), weight) if weight else Fraction()
            error = arithmetic.add(accumulated_errors[j][o], aggregation)
            error = max(error, direct_error)
            high = arithmetic.interval_fractions(global_intervals[j][o])[1]
            require(error <= atol + rtol*max(abs(saved), high), "GLOBAL_COUNT_ERROR_PROPAGATION")
            maximum, l1 = max(maximum, error), arithmetic.add(l1, error)
            aggregation_l1 = arithmetic.add(aggregation_l1, aggregation)
    require(l1 <= Fraction(str(PROFILE["count_normalized_l1_tolerance"])), "GLOBAL_COUNT_L1_ERROR")
    if weight:
        observed_mass = arithmetic.total(arithmetic.f(x) for row in global_values for x in row)
        require(abs(arithmetic.div(observed_mass, weight)-1) <=
                Fraction(str(PROFILE["count_normalized_l1_tolerance"])), "GLOBAL_COUNT_MASS")
    gate_record = [{"sample_id": row["sample_id"], "gates": p} for row, p in zip(rows, gates)]
    return global_values, weight, {"status": "recomputed-from-all-bound-rows",
        "source_authenticated": False, "external_encoder_verified": False,
        "reference_gate_scope": "actual independent math.exp binary64 gates; exact interpretation thereafter",
        "reference_gate_rows": gate_record, "reference_gates_sha256": sha(canonical(gate_record)),
        "normalized_interval_denominator": str(1 << PROFILE["reference_dyadic_bits"]),
        "shards": shard_records, "global_normalized_count_intervals": interval_record(global_intervals),
        "exact_global_raw_weight": rational_record(weight), "maximum_item_error_bound": rational_record(maximum),
        "global_l1_error_bound": rational_record(l1), "aggregation_l1_error": rational_record(aggregation_l1),
        "complete_partition_coverage": True, "same_parent_for_all_shards": True,
        "training_rows_recomputed": len(rows), "gaussian_feature_rows": len(rows),
        "responsibility_rows": len(rows), "reference_count_contributions": len(rows)*k,
        "ideal_gaussian_exp_interval_proof": False, "producer_diagnostics_used_as_proof": False}


def verify_science(result, manifest, ctx, arithmetic):
    parent, candidate = same_basis(ctx["wrapper"], result["field"])
    base = candidate["base_field"]
    include_z = manifest["output_semantics"] == "raw_probability_u_and_z_at_t_x"
    expected_points = scalar_query(base, ctx["query"], include_z)
    points = point_check(result["point_values"], expected_points)
    metrics = {"query": points, "query_feature_rows": len(ctx["query"]["x"]),
               "query_z_computed": include_z}
    if manifest["task_kind"] == "FieldEvaluate":
        require(canonical(candidate) == canonical(parent), "EVALUATE_FIELD_CHANGED")
        metrics.update(count_source_consistency="not-applicable",
                       reference_training_bound="not-applicable", coefficient_retention="not-applicable")
        return metrics
    values, weight, counts = count_recompute(result, manifest, ctx, arithmetic)
    b0, b1 = parent["base_field"]["readout"], base["readout"]
    report = result["update_report"]
    require(type(report) is dict and "row_totals" in report, "UPDATE_REPORT_REQUIRED")
    update = check_saved_count_update(b0, b1, values, manifest["retention"], report["row_totals"], arithmetic)
    require(integer(report["globally_zero_count_rows"], 0, ctx["k"]) ==
            update["globally_zero_count_rows"], "ZERO_ROW_REPORT_MISMATCH")
    gamma, retention = coefficient_retention(b0, b1, arithmetic)
    require(gamma >= rational(manifest["required_floor"]), "REQUIRED_RETENTION_FLOOR_NOT_MET")
    if not weight:
        require(canonical(candidate) == canonical(parent), "ZERO_WEIGHT_UPDATE_NOT_IDENTITY")
    metrics.update(count_source_consistency=counts, saved_producer_count_update=update,
        coefficient_retention=retention,
        reference_training_bound="not-implemented-stage1" if weight else "noop-undefined-mean",
        normalized_decoder_nll_gate_passed=False, observed_training_nll_recomputed=False,
        reference_intervals_do_not_define_producer_update_envelope=True)
    return metrics
