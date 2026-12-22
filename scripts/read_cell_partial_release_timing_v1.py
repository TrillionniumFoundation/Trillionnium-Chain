#!/usr/bin/env python3
"""Read exclusive timing stages from the original partial-release observer.

This reads the normalized historical JSON summary, not native process logs.
The exact observer source is checked because complete_readback_ns is a
cumulative milestone, whereas admission_and_compute_ns is a separate interval.
Reading consistent evidence does not qualify WAN, model efficacy, or TPS.
"""

from __future__ import annotations

import argparse
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import sys
from typing import Any


SCHEMA = "trnm-bep52-complementary-partial-release-observer-v1"
OBSERVER_SHA256 = "e0193018f3db7c2af875d6f7b4197b36b907c7819c6fe1410b55a433fe83f031"
MAX_INPUT_BYTES = 8 * 1024 * 1024
NANOSECONDS = Decimal(1_000_000_000)
MAX_UNSIGNED = (1 << 64) - 1
PHASES = ("empty_consumer_cas", "warm_consumer_cas")
WIRE_FIELDS = (
    "connections", "received_bytes", "sent_bytes", "received_messages", "sent_messages"
)


class EvidenceError(ValueError):
    """The supplied observation cannot support this reader's interpretation."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise EvidenceError(message)


def integer(value: Any, label: str, *, positive: bool = False) -> int:
    require(type(value) is int, f"{label}: expected an integer, not a boolean or decimal")
    require((1 if positive else 0) <= value <= MAX_UNSIGNED, f"{label}: out of range")
    return value


def number(value: Any, label: str) -> Decimal:
    require(type(value) in (int, Decimal), f"{label}: expected a finite JSON number")
    result = Decimal(value)
    require(result.is_finite(), f"{label}: nonfinite number")
    require(result.copy_abs() <= MAX_UNSIGNED, f"{label}: number exceeds reader range")
    return result


def boolean(value: Any, label: str) -> bool:
    require(type(value) is bool, f"{label}: expected boolean")
    return value


def object_value(value: Any, label: str) -> dict[str, Any]:
    require(type(value) is dict, f"{label}: expected object")
    return value


def list_value(value: Any, label: str) -> list[Any]:
    require(type(value) is list, f"{label}: expected array")
    return value


def no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_constant(value: str) -> None:
    raise EvidenceError(f"nonfinite JSON constant: {value}")


def decode(raw: bytes) -> dict[str, Any]:
    require(len(raw) <= MAX_INPUT_BYTES, "observation exceeds reader byte limit")
    try:
        value = json.loads(
            raw.decode("utf-8"), parse_float=Decimal,
            parse_constant=reject_constant, object_pairs_hook=no_duplicates,
        )
    except (UnicodeError, json.JSONDecodeError, ValueError, InvalidOperation, RecursionError) as error:
        raise EvidenceError(f"invalid UTF-8 JSON: {error}") from error
    return object_value(value, "observation")


def wall_nanoseconds(phase: dict[str, Any]) -> int:
    seconds = number(phase["wall_seconds"], "wall_seconds")
    require(seconds > 0, "wall interval must be positive")
    # Decimal arithmetic uses a context precision. Inspect its exact coefficient
    # instead so a tiny, nonzero sub-nanosecond suffix cannot round away.
    representation = seconds.as_tuple()
    digits = list(representation.digits)
    power = representation.exponent + 9
    while digits[-1] == 0:
        digits.pop()
        power += 1
    require(power >= 0, "wall_seconds loses nanosecond precision")
    require(len(digits) + power <= len(str(MAX_UNSIGNED)), "wall interval exceeds reader range")
    coefficient = 0
    for digit in digits:
        coefficient = coefficient * 10 + digit
    result = coefficient * 10**power
    require(result <= MAX_UNSIGNED, "wall interval exceeds reader range")
    if "wall_ns" in phase:
        require(integer(phase["wall_ns"], "wall_ns", positive=True) == result,
                "wall_ns and wall_seconds disagree")
    return result


def read_phase(phase: dict[str, Any], case: dict[str, Any]) -> dict[str, Any]:
    name = phase["phase"]
    require(name in PHASES, "unknown phase")
    status = phase["status"]
    require(status in ("pass", "fail"), "unknown phase outcome")
    wall_ns = wall_nanoseconds(phase)
    wire = object_value(phase["wire_delta"], "wire_delta")
    counts = {key: integer(wire[key], f"wire_delta.{key}") for key in WIRE_FIELDS}
    result: dict[str, Any] = {
        "phase": name, "status": status, "wall_ns": wall_ns,
        "wire_delta": counts, "exclusive_stage_ns": None,
        "complete_release_goodput_MiB_per_second": None,
    }
    if status == "fail":
        result["error"] = phase.get("error")
        require(phase.get("complete_release_goodput_MiB_s") is None,
                "failed phase cannot supply successful complete-release goodput")
        return result
    if name == "warm_consumer_cas":
        # This exact observer returns failure when its successful warm phase
        # opens a connection or sends/receives bytes. This does not impose a
        # zero-network contract on other cache or repair workloads.
        require(all(counts[key] == 0 for key in ("connections", "received_bytes", "sent_bytes")),
                "successful warm phase contradicts the original observer's network assertions")
    details = object_value(phase["details"], "successful phase details")
    compute = object_value(details["typed_computation"], "typed_computation")
    acquire = integer(details["acquisition_ns"], "acquisition_ns")
    complete = integer(details["complete_readback_ns"], "complete_readback_ns")
    admit = integer(compute["admission_ns"], "admission_ns")
    admit_compute = integer(compute["admission_and_compute_ns"], "admission_and_compute_ns")
    require(acquire <= complete, "cumulative readback precedes acquisition")
    require(admit <= admit_compute, "admission exceeds enclosing computation interval")
    require(complete + admit_compute <= wall_ns, "stage intervals exceed observed phase wall time")
    payload = integer(case["complete_release_payload_bytes"], "release payload", positive=True)
    members = integer(case["complete_release_members"], "release members", positive=True)
    require(integer(details["verified_release_bytes"], "verified bytes", positive=True) == payload,
            "verified byte count differs from complete release")
    require(integer(details["verified_release_members"], "verified members", positive=True) == members,
            "verified member count differs from complete release")
    require(integer(compute["all_elements_checked"], "checked elements", positive=True)
            == integer(compute["output_elements"], "output elements", positive=True),
            "computation element counts disagree")
    result["exclusive_stage_ns"] = {
        "acquisition": acquire,
        "complete_readback_after_acquisition": complete - acquire,
        "typed_admission": admit,
        "typed_compute_after_admission": admit_compute - admit,
        "other_observer_work": wall_ns - complete - admit_compute,
    }
    rate = Decimal(payload) * NANOSECONDS / Decimal(wall_ns) / Decimal(1 << 20)
    declared = number(phase["complete_release_goodput_MiB_s"], "declared goodput")
    require(abs(rate - declared) <= max(Decimal("1e-12"), abs(rate) * Decimal("1e-12")),
            "declared goodput disagrees with observed payload and wall interval")
    result["complete_release_goodput_MiB_per_second"] = str(rate)
    return result


def analyze(raw: bytes, observer_source: bytes) -> dict[str, Any]:
    require(hashlib.sha256(observer_source).hexdigest() == OBSERVER_SHA256,
            "observer source is outside this timing interpretation; review its timer semantics")
    doc = decode(raw)
    try:
        registration = object_value(doc["preregistration"], "preregistration")
        require(registration["schema"] == SCHEMA, "unsupported observation schema")
        require(boolean(registration["qualification"], "qualification") is False,
                "this observer cannot claim qualification")
        cohorts = integer(registration["cohorts"], "cohorts", positive=True)
        require(cohorts <= 1000, "cohort roster exceeds reader limit")
        payloads = list_value(registration["payloads"], "payloads")
        require(0 < len(payloads) <= 1000, "payload roster exceeds reader limit")
        payloads = [integer(p, "payload", positive=True) for p in payloads]
        require(len(set(payloads)) == len(payloads), "duplicate payload roster")
        require(cohorts * len(payloads) <= 10000, "case roster exceeds reader limit")
        expected = {(cohort, payload) for cohort in range(cohorts) for payload in payloads}
        require(integer(registration["planned_cases"], "planned_cases") == len(expected),
                "planned case count disagrees with roster")
        require(integer(registration["planned_phases"], "planned_phases") == 2 * len(expected),
                "planned phase count disagrees with roster")
        deadline_s = integer(registration["case_deadline_seconds"], "case deadline", positive=True)
        require(cohorts == 3 and payloads == [8 * 1024 * 1024 + 252, 16 * 1024 * 1024 + 252]
                and deadline_s == 120
                and integer(registration["window"], "request window") == 16
                and integer(registration["peers_per_tensor"], "peers per tensor") == 2,
                "registration differs from the exact observer's fixed workload")
        cases = list_value(doc["cases"], "cases")
        require(integer(doc["case_count"], "case_count") == len(cases) == len(expected),
                "case count differs from fixed planned roster")
        require(integer(doc["phase_count"], "phase_count") == 2 * len(cases),
                "phase count differs from fixed planned roster")
        seen: set[tuple[int, int]] = set()
        results = []
        warm_zero = True
        for case_value in cases:
            case = object_value(case_value, "case")
            identity = (integer(case["cohort"], "cohort"),
                        integer(case["tensor_payload_bytes"], "tensor payload", positive=True))
            require(identity in expected and identity not in seen, "duplicate or unplanned case identity")
            seen.add(identity)
            require(integer(case["deadline_seconds"], "case deadline", positive=True) == deadline_s,
                    "case changed original deadline")
            phases = list_value(case["phases"], "phases")
            require(len(phases) == 2, "case must retain both phase outcomes")
            phase_results = [read_phase(object_value(p, "phase"), case) for p in phases]
            require(tuple(p["phase"] for p in phase_results) == PHASES,
                    "phase identities/order differ from original cold-then-warm observation")
            warm_zero &= all(value == 0 for value in phase_results[1]["wire_delta"].values())
            wall_sum = sum(p["wall_ns"] for p in phase_results)
            if all(p["status"] == "pass" for p in phase_results):
                require(wall_sum <= deadline_s * int(NANOSECONDS),
                        "successful phases exceed their shared original case deadline")
            results.append({
                "cohort": identity[0], "tensor_payload_bytes": identity[1],
                "complete_release_payload_bytes": integer(case["complete_release_payload_bytes"],
                                                           "release payload", positive=True),
                "complete_release_chunk_references": integer(case["complete_release_chunk_references"],
                                                               "chunk references", positive=True),
                "deadline_seconds": deadline_s,
                "phase_wall_sum_ns": wall_sum,
                "phases": phase_results,
            })
        require(seen == expected, "planned case is missing")
        if "all_warm_network_deltas_zero" in doc:
            require(boolean(doc["all_warm_network_deltas_zero"], "reported warm network flag") == warm_zero,
                    "reported warm network flag contradicts actual counters")
        completed = object_value(doc["completed"], "completed")
        require(completed["event"] == "completed", "observation has no terminal completion record")
        require(integer(completed["cases"], "completed cases") == len(cases),
                "completion count disagrees with retained cases")
        reported_all_pass = boolean(completed["all_pass"], "completed.all_pass")
        if reported_all_pass:
            require(all(p["status"] == "pass" for case in results for p in case["phases"]),
                    "completion claims success despite a failed phase")
        return {
            "schema": "trnm-cell-partial-release-exclusive-timing-readback-v1",
            "input_sha256": hashlib.sha256(raw).hexdigest(),
            "observer_source_sha256": OBSERVER_SHA256,
            "evidence_kind": "historical_normalized_summary_reanalysis_not_native_execution",
            "qualification": False,
            "reported_completed_all_pass": reported_all_pass,
            "retained_cases": len(results), "retained_phases": 2 * len(results),
            "observed_all_warm_network_deltas_zero": warm_zero,
            "metric": "complete declared release bytes per full synthetic phase wall interval",
            "timing_semantics": {
                "acquisition_ns": "cumulative from phase start",
                "complete_readback_ns": "cumulative from same phase start; includes acquisition",
                "admission_ns": "cumulative from separate compute start",
                "admission_and_compute_ns": "enclosing interval from separate compute start",
            },
            "limits": [
                "No current-source native rerun, independent operator, WAN or durable DA qualification.",
                "Logical verified bytes and protocol counters are not physical disk/TCP-IP bytes.",
                "Cold consumer CAS does not establish cold source disks or cold OS pages.",
                "Warm zero-network is an observation, not a universal cache or repair requirement.",
                "No blockchain TPS, useful learning throughput, model quality, CURRENT or FinalUse result.",
                "The normalized summary cannot authenticate native origin or prove unrecorded intervals.",
                "Setup not_completed records without measured wall intervals are outside this reader's input profile.",
            ],
            "cases": results,
        }
    except (KeyError, InvalidOperation) as error:
        raise EvidenceError(f"incomplete or invalid observation field: {error}") from error


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--observer-source", type=Path, required=True)
    args = parser.parse_args()
    try:
        require(args.summary.stat().st_size <= MAX_INPUT_BYTES, "observation exceeds reader byte limit")
        require(args.observer_source.stat().st_size <= MAX_INPUT_BYTES,
                "observer source exceeds reader byte limit")
        result = analyze(args.summary.read_bytes(), args.observer_source.read_bytes())
    except (OSError, EvidenceError) as error:
        print(json.dumps({"readback": "REFUSED", "error": str(error), "qualification": False}), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
