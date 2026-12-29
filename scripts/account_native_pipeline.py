"""Reconcile a complete protected development continuous_pipeline summary on Linux.

This reader consumes only the existing normal JSON result. It does not build or run
the node. A local timing summary cannot attest a production host or prove capacity.
"""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
from statistics import median

DIRECT = (
    "construct_sign_ns",
    "execute_and_mine_ns",
    "producer_full_verify_and_store_ns",
    "producer_activate_ns",
    "socket_admission_verify_store_activate_ns",
)
SUBMIT = DIRECT[-1]


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def count(row, key):
    value = row[key]
    require(type(value) is int and value >= 0, f"invalid nonnegative integer {key}")
    return value


def receipt(row, tx, summary, expected):
    require(row["transaction"] == tx and row["confirmed"] is expected, "answer status or identity")
    require(not (row["finalized"] or row["execution_authority"] or row["reorged"]),
            "unexpected observation authority")
    require(row["policy"] == "installed-depth-and-required-work" and
            all(row[k] == summary[k] for k in ("genesis", "parameters", "network")),
            "native settings")
    height = count(row, "observed_height")
    included = count(row, "included_height")
    require(1 <= included <= height <= len(summary["records"]) and
            row["observed_tip"] == summary["records"][height - 1]["block"] and
            row["included_block"] == summary["records"][included - 1]["block"] and
            count(row, "depth") == height - included, "native ancestry")
    require(height - included >= 6 if expected else height == included, "development depth")
    if expected:
        require(int(row["work_delta"], 16) >= int(row["required_work_delta"], 16),
                "reported work threshold")


def account(summary):
    """Use disjoint caller intervals. Return nested server counters separately."""
    s = summary
    require(s["schema"] == "trnm-continuous-native-pipeline-v1" and
            s["admission_profile"] == "connection-work-v1" and s["campaign_passed"] and
            s["producer_validator_heads_agree"] and count(s, "pending_confirmation_blocks") == 0,
            "requires a completed protected development campaign")
    n, width = count(s, "requested_blocks"), count(s, "transactions_per_block")
    rows = s["records"]
    require(n > 0 and 1 <= width <= 256 and len(rows) == n + 6, "native run size")
    require(count(s, "accepted_transactions") == count(s, "confirmed_transactions") == n * width,
            "completion count")
    groups = {"business": Counter(), "successor": Counter()}
    requests = set()
    rpc_time = {}
    for i, row in enumerate(rows):
        require(count(row, "height") == i + 1 and
                count(row, "transaction_count") == (width if i < n else 0), "packet order")
        direct = {k: count(row, k) for k in DIRECT}
        intake = count(row, "intake_to_inclusion_ns")
        other = intake - sum(direct.values())
        require(other >= 0, "intake components exceed ACK window")
        group = groups["business" if i < n else "successor"]
        group.update(direct)
        group.update(blocks=1, packet_bytes=count(row, "packet_bytes"),
                     intake_unassigned_ns=other, intake_to_ack_ns=intake,
                     membership_boundary_ns=count(row, "membership_query_ns"))
        if i >= n:
            require(row["initial_membership"] is None, "successor has membership")
            continue
        initial = row["initial_membership"]["observations"]
        final = row["confirmation"]["observations"]
        require(len(initial) == len(final) == width, "observation count")
        for before, after in zip(initial, final, strict=True):
            tx = before["transaction"]
            require(tx not in requests and before["included_height"] == after["included_height"] == i + 1,
                    "one ordered cohort")
            requests.add(tx)
            receipt(before, tx, s, False)
            receipt(after, tx, s, True)
        sequence = count(row, "confirmation_rpc_sequence")
        ns = count(row, "confirmation_query_ns")
        require(sequence > 0 and rpc_time.setdefault(sequence, ns) == ns, "shared RPC mismatch")
    whole = round(s["whole_campaign_seconds"] * 1_000_000_000)
    require(whole > 0 and math.isclose(n * width * 1e9 / whole,
            s["whole_campaign_confirmed_transactions_per_second"], rel_tol=1e-7), "wall denominator")
    total = {k: sum(v[k] for v in groups.values()) for k in groups["business"]}
    observed = total["intake_to_ack_ns"] + total["membership_boundary_ns"] + sum(rpc_time.values())
    require(observed <= whole, "overlapping campaign totals")
    sock = s["socket_metrics"]
    require(count(sock, "work_verifications") == count(sock, "admission_accepted") == len(rows),
            "expected one accepted service submission per block")
    gate, work = count(sock, "admission_verification_ns"), count(sock, "work_verification_ns")
    submit = total[SUBMIT]
    require(submit > 0 and gate + work <= submit, "nested counters exceed submission window")
    known = count(sock, "work_verification_thread_cpu_known_calls")
    unknown = count(sock, "work_verification_thread_cpu_unknown_calls")
    require(known + unknown == len(rows), "work clock coverage")
    polls = count(s["confirmation_poll_counts"], "rpc_validated")
    require(max(rpc_time) <= polls, "unreported poll")
    return {
        "blocks": groups, "transactions": len(requests), "whole_campaign_ns": whole,
        "confirmation_rpcs": polls, "rpcs_with_completion_timer": len(rpc_time),
        "completed_rpc_unique_ns": sum(rpc_time.values()),
        "unassigned_campaign_ns": whole - observed,
        "submit_nested": {
            "socket_scope_ns": submit, "admission_check_ns": gate, "work_check_ns": work,
            "other_submit_ns": submit - gate - work, "check_fraction": (gate + work) / submit,
            "work_known_thread_cpu_ns": count(sock, "work_verification_thread_cpu_known_ns"),
            "work_known_calls": known, "work_unknown_calls": unknown,
        },
        "business_lateness_median_ns": median(count(v, "scheduled_lateness_ns") for v in rows[:n]),
        "scope": "Local elapsed intervals. No pure wire, standalone SQL or capacity estimate.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    args = parser.parse_args()
    print(json.dumps(account(json.loads(args.summary.read_text())), indent=2))
