"""Build the source-bound Worker proc reader with the native HIA emitter."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess

from hia.platform.bench.main_build import exact_native_text
from hia.platform.build import inspect_executable, new_output
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain

HERE = Path(__file__).resolve().parent
PREFIX = 4096
ADAPTER_BYTES = 719
ASSEMBLY_SHA256 = "84e89c8db7fd6d70dd206ea3e82fcca5cab39c470a4ed86714bcdf4554d3217e"
ADAPTER_SHA256 = "e39fe66eb05610f8a8d3ee45f287a1c731c0f404e51414769abc4a0567047c8c"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
SYSCALLS = (0x35, 0x7F, 0xB3, 0x129, 0x15A, 0x28B, 0x2AF, 0x2CB)
CALLS = ((0x17F, 0x2A7), (0x1AD, 0x2A7), (0x1D0, 0xF50), (0x242, 0x2A7))
TOOLS = {name: Path("/usr/bin", name).resolve(strict=True)
         for name in ("as", "readelf", "objcopy", "objdump")}
BUILD_INPUTS = (
    "platform/worker_proc_identity/build.py",
    "platform/worker_proc_identity/abi.json",
    "platform/worker_proc_identity/adapter_linux_x64.S",
    "platform/worker_proc_identity/authoring/generate_emitter.py",
    "platform/build.py", "platform/bench/main_build.py",
    "tests/native_support.py", "tools/toolchain.py", "toolchain.lock.json",
    "qualification/compiler-binding.json",
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def run_tool(name, *arguments):
    result = subprocess.run([str(TOOLS[name]), *map(str, arguments)], check=True,
                            capture_output=True, timeout=30,
                            env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
    if result.stderr:
        raise ValueError("Unexpected reference tool diagnostic: " + result.stderr.decode())
    return result.stdout


def instructions(path):
    decoded = run_tool("objdump", "-D", "-w", "--no-show-raw-insn", "--disassemble-zeroes",
                       "-b", "binary", "-m", "i386:x86-64", path).decode("ascii")
    rows = []
    for line in decoded.splitlines():
        match = re.match(r"^\s*([0-9a-f]+):\s+(\S+)\s*(.*?)\s*$", line)
        if match:
            at, operation, operands = match.groups()
            rows.append((int(at, 16), operation, operands))
    if not rows:
        raise ValueError("Empty native instruction inventory")
    return rows, decoded


def reference(directory):
    """Independent check only; these bytes are never a product-build fallback."""
    source = HERE / "adapter_linux_x64.S"
    if digest(source.read_bytes()) != ASSEMBLY_SHA256:
        raise ValueError("Reviewed Worker proc adapter source changed")
    obj, text = directory / "reference-adapter.o", directory / "reference-adapter.text"
    if run_tool("as", "--64", source, "-o", obj):
        raise ValueError("Unexpected assembler output")
    if b"There are no relocations" not in run_tool("readelf", "-rW", obj):
        raise ValueError("Reference adapter has unresolved relocations")
    if run_tool("objcopy", "--only-section=.text", "-O", "binary", obj, text):
        raise ValueError("Unexpected object extraction output")
    adapter = text.read_bytes()
    rows, decoded = instructions(text)
    sites = tuple(at for at, operation, _ in rows if operation == "syscall")
    calls = tuple((at, int(target, 16)) for at, operation, target in rows if operation == "call")
    if (len(adapter), digest(adapter), sites, calls) != (
            ADAPTER_BYTES, ADAPTER_SHA256, SYSCALLS, CALLS):
        raise ValueError("Reviewed adapter instructions or control transfers changed")
    if any(operation in ("int", "int3", "sysenter") for _, operation, _ in rows):
        raise ValueError("Unexpected adapter kernel entry")
    (directory / "adapter.disassembly.txt").write_text(decoded)
    ident = b"\x7fELF\x02\x01\x01" + bytes(9)
    header = struct.pack("<16sHHIQQQIHHHHHH", ident, 2, 62, 1, 0x4000B0,
                         64, 0, 0, 64, 56, 2, 0, 0, 0)
    load = struct.pack("<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000, 0, 0, 4096)
    stack = struct.pack("<IIQQQQQQ", 0x6474E551, 6, 0, 0, 0, 0, 0, 16)
    return (header + load + stack + adapter).ljust(PREFIX, b"\0")


def inspect_image(raw, *, held_fixture=False):
    actual_entry, = struct.unpack_from("<Q", raw, 24)
    if actual_entry != 0x4000B0 + 4 * held_fixture:
        raise ValueError("Unexpected Worker proc entry point")
    common = bytearray(raw)
    struct.pack_into("<Q", common, 24, 0x4000B0)
    report = inspect_executable(bytes(common))
    return {**report, "entry": actual_entry, "actual_entry": actual_entry,
            "qualification_only_inherited_fd": held_fixture}


def build(output, *, with_held_fixture=False):
    sources = {}
    for relative in BUILD_INPUTS:
        path = HIA_ROOT / relative
        if path.is_symlink() or not path.is_file():
            raise ValueError("Missing or linked Worker proc build input: " + relative)
        sources[path] = digest(path.read_bytes())
    tools = {name: digest(path.read_bytes()) for name, path in TOOLS.items()}
    pinned_toolchain()
    binding = json.loads((HIA_ROOT / "qualification/compiler-binding.json").read_bytes())
    if (os.environ["HIA_NATIVE_COMPILER_SHA256"] != COMPILER_SHA256
            or binding["compiler_sha256"] != COMPILER_SHA256):
        raise ValueError("The exact qualified native compiler is required")
    output = new_output(Path(output))
    reference_prefix = reference(output)

    def retain_inputs(receipt):
        for row in receipt["chain_migration"]["inputs"]:
            path = HIA_ROOT / row["path"]
            previous = sources.get(path)
            if previous is not None and previous != row["sha256"]:
                raise ValueError("Shared source changed between native build stages")
            sources[path] = row["sha256"]

    parser_object = output / "proc-parser.o"
    parser_receipt, _ = build_native(HIA_ROOT / "src/worker_agent/proc_identity.hepta",
                                    parser_object, backend="selfhost", kind="object",
                                    byte_exports=("f0",), compiler=os.environ["HIA_NATIVE_COMPILER"],
                                    compiler_sha256=COMPILER_SHA256)
    retain_inputs(parser_receipt)
    raw_object = parser_object.read_bytes()
    parser_text = exact_native_text(raw_object)
    if (parser_receipt["claims"]["fallback_used"]
            or parser_receipt["artifact_sha256"] != digest(raw_object)
            or not 0 < len(parser_text) <= 524288):
        raise ValueError("Unqualified parser object")
    parser_file = output / "proc-parser.text"
    parser_file.write_bytes(parser_text)
    rows, decoded = instructions(parser_file)
    if any(operation in ("syscall", "sysenter", "int", "int3") for _, operation, _ in rows):
        raise ValueError("The exact identity parser must remain syscall-free")
    (output / "parser.disassembly.txt").write_text(decoded)
    size = PREFIX + len(parser_text)
    artifacts = {}
    images = {}
    refusals = 0
    with NativeModule(HERE / "emitter.hepta", byte_exports=("f0",), backend="selfhost") as emitter:
        for mode in range(1 + int(with_held_fixture)):
            envelope = struct.pack("<QQ", mode, len(parser_text)) + parser_text
            arguments = [envelope, b"\xa5" * (size + 17), b"preserved"]
            result = emitter.call("f0", arguments).require_returned()
            image = result.arguments[1][:size]
            expected = bytearray(reference_prefix)
            struct.pack_into("<Q", expected, 24, 0x4000B0 + 4 * mode)
            struct.pack_into("<QQ", expected, 96, size, size)
            if ((result.abi_status, result.value) != (0, size)
                    or result.arguments[0] != envelope
                    or result.arguments[1] != bytes(expected) + parser_text + b"\xa5" * 17
                    or result.arguments[2] != b"preserved"):
                raise ValueError("Actual native HIA emitter differs from independent fixed adapter")
            label = "held-reader-fixture" if mode else "proc-identity"
            elf = inspect_image(image, held_fixture=bool(mode))
            images[label] = image
            artifacts[label] = {"sha256": digest(image), "bytes": len(image), "elf": elf}
        envelope = struct.pack("<QQ", 0, len(parser_text)) + parser_text
        negatives = ((b"", size), (bytes(15), size), (bytes(16), size),
                     (envelope[:-1], size), (envelope + b"x", size), (envelope, size - 1),
                     (struct.pack("<QQ", 2, len(parser_text)) + parser_text, size),
                     (struct.pack("<QQ", 0, 524289), size),
                     (struct.pack("<QQ", 0, 2**64 - 1), size))
        for payload, capacity in negatives:
            arguments = [payload, b"\xa5" * capacity, b"refusal-canary"]
            result = emitter.call("f0", arguments).require_returned()
            if (result.abi_status, result.value, result.arguments) != (0, 0xFFFFFFFE, arguments):
                raise ValueError("Native emitter refusal was not atomic")
            refusals += 1
        emitter_receipt = emitter.receipt
        if emitter_receipt["claims"]["fallback_used"]:
            raise ValueError("HIA emitter used an unqualified fallback")
    retain_inputs(emitter_receipt)
    difference = []
    if with_held_fixture:
        normal, held = images["proc-identity"], images["held-reader-fixture"]
        difference = [i for i, (left, right) in enumerate(zip(normal, held)) if left != right]
        if difference != [24] or normal[32:] != held[32:]:
            raise ValueError("Qualification image changed the shared read/close/parser body")
    if any(path.is_symlink() or digest(path.read_bytes()) != expected
           for path, expected in sources.items()):
        raise ValueError("Worker proc source closure changed during native construction")
    if any(digest(TOOLS[name].read_bytes()) != expected for name, expected in tools.items()):
        raise ValueError("Reference inspection tool changed during construction")
    paths = {}
    for label, image in images.items():
        path = output / (label + ".elf")
        path.write_bytes(image)
        path.chmod(0o500)
        paths[label] = path
    proof = {
        "schema": "trnm.worker-proc-identity-build.v1", "status": "PASS",
        "backend": "selfhost-only", "compiler_sha256": COMPILER_SHA256,
        "artifacts": artifacts, "parser_text_sha256": digest(parser_text),
        "parser_text_bytes": len(parser_text), "parser_image_offset": PREFIX,
        "adapter_text_sha256": ADAPTER_SHA256, "adapter_text_bytes": ADAPTER_BYTES,
        "source_inputs": {str(path.relative_to(HIA_ROOT)): sha for path, sha in sources.items()},
        "build_tools_sha256": tools,
        "receipts": {"parser": parser_receipt, "emitter": emitter_receipt},
        "emitter_atomic_refusals": refusals, "fixture_differing_byte_offsets": difference,
        "shared_adapter_body_identical": bool(with_held_fixture),
        "runtime_accepts_path_or_descriptor": False,
        "runtime_accepts_claimed_identity": False, "runtime_host_language": False,
        "runtime_dynamic_loader": False, "original_maximum_input_bytes": 1048576,
        "maximum_actual_read_bytes": 1048577, "close_retries": 0,
        "close_error_overrides_original_outcome": False,
        "embedded_operation_deadline": False, "process_control_authority": False,
        "production_activation": False,
    }
    (output / "build.json").write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
    return paths, proof


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--with-held-fixture", action="store_true",
                        help="also emit the separate fd0 qualification entry")
    args = parser.parse_args()
    paths, proof = build(args.output, with_held_fixture=args.with_held_fixture)
    print(json.dumps({"paths": {key: str(value) for key, value in paths.items()},
                      "artifacts": proof["artifacts"]}, sort_keys=True))


if __name__ == "__main__":
    main()
