#!/usr/bin/env python3
"""Opt-in W1 ABI link fixture; does not alter or load a Node/Host binary."""

from hashlib import sha256
import argparse
import json
import os
from pathlib import Path
import random
import re
import shutil
import struct
import subprocess

from hia.tests.test_w1_transcript_tile import INPUT, Q, ROOT, SOURCE, rust_dot8, scalar
from hia.tools.toolchain import build_native, pinned_toolchain

HEAD = "70f9590dcadc0687bc2d6dbc80ea9da5acca5887"
PIN = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
CAPTURE = "fab7b407974a2fbfdb147790d7aa2f06a56f949b6e986113e4ae5cfaff012996"
EXPORTS = {"direct": "trnm_w1_tile_direct_v1", "selfhost": "trnm_w1_tile_selfhost_v1"}
EXPECTED_OBJECTS = {
    "direct": "4a7be172ba73148416801f268501b59999be6f46950ba08cdc144cc6262939a5",
    "selfhost": "a918f2508e678b1aa399da1718d64a10e3ad0ea85b96c7ff8eae4d20ed8d1731",
}
EXPECTED_IMPORTS = {"direct": frozenset({"abort"}), "selfhost": frozenset()}
ROW_BYTES = 1024
HERE = Path(__file__).resolve().parent


def require(cond, message):
    if not cond:
        raise ValueError(message)


def digest(raw):
    return sha256(raw).hexdigest()


def run(args, *, input=None, timeout=30, allow_failure=False):
    p = subprocess.run(args, input=input, capture_output=True, timeout=timeout, check=False)
    if not allow_failure and p.returncode:
        raise RuntimeError(f"{Path(args[0]).name} exited {p.returncode}: {p.stderr!r}")
    return p


def tool(name):
    found = shutil.which(name)
    require(found, f"Required executable is missing: {name}")
    path = Path(found).resolve(strict=True)
    version = run([path, "--version"]).stdout.decode().splitlines()[0]
    return path, {"sha256": digest(path.read_bytes()), "version": version}


def object_identity(data, backend, symbol, expected_sha):
    from hepta.object_symbols import inspect_object_symbols
    if expected_sha is not None:
        require(digest(data) == expected_sha, f"{backend} object bytes do not match the pin")
    inv = inspect_object_symbols(data, "ELF64", 62)
    require(inv == {"defined": frozenset([symbol]), "undefined": EXPECTED_IMPORTS[backend]},
            f"{backend} export/import inventory differs: {inv}")
    return inv


def alloc_sections(data):
    # Called only after the upstream bounded ET_REL parser accepted this object.
    def u(offset, length):
        return int.from_bytes(data[offset:offset + length], "little")
    start, count = u(40, 8), u(60, 2)
    result = []
    for sec in range(start, start + 64 * count, 64):
        flags, size, kind = u(sec + 8, 8), u(sec + 32, 8), u(sec + 4, 4)
        if flags & 2:
            off = u(sec + 24, 8)
            content = b"" if kind == 8 else data[off:off + size]
            result.append((kind, flags, size, u(sec + 48, 8), digest(content)))
    return result


def make_object(out, backend, tools, compiler):
    sym = EXPORTS[backend]
    first, repeat = out / f"{backend}.raw.o", out / f"{backend}.repeat.o"
    options = {} if backend == "direct" else {
        "compiler": str(compiler), "compiler_sha256": PIN}
    for obj in (first, repeat):
        build_native(SOURCE, obj, byte_exports=("f0",), kind="object", backend=backend, **options)
    raw = first.read_bytes()
    require(raw == repeat.read_bytes(), f"{backend} object not reproducible")
    object_identity(raw, backend, "f0", EXPECTED_OBJECTS[backend])
    require(alloc_sections(raw), "No static allocatable code sections")
    # The transform is a symbol rename only, not an emitter or runtime fallback.
    renamed = out / f"{backend}.o"
    run([tools["objcopy"], "--redefine-sym", f"f0={sym}", first, renamed])
    linked = renamed.read_bytes()
    object_identity(linked, backend, sym, None)
    require(alloc_sections(raw) == alloc_sections(linked),
            f"{backend} bytes or layout changed in allocatable sections")
    original_relocations = run([tools["readelf"], "-rW", first]).stdout
    renamed_relocations = run([tools["readelf"], "-rW", renamed]).stdout
    # The ELF writer may move the relocation section to another file offset.
    # Compare every entry and heading after removing only that storage address.
    storage = rb"(?m)^(Relocation section '[^']+' at offset) 0x[0-9a-f]+( contains [0-9]+ entries?:)$"
    require(re.sub(storage, rb"\1 <file-offset>\2", original_relocations)
            == re.sub(storage, rb"\1 <file-offset>\2", renamed_relocations),
            f"{backend} relocation inventory changed during namespacing")
    archive = out / f"libw1_{backend}.a"
    run([tools["ar"], "crsD", archive, renamed])
    require(run([tools["ar"], "t", archive]).stdout == f"{renamed.name}\n".encode(),
            f"{backend} archive member list differs")
    require(run([tools["ar"], "p", archive, renamed.name]).stdout == linked,
            f"{backend} archive member does not match inspected ET_REL")
    return {"raw": digest(raw), "namespaced": digest(linked), "archive": digest(archive.read_bytes()),
            "export": sym, "imports": sorted(EXPECTED_IMPORTS[backend])}


def rejects(test, name):
    try:
        test()
    except ValueError:
        return name
    raise AssertionError(f"Negative control admitted: {name}")


def fixture_rows(archived):
    rng = random.Random(0x57315431)
    frames = [INPUT.pack(*([word] * 192)) for word in (0, 1, 65535, 65536, Q - 2, Q - 1)]
    frames.append(INPUT.pack(*(i if i < 128 else Q - 1 - i for i in range(192))))
    frames.extend(INPUT.pack(*(rng.randrange(Q) for _ in range(192))) for _ in range(96))
    results = rust_dot8(frames)
    require(results == list(map(scalar, frames)), "Original dot8 and independent scalar differ")
    rows = [(f, 0, result) for f, result in zip(frames, results, strict=True)]
    for i in (0, 63, 64, 127, 128, 191):
        for word in range(Q, 1 << 32):
            words = list(INPUT.unpack(frames[-1]))
            words[i] = word
            rows.append((INPUT.pack(*words), 103, bytes([0xa5]) * 256))
    for i in range(0, len(archived), ROW_BYTES):
        frame, fragment = archived[i:i+768], archived[i+768:i+ROW_BYTES]
        require(scalar(frame) == fragment, "Archived original fragment differs from scalar")
        rows.append((frame, 0, fragment))
    return rows


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--archived-original-tiles", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(run(["git", "-C", ROOT, "cat-file", "-t", HEAD]).stdout == b"commit\n",
            "The exact frozen reference must exist locally")
    for path in (SOURCE, ROOT / "hia/tools/toolchain.py", ROOT / "hia/components.json",
                 ROOT / "hia/toolchain.lock.json"):
        spec = f"{HEAD}:{path.relative_to(ROOT).as_posix()}"
        require(run(["git", "-C", ROOT, "show", spec]).stdout == path.read_bytes(),
                f"Frozen build input differs: {path.name}")
    pinned_toolchain()
    compiler = Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    require(digest(compiler.read_bytes()) == PIN, "Pinned Selfhost compiler differs")
    archive = args.archived_original_tiles
    require(archive.stat().st_size == ROW_BYTES * 3584, "Original tile archive extent differs")
    archived = archive.read_bytes()
    require(digest(archived) == CAPTURE, "Original tile archive identity differs")
    out = args.output.absolute()
    require(out.resolve() == out and not out.is_relative_to(ROOT), "Use a fresh physical output outside source")
    out.mkdir(mode=0o700)
    names = ("ar", "objcopy", "nm", "readelf", "rustc", "ld", "cc")
    identities = {name: tool(name) for name in names}
    tools = {k: v[0] for k, v in identities.items()}
    require(identities["rustc"][1]["version"].startswith("rustc 1.95.0 "), "Exact Rust profile required")
    inventories = {backend: make_object(out, backend, tools, compiler) for backend in EXPORTS}
    negative = []
    for backend, export in EXPORTS.items():
        raw = (out / f"{backend}.raw.o").read_bytes()
        renamed = (out / f"{backend}.o").read_bytes()
        negative += [
            rejects(lambda: object_identity(raw, backend, export, None), f"{backend}:unrenamed"),
            rejects(lambda: object_identity(raw[:-1], backend, "f0", EXPECTED_OBJECTS[backend]),
                    f"{backend}:truncated"),
            rejects(lambda: object_identity(renamed, backend, "f0", None), f"{backend}:wrong-export"),
        ]
    negative.append(rejects(lambda: object_identity(
        (out / "selfhost.raw.o").read_bytes(), "direct", "f0", EXPECTED_OBJECTS["direct"]),
        "cross-backend-object-substitution"))
    fixture = HERE / "fixture.rs"
    gcc_ld = run([tools["cc"], "-print-prog-name=ld.bfd"]).stdout.decode().strip()
    actual_ld = Path(gcc_ld) if Path(gcc_ld).is_absolute() else Path(shutil.which(gcc_ld) or "")
    require(actual_ld.is_file() and actual_ld.resolve() == tools["ld"],
            "GCC must find the recorded GNU BFD linker")
    base = [tools["rustc"], "--edition=2024", "-C", f"linker={tools['cc']}",
            "-C", f"link-arg=-B{tools['ld'].parent}", "-C", "link-arg=-fuse-ld=bfd",
            "-C", "link-arg=-Wl,-z,noexecstack,-z,now", fixture, "-o"]
    disabled, enabled = out / "default-off", out / "static-fixture"
    run([*base, disabled])
    require(run([disabled]).stdout == b"", "Default-off fixture ran native work")
    run([*base, enabled, "--cfg", "trnm_w1_static_fixture",
         "-L", f"native={out}", "-l", "static=w1_direct", "-l", "static=w1_selfhost"])
    missing = run([*base, out / "missing-provider", "--cfg", "trnm_w1_static_fixture",
                   "-L", f"native={out}", "-l", "static=w1_direct"], allow_failure=True)
    require(missing.returncode != 0 and EXPORTS["selfhost"].encode() in missing.stderr,
            "Missing static backend did not fail closed")
    negative.append("missing-static-provider")
    known = {b"f0", *(name.encode() for name in EXPORTS.values())}
    for binary, expected in ((disabled, set()), (enabled, known)):
        nm = run([tools["nm"], "-g", "--defined-only", binary]).stdout
        observed = [line.split()[-1] for line in nm.splitlines() if line and line.split()[-1] in known]
        require(len(observed) == len(expected) and set(observed) == expected,
                "Missing, duplicated, or default-on native export")
        dynamic = run([tools["readelf"], "-dW", binary]).stdout
        require(not re.search(rb"(w1_|trnm_w1_|tile).*\.so", dynamic),
                "Verified native tile must not load from a shared library")
        stack = [row for row in run([tools["readelf"], "-lW", binary]).stdout.splitlines()
                 if b"GNU_STACK" in row]
        require(len(stack) == 1 and b" RWE " not in stack[0], "Executable/missing stack policy")
    dynamic = run([tools["readelf"], "-dW", enabled]).stdout
    dynsym = run([tools["readelf"], "--dyn-syms", "--wide", enabled]).stdout
    version_info = run([tools["readelf"], "-VW", enabled]).stdout
    require(b"[libc.so.6]" in dynamic and b"BIND_NOW" in dynamic
            and re.search(rb"\bUND abort@GLIBC_2\.2\.5\b", dynsym)
            and re.search(rb"File: libc\.so\.6[\s\S]*?Name: GLIBC_2\.2\.5\b", version_info),
            "Direct abort must have an eager, versioned libc binding in this fixture")
    (out / "static-library-resolution.raw").write_bytes(dynamic + dynsym + version_info)
    rows = fixture_rows(archived)
    inputs = struct.pack("<I", len(rows)) + b"".join(frame for frame, _, _ in rows)
    checked = run([enabled], input=inputs, timeout=60)
    expected = b"".join(2 * (struct.pack("<Q", status) + fragment) for _, status, fragment in rows)
    require(not checked.stderr and checked.stdout == expected, "Linked differential/raw receipt differs")
    (out / "linked.stdout.raw").write_bytes(checked.stdout)
    (out / "missing-provider.stderr.raw").write_bytes(missing.stderr)
    receipt = {"status": "PASS_OPT_IN_W1_STATIC_ABI_ONLY", "base": HEAD,
               "archive_capture_sha256": CAPTURE, "compiler_pin": PIN,
               "source": digest(SOURCE.read_bytes()), "fixture": digest(fixture.read_bytes()),
               "tools": {k: v[1] for k, v in identities.items()}, "objects": inventories,
               "default_off": digest(disabled.read_bytes()), "static_fixture": digest(enabled.read_bytes()),
               "direct_abort_binding": "abort@GLIBC_2.2.5 via dynamically supplied libc.so.6, BIND_NOW",
               "raw_sha256": digest(checked.stdout), "positive_per_backend": len(rows) - 30,
               "refusal_per_backend": 30, "link_and_identity_negative_controls": negative,
               "full_verifier_or_host_qualified": False, "four_second_qualified": False}
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
