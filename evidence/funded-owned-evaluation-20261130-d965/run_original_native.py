#!/usr/bin/env python3
"""Run the native Circuit fee and original/collaborative cost refusals.

The original Rust test performs real controlled development reserve, evaluation,
delivery, payment and reopened-store readback. The companion refusal uses the
same owner with a genuinely signed contract for a different model. A second
refusal changes CPU after successful Python execution and rehashes the delivery.
A third changes COST, attempt and measurement counters and every dependent hash
while preserving the original caller wait4 bytes. This driver does not replace
either native transition or the funded owned evaluator.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
CASES = (
    ("paid", "circuit_evaluation::funded_offline_circuit_evaluation_reopens_paid_native_operation"),
    ("model-refusal", "circuit_evaluation::funded_circuit_model_mismatch_refuses_before_owned_dispatch"),
    ("cost-refusal", "circuit_evaluation::funded_circuit_rehashed_cost_refuses_before_native_charge"),
    ("raw-refusal", "circuit_evaluation::funded_circuit_coordinated_cost_refuses_raw_timeval_before_native_charge"),
)
PINS = {
    "freeze": "269d9ef760fec2feb1c75cd0b08ebfd3dc77e302a148929568c500861de0cdad",
    "request": "7d60577d12d49a10a6896cdef6c9762f7dd40e8d831cdeaf0597c3d626d50276",
    "candidate": "32ee053d020918d0a694c8b9a3a3bcaec3dfd93eed5bb7f98e0b33e46352dac4",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha_file(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(part)
    return result.hexdigest()


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")


def command(out, name, argv, env, timeout):
    before = time.monotonic_ns()
    stdout, stderr = out / (name + ".stdout"), out / (name + ".stderr")
    expired = False
    with stdout.open("xb") as output, stderr.open("xb") as errors:
        try:
            completed = subprocess.run(argv, cwd=ROOT, env=env, stdout=output, stderr=errors, timeout=timeout)
            code = completed.returncode
        except subprocess.TimeoutExpired:
            code, expired = None, True
    result = dict(command=argv, returncode=code, timed_out=expired,
                  wall_ns=time.monotonic_ns() - before, timeout_seconds=timeout,
                  stdout_sha256=sha_file(stdout), stderr_sha256=sha_file(stderr))
    save(out / (name + ".json"), result)
    print(json.dumps(dict(stage=name, **result), sort_keys=True), flush=True)
    return result


def run(out, restored, python, cargo, target):
    require(out.is_absolute() and not out.exists(), "fresh absolute output required")
    require(python.is_absolute() and python.is_file(), "explicit interpreter required")
    require(target.is_absolute(), "explicit private target directory required")
    out.mkdir(mode=0o700)
    restoration_path = restored / "RESTORATION.json"
    restoration = json.loads(restoration_path.read_bytes())
    require(restoration["producer_commit"] == "e088eb8cded407557b7b22abbe4f7fabe72ef4a4"
            and restoration["pins"] == PINS, "original restoration identity differs")
    require(sha_file(restored / "CIRCUIT_FIXTURE.zip")
            == "9ca95174be3f7e24e55164cfc41df15c26a6d17f91357af8ae6d37f986d29aa6",
            "original archive differs")
    listing = ROOT / "evidence/cell-circuit-funded-evaluation-20261123/SOURCE.json"
    require(sha_file(listing) == "3a7dcbb3dca4618fb8f1462dac2a9dc524e0356d987ec3426ca62625260223b6",
            "original source roster differs")
    source = Path(restoration["hepta_source"])
    for entry in json.loads(listing.read_bytes()):
        require(sha_file(source / "scripts/cell_experiments" / entry["path"]) == entry["sha256"],
                "original evaluator source bytes differ")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    tree = subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], cwd=ROOT, text=True).strip()
    require(subprocess.run(["git", "diff", "--quiet", "HEAD"], cwd=ROOT).returncode == 0,
            "native run requires a clean tracked source tree")
    metadata = dict(schema="trnm-funded-owned-native-raw-timeval-run-v1", source_commit=head, source_tree=tree,
                    restoration_sha256=sha_file(restoration_path),
                    python_invocation=str(python), python_elf=str(python.resolve()),
                    python_elf_sha256=sha_file(python.resolve()),
                    cargo=str(cargo), target=str(target), original_test_profile=True,
                    native_cost_validation_schema="trnm-funded-owned-native-cost-validation-v2",
                    charged_cpu_independently_reconstructed=True, raw_caller_wait4_timeval_available=True,
                    cpu_math_reconstructed_from_supplied_wait4_bytes=True, raw_wait4_provenance_authenticated=False,
                    hard_cpu_quota_claimed=False, model_family="hepta-local-routed-circuit-v1",
                    payload_site_startup_authenticated=False, dependency_runtime_closure_verified=False,
                    new_training_executed=False, independently_authenticated_users=0,
                    useful_learning_reward_qualified=False, consensus_credit_authorized=False,
                    production_activation=False)
    save(out / "INPUTS.json", metadata)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", CARGO_TARGET_DIR=str(target), CARGO_BUILD_JOBS="2",
               TRNM_DEV_HEPTA_PYTHON=str(python), TRNM_DEV_HEPTA_SOURCE=str(source),
               TRNM_DEV_HEPTA_MATERIALS=restoration["materials"],
               TRNM_DEV_FREEZE_SHA256=PINS["freeze"], TRNM_DEV_PAIRED_REQUEST_SHA256=PINS["request"],
               TRNM_DEV_CIRCUIT_SHA256=PINS["candidate"])
    versions = command(out, "python-runtime", [str(python), "-I", "-B", "-c",
        "import importlib.metadata,json,sys;print(json.dumps({'python':sys.version,"
        "'packages':{n:importlib.metadata.version(n) for n in ('torch','transformers','peft')}}))"],
        env, 30)
    require(versions["returncode"] == 0, "required original runtime packages unavailable")
    observed = json.loads((out / "python-runtime.stdout").read_bytes())
    require(observed["packages"] == dict(torch="2.9.1+cpu", transformers="4.57.3", peft="0.18.0"),
            "requested historical runtime package versions differ")
    command(out, "pip-freeze", [str(python), "-I", "-m", "pip", "--isolated", "freeze", "--all"], env, 30)
    probe = command(out, "original-namespace", ["/usr/bin/unshare", "-Urn", "--", "/usr/bin/true"], env, 10)
    build = command(out, "build", [str(cargo), "+1.95.0", "test", "--locked", "--manifest-path",
        str(ROOT / "trillionnium/Cargo.toml"), "-p", "trnm-pon-node", "--test", "native_task_operation_v2",
        "--no-run", "--message-format=json"], env, 1800)
    summary = dict(metadata, original_namespace_probe=probe, build=build, cases={},
                   native_development_fee_observed=False, signed_model_mismatch_refused=False,
                   rehashed_cost_refused_before_native_charge=False, raw_timeval_mismatch_refused_before_native_charge=False,
                   native_binding_controls_passed=False,
                   all_cases_passed=False)
    if build["returncode"] == 0:
        artifacts = []
        for line in (out / "build.stdout").read_text().splitlines():
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            if (item.get("reason") == "compiler-artifact" and item.get("executable")
                    and item.get("target", {}).get("name") == "native_task_operation_v2"):
                artifacts.append(item["executable"])
        require(len(artifacts) == 1, "exact native integration test ELF not found")
        binary = Path(artifacts[0])
        summary["native_elf"] = dict(path=str(binary), bytes=binary.stat().st_size, sha256=sha_file(binary))
        controls = command(out, "native-binding-controls", [str(binary), "funded_owned_cost::", "--nocapture"], env, 60)
        controls_log = (out / "native-binding-controls.stdout").read_text()
        summary["native_binding_controls"] = controls
        summary["native_binding_controls_passed"] = (controls["returncode"] == 0
            and "running 7 tests" in controls_log and "7 passed; 0 failed" in controls_log)
        for name, test in CASES:
            env["TRNM_DEV_EVAL_JOB"] = str(out / name)
            result = command(out, name, [str(binary), test, "--exact", "--ignored", "--nocapture"], env, 300)
            log = (out / (name + ".stdout")).read_text()
            result["one_original_test_passed"] = (result["returncode"] == 0
                and "running 1 test" in log and "1 passed; 0 failed" in log)
            summary["cases"][name] = result
        if summary["cases"]["paid"]["one_original_test_passed"]:
            verified = command(out, "paid-readback", [str(python), "-I", "-B", "-c",
                "import pathlib,sys;sys.path.insert(0,sys.argv[1]);"
                "import dev_circuit_evaluation as e;import json;"
                "print(json.dumps(e.verify(pathlib.Path(sys.argv[2])),sort_keys=True))",
                str(ROOT / "scripts"), str(out / "paid")], env, 60)
            summary["paid_readback"] = verified
            validation = json.loads((out / "paid/RUST_COST_VALIDATION.json").read_bytes())
            require(validation["schema"] == "trnm-funded-owned-native-cost-validation-v2"
                    and validation["native_binding_and_owned_statements_checked"] is True
                    and validation["charged_cpu_independently_reconstructed"] is True
                    and validation["raw_caller_wait4_timeval_available"] is True
                    and validation["cpu_math_reconstructed_from_supplied_wait4_bytes"] is True
                    and validation["raw_wait4_provenance_authenticated"] is False
                    and validation["execution_authenticated"] is False,
                    "native binding receipt has the wrong epoch or scope")
            summary["native_validation_receipt_sha256"] = sha_file(out / "paid/RUST_COST_VALIDATION.json")
            summary["native_development_fee_observed"] = verified["returncode"] == 0
        summary["signed_model_mismatch_refused"] = summary["cases"]["model-refusal"]["one_original_test_passed"]
        summary["rehashed_cost_refused_before_native_charge"] = summary["cases"]["cost-refusal"]["one_original_test_passed"]
        raw_refused = summary["cases"]["raw-refusal"]["one_original_test_passed"]
        if raw_refused:
            refusal = json.loads((out / "raw-refusal/NATIVE_COST_REFUSAL.json").read_bytes())
            require(refusal["schema"] == "trnm-native-owned-raw-timeval-refusal-v1"
                    and refusal["reason"] == "OWNED_COST_RAW_TIMEVAL_CPU"
                    and refusal["tampered_cpu_ns"] == refusal["original_cpu_ns"] + 1000
                    and refusal["all_high_level_counters_rehashed"] is True
                    and refusal["original_caller_wait4_bytes_preserved"] is True
                    and refusal["python_execute_succeeded"] is True
                    and refusal["reserved_units"] == 2000
                    and refusal["costs_recorded"] is False
                    and refusal["native_fee_paid"] is False and refusal["refund_issued"] is False,
                    "coordinated raw-timeval refusal differs")
        summary["raw_timeval_mismatch_refused_before_native_charge"] = raw_refused
        summary["all_cases_passed"] = (summary["native_development_fee_observed"]
            and summary["signed_model_mismatch_refused"] and summary["rehashed_cost_refused_before_native_charge"]
            and summary["native_binding_controls_passed"]
            and summary["raw_timeval_mismatch_refused_before_native_charge"])
    save(out / "RESULT.json", summary)
    print(json.dumps({key: summary[key] for key in ("source_commit", "native_development_fee_observed",
        "signed_model_mismatch_refused", "rehashed_cost_refused_before_native_charge",
        "raw_timeval_mismatch_refused_before_native_charge", "native_binding_controls_passed", "all_cases_passed")}, sort_keys=True))
    return summary["all_cases_passed"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("restored", type=Path)
    parser.add_argument("python", type=Path)
    parser.add_argument("--cargo", type=Path, required=True)
    parser.add_argument("--target", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(0 if run(args.output, args.restored, args.python, args.cargo, args.target) else 1)


if __name__ == "__main__":
    main()
