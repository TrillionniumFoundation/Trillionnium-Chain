#!/usr/bin/env python3
"""Pinned, hosted ARM64 diagnostic for the unchanged Bench finite {:.4} unit."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import zipfile

from hia_arm64_rac1_carrier import HELPERS

ROOT = Path(__file__).resolve().parents[2]
HERE = "scripts/ci/"
SOURCE = "hia/src/bench/format_fixed.hepta"
OBSERVER = "hia/tests/rust_bench_environment_reference.rs"
BENCH = "trillionnium/crates/trnm-bench/src/main.rs"
CARRIER = HERE + "hia_arm64_bench_fixed4_carrier.hepta"
DRIVER = HERE + "hia_arm64_bench_fixed4_driver.rs"
PIN = "f33d8da316de8fdf27b504371f1a5310997ff548"
RUST = "59807616e1fa2540724bfbac14d7976d7e4a3860"
TARGET = "aarch64-unknown-linux-gnu"
EXPORT = "bench_fixed4_test"
SCHEMA = "trnm-hia-arm64-bench-fixed4-diagnostic-v1"
COMPOSED = "bb8ccc97bb0b486da4ee26a1da95bcafffa77fa04e4e2771092e14b14ad7c722"
ORIGINAL_STDOUT = "9f7ed9dddbb15723e5a9d7adb45243c72702d6eacebb85e18616087f710e0259"
CORE = "108607038a524b935b29bd5805b8862d99d629fb47e71bd7e55167fec94f45fb"
IR = "846e94df496bc7fbf6e8b1ea5d1f1fbf7d4c8f1b9f5bb1e42c7211a299f65b97"
SOURCES = {
    SOURCE: "603e463c6058b65225263f05ff914032b09283fc4481ee4002447233ef2f6b98",
    "hia/src/bench/decimal.hepta": "61b35f2fa696d7910577a9e16f4849eca4c6d32327a07069c9cb2dcca6ce9c23",
    "hia/src/bench/workload.hepta": "8f5a2b5c819521a4e4a53336e547f6648f278d95a561cef68470b387083f76a3",
    OBSERVER: "35000bbf59d7c4caf31163ee07800ee43d5b996d5d62a01f710cd9f2f4efe1a5",
    BENCH: "b15def027a740d4148c4348abaa6271c1c1ff0ce7d21ac368597b4bdd5dd071a",
}
BOUNDS = {"original.request": 16384, "original.stdout": 65536,
          "native.request": 16384, "native.stdout": 262144,
          "native.o": 65536, "original": 1048576, "native": 1048576,
          "reference.rs": 4096, "driver.rs": 8192}
MAGIC = b"BFXD0001"
HEX40 = re.compile(r"[a-f0-9]{40}")
UNDEFINED = {"abort", "calloc", "free", "malloc", "memset", "memcpy", "memmove"}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def run(argv, *, data=None, timeout=40):
    p = subprocess.run(argv, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       check=False, timeout=timeout)
    need(p.returncode == 0 and not p.stderr and len(p.stdout) <= 262144,
         f"fixed diagnostic command failed: {argv[0]} rc={p.returncode} {p.stderr[:600]!r}")
    return p.stdout


def git(root, *args):
    return run(["git", "-C", root, *args]).decode("ascii").strip()


def read(root, name, limit):
    p = root / name
    need(p.is_file() and not p.is_symlink() and 0 < p.stat().st_size <= limit,
         f"missing, linked or oversized file: {name}")
    raw = p.read_bytes()
    need(0 < len(raw) <= limit, f"file changed while reading: {name}")
    return raw


def fixed_sources(root):
    for name, sha in SOURCES.items():
        need(digest(read(root, name, 1048576)) == sha, f"source changed: {name}")
    reference = read(root, BENCH, 1048576)
    need(b'format!("estimated_conflict_rate={:.4}", conflict_rate)' in reference,
         "retained original formatting call is absent")


def reference_source(root):
    # Only transport and the surrounding unrelated environment observer are
    # omitted. Copy the actual compiled observer's F match arm byte-for-byte.
    original = read(root, OBSERVER, 1048576)
    begin = b'            "F" => {\n'
    end = b'            "D" => {\n'
    need(original.count(begin) == original.count(end) == 1, "ambiguous Rust F arm")
    a, b = original.index(begin), original.index(end)
    need(a < b, "misordered original Rust match arms")
    return (b"use std::io::{self, BufRead};\nfn main() {\n"
            b"    for line in io::stdin().lock().lines() {\n"
            b"        let line = line.unwrap();\n"
            b"        let words = line.split_whitespace().collect::<Vec<_>>();\n"
            b"        match words[0] {\n" + original[a:b] +
            b'            _ => panic!("unexpected observer operation"),\n        }\n    }\n}\n')


def finite_bits():
    base = {0, 1, 2, 0x000FFFFFFFFFFFFF, 0x0010000000000000, 0x7FEFFFFFFFFFFFFF}
    for exp in (0, 1, 1007, 1008, 1009, 1023, 1074, 1075, 1076, 1536, 2046):
        base.update((exp << 52) | m for m in (0, 1, (1 << 51) - 1, (1 << 52) - 1))
    for value in (.00005, .00015, .00025, .03125, .09375, .99995, 9.99995, 99.99995, 1.23445):
        bits, = struct.unpack("<Q", struct.pack("<d", value))
        base.update((bits - 1, bits, bits + 1))
    return sorted(base | {x | (1 << 63) for x in base})


def controls():
    base = MAGIC + struct.pack("<d", -1.25)
    rows = [(base[:n], 323, 4608, 1) for n in range(16)]
    rows += [(base + b"x", 323, 4608, 1), (b"X" + base[1:], 0, 0, 2)]
    rows += [(MAGIC + struct.pack("<Q", bits), 0, 0, 3) for bits in
             (0x7FF0000000000000, 0xFFF0000000000000, 0x7FF0000000000001,
              0xFFF8000000000000)]
    rows += [(base, n, 4608, 100) for n in (0, 1, 8, 322)]
    rows += [(base, 323, n, 100) for n in (0, 1023, 2047, 4095, 4607)]
    return rows


def original_request():
    return b"".join(f"F {bits:016x}\n".encode() for bits in finite_bits())


def native_request_oracle(original):
    need(digest(original) == ORIGINAL_STDOUT, "locked actual Rust stdout is not the frozen cross-check")
    lines = original.splitlines(keepends=True)
    need(len(lines) == len(finite_bits()), "wrong original row count")
    requests, expected = [], []
    for i, (bits, line) in enumerate(zip(finite_bits(), lines)):
        need(re.fullmatch(rb"-?[0-9]{1,309}\.[0-9]{4}\n", line), "invalid formatting result")
        text = line[:-1]
        cap, space = (323, 4608) if i % 2 == 0 else (340, 4625)
        requests.append((MAGIC + struct.pack("<Q", bits), cap, space))
        raw = struct.pack("<Q", len(text)) + text
        need(len(raw) <= cap, "formatted result exceeds finite bound")
        expected.append(b"0 " + (raw + b"\xa5" * (cap - len(raw))).hex().encode() + b"\n")
    for frame, cap, space, status in controls():
        requests.append((frame, cap, space))
        expected.append(f"{status}\n".encode())
    wire = []
    for frame, cap, space in requests:
        a, b, c = struct.unpack("<QQQ", frame.ljust(24, b"\0"))
        wire.append(f"{len(frame)} {cap} {space} {a:016x} {b:016x} {c:016x}\n".encode())
    return b"".join(wire), b"".join(expected)


def assemble(root, hepta):
    need(git(hepta, "rev-parse", "HEAD") == PIN and
         not git(hepta, "status", "--porcelain", "--untracked-files=no"),
         "wrong exact clean Hepta pin")
    fixed_sources(root)
    sys.path[:0] = [str(hepta), str(root)]
    from hia.tools.toolchain import compose_source
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_llvm import emit_program_llvm
    need(Path(sys.modules["hepta"].__file__).resolve().parent == hepta / "hepta",
         "wrong Hepta implementation")
    combined, sources = compose_source(root / SOURCE)
    need(digest(combined) == COMPOSED, "wrong exact canonical HIA composition")
    header, body = combined.split(b"\n", 1)
    need(header == b"hia-asm.v1 hepta.hia.program.v8 trnm_bench_fixed_four_v1",
         "unexpected canonical assembly header")
    carrier = read(root, CARRIER, 16384)
    hdr, exports, rest = carrier.split(b"\n", 2)
    need(exports == b"exports(bench_fixed4_test)", "wrong scalar carrier export")
    core = assemble_program(b"\n".join((hdr, exports, body, HELPERS.encode(), rest)))
    ir = emit_program_llvm(core, target=TARGET)
    need(ir.exports == (EXPORT,), "wrong compiled scalar exports")
    return core, ir, {p.relative_to(root).as_posix(): digest(v) for p, v in sources}


def host():
    u = os.uname()
    need((u.sysname, u.machine, platform.machine(), sys.byteorder, struct.calcsize("P")) ==
         ("Linux", "aarch64", "aarch64", "little", 8)
         and os.environ.get("GITHUB_ACTIONS") == "true"
         and os.environ.get("RUNNER_OS") == "Linux"
         and os.environ.get("RUNNER_ARCH") == "ARM64", "actual hosted Linux ARM64 LP64 required")
    return list(u)


def binding(root, head):
    need(HEX40.fullmatch(head) and git(root, "rev-parse", "HEAD") == head
         and not git(root, "status", "--porcelain", "--untracked-files=no"),
         "wrong clean candidate head")
    fixed_sources(root)
    return git(root, "rev-parse", "HEAD^{tree}")


def elf(raw, kinds):
    need(len(raw) >= 64 and raw[:7] == b"\x7fELF\x02\x01\x01", "not little-endian ELF64")
    kind, machine, version = struct.unpack_from("<HHI", raw, 16)
    need(kind in kinds and machine == 183 and version == 1, "not expected ARM64 ELF type")
    return {"bytes": len(raw), "sha256": digest(raw), "machine": machine, "type": kind}


def unique(pairs):
    result = {}
    for k, v in pairs:
        need(k not in result, "duplicate report key")
        result[k] = v
    return result


def verify(root, out, head, tree, run_id, attempt):
    p = json.loads(read(out, "report.json", 16384), object_pairs_hook=unique)
    need((p["schema"], p["result"], p["head"], p["tree"], p["run"], p["attempt"]) ==
         (SCHEMA, "PASS_DIAGNOSTIC_ONLY", head, tree, run_id, attempt), "wrong receipt binding")
    need(tree == binding(root, head) and run_id.isdecimal() and attempt.isdecimal(), "wrong source or run identity")
    host_row = p["host"]
    need(isinstance(host_row, list) and len(host_row) == 5 and host_row[0] == "Linux"
         and host_row[-1] == "aarch64" and p["target"] == TARGET
         and (p["hepta"], p["core"], p["ir"]) == (PIN, CORE, IR), "wrong target or compiler identities")
    inputs = {n: SOURCES[n] for n in (SOURCE, "hia/src/bench/decimal.hepta", "hia/src/bench/workload.hepta")}
    inputs["hia/components.json"] = digest(read(root, "hia/components.json", 8388608))
    need(p["composition_inputs"] == inputs, "canonical component inputs differ")
    need(p["source"] == SOURCES and p["composed"] == COMPOSED and p["output_rows"] == len(finite_bits())
         and p["atomic_refusals"] == len(controls()), "wrong source or corpus scope")
    for name in ("foreign_buffer_abi", "direct_or_selfhost", "bench_process", "whole_chain", "production"):
        need(p[name] is False, "broader claim in diagnostic receipt")
    raw = {name: read(out, name, limit) for name, limit in BOUNDS.items()}
    need(p["files"] == {n: {"bytes": len(v), "sha256": digest(v)} for n, v in raw.items()},
         "retained file identity mismatch")
    for name, kinds in (("native.o", {1}), ("original", {2, 3}), ("native", {2, 3})):
        need(p["elf"][name] == elf(raw[name], kinds), "wrong executable or object binding")
    compiler = p["compiler"]
    inventory = compiler["binary_inventory"]
    need(compiler["schema"] == "hepta.hia.program.native.v1" and compiler["kind"] == "object"
         and compiler["build_host"]["target"] == TARGET
         and compiler["target"] == TARGET and compiler["cross_target_compilation"] is False
         and compiler["claims"]["foreign_buffer_entrypoints_exposed"] is False
         and compiler["exports"] == inventory["defined"] == [EXPORT]
         and set(inventory["undefined"]) <= UNDEFINED
         and compiler["core_sha256"] == CORE and compiler["llvm_ir_sha256"] == IR
         and compiler["artifact_sha256"] == p["elf"]["native.o"]["sha256"], "wrong stock LLVM receipt")
    need(raw["original.request"] == original_request() and raw["reference.rs"] == reference_source(root)
         and raw["driver.rs"] == read(root, DRIVER, 8192), "wrong actual observer or carrier source")
    request, expected = native_request_oracle(raw["original.stdout"])
    need(raw["native.request"] == request and raw["native.stdout"] == expected,
         "nonidentical actual native observations")
    return p


def verify_archive(root, archive, archive_sha256, head, tree, run_id, attempt):
    limit = 2621440
    bounds = {**BOUNDS, "report.json": 16384}
    raw = read(archive.parent, archive.name, limit + 5120)
    need(re.fullmatch("[a-f0-9]{64}", archive_sha256) and digest(raw) == archive_sha256,
         "Actions ZIP SHA-256 mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries = z.infolist()
        need(len(entries) == 1 and entries[0].filename == "hia-arm64-bench-fixed4.tar"
             and 0 < entries[0].file_size <= limit, "wrong archive layout or size")
        payload = z.read(entries[0])
        need(len(payload) == entries[0].file_size, "truncated archived TAR")
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:") as ar, tempfile.TemporaryDirectory() as out:
        members = ar.getmembers()
        need(len(members) == len(bounds) and {m.name for m in members} == set(bounds),
             "wrong or duplicated evidence member")
        out = Path(out)
        for member in members:
            need(member.isreg() and not member.pax_headers and 0 < member.size <= bounds[member.name],
                 "wrong evidence member type or extent")
            data = ar.extractfile(member).read(bounds[member.name] + 1)
            need(len(data) == member.size, "truncated evidence member")
            (out / member.name).write_bytes(data)
        return verify(root, out, head, tree, run_id, attempt)


def collect(root, hepta, out, head):
    first_host = host()
    tree = binding(root, head)
    run_id, attempt = os.environ.get("GITHUB_RUN_ID", ""), os.environ.get("GITHUB_RUN_ATTEMPT", "")
    need(run_id.isdecimal() and attempt.isdecimal(), "missing hosted run identity")
    need(not any(os.environ.get(k) for k in ("CC", "CFLAGS", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS",
            "LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH")), "unsupported tool override")
    rustc = Path(shutil.which("rustc")).resolve(strict=True)
    clang = Path("/usr/bin/clang-20").resolve(strict=True)
    gcc = Path("/usr/bin/gcc").resolve(strict=True)
    ld = Path("/usr/bin/ld").resolve(strict=True)
    tools = {str(v): digest(v.read_bytes()) for v in (rustc, clang, gcc, ld)}
    versions = {str(v): run([v, "-vV" if v == rustc else "--version"]).decode()
                for v in (rustc, clang, gcc, ld)}
    rv = versions[str(rustc)]
    need(f"host: {TARGET}\n" in rv and f"commit-hash: {RUST}\n" in rv and "release: 1.95.0\n" in rv
         and "clang version 20." in versions[str(clang)]
         and run([gcc, "-dumpmachine"]).strip().startswith(b"aarch64"), "wrong native compiler versions or host")
    core, ir, inputs = assemble(root, hepta)
    need((core.sha256, ir.sha256) == (CORE, IR), "stock verified Core or IR drift")
    from hepta.hia_program_llvm import compile_program_llvm
    from hepta.object_symbols import inspect_object_symbols
    need(not out.exists() and root not in out.parents and hepta not in out.parents,
         "new outside-checkout evidence directory required")
    out.mkdir(mode=0o700)
    obj = out / "native.o"
    compiler = compile_program_llvm(ir, program=core, output=obj, clang=str(clang), kind="object")
    syms = inspect_object_symbols(read(out, "native.o", BOUNDS["native.o"]), "ELF64", 183)
    need(syms["defined"] == {EXPORT} and syms["undefined"] <= UNDEFINED, "unexpected native object imports/exports")
    (out / "reference.rs").write_bytes(reference_source(root))
    (out / "driver.rs").write_bytes(read(root, DRIVER, 8192))
    for file, exe, link in (("reference.rs", "original", []),
                            ("driver.rs", "native", ["-C", f"link-arg={obj}"])):
        run([rustc, "--edition=2021", "-O", "-C", "strip=symbols", "-C", f"linker={gcc}",
             *link, out / file, "-o", out / exe])
        elf(read(out, exe, BOUNDS[exe]), {2, 3})
    before = {n: digest(read(out, n, BOUNDS[n])) for n in ("native.o", "original", "native")}
    request = original_request()
    original = run([out / "original"], data=request)
    native_request, expected = native_request_oracle(original)
    native = run([out / "native"], data=native_request, timeout=90)
    need(native == expected, "actual ARM64 status/format/tail differs from retained original")
    need(host() == first_host and binding(root, head) == tree and git(hepta, "rev-parse", "HEAD") == PIN
         and not git(hepta, "status", "--porcelain", "--untracked-files=no")
         and all(digest(Path(f).read_bytes()) == sha for f, sha in tools.items())
         and all(digest(read(out, n, BOUNDS[n])) == sha for n, sha in before.items()),
         "source, tools, hosted runtime or image drift")
    for n, raw in (("original.request", request), ("original.stdout", original),
                   ("native.request", native_request), ("native.stdout", native)):
        (out / n).write_bytes(raw)
    files = {n: read(out, n, limit) for n, limit in BOUNDS.items()}
    p = {"schema": SCHEMA, "result": "PASS_DIAGNOSTIC_ONLY", "head": head, "tree": tree,
         "run": run_id, "attempt": attempt, "host": first_host, "target": TARGET,
         "hepta": PIN, "source": SOURCES, "composition_inputs": inputs, "composed": COMPOSED,
         "core": CORE, "ir": IR, "tools": tools, "versions": versions, "compiler": compiler,
         "elf": {n: elf(files[n], {1} if n == "native.o" else {2, 3}) for n in before},
         "files": {n: {"bytes": len(v), "sha256": digest(v)} for n, v in files.items()},
         "output_rows": len(finite_bits()), "atomic_refusals": len(controls()),
         "foreign_buffer_abi": False, "direct_or_selfhost": False, "bench_process": False,
         "whole_chain": False, "production": False}
    (out / "report.json").write_text(json.dumps(p, sort_keys=True, indent=2) + "\n")
    verify(root, out, head, tree, run_id, attempt)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    child = parser.add_subparsers(dest="mode", required=True)
    c = child.add_parser("collect")
    c.add_argument("hepta", type=Path)
    c.add_argument("out", type=Path)
    c.add_argument("head")
    v = child.add_parser("verify")
    v.add_argument("out", type=Path)
    for opt in ("head", "tree", "run", "attempt"):
        v.add_argument(opt)
    z = child.add_parser("verify-archive")
    z.add_argument("archive", type=Path)
    for opt in ("archive_sha256", "head", "tree", "run", "attempt"):
        z.add_argument(opt)
    a = parser.parse_args()
    if a.mode == "collect":
        collect(ROOT, a.hepta.resolve(strict=True), a.out.resolve(), a.head)
    elif a.mode == "verify":
        verify(ROOT, a.out.resolve(strict=True), a.head, a.tree, a.run, a.attempt)
    else:
        verify_archive(ROOT, a.archive.absolute(), a.archive_sha256, a.head, a.tree, a.run, a.attempt)
