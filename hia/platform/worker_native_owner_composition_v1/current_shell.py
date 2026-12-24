#!/usr/bin/env python3
"""Emit the separately selected Worker shell candidate from pinned Selfhost."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from hia.tools.toolchain import build_native
from hia.platform.worker_journal_write.contract import elf

COMPILER = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
TOOLCHAIN = "f33d8da316de8fdf27b504371f1a5310997ff548"
SOURCE = "hia/src/worker_agent/shell_program_classification.hepta"
SYMBOL = "trnm_worker_shell_program_path_hia_v1"
WORKER = "trillionnium/crates/trnm-worker-agent/"
BOUNDARY = "trillionnium/crates/trnm-worker-task-state-boundary/"
ROSTER = sorted([
    SOURCE, "hia/toolchain.lock.json", "hia/tools/toolchain.py",
    'hia/platform/worker_decisions/audit_shell_current_v1.py',
    'hia/platform/worker_native_owner_composition_v1/current_shell.py',
    'hia/platform/worker_runtime_activation/CONTRACT.md',
    'hia/platform/worker_shell_program/canonical_merge_source_inverse.json',
    'hia/platform/worker_shell_program/runtime_activation_parent_inverse.json',
    'hia/platform/worker_shell_program/source_inverse.json',
    'hia/tests/rust_worker_runtime_activation.rs',
    'hia/tests/rust_worker_shell_path_composition.rs',
    'hia/tests/worker_shell_canonical_merge_original.py',
    'hia/tests/worker_shell_path_merge_original.py',
    'trillionnium/crates/trnm-worker-agent/src/command_runtime.rs',
    'trillionnium/crates/trnm-worker-task-state-boundary/src/shell_program_path.rs',

    "hia/platform/worker_profiles_successor_v5/shell_producer.py",
    "hia/platform/worker_profiles_successor_v6/shell_producer.py",
    "hia/platform/worker_profiles_successor_v4/shell_producer.py",
    "hia/platform/worker_profiles_successor_v3/shell_producer.py",
    "hia/platform/worker_shell_program/static_build.py",
    "hia/src/worker_agent/shell_program_classification.md",
    "hia/tests/test_worker_shell_program.py",
    *[WORKER + path for path in ["Cargo.toml", "build.rs", "src/main.rs",
        "src/command_runtime_parse.rs", "src/llm_runtime_exec.rs", "src/tests.rs"]],
    *[BOUNDARY + path for path in ["Cargo.toml", "build.rs",
        "src/lib.rs", "src/shell_program.rs", "shell_program_build.rs"]],
])

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def identity(raw):
    return {"bytes": len(raw), "sha256": digest(raw)}

def source_map():
    result = {}
    for name in ROSTER:
        path = ROOT / name
        assert path.is_file() and path.stat().st_nlink == 1
        assert not any(parent.is_symlink() for parent in (path, *path.parents))
        result[name] = identity(path.read_bytes())
    return result

def emit(output):
    output = Path(output).resolve()
    assert not output.is_relative_to(ROOT), "emission must be outside checkout"
    output.mkdir(parents=True, exist_ok=False)
    subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=ROOT, check=True)
    compiler = Path(os.environ["HIA_NATIVE_COMPILER"])
    toolchain = Path(os.environ["HIA_TOOLCHAIN_ROOT"])
    assert digest(compiler.read_bytes()) == COMPILER
    assert subprocess.check_output(["git", "-C", str(toolchain), "rev-parse", "HEAD"]).decode().strip() == TOOLCHAIN
    before = source_map()
    original = output / "original.o"
    renamed = output / "shell_program.o"
    receipt, core = build_native(ROOT / SOURCE, original, kind="object",
        byte_exports=("f0",), backend="selfhost", compiler=str(compiler),
        compiler_sha256=COMPILER)
    assert receipt["compiler_sha256"] == COMPILER
    assert receipt["claims"]["self_hosted"] and not receipt["claims"]["fallback_used"]
    subprocess.run(["objcopy", "--redefine-sym", "f0=" + SYMBOL, original, renamed], check=True)
    _, sections, symbols, _ = elf(renamed.read_bytes())
    _, original_sections, _, _ = elf(original.read_bytes())
    code = sections[".text"]["data"]
    assert sections[".text"]["flags"] == 6 and code == original_sections[".text"]["data"]
    assert not any(s["bytes"] for s in sections.values() if s["type"] in (4, 9))
    table = symbols(".symtab")
    assert not any(s["name"] and not s["section"] for s in table)
    assert [s["name"] for s in table if s["section"] and s["info"] >> 4 == 1] == [SYMBOL]
    archive = output / "libtrnm_worker_shell_program_hia.a"
    subprocess.run(["ar", "crsD", archive, renamed], check=True)
    assert subprocess.check_output(["ar", "t", archive]) == b"shell_program.o\n"
    raw = archive.read_bytes()
    compact = raw.hex()
    encoded = ("\n".join(compact[i:i+96] for i in range(0, len(compact), 96)) + "\n").encode()
    assert before == source_map(), "source changed during emission"
    manifest = {"schema": "trnm.worker-shell-program-static.v1", "compiler_sha256": COMPILER,
        "toolchain_commit": TOOLCHAIN, "backend": "selfhost", "target": "x86_64-unknown-linux-gnu",
        "self_hosted": True, "fallback_used": False, "sources": before, "archive": identity(raw),
        "object": identity(renamed.read_bytes()), "code": identity(code), "symbol": SYMBOL}
    manifest_raw = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    lines = ["// Generated only from actual pinned Selfhost emission.",
        f"pub const MANIFEST_BYTES: usize = {len(manifest_raw)};",
        f'pub const MANIFEST_SHA256: &str = "{digest(manifest_raw)}";',
        f"pub const ARCHIVE_BYTES: usize = {len(raw)};",
        f"pub const ARCHIVE_HEX_BYTES: usize = {len(encoded)};",
        f'pub const ARCHIVE_SHA256: &str = "{digest(raw)}";',
        "pub const SOURCES: &[(&str, usize, &str)] = &["]
    for name, info in before.items():
        lines.append(f'    ({json.dumps(name)}, {info["bytes"]}, "{info["sha256"]}"),')
    (output / "shell_program_archive.hex").write_bytes(encoded)
    (output / "shell_program_manifest.json").write_bytes(manifest_raw)
    (output / "shell_program_binding.rs").write_text("\n".join(lines + ["];"]) + "\n")
    (output / "receipt.json").write_text(json.dumps(receipt, default=str, indent=2))
    (output / "core.json").write_text(json.dumps(core, default=str, indent=2))
    return manifest

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(emit(args.output), sort_keys=True))
