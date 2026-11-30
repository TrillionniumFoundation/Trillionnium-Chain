"""Relate the existing PFT statistics and candidate to supplied feature/target rows.

This independent stdlib reader opens no model, teacher, final-test set or network.
An independently pinned raw bundle supplies the numerical rows; neither the pin
nor this relation authenticates their provenance, consent, feature execution or
usefulness. Existing candidate and normal-equation namespaces remain unchanged.
"""
from __future__ import annotations

import argparse
import decimal
import json
import math
from pathlib import Path
import re
import sys

import pft_candidate_readback as identity
import pft_normal_equation_readback as normal

RAW_SCHEMA = "trnm-pft-raw-feature-target-shards-v1"
EXPECTED_SCHEMA = "trnm-pft-raw-statistics-expectations-v1"
REPORT_SCHEMA = "trnm-pft-raw-statistics-readback-v1"
PROFILE_SCHEMA = "trnm-pft-raw-statistics-profile-v1"
MAX_RAW_BYTES = 64 * 1024 * 1024
MAX_RAW_NUMERIC_ELEMENTS = 4_500_000
MAX_MULTIPLY_TERMS = 32_000_000
UNIT_ROUNDOFF = 2.0**-53
PROTOCOL = {
    "schema": PROFILE_SCHEMA,
    "model_family": identity.MODEL_FAMILY,
    "normal_equation_protocol_sha256": normal.PROTOCOL_SHA256,
    "input_numbers": "binary64-normal-or-zero",
    "reference_dot": "binary64-rounded-products-math-fsum",
    "comparison_bound": "outward-gamma-(2*n+4)-times-sum-absolute-rounded-products",
    "unit_roundoff": UNIT_ROUNDOFF,
    "max_raw_bytes": MAX_RAW_BYTES,
    "max_raw_numeric_elements": MAX_RAW_NUMERIC_ELEMENTS,
    "max_multiply_terms": MAX_MULTIPLY_TERMS,
    "max_shards": normal.MAX_PACKETS,
    "max_samples_per_shard": normal.MAX_PACKET_SAMPLES,
    "max_total_samples": normal.MAX_TOTAL_SAMPLES,
    "raw_rows_authenticate_provenance": False,
    "raw_rows_authorize_training_or_payment": False,
}
# The fixed profile file and its independently retained expectations bind these
# limits and numerical rules. A new profile requires a new namespace.
PROTOCOL_SHA256 = "4696492b296826750d874b20f5bbe77023ecb3f0440a96918e232fbabeb51600"


def _require(condition, code):
    identity.require(condition, "PFT_RAW_" + code)


def decode(raw, maximum):
    """Keep duplicate keys and overflowing/zero-underflowing literals invalid."""
    _require(type(raw) is bytes and len(raw) <= maximum, "BYTE_LIMIT")

    def pairs(items):
        output = {}
        for key, value in items:
            _require(key not in output, "DUPLICATE_KEY")
            output[key] = value
        return output

    def floating(token):
        value = float(token)
        _require(math.isfinite(value), "NONFINITE_JSON")
        _require(value != 0.0 or decimal.Decimal(token).is_zero(), "ZERO_UNDERFLOW_JSON")
        return value

    def constant(_):
        raise ValueError("PFT_RAW_NONFINITE_JSON")

    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_float=floating,
                          parse_constant=constant)
    except (UnicodeError, RecursionError) as error:
        raise ValueError("PFT_RAW_JSON") from error


def _dot(left, right):
    """A finite comparison profile with no fixed absolute acceptance floor.

    The allowance covers ordinary binary64 reduction-order differences. It does
    not equate BLAS, FMA and this reference bit for bit. A zero absolute-product
    sum has an exact zero allowance, preventing arbitrary nonzero statistics
    from passing near zero. Unsupported underflow/overflow refuses the input.
    """
    products = [normal.multiplied(a, b) for a, b in zip(left, right)]
    reference = normal.summed(products)
    magnitude = normal.summed(abs(value) for value in products)
    if magnitude == 0.0:
        return reference, 0.0, 0.0
    factor = (2 * len(products) + 4) * UNIT_ROUNDOFF
    _require(0.0 < factor < 1.0, "ROUNDING_RANGE")
    gamma = math.nextafter(factor / (1.0 - factor), math.inf)
    upper_magnitude = normal.normal(math.nextafter(magnitude, math.inf))
    bound = normal.normal(math.nextafter(normal.multiplied(gamma, upper_magnitude), math.inf))
    return reference, magnitude, bound


def _raw_shards(raw, expected_pin, candidate, packets):
    _require(type(raw) is bytes and len(raw) <= MAX_RAW_BYTES, "BYTE_LIMIT")
    _require(identity.sha(raw) == identity.hex_digest(expected_pin), "BUNDLE_PIN")
    supplied = decode(raw, MAX_RAW_BYTES)
    identity.fields(supplied, {"schema", "contract_sha256", "feature_program_sha256",
                               "normalization_sha256", "time_semantics_sha256", "shards"},
                    "PFT_RAW_FIELDS")
    _require(supplied["schema"] == RAW_SCHEMA, "SCHEMA")
    contract = candidate["contract"]
    _require(supplied["contract_sha256"] == candidate["contract_sha256"], "CONTRACT")
    for field in ("feature_program_sha256", "normalization_sha256", "time_semantics_sha256"):
        _require(supplied[field] == contract[field], "FEATURE_CONTRACT")
    shards = supplied["shards"]
    _require(type(shards) is list and 1 <= len(shards) <= normal.MAX_PACKETS, "SHARD_LIMIT")
    bodies = {packet["body"]["batch_id"]: packet["body"] for packet in packets}
    _require(len(shards) == len(bodies), "INCOMPLETE_HEAD")
    dimension, outputs = candidate["weight_shape"]
    seen, total, elements, terms, checked = set(), 0, 0, 0, []
    dots_per_row = dimension * (dimension + 1) // 2 + dimension * outputs + outputs * (outputs + 1) // 2
    for shard in shards:
        identity.fields(shard, {"batch_id", "source_sha256", "sample_ids", "features", "targets"},
                        "PFT_RAW_SHARD_FIELDS")
        batch_id = shard["batch_id"]
        _require(type(batch_id) is str and batch_id in bodies and batch_id not in seen, "BATCH_ID")
        seen.add(batch_id)
        body = bodies[batch_id]
        _require(shard["source_sha256"] == body["source_sha256"], "SOURCE_LABEL")
        _require(shard["sample_ids"] == body["sample_ids"], "SAMPLE_IDENTITIES_OR_ORDER")
        count = body["count"]
        total += count
        elements += count * (dimension + outputs)
        terms += count * dots_per_row
        _require(total <= normal.MAX_TOTAL_SAMPLES, "SAMPLE_LIMIT")
        _require(elements <= MAX_RAW_NUMERIC_ELEMENTS, "NUMERIC_ELEMENT_LIMIT")
        _require(terms <= MAX_MULTIPLY_TERMS, "MULTIPLY_TERM_LIMIT")
        features = normal.matrix(shard["features"], count, dimension)
        targets = normal.matrix(shard["targets"], count, outputs)
        checked.append((batch_id, body, list(zip(*features)), list(zip(*targets))))
    _require(seen == set(bodies) and total == candidate["count"], "INCOMPLETE_HEAD")
    checked.sort(key=lambda entry: entry[0])
    return checked, total, elements, terms


def verify_raw_statistics(candidate_raw, contributions_raw, raw_shards_raw, expected):
    """Check one existing PFT candidate and every retained statistics packet.

    ``expected`` must come from a separately retained policy/input owner. The
    reader never derives an admission pin from the submitted material. Matching
    source labels are only a relation between statements, not source identity.
    """
    identity.fields(expected, {"schema", "protocol_sha256", "normal_equations", "raw_shards_sha256"},
                    "PFT_RAW_EXPECTED_FIELDS")
    _require(expected["schema"] == EXPECTED_SCHEMA and expected["protocol_sha256"] == PROTOCOL_SHA256,
             "EXPECTED_PROFILE")
    _require(identity.sha(identity.canonical(PROTOCOL)) == PROTOCOL_SHA256, "IMPLEMENTATION_PROFILE")
    _require(sys.float_info.radix == 2 and sys.float_info.mant_dig == 53
             and sys.float_info.max_exp == 1024 and sys.float_info.min_exp == -1021, "BINARY64_PLATFORM")
    _require(type(raw_shards_raw) is bytes and len(raw_shards_raw) <= MAX_RAW_BYTES, "BYTE_LIMIT")
    candidate = decode(candidate_raw, identity.MAX_BYTES)
    packets = decode(contributions_raw, normal.MAX_BUNDLE_BYTES)
    equations = normal.verify_normal_equations(candidate_raw, contributions_raw, expected["normal_equations"])
    shards, samples, elements, terms = _raw_shards(raw_shards_raw, expected["raw_shards_sha256"], candidate, packets)
    results = {name: {"entries_checked": 0, "mismatched_entries": 0, "max_scaled_difference": 0.0}
               for name in ("gram", "rhs", "yty")}
    computed_dots = 0
    for _, body, features, targets in shards:
        for name, left, right, symmetric in (("gram", features, features, True),
                                           ("rhs", features, targets, False),
                                           ("yty", targets, targets, True)):
            observed = results[name]
            for i, column in enumerate(left):
                for j in range(i if symmetric else 0, len(right)):
                    reference, magnitude, bound = _dot(column, right[j])
                    computed_dots += 1
                    coordinates = ((i, j), (j, i)) if symmetric and i != j else ((i, j),)
                    for row, col in coordinates:
                        difference = abs(normal.normal(body[name][row][col] - reference))
                        # No division by a zero norm, and no absolute epsilon.
                        scaled = difference / magnitude if magnitude else (0.0 if difference == 0.0 else None)
                        observed["entries_checked"] += 1
                        observed["mismatched_entries"] += int(difference > bound)
                        if scaled is None:
                            observed["zero_reference_mismatch"] = True
                        else:
                            _require(math.isfinite(scaled), "COMPARISON_RANGE")
                            observed["max_scaled_difference"] = max(observed["max_scaled_difference"], scaled)
    consistent = not any(item["mismatched_entries"] for item in results.values())
    joint = consistent and equations["normal_equations_consistent_with_supplied_bound_statistics"]
    return dict(schema=REPORT_SCHEMA, protocol_sha256=PROTOCOL_SHA256,
                scope="same PFT candidate related to supplied pinned numerical feature and target rows only",
                status="CONSISTENT_WITH_SUPPLIED_RAW_STATISTICS" if joint else "INCONSISTENT_WITH_SUPPLIED_RAW_STATISTICS",
                model_family=identity.MODEL_FAMILY, candidate_sha256=equations["candidate_sha256"],
                contract_sha256=equations["contract_sha256"], head=equations["head"],
                weight_sha256=equations["weight_sha256"], contributions_sha256=equations["contributions_sha256"],
                raw_shards_sha256=expected["raw_shards_sha256"], supplied_shards=len(shards),
                supplied_samples=samples, supplied_numeric_elements=elements,
                work_budget_scope="raw statistics dot products only; existing candidate and normal-equation checks are separate",
                multiply_terms=terms, dot_products_computed=computed_dots,
                matrix_comparisons=results, numerical_statistics_match_supplied_rows=consistent,
                same_candidate_relation_and_normal_equations_verified=joint,
                normal_equations=equations,
                **dict.fromkeys(normal.FALSE_CLAIMS, False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("candidate", "contributions", "raw_shards", "expectations", "receipt"):
        parser.add_argument(name)
    args = parser.parse_args()
    with Path(args.receipt).open("xb") as destination:
        observed = {}
        try:
            inputs = {}
            for name, limit in (("candidate", identity.MAX_BYTES), ("contributions", normal.MAX_BUNDLE_BYTES),
                                ("raw_shards", MAX_RAW_BYTES), ("expectations", 16384)):
                inputs[name] = identity.read_bounded(getattr(args, name), limit)
                observed[name + "_sha256"] = identity.sha(inputs[name])
            report = verify_raw_statistics(inputs["candidate"], inputs["contributions"], inputs["raw_shards"],
                                           decode(inputs["expectations"], 16384))
        except Exception as error:
            code = str(error)
            if not re.fullmatch("(?:NEQ|PFT)_[A-Z0-9_]+", code):
                code = "PFT_RAW_INPUT_OR_NUMERIC_EXCEPTION"
            report = dict(schema=REPORT_SCHEMA, protocol_sha256=PROTOCOL_SHA256,
                          scope="same PFT candidate related to supplied pinned numerical feature and target rows only",
                          status="REFUSED_INPUT_OR_NUMERIC_RANGE", error_type=type(error).__name__, error_code=code,
                          observed_input_sha256=observed, same_candidate_relation_and_normal_equations_verified=False,
                          **dict.fromkeys(normal.FALSE_CLAIMS, False))
        destination.write(identity.canonical(report) + b"\n")
        destination.flush()
    print(identity.canonical(report).decode())
    return 0 if report["same_candidate_relation_and_normal_equations_verified"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
