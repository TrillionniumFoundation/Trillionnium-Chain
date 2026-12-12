"""Construct one actual native reaper from the HIA emitter and frozen owners."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import struct

from hia.platform.build import inspect_executable, new_output
from hia.platform.worker_child_snapshot.build import build as build_snapshot
from hia.platform.worker_child_snapshot.contract import validate_image as validate_snapshot
from hia.platform.worker_subreaper_install.libc_profile import current_profile, require_current, PROFILES
from hia.platform.worker_proc_identity.build import TOOLS, build as build_reader, instructions, run_tool
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, pinned_toolchain
from hia.platform.worker_descendant_reap.contract import (
    PREFIX, READER_OFFSET, SNAPSHOT_OFFSET, BORROWED_ENTRY, BORROWED_RELEASE,
    FILE_GUARD, ASSEMBLY_SHA256, ADAPTER_BYTES, ADAPTER_SHA256, READER_BYTES,
    READER_SHA256, BUILD_INPUTS, digest, validate_image,
)

HERE = Path(__file__).resolve().parent


def reference(directory):
    source = HERE / "adapter_linux_x64.S"
    if digest(source.read_bytes()) != ASSEMBLY_SHA256:
        raise ValueError("Reviewed descendant syscall source changed")
    obj, path = directory / "adapter.o", directory / "adapter.text"
    run_tool("as", "--64", source, "-o", obj)
    if b"There are no relocations" not in run_tool("readelf", "-rW", obj):
        raise ValueError("Native reaper reference has unresolved relocations")
    run_tool("objcopy", "--only-section=.text", "-O", "binary", obj, path)
    raw = path.read_bytes()
    if (len(raw), digest(raw)) != (ADAPTER_BYTES, ADAPTER_SHA256):
        raise ValueError("Reviewed descendant machine instructions changed")
    rows, decoded = instructions(path)
    if any(op in ("int", "int3", "sysenter") for _, op, _ in rows):
        raise ValueError("Unexpected reaper kernel entry")
    (directory / "adapter.disassembly.txt").write_text(decoded)
    symbols = run_tool("readelf", "-sW", obj).decode()
    wanted = {"borrowed_reap": BORROWED_ENTRY - 176,
              "borrowed_release": BORROWED_RELEASE - 176,
              "checked_file_close": FILE_GUARD - 176}
    for name, expected in wanted.items():
        found = [line.split() for line in symbols.splitlines() if line.split()[-1:] == [name]]
        if len(found) != 1 or int(found[0][1], 16) != expected:
            raise ValueError("Native descendant call offset differs: " + name)
    ident = b"\x7fELF\x02\x01\x01" + bytes(9)
    header = struct.pack("<16sHHIQQQIHHHHHH", ident, 2, 62, 1, 0x4000B0,
                         64, 0, 0, 64, 56, 2, 0, 0, 0)
    load = struct.pack("<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000, 0, 0, 4096)
    stack = struct.pack("<IIQQQQQQ", 0x6474E551, 6, 0, 0, 0, 0, 0, 16)
    return (header + load + stack + raw).ljust(PREFIX, b"\0")


def bridge_reader(frozen):
    if (len(frozen), digest(frozen)) != (READER_BYTES, READER_SHA256):
        raise ValueError("The complete frozen proc reader differs")
    publish = 176 + 0x26E
    close = 176 + 0x2AA
    patched = bytearray(frozen)
    patches = ((publish, bytes.fromhex("4531f6"), bytes.fromhex("c39090")),
               (close, bytes.fromhex("b803000000"), b"\xe8" + struct.pack(
                   "<i", FILE_GUARD - (READER_OFFSET + close + 5))))
    allowed = set()
    for at, before, after in patches:
        if frozen[at:at+len(before)] != before or len(before) != len(after):
            raise ValueError("Native reaper reader derivation input differs")
        patched[at:at+len(after)] = after
        allowed.update(range(at, at+len(after)))
    changed = {at for at, (a, b) in enumerate(zip(frozen, patched)) if a != b}
    if not changed <= allowed or patched[4096:] != frozen[4096:]:
        raise ValueError("Reader changed outside the two explicit private bridges")
    return bytes(patched), [{"offset": at, "old": a.hex(), "new": b.hex()} for at, a, b in patches]


def build(output):
    output = new_output(Path(output))
    pinned_toolchain()
    selected_libc = current_profile()
    captured = {}

    def retain(rows):
        for name, value in rows.items():
            path = HIA_ROOT / name
            if path.is_symlink() or not path.is_file() or digest(path.read_bytes()) != value:
                raise ValueError("Native descendant dependency changed: " + name)
            if name in captured and captured[name] != value:
                raise ValueError("Native descendant input changed between stages")
            captured[name] = value

    retain({name: digest((HIA_ROOT / name).read_bytes()) for name in BUILD_INPUTS})
    tools = {name: digest(path.read_bytes()) for name, path in TOOLS.items()}
    prefix = reference(output)
    readers, reader = build_reader(output / "reader")
    snapshots, snapshot = build_snapshot(output / "snapshot")
    if snapshot.get("libc_profile") != selected_libc:
        raise ValueError("Native descendant snapshot libc profile changed")
    retain(reader["source_inputs"])
    retain(snapshot["source_inputs"])
    frozen_reader = readers["proc-identity"].read_bytes()
    derived, patches = bridge_reader(frozen_reader)
    images, artifacts = {}, {}
    with NativeModule(HERE / "emitter.hepta", byte_exports=("f0",), backend="selfhost") as emitter:
        for profile_name in PROFILES:
            frozen_snapshot = snapshots[profile_name].read_bytes()
            validate_snapshot(frozen_snapshot, profile=profile_name)
            payload = derived.ljust(SNAPSHOT_OFFSET - READER_OFFSET, b"\0") + frozen_snapshot
            size = PREFIX + len(payload)
            expected = bytearray(prefix)
            struct.pack_into("<QQ", expected, 96, size, size)
            expected = bytes(expected) + payload
            envelope = struct.pack("<QQ", 0, len(payload)) + payload
            args = [envelope, b"\xa5" * (size + 17), b"retained-canary"]
            result = emitter.call("f0", args).require_returned()
            if ((result.abi_status, result.value) != (0, size)
                    or result.arguments != [envelope, expected + b"\xa5"*17, b"retained-canary"]):
                raise ValueError("Actual HIA reaper image differs from independent complete construction")
            raw = result.arguments[1][:size]
            validate_image(raw, profile=profile_name)
            images[profile_name] = raw
            artifacts[profile_name] = {"bytes": size, "sha256": digest(raw), "elf": inspect_executable(raw)}
        failures = ((b"", size), (bytes(15), size), (bytes(16), size),
                    (envelope[:-1], size), (envelope+b"x", size), (envelope, size-1),
                    (struct.pack("<QQ", 1, len(payload))+payload, size),
                    (struct.pack("<QQ", 0, 524289), size),
                    (struct.pack("<QQ", 0, 2**64-1), size))
        for content, capacity in failures:
            args = [content, b"\xa5"*capacity, b"unchanged"]
            rejected = emitter.call("f0", args).require_returned()
            if (rejected.abi_status, rejected.value, rejected.arguments) != (0, 0xFFFFFFFE, args):
                raise ValueError("Native descendant emitter refusal is not atomic")
        receipt = emitter.receipt
    if receipt["claims"]["fallback_used"]:
        raise ValueError("Native descendant emitter selected a fallback")
    retain({row["path"]: row["sha256"] for row in receipt["chain_migration"]["inputs"]})
    retain(captured.copy())
    if any(digest(TOOLS[name].read_bytes()) != value for name, value in tools.items()):
        raise ValueError("Native descendant reference tool changed")
    require_current(selected_libc)
    for profile_name, raw in images.items():
        variant = output / (profile_name + ".elf")
        variant.write_bytes(raw)
        variant.chmod(0o500)
    raw = images[selected_libc["profile"]]
    validate_image(raw, profile=selected_libc["profile"])
    path = output / "worker-descendant-reap.elf"
    path.write_bytes(raw)
    path.chmod(0o500)
    proof = {"schema": "trnm.worker-descendant-reap-build.v1", "status": "PASS",
             "artifact": artifacts[selected_libc["profile"]],
             "libc_profile": selected_libc, "profile_images": artifacts,
             "source_inputs": captured, "build_tools_sha256": tools, "emitter": receipt,
             "reader": reader, "snapshot": snapshot, "reader_patches": patches,
             "reader_image_offset": READER_OFFSET, "snapshot_image_offset": SNAPSHOT_OFFSET,
             "borrowed_entry_offset": BORROWED_ENTRY, "borrowed_release_offset": BORROWED_RELEASE,
             "emitter_atomic_refusals": len(failures), "runtime_host_language": False,
             "runtime_accepts_proc_bytes_or_child_list": False, "whole_worker_native": False,
             "production_activation": False}
    (output / "build.json").write_text(json.dumps(proof, indent=2, sort_keys=True)+"\n")
    return path, proof


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    path, proof = build(args.output)
    print(json.dumps({"path": str(path), **proof["artifact"]}, sort_keys=True))


if __name__ == "__main__":
    main()
