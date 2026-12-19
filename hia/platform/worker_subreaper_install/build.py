"""Build the persistent HIA native Worker install owner and explicit bridge."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import struct

from hia.platform.build import inspect_executable, new_output
from hia.platform.worker_proc_identity.build import (
    TOOLS, build as build_reader, instructions, run_tool,
)
from hia.platform.worker_subreaper_install.libc_profile import PROFILES, current_profile, require_current
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT

HERE = Path(__file__).resolve().parent
PREFIX = 4096
READER_BYTES = 24942
READER_SHA256 = "e1fb21ee2ce1a0041e1bbbecd3f5d14a9171509dc16cd5a945d0599fc177da36"
ASSEMBLY_SHA256 = "aa7a7165e7185d741c12191eb96023f6bcdf1f4d0c9eb51f14e6c792f722dc95"
ADAPTER_SHA256 = "a3ba109f955041209343605259f89db533295a51c7b3c2660e654ed401162f38"
ADAPTER_SHA256_BY_PROFILE = {
    "cleanup-errno": ADAPTER_SHA256,
    "construction-errno": "d75ef11df20a900c35d97a40ed3450f693a5a3145fe45947cf4aed4445d85d32",
}
IMAGE_SHA256_BY_PROFILE = {
    "cleanup-errno": ("b72117071f5a05597513d54613654eb60bed3e1fca87659d3d7626b533f8593c",
                      "ea2d3de77fc667bb6f1f914cf480cbfb512e8b4569c68d3150127d1be8a55949"),
    "construction-errno": ("7c3592fb4ae87f0bf33e858fed688f1de8b972255189723a1a6291384bbf4ae6",
                           "7a9e85f05d3f95c650769ee01be11a45d5919ee5856c7273da9c6025cae95565"),
}
ADAPTER_BYTES = 3260
CODE_BYTES = 0xC8C
BRIDGE_AT = 176 + 0x26E
BRIDGE_OLD, BRIDGE_NEW = bytes.fromhex("4531f6"), bytes.fromhex("c39090")
FILE_GUARD_AT = 176 + 0x2AA
FILE_GUARD_TARGET = 0xC00
FILE_GUARD_OLD = bytes.fromhex("b803000000")
FILE_GUARD_NEW = b"\xe8" + struct.pack("<i", FILE_GUARD_TARGET - (PREFIX + 0x2AA + 5))
PATCHES = ((BRIDGE_AT, BRIDGE_OLD, BRIDGE_NEW),
           (FILE_GUARD_AT, FILE_GUARD_OLD, FILE_GUARD_NEW))
SYSCALLS = (0x35, 0x5F, 0x19E, 0x1C4, 0x228, 0x250, 0x31C, 0x34C,
            0x392, 0x3D0, 0x3E2, 0x4DF, 0x511, 0x538, 0x589, 0x6B5,
            0x6DD, 0x755, 0x791, 0xC0A, 0xC32, 0xC5A, 0xC61, 0xC6B,
            0xC7C, 0xC88)
CALLS = ((0x292, 0x10CA), (0x36F, 0x4D7), (0x3DD, FILE_GUARD_TARGET), (0x46D, 0x4D7))
BUILD_INPUTS = (
    "platform/worker_subreaper_install/build.py",
    "platform/worker_subreaper_install/libc_profile.py",
    "platform/worker_subreaper_install/abi.json",
    "platform/worker_subreaper_install/README.md",
    "platform/worker_subreaper_install/adapter_linux_x64.S",
    "platform/worker_subreaper_install/authoring/generate_emitter.py",
    "platform/worker_proc_identity/authoring/generate_emitter.py",
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def reference(directory, *, profile="cleanup-errno"):
    source = HERE / "adapter_linux_x64.S"
    if digest(source.read_bytes()) != ASSEMBLY_SHA256:
        raise ValueError("Reviewed install adapter source changed")
    obj, text = directory / "install-reference.o", directory / "install-reference.text"
    if profile not in PROFILES:
        raise ValueError("Unknown install construction profile")
    if run_tool("as", "--64", "--defsym", "PRESERVE_CONSTRUCTION_ERRNO="
                + str(int(profile == "construction-errno")), source, "-o", obj):
        raise ValueError("Unexpected install reference assembler output")
    if b"There are no relocations" not in run_tool("readelf", "-rW", obj):
        raise ValueError("Install reference contains unresolved relocations")
    if run_tool("objcopy", "--only-section=.text", "-O", "binary", obj, text):
        raise ValueError("Unexpected install reference extraction output")
    raw = text.read_bytes()
    rows, decoded = instructions(text)
    executable_rows = [row for row in rows if row[0] < CODE_BYTES]
    sites = tuple(at for at, op, _ in executable_rows if op == "syscall")
    calls = tuple((at, int(target, 16)) for at, op, target in executable_rows if op == "call")
    if ((len(raw), digest(raw), sites, calls) !=
            (ADAPTER_BYTES, ADAPTER_SHA256_BY_PROFILE[profile], SYSCALLS, CALLS)
            or raw[0x28E:0x292] != bytes.fromhex("4883ec08")
            or raw[0x297:0x29B] != bytes.fromhex("4883c408")
            or raw[CODE_BYTES:] != b"/proc/self/task\0" + b"w) \xff" + bytes(12)
                                      + b"w) valid" + bytes(8)):
        raise ValueError("Install instructions, call roster or private stack bridge changed")
    if any(op in ("sysenter", "int", "int3") for _, op, _ in executable_rows):
        raise ValueError("Unexpected install kernel transfer")
    (directory / "install.disassembly.txt").write_text(decoded)
    ident = b"\x7fELF\x02\x01\x01" + bytes(9)
    header = struct.pack("<16sHHIQQQIHHHHHH", ident, 2, 62, 1, 0x4000B0,
                         64, 0, 0, 64, 56, 2, 0, 0, 0)
    load = struct.pack("<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000, 0, 0, 4096)
    stack = struct.pack("<IIQQQQQQ", 0x6474E551, 6, 0, 0, 0, 0, 0, 16)
    return (header + load + stack + raw).ljust(PREFIX, b"\0")


def inspect_install(raw, qualification):
    entry, = struct.unpack_from("<Q", raw, 24)
    if entry != 0x4000B0 + 4 * qualification:
        raise ValueError("Unexpected native install entry")
    normalized = bytearray(raw)
    struct.pack_into("<Q", normalized, 24, 0x4000B0)
    profile = inspect_executable(bytes(normalized))
    return {**profile, "entry": entry, "qualification_property_controls": qualification}


def bridge_reader(frozen):
    """Accept only the exact qualified reader; derive two bounded patches."""
    if (len(frozen), digest(frozen)) != (READER_BYTES, READER_SHA256):
        raise ValueError("Frozen source-bound proc reader differs")
    bridged = bytearray(frozen)
    permitted = set()
    for offset, old, new in PATCHES:
        if len(old) != len(new) or frozen[offset:offset+len(old)] != old:
            raise ValueError("Old reader bridge instruction changed")
        bridged[offset:offset+len(old)] = new
        permitted.update(range(offset, offset+len(old)))
    changed = {i for i, (a, b) in enumerate(zip(frozen, bridged)) if a != b}
    if changed != permitted:
        raise ValueError("Reader derivation differs from its exact reviewed patch set")
    if (bridged[176+0x145:176+0x266] != frozen[176+0x145:176+0x266]
            or bridged[176+0x2A7:176+0x2AA] != frozen[176+0x2A7:176+0x2AA]
            or bridged[176+0x2AF:176+0x2BA] != frozen[176+0x2AF:176+0x2BA]
            or bridged[4096:] != frozen[4096:]):
        raise ValueError("Bounded reader, actual close/store/ret or stock parser was rewritten")
    return bytes(bridged)


def build(output, *, with_qualification=False):
    output = new_output(Path(output))
    selected_libc = current_profile()
    sources = {}
    for name in BUILD_INPUTS:
        path = HIA_ROOT / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Missing or linked install build input")
        sources[path] = digest(path.read_bytes())
    tools = {name: digest(path.read_bytes()) for name, path in TOOLS.items()}
    reader_paths, reader_proof = build_reader(output / "reader")
    for name, value in reader_proof["source_inputs"].items():
        path = HIA_ROOT / name
        if path in sources and sources[path] != value:
            raise ValueError("Shared reader source changed before native bridge build")
        sources[path] = value
    frozen = reader_paths["proc-identity"].read_bytes()
    bridged = bridge_reader(frozen)
    # Independently retain the full bridge listing. The complete bounded-read,
    # parser-call, actual close/store/ret, and all stock parser text remain exact.
    bridged_adapter = output / "bridged-reader-adapter.text"
    bridged_adapter.write_bytes(bridged[176:176+719])
    bridge_rows, decoded = instructions(bridged_adapter)
    at = {offset: (op, args) for offset, op, args in bridge_rows}
    if at[0x26E] != ("ret", "") or at[0x26F] != ("nop", "") or at[0x270] != ("nop", ""):
        raise ValueError("Reader does not return at the exact reviewed publication point")
    if (at[0x2AA][0] != "call"
            or int(at[0x2AA][1], 16) != (FILE_GUARD_TARGET - PREFIX) % 2**64
            or at[0x2AF] != ("syscall", "") or at[0x2B9] != ("ret", "")):
        raise ValueError("Derived File close does not call the private guard before original close")
    (output / "bridged-reader.disassembly.txt").write_text(decoded)
    prefixes = {}
    for profile_name in PROFILES:
        directory = output / profile_name
        directory.mkdir()
        prefixes[profile_name] = reference(directory, profile=profile_name)
    size = PREFIX + READER_BYTES
    paths, artifacts, images = {}, {}, {}
    with NativeModule(HERE / "emitter.hepta", byte_exports=("f0",), backend="selfhost") as emitter:
        for profile_name, settings in PROFILES.items():
            for mode in range(1 + int(with_qualification)):
                payload = struct.pack("<QQ", settings["mode"] + mode, READER_BYTES) + frozen
                args = [payload, b"\xa5" * (size + 17), b"preserved"]
                result = emitter.call("f0", args).require_returned()
                expected = bytearray(prefixes[profile_name])
                struct.pack_into("<Q", expected, 24, 0x4000B0 + 4 * mode)
                struct.pack_into("<QQ", expected, 96, size, size)
                image = result.arguments[1][:size]
                if ((result.abi_status, result.value) != (0, size)
                        or result.arguments != [payload, bytes(expected) + bytes(bridged) + b"\xa5"*17,
                                                b"preserved"]):
                    raise ValueError("Native HIA install emitter differs from the source-bound graph")
                if digest(image) != IMAGE_SHA256_BY_PROFILE[profile_name][mode]:
                    raise ValueError("Reviewed install image differs for selected libc profile")
                label = profile_name + ("-install-qualification" if mode else "-worker-install")
                profile = inspect_install(image, bool(mode))
                images[label] = image
                artifacts[label] = {"sha256": digest(image), "bytes": size, "elf": profile}
        valid = struct.pack("<QQ", 0, READER_BYTES) + frozen
        negatives = ((b"", size), (bytes(16), size), (valid[:-1], size),
                     (valid+b"x", size), (valid, size-1),
                     (struct.pack("<QQ", 2, READER_BYTES) + frozen, size),
                     (struct.pack("<QQ", 0, READER_BYTES-1) + frozen[:-1], size),
                     (struct.pack("<QQ", 0, 2**64-1), size))
        for payload, capacity in negatives:
            args = [payload, b"\xa5" * capacity, b"unchanged"]
            result = emitter.call("f0", args).require_returned()
            if (result.abi_status, result.value, result.arguments) != (0, 0xFFFFFFFE, args):
                raise ValueError("Native install emitter refusal was not atomic")
        receipt = emitter.receipt
        if receipt["claims"]["fallback_used"]:
            raise ValueError("Install emitter used a fallback")
    for row in receipt["chain_migration"]["inputs"]:
        path = HIA_ROOT / row["path"]
        if path in sources and sources[path] != row["sha256"]:
            raise ValueError("Install source changed between native build stages")
        sources[path] = row["sha256"]
    require_current(selected_libc)
    for label in ("worker-install", "install-qualification")[:1 + int(with_qualification)]:
        images[label] = images[selected_libc["profile"] + "-" + label]
        artifacts[label] = artifacts[selected_libc["profile"] + "-" + label]
    differences = []
    if with_qualification:
        differences = [i for i, (a, b) in enumerate(zip(images["worker-install"],
                                                        images["install-qualification"])) if a != b]
        if differences != [24]:
            raise ValueError("Qualification owner changes more than the reviewed ELF entry")
    if any(path.is_symlink() or digest(path.read_bytes()) != expected
           for path, expected in sources.items()):
        raise ValueError("Install source closure changed during construction")
    if any(digest(TOOLS[name].read_bytes()) != expected for name, expected in tools.items()):
        raise ValueError("Install inspection tool changed during construction")
    for label, image in images.items():
        path = output / (label + ".elf")
        path.write_bytes(image)
        path.chmod(0o500)
        paths[label] = path
    proof = {
        "schema": "trnm.worker-subreaper-install-build.v1", "status": "PASS",
        "artifacts": artifacts, "backend": "selfhost-only", "reader_build": reader_proof,
        "emitter_receipt": receipt,
        "source_inputs": {str(path.relative_to(HIA_ROOT)): value for path, value in sources.items()},
        "build_tools_sha256": tools, "adapter_sha256": ADAPTER_SHA256_BY_PROFILE[selected_libc["profile"]],
        "libc_profile": selected_libc, "profile_images": {name: {label: artifacts[name + "-" + label]
                                  for label in ("worker-install", "install-qualification")[:1 + int(with_qualification)]}
                           for name in PROFILES},
        "reader_original_sha256": READER_SHA256, "bridged_reader_sha256": digest(bridged),
        "reader_patches": [{"reader_image_offset": offset, "adapter_offset": offset-176,
                            "new_image_offset": PREFIX + offset,
                            "old_hex": old.hex(), "new_hex": new.hex()}
                           for offset, old, new in PATCHES],
        "bounded_read_body_unchanged": True, "reader_close_syscall_store_return_unchanged": True,
        "reader_file_close_guard_added": True, "pidfd_ownedfd_close_guard_added": True,
        "directory_fgetfd_guard_added": False, "ownedfd_guard_only_ebadf_aborts": True,
        "io_safety_abort_targets_only_actual_self": True,
        "complete_parser_text_unchanged": True, "private_reader_entry_stack_mod16": 0,
        "reader_internal_fault_exits": 71, "ordinary_reader_failures_return_to_owner": True,
        "qualification_differing_byte_offsets": differences,
        "emitter_atomic_refusals": len(negatives), "private_mapping_bytes": 1114112,
        "continuous_private_install_state": True, "runtime_host_language": False,
        "runtime_accepts_claimed_identity": False, "runtime_accepts_external_pid": False,
        "ordinary_runtime_property_mutation_controls": False,
        "full_descendant_owner_complete": False, "production_activation": False,
    }
    (output / "build.json").write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
    return paths, proof


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--with-qualification", action="store_true")
    args = parser.parse_args()
    paths, proof = build(args.output, with_qualification=args.with_qualification)
    print(json.dumps({"paths": {key: str(path) for key, path in paths.items()},
                      "artifacts": proof["artifacts"]}, sort_keys=True))


if __name__ == "__main__":
    main()
