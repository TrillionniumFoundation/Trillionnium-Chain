#!/usr/bin/env python3
"""Reject falsified observer evidence without executing a peer or changing quotas."""
import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("raw", type=Path)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--schema", default="trnm-bep52-matched-io-throughput-owned-v2")
    args = parser.parse_args()
    path = Path(__file__).with_name("analyze_matched_io.py")
    spec = importlib.util.spec_from_file_location("matched_analysis", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    original = args.raw.read_bytes()
    receipt = json.loads(args.receipt.read_bytes())
    records = [json.loads(line) for line in original.splitlines()]
    module.analyze(original, receipt, args.source_root, args.schema)
    observed = [i for i, row in enumerate(records) if row["event"] == "observation"]
    registered = next(i for i, row in enumerate(records) if row["event"] == "preregistered_limits")
    first = observed[0]
    metered = next(i for i in observed if records[i]["observation"]["source_budget_on"])

    def changed_cap(rows, note):
        rows[registered]["per_peer_limits"][0]["max_connections_per_arm"] += 1

    def counter_refund(rows, note):
        rows[first]["observation"]["sources"][0]["network_after"]["sent_bytes"] = -1

    def bad_goodput(rows, note):
        rows[first]["observation"]["verified_goodput_mib_s"] *= 2

    def bad_payload(rows, note):
        rows[first]["payload_sha256"] = "00" * 32

    def wrong_owner(rows, note):
        rows[first]["observation"]["sources"][0]["operation_id"] = "00" * 32

    def cpu_refund(rows, note):
        rows[metered]["observation"]["sources"][0]["source_work_after"]["cpu_time_ns"] = -1

    def deadline_extension(rows, note):
        rows[first]["observation"]["original_deadline_remaining_before_ns"] = 500_000_000_001

    def omitted_verification(rows, note):
        rows[first]["observation"]["complete_payload_verified"] = False

    def failed_receipt(rows, note):
        note["exit_code"] = 101

    cases = [
        ("missing_tuple", lambda rows, note: rows.pop(first)),
        ("increased_original_cap", changed_cap),
        ("network_counter_refund", counter_refund),
        ("incorrect_goodput", bad_goodput),
        ("changed_payload_identity", bad_payload),
        ("wrong_operation_owner", wrong_owner),
        ("source_cpu_refund", cpu_refund),
        ("extended_original_deadline", deadline_extension),
        ("missing_complete_readback", omitted_verification),
        ("failed_native_receipt", failed_receipt),
    ]
    results = []
    for name, mutate in cases:
        rows, note = copy.deepcopy(records), copy.deepcopy(receipt)
        mutate(rows, note)
        raw = ("\n".join(json.dumps(row) for row in rows) + "\n").encode()
        # Recompute the outer hash so these controls exercise inner invariants.
        note["raw_log_sha256"] = hashlib.sha256(raw).hexdigest()
        try:
            module.analyze(raw, note, args.source_root, args.schema)
        except ValueError as error:
            results.append({"control": name, "rejected": True, "reason": str(error)})
        else:
            raise AssertionError("falsified evidence accepted: " + name)
    note = copy.deepcopy(receipt)
    note["raw_log_sha256"] = "00" * 32
    try:
        module.analyze(original, note, args.source_root, args.schema)
    except ValueError as error:
        results.append({"control": "raw_hash_mismatch", "rejected": True, "reason": str(error)})
    else:
        raise AssertionError("raw hash mismatch accepted")
    result = {
        "schema": "trnm-matched-io-independent-negative-controls-v1",
        "positive_input_passed": True,
        "input_raw_sha256": hashlib.sha256(original).hexdigest(),
        "analyzer_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "controls": results,
        "status": "PASS_ALL_FALSIFIED_EVIDENCE_REJECTED",
        "scope": "offline evidence consistency; no claim of native protocol coverage",
    }
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
