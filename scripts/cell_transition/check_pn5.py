#!/usr/bin/env python3
"""Read-only PN5 declaration and timing checks. No output grants qualification."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pon_wan_evidence as W
from pon_decentralization_audit import canonical_sha256

REQUIRED_REFS = {"joint_pn1_pn4", "tested_assumptions", "signed_preregistration",
                 "custody_and_hosting_review", "two_version_storage_plan"}
DISABLED = dict(pn5_accepted=False, independent_accepted=False, physical_wan_duration_verified=False,
                production_activation=False, launch_authorized=False, public_network_ready=False,
                references_authenticated=False, status="HOLD_NO_GO")
SIDECAR = "local-pn5-review-v1"


def array(values, name, limit=1_000_000):
    if type(values) is not list or len(values) > limit:
        raise ValueError(name)
    return values


def monitor_coverage(manifest, intervals, used_receipts):
    """Merge half-open monitoring intervals only. Node downtime is a separate measurement."""
    start, end = manifest["start_unix_ms"], manifest["end_unix_ms"]
    spans = {row["id"]: [] for row in manifest["operators"]}
    for row in array(intervals, "MONITOR_ROWS"):
        W.exact_keys(row, {"operator", "start_unix_ms", "end_unix_ms", "receipt_sha256"}, "MONITOR_FIELDS")
        op = W.v2_name(row["operator"], "MONITOR_ID")
        a = W.v2_integer(row["start_unix_ms"], "MONITOR_START", start)
        b = W.v2_integer(row["end_unix_ms"], "MONITOR_END", a+1)
        if b > end or op not in spans:
            raise ValueError("MONITOR_CONTEXT")
        unique_digest(row["receipt_sha256"], used_receipts, "MONITOR_RECEIPT")
        spans[op].append((a, b))
    reports = {}
    for op, times in sorted(spans.items()):
        merged = []
        for a, b in sorted(times):
            if merged and a <= merged[-1][1]:
                merged[-1][1] = max(b, merged[-1][1])
            else:
                merged.append([a, b])
        gaps, cursor = [], start
        for a, b in merged:
            if a > cursor:
                gaps.append([cursor, a])
            cursor = b
        if cursor < end:
            gaps.append([cursor, end])
        reports[op] = dict(gaps_unix_ms=gaps, covered_ms=sum(b-a for a, b in merged),
                           max_contiguous_ms=max((b-a for a, b in merged), default=0),
                           whole_campaign_covered=not gaps)
    return reports


def unique_digest(value, used, label):
    digest = W.digest(value, label)
    if digest in used:
        raise ValueError("DUPLICATE_" + label)
    used.add(digest)
    return digest


def pressure_check(manifest, windows, receipts, used_receipts):
    """Read separate historical 0/24/24 phases. All three results share each original deadline."""
    if len(array(windows, "PRESSURE_WINDOWS", 3)) != 3:
        raise ValueError("THREE_PRESSURE_WINDOWS_REQUIRED")
    used_ops = {row["operation_sha256"] for row in manifest["schedule"]}
    deadlines, rows, reports = {}, {}, []
    for index, (window, count) in enumerate(zip(windows, (0, 24, 24))):
        W.exact_keys(window, {"attackers", "start_unix_ms", "end_unix_ms", "operations"}, "PRESSURE_FIELDS")
        start = W.v2_integer(window["start_unix_ms"], "PRESSURE_START", 1)
        end = W.v2_integer(window["end_unix_ms"], "PRESSURE_END", 1)
        if end - start != 30_000 or W.v2_integer(window["attackers"], "ATTACKERS") != count:
            raise ValueError("PRESSURE_WINDOW_OR_LOAD")
        if len(array(window["operations"], "PRESSURE_OPERATIONS", 3)) != 3:
            raise ValueError("THREE_ORIGINAL_CONFIRMATIONS_REQUIRED")
        for operation in window["operations"]:
            unique_digest(operation, used_ops, "PRESSURE_OPERATION")
            deadlines[operation] = (index, start, end)
        reports.append(dict(attackers=count, scheduled=3, missing=3, timely=0, late=0, failed=0))
    for row in array(receipts, "PRESSURE_ROWS", 9):
        W.exact_keys(row, {"operation_sha256", "raw_receipt_sha256", "started_unix_ms", "terminal_unix_ms",
                          "outcome", "confirmed_depth"}, "PRESSURE_RECEIPT_FIELDS")
        ident = W.digest(row["operation_sha256"], "PRESSURE_OPERATION")
        if ident not in deadlines or ident in rows:
            raise ValueError("UNKNOWN_OR_DUPLICATE_PRESSURE_OBSERVATION")
        rows[ident] = row
        unique_digest(row["raw_receipt_sha256"], used_receipts, "PRESSURE_RECEIPT")
        index, start, end = deadlines[ident]
        at = W.v2_integer(row["started_unix_ms"], "PRESSURE_SEND", start)
        terminal = W.v2_integer(row["terminal_unix_ms"], "PRESSURE_TERMINAL", at)
        if row["outcome"] not in W.OUTCOMES:
            raise ValueError("PRESSURE_OUTCOME")
        depth = W.v2_integer(row["confirmed_depth"], "PRESSURE_DEPTH")
        result = reports[index]
        result["missing"] -= 1
        if row["outcome"] != "confirmed" or depth < 6:
            result["failed"] += 1
        elif terminal > end:
            result["late"] += 1
        else:
            result["timely"] += 1
    return reports


def simultaneous_triple(manifest, controls, hosting, eligible):
    operators = {op["id"]: op for op in manifest["operators"]}
    if type(hosting) is not dict or not hosting.keys() <= operators.keys():
        raise ValueError("HOSTING_MAP")
    columns = {}
    for op in sorted(eligible):
        provider = hosting.get(op)
        if controls.get(op) is None or provider is None:
            continue
        row = operators[op]
        columns[op] = (controls[op], row["administrator"], row["failure_domain"],
                       W.v2_name(provider, "HOSTING_PROVIDER"), row["endpoint"])
    for triple in combinations(columns, 3):
        if all(len(set(col)) == 3 for col in zip(*(columns[key] for key in triple))):
            return list(triple)
    return []


def review(manifest, observations, sidecar, expected_profile_sha256):
    base = W.evaluate_v4(manifest, observations)
    W.exact_keys(sidecar, {"schema", "profile", "monitoring", "pressure_observations"}, "REVIEW_FIELDS")
    if sidecar["schema"] != SIDECAR:
        raise ValueError("REVIEW_SCHEMA")
    plan = sidecar["profile"]
    W.exact_keys(plan, {"manifest_sha256", "qualification_refs", "hosting_providers",
                       "service_cohorts", "pressure_windows"}, "PROFILE_FIELDS")
    if canonical_sha256(plan) != W.digest(expected_profile_sha256, "EXPECTED_PROFILE"):
        raise ValueError("FROZEN_PROFILE_MISMATCH")
    if plan["manifest_sha256"] != canonical_sha256(manifest):
        raise ValueError("FROZEN_MANIFEST_MISMATCH")
    refs = plan["qualification_refs"]
    if type(refs) is not dict or not refs.keys() <= REQUIRED_REFS:
        raise ValueError("QUALIFICATION_REFERENCES")
    missing_refs = sorted(key for key in REQUIRED_REFS if refs.get(key) is None)
    for key, value in refs.items():
        if value is not None:
            W.digest(value, "REFERENCE_" + key)
    receipts = {row["raw_receipt_sha256"] for row in observations}
    monitoring = monitor_coverage(manifest, sidecar["monitoring"], receipts)
    phase_results = pressure_check(manifest, plan["pressure_windows"], sidecar["pressure_observations"], receipts)
    groups = base["candidate_operator_control_groups"]
    group_counts = Counter(group for group in groups.values() if group is not None)
    repeated = sorted(op for op, group in groups.items() if group_counts[group] > 1)
    hosting = plan["hosting_providers"]
    triple = simultaneous_triple(manifest, groups, hosting, groups)
    monitored = {op for op in monitoring if monitoring[op]["whole_campaign_covered"]}
    continuous = simultaneous_triple(manifest, groups, hosting, monitored)
    cohorts = {item["id"]: item for item in manifest["cohorts"]}
    service = array(plan["service_cohorts"], "SERVICE_COHORTS", 128)
    if len(set(service)) != len(service) or any(op not in cohorts for op in service):
        raise ValueError("SERVICE_COHORT_ID")
    service_deadline = bool(service) and all(cohorts[key]["kind"] == "confirmation"
                                              and cohorts[key]["max_completion_ms"] == 4_000 for key in service)
    services = [row for row in base["cohorts"] if row["cohort"] in service]
    # V4 already enforces the three minimum floors. Check for the same
    # three operators jointly satisfying the additional labels on each repair.
    repair_sets, insufficient = {}, []
    for row in observations:
        if cohorts[row["cohort"]]["kind"] != "replica_repair" or row["outcome"] != "repaired":
            continue
        inventory = frozenset(row["result"]["complete_replica_operators"]) & monitored
        if inventory not in repair_sets:
            repair_sets[inventory] = simultaneous_triple(manifest, groups, hosting, inventory)
        if not repair_sets[inventory]:
            insufficient.append(row["id"])
    missing_kinds = sorted(set(W.V2_SUCCESS) - {item["kind"] for item in cohorts.values()})
    reasons = list(base["operator_joint_failure_codes"])
    for valid, code in (
        (not missing_refs, "QUALIFICATION_REFERENCES_MISSING"),
        (triple, "NO_SIMULTANEOUS_OPERATOR_TRIPLE"),
        (continuous, "NO_CONTINUOUS_OPERATOR_TRIPLE"),
        (not missing_kinds, "MISSING_TYPED_COHORT"),
        (not insufficient, "REPAIR_WITHOUT_MONITORED_DOMAIN_TRIPLE"),
        (service_deadline, "FOUR_SECOND_CONFIRMATION_POLICY_MISSING"),
        (all(result["timely"] == 3 for result in phase_results), "PRESSURE_PHASE_INCOMPLETE"),
        (base["all_cohort_arithmetic_slos_met"], "V4_ARITHMETIC_SLO_UNMET"),
    ):
        if not valid:
            reasons.append(code)
    return dict(DISABLED, schema="local-pn5-accounting-v1", arithmetic_only=True,
                profile_sha256=expected_profile_sha256, local_checks_met=not reasons, failure_codes=reasons,
                missing_qualification_refs=missing_refs, missing_typed_cohorts=missing_kinds,
                declared_domain_triple=triple, continuously_monitored_triple=continuous,
                shared_control_operators=repeated, monitoring=monitoring, pressure_phases=phase_results,
                repairs_without_monitored_triple=sorted(insufficient),
                service_policy_4000_ms=service_deadline, service_scheduled=sum(x["scheduled"] for x in services),
                service_timely_under_manifest_policy=sum(x["timely_successful"] for x in services), v4=base)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    parser.add_argument("observations")
    parser.add_argument("sidecar")
    parser.add_argument("--profile-sha256", required=True)
    args = parser.parse_args()
    try:
        raw = {k: W.bounded(getattr(args, k)) for k in ("manifest", "observations", "sidecar")}
        observations = [W.decode(line) for line in raw["observations"].splitlines() if line.strip()]
        result = review(W.decode(raw["manifest"]), observations, W.decode(raw["sidecar"]), args.profile_sha256)
        result["raw_input_sha256"] = {k: sha256(v).hexdigest() for k, v in raw.items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError) as exc:
        result = dict(DISABLED, local_checks_met=False, input_error=str(exc))
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result["local_checks_met"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
