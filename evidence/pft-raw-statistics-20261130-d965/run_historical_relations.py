"""Replay fixed raw-row controls using the original n8-s17011 PFT material.

No Hepta training, feature forward, final-test read or native ledger execution.
The original candidate/statistics expectations predate this run. Modified cases
deliberately receive new test-only input pins to exercise relations beyond hash
rejection; those pins do not authorize an adversary to replace a real owner's
expectations. Public outputs contain metadata and receipts, not numerical rows.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import datetime
import io
import math
from pathlib import Path
import platform
import struct
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import pft_candidate_readback as identity
import pft_normal_equation_readback as normal
import pft_raw_statistics_readback as reader

OLD_REPORT = "evidence/pft-normal-equation-readback-20261128/NINE_PARENT_NORMAL_EQUATIONS.json"
OLD_REPORT_SHA256 = "8926f1eeb890df6f5efeaee397d490b64c13a90e970ccddec16a5c3327ca549a"
CANDIDATE_SHA256 = "001f322da2ac470f83a9e502971b79e47c0dca3baa9211fc4abd10ba10b115ae"
CONTRIBUTIONS_SHA256 = "75a5cbda912db7841e70227c1f197f14163bd3be048d759d3bd67f8b22575d20"
TRAIN_SHA256 = "a78c3d54b53a9acb79e5394d7147894cffb1015f85eee0c06e35b100ce37362b"
SHARDS = (
    (16, "e1370cae11b8ad905fed061a348ecf9898bd3da8640f5cbc512c126b4e69c81f"),
    (32, "c20c81e3e7bbed593ef17921d153573812b6e01b185a9621e31d5a33d9853c15"),
    (48, "fa7bad148328a2fb77c4271476409ff939f815a5e13849a7bc366ea71639c875"),
    (96, "757d45ef98c8c3adb6ef06193267d207b3bdd2ae739f53066dc2d53cbb6cabd6"),
)
CASES = [
    dict(name="original", expected="normal and raw relation pass"),
    dict(name="targets_reversed", expected="normal passes; Gram/yTy match; RHS differs"),
    dict(name="one_feature_changed", expected="normal passes; Gram differs"),
    dict(name="sample_ids_reversed", expected="raw sample identity/order refused"),
    dict(name="one_packet_missing", expected="complete declared head refused"),
    dict(name="forged_rhs_resolved", expected="re-solved normal equations pass; one raw RHS entry differs"),
    dict(name="paired_rows_permuted", expected="normal and raw relation pass; row provenance still unverified"),
]


def save(path, value):
    with path.open("xb") as output:
        output.write(identity.canonical(value) + b"\n")
        output.flush()


def pinned(path, expected, maximum):
    raw = identity.read_bounded(path, maximum)
    identity.require(identity.sha(raw) == expected, "HISTORICAL_SOURCE_PIN")
    return raw


def outcome(function, *args):
    began, cpu = time.perf_counter_ns(), time.process_time_ns()
    try:
        report = function(*args)
        result = dict(report=report)
    except Exception as error:
        result = dict(error_type=type(error).__name__, error_code=str(error))
    result.update(wall_ns=time.perf_counter_ns() - began, process_cpu_ns=time.process_time_ns() - cpu)
    return result


def check_case(name, normal_result, raw_result):
    nr, rr = normal_result.get("report", {}), raw_result.get("report", {})
    neq = nr.get("normal_equations_consistent_with_supplied_bound_statistics") is True
    joint = rr.get("same_candidate_relation_and_normal_equations_verified") is True
    matrices = rr.get("matrix_comparisons", {})
    mismatches = {key: value["mismatched_entries"] for key, value in matrices.items()}
    if name in ("original", "paired_rows_permuted"):
        return neq and joint and all(rr.get(key) is False for key in normal.FALSE_CLAIMS)
    if name == "targets_reversed":
        return neq and not joint and mismatches.get("gram") == mismatches.get("yty") == 0 and mismatches.get("rhs", 0) > 0
    if name == "one_feature_changed":
        return neq and not joint and mismatches.get("gram", 0) > 0
    if name == "sample_ids_reversed":
        return neq and raw_result.get("error_code") == "PFT_RAW_SAMPLE_IDENTITIES_OR_ORDER"
    if name == "one_packet_missing":
        return normal_result.get("error_code") == raw_result.get("error_code") == "NEQ_INCOMPLETE_OR_DIFFERENT_HEAD"
    if name == "forged_rhs_resolved":
        return neq and not joint and mismatches == {"gram": 0, "rhs": 1, "yty": 0}
    raise ValueError("UNDECLARED_CASE")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("historical_root", type=Path, help="safely extracted original causal-feature archive")
    parser.add_argument("contributions", type=Path, help="exact original 237851-byte contributions")
    parser.add_argument("output", type=Path, help="new directory; existing results are never overwritten")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    sources = {path.name: identity.sha(path.read_bytes()) for path in
               (Path(__file__), Path(reader.__file__), Path(normal.__file__), Path(identity.__file__))}
    save(args.output / "FROZEN_CASES.json", dict(
        schema="trnm-pft-historical-raw-cases-v1", created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        prior_normal_report_sha256=OLD_REPORT_SHA256, original_candidate_sha256=CANDIDATE_SHA256,
        original_contributions_sha256=CONTRIBUTIONS_SHA256, original_train_sha256=TRAIN_SHA256,
        original_shards=[dict(rows=n, sha256=pin) for n, pin in SHARDS],
        raw_protocol_sha256=reader.PROTOCOL_SHA256, source_sha256=sources, cases=CASES,
        fixed_feature_mutation=dict(shard=0, row=0, column=0, add=0.25),
        fixed_rhs_mutation=dict(shard=0, row=0, column=0, add=1.0),
        numeric_observations_started=False, source_rows_authenticated=False,
        modified_case_pins_are_test_only=True, inherited_forward_cost_rerun=False))
    import numpy as np
    prior = reader.decode(pinned(ROOT / OLD_REPORT, OLD_REPORT_SHA256, identity.MAX_BYTES), identity.MAX_BYTES)
    original_expected = next(row["expectations"] for row in prior["reports"] if row["parent"] == "n8-s17011")
    identity.require(original_expected["candidate"]["candidate_sha256"] == CANDIDATE_SHA256
                     and original_expected["contributions_sha256"] == CONTRIBUTIONS_SHA256, "HISTORICAL_EXPECTATIONS")
    candidate_raw = pinned(args.historical_root / "input/HISTORICAL_CANDIDATE.json", CANDIDATE_SHA256, identity.MAX_BYTES)
    packets_raw = pinned(args.contributions, CONTRIBUTIONS_SHA256, normal.MAX_BUNDLE_BYTES)
    identity.require(len(packets_raw) == 237851, "HISTORICAL_CONTRIBUTIONS_SIZE")
    candidate, packets = reader.decode(candidate_raw, identity.MAX_BYTES), reader.decode(packets_raw, normal.MAX_BUNDLE_BYTES)
    body_by_batch = {packet["body"]["batch_id"]: packet["body"] for packet in packets}
    shards = []
    for number, (count, pin) in enumerate(SHARDS):
        path = args.historical_root / f"input/source-shard-{number}.npz"
        # Pin exact bytes before loading, including source labels from the packet.
        shard_bytes = pinned(path, pin, 1024 * 1024)
        with np.load(io.BytesIO(shard_bytes), allow_pickle=False) as data:
            identity.require(set(data.files) == {"x", "y"}, "HISTORICAL_SHARD_FIELDS")
            x, y = data["x"].copy(), data["y"].copy()
        identity.require(x.shape == (count, 41) and y.shape == (count, 3)
                         and x.dtype == y.dtype == np.dtype("float64"), "HISTORICAL_SHARD_SHAPE")
        labels = [identity.sha(identity.canonical([TRAIN_SHA256, number, row])) for row in range(count)]
        order = sorted(range(count), key=lambda row: labels[row])
        ids = [labels[row] for row in order]
        body = body_by_batch[f"shard-{number}"]
        identity.require(body["sample_ids"] == ids and body["source_sha256"] == pin, "HISTORICAL_SAMPLE_OR_SOURCE_PIN")
        shards.append(dict(batch_id=f"shard-{number}", source_sha256=pin,
                           sample_ids=ids, features=x[order].tolist(), targets=y[order].tolist()))
    raw = dict(schema=reader.RAW_SCHEMA, contract_sha256=candidate["contract_sha256"],
               **{key: candidate["contract"][key] for key in
                  ("feature_program_sha256", "normalization_sha256", "time_semantics_sha256")}, shards=shards)
    original_raw_bytes = identity.canonical(raw)
    # The original statistics/candidate pins are not regenerated from submissions.
    # This new raw-format export gets a new explicit, retained input-owner pin.
    save(args.output / "ORIGINAL_INPUTS.json", dict(
        original_candidate_sha256=CANDIDATE_SHA256, original_contributions_sha256=CONTRIBUTIONS_SHA256,
        raw_bundle_sha256=identity.sha(original_raw_bytes), raw_bundle_bytes=len(original_raw_bytes),
        rows=192, dimension=41, outputs=3, normal_equation_expectations=original_expected,
        python=platform.python_version(), numpy=np.__version__,
        raw_export="source NPZ rows sorted by canonical digest([train_sha256,shard,row]); x/y move together",
        training_started=False, original_forward_rerun=False, final_test_opened=False))
    cases = []
    for spec in CASES:
        name = spec["name"]
        c_raw, p_raw, r, expected = candidate_raw, packets_raw, deepcopy(raw), deepcopy(original_expected)
        mutation_cost = None
        if name == "targets_reversed":
            r["shards"][0]["targets"].reverse()
        elif name == "one_feature_changed":
            r["shards"][0]["features"][0][0] += 0.25
        elif name == "sample_ids_reversed":
            r["shards"][0]["sample_ids"].reverse()
        elif name == "one_packet_missing":
            p_raw = identity.canonical(packets[:-1])
            expected["contributions_sha256"] = identity.sha(p_raw)
        elif name == "forged_rhs_resolved":
            began = time.perf_counter_ns()
            modified, c = deepcopy(packets), deepcopy(candidate)
            modified[0]["body"]["rhs"][0][0] += 1.0
            for packet in modified:
                packet["payload_sha256"] = identity.sha(identity.canonical(packet["body"]))
            head = dict(contract_sha256=c["contract_sha256"],
                        batches=sorted([p["body"]["batch_id"], p["payload_sha256"]] for p in modified))
            c["head_material_canonical_json"] = identity.canonical(head).decode()
            c["head"] = identity.sha(identity.canonical(head))
            dimension, outputs = c["weight_shape"]
            gram = [[math.fsum([p["body"]["gram"][i][j] for p in modified] +
                              ([c["contract"]["regularizer"]] if i == j else []))
                     for j in range(dimension)] for i in range(dimension)]
            rhs = [[math.fsum(p["body"]["rhs"][i][j] for p in modified)
                    for j in range(outputs)] for i in range(dimension)]
            c["weight"] = np.linalg.solve(np.asarray(gram), np.asarray(rhs)).tolist()
            c["weight_sha256"] = identity.sha(b"".join(struct.pack("<d", value) for row in c["weight"] for value in row))
            c_raw, p_raw = identity.canonical(c), identity.canonical(modified)
            expected["contributions_sha256"] = identity.sha(p_raw)
            expected["candidate"].update(candidate_sha256=identity.sha(c_raw), head=c["head"], weight_sha256=c["weight_sha256"])
            mutation_cost = time.perf_counter_ns() - began
        elif name == "paired_rows_permuted":
            r["shards"][0]["features"].reverse()
            r["shards"][0]["targets"].reverse()
        r_raw = identity.canonical(r)
        raw_expected = dict(schema=reader.EXPECTED_SCHEMA, protocol_sha256=reader.PROTOCOL_SHA256,
                            normal_equations=expected, raw_shards_sha256=identity.sha(r_raw))
        cases.append((spec, c_raw, p_raw, r_raw, raw_expected, mutation_cost))
    # All variants and admission pins exist before the first numeric observation.
    save(args.output / "CASE_INPUT_PINS.json", [dict(name=spec["name"], candidate_sha256=identity.sha(c),
         contributions_sha256=identity.sha(p), raw_sha256=identity.sha(r), expectations=e,
         test_only_resolve_preparation_wall_ns=cost) for spec, c, p, r, e, cost in cases])
    results = []
    for spec, c, p, r, expected, _ in cases:
        n_result = outcome(normal.verify_normal_equations, c, p, expected["normal_equations"])
        r_result = outcome(reader.verify_raw_statistics, c, p, r, expected)
        result = dict(name=spec["name"], expected=spec["expected"], old_normal_reader=n_result,
                      combined_raw_reader=r_result, expected_outcome_observed=check_case(spec["name"], n_result, r_result))
        save(args.output / (spec["name"] + ".json"), result)
        results.append(result)
        print(spec["name"], result["expected_outcome_observed"], flush=True)
    source_stable = all(identity.sha(path.read_bytes()) == sources[path.name] for path in
                        (Path(__file__), Path(reader.__file__), Path(normal.__file__), Path(identity.__file__)))
    summary = dict(schema="trnm-pft-historical-raw-observations-v1", scope="original historical synthetic-source PFT rows and explicitly modified controls",
                   raw_protocol_sha256=reader.PROTOCOL_SHA256, source_sha256=sources, source_stable=source_stable,
                   prior_normal_report_sha256=OLD_REPORT_SHA256, rows=192, dimension=41, outputs=3,
                   cases=len(results), expected_outcomes_observed=sum(item["expected_outcome_observed"] for item in results),
                   original_rows_sha256=identity.sha(original_raw_bytes), results=results,
                   timing_scope="current readback only; combined reader includes its normal check; independent normal timing is a separate call",
                   inherited_forward_cost_rerun=False, training_or_inference_speedup_claimed=False,
                   sample_identity_authenticity_demonstrated=False,
                   paired_row_permutation_preserves_aggregate_statistics=True,
                   **dict.fromkeys(normal.FALSE_CLAIMS, False))
    save(args.output / "HISTORICAL_RAW_OBSERVATIONS.json", summary)
    return 0 if source_stable and all(item["expected_outcome_observed"] for item in results) else 2


if __name__ == "__main__":
    raise SystemExit(main())
