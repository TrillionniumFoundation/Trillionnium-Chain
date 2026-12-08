#!/usr/bin/env python3
"""Exact-source DAA controls and replay of retained native packet bytes.

This is a bounded audit reproduction.  It does not build or run a native node,
measure a miner's work share, or establish physical or quantum profitability.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile
import time

sys.dont_write_bytecode = True
SOURCE = "59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88"
ARCHIVE_PATH = "evidence/pon-monotone-daa-20261111/native/native-run-d23488c5-v1.tar.gz"
ARCHIVE_SHA256 = "6c33da56842862608e365acb7c69d72175538556a2a76b74254f7b0357de9c81"
ARCHIVE_BYTES = 4657951
ORIGINAL_NATIVE_SOURCE = "d23488c5f9b4a6696c3799b12f14b8af0a1b81fc"
PINNED_FILES = [
    "formal/pon-nakamoto-v1/branch_time_daa_v1.py",
    "formal/pon-nakamoto-v1/test_branch_time_daa_v1.py",
    "formal/pon-nakamoto-v1/joint_consensus_boundaries.py",
    "formal/pon-nakamoto-v1/test_joint_consensus_boundaries.py",
    "formal/pon-nakamoto-v1/quantum_daa_model.py",
    "formal/pon-nakamoto-v1/test_quantum_daa_model.py",
    "formal/pon-nakamoto-v1/native_consensus_reference_v1.py",
    "formal/pon-nakamoto-v1/contract_wire.py",
    "formal/pon-nakamoto-v1/work_oracle.py",
    "scripts/pon_joint_daa_reader.py",
    "scripts/pon_monotone_daa_reader.py",
    "trillionnium/crates/trnm-pon-node/src/consensus.rs",
]
TESTS = [
    "test_branch_time_daa_v1.TemporalRuleTests.test_monotone_compressed_schedule_remains_possible_not_security_proof",
    "test_branch_time_daa_v1.PeriodicCompressionRegressionTests.test_strictly_increasing_legacy_branch_reaches_793_with_positive_spans",
    "test_branch_time_daa_v1.PeriodicCompressionRegressionTests.test_compressed_legacy_replay_preserves_credit_and_current_clock_refusal",
    "test_joint_consensus_boundaries.CostAndWeightCounterexamples.test_quantum_relative_credit_amplification_is_exact_but_conditional",
    "test_joint_consensus_boundaries.CostAndWeightCounterexamples.test_sqrt_per_block_scoring_changes_classical_cost_order",
]
REPORT_HASHES = {
    "pnh1-authenticated": "714d98b9635b1b1bf86526ce910576cc6e7df9a68d2a6f682b962ffe7120754a",
    "pgh2-growth": "9ab95847387344f5158c9f1545dfd6bd9ab74ab07b37f50b4ae418df53bb2497",
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, obj):
    with path.open("x", encoding="utf-8") as out:
        json.dump(obj, out, indent=2, sort_keys=True)
        out.write("\n")


def run_command(args, cwd, output, name, timeout):
    started = time.monotonic()
    record = {"args": args, "cwd": str(cwd), "timeout_seconds": timeout}
    try:
        completed = subprocess.run(args, cwd=cwd, capture_output=True, timeout=timeout)
        record["returncode"] = completed.returncode
        stdout, stderr = completed.stdout, completed.stderr
    except subprocess.TimeoutExpired as error:
        record["returncode"] = None
        record["timed_out"] = True
        stdout, stderr = error.stdout or b"", error.stderr or b""
    (output / (name + ".stdout")).write_bytes(stdout)
    (output / (name + ".stderr")).write_bytes(stderr)
    record["elapsed_seconds"] = time.monotonic() - started
    record["stdout_sha256"] = digest(stdout)
    record["stderr_sha256"] = digest(stderr)
    write_json(output / (name + ".command.json"), record)
    return record


def source_manifest(repo):
    return {path: {"bytes": (repo / path).stat().st_size,
                   "sha256": digest((repo / path).read_bytes())}
            for path in PINNED_FILES}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("repo", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    repo, output = args.repo.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo,
                          check=True, capture_output=True, text=True).stdout.strip()
    if head != SOURCE:
        raise ValueError("unexpected main source: " + head)
    before = source_manifest(repo)
    write_json(output / "source-before.json", {"commit": head, "files": before})
    results = [run_command([sys.executable, "-B", "-m", "unittest", "-v", *TESTS],
                           repo / "formal/pon-nakamoto-v1", output, "five-model-controls", 30)]
    # Byte provenance is the published main blob, checked against its retained
    # original descriptor.  No remote execution or host attestation is inferred.
    archive = subprocess.run(["git", "--no-lazy-fetch", "show", "HEAD:" + ARCHIVE_PATH],
                             cwd=repo, check=True, capture_output=True, timeout=15).stdout
    if len(archive) != ARCHIVE_BYTES or digest(archive) != ARCHIVE_SHA256:
        raise ValueError("retained native archive identity mismatch")
    (output / "retained-native-run.tar.gz").write_bytes(archive)
    extracted = output / "retained-native"
    extracted.mkdir()
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        members = tar.getmembers()
        if len(members) > 1000 or sum(m.size for m in members) > 40000000:
            raise ValueError("retained archive inventory exceeds audit bound")
        for member in members:
            relative = PurePosixPath(member.name)
            if relative.is_absolute() or ".." in relative.parts or not (member.isfile() or member.isdir()):
                raise ValueError("unsafe retained archive member")
            destination = extracted / relative
            if member.isdir():
                destination.mkdir(parents=True, exist_ok=True)
            else:
                destination.parent.mkdir(parents=True, exist_ok=True)
                with destination.open("xb") as sink:
                    sink.write(tar.extractfile(member).read())
    native = extracted / "native-run-d23488c5-v1"
    original = json.loads((native / "source-before.json").read_text())
    if original["tested_commit"] != ORIGINAL_NATIVE_SOURCE:
        raise ValueError("retained native execution source mismatch")
    manifest = json.loads((native / "native-export-manifest.json").read_text())
    manifests = {row["profile"]: row for row in manifest if row["namespace"] == "monotone-daa"}
    input_before = {}
    for profile, report_hash in REPORT_HASHES.items():
        raw_dir = native / "monotone-daa" / profile
        if manifests[profile]["report_sha256"] != report_hash:
            raise ValueError("retained descriptor and preregistered report hash differ")
        for path in sorted(raw_dir.rglob("*")):
            if path.is_file():
                input_before[str(path.relative_to(native))] = {"bytes": path.stat().st_size,
                                                               "sha256": digest(path.read_bytes())}
        results.append(run_command([sys.executable, "-B", str(repo / "scripts/pon_monotone_daa_reader.py"),
                                    "--raw-dir", str(raw_dir), "--expected-report-sha256", report_hash],
                                   repo, output, "replay-" + profile, 180))
    input_after = {path: {"bytes": (native / path).stat().st_size,
                          "sha256": digest((native / path).read_bytes())}
                   for path in input_before}
    after = source_manifest(repo)
    write_json(output / "source-after.json", {"commit": head, "files": after})
    write_json(output / "input-identities.json", {"before": input_before, "after": input_after,
                                                "unchanged": input_before == input_after})
    report = {
        "schema": "trnm-audit-parent-monotonicity-reproduction-v1",
        "reader_source_commit": head,
        "historical_native_source_commit": ORIGINAL_NATIVE_SOURCE,
        "retained_archive_git_path": ARCHIVE_PATH,
        "retained_archive_bytes": len(archive),
        "retained_archive_sha256": digest(archive),
        "reader_commands": results,
        "source_bytes_unchanged": before == after,
        "retained_inputs_unchanged": input_before == input_after,
        "retained_input_files": len(input_before),
        "native_node_executed_in_this_audit": False,
        "host_execution_authenticated": False,
        "wall_clock_mining_cadence_or_cost_measured": False,
        "quantum_attack_profitability_measured": False,
        "cp_cg_cq_or_lifetime_bound_established": False,
        "whole_chain_quantum_qualified": False,
        "production_qualified": False,
        "all_targeted_reproduction_commands_passed": all(r.get("returncode") == 0 for r in results),
    }
    write_json(output / "report.json", report)
    print(json.dumps(report, sort_keys=True))
    return 0 if report["all_targeted_reproduction_commands_passed"] and before == after and input_before == input_after else 1


if __name__ == "__main__":
    raise SystemExit(main())
