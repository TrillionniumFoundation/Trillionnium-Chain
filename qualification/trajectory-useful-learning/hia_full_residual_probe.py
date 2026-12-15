"""Execute independent HRV1 full-head HIA arithmetic on recorded Rust evidence.

No Rust rebuild, Python-emitter fallback, model selection, PSD or source authority.
The private native scratch buffer may change on refusal; public output may not.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import struct
import subprocess
import sys
import tempfile
import time

Q = 1 << 24
MOMENT_LIMIT, WEIGHT_LIMIT = 1 << 70, 1 << 27
HEADER = struct.Struct("<4sIIIQQ")
NAMESPACE = "trnm_trajectory_head_residual_q72_d65_research_v1"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pack128(values):
    return b"".join(v.to_bytes(16, "little", signed=True) for v in values)


def make_case(name, gram, rhs, weights, prior, ridge, origin):
    n, actions = len(gram), len(weights)
    require(2 <= n <= 65 and 1 <= actions <= 16, "HRV1 shape")
    require(all(len(row) == n for row in gram + rhs + weights + prior), "Incomplete row")
    require(len(rhs) == len(prior) == actions and 1 <= ridge <= 1 << 40, "RHS/ridge shape")
    require(all(abs(x) <= MOMENT_LIMIT for row in gram + rhs for x in row), "Moment range")
    require(all(abs(x) <= WEIGHT_LIMIT for row in weights + prior for x in row), "Parameter range")
    # Independent arbitrary-precision oracle; no implementation of HIA limb code.
    residues = [sum(gram[i][j] * weights[a][j] for j in range(n))
                + Q * (ridge * (weights[a][i] - prior[a][i]) - rhs[a][i])
                for a in range(actions) for i in range(n)]
    require(all(abs(x) < 1 << 104 for x in residues), "Proved Q72 bound differs")
    wire = HEADER.pack(b"HRV1", n, actions, 0, ridge, 0)
    wire += pack128(x for row in gram + rhs for x in row)
    wire += b"".join(struct.pack("<i", x) for row in weights + prior for x in row)
    wire += pack128(residues)
    require(len(wire) == 32 + 16 * n * n + 40 * n * actions, "Frame extent differs")
    return {"name": name, "wire": wire, "expected_status": 0, "dimension": n,
            "actions": actions, "output_capacity": 16 * n * actions + 17,
            "scratch_capacity": 16 * n * actions + 11, "residues": residues,
            "origin": origin, "cross_block_nonzero_entries": sum(
                gram[i][j] != 0 for i in range(n) for j in range(n) if i // 4 != j // 4),
            "moments_at_abs_bound": sum(abs(x) == MOMENT_LIMIT for row in gram + rhs for x in row)}


def moments(rows, n, actions):
    gram, rhs = [[0] * n for _ in range(n)], [[0] * n for _ in range(actions)]
    for x, y in rows:
        require(len(x) == n and len(y) == actions, "Observation shape")
        for i in range(n):
            for j in range(n):
                gram[i][j] += x[i] * x[j]
            for a in range(actions):
                rhs[a][i] += x[i] * y[a]
    return gram, rhs


def synthetic_cases():
    cases = []
    for features in range(1, 65):
        n, actions = features + 1, (features - 1) % 16 + 1
        rows = [([(j % 7 + sample + 1) * (Q // 4) for j in range(features)] + [Q],
                 [(-1 if a % 2 else 1) * (a % 3 + 1) * (Q // 4) for a in range(actions)])
                for sample in range(3)]
        gram, rhs = moments(rows, n, actions)
        weights = [[(-1 if (j + a) % 2 else 1) * (j % 5 + 1) * (Q // 8)
                    for j in range(n)] for a in range(actions)]
        prior = [[-w // 2 for w in row] for row in weights]
        cases.append(make_case(f"dense-features-{features}-actions-{actions}", gram, rhs, weights,
                               prior, 1 if features % 2 else Q,
                               "three synthetic Q24 rows; deliberately unoptimized coefficients"))
    n, actions = 65, 16
    x = [WEIGHT_LIMIT] * 64 + [Q]
    gram = [[(1 << 16) * x[i] * x[j] for j in range(n)] for i in range(n)]
    rhs = [[(1 << 16) * x[i] * (-WEIGHT_LIMIT if a % 2 == 0 else WEIGHT_LIMIT)
            for i in range(n)] for a in range(actions)]
    weights = [[-WEIGHT_LIMIT if a % 2 else WEIGHT_LIMIT] * n for a in range(actions)]
    prior = [[-w for w in row] for row in weights]
    cases.append(make_case("maximum-shape-and-moment-bound", gram, rhs, weights, prior, 1 << 40,
                           "closed-form moments of 65536 identical bounded Q24 rows"))
    near = MOMENT_LIMIT - 1
    gram = [[near * (-1 if (i + j) % 2 else 1) for j in range(n)] for i in range(n)]
    rhs = [[near * (-1 if (a + i) % 2 else 1) for i in range(n)] for a in range(actions)]
    weights = [[(WEIGHT_LIMIT - 1) * (-1 if (a + i) % 2 else 1)
                for i in range(n)] for a in range(actions)]
    cases.append(make_case("signed-high-limb-and-carry-bound", gram, rhs, weights,
                           [[-w for w in row] for row in weights], 1 << 40,
                           "bounded integer matrix; no Q24 observation-origin claim"))
    n, actions = 2, 16
    gram = [[Q**2 if i == j else 0 for j in range(n)] for i in range(n)]
    weights = [[(a - 8) * (Q // 4), (8 - a) * (Q // 8)] for a in range(actions)]
    rhs = [[Q * w for w in row] for row in weights]
    cases.append(make_case("sixteen-action-exact-zero-solution", gram, rhs, weights, weights, Q,
                           "independent exact diagonal normal-equation control"))
    require(all(x == 0 for x in cases[-1]["residues"]), "Zero control differs")
    return cases


def saved_rust_case(seed, input_path, output_path):
    input_raw, output_raw = input_path.read_bytes(), output_path.read_bytes()
    request, response = json.loads(input_raw), json.loads(output_raw)
    fitted = response["central"]
    require(fitted == response["merged"], "Saved pooled/merged Rust outputs differ")
    require(fitted["training_or_publication_permission"] is False, "Rust research scope differs")
    width, actions = request["feature_width"], len(request["action_ids"])
    rows, identifiers = [], set()
    for shard in request["shards"]:
        for row in shard:
            require(row["sample_id"] not in identifiers, "Repeated saved observation")
            identifiers.add(row["sample_id"])
            rows.append((row["features_q24"] + [Q], row["targets_q24"]))
    require(len(rows) == fitted["sample_count"], "Saved sample count differs")
    gram, rhs = moments(rows, width + 1, actions)
    weights = [fitted["weights_q24"][a * width:(a + 1) * width] + [fitted["bias_q24"][a]]
               for a in range(actions)]
    prior = [request["prior_weights_q24"][a * width:(a + 1) * width] + [request["prior_bias_q24"][a]]
             for a in range(actions)]
    current = make_case(f"saved-rust-seed-{seed}", gram, rhs, weights, prior,
                        request["regularization_q24"], "previously executed Rust fit; no new Rust invocation")
    require([str(x) for x in current["residues"]] == fitted["exact_normal_residual_q72"],
            "Saved Rust and Python full-Gram residues differ")
    require(fitted["weights_q24"][actions * width:] == request["prior_weights_q24"][actions * width:]
            and fitted["bias_q24"][actions:] == request["prior_bias_q24"][actions:], "Nonaction rows differ")
    current["saved_rust"] = {"seed": seed, "input_sha256": digest(input_raw),
                             "output_sha256": digest(output_raw), "sample_count": len(rows),
                             "head_digest": fitted["head_digest"], "contract_digest": fitted["contract_digest"],
                             "all_residual_strings_match": True, "new_rust_execution": False}
    return current


def refusal_cases(base):
    n, actions, original = base["dimension"], base["actions"], base["wire"]
    cases = []

    def add(name, at=None, content=b"", status=101, output=None, scratch=None):
        wire = original if at is None else original[:at] + content + original[at + len(content):]
        cases.append({**base, "name": name, "wire": wire, "expected_status": status,
                      "output_capacity": base["output_capacity"] if output is None else output,
                      "scratch_capacity": base["scratch_capacity"] if scratch is None else scratch,
                      "origin": "local numerical/shape refusal; output must remain unchanged"})

    add("dimension-too-small", 4, struct.pack("<I", 1), 100)
    add("dimension-too-large", 4, struct.pack("<I", 66), 100)
    add("action-count-too-large", 8, struct.pack("<I", 17), 100)
    add("reserved-field-nonzero", 12, struct.pack("<I", 1), 100)
    add("ridge-zero", 16, struct.pack("<Q", 0))
    add("ridge-above-bound", 16, struct.pack("<Q", (1 << 40) + 1))
    add("positive-moment-above-bound", 32, (MOMENT_LIMIT + 1).to_bytes(16, "little", signed=True))
    add("negative-moment-below-bound", 32, (-MOMENT_LIMIT - 1).to_bytes(16, "little", signed=True))
    weight_at = 32 + 16 * (n * n + actions * n)
    add("weight-above-bound", weight_at, struct.pack("<i", WEIGHT_LIMIT + 1))
    add("prior-below-bound", weight_at + 4 * actions * n, struct.pack("<i", -WEIGHT_LIMIT - 1))
    add("output-one-byte-short", output=16 * n * actions - 1, status=102)
    add("scratch-one-byte-short", scratch=16 * n * actions - 1, status=102)
    last = int.from_bytes(original[-16:], "little", signed=True)
    add("last-coordinate-claim-differs", len(original) - 16, (last + 1).to_bytes(16, "little", signed=True), 103)
    cross_at = 32 + 16 * (n - 1)
    old = int.from_bytes(original[cross_at:cross_at + 16], "little", signed=True)
    add("cross-block-gram-term-differs", cross_at, (old - 1).to_bytes(16, "little", signed=True), 103)
    return cases


def native_worker():
    import ctypes
    import fcntl
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    request = json.load(sys.stdin)
    raw = Path(request["library"]).read_bytes()
    require(digest(raw) == request["artifact_sha256"], "Artifact identity differs")
    fd = os.memfd_create("hrv1-native-full-head", os.MFD_ALLOW_SEALING)
    try:
        offset = 0
        while offset < len(raw):
            count = os.write(fd, raw[offset:])
            require(count > 0, "Short captured artifact")
            offset += count
        fcntl.fcntl(fd, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
        library = ctypes.CDLL("/proc/self/fd/" + str(fd))
    finally:
        os.close(fd)
    call = library.f0
    call.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
    call.restype = ctypes.c_uint64
    guard, answers = b"hrv1-boundary", []
    for item in request["cases"]:
        payloads = [bytes.fromhex(item["wire_hex"]), b"\xa5" * item["output_capacity"],
                    b"\x5a" * item["scratch_capacity"]]
        buffers = [ctypes.create_string_buffer(guard + p + guard) for p in payloads]
        arguments = []
        for buffer, payload in zip(buffers, payloads, strict=True):
            arguments.extend([ctypes.addressof(buffer) + len(guard), len(payload)])
        tick = time.perf_counter_ns()
        status = call(*arguments)
        elapsed = time.perf_counter_ns() - tick
        observed = []
        for buffer, before in zip(buffers, payloads, strict=True):
            require(buffer.raw[:len(guard)] == guard
                    and buffer.raw[len(guard) + len(before):] == guard + b"\0", "Guard changed")
            observed.append(buffer.raw[len(guard):len(guard) + len(before)])
        require(observed[0] == payloads[0], "Input changed")
        need = item["coordinate_count"] * 16
        require(observed[2][need:] == payloads[2][need:], "Scratch suffix changed")
        answers.append({"name": item["name"], "abi_status": status >> 32,
                        "status": status & 0xffffffff, "output_hex": observed[1].hex(),
                        "scratch_sha256": digest(observed[2]), "input_and_guards_unchanged": True,
                        "scratch_suffix_unchanged": True, "native_call_wall_ns": elapsed})
    print(json.dumps({"artifact_sha256": digest(raw), "cases": answers,
                      "hepta_modules_loaded": [name for name in sys.modules if name.startswith("hepta")]}))


def run(args):
    from hia_residual_probe import pinned_source, build_kernel
    here = Path(__file__).resolve().parent
    source = here / "head_residual_q72_d65.hepta"
    raw = source.read_bytes()
    require(raw.splitlines()[0].decode().endswith(" " + NAMESPACE), "Namespace differs")
    _, compiler, old = pinned_source(args.candidate_repository, args.toolchain_root, args.compiler)
    provenance = {k: v for k, v in old.items() if not k.startswith("source_")}
    provenance["compiler_binding_candidate"] = provenance.pop("candidate_revision")
    provenance.update(new_kernel_namespace=NAMESPACE, new_kernel_sha256=digest(raw),
                      build_driver_sha256=digest((here / "hia_residual_probe.py").read_bytes()))
    cases = synthetic_cases()
    for seed, input_name, output_name in args.rust_pair:
        cases.append(saved_rust_case(int(seed), Path(input_name), Path(output_name)))
    cases.extend(refusal_cases(cases[64]))
    with tempfile.TemporaryDirectory(prefix="hrv1-native-") as temp:
        library, build = build_kernel(raw, compiler, Path(temp))
        request = {"library": str(library), "artifact_sha256": build["artifact_sha256"],
                   "cases": [{"name": c["name"], "wire_hex": c["wire"].hex(),
                              "output_capacity": c["output_capacity"], "scratch_capacity": c["scratch_capacity"],
                              "coordinate_count": c["dimension"] * c["actions"]} for c in cases]}
        process = subprocess.run([sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()), "--native-worker"],
                                 input=json.dumps(request).encode(), capture_output=True, timeout=45, check=True)
        require(not process.stderr, "Native worker diagnostics")
        result = json.loads(process.stdout)
        require(result["artifact_sha256"] == build["artifact_sha256"]
                and result["hepta_modules_loaded"] == []
                and len(result["cases"]) == len(cases), "Execution identity differs")
    observations = []
    for expected, observed in zip(cases, result["cases"], strict=True):
        name = expected["name"]
        require(observed["name"] == name and observed["abi_status"] == 0, "Case/ABI differs: " + name)
        require(observed["status"] == expected["expected_status"], "Status differs: " + name)
        payload = bytes.fromhex(observed.pop("output_hex"))
        count, values = expected["dimension"] * expected["actions"], []
        if expected["expected_status"] == 0:
            wanted = pack128(expected["residues"])
            require(payload == wanted + b"\xa5" * (len(payload) - len(wanted)), "Vector/suffix differs: " + name)
            values = [str(int.from_bytes(payload[i:i + 16], "little", signed=True))
                      for i in range(0, 16 * count, 16)]
        else:
            require(payload == b"\xa5" * len(payload), "Refusal published partial output: " + name)
        observations.append({"name": name, "input_sha256": digest(expected["wire"]),
                             "input_bytes": len(expected["wire"]), "dimension": expected["dimension"],
                             "action_count": expected["actions"], "coordinate_count": count,
                             "origin": expected["origin"], "expected_status": expected["expected_status"],
                             "native_residual_q72_action_major": values, "output_sha256": digest(payload),
                             "cross_four_coordinate_block_nonzero_entries": expected["cross_block_nonzero_entries"],
                             "moments_at_abs_bound": expected["moments_at_abs_bound"],
                             "saved_rust": expected.get("saved_rust"), **observed})
    require(source.read_bytes() == raw and args.compiler.read_bytes() == compiler, "Source/compiler changed")
    good = [c for c in observations if c["status"] == 0]
    return {"schema": "trnm.hia.full-head-q72-research.v1", "status": "PASS",
            "harness_sha256": digest(Path(__file__).read_bytes()), "provenance": provenance,
            "python": platform.python_version(), "machine": platform.machine(), "hia_build": build,
            "case_count": len(observations), "accepted_case_count": len(good),
            "refusal_case_count": len(observations) - len(good),
            "verified_coordinate_count": sum(c["coordinate_count"] for c in good),
            "feature_widths_executed": sorted({c["dimension"] - 1 for c in good}),
            "action_counts_executed": sorted({c["action_count"] for c in good}),
            "saved_rust_seeds_executed": [c["saved_rust"]["seed"] for c in good if c["saved_rust"]],
            "maximum_input_bytes": max(c["input_bytes"] for c in observations),
            "maximum_output_vector_bytes": max(16 * c["coordinate_count"] for c in good),
            "native_timing_scope": "ctypes call only; no compiler, fixture, network or optimizer comparison",
            "observations": observations,
            "claims": {"actual_native_hia_execution": True, "all_full_gram_terms_consumed": True,
                       "signed_i128_residuals_match_arbitrary_precision_oracle": True,
                       "output_unchanged_on_observed_refusals": True, "new_rust_execution": False,
                       "existing_qrr1_kernel_changed": False, "general_compiler_correctness_proved": False,
                       "matrix_psd_authenticated": False, "sample_origin_authenticated": False,
                       "objective_gap_or_model_usefulness_certified_by_kernel": False,
                       "production_or_consensus_admission": False}}


def main():
    if sys.argv[1:] == ["--native-worker"]:
        native_worker()
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-repository", type=Path, required=True)
    parser.add_argument("--toolchain-root", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--rust-pair", nargs=3, action="append", metavar=("SEED", "INPUT", "OUTPUT"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    for field in ("candidate_repository", "toolchain_root", "compiler"):
        setattr(args, field, getattr(args, field).resolve(strict=True))
    require(not args.output.exists(), "Retain previous observation under its original name")
    started = time.perf_counter()
    try:
        report = run(args)
    except Exception as error:
        report = {"schema": "trnm.hia.full-head-q72-research.v1", "status": "FAILED",
                  "error_type": type(error).__name__, "error": str(error),
                  "stderr": getattr(error, "stderr", b"").decode(errors="replace"),
                  "harness_sha256": digest(Path(__file__).read_bytes())}
        args.output.write_text(json.dumps(report, indent=2) + "\n")
        raise
    report["observed_end_to_end_wall_seconds"] = time.perf_counter() - started
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ["status", "case_count", "accepted_case_count",
                     "refusal_case_count", "verified_coordinate_count", "saved_rust_seeds_executed",
                     "observed_end_to_end_wall_seconds"]}))


if __name__ == "__main__":
    main()
