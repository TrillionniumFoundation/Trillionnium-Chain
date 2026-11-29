"""Consume the exact desktop causal replay in the existing native PFT owner."""

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import time


ROOT = Path("/home/qian-qi/work/chain-pft-bridge-481716a03823")
RUN = ROOT / "causal-native-v1"
EVIDENCE = RUN / "evidence"
RECORDS = []
RESULT_SHA = "56ae6fe8e03f298dc3f7950e41499b6759d860477940e6650ace11640a6b1c07"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def run(label, command, *, allow_failure=False, environment=None):
    started = time.perf_counter()
    print(json.dumps({"start": label, "command": command}), flush=True)
    with (EVIDENCE / (label + ".stdout")).open("xb") as out, (EVIDENCE / (label + ".stderr")).open("xb") as err:
        process = subprocess.run(command, cwd=RUN, env=environment, stdout=out, stderr=err, timeout=120)
    record = {
        "label": label, "command": command, "exit_code": process.returncode,
        "seconds": time.perf_counter() - started,
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "stdout_sha256": sha(EVIDENCE / (label + ".stdout")),
        "stderr_sha256": sha(EVIDENCE / (label + ".stderr")),
    }
    RECORDS.append(record)
    write(EVIDENCE / "commands.json", RECORDS)
    print(json.dumps(record), flush=True)
    if process.returncode and not allow_failure:
        raise RuntimeError((EVIDENCE / (label + ".stderr")).read_text()[-12000:])
    return process.returncode, (EVIDENCE / (label + ".stdout")).read_text()


def main():
    RUN.mkdir(mode=0o700, exist_ok=False)
    EVIDENCE.mkdir(mode=0o700)
    archive = ROOT / "causal-feature-evidence-v1.tar.gz"
    if sha(archive) != "f12a40f396c0232f9fbab7551dc35d25d0e2753dc062fa0b9a8a7c158c6860ea":
        raise ValueError("desktop execution archive pin differs")
    source = RUN / "causal-evidence"
    source.mkdir(mode=0o700)
    with tarfile.open(archive, "r:gz") as tar:
        tar.extractall(source, filter="data")
    index = json.loads((source / "ARCHIVE_INDEX.json").read_bytes())
    for name, expected in index["files"].items():
        path = source / name
        if path.stat().st_size != expected["bytes"] or sha(path) != expected["sha256"]:
            raise ValueError("desktop execution member differs: " + name)
    replay = source / "run-v1"
    if sha(replay / "RESULT.json") != RESULT_SHA:
        raise ValueError("desktop execution result differs")
    binary = RUN / "native-pft-readout"
    original_binary = ROOT / "retained-binaries/historical-after-decimal-fix"
    if sha(original_binary) != "eda58540fc248a9bce9eca3374345d08d8483a6bdf04f5f69cac0cc629b2ea95":
        raise ValueError("retained native binary differs")
    shutil.copyfile(original_binary, binary)
    binary.chmod(0o500)
    builder = RUN / "prepare_bundle.py"
    original_builder = ROOT / "prepare_causal_bundle_v1.py"
    if sha(original_builder) != "d577e27b65314479cd58bbf5c863a0bd444fc69a9c14c6e2779107ba65eae8ed":
        raise ValueError("reviewed causal builder differs")
    shutil.copyfile(original_builder, builder)
    write(EVIDENCE / "inputs.json", {
        "causal_archive_sha256": sha(archive), "causal_result_sha256": RESULT_SHA,
        "binary_sha256": sha(binary), "builder_sha256": sha(builder),
        "runner_sha256": sha(__file__), "retained_binary_modified": False,
        "native_recompiled": False, "full_runtime_profile_qualified": False,
    })
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
    command = ["/usr/bin/python3", "-B", str(builder), "--archive",
               "/home/qian-qi/chain-pft-historical-481716a03823.tar.gz", "--executable", str(binary),
               "--causal-replay", str(replay)]
    code, _ = run("reject-wrong-causal-result-pin", command + [
        "--causal-replay-result-sha256", "0" * 64, "--output", str(RUN / "rejected-bundle")],
        allow_failure=True, environment=environment)
    if code == 0 or "causal replay result differs from external pin" not in (EVIDENCE / "reject-wrong-causal-result-pin.stderr").read_text():
        raise ValueError("external causal result pin was not enforced")
    bundle = RUN / "bundle"
    run("prepare-actual-causal-bundle", command + [
        "--causal-replay-result-sha256", RESULT_SHA, "--output", str(bundle)], environment=environment)
    expected = sha(bundle / "expectations.json")
    initial = json.loads(run("native-causal-init", [str(binary), "init", str(bundle), str(RUN / "state"), expected])[1])
    # The recovery floor crosses process lifetime through this outer owner.
    cold = json.loads(run("native-causal-cold-predict", [str(binary), "predict", str(bundle), str(RUN / "state"),
        expected, initial["external_recovery_floor_hex"]])[1])
    raw = bytes.fromhex(cold["prediction_f64_le_hex"])
    reference = (bundle / "reference-exact-sum.f64le").read_bytes()
    import numpy as np
    native = np.frombuffer(raw, dtype="<f8")
    exact = np.frombuffer(reference, dtype="<f8")
    blas_raw = (bundle / "reference-blas.f64le").read_bytes()
    blas = np.frombuffer(blas_raw, dtype="<f8")
    source_manifest = json.loads((bundle / "source-manifest.json").read_bytes())
    if source_manifest["causal_feature_execution"]["result_sha256"] != RESULT_SHA:
        raise ValueError("native source lacks the actual replay identity")
    if (bundle / "causal-replay-NATIVE_INPUT.npz").read_bytes() != (replay / "NATIVE_INPUT.npz").read_bytes():
        raise ValueError("native builder did not retain the actual replay input")
    result = {
        "schema": "hcsn-causal-feature-native-observation-v1",
        "desktop_causal_result_sha256": RESULT_SHA,
        "actual_causal_npz_sha256": sha(replay / "NATIVE_INPUT.npz"),
        "actual_causal_feature_binary_sha256": sha(replay / "NATIVE_FEATURES.f64le"),
        "native_source_manifest_sha256": sha(bundle / "source-manifest.json"),
        "native_feature_packet_sha256": sha(bundle / "features.json"),
        "native_expectations_sha256": expected,
        "native_binary_sha256": sha(binary),
        "candidate_sha256": sha(bundle / "candidate.json"),
        "initial_pid": initial["pid"], "cold_predict_pid": cold["pid"],
        "independent_init_and_predict_processes": initial["pid"] != cold["pid"],
        "prediction_shape": cold["prediction_shape"], "prediction_elements": len(native),
        "native_predictions_sha256": hashlib.sha256(raw).hexdigest(),
        "binary64_exact_sum_reference_bytes_equal": raw == reference,
        "exact_sum_max_absolute_difference": float(np.max(np.abs(native - exact))),
        "numpy_blas_bitwise_different_values": int(np.count_nonzero(native.view("<u8") != blas.view("<u8"))),
        "numpy_blas_max_absolute_difference": float(np.max(np.abs(native - blas))),
        "numpy_blas_sign_decisions_differ": int(np.count_nonzero((native >= 0) != (blas >= 0))),
        "causal_feature_program_executed_on_desktop": True,
        "native_consumer_itself_executed_feature_program": cold["feature_program_executed"],
        "native_execution_receipt": cold,
        "native_input_origin": "actual original-program forward execution; original cached shards used only for comparison",
        "original_candidate_bytes_preserved": True,
        "original_normalization_and_time_pins_preserved": True,
        "new_causal_source_and_request_identities": True,
        "full_runtime_profile_qualified": False,
        "execution_receipt_is_cryptographic_attestation": False,
        "live_user_trajectory": False, "final_use_verified": False,
        "consensus_credit_authorized": False, "production_activation": False,
    }
    write(EVIDENCE / "comparison.json", result)
    print(json.dumps(result, indent=2), flush=True)
    if raw != reference or initial["pid"] == cold["pid"] or len(native) != 576:
        raise ValueError("native cold causal readout comparison differs")


if __name__ == "__main__":
    status, reason = "COMPLETED_RESEARCH_ONLY", None
    try:
        main()
    except Exception as error:
        status, reason = "FAILED", repr(error)
        print(reason, flush=True)
    if EVIDENCE.is_dir():
        write(EVIDENCE / "TERMINAL.json", {"status": status, "reason": reason, "commands": RECORDS})
        archive = ROOT / "causal-native-observation-v1.tar.gz"
        with tarfile.open(archive, "x:gz") as tar:
            for name in ("evidence", "bundle", "rejected-bundle", "state", "prepare_bundle.py", "causal-evidence"):
                path = RUN / name
                if path.exists():
                    tar.add(path, arcname=name, recursive=True)
        print(json.dumps({"observation_archive": str(archive), "bytes": archive.stat().st_size,
                          "sha256": sha(archive), "status": status}), flush=True)
    raise SystemExit(0 if status == "COMPLETED_RESEARCH_ONLY" else 2)
