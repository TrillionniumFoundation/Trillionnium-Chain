"""Emit the distinct Worker leaf owner without replacing the full-path archive."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess

from hia.platform.worker_journal_write.contract import elf
from hia.tools.toolchain import build_native, pinned_toolchain

ROOT = Path(__file__).resolve().parents[3]
SOURCE = "hia/src/worker_agent/shell_program.hepta"
SYMBOL = "trnm_worker_shell_leaf_hia_v1"
COMPILER = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
ORIGINAL = "2e9589ca691177accbc58b6b32655346ad67d46cfce3f77f2734e39e85214c01"
WORKER = "trillionnium/crates/trnm-worker-agent/"
BOUNDARY = "trillionnium/crates/trnm-worker-task-state-boundary/"
ROSTER = tuple(sorted((
    SOURCE, "hia/components.json", "hia/toolchain.lock.json", "hia/tools/toolchain.py",
    "hia/platform/worker_journal_write/contract.py",
    "hia/platform/worker_shell_leaf_v1/static_build.py",
    "hia/platform/worker_shell_leaf_v1/CONTRACT.md",
    "hia/tests/rust_worker_shell_program_native.rs",
    "hia/tests/rust_worker_shell_program_boundary.rs",
    "hia/tests/rust_worker_shell_profiles_coexist.rs",
    "hia/tests/test_worker_shell_program.py",
    "hia/tests/worker_shell_program_selected.rs",
    "hia/src/worker_agent/shell_program_classification.hepta",
    "rust-toolchain.toml", "trillionnium/Cargo.toml", "trillionnium/Cargo.lock",
    *(WORKER + name for name in ("Cargo.toml", "build.rs", "src/main.rs", "src/tests.rs")),
    *(BOUNDARY + name for name in ("Cargo.toml", "build.rs", "shell_leaf_build.rs",
                                   "src/lib.rs", "src/shell_program.rs", "src/shell_program_leaf.rs")),
)))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, "aliased leaf input")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "nonregular leaf input")
    raw = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    require(all(getattr(before, key) == getattr(after, key) for key in fields), "leaf input changed")
    return raw


def function(raw, name):
    declaration = ("fn " + name + "(").encode()
    require(raw.count(declaration) == 1, "leaf oracle function is ambiguous: " + name)
    start = raw.index(declaration)
    return raw[start:raw.index(b"\n}\n", start) + 2]


def source_map():
    actual = read(ROOT / (WORKER + "src/main.rs"))
    fixture = read(ROOT / "hia/tests/worker_shell_program_selected.rs")
    require(identity(function(actual, "is_forbidden_shell_program_original"))["sha256"] == ORIGINAL,
            "complete retained original Worker shell oracle differs")
    for name in ("is_forbidden_shell_program", "is_forbidden_shell_program_original"):
        require(function(actual, name) == function(fixture, name),
                "complete Worker shell caller/original oracle differs: " + name)
    return {name: identity(read(ROOT / name)) for name in ROSTER}


def put(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
    require(read(path) == raw, "leaf output readback differs")


def emit(output):
    output = Path(output).absolute()
    require(output.resolve() == output and not output.is_relative_to(ROOT), "external leaf output required")
    require(not output.exists() and not output.is_symlink(), "fresh leaf output required")
    subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=ROOT, check=True)
    _, pin = pinned_toolchain()
    compiler = Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    require(identity(read(compiler))["sha256"] == COMPILER, "leaf compiler pin differs")
    before = source_map()
    output.mkdir(parents=True, mode=0o700)
    original, renamed = output / "original.o", output / "shell_leaf.o"
    receipt, core = build_native(ROOT / SOURCE, original, kind="object", byte_exports=("f0",),
                                backend="selfhost", compiler=compiler, compiler_sha256=COMPILER)
    require(receipt["claims"]["self_hosted"] and not receipt["claims"]["fallback_used"]
            and not receipt["claims"]["python_emitter_used"] and len(core["functions"]) == 2,
            "leaf object is not the exact native two-function owner")
    commands = []
    def run(argv):
        result = subprocess.run([str(value) for value in argv], cwd=ROOT, capture_output=True, timeout=60)
        row = {"argv": [str(value) for value in argv], "returncode": result.returncode,
               "stdout": identity(result.stdout), "stderr": identity(result.stderr)}
        number = len(commands)
        put(output / f"command-{number}.stdout", result.stdout)
        put(output / f"command-{number}.stderr", result.stderr)
        commands.append(row)
        require(result.returncode == 0, "leaf native archive command failed")
        return result.stdout
    run(["objcopy", "--redefine-sym", "f0=" + SYMBOL, original, renamed])
    _, original_sections, _, _ = elf(read(original))
    _, sections, symbols, _ = elf(read(renamed))
    code = sections[".text"]["data"]
    require(sections[".text"]["flags"] == 6 and code == original_sections[".text"]["data"],
            "leaf symbol rename changed instructions")
    require(not any(section["bytes"] for section in sections.values() if section["type"] in (4, 9)),
            "leaf object has relocations")
    table = symbols(".symtab")
    require(not any(row["name"] and not row["section"] for row in table), "leaf object has imports")
    require([row["name"] for row in table if row["section"] and row["info"] >> 4 == 1] == [SYMBOL],
            "leaf public symbol roster differs")
    archive = output / "libtrnm_worker_shell_leaf_hia.a"
    run(["ar", "crsD", archive, renamed])
    require(run(["ar", "t", archive]) == b"shell_leaf.o\n", "leaf archive roster differs")
    raw = read(archive)
    compact = raw.hex()
    encoded = ("\n".join(compact[index:index + 96] for index in range(0, len(compact), 96)) + "\n").encode()
    require(before == source_map(), "leaf source changed during emission")
    manifest = {"schema": "trnm.worker-shell-leaf-static.v1", "compiler_sha256": COMPILER,
                "toolchain_commit": pin["revision"], "backend": "selfhost",
                "target": "x86_64-unknown-linux-gnu", "self_hosted": True, "fallback_used": False,
                "sources": before, "archive": identity(raw), "object": identity(read(renamed)),
                "code": identity(code), "symbol": SYMBOL, "whole_worker_qualified": False}
    manifest_raw = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    lines = ["// Generated from actual pinned Selfhost leaf emission.",
             f"pub const MANIFEST_BYTES: usize = {len(manifest_raw)};",
             f'pub const MANIFEST_SHA256: &str = "{identity(manifest_raw)["sha256"]}";',
             f"pub const ARCHIVE_BYTES: usize = {len(raw)};",
             f"pub const ARCHIVE_HEX_BYTES: usize = {len(encoded)};",
             f'pub const ARCHIVE_SHA256: &str = "{identity(raw)["sha256"]}";',
             "pub const SOURCES: &[(&str, usize, &str)] = &["]
    for name, item in before.items():
        lines.append(f'    ({json.dumps(name)}, {item["bytes"]}, "{item["sha256"]}"),')
    put(output / "shell_leaf_archive.hex", encoded)
    put(output / "shell_leaf_manifest.json", manifest_raw)
    put(output / "shell_leaf_binding.rs", ("\n".join(lines + ["];"]) + "\n").encode())
    put(output / "receipt.json", (json.dumps({"emission": receipt, "commands": commands},
                                            sort_keys=True, indent=2) + "\n").encode())
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    print(json.dumps(emit(parser.parse_args().output), sort_keys=True))
