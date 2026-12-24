"""Build actual task-directory scanning with exact compiled HIA child kernels."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import struct

from hia.platform.bench.main_build import exact_native_text
from hia.platform.build import inspect_executable, new_output
from hia.platform.worker_child_snapshot.contract import (
    BORROWED_ENTRY, BORROWED_RELEASE, SCAN_ENTRY, RESULT_BUILDER,
    BUILD_INPUTS, REQUIRED_NATIVE_INPUTS, validate_image,
)
from hia.platform.worker_proc_identity.build import (
    COMPILER_SHA256, TOOLS, instructions, run_tool,
)
from hia.platform.worker_subreaper_install.libc_profile import PROFILES, current_profile, require_current
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain

HERE = Path(__file__).resolve().parent
PREFIX = 8192
NAME_SLOT = 65536
ASSEMBLY_SHA256 = "9965c3d3237dec7852fde195ffb0686fe846e3f8a63beee6034175694ec6b189"
ADAPTER_SHA256 = "ff033916f7d19c5ff1929ddc74ef6d82a9d3ee677864b80f97d782cc5aef3bda"
ADAPTER_SHA256_BY_PROFILE = {
    "cleanup-errno": ADAPTER_SHA256,
    "construction-errno": "a0e5e3f97a5bb8fef027f5f8dbb251589d1d5b41f8dcdac28ef535f6f694427b",
}
ADAPTER_BYTES = 2767
CODE_BYTES = 0xAA5
SYSCALLS = (0x36, 0x69, 0x165, 0x199, 0x1F0, 0x359, 0x3A2, 0x559,
            0x5C1, 0x616, 0x627, 0x63D, 0x6E1, 0x70C, 0x9A8, 0x9C9,
            0x9DD, 0x9F8, 0xA34, 0xA52, 0xA7A, 0xA81, 0xA8B, 0xA9C)
CALLS = ((0xB, 0x15), (0xA5, 0xAF), (0x2CB, 0x5AF), (0x2EC, 0x1F50),
         (0x3D7, 0x607), (0x3F0, 0x607), (0x41D, 0x11F50), (0x433, 0x660),
         (0x44E, 0x607), (0x4E1, 0x5AF), (0x537, 0x633), (0x8D9, 0x7DC),
         (0x8EB, 0x9E9), (0x901, 0x9E9), (0x91C, 0x15), (0x940, 0xAF), (0x945, 0x7DC))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def reference(output, *, profile="cleanup-errno"):
    source = HERE / "adapter_linux_x64.S"
    if digest(source.read_bytes()) != ASSEMBLY_SHA256:
        raise ValueError("Reviewed snapshot syscall source changed")
    obj, text = output / "adapter-reference.o", output / "adapter-reference.text"
    if profile not in PROFILES:
        raise ValueError("Unknown snapshot construction profile")
    if run_tool("as", "--64", "--defsym", "PRESERVE_CONSTRUCTION_ERRNO="
                + str(int(profile == "construction-errno")), source, "-o", obj):
        raise ValueError("Unexpected snapshot assembler diagnostic")
    if b"There are no relocations" not in run_tool("readelf", "-rW", obj):
        raise ValueError("Snapshot adapter has unresolved relocations")
    symbols = run_tool("readelf", "-sW", obj).decode("ascii")
    for name, expected in (("borrowed_scan", BORROWED_ENTRY), ("borrowed_release", BORROWED_RELEASE),
                           ("scan", SCAN_ENTRY), ("build_record", RESULT_BUILDER)):
        found = [int(line.split()[1], 16) + 176 for line in symbols.splitlines()
                 if line.split() and line.split()[-1] == name]
        if found != [expected]:
            raise ValueError("Private snapshot call contract differs from actual symbol: " + name)
    (output / "adapter.symbols.txt").write_text(symbols)
    if run_tool("objcopy", "--only-section=.text", "-O", "binary", obj, text):
        raise ValueError("Unexpected snapshot text extraction diagnostic")
    raw = text.read_bytes()
    rows, decoded = instructions(text)
    code = [row for row in rows if row[0] < CODE_BYTES]
    calls = tuple((at, int(target, 16)) for at, op, target in code if op == "call")
    sites = tuple(at for at, op, _ in code if op == "syscall")
    if (len(raw), digest(raw), sites, calls) != (ADAPTER_BYTES, ADAPTER_SHA256_BY_PROFILE[profile], SYSCALLS, CALLS):
        raise ValueError("Reviewed snapshot instructions or call destinations changed")
    if (raw[CODE_BYTES:] != b"/proc/self/task\0/proc/self/task//children\0"
            or any(op in ("int", "int3", "sysenter") for _, op, _ in code)):
        raise ValueError("Unexpected task-path data or syscall transfer")
    (output / "adapter.disassembly.txt").write_text(decoded)
    ident = b"\x7fELF\x02\x01\x01" + bytes(9)
    header = struct.pack("<16sHHIQQQIHHHHHH", ident, 2, 62, 1, 0x4000B0,
                         64, 0, 0, 64, 56, 2, 0, 0, 0)
    load = struct.pack("<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000, 0, 0, 4096)
    stack = struct.pack("<IIQQQQQQ", 0x6474E551, 6, 0, 0, 0, 0, 0, 16)
    return (header + load + stack + raw).ljust(PREFIX, b"\0")


def build(output):
    output = new_output(Path(output))
    pinned_toolchain()
    selected_libc = current_profile()
    binding = json.loads((HIA_ROOT / "qualification/compiler-binding.json").read_bytes())
    if (os.environ["HIA_NATIVE_COMPILER_SHA256"] != COMPILER_SHA256
            or binding["compiler_sha256"] != COMPILER_SHA256):
        raise ValueError("Exact qualified native compiler required")
    sources = {}
    for name in BUILD_INPUTS:
        path = HIA_ROOT / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Missing or linked snapshot build input")
        sources[path] = digest(path.read_bytes())
    tools = {name: digest(path.read_bytes()) for name, path in TOOLS.items()}

    def retain(receipt):
        for row in receipt["chain_migration"]["inputs"]:
            path = HIA_ROOT / row["path"]
            if path in sources and sources[path] != row["sha256"]:
                raise ValueError("Snapshot source changed between native construction stages")
            sources[path] = row["sha256"]

    kernels = {}
    receipts = {}
    for label, source, maximum in (
            ("task-name", HERE / "task_name.hepta", NAME_SLOT),
            ("children", HIA_ROOT / "src/worker_agent/proc_children.hepta", 524288 - NAME_SLOT)):
        obj = output / (label + ".o")
        receipt, _ = build_native(source, obj, backend="selfhost", kind="object",
                                  byte_exports=("f0",), compiler=os.environ["HIA_NATIVE_COMPILER"],
                                  compiler_sha256=COMPILER_SHA256)
        retain(receipt)
        raw = obj.read_bytes()
        text = exact_native_text(raw)
        if (receipt["claims"]["fallback_used"] or receipt["artifact_sha256"] != digest(raw)
                or not 0 < len(text) <= maximum):
            raise ValueError("Unqualified snapshot kernel object")
        path = output / (label + ".text")
        path.write_bytes(text)
        rows, disassembly = instructions(path)
        if any(op in ("syscall", "sysenter", "int", "int3") for _, op, _ in rows):
            raise ValueError("Snapshot value kernel is not syscall-free")
        (output / (label + ".disassembly.txt")).write_text(disassembly)
        kernels[label], receipts[label] = text, receipt
    payload = kernels["task-name"].ljust(NAME_SLOT, b"\0") + kernels["children"]
    prefixes = {}
    for profile_name in PROFILES:
        directory = output / profile_name
        directory.mkdir()
        prefixes[profile_name] = reference(directory, profile=profile_name)
    images, artifacts, paths = {}, {}, {}
    size = PREFIX + len(payload)
    with NativeModule(HERE / "emitter.hepta", byte_exports=("f0",), backend="selfhost") as emitter:
        for profile_name, settings in PROFILES.items():
            mode = settings["mode"]
            envelope = struct.pack("<QQ", mode, len(payload)) + payload
            arguments = [envelope, b"\xa5" * (size + 17), b"preserved"]
            result = emitter.call("f0", arguments).require_returned()
            expected = bytearray(prefixes[profile_name])
            struct.pack_into("<Q", expected, 24, 0x4000B0)
            struct.pack_into("<QQ", expected, 96, size, size)
            if ((result.abi_status, result.value) != (0, size)
                    or result.arguments != [envelope, bytes(expected) + payload + b"\xa5"*17,
                                            b"preserved"]):
                raise ValueError("Actual HIA snapshot image differs from its exact source graph")
            image = result.arguments[1][:size]
            validate_image(image, profile=profile_name)
            normalized = bytearray(image)
            struct.pack_into("<Q", normalized, 24, 0x4000B0)
            profile = inspect_executable(bytes(normalized))
            profile["entry"] = 0x4000B0
            label = profile_name
            images[label] = image
            artifacts[label] = {"sha256": digest(image), "bytes": size, "elf": profile}
        valid = struct.pack("<QQ", 0, len(payload)) + payload
        negatives = ((b"", size), (bytes(16), size), (valid[:-1], size), (valid+b"x", size),
                     (valid, size-1), (struct.pack("<QQ", 1, len(payload))+payload, size),
                     (struct.pack("<QQ", 2, len(payload))+payload, size),
                     (struct.pack("<QQ", 0, 524289), size), (struct.pack("<QQ", 0, 2**64-1), size))
        for raw, capacity in negatives:
            args = [raw, b"\xa5" * capacity, b"unchanged"]
            result = emitter.call("f0", args).require_returned()
            if (result.abi_status, result.value, result.arguments) != (0, 0xFFFFFFFE, args):
                raise ValueError("Snapshot native emitter refusal changed caller buffers")
        receipts["emitter"] = emitter.receipt
        if emitter.receipt["claims"]["fallback_used"]:
            raise ValueError("Snapshot emitter used a fallback")
        retain(emitter.receipt)
    if set(str(path.relative_to(HIA_ROOT)) for path in sources) != REQUIRED_NATIVE_INPUTS:
        raise ValueError("Snapshot native source closure differs from its reviewed contract")
    if (any(path.is_symlink() or digest(path.read_bytes()) != value for path, value in sources.items())
            or any(digest(TOOLS[name].read_bytes()) != value for name, value in tools.items())):
        raise ValueError("Snapshot source or inspection-tool closure changed during construction")
    require_current(selected_libc)
    for label, image in images.items():
        path = output / (label + ".elf")
        path.write_bytes(image)
        path.chmod(0o500)
        paths[label] = path
    label = "worker-child-snapshot"
    path = output / (label + ".elf")
    path.write_bytes(images[selected_libc["profile"]])
    path.chmod(0o500)
    paths[label] = path
    artifacts[label] = artifacts[selected_libc["profile"]]
    proof = {"schema": "trnm.worker-child-snapshot-build.v1", "status": "PASS",
             "artifacts": artifacts, "backend": "selfhost-only", "receipts": receipts,
             "source_inputs": {str(p.relative_to(HIA_ROOT)): value for p, value in sources.items()},
             "build_tools_sha256": tools, "adapter_sha256": ADAPTER_SHA256_BY_PROFILE[selected_libc["profile"]],
             "libc_profile": selected_libc, "profile_images": {name: artifacts[name] for name in PROFILES},
             "kernel_text_sha256": {name: digest(raw) for name, raw in kernels.items()},
             "kernel_text_bytes": {name: len(raw) for name, raw in kernels.items()},
             "kernel_offsets": {"task-name": PREFIX, "children": PREFIX + NAME_SLOT},
             "borrowed_qualification_entry_offset": BORROWED_ENTRY,
             "borrowed_qualification_release_offset": BORROWED_RELEASE,
             "normal_and_borrowed_use_same_scan_offset": SCAN_ENTRY,
             "normal_and_borrowed_use_same_result_builder_offset": RESULT_BUILDER,
             "borrowed_entry_is_not_elf_process_entry": True,
             "emitter_atomic_refusals": len(negatives),
             "base_mapping_bytes": 0x311000, "aggregate_mappings_grow_with_actual_set": True,
             "original_per_file_limit": 1048576, "runtime_host_language": False,
             "normal_runtime_accepts_claimed_tasks_or_children": False,
             "normal_runtime_accepts_pid_path_or_descriptor": False,
             "production_activation": False, "full_descendant_owner_complete": False}
    (output / "build.json").write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
    return paths, proof


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    _, proof = build(args.output)
    print(json.dumps(proof["artifacts"], sort_keys=True))


if __name__ == "__main__":
    main()
