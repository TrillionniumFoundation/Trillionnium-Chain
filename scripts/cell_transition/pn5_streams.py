"""Read one terminal JSONL per operator without rewriting the frozen PN5 inputs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import pn5_paired as P


W = P.R.W


def split_totals(groups):
    scheduled = sum(row["scheduled"] for row in groups)
    terminal = sum(row["recorded"] for row in groups)
    timely = sum(row["timely_successful"] for row in groups)
    if not 0 <= timely <= terminal <= scheduled:
        raise ValueError("OPERATOR_TOTALS")
    return dict(scheduled=scheduled, terminal=terminal, timely=timely,
                missing=scheduled-terminal, terminal_not_timely=terminal-timely,
                failed_or_missing=scheduled-timely)


def review(manifest, streams, sidecar, registration, journal, root, fetch, pairs, pin):
    """Keep every operator and original scheduled ID, including missing and failed requests."""
    owners = {item["id"] for item in manifest["operators"]}
    rows, inputs, total = [], {}, 0
    for owner, raw in streams:
        W.v2_name(owner, "OPERATOR")
        if owner not in owners or owner in inputs:
            raise ValueError("UNKNOWN_OR_DUPLICATE_STREAM")
        total += len(raw)
        if total > W.MAX_FILE:
            raise ValueError("OBSERVATIONS_SIZE")
        first = len(rows)
        for line in raw.splitlines():
            if not line.strip():
                continue
            row = W.decode(line)
            if row["operator"] != owner:
                raise ValueError("STREAM_OPERATOR")
            rows.append(row)
        inputs[owner] = dict(sha256=sha256(raw).hexdigest(), size_bytes=len(raw),
                             rows=len(rows)-first)
    # Original reader verifies both pins, all schedule bindings, duplicate IDs and
    # raw receipts. Incomplete campaigns must reach it with their full denominator.
    out = P.paired(manifest, rows, sidecar, registration, journal, root, fetch, pairs, pin)
    base = out["base"]
    summary = {owner: dict(input=inputs.get(owner)) for owner in sorted(owners)}
    for label in ("declared", "receipt_present"):
        by_owner = {owner: [] for owner in owners}
        for group in base[label]["v4"]["cohorts"]:
            by_owner[group["operator"]].append(group)
        for owner, groups in by_owner.items():
            summary[owner][label] = split_totals(groups)
        totals = base[label+"_totals"]
        if any(sum(rec[label][key] for rec in summary.values()) != value
               for key, value in totals.items()):
            raise ValueError("FAN_IN_TOTALS")
    for rec in summary.values():
        data = rec["input"]
        if rec["declared"]["terminal"] != (data["rows"] if data else 0):
            raise ValueError("FAN_IN_ROWS")
    missing = sorted(owners - inputs.keys())
    return dict(P.R.C.DISABLED, arithmetic_only=True, raw_stream_bytes=total,
                operator_streams=summary, absent_streams=missing, paired=out,
                local_checks_met=not missing and out["local_checks_met"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    files = ("manifest", "sidecar", "registration", "journal", "pairs")
    for field in files:
        parser.add_argument(field)
    parser.add_argument("--stream", action="append", nargs=2, metavar=("OPERATOR", "JSONL"))
    parser.add_argument("--registration-sha256", required=True)
    parser.add_argument("--pairs-sha256", required=True)
    parser.add_argument("--objects", type=Path, required=True)
    args = parser.parse_args()
    try:
        raw = {k: W.bounded(getattr(args, k)) for k in files}
        docs = {k: W.decode(v) for k, v in raw.items()}
        streams = ((owner, W.bounded(path)) for owner, path in (args.stream or []))
        out = review(**docs, streams=streams, root=args.registration_sha256,
                     pin=args.pairs_sha256, fetch=lambda k: W.bounded(args.objects / k))
        out["raw_input_sha256"] = {k: sha256(v).hexdigest() for k, v in raw.items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError) as exc:
        out = dict(P.R.C.DISABLED, local_checks_met=False, input_error=str(exc))
    print(json.dumps(out, sort_keys=True, indent=2))
    return 0 if out["local_checks_met"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
