"""New authored numerical fixtures; no historical data, source authority or training claim."""
import copy
import hashlib
import json
import struct
import sys
from pathlib import Path

Q = 1 << 24
ROOT = Path(sys.argv[1])
ROOT.mkdir()
ARTIFACT = "cell-head-affine-q24-v1"
UNSIGNED = "trnm-hepta-cell-head-pair-replay-v1"
SIGNED = "trnm-hepta-cell-head-signed-dual-pair-replay-v1"
UNIQUE = "trnm-hepta-cell-head-signed-dual-unique-maximum-pair-replay-v1"
SPARSE = "witnessed-cell-sparse-activation-q24-v1"
IDENTITY = "owner-supplied-signed-q24-identity-features-v1"
IDS = ["fresh-q24-action-a", "fresh-q24-action-b"]


def compact(value):
    # Insertion order is the producer's wire struct order.
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode()


def sha(raw):
    return hashlib.sha256(raw).digest()


def seq(raw):
    return list(raw)


def u64(n):
    return struct.pack(">Q", n)


def i64(n):
    return struct.pack(">q", n)


def digest_vector(values):
    return u64(len(values)) + b"".join(i64(n) for n in values)


def encoder(profile, source, width):
    if profile == UNSIGNED:
        preimage = (
            b"hepta.cell-activation-identity.feature-space.v1\0"
            + b"cell-activation-identity-q24-v1\0"
            + SPARSE.encode() + b"\0"
        )
    else:
        preimage = (
            b"hepta.cell-head-dual-identity.feature-space.v1\0"
            + b"cell-head-dual-signed-identity-q24-v1\0"
            + IDENTITY.encode() + b"\0"
        )
    return sha(preimage + source + struct.pack("<Q", width))


def head(profile, source, width, generation, weights, bias):
    cell = "fresh-q24-december-development"
    enc = encoder(profile, source, width)
    threshold = Q // 2
    flat = [n for row in weights for n in row]
    head_digest = sha(
        b"hepta.neuron.cell-head.v1"
        + u64(len(cell.encode())) + cell.encode()
        + u64(generation) + enc + u64(width) + u64(2)
        + i64(threshold) + digest_vector(flat) + digest_vector(bias)
    )
    return dict(
        profile=ARTIFACT, cell_id=cell, generation=generation,
        encoder_digest=seq(enc), head_digest=seq(head_digest), input_width=width,
        action_width=2, weights_q24=flat, bias_q24=bias,
        abstain_threshold_q24=threshold,
    )


def binding(profile, model, artifact, source):
    if profile == UNSIGNED:
        material = [
            "cell-action-head-affine-q24-toward-zero-v1", SPARSE, seq(artifact),
            seq(source), model["input_width"], IDS, model["cell_id"],
            model["generation"], model["generation"], model["encoder_digest"],
            model["head_digest"], model["input_width"],
        ]
    else:
        material = [
            "cell-head-dual-owner-identity-feature-binding-v1", IDENTITY,
            seq(artifact), seq(source), model["input_width"], IDS, model["cell_id"],
            model["generation"], model["encoder_digest"], model["head_digest"],
            model["input_width"],
        ]
    return seq(sha(compact(material)))


def toward_zero(n):
    return n // Q if n >= 0 else -((-n) // Q)


def oracle(model, row):
    width = model["input_width"]
    scores = [
        toward_zero(
            bias * Q
            + sum(row[k] * model["weights_q24"][i * width + k] for k in range(width))
        )
        for i, bias in enumerate(model["bias_q24"])
    ]
    return dict(
        logits_q24=scores[:2], value_q24=scores[2], uncertainty_q24=scores[3],
        abstain=scores[3] > model["abstain_threshold_q24"],
    )


def make(name, profile, width, parent_weights, child_weights, bias, vectors,
         child_generation=12, child_bias=None, expected_error=None,
         mutate=None):
    source = sha(("fresh-q24-v1/" + ("unsigned" if profile == UNSIGNED else "signed")).encode())
    parent = head(profile, source, width, 11, parent_weights, bias)
    candidate = head(profile, source, width, child_generation, child_weights,
                     bias if child_bias is None else child_bias)
    praw, craw = compact(parent), compact(candidate)
    rows = [dict(request_id=f"fresh-row-{i}", input_q24=row) for i, row in enumerate(vectors)]
    contract = dict(
        profile=profile, parent_sha256=seq(sha(praw)), candidate_sha256=seq(sha(craw)),
        source_profile_digest=seq(source),
        parent_binding_digest=binding(profile, parent, sha(praw), source),
        candidate_binding_digest=binding(profile, candidate, sha(craw), source),
        candidate_ids=IDS, rows=rows,
    )
    if mutate:
        mutate(contract)
    raw = compact(contract)
    expected = dict(
        contract_sha256=sha(raw).hex(), parent_sha256=sha(praw).hex(),
        candidate_sha256=sha(craw).hex(), result_profile=profile+"/result",
        expected_error=expected_error,
        rows=[] if expected_error else [
            dict(request_id=row["request_id"], parent=oracle(parent,row["input_q24"]),
                 candidate=oracle(candidate,row["input_q24"])) for row in rows
        ],
    )
    for label, value in [("parent",praw),("candidate",craw),("contract",raw),("expected",compact(expected))]:
        (ROOT/f"{name}-{label}.json").write_bytes(value)


unsigned_parent = [[Q//2+1,-Q//4,1,0,0],[-(Q//3),Q//2,0,1,0],[0,Q//8,0,0,0],[0,0,0,0,0]]
unsigned_child = copy.deepcopy(unsigned_parent)
unsigned_child[0][0] = -(Q//2+1)
unsigned_child[1][1] = Q//3
unsigned_bias = [0,Q//8,-Q//4,Q//2]
unsigned_rows = [[Q//2+1,Q,1,0,Q//4],[0,Q//2,1,Q//8,Q]]
signed_parent = [[Q//2+1,-Q//4],[-(Q//3),Q//2],[Q//8,-Q//16],[0,0]]
signed_child = copy.deepcopy(signed_parent)
signed_child[0][0] = -(Q//2+1)
signed_child[1][1] = Q//3+1
signed_bias = [0,0,-Q//4,Q//2]
signed_rows = [[-(Q//2+1),Q],[Q//2+1,-1],[0,0],[1,0]]
make("unsigned",UNSIGNED,5,unsigned_parent,unsigned_child,unsigned_bias,unsigned_rows)
make("signed",SIGNED,2,signed_parent,signed_child,signed_bias,signed_rows)
make("unique",UNIQUE,2,signed_parent,signed_child,signed_bias,signed_rows)
make("unsigned-negative",UNSIGNED,5,unsigned_parent,unsigned_child,unsigned_bias,
     [[-1,0,0,0,0]],expected_error="HEAD_INPUT")
make("duplicate-row",SIGNED,2,signed_parent,signed_child,signed_bias,signed_rows[:2],
     expected_error="HEAD_INPUT",mutate=lambda c:c["rows"][1].update(request_id=c["rows"][0]["request_id"]))
make("binding-drift",SIGNED,2,signed_parent,signed_child,signed_bias,signed_rows,
     expected_error="HEAD_ORDERED_BINDING",mutate=lambda c:c["candidate_ids"].reverse())
make("generation-gap",SIGNED,2,signed_parent,signed_child,signed_bias,signed_rows,
     child_generation=13,expected_error="HEAD_PARENT_RELATION")
make("auxiliary-drift",SIGNED,2,signed_parent,signed_child,signed_bias,signed_rows,
     child_bias=[0,0,-Q//4+1,Q//2],expected_error="HEAD_FROZEN_AUXILIARY")
overflow = [[8*Q,8*Q],[0,0],[0,0],[0,0]]
make("output-overflow",SIGNED,2,overflow,overflow,[0,0,0,Q//2],[[8*Q,8*Q]],expected_error="HEAD_OUTPUT_RANGE")
print("authored fixture files",len(list(ROOT.iterdir())))
