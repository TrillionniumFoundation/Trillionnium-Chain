#!/usr/bin/env python3
"""Read local evidence for a *fixed* PN5 triple. No network or release authority."""
from __future__ import annotations

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path


import check_pn5 as C

W = C.W
H = C.canonical_sha256
START, END = "start_unix_ms", "end_unix_ms"
CELL = W.V2_CELL_FIELDS


class Objects:
    """Resolve opaque bytes by their *raw* digest. No identity authentication."""

    def __init__(self, fetch):
        self.fetch = fetch
        self.bad = defaultdict(set)
        self.good = set()

    def get(self, ref, role):
        W.digest(ref, role)
        try:
            raw = self.fetch(ref)
        except (OSError, ValueError):
            raw = None
        if not raw or len(raw) > W.MAX_FILE or sha256(raw).hexdigest() != ref:
            self.bad[role].add(ref)
            return None
        self.good.add(ref)
        return raw

    def record(self, ref, role, fields):
        raw = self.get(ref, role)
        if raw is None:
            return None
        value = W.decode(raw)
        W.exact_keys(value, fields | {"schema"}, role)
        if value["schema"] != "local-pn5-" + role + "-v1":
            raise ValueError(role + "_SCHEMA")
        return value


def authorize(manifest, profile, reg, groups, objects, reasons):
    plan = reg["body"]
    operators = {r["id"]: r for r in manifest["operators"]}
    chosen = W.operator_ids(plan["operators"], operators, "FIXED_OPERATORS")
    if len(chosen) != 3:
        raise ValueError("FIXED_THREE_REQUIRED")
    W.exact_keys(reg["grants"], chosen, "GRANT_SET")
    if not C.simultaneous_triple(manifest, groups, profile["hosting_providers"], chosen):
        reasons.add("FIXED_TRIPLE_NOT_DISTINCT")
    for row in manifest["control_registry"]["evidence"]:
        objects.get(row["sha256"], "control")
    custodians, authorizations, attestations = set(), set(), set()
    fields = {"body_sha256", "operator", "subject", "custodian", "scope", "authorization_sha256",
              "issued_unix_ms", "valid_from_unix_ms", "valid_until_unix_ms"}
    for op in sorted(chosen):
        ref = operators[op]["external_attestation_sha256"]
        objects.get(ref, "external_attestation")
        attestations.add(ref)
        grant = objects.record(reg["grants"][op], "grant", fields)
        if grant is None:
            continue
        if (grant["body_sha256"] != H(plan) or grant["operator"] != op
                or grant["subject"] != manifest["operator_subjects"][op]
                or grant["scope"] != "pn5-wan-campaign"):
            reasons.add("GRANT_BINDING")
        issued, begin, until = (W.v2_integer(grant[k], k, 1) for k in (
            "issued_unix_ms", "valid_from_unix_ms", "valid_until_unix_ms"))
        if (issued > manifest["preregistered_unix_ms"] or begin > manifest[START]
                or until < manifest[END]):
            reasons.add("GRANT_TIME")
        custodians.add(W.v2_name(grant["custodian"], "CUSTODIAN"))
        authorizations.add(grant["authorization_sha256"])
        objects.get(grant["authorization_sha256"], "authorization")
    if min(len(custodians), len(authorizations), len(attestations)) != 3:
        reasons.add("THREE_DISTINCT_CUSTODIES_AND_DOCUMENTS_REQUIRED")
    return chosen


def versions(profile, objects, reasons):
    refs = profile["qualification_refs"]
    for key, ref in refs.items():
        if key != "two_version_storage_plan" and ref is not None:
            objects.get(ref, key)
    ref = refs.get("two_version_storage_plan")
    data = ref and objects.record(ref, "storage", {"shared_base_sha256", "versions"})
    if not data:
        return {}
    W.digest(data["shared_base_sha256"], "SHARED_BASE")
    rows = W.indexed(data["versions"], CELL | {"id", "dependency_sha256"}, "VERSIONS", 2)
    index, deps = {}, set()
    for key, row in rows.items():
        W.cell_fields(row)
        deps.add(W.digest(row["dependency_sha256"], "DEPENDENCY"))
        index[row["manifest_sha256"]] = row
        objects.get(row["manifest_sha256"], "cell_manifest")
    if len(index) != 2 or len(deps) != 2:
        reasons.add("TWO_DIFFERENT_MANIFESTS_AND_DEPENDENCIES_REQUIRED")
    return index


def samples(side, root, max_gap, objects, reasons):
    """Only credit sampled subspans. A broken segment receives no partial credit."""
    spans, discarded, clipped, biggest, points = [], [], [], 0, 0
    for item in side["monitoring"]:
        ref = item["receipt_sha256"]
        record = objects.record(ref, "monitor", {"registration_sha256", "operator", "ticks_unix_ms"})
        if record is None:
            discarded.append(ref)
            continue
        ticks = C.array(record["ticks_unix_ms"], "MONITOR_TICKS")
        for t in ticks:
            W.v2_integer(t, "TICK")
        gaps = [b - a for a, b in zip(ticks, ticks[1:])]
        biggest = max(biggest, max(gaps, default=0))
        if (record["operator"] != item["operator"] or record["registration_sha256"] != root
                or not gaps or min(gaps) < 1 or max(gaps) > max_gap
                or ticks[0] < item[START] or ticks[-1] > item[END]):
            discarded.append(ref)
            continue
        if (ticks[0], ticks[-1]) != (item[START], item[END]):
            clipped.append(ref)
        spans.append({**item, START: ticks[0], END: ticks[-1]})
        points += len(ticks)
    if discarded:
        reasons.add("MONITOR_SEGMENT_UNSUPPORTED")
    if clipped:
        reasons.add("DECLARED_MONITOR_ENDPOINT_MISMATCH")
    return spans, dict(discarded=discarded, clipped=clipped, accepted_samples=points,
                       max_reported_gap_ms=biggest, max_allowed_gap_ms=max_gap)


def deadlines(manifest, rows, chosen, versions_by_digest, reasons):
    """Reuse V4 result checks per named request. Never replace official V4 totals."""
    operators = {r["id"]: r for r in manifest["operators"]}
    windows = {r["id"]: r for r in manifest["windows"]}
    cohorts = {r["id"]: r for r in manifest["cohorts"]}
    control = W.WanJointControlContext(manifest)
    seen, timely = defaultdict(list), set()
    required = {(op, version["id"], kind) for op in chosen for version in versions_by_digest.values()
                for kind in ("cell_retrieval", "replica_repair")}
    for task in manifest["schedule"]:
        key, op, expected = task["id"], task["operator"], task["expected"]
        policy, window = cohorts[task["cohort"]], windows[task["window"]]
        kind = policy["kind"]
        version = None
        if kind in ("cell_retrieval", "replica_repair"):
            version = versions_by_digest.get(expected["manifest_sha256"])
            if not version or any(version[k] != expected[k] for k in CELL):
                reasons.add("UNREGISTERED_CELL_VERSION")
                version = None
        if key not in rows:
            continue
        row = rows[key]
        started = row["started_unix_ms"]
        if started < window[END]:
            seen[op, task["cohort"]].append(started)
        if (row["terminal_unix_ms"] > window[END]
                or row["recorded_unix_ms"] > window["report_by_unix_ms"]
                or row["elapsed_ms"] > policy["max_completion_ms"]
                or not W.v2_success(policy, task, row, operators, control_context=control)):
            continue
        timely.add(key)
        if version:
            if kind == "replica_repair" and not chosen <= set(row["result"]["complete_replica_operators"]):
                reasons.add("REPAIR_OUTSIDE_FIXED_TRIPLE")
                continue
            required.discard((op, version["id"], kind))
    if required:
        reasons.add("MISSING_TIMELY_CELL_FOR_FIXED_TRIPLE")
    spans = {}
    for op in sorted(chosen):
        spans[op] = {}
        for cohort in sorted(cohorts):
            times = seen[op, cohort]
            span = max(times) - min(times) if times else 0
            if span < W.V2_DURATION_MS:
                reasons.add("RECORDED_START_SPAN_BELOW_72H")
            spans[op][cohort] = span
    return timely, spans, sorted(required)


def reconciliation(manifest, reg, root, journal, chosen, rows, declared, timely, objects, reasons):
    schedule = {task["id"]: task for task in manifest["schedule"]}
    cohorts = {r["id"]: r for r in manifest["cohorts"]}
    windows = {r["id"]: r for r in manifest["windows"]}
    pairs, recoveries, effects, targets = {}, set(), set(), set()
    for pair in C.array(reg["body"]["interruptions"], "PAIRS"):
        W.exact_keys(pair, {"repair_id", "recovery_id"}, "PAIR")
        src, dst = pair["repair_id"], pair["recovery_id"]
        a, b = schedule[src], schedule[dst]
        ca, cb = cohorts[a["cohort"]], cohorts[b["cohort"]]
        if (src in pairs or dst in recoveries or a["operator"] not in chosen
                or b["operator"] != a["operator"] or ca["kind"] != "replica_repair"
                or cb["kind"] != "recovery" or cb["success_criteria"]["mode"] != "reconcile"
                or a["scheduled_unix_ms"] >= b["scheduled_unix_ms"]):
            raise ValueError("INTERRUPTION_PAIR")
        effect = a["expected"]["effect_sha256"]
        if effect in effects or b["expected"]["effect_sha256"] != effect:
            raise ValueError("PAIR_EFFECT")
        effects.add(effect)
        pairs[src] = dst
        recoveries.add(dst)
        if objects.get(b["expected"]["target_receipt_sha256"], "reconciliation_target"):
            targets.add(src)
    if not pairs:
        reasons.add("NO_PREREGISTERED_INTERRUPTION")
    pending, interrupted, closed = set(), set(), set()
    for ref in C.array(journal, "JOURNAL"):
        event = objects.record(ref, "event", {"registration_sha256", "id", "operation_sha256",
                                               "state", "at_unix_ms"})
        if event is None:
            continue
        src = event["id"]
        task = schedule[src]
        at = W.v2_integer(event["at_unix_ms"], "EVENT_TIME", task["scheduled_unix_ms"])
        if (event["registration_sha256"] != root or event["operation_sha256"] != task["operation_sha256"]
                or at >= windows[task["window"]][END] or src in interrupted or src in pending):
            raise ValueError("EVENT_CONTEXT")
        if event["state"] == "unfinished":
            if src in declared:
                raise ValueError("UNFINISHED_HAS_TERMINAL")
            pending.add(src)
            continue
        if event["state"] != "interrupted" or src not in pairs:
            raise ValueError("UNPLANNED_INTERRUPTION")
        interrupted.add(src)
        dst = pairs[src]
        before = declared.get(src)
        if before and (before["outcome"] not in ("timeout", "cancelled", "unavailable")
                       or not before["started_unix_ms"] <= at <= before["terminal_unix_ms"]):
            reasons.add("INTERRUPTION_TERMINAL_CONFLICT")
            continue
        # No backfill. The original remains failed or missing even if recovery finished.
        if (src in targets and src in rows and dst in timely and at < rows[dst]["started_unix_ms"]
                and rows[src]["terminal_unix_ms"] <= rows[dst]["started_unix_ms"]
                and rows[src]["terminal_unix_ms"] <= windows[task["window"]][END]
                and rows[src]["recorded_unix_ms"] <= windows[task["window"]]["report_by_unix_ms"]):
            closed.add(src)
    if closed != set(pairs):
        reasons.add("UNRESOLVED_RECONCILIATION")
    missing = set(schedule) - set(declared)
    return dict(registered_pairs=pairs, interrupted=sorted(interrupted), reconciled=sorted(closed),
                open_pairs=sorted(set(pairs) - closed), unfinished=sorted(pending),
                missing_after_interrupt=sorted(missing & interrupted),
                no_terminal_or_event=sorted(missing - pending - interrupted))


def totals(result):
    v4 = result["v4"]
    n = sum(g["timely_successful"] for g in v4["cohorts"])
    if v4["scheduled"] != v4["recorded"] + v4["missing"] or not 0 <= n <= v4["recorded"]:
        raise ValueError("V4_TOTALS")
    return dict(scheduled=v4["scheduled"], terminal=v4["recorded"], missing=v4["missing"],
                timely=n, terminal_not_timely=v4["recorded"] - n, failed_or_missing=v4["scheduled"] - n)


def review(manifest, observations, sidecar, registration, journal, expected_sha256, fetch):
    W.exact_keys(registration, {"body", "grants"}, "REGISTRATION")
    root = W.digest(expected_sha256, "REGISTRATION_SHA256")
    if H(registration) != root:
        raise ValueError("FROZEN_REGISTRATION_MISMATCH")
    plan = registration["body"]
    W.exact_keys(plan, {"schema", "profile_sha256", "operators", "max_sample_gap_ms",
                        "interruptions"}, "BODY")
    if plan["schema"] != "local-pn5-campaign-v1":
        raise ValueError("CAMPAIGN_SCHEMA")
    profile_hash = plan["profile_sha256"]
    original = C.review(manifest, observations, sidecar, profile_hash)
    max_gap = W.v2_integer(plan["max_sample_gap_ms"], "MAX_GAP", 1)
    if max_gap >= W.V2_DURATION_MS:
        raise ValueError("CADENCE_CANNOT_COVER_72H_IN_ONE_STEP")
    objects, reasons = Objects(fetch), set(original["failure_codes"])
    profile = sidecar["profile"]
    chosen = authorize(manifest, profile, registration, original["v4"]["candidate_operator_control_groups"],
                       objects, reasons)
    index = versions(profile, objects, reasons)
    spans, clocks = samples(sidecar, root, max_gap, objects, reasons)
    declared = {row["id"]: row for row in observations}
    rows = {k: row for k, row in declared.items() if objects.get(row["raw_receipt_sha256"], "observation")}
    pressure = [row for row in sidecar["pressure_observations"]
                if objects.get(row["raw_receipt_sha256"], "pressure")]
    supported = C.review(manifest, list(rows.values()),
                         dict(sidecar, monitoring=spans, pressure_observations=pressure), profile_hash)
    reasons.update(supported["failure_codes"])
    if any(not supported["monitoring"][op]["whole_campaign_covered"] for op in chosen):
        reasons.add("FIXED_TRIPLE_COVERAGE_GAP")
    timely, start_spans, required = deadlines(manifest, rows, chosen, index, reasons)
    supported_totals = totals(supported)
    if len(timely) != supported_totals["timely"]:
        raise ValueError("PER_REQUEST_V4_MISMATCH")
    repair = reconciliation(manifest, registration, root, journal, chosen, rows, declared, timely,
                            objects, reasons)
    if objects.bad:
        reasons.add("OBJECT_MISSING_OR_DIGEST_MISMATCH")
    return dict(C.DISABLED, schema="local-pn5-closure-v1", arithmetic_only=True,
                local_checks_met=not reasons, failure_codes=sorted(reasons), registration_sha256=root,
                profile_sha256=profile_hash, fixed_operators=sorted(chosen), monitor_sampling=clocks,
                registered_context=manifest["control_registry"]["context"],
                registered_cell_versions={row["id"]: ref for ref, row in index.items()},
                observed_start_spans_ms=start_spans, unfulfilled_version_checks=required,
                declared_totals=totals(original), receipt_present_totals=supported_totals,
                terminal_without_object=sorted(declared.keys() - rows.keys()),
                available_objects=len(objects.good), unavailable={k: sorted(v) for k, v in objects.bad.items()},
                repair=repair, declared=original, receipt_present=supported)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    inputs = ("manifest", "observations", "sidecar", "registration", "journal")
    for field in inputs:
        cli.add_argument(field)
    cli.add_argument("--registration-sha256", required=True)
    cli.add_argument("--objects", type=Path, required=True)
    args = cli.parse_args()
    try:
        raw = {k: W.bounded(getattr(args, k)) for k in inputs}
        observations = [W.decode(line) for line in raw["observations"].splitlines() if line.strip()]
        result = review(W.decode(raw["manifest"]), observations, W.decode(raw["sidecar"]),
                        W.decode(raw["registration"]), W.decode(raw["journal"]),
                        args.registration_sha256, lambda key: W.bounded(args.objects / key))
        result["raw_input_sha256"] = {k: sha256(v).hexdigest() for k, v in raw.items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError) as exc:
        result = dict(C.DISABLED, local_checks_met=False, input_error=str(exc))
    print(json.dumps(result, ensure_ascii=True, sort_keys=True, indent=2))
    return 0 if result["local_checks_met"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
