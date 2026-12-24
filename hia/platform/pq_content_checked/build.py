"""Build the pinned native full-content/PQ consumer, with no hosted runtime."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess

from hia.platform.build import inspect_executable, new_output
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain

HERE = Path(__file__).resolve().parent
PREFIX = 2048
CALLS = ((359, "controller"), (453, "profile"))
PREFIX_SHA256 = "0361792a141a0b513dfb6da9b702f77f25cb4367daad47f339506a40d64ce2d0"
TOOLS = {name: Path("/usr/bin", name).resolve(strict=True)
         for name in ("readelf", "objcopy", "objdump")}
BUILD_INPUTS = (
    "platform/pq_content_checked/build.py", "platform/build.py",
    "tests/native_support.py", "tools/toolchain.py", "toolchain.lock.json",
    "qualification/compiler-binding.json",
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def tool(name, *arguments):
    return subprocess.run([str(TOOLS[name]), *map(str, arguments)], check=True,
                          capture_output=True, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
                          timeout=30).stdout


def build(output):
    sources_before = {}
    for relative in BUILD_INPUTS:
        path = HIA_ROOT / relative
        if path.is_symlink() or not path.is_file():
            raise ValueError("Missing or linked build input: " + relative)
        sources_before[path] = sha256(path.read_bytes())
    pinned_toolchain()
    from hepta.object_symbols import inspect_object_symbols

    output = new_output(Path(output))
    binding = json.loads((HIA_ROOT / "qualification/compiler-binding.json").read_bytes())
    compiler_sha = os.environ["HIA_NATIVE_COMPILER_SHA256"]
    if compiler_sha != binding["compiler_sha256"]:
        raise ValueError("Use the qualified pinned HIA compiler")
    sources = {"controller": HERE / "controller.hepta",
               "profile": HIA_ROOT / "src/crypto/pq_profile_auth.hepta"}
    tools_before = {name: sha256(path.read_bytes()) for name, path in TOOLS.items()}
    receipts, text = {}, {}

    def retain_inputs(receipt):
        for row in receipt["chain_migration"]["inputs"]:
            path = HIA_ROOT / row["path"]
            previous = sources_before.get(path)
            if previous is not None and previous != row["sha256"]:
                raise ValueError("Shared source changed between compilation stages")
            sources_before[path] = row["sha256"]

    for name, source in sources.items():
        obj = output / (name + ".o")
        receipt, _ = build_native(source, obj, backend="selfhost", kind="object",
                                  byte_exports=("f0",), compiler=os.environ["HIA_NATIVE_COMPILER"],
                                  compiler_sha256=compiler_sha)
        surface = inspect_object_symbols(obj.read_bytes(), "ELF64", 62)
        entries = [line.split() for line in tool("readelf", "-Ws", obj).decode().splitlines()
                   if line.split()[-1:] == ["f0"]]
        if (surface["defined"] != {"f0"} or surface["undefined"]
                or len(entries) != 1 or int(entries[0][1], 16) != 0 or entries[0][3] != "FUNC"
                or b"There are no relocations" not in tool("readelf", "-rW", obj)
                or receipt["claims"]["fallback_used"]
                or receipt["artifact_sha256"] != sha256(obj.read_bytes())):
            raise ValueError("Unqualified native object or external runtime dependency")
        raw = output / (name + ".raw")
        tool("objcopy", "--only-section=.text", "-O", "binary", obj, raw)
        text[name] = raw.read_bytes()
        if not text[name]:
            raise ValueError("Missing native machine code")
        receipts[name] = receipt
        retain_inputs(receipt)

    controller, profile = text["controller"], text["profile"]
    payload = struct.pack("<QQ", len(controller), len(profile)) + controller + profile
    size = PREFIX + len(controller) + len(profile)
    with NativeModule(HERE / "emitter.hepta", backend="selfhost", byte_exports=("f0",)) as emitter:
        emitted = emitter.call("f0", [payload, b"\xa5" * (size + 17), b"unchanged"]).require_returned()
        if (emitted.value != size or emitted.arguments[0] != payload
                or emitted.arguments[1][size:] != b"\xa5" * 17 or emitted.arguments[2] != b"unchanged"):
            raise ValueError("Native executable emitter changed its exact envelope")
        negatives = [(payload[:-1], size), (payload + b"x", size), (payload, size-1),
                     (bytes(16), size), (b"", size)]
        for data, capacity in negatives:
            args = [data, b"\xa5" * capacity, b"canary"]
            result = emitter.call("f0", args).require_returned()
            if result.value != 0xfffffffe or result.arguments != args:
                raise ValueError("Emitter admitted malformed geometry or changed a refusal output")
        receipts["emitter"] = emitter.receipt
    retain_inputs(receipts["emitter"])
    image = emitted.arguments[1][:size]
    elf = inspect_executable(image)
    if image[PREFIX:PREFIX+len(controller)] != controller or image[PREFIX+len(controller):] != profile:
        raise ValueError("Emitter changed the canonical native machine code")
    normalized = bytearray(image[:PREFIX])
    normalized[96:112] = bytes(16)
    struct.pack_into("<i", normalized, 454, 1590)
    if sha256(normalized) != PREFIX_SHA256:
        raise ValueError("Unreviewed native private-consumer adapter")
    for offset, name in CALLS:
        expected = PREFIX + (len(controller) if name == "profile" else 0)
        displacement, = struct.unpack_from("<i", image, offset+1)
        if image[offset] != 0xe8 or offset + 5 + displacement != expected:
            raise ValueError("A private-consumer call target changed")
    adapter = output / "adapter.raw"
    adapter.write_bytes(image[176:PREFIX])
    disassembly = tool("objdump", "-D", "-w", "--disassemble-zeroes", "-b", "binary",
                       "-m", "i386:x86-64", "--stop-address=397", adapter)
    (output / "adapter.disassembly.txt").write_bytes(disassembly)
    if len(re.findall(rb"\bcall\b", disassembly)) != 2:
        raise ValueError("Private adapter call count differs")
    if any(path.is_symlink() or sha256(path.read_bytes()) != digest for path, digest in sources_before.items()):
        raise ValueError("Source closure changed during native build")
    if any(sha256(TOOLS[name].read_bytes()) != digest for name, digest in tools_before.items()):
        raise ValueError("Build tool changed during native construction")
    executable = output / "pq-content-checked.elf"
    executable.write_bytes(image)
    executable.chmod(0o500)
    proof = {"schema": "trnm.pq-content-checked.v1", "status": "PASS",
             "artifact_sha256": sha256(image), "artifact_bytes": len(image), "elf": elf,
             "backend": "selfhost-only", "receipts": receipts,
             "source_inputs": {str(path.relative_to(HIA_ROOT)): digest for path, digest in sources_before.items()},
             "build_tools_sha256": tools_before, "normalized_adapter_sha256": PREFIX_SHA256,
             "raw_input_maximum": 2097152, "private_mapping_bytes": 3149824,
             "private_profile_bytes": 262144, "private_work_bytes": 786432,
             "profile_scratch_bytes": 131360, "attempts_per_batch_maximum": 128,
             "call_targets": [{"offset": offset, "role": name} for offset, name in CALLS],
             "emitter_refusals": len(negatives), "runtime_host_language": False,
             "caller_checked_values_accepted": False, "node_authority": False,
             "production_activation": False}
    (output / "build.json").write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
    return executable, proof


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    path, proof = build(args.output)
    print(json.dumps({"executable": str(path), "sha256": proof["artifact_sha256"]}, sort_keys=True))


if __name__ == "__main__":
    main()
