#!/usr/bin/env python3
"""Read-only, source-pinned PoN audit probes; no native/WAN/PQ certification.

Usage: python run_consensus_probe.py /absolute/repository /new/output/directory
Existing outputs are refused. Source imports cannot write bytecode.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import struct
import subprocess
import sys
import time


def main() -> None:
    repo = Path(sys.argv[1]).resolve(strict=True)
    out = Path(sys.argv[2]).resolve()
    out.mkdir(parents=True, exist_ok=False)
    sys.dont_write_bytecode = True
    formal = repo / "formal/pon-nakamoto-v1"
    selected = [
        "formal/pon-nakamoto-v1/work_oracle.py",
        "formal/pon-nakamoto-v1/contract_wire.py",
        "formal/pon-nakamoto-v1/native_consensus_reference_v1.py",
        "formal/pon-nakamoto-v1/test_work_precheck.py",
        "formal/pon-nakamoto-v1/test_native_consensus_reference_v1.py",
        "trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs",
        "trillionnium/crates/trnm-pon-node/src/consensus.rs",
        "config/pon/w1-upstream-security-v1.json",
        "config/pon/w1-qrom-implementation-current-v2.json",
        "config/pon/pq128-lifetime-composition-current-v3.json",
    ]

    def inventory():
        return {p: hashlib.sha256((repo / p).read_bytes()).hexdigest() for p in selected}

    before = inventory()
    git_commit = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    sys.path.insert(0, str(formal))
    w = importlib.import_module("work_oracle")
    native = importlib.import_module("native_consensus_reference_v1")
    target = ((1 << 255) - 1).to_bytes(32, "big")
    # Identity A gives a canonical, nonzero known C=B without computing any W1 trace.
    a = [int(i == j) for i in range(w.N) for j in range(w.N)]
    b = [(i * 7919 + 17) % w.Q for i in range(w.CELLS)]
    task = w.task_id(a, b)
    prefix = b"PNW1" + w.field_bytes(a) + w.field_bytes(b) + w.field_bytes(b)
    challenge = w.H("audit-20261207-challenge", b"fixed-source-only")
    forged = []
    nonce = 0
    for sample in range(8):
        begin = time.process_time_ns()
        trials = 0
        while True:
            trace = w.H("audit-20261207-false-trace", struct.pack("<Q", nonce))
            nonce += 1
            trials += 1
            ticket = w.H("ticket", challenge, trace)
            if ticket <= target:
                break
            if trials > 1_000_000:
                raise RuntimeError("finite search exhausted")
        proof = prefix + trace
        construction_ns = time.process_time_ns() - begin
        begin = time.process_time_ns()
        passed_ticket = w.precheck(challenge, task, target, proof)[3] == ticket
        precheck_ns = time.process_time_ns() - begin
        begin = time.process_time_ns()
        try:
            w.verify(challenge, task, target, proof)
        except ValueError as error:
            outcome = str(error)
        else:
            raise AssertionError("forged trace accepted")
        verification_ns = time.process_time_ns() - begin
        assert outcome == "TRANSCRIPT"
        forged.append({"sample": sample, "hash_trials": trials,
                       "proof_sha256": hashlib.sha256(proof).hexdigest(),
                       "trace": trace.hex(), "ticket": ticket.hex(),
                       "cheap_filter_passed": passed_ticket, "full_result": outcome,
                       "trace_generation_used": False,
                       "construction_cpu_ns": construction_ns,
                       "precheck_cpu_ns": precheck_ns,
                       "full_rejection_cpu_ns": verification_ns})

    useful = []
    for i in range(4):
        c = w.H("audit-20261207-fresh-header", struct.pack("<Q", i))
        proof = w.prove(c, a, b)
        _, product = w.verify(c, task, bytes([255]) * 32, proof)
        assert product == b
        useful.append({"challenge": c.hex(), "trace": proof[-32:].hex(),
                       "product_sha256": hashlib.sha256(w.field_bytes(product)).hexdigest()})
    assert len({r["trace"] for r in useful}) == 4
    assert len({r["product_sha256"] for r in useful}) == 1

    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    suites = []
    for module in ["test_work_precheck", "test_native_consensus_reference_v1"]:
        command = [sys.executable, "-B", "-m", "unittest", "-v", module]
        start = time.monotonic_ns()
        result = subprocess.run(command, cwd=formal, env=env, capture_output=True, timeout=120)
        (out / (module + ".stdout")).write_bytes(result.stdout)
        (out / (module + ".stderr")).write_bytes(result.stderr)
        suites.append({"command": command, "cwd": "formal/pon-nakamoto-v1",
                       "exit_code": result.returncode, "elapsed_ns": time.monotonic_ns() - start,
                       "stdout_sha256": hashlib.sha256(result.stdout).hexdigest(),
                       "stderr_sha256": hashlib.sha256(result.stderr).hexdigest()})
    after = inventory()
    assert before == after, "source changed during probe"
    report = {"schema": "trnm-consensus-readonly-audit-20261207-v1", "source_commit": git_commit,
              "python": platform.python_version(), "platform": platform.platform(),
              "source_sha256_before": before, "source_sha256_after": after,
              "proof_bytes": w.PROOF_BYTES, "target": target.hex(), "task": task.hex(),
              "forged_trace_probe": forged, "same_task_fresh_challenges": useful,
              "test_suites": suites,
              "claims": {"all_forged_traces_rejected": True, "same_task_unique_products": 1,
                         "native_node_executed": False, "native_performance_qualified": False,
                         "wan_executed": False, "work_hardness_qualified": False,
                         "post_quantum_qualified": False, "production_qualified": False}}
    (out / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"source_commit": git_commit, "forged_cases": len(forged),
                      "full_rejections": len(forged), "same_task_challenges": len(useful),
                      "unique_products": 1, "suites": suites,
                      "output": str(out)}, indent=2))
    if any(s["exit_code"] != 0 for s in suites):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
