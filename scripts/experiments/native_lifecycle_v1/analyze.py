"""Check the original observations and keep local rates separate from protocol time."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from read_packets import PROOF, check, js, review

BASE = Path(__file__).resolve().parent
PINS = {
    "packets": "913b0413308c5d610fd7127853d873a2752a3fefab383a7d915ce45161f7329d",
    "binaries": "6c297f0cab154743b2d81945f839c7046af1aaf989477cb501dd04bcc523c619",
    "pool": "40fba8987b93fdf015c70a330a24650d50b544e35ce9c88541dcbb1c0eee8ace",
    "renew": "bab2bfb997250f5aa74f8c1936b4a667b5a688f2738cd2d9a62b5a2ce793a3dd",
    "eval": "fca0389a88741f2b0ed467c8ab50710d634eee44665ca799905420f41dd70646",
}


def observe(name):
    b = (BASE / (name + ".json")).read_bytes()
    check(sha256(b).hexdigest() == PINS[name], name)
    return json.loads(b)


def exact(row, **wanted):
    for k, v in wanted.items():
        check(type(row[k]) is type(v) and row[k] == v, k)


def wire_bytes(n, batch):
    check(type(n) is int and n > 0 and type(batch) is int and 1 <= batch <= 256, "input")
    return (320 + PROOF) * ((n + batch - 1) // batch) + 201 * n


def summary(p, r, e):
    exact(p, schema="native-local-pool-v2-actual-lifecycle-v1", actual_activated_blocks=563,
          valid_raw_admissions=4500, proof_bytes=563 * PROOF, packet_bytes=wire_bytes(4500, 8),
          reopens=1, maintenance_utility=0, logical_timestamp_seconds=5630, peak_retained_records=8,
          peak_retained_raw_bytes=1592, physical_disk_bounded=False, hardness_qualified=False,
          public_network_ready=False)
    exact(p["final_account"], nonce=4500)
    exact(p["final_status"], retained_records=8, retained_bytes=1592, local_removals=0)
    exact(p["final_status"]["gc"], evicted_groups=4492, evicted_records=4492,
          evicted_raw_bytes=4492 * 199)
    exact(r, schema="task-lifecycle-v4-overlap-native-receipts-v1", packet_count=1010,
          final_height=1001, reopens=2, same_raw_valid_containing_heights=[900, 905, 999],
          queued_preview_next_height=900, queued_included_height=905, requester_next_nonce=2,
          source_main_next_nonce=1, output_count=0, local_removals=1, source_sequence=2,
          independent_requester=False, public_network_qualified=False, hardness_qualified=False,
          useful_value_qualified=False, wall_continuity_qualified=False)
    exact(r["pool"], local_removals=1, retained_records=0, checked_parent=r["final_tip"])
    exact(e, schema="native-evaluation-long-round-local-test-v1", actual_main_blocks=4224,
          actual_fork_blocks=129, live_ten_second_cadence_measured=False, public_ready=False,
          logical_timestamp_scope=True, hardness_accepted=False, independent_evaluation_accepted=False,
          work_replayed_by_observer=False)
    a = e["archived_observation"]
    exact(a, candidate=e["candidate"], observed_height=4224, confirmed_round_prefix_height=4218,
          admitted_phase="round-ended", confirmed_phase="adoption-window", round_blocks_checked=129,
          global_confirmed_prefix=False, finalized=False, execution_authority=False,
          adoption_authority=False, reward_authority=False, independent_governance_accepted=False,
          global_clock_history_checked=False, public_ready=False, objective_model_quality=False)
    exact(a["candidate_anchor"], height=4097, depth=127, confirmed=True,
          transaction_membership_verified=True)
    exact(a["closure_anchor"], height=4144, depth=80, confirmed=True)
    exact(a["frozen_plan"], candidate=e["candidate"], start=4096, candidate_end=4111,
          commit_end=4127, reveal_end=4143, adoption_start=4152)
    exact(a["closed_result"], candidate=e["candidate"], closed_height=4144, status="complete-scored",
          score=10, missing_reveal_count=0, objective_model_quality=False)
    check(a["observed_tip"] != e["fork_tip"], "fork")
    for t in [r["elapsed_ns"], p["actual_elapsed_ns"]]:
        check(type(t) is int and 0 < t < 2**63, "clock")
    return {
        "local_pool_admissions_per_elapsed_second": 4500e9 / p["actual_elapsed_ns"],
        "pool_admissions_per_logical_second": 4500 / p["logical_timestamp_seconds"],
        "pool_proof_fraction": p["proof_bytes"] / p["packet_bytes"],
        "pool_bytes_per_admission": p["packet_bytes"] / 4500,
        "local_renewal_packet_positions_per_elapsed_second": 1010e9 / r["elapsed_ns"],
        "distinct_renewal_commands": 1,
        "archived_close_to_adoption_window_blocks": a["frozen_plan"]["adoption_start"] - 4144,
        "all_packet_positions": 563 + 1010 + 4224 + 129,
        "all_proof_bytes": (563 + 1010 + 4224 + 129) * PROOF,
        "measured_public_tps": None,
        "measured_model_gain": None,
    }


def check_review(data, p, r, e):
    check(set(data) == {"pool", "renewal", "evaluation"}, "roster")
    pool = data["pool"]
    exact(pool, packets=563, bytes=p["packet_bytes"], proof_bytes=p["proof_bytes"],
          last_nonce=4500, transaction_positions=4500, receipt_head=p["receipt_head"])
    check(0 < pool["stage_median_ns"] <= pool["stage_p95_ns"] <= pool["stage_max_ns"]
          <= pool["stage_ns"] <= p["actual_elapsed_ns"], "timer order")
    exact(data["renewal"], packets=1010, proof_bytes=1010 * PROOF, bytes=50006647,
          renewed=[900, 905, 999], transaction_positions=3, final_tip=r["final_tip"])
    exact(data["evaluation"], packets=4353, proof_bytes=4353 * PROOF, bytes=215510756,
          transaction_positions=8, branch_tip=e["fork_tip"],
          timeline=[[4112, "commit", "candidate", 4106], [4128, "reveal", "commit", 4122],
                    [4144, "dispute", "reveal", 4138], [4150, "dispute", "dispute", 4144],
                    [4224, "round-ended", "adoption-window", 4218]])
    for row in data.values():
        check(len(bytes.fromhex(row["ordered_sha256"])) == 32, "inventory digest")
    return data


def main(paths):
    if paths:
        check(len(paths) == 3, "expected the three native output directories")
        pool, renewal, evaluation = map(Path, paths)
        rows = js(pool/"summary.json"), js(renewal/"summary.json"), js(evaluation/"completion.json")
        scan = review(paths)
    else:
        observe("binaries")
        rows = tuple(observe(k) for k in ("pool", "renew", "eval"))
        scan = observe("packets")
    out = summary(*rows)
    out["packet_review"] = check_review(scan, *rows)
    out["all_packet_bytes"] = sum(x["bytes"] for x in scan.values())
    out["pool_stage_fraction"] = scan["pool"]["stage_ns"] / rows[0]["actual_elapsed_ns"]
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1:])
