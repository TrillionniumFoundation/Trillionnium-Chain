"""Bounded numerical qualification of one Q24 HIA coordinate, not an owner.

The frozen compiler-source manifest authenticates the restored upstream subset.
No Node, reward path, model training, native selfhost compiler or whole-project
qualification is performed. Native calls execute in one disposable subprocess.
"""

import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/verification/q24_ridge_residual.hepta"
MANIFEST = ROOT / "hia/qualification/q24_residual_48de/compiler_sources.json"
Q, W_BOUND, S_BOUND, L_BOUND = 1 << 24, 8 << 24, 1 << 62, 1_000_000 << 24
SEED = 48_032_971
FRAME = struct.Struct("<4sI4i4qQiIq")
CANARY, MARK, SCRATCH = b"guard-boundary!!", b"\xa5", b"scratch-stays"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def frame(index, weights, gram, ridge, prior, rhs):
    residual = sum(w * s for w, s in zip(weights, gram, strict=True))
    residual += Q * (ridge * (weights[index] - prior) - rhs)
    assert abs(residual) < (1 << 97)
    wire = FRAME.pack(b"QRR1", index, *weights, *gram, ridge, prior, 0, rhs)
    return wire + residual.to_bytes(16, "little", signed=True)


def python_reference(wire, capacity):
    """Arbitrary-precision formula; no limb algorithm or HIA interpreter."""
    if len(wire) != 96:
        return 100, b""
    values = FRAME.unpack(wire[:80])
    magic, index, weights, gram = values[0], values[1], values[2:6], values[6:10]
    ridge, prior, reserved, rhs = values[10:]
    if magic != b"QRR1" or index > 3 or reserved:
        return 100, b""
    if (any(abs(w) > W_BOUND for w in (*weights, prior))
            or any(abs(s) > S_BOUND for s in (*gram, rhs))
            or not 1 <= ridge <= L_BOUND):
        return 101, b""
    residual = sum(w * s for w, s in zip(weights, gram, strict=True))
    residual += Q * (ridge * (weights[index] - prior) - rhs)
    output = residual.to_bytes(16, "little", signed=True)
    if output != wire[80:]:
        return 103, b""
    if capacity < 16:
        return 102, b""
    return 0, output


def vectors():
    valid = []

    def add(name, index, weights, gram, ridge, prior, rhs):
        valid.append((name, frame(index, weights, gram, ridge, prior, rhs)))

    for index in range(4):
        add(f"zero-{index}", index, [0] * 4, [0] * 4, 1, 0, 0)
    weights = [-W_BOUND, -W_BOUND + 1, -1, 0, 1, W_BOUND - 1, W_BOUND]
    grams = [-S_BOUND, -S_BOUND + 1, -(2**32 + 1), -1, 0, 1, 2**32 + 1, S_BOUND - 1, S_BOUND]
    for wi, weight in enumerate(weights):
        for si, gram in enumerate(grams):
            add(f"signed-product-{wi}-{si}", 0, [weight, 0, 0, 0], [gram, 0, 0, 0], 1, weight, 0)
    for index in range(4):
        for sign in (-1, 1):
            for target in (-S_BOUND, S_BOUND):
                add(f"largest-offset-{index}-{sign}-{target}", index,
                    [sign * W_BOUND] * 4, [S_BOUND] * 4, L_BOUND, -sign * W_BOUND, target)
    for bit in range(63):
        for multiplier in (1, Q - 1, Q + 1, W_BOUND):
            for sign in (-1, 1):
                index = bit % 4
                w, s = [0] * 4, [0] * 4
                w[index], s[index] = multiplier, sign * (1 << bit)
                add(f"limb-{bit}-{multiplier}-{sign}", index, w, s, 1, multiplier, 0)
    rng = random.Random(SEED)
    for trial in range(384):
        index = rng.randrange(4)
        add(f"random-{trial}", index, [rng.randint(-W_BOUND, W_BOUND) for _ in range(4)],
            [rng.randint(-S_BOUND, S_BOUND) for _ in range(4)], rng.randint(1, L_BOUND),
            rng.randint(-W_BOUND, W_BOUND), rng.randint(-S_BOUND, S_BOUND))

    cases = [{"name": name, "wire_hex": wire.hex(), "capacity": 16 + i % 17,
              "scratch": i % 2 * len(SCRATCH), "valid": True}
             for i, (name, wire) in enumerate(valid)]
    good = valid[-1][1]

    def reject(name, wire=good, capacity=23, scratch=len(SCRATCH)):
        cases.append({"name": name, "wire_hex": wire.hex(), "capacity": capacity,
                      "scratch": scratch, "valid": False})

    for size in (0, 1, 3, 4, 7, 8, 23, 55, 56, 63, 68, 72, 79, 80, 95):
        reject(f"short-frame-{size}", good[:size])
    reject("overlong-frame-abi", good + b"\0")
    for offset in (*range(4), *range(5, 8), *range(68, 72)):
        bad = bytearray(good)
        bad[offset] ^= 0x80
        reject(f"header-byte-{offset}", bytes(bad))
    for index in (4, 2**32 - 1):
        reject(f"coordinate-{index}", good[:4] + struct.pack("<I", index) + good[8:])
    for j in range(4):
        for sign in (-1, 1):
            offset = 8 + 4 * j
            reject(f"weight-bound-{j}-{sign}", good[:offset] +
                   struct.pack("<i", sign * (W_BOUND + 1)) + good[offset + 4:])
            offset = 24 + 8 * j
            reject(f"gram-bound-{j}-{sign}", good[:offset] +
                   struct.pack("<q", sign * (S_BOUND + 1)) + good[offset + 8:])
    for ridge in (0, L_BOUND + 1):
        reject(f"ridge-bound-{ridge}", good[:56] + struct.pack("<Q", ridge) + good[64:])
    for sign in (-1, 1):
        reject(f"prior-bound-{sign}", good[:64] + struct.pack("<i", sign * (W_BOUND + 1)) + good[68:])
        reject(f"rhs-bound-{sign}", good[:72] + struct.pack("<q", sign * (S_BOUND + 1)) + good[80:])
    for value in (-2**31, 2**31 - 1):
        for offset in (8, 12, 16, 20, 64):
            reject(f"full-width-i32-{offset}-{value}",
                   good[:offset] + struct.pack("<i", value) + good[offset + 4:])
    for value in (-2**63, 2**63 - 1):
        for offset in (24, 32, 40, 48, 72):
            reject(f"full-width-i64-{offset}-{value}",
                   good[:offset] + struct.pack("<q", value) + good[offset + 8:])
    reject("full-width-u64-ridge", good[:56] + struct.pack("<Q", 2**64 - 1) + good[64:])
    for bit in range(128):
        bad = bytearray(good)
        bad[80 + bit // 8] ^= 1 << (bit % 8)
        reject(f"claim-bit-{bit}", bytes(bad))
    for capacity in range(16):
        reject(f"short-output-{capacity}", capacity=capacity)
    reject("overlong-output-abi", capacity=97)
    reject("overlong-scratch-abi", scratch=97)
    for case in cases:
        wire = bytes.fromhex(case["wire_hex"])
        if max(len(wire), case["capacity"], case["scratch"]) > 96:
            status, out = 1 << 32, b""
        else:
            status, out = python_reference(wire, case["capacity"])
        case.update(expected_status=status, expected_hex=out.hex())
        assert (status == 0) == case["valid"], case["name"]
    return cases


def native_child(library, fixture, output):
    cases = json.loads(fixture.read_text())
    before = library.read_bytes()
    lib = ctypes.CDLL(str(library))
    call = lib.f0
    call.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
    call.restype = ctypes.c_uint64
    valid_output, observations = bytearray(), []
    total_call_ns = 0
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    for case in cases:
        wire = bytes.fromhex(case["wire_hex"])
        payloads = [wire, MARK * case["capacity"], b"x" * case["scratch"]]
        buffers = [ctypes.create_string_buffer(CANARY + value + CANARY) for value in payloads]
        args = []
        for buf, payload in zip(buffers, payloads, strict=True):
            args += [ctypes.addressof(buf) + len(CANARY), len(payload)]
        tick = time.perf_counter_ns()
        status = call(*args)
        total_call_ns += time.perf_counter_ns() - tick
        assert status == case["expected_status"], (case["name"], status, case["expected_status"])
        expected_output = bytes.fromhex(case["expected_hex"])
        expected = [wire, expected_output + payloads[1][len(expected_output):], payloads[2]]
        for buf, want in zip(buffers, expected, strict=True):
            assert buf.raw == CANARY + want + CANARY + b"\0", case["name"]
        if case["valid"]:
            valid_output.extend(buffers[1].raw[len(CANARY):len(CANARY) + 16])
        observations.append({"name": case["name"], "status": status,
                             "output_sha256": digest(bytes(buffers[1].raw)), "all_canaries_valid": True})

    # Numeric ABI checks occur before Core; every non-null pointer below is
    # either a live allocation or an overflowing range rejected without a load.
    good = bytes.fromhex(cases[0]["wire_hex"])
    live = ctypes.create_string_buffer(good)
    alias_before = live.raw
    pointer = ctypes.addressof(live)
    live_output = ctypes.create_string_buffer(MARK * 32)
    output_pointer = ctypes.addressof(live_output)
    output_before = live_output.raw
    abi_controls = {
        "input_output_alias": call(pointer, 96, pointer, 16, None, 0),
        "input_scratch_alias": call(pointer, 96, output_pointer, 16, pointer, 16),
        "output_scratch_alias": call(pointer, 96, output_pointer, 16, output_pointer, 16),
        "null_nonempty_input": call(None, 96, None, 0, None, 0),
        "null_nonempty_output": call(pointer, 96, None, 16, None, 0),
        "null_nonempty_scratch": call(pointer, 96, output_pointer, 16, None, 1),
        "overflowing_input_range": call(2**64 - 10, 96, None, 0, None, 0),
        "overflowing_output_range": call(pointer, 96, 2**64 - 10, 16, None, 0),
    }
    assert abi_controls == {"input_output_alias": 4 << 32, "input_scratch_alias": 4 << 32,
                            "output_scratch_alias": 4 << 32, "null_nonempty_input": 2 << 32,
                            "null_nonempty_output": 2 << 32, "null_nonempty_scratch": 2 << 32,
                            "overflowing_input_range": 3 << 32, "overflowing_output_range": 3 << 32}
    assert live.raw == alias_before
    assert live_output.raw == output_before
    assert library.read_bytes() == before
    result = {"schema": "q24-residual-native-calls-v1", "artifact_sha256": digest(before),
              "case_count": len(cases), "valid_count": sum(c["valid"] for c in cases),
              "refusal_count": sum(not c["valid"] for c in cases), "abi_controls": abi_controls,
              "status_counts": {str(s): sum(c["expected_status"] == s for c in cases)
                                for s in sorted({c["expected_status"] for c in cases})},
              "native_boundary_wall_ns": total_call_ns,
              "native_boundary_timing_scope": "ctypes call boundary plus clock overhead; excludes fixture construction and compilation",
              "child_wall_ns": time.perf_counter_ns() - started,
              "child_cpu_ns": time.process_time_ns() - cpu,
              "observations": observations,
              "valid_signed_residuals_sha256": digest(valid_output)}
    output.write_text(json.dumps(result, indent=2) + "\n")
    output.with_suffix(".signed-residuals.bin").write_bytes(valid_output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler-root", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--native-child", nargs=3, metavar=("LIBRARY", "FIXTURES", "RESULT"))
    args = parser.parse_args()
    if args.native_child:
        native_child(*(Path(p) for p in args.native_child))
        return
    if args.compiler_root is None or args.output_dir is None:
        parser.error("--compiler-root and --output-dir are required")
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=False)
    manifest = json.loads(MANIFEST.read_text())
    for row in manifest["files"]:
        content = (args.compiler_root / row["path"]).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()
        assert blob == row["git_blob"] and digest(content) == row["sha256"], row["path"]
    captured_source = SOURCE.read_bytes()
    cases = vectors()
    fixture = out / "VECTORS.json"
    fixture.write_text(json.dumps(cases, separators=(",", ":")) + "\n")
    valid = [bytes.fromhex(c["wire_hex"]) for c in cases if c["valid"]]
    (out / "RUST_INPUT.bin").write_bytes(b"".join(valid))
    expected_abs = b"".join(abs(int.from_bytes(w[80:], "little", signed=True)).to_bytes(16, "little") for w in valid)
    (out / "EXPECTED_ABS.bin").write_bytes(expected_abs)
    sys.path.insert(0, str(args.compiler_root.resolve()))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine

    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    core = assemble_program(captured_source)
    receipt = build_program_machine(core, out / "q24_residual.so", linker="ld", foreign_buffer_exports=(("f0", 96),))
    receipt["qualification_compile_wall_ns"] = time.perf_counter_ns() - started
    receipt["qualification_compile_cpu_ns"] = time.process_time_ns() - cpu
    receipt["qualification_source_sha256"] = digest(captured_source)
    receipt["qualification_harness_sha256"] = digest(Path(__file__).read_bytes())
    receipt["compiler_source_manifest_sha256"] = digest(MANIFEST.read_bytes())
    receipt["qualification_scope"] = "Pinned upstream source subset/direct emitter; no full Git checkout or Chain owner qualification"
    (out / "BUILD.json").write_text(json.dumps(receipt, indent=2) + "\n")
    command = [sys.executable, str(Path(__file__).resolve()), "--native-child",
               str(out / "q24_residual.so"), str(fixture), str(out / "NATIVE_RESULT.json")]
    result = subprocess.run(command, capture_output=True, timeout=15)
    (out / "native.stdout").write_bytes(result.stdout)
    (out / "native.stderr").write_bytes(result.stderr)
    execution = {"command": command, "returncode": result.returncode,
                 "timeout_seconds": 15, "source_unchanged": SOURCE.read_bytes() == captured_source,
                 "harness_sha256": digest(Path(__file__).read_bytes()),
                 "rust_oracle_executed_in_this_invocation": False}
    (out / "EXECUTION.json").write_text(json.dumps(execution, indent=2) + "\n")
    if result.returncode or result.stderr or not execution["source_unchanged"]:
        raise RuntimeError("Native qualification failed; original stdout/stderr retained")
    observed = json.loads((out / "NATIVE_RESULT.json").read_text())
    print(json.dumps({k: v for k, v in observed.items() if k != "observations"}, indent=2))


if __name__ == "__main__":
    main()
