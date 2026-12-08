#!/usr/bin/env python3
"""Explicit artificial 3072-wide action-contract controls; no learned/user data."""
from pathlib import Path
import hashlib
import json

Q = 1 << 24
WIDTH = 3072
OUT = Path(__file__).resolve().parent / "semantic_controls"
PAIR = "trnm-hepta-cell-head-signed-dual-unique-maximum-pair-replay-v1"
WORKER = "trnm-hepta-head-unique-maximum-panel-input-v1"
RULE = "cell-head-action-unique-maximum-or-uncertainty-abstain-v1"

def wire(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()

def sha(raw):
    return hashlib.sha256(raw).digest()

def u(value):
    return value.to_bytes(8, "big")

def i(value):
    return value.to_bytes(8, "big", signed=True)

def vector(values):
    return u(len(values)) + b"".join(i(value) for value in values)

def main():
    OUT.mkdir(exist_ok=False)
    source = sha(b"synthetic-3072-unique-action-codec-controls-v1; no user or teacher data")
    encoder = sha(b"hepta.cell-head-dual-identity.feature-space.v1\0"
                  b"cell-head-dual-signed-identity-q24-v1\0"
                  b"owner-supplied-signed-q24-identity-features-v1\0"
                  + source + WIDTH.to_bytes(8, "little"))
    cell = "cell:synthetic-unique-action-contract-7846"
    weights = [0] * (6 * WIDTH)
    weights[5 * WIDTH + 4] = Q
    parent = {"profile": "cell-head-affine-q24-v1", "cell_id": cell, "generation": 1,
              "encoder_digest": list(encoder), "head_digest": [0] * 32,
              "input_width": WIDTH, "action_width": 4, "weights_q24": weights,
              "bias_q24": [Q, 0, 0, 0, 0, 0], "abstain_threshold_q24": Q}
    child = {**parent, "generation": 2, "weights_q24": list(weights),
             "bias_q24": [Q, Q, 0, 0, 0, 0]}
    for row in range(4):
        child["weights_q24"][row * WIDTH + row] = Q
    for head in (parent, child):
        head["head_digest"] = list(sha(
            b"hepta.neuron.cell-head.v1" + u(len(cell.encode())) + cell.encode()
            + u(head["generation"]) + encoder + u(WIDTH) + u(4)
            + i(head["abstain_threshold_q24"]) + vector(head["weights_q24"])
            + vector(head["bias_q24"])))
    raw_p, raw_c = wire(parent), wire(child)
    candidates = ["patch:A", "patch:B", "patch:C", "patch:D"]
    def binding(head, raw):
        return list(sha(wire(["cell-head-dual-owner-identity-feature-binding-v1",
            "owner-supplied-signed-q24-identity-features-v1", list(sha(raw)),
            list(source), WIDTH, candidates, cell, head["generation"],
            list(encoder), head["head_digest"], WIDTH])))
    definitions = [("tie", {}, "patch:A"),
                   ("one-q24-unit-a", {0: 1}, "patch:A"),
                   ("one-q24-unit-b", {1: 1}, "patch:B"),
                   ("unique-c", {2: 2 * Q}, "patch:C"),
                   ("unique-d", {3: 2 * Q}, "patch:D"),
                   ("uncertainty", {0: Q, 4: 2 * Q}, "patch:D"),
                   ("negative-coordinate", {0: -1}, "patch:B")]
    rows = []
    for name, values, _ in definitions:
        v = [0] * WIDTH
        for index, value in values.items():
            v[index] = value
        rows.append({"request_id": "synthetic:" + name, "input_q24": v})
    pair = {"profile": PAIR, "parent_sha256": list(sha(raw_p)),
            "candidate_sha256": list(sha(raw_c)), "source_profile_digest": list(source),
            "parent_binding_digest": binding(parent, raw_p),
            "candidate_binding_digest": binding(child, raw_c),
            "candidate_ids": candidates, "rows": rows}
    raw_pair = wire(pair)
    worker = {"profile": WORKER, "pair_contract_sha256": list(sha(raw_pair)),
              "panels": [{"panel": "future", "request_ids": [r["request_id"] for r in rows[:4]]},
                         {"panel": "retention", "request_ids": [r["request_id"] for r in rows[4:]]}]}
    raw_worker = wire(worker)
    context = sha(b"trnm-hepta-head-q24-input-context-v1\0" + source + encoder + u(WIDTH))
    fingerprints = [sha(b"trnm-hepta-head-q24-input-v1\0" + context + vector(row["input_q24"]))
                    for row in rows]
    exposure = {"profile": "trnm-hepta-head-known-inputs-v1",
                "input_context_digest": list(context),
                "known_input_digests": [list(d) for d in sorted(fingerprints)]}
    identity = {"pair_contract_sha256": list(sha(raw_pair)), "parent_sha256": list(sha(raw_p)),
                "candidate_sha256": list(sha(raw_c)), "parent_generation": 1,
                "candidate_generation": 2, "parent_binding_digest": pair["parent_binding_digest"],
                "candidate_binding_digest": pair["candidate_binding_digest"],
                "candidate_ids": candidates, "input_context_digest": list(context)}
    labels = {"profile": "trnm-hepta-head-unique-maximum-retained-labels-v1",
              "worker_request_sha256": list(sha(raw_worker)), "pair": identity,
              "known_inputs_sha256": list(sha(wire(exposure))), "action_rule": RULE,
              "rows": [{"panel": "future" if n < 4 else "retention",
                        "request_id": row["request_id"], "input_digest": list(fingerprints[n]),
                        "expected_action_id": definitions[n][2]} for n, row in enumerate(rows)]}
    for name, raw in {"parent-artifact.json": raw_p, "candidate-artifact.json": raw_c,
                      "replay-contract.json": raw_pair, "worker-request.json": raw_worker,
                      "labels-all-exposed.json": wire(labels),
                      "known-inputs-all-exposed.json": wire(exposure)}.items():
        (OUT / name).write_bytes(raw)
    provenance = {"profile": "synthetic-unique-maximum-interface-controls-v1",
        "artificial_parameters": True, "training_occurred": False, "user_data": False,
        "teacher_data": False, "all_seven_inputs_exposed": True,
        "independent_future_holdout": False, "source_permission": False,
        "width": WIDTH, "actions": 4, "source_profile_digest": source.hex(),
        "encoder_digest": encoder.hex(), "action_rule": RULE,
        "purpose": "Numerical/action-contract/size/owner-fence controls only; no episode utility claim",
        "files": [{"path": p.name, "bytes": p.stat().st_size,
                   "sha256": sha(p.read_bytes()).hex()} for p in sorted(OUT.iterdir())]}
    (OUT / "PROVENANCE.json").write_text(json.dumps(provenance, indent=2) + "\n")
    print(json.dumps(provenance, indent=2))

if __name__ == "__main__":
    main()
