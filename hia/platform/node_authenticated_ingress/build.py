"""Rebuild every fixed HIA image used by the optional real Node ingress bridge."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import time

from hia.platform.build import inspect_executable
from hia.platform.transport_request.build import Build as RequestBuild

ROOT = Path(__file__).absolute().parents[3]
HERE = Path(__file__).absolute().parent
ADAPTER = "trillionnium/crates/trnm-pon-node/src/ingress/hia_classical_auth.rs"
NATIVE = "trillionnium/crates/trnm-pon-node/src/ingress/native/"
MODULE = "hia/platform/node_authenticated_ingress/"
OWNED = (
    ADAPTER,
    NATIVE + "authenticated_request.elf",
    NATIVE + "test_only_hang.elf",
    NATIVE + "test_only_io.elf",
    "trillionnium/crates/trnm-pon-node/src/ingress/hia_classical_auth_tests.rs",
    "trillionnium/crates/trnm-pon-node/src/ingress.rs",
    "trillionnium/crates/trnm-pon-node/Cargo.toml",
    MODULE + "build.py",
    MODULE + "qualify.py",
    MODULE + "rust_reference.rs",
    MODULE + "fault_hang.hepta",
    MODULE + "fault_io_adapter.S",
    MODULE + "fault_io_emitter.hepta",
    MODULE + "README.md",
)


def identity(raw: bytes) -> dict:
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def io_carrier(source: bytes, output: Path) -> tuple[bytes, dict]:
    """Check the complete human-readable fault carrier against HIA emission."""
    output.mkdir(mode=0o700)
    assembly = output / "fault_io_adapter.S"
    assembly.write_bytes(source)
    stages = []
    tools = {}

    def stage(label: str, executable: str, arguments: list[Path | str]) -> None:
        selected = shutil.which(executable)
        if not selected:
            raise ValueError("Missing fixed-fixture build tool: " + executable)
        tool = Path(selected).resolve(strict=True)
        tools[executable] = {"path": str(tool), **identity(tool.read_bytes())}
        command = [str(tool), *(str(item) for item in arguments)]
        started = time.monotonic_ns()
        result = subprocess.run(command, cwd=output, capture_output=True, timeout=30, check=False)
        (output / (label + ".stdout.raw")).write_bytes(result.stdout)
        (output / (label + ".stderr.raw")).write_bytes(result.stderr)
        receipt = {
            "argv": command, "cwd": str(output), "exit_code": result.returncode,
            "elapsed_ns": time.monotonic_ns() - started,
            "stdout": identity(result.stdout), "stderr": identity(result.stderr),
        }
        (output / (label + ".json")).write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
        stages.append(receipt)
        if result.returncode:
            raise ValueError("Actual test-only carrier assembly failed: " + label)

    stage("assemble", "as", ["--64", assembly, "-o", output / "fault-io.o"])
    stage("extract", "objcopy", ["--only-section=.text", "-O", "binary",
                                output / "fault-io.o", output / "fault-io.text"])
    body = (output / "fault-io.text").read_bytes()
    size = 176 + len(body)
    header = struct.pack("<16sHHIQQQIHHHHHH", b"\x7fELF\x02\x01\x01" + bytes(9),
                         2, 62, 1, 0x4000b0, 64, 0, 0, 64, 56, 2, 0, 0, 0)
    header += struct.pack("<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000, size, size, 4096)
    header += struct.pack("<IIQQQQQQ", 0x6474e551, 6, 0, 0, 0, 0, 0, 16)
    image = header + body
    inspect_executable(image)
    (output / "fault-io.elf").write_bytes(image)
    return image, {"source": identity(source), "image": identity(image),
                   "tools": tools, "stages": stages}


def build(output: Path, repository: Path = ROOT, *, authoring: Path | None = None) -> dict:
    output.mkdir(mode=0o700)
    inputs = {}
    paths = {}
    for name in OWNED:
        path = (authoring or repository) / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Missing exact ingress source: " + str(path))
        paths[name] = path
        inputs[name] = path.read_bytes()
    adapter = inputs[ADAPTER]
    expected_hash = re.findall(rb'const IMAGE_SHA256: &str = "([0-9a-f]{64})";', adapter)
    expected_size = re.findall(rb'const IMAGE_BYTES: usize = ([0-9_]+);', adapter)
    if len(expected_hash) != 1 or len(expected_size) != 1:
        raise ValueError("Expected one fixed embedded image identity")
    expected = {"bytes": int(expected_size[0].replace(b"_", b"")),
                "sha256": expected_hash[0].decode()}
    native = RequestBuild(output / "native", repository)
    image, kernel = native.kernel("request")
    if identity(image) != expected or image != inputs[NATIVE + "authenticated_request.elf"]:
        raise ValueError("Current pinned HIA sources differ from the embedded-image admission")
    fault_source = inputs[MODULE + "fault_hang.hepta"]
    flat = native.guard.stage(native.guard.compiler, fault_source, "compile-test-only-hang")
    hang = native.guard.stage(native.emitter, flat, "emit-test-only-hang")
    inspect_executable(hang)
    if hang != inputs[NATIVE + "test_only_hang.elf"]:
        raise ValueError("Fixed test-only loop differs from actual HIA compilation")
    (output / "test-only-hang.elf").write_bytes(hang)

    io_emitter = native.guard.stage(native.guard.compiler,
        inputs[MODULE + "fault_io_emitter.hepta"], "compile-test-only-io-emitter")
    inspect_executable(io_emitter)
    io = native.guard.stage(io_emitter, b"", "emit-test-only-io")
    inspect_executable(io)
    carrier, assembly = io_carrier(inputs[MODULE + "fault_io_adapter.S"], output / "io-assembly")
    if io != carrier or io != inputs[NATIVE + "test_only_io.elf"]:
        raise ValueError("Fixed test-only I/O image differs from HIA emission or complete carrier source")
    (output / "test-only-io.elf").write_bytes(io)
    native_receipt = native.receipt()
    for name, raw in inputs.items():
        if paths[name].read_bytes() != raw:
            raise ValueError("Ingress source changed during native compilation: " + name)
    report = {
        "schema": "trnm.node-authenticated-ingress-native-build.v1",
        "status": "PASS", "private_authoring_overlay": authoring is not None,
        "source_inputs": {name: identity(raw) for name, raw in sorted(inputs.items())},
        "kernel": kernel, "native": native_receipt,
        "embedded_image": expected, "test_only_hang": identity(hang),
        "test_only_io": identity(io), "test_only_io_carrier": assembly,
        "fixed_artifacts_byte_equal_to_actual_compilation": True,
        "cargo_feature": "hia-classical-auth-native", "cargo_lock_changed": False,
        "runtime_socket_and_replay_owner": "retained Rust Node",
        "production_activation": False,
    }
    (output / "build.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.absolute()
    if output.exists() or ROOT == output or ROOT in output.parents:
        raise ValueError("Use a fresh output directory outside the repository")
    report = build(output)
    print(json.dumps({"status": report["status"], "embedded_image": report["embedded_image"],
        "native_image": str(output / "native/request.elf"),
        "test_only_hang_image": str(output / "test-only-hang.elf"),
        "test_only_io_image": str(output / "test-only-io.elf")}, sort_keys=True))


if __name__ == "__main__":
    main()
