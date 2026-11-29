"""Preserve one sealed historical candidate and its actual cached feature rows.

This creates explicit research input, comparison pins and canonical TCV1 data.
It does not turn synthetic-source caches into user trajectories or authorize
FinalUse. The retained candidate bytes are never reserialized or retrained.
"""

import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import tarfile

import numpy as np


ARCHIVE_SHA256 = "f82a4f8d93ee940dff82c2c06a5c9492348bf6f589ae594d538aa40d42f79b28"
CANDIDATE_SHA256 = "001f322da2ac470f83a9e502971b79e47c0dca3baa9211fc4abd10ba10b115ae"
FAMILY = b"hcsn-pft-readout-research-v1"
LOADER = "trnm.pft.native-pinned-json-loader.v1"
NUMERIC = "trnm.pft.binary64-rounded-products-exact-sum-rne.v1"
SELECTED = "trnm.pft.selected-research-readout.v1"
NO_TOKENIZER = bytes.fromhex("1c27e04702200ef16734dda728b803805be35ab3ab60a0bb11fb977af21c2168")
CHUNK = 16384


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=True).encode("ascii")


def sha(raw):
    return hashlib.sha256(raw).digest()


def digest(value):
    return sha(canonical(value)).hex()


def number(value, width):
    return value.to_bytes(width, "big")


def context(contract, parent, runtime):
    return bytes([len(FAMILY)]) + FAMILY + b"".join([
        bytes.fromhex(contract["parent_model_sha256"]), parent, NO_TOKENIZER,
        sha(canonical(contract)), runtime,
    ])


def closure(ctx, payload, name, role, profile, chunks):
    pieces = [payload[i:i + CHUNK] for i in range(0, len(payload), CHUNK)]
    assert pieces
    wire = b"TCM1" + ctx + number(len(payload), 8) + sha(payload) + number(CHUNK, 4)
    wire += number(len(pieces), 4)
    for piece in pieces:
        wire += number(len(piece), 4) + sha(piece)
        chunks[sha(piece).hex()] = piece
    mid = sha(b"trnm.cell-manifest.v1\0" + wire)
    release = b"TCR1" + ctx + number(1, 4) + mid
    closed = b"TCD1" + number(1, 8) + profile + number(len(release), 4) + release
    closed += number(1, 2) + number(0, 2) + number(1, 2)
    closed += number(len(name), 2) + name + bytes([role]) + mid + sha(payload)
    closed += number(len(payload), 8) + number(0, 2)
    return closed, (mid, wire)


def prepare(archive, executable, output, *, causal_replay=None, causal_replay_result_sha256=None):
    if (causal_replay is None) != (causal_replay_result_sha256 is None):
        raise ValueError("causal replay directory and external result pin are both required")
    archive_raw = archive.read_bytes()
    if sha(archive_raw).hex() != ARCHIVE_SHA256:
        raise ValueError("exact historical archive changed")
    output.mkdir(parents=True, exist_ok=False)
    (output / "chunks").mkdir()
    prefix = "n8-s17011"
    candidate_member = f"runs/attempt-1/historical/{prefix}/forward-candidate.json"
    original_member = f"originals/ring/evidence/{prefix}/ring/MANIFEST.json"
    with tarfile.open(fileobj=io.BytesIO(archive_raw)) as tar:
        candidate_raw = tar.extractfile(candidate_member).read()
        if sha(candidate_raw).hex() != CANDIDATE_SHA256:
            raise ValueError("original candidate bytes changed")
        candidate = json.loads(candidate_raw)
        contract = candidate["contract"]
        original_raw = tar.extractfile(original_member).read()
        original = json.loads(original_raw)
        binding = original["objective_binding"]
        xs, ys, sources, ids = [], [], [], []
        for i, entry in enumerate(original["peers"]):
            member = f"shards/{prefix}/shard{i}.npz"
            raw = tar.extractfile(member).read()
            if sha(raw).hex() != entry["sha256"]:
                raise ValueError("original shard bytes changed")
            with np.load(io.BytesIO(raw), allow_pickle=False) as data:
                x, y = data["x"].astype(np.float64), data["y"].astype(np.float64)
            row_ids = [digest([binding["train_sha256"], i, j]) for j in range(len(x))]
            xs.append(x)
            ys.append(y)
            ids.extend(row_ids)
            sources.append(dict(member=member, sha256=sha(raw).hex(), rows=len(x), row_ids=row_ids))
            (output / f"source-shard-{i}.npz").write_bytes(raw)
    x, y = np.vstack(xs), np.vstack(ys)
    replay_files = {}
    replay_lineage = None
    if causal_replay is not None:
        result_raw = (causal_replay / "RESULT.json").read_bytes()
        if sha(result_raw).hex() != causal_replay_result_sha256:
            raise ValueError("causal replay result differs from external pin")
        result = json.loads(result_raw)
        if (
            result["schema"] != "hcsn-causal-feature-replay-observation-v1"
            or result["status"] != "completed"
            or result["constructed_splits"] != ["train"]
            or any(result[name] is not True for name in (
                "feature_program_executed", "original_training_cache_replayed",
                "native_input_ready", "parent_unchanged",
            ))
            or any(result[name] is not False for name in (
                "training_reexecuted", "candidate_replaced", "live_user_trajectory",
                "final_use_verified", "consensus_credit_authorized",
            ))
            or result["raw_train_input_digest"] != result["original_raw_train_input_digest"]
            or result["original_train_cache_sha256"] != binding["train_sha256"]
            or result["original_parent_digest"] != contract["parent_model_sha256"]
            or any(result[name] != contract[name] for name in (
                "feature_program_sha256", "normalization_sha256", "time_semantics_sha256",
            ))
        ):
            raise ValueError("causal replay identity or scope differs")
        for name in ("NATIVE_INPUT.npz", "NATIVE_FEATURES.f64le", "RAW_TRAIN_INPUTS.npz", "RAW_TRAIN_IDS.json", "REPLAY_TRAIN_FEATURES.npz"):
            raw = (causal_replay / name).read_bytes()
            if len(raw) != result["files"][name]["bytes"] or sha(raw).hex() != result["files"][name]["sha256"]:
                raise ValueError("causal replay artifact changed: " + name)
            replay_files["causal-replay-" + name] = raw
        with np.load(io.BytesIO(replay_files["causal-replay-NATIVE_INPUT.npz"]), allow_pickle=False) as data:
            actual_x, actual_y = data["x"], data["y"]
        if (
            actual_x.dtype != x.dtype or actual_x.shape != x.shape
            or actual_y.dtype != y.dtype or actual_y.shape != y.shape
            or actual_x.tobytes(order="C") != x.tobytes(order="C")
            or actual_y.tobytes(order="C") != y.tobytes(order="C")
            or np.asarray(actual_x, dtype="<f8").tobytes(order="C") != replay_files["causal-replay-NATIVE_FEATURES.f64le"]
        ):
            raise ValueError("causal replay features differ from the sealed candidate's original inputs")
        # The consumed arrays come from this actual forward execution artifact.
        x, y = actual_x, actual_y
        replay_files["causal-replay-RESULT.json"] = result_raw
        replay_lineage = dict(
            result_sha256=causal_replay_result_sha256,
            runner_sha256=result["runner_sha256"], runtime=result["runtime"],
            source_receipt_sha256=result["source_receipt_sha256"],
            parent_checkpoint_sha256=result["parent_identity"]["input_sha256"]["checkpoint.pt"],
            original_program_protocol_sha256=result["original_program_protocol_sha256"],
            raw_train_input_digest=result["raw_train_input_digest"],
            time_execution=result["time_execution"],
            artifacts={name: sha(raw).hex() for name, raw in replay_files.items()},
            execution_receipt_is_cryptographic_attestation=False,
        )
    w = np.asarray(candidate["weight"], dtype=np.float64)
    if x.shape != (192, 41) or w.shape != (41, 3):
        raise ValueError("historical dimensions changed")
    if sha(np.asarray(w, dtype="<f8").tobytes(order="C")).hex() != candidate["weight_sha256"]:
        raise ValueError("original binary64 weight bytes changed")
    if contract["normalization_sha256"] != digest(dict(transform=binding["feature_transform"], scale=binding["scale"])):
        raise ValueError("original normalization identity differs")
    if contract["time_semantics_sha256"] != digest(dict(original_protocol=binding["protocol_sha256"], scope="frozen final-state cache; no time resampling")):
        raise ValueError("original frozen-time identity differs")
    if candidate["contract_sha256"] != sha(canonical(contract)).hex():
        raise ValueError("original contract identity differs")
    source = dict(
        schema="pft-historical-expanded-source-v1", archive_sha256=ARCHIVE_SHA256,
        candidate_member=candidate_member, original_manifest_sha256=sha(original_raw).hex(),
        original_training_cache_sha256_declared=binding["train_sha256"], shards=sources,
        order="shard index ascending, original row order within each shard",
        original_raw_training_cache_replayed=False, live_user_trajectory=False,
    )
    if replay_lineage is not None:
        source.update(
            original_raw_training_cache_replayed=True,
            feature_payload_origin="actual causal replay NATIVE_INPUT.npz",
            causal_feature_execution=replay_lineage,
        )
    source_raw = canonical(source)
    request = digest(["pft-historical-selected-readout-v1", CANDIDATE_SHA256, sha(source_raw).hex()])
    features = dict(
        schema="pft-feature-input-v1", model_family=FAMILY.decode(), request_id=request,
        contract_sha256=candidate["contract_sha256"],
        feature_program_sha256=contract["feature_program_sha256"],
        normalization_sha256=contract["normalization_sha256"],
        time_semantics_sha256=contract["time_semantics_sha256"],
        source_sha256=sha(source_raw).hex(), row_ids=ids, features=x.tolist(),
    )
    features_raw = canonical(features)
    exact = np.array([[math.fsum(float(a) * float(b) for a, b in zip(row, w[:, col])) for col in range(3)] for row in x])
    blas = x @ w
    reference = np.linalg.lstsq(
        np.vstack((x, np.sqrt(contract["regularizer"]) * np.eye(x.shape[1]))),
        np.vstack((y, np.zeros(w.shape))), rcond=None,
    )[0]
    if not np.allclose(w, reference, rtol=1e-7, atol=1e-7):
        raise ValueError("historical candidate does not match independent augmented least squares")
    review = dict(
        schema="pft-historical-research-readout-review-v1", candidate_sha256=CANDIDATE_SHA256,
        source_manifest_sha256=sha(source_raw).hex(), independent_augmented_lstsq_rtol=1e-7,
        independent_augmented_lstsq_atol=1e-7, max_weight_difference=float(np.max(np.abs(w-reference))),
        numeric_profile=NUMERIC, numpy_version=np.__version__,
        numpy_blas_bitwise_equal_to_exact_sum=blas.tobytes()==exact.tobytes(),
        numpy_blas_max_abs_difference=float(np.max(np.abs(blas-exact))),
        numpy_blas_decisions_differ=int(np.count_nonzero((blas>=0)!=(exact>=0))),
        independent_efficacy_evaluation=False, training_reexecuted=False,
        real_user_adoption=False, final_use_verified=False, consensus_credit_authorized=False,
        decision="operator requests bounded historical research readout only",
    )
    if replay_lineage is not None:
        review.update(feature_program_executed=True, causal_replay_result_sha256=causal_replay_result_sha256)
    review_raw = canonical(review)
    binary_sha = sha(executable.read_bytes())
    environment = canonical(dict(
        schema="pft-historical-research-runtime-observation-v1", executable_file_sha256=binary_sha.hex(),
        numeric_profile=NUMERIC, native_loader_profile=LOADER,
        chain_base_commit="dd6f8e1ed86fb0f850cd9f52aeb6b5baed0438b1",
        full_runtime_dependencies_inventoried=False, host_authorization_verified=False,
        production_activation=False,
    ))
    origin = sha(b"trnm.pft.historical-research-origin.v1\0" + bytes.fromhex(contract["parent_model_sha256"]))
    chunks = {}
    env, env_manifest = closure(
        context(contract, origin, sha(b"trnm.pft.historical-research-runtime-reference.v1\0")),
        environment, b"research/native-observation.json", 6,
        sha(b"trnm.pft.historical-research-environment.v1\0"), chunks,
    )
    env_id = sha(b"trnm.cell-dependency-closure.v1\0" + env)
    selected_profile = sha(b"\0".join(v.encode() for v in (SELECTED, FAMILY.decode(), LOADER, NUMERIC)) + b"\0")
    model_closure, model_manifest = closure(context(contract, origin, env_id), candidate_raw,
        b"pft/online-candidate.json", 1, selected_profile, chunks)
    router = sha(b"trnm.cell-model-router-roster.v1\0" + number(0, 2))
    model = b"TMR1" + number(len(model_closure), 4) + model_closure + router + number(0, 1)
    version = b"TCV1" + number(len(model), 4) + model + number(len(env), 4) + env + number(2, 2)
    for _, wire in sorted((model_manifest, env_manifest)):
        version += number(len(wire), 4) + wire
    expectations = dict(
        schema="trnm-pft-historical-selected-bridge-v1", research_only=True,
        candidate_sha256=CANDIDATE_SHA256, contract_sha256=candidate["contract_sha256"],
        head=candidate["head"], weight_sha256=candidate["weight_sha256"],
        **{name:contract[name] for name in ("parent_model_sha256", "feature_program_sha256", "normalization_sha256", "objective_sha256", "time_semantics_sha256")},
        loader_profile=LOADER, numeric_profile=NUMERIC, dimension=41, outputs=3, rows=192,
        request_id=request, source_sha256=sha(source_raw).hex(), row_ids_sha256=digest(ids),
        feature_binary_sha256=sha(np.asarray(x,dtype="<f8").tobytes(order="C")).hex(),
        feature_packet_sha256=sha(features_raw).hex(), version_wire_sha256=sha(version).hex(),
        version_commitment_sha512=hashlib.sha512(b"TRNM/Cell/CompleteVersion/v1\0"+version).hexdigest(),
        research_review_sha512=hashlib.sha512(review_raw).hexdigest(),
        execution={name:digest(["local-research-only",name]) for name in ("network","consensus","fees","root_authority","protocol_configuration")},
        policy={name:digest(["local-historical-research-owner",name,CANDIDATE_SHA256]) for name in ("node","policy","scope")},
    )
    expectations["execution"]["node_software"] = binary_sha.hex()
    files = {
        "candidate.json":candidate_raw, "features.json":features_raw,
        "source-manifest.json":source_raw, "original-manifest.json":original_raw,
        "review.json":review_raw, "environment.json":environment,
        "version.tcv1":version, "expectations.json":canonical(expectations),
        "reference-exact-sum.f64le":np.asarray(exact,dtype="<f8").tobytes(order="C"),
        "reference-blas.f64le":np.asarray(blas,dtype="<f8").tobytes(order="C"),
        **replay_files,
    }
    for name, raw in files.items():
        (output/name).write_bytes(raw)
    for name, raw in chunks.items():
        (output/"chunks"/name).write_bytes(raw)
    report = dict(
        schema="pft-historical-native-bundle-prepared-v1", expected_sha256=sha(files["expectations.json"]).hex(),
        candidate_original_bytes_preserved=True, archive_sha256=ARCHIVE_SHA256,
        candidate_sha256=CANDIDATE_SHA256, original_feature_shape=list(x.shape),
        original_weight_shape=list(w.shape), files={name:dict(bytes=len(raw),sha256=sha(raw).hex()) for name,raw in files.items()},
        chunks={name:len(raw) for name,raw in chunks.items()},
        source_scope="historical synthetic-source HCSN training caches",
        native_executed=False, final_use_verified=False, consensus_credit_authorized=False,
    )
    if replay_lineage is not None:
        report.update(feature_program_executed=True, causal_replay_result_sha256=causal_replay_result_sha256)
    (output/"PREPARED.json").write_bytes(canonical(report)+b"\n")
    print(json.dumps(report,indent=2))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("archive","executable","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--causal-replay", type=Path)
    parser.add_argument("--causal-replay-result-sha256")
    args=parser.parse_args()
    prepare(args.archive,args.executable,args.output, causal_replay=args.causal_replay,
            causal_replay_result_sha256=args.causal_replay_result_sha256)
