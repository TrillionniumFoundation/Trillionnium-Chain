"""Pure versioned typed-Value serialization differential, never a wire oracle."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from hia.platform.build import new_output, run_native, require_success, inspect_executable
from hia.platform.transport_response.values import value_encode_cases, tape, render
from hia.platform.typed_value_encode_bench_buffers_v1.compose import compose, verify_core, sha

SOURCE = ROOT / "hia/src/experimental/json_typed_value_encode_bench_buffers_v1.hepta"
EXPECTED_SOURCE_SHA = "558320e2e5548af14e14cd81b6d136cdce4822821a448c88df1d1fc670ba8a56"
EXPECTED_NATIVE_SHA = "23e0e7d750218cd73c5309490459e5fbbf80773343d7cbc1ea82d3fcf5bede3b"
CAPACITY_SHA = "e7098bc13378538d90a2e25990c4e344f23db2f9c5c0e43040f950747d2bb818"
RUST_ELF = {
    "default": "97f0137b5e0f2ae0b2d47bbfb2a3599c26473f3fad6e7a2083316b500954b6f8",
    "workspace_precision": "c4378b5cc3abbfa6fc64c5159909903f994277ce2b06230355644acdee6416d5",
}

def emit_record(path: Path, obj):
    text = json.dumps(obj, sort_keys=True, indent=2).encode() + b"\n"
    if b"/data/" in text or b"/home/" in text:
        raise ValueError("nonportable observation")
    path.write_bytes(text)

def rust_positive_values(binary: Path, cases):
    packet = struct.pack("<I", len(cases)) + b"".join(
        struct.pack("<Q", len(payload)) + payload for _, payload, _ in cases
    )
    proc = subprocess.run([str(binary)], input=packet, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=120)
    if proc.returncode or proc.stderr:
        raise ValueError("actual original Rust positive typed reference refused")
    output = proc.stdout
    if len(output) < 4 or struct.unpack_from("<I", output)[0] != len(cases):
        raise ValueError("Rust reference output roster")
    pos, observations = 4, {}
    for name, payload, expected in cases:
        if pos + 8 > len(output):
            raise ValueError("short original Rust typed response")
        n = struct.unpack_from("<Q", output, pos)[0]
        pos += 8
        data = output[pos:pos+n]
        pos += n
        if len(data) != n or data != expected:
            raise ValueError("original Rust positive typed output differs: " + name)
        observations[name] = {"input_bytes": len(payload), "input_sha256": sha(payload),
                              "output_bytes": len(data), "output_sha256": sha(data)}
    if pos != len(output):
        raise ValueError("trailing Rust reference output")
    return observations

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--native-elf", type=Path, required=True)
    p.add_argument("--rust-default", type=Path, required=True)
    p.add_argument("--rust-workspace", type=Path, required=True)
    p.add_argument("--capacity-report", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    out = new_output(a.output)
    raw, source = compose(ROOT)
    if raw != SOURCE.read_bytes() or sha(raw) != EXPECTED_SOURCE_SHA:
        raise ValueError("current independent source identity")
    core = verify_core(raw)
    exe = a.native_elf.read_bytes()
    if sha(exe) != EXPECTED_NATIVE_SHA:
        raise ValueError("independent native artifact identity")
    inspect_executable(exe)
    binaries = {"default": a.rust_default, "workspace_precision": a.rust_workspace}
    for profile, path in binaries.items():
        if sha(path.read_bytes()) != RUST_ELF[profile]:
            raise ValueError("actual Rust binary identity")
    capacity = a.capacity_report.read_bytes()
    if len(capacity) != 736 or sha(capacity) != CAPACITY_SHA:
        raise ValueError("same original synthetic Capacity report identity")
    value = json.loads(capacity)
    if render(value) != capacity:
        raise ValueError("original Capacity typed value bytes")
    cases = value_encode_cases()
    # The only additional record is the already captured public synthetic report.
    cases.append(("same-original-capacity-report", tape(value, outer=0), capacity))
    positives = [(name, payload, expected) for name, payload, expected in cases
                 if isinstance(expected, bytes)]
    negatives = len(cases) - len(positives)
    report = {"schema": "trnm.independent-pure-typed-value-encode-bench-buffers.v1",
              "status": "RUNNING", "source_sha256": sha(raw), "source_bytes": len(raw),
              "core": core, "composition": source, "native_elf_sha256": sha(exe),
              "native_elf_bytes": len(exe), "rust_elf_sha256": RUST_ELF,
              "original_capacity_sha256": CAPACITY_SHA, "original_capacity_bytes": len(capacity),
              "existing_typed_encoding_cases": len(cases)-1,
              "positive_typed_cases_including_capacity": len(positives),
              "existing_typed_refusal_cases": negatives,
              "actual_rust": {}, "actual_native": [],
              "wire_or_admission_tests_executed": False, "crypto_or_auth_tests_executed": False,
              "historical_old_composition_hold_preserved": True,
              "native_selected_in_node": False, "production_activation": False,
              "whole_chain_native": False}
    target = out / "sanitized-observation.json"
    try:
        for profile, binary in binaries.items():
            report["actual_rust"][profile] = rust_positive_values(binary, positives)
            print("RUST_POSITIVE_PASS", profile, len(positives), flush=True)
        for name, payload, expected in cases:
            logical = expected if isinstance(expected, bytes) else b""
            code = len(logical) if isinstance(expected, bytes) else expected
            actual, receipt = run_native(exe, payload, out, "typed-" + name, timeout=30)
            require_success(receipt)
            good = actual == struct.pack("<Q", code) + logical
            row = {"name": name, "status": "PASS" if good else "FAIL",
                   "expected_code": code,
                   "actual_code": int.from_bytes(actual[:8], "little") if len(actual) >= 8 else None,
                   "input_bytes": len(payload), "input_sha256": sha(payload),
                   "output_bytes": max(0, len(actual)-8), "output_sha256": sha(actual[8:]),
                   "exact_full_variable_fixture_output": good,
                   "native_exit_code": receipt["exit_code"], "timed_out": receipt["timed_out"]}
            report["actual_native"].append(row)
            if not good:
                raise ValueError("actual native typed Value output differs: " + name)
        report["status"] = "INDEPENDENT_PURE_TYPED_VALUE_ENCODING_PASS"
        report["same_original_capacity_exact_native_bytes"] = True
    except BaseException as error:
        report["status"] = "HOLD"
        report["failure_class"] = type(error).__name__
        # Failure messages are controlled strings and do not contain source bytes.
        report["failure_stage"] = str(error).split(":")[0]
        emit_record(target, report)
        raise
    emit_record(target, report)
    print("NATIVE_TYPED_PASS", len(report["actual_native"]), "positive", len(positives),
          "refusal", negatives, "same_capacity", CAPACITY_SHA,
          "observation_sha256", sha(target.read_bytes()), flush=True)

if __name__ == "__main__":
    main()
