#!/usr/bin/env python3
"""Recount the frozen exposed domain and its native action receipt.

This is a finite-data proof checker, not an Evaluation-purpose owner, forecast,
source permission, settlement adapter, or new independent benchmark.
"""
from pathlib import Path
import argparse
import hashlib
import itertools
import json

Q = 1 << 24
PINS = {
    "parent-artifact.json": "2f9994d995a81079a885af40dc1e315b50b62d537ea0e5c0be1c5ee9254c8742",
    "candidate-artifact.json": "df4073304bc15d456997e6305aa9eb300cc5a9ab4dee357259323b04a70d4765",
    "all-exposed-domain.json": "aa34e66422f222c6372311e83fd37e18a6f309ac7f2221fce9c10754e76274ae",
}

def load_pinned(root, name):
    raw = (root / name).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == PINS[name], name
    return json.loads(raw)

def scores(head, vector):
    output = []
    for index, bias in enumerate(head["bias_q24"]):
        # One signed division after the complete accumulator, never float and
        # never trunc(dot/Q)+bias: those differ when bias changes the sign.
        accumulator = bias * Q
        for feature, weight in zip(
                vector, head["weights_q24"][index * 10:(index + 1) * 10]):
            accumulator += feature * weight
            assert -(1 << 127) <= accumulator < (1 << 127)
        quotient = abs(accumulator) // Q
        output.append(-quotient if accumulator < 0 else quotient)
    assert all(-8 * Q <= value <= 8 * Q for value in output)
    assert output[-1] >= 0
    return output

def action(head, values, ids):
    if values[-1] > head["abstain_threshold_q24"]:
        return None
    return ids[max(range(6), key=lambda index: values[index])]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--native-result", type=Path, required=True)
    args = parser.parse_args()
    parent = load_pinned(args.fixture, "parent-artifact.json")
    candidate = load_pinned(args.fixture, "candidate-artifact.json")
    domain = load_pinned(args.fixture, "all-exposed-domain.json")
    native = json.loads(args.native_result.read_bytes())
    ids = domain["candidate_ids"]
    assert ids == ["A", "B", "C", "D", "E", "F"]
    assert parent["generation"] == 1 and candidate["generation"] == 2
    assert parent["cell_id"] == candidate["cell_id"] == domain["cell_id"]
    assert all(head["input_width"] == 10 and head["action_width"] == 6
               for head in [parent, candidate])
    consents = ["pending", "granted", "denied"]
    stages = [("start", "None", 3, 7, "A"),
              ("snapshot_ready", "None", 4, 7, "B"),
              ("validated", "False", 5, 8, "F"),
              ("validated", "True", 5, 9, "C"),
              ("committed", "True", 6, 9, "E")]
    expected = {}
    for consent, stage in itertools.product(consents, stages):
        name, validity, stage_index, validity_index, granted_action = stage
        vector = [0] * 10
        vector[consents.index(consent)] = vector[stage_index] = vector[validity_index] = Q
        case = "quota_adjustment:" + name + ":" + validity + ":" + consent
        label = "D" if consent == "pending" else "F" if consent == "denied" else granted_action
        expected[tuple(vector)] = (case, label)
    assert len(expected) == 15
    rows = domain["rows"]
    assert len(rows) == len(native["all_rows"]) == 15
    assert len({tuple(row["input_q24"]) for row in rows}) == 15
    assert {tuple(row["input_q24"]) for row in rows} == set(expected)
    gains, no_gains, negative = [], [], []
    for original, measured in zip(rows, native["all_rows"]):
        vector = original["input_q24"]
        case, label = expected[tuple(vector)]
        assert original["case"] == measured["case"] == case
        assert original["expected_action_id"] == measured["expected_action_id"] == label
        assert original["request_id"] == measured["request_id"]
        assert measured["input_q24"] == vector
        p, c = scores(parent, vector), scores(candidate, vector)
        assert p[:6] == original["parent_logits_q24"]
        assert c[:6] == original["candidate_logits_q24"]
        before, after = action(parent, p, ids), action(candidate, c, ids)
        assert before == measured["parent_action_id"]
        assert after == measured["candidate_action_id"]
        assert original["exposed"] is True and measured["exposed"] is True
        delta = int(after == label) - int(before == label)
        (gains if delta > 0 else negative if delta < 0 else no_gains).append(original["request_id"])
    assert gains == ["typed-next:3", "typed-next:5", "typed-next:11", "typed-next:12", "typed-next:14"]
    assert len(no_gains) == 10 and not negative
    assert native["known_overlap"]["all_15_known_inputs"] is True
    assert not native["known_overlap"]["panel_publication_created"]
    assert not native["known_overlap"]["retained_panel_directory_created"]
    assert "DENSE_EVAL_KNOWN_FUTURE_INPUT" in native["known_overlap"]["actual_error"]
    assert native["duplicate_effective_input_rejected"] is True
    assert native["cold_raw_replay_status"] == "HISTORICAL_ONLY"
    assert native["m12_unsettled"] is True
    for key in ["independent_future_holdout", "evaluation_source_permission",
                "live_original_owner_permission_transferred", "consensus_authority",
                "end_to_end_quality_cost_complete"]:
        assert native[key] is False, key
    commands = native["protocol_command_observations"]
    output = {
        "profile": "signed-dual-known-domain-finite-recount-v1",
        "declared_abstract_domain_size": 15, "exact_original_logit_rows": 15,
        "parent_correct": 10, "candidate_correct": 15,
        "gain_request_ids": gains, "NoGain_request_ids": no_gains,
        "negative_request_ids": negative,
        "accuracy_gain_for_any_distribution_supported_here": "sum(pi(x) for x in gain states)",
        "observed_owned_child_cpu_ns": native["fixed_process_observation"]["cpu_ns"],
        "observed_owned_child_wall_ns": native["fixed_process_observation"]["wall_ns"],
        "observed_outer_command_wall_ns_sum": sum(item["elapsed_ns"] for item in commands),
        "observed_outer_children_cpu_seconds_sum": sum(
            item["children_user_seconds"] + item["children_system_seconds"] for item in commands),
        "full_task_cost_complete": False,
        "future_generalization_proved": False,
        "useful_work_reward_authorized": False,
    }
    print(json.dumps(output, indent=2))

if __name__ == "__main__":
    main()
