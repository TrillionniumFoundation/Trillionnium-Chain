"""Build and inspect the fresh v2 replay diagnostic machine-code boundary."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import struct

from hia.platform.worker_clock.elf_profile import inspect_owned_shared_elf
from hia.platform.worker_journal_submission_decode.build import held_producer
from hia.platform.worker_journal_submission_decode.original import run
from hia.platform.worker_journal_write.contract import elf, require
from hia.platform.worker_private_automatic_submission.contract import verify_renamed_hia_object
from hia.platform.qualification_preflight import COMMAND, require_audit
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain
from .generate_replay import TARGET, generate

HERE = Path(__file__).resolve().parent
ROOT = HIA_ROOT.parent
ENTRY = "trnm_worker_automatic_replay_diagnostic_v2"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
BINDINGS = {
    "task_lock": ("ce77c4607a17e50a733c4f203206e6c38183abdd3aa335d5c706a9d7a4a21068", 109),
    "ack_append": ("027e723878c5f4bfa79ef6d76b0f3ffae4148ce903ac77e4efd6b689b39ae513", 138),
    "log_append": ("392935f5118437967494a3b3dab9b9709648ef9842df05dbeb13b6c59790294e", 167),
}


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def sources():
    names = set()
    for kind, (pin, count) in BINDINGS.items():
        path = ROOT / "trillionnium/crates/trnm-worker-task-state-boundary/native" / (kind + "_source.json")
        require(identity(path)["sha256"] == pin, "Frozen native manifest changed: " + kind)
        manifest = json.loads(path.read_bytes())
        require(len(manifest["sources"]) == count, "Frozen native source roster changed: " + kind)
        names.add(path.relative_to(ROOT).as_posix())
        for name, expected in manifest["sources"].items():
            relative = Path(name)
            require(not relative.is_absolute() and relative.as_posix() == name and ".." not in relative.parts,
                    "Noncanonical frozen native source path")
            require(identity(ROOT / name) == expected, "Frozen native source changed: " + name)
            names.add(name)
        for extension in ("_selfhost.hex", "_binding.rs", "_sections.ld"):
            binding = path.parent / (kind + extension)
            if binding.exists():
                names.add(binding.relative_to(ROOT).as_posix())
    pins = json.loads((HERE / "replay-source-pins.json").read_bytes())
    for name, expected in pins.items():
        require(identity(ROOT / name) == expected, "Frozen v1 replay dependency changed: " + name)
        names.add(name)
    names.update(path.relative_to(ROOT).as_posix() for path in HERE.rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts)
    names.update((
        "AGENTS.md", "scripts/project-preflight.sh", "scripts/ci/project_boundary.py",
        "PROJECT_BOUNDARY.json", "PROJECT_ID", "config/portability-inventory-v1.json",
        "config/hia-migration-v1.json",
        "rust-toolchain.toml", "trillionnium/Cargo.lock",
        "hia/tools/toolchain.py", "hia/tools/ml_dsa_original.py",
        "hia/platform/qualification_preflight.py", "hia/platform/elf_object_storage.py",
        "hia/platform/worker_clock/elf_profile.py",
        "hia/platform/worker_journal_write/contract.py",
        "hia/platform/worker_journal_next_task/contract.py",
        "hia/platform/worker_journal_submission_decode/build.py",
        "hia/platform/worker_journal_submission_decode/original.py",
        "hia/platform/worker_journal_submission_decode/qualification/cases.py",
        "hia/platform/worker_private_automatic_submission/contract.py",
        "hia/platform/worker_private_automatic_submission/dependency-pins.json",
        "hia/tests/worker_automatic_submission_replay_original.py",
        "hia/tests/test_worker_automatic_submission_replay.py",
        "hia/tests/test_worker_commitment_hash.py", "hia/tests/test_worker_workflow_templates.py",
        "hia/tests/test_worker_audit_active_scope.py", "hia/tests/original_locked_graph.py",
        "hia/tests/native_support.py", "hia/tools/generate_worker_automatic_submission_replay.py",
        "hia/tools/generate_worker_commitment_hash.py",
        "trillionnium/crates/trnm-worker-agent/src/main.rs",
        "trillionnium/crates/trnm-worker-agent/src/commit_salt.rs",
        "trillionnium/crates/trnm-worker-agent/src/workflow_ops.rs",
    ))
    test = ROOT / "hia/tests/test_worker_private_automatic_diagnostics_v2.py"
    if test.exists():
        names.add(test.relative_to(ROOT).as_posix())
    result = {}
    for name in sorted(names):
        path = ROOT / name
        require(path.is_file() and path.stat().st_nlink == 1
                and not any(part.is_symlink() for part in (path, *path.parents)),
                "Missing or aliased v2 source input: " + name)
        result[name] = identity(path)
    return result


def inspect_product(library, original):
    raw = Path(library).read_bytes()
    profile = inspect_owned_shared_elf(raw, (ENTRY,))
    require(profile["unresolved_imports"] == ["calloc", "free"], "Unexpected diagnostic platform imports")
    header, sections, symbols, _ = elf(raw)
    dynamic = symbols(".dynsym")
    relocations = sections[".rela.plt"]["data"]
    plt = sections[".plt"]
    require(len(relocations) % 24 == 0 and plt["bytes"] == 16 * (len(relocations) // 24 + 1),
            "Unexpected diagnostic PLT shape")
    targets = {}
    for index, offset in enumerate(range(0, len(relocations), 24)):
        slot, information, addend = struct.unpack_from("<QQq", relocations, offset)
        position, kind = information >> 32, information & 0xffffffff
        require(kind == 7 and addend == 0 and position < len(dynamic), "Unexpected diagnostic PLT relocation")
        name = dynamic[position]["name"]
        require(name in ("calloc", "free") and name not in targets, "Unexpected diagnostic import")
        at = (index + 1) * 16
        address = plt["address"] + at
        code = plt["data"][at:at + 16]
        require(code[:2] == b"\xff\x25" and address + 6 + struct.unpack_from("<i", code, 2)[0] == slot,
                "Diagnostic PLT instruction does not target its declared slot")
        targets[name] = address
    require(set(targets) == {"calloc", "free"}, "Missing diagnostic allocation import")
    _, owned, owned_symbols, _ = elf(Path(original).read_bytes())
    table = owned_symbols(".symtab")
    entries = [s for s in table if s["name"] == "f0" and s["section"]]
    require(len(entries) == 1 and entries[0]["value"] == 0
            and entries[0]["section"] == owned[".text"]["index"], "Unexpected complete HIA text origin")
    final = [s for s in symbols(".symtab") if s["name"] == ENTRY and s["section"]]
    require(len(final) == 1, "Missing or repeated fresh v2 entry")
    entry = final[0]
    final_section = next(s for s in sections.values() if s["index"] == entry["section"])
    require(final_section["flags"] == 6, "Diagnostic text must be read/execute")
    text = bytearray(owned[".text"]["data"])
    fixed, seen = [], set()
    for name, section in owned.items():
        if section["type"] not in (4, 9) or not section["bytes"]:
            continue
        require(name == ".rela.text" and section["type"] == 4 and section["entry_bytes"] == 24,
                "Unexpected HIA diagnostic relocation section")
        for at in range(0, section["bytes"], 24):
            offset, information, addend = struct.unpack_from("<QQq", section["data"], at)
            position, kind = information >> 32, information & 0xffffffff
            require(kind == 4 and addend == -4 and position < len(table)
                    and 1 <= offset <= len(text) - 4 and offset not in seen,
                    "Unexpected HIA diagnostic allocation fixup")
            symbol = table[position]
            require(symbol["name"] in targets and symbol["section"] == 0 and text[offset - 1] == 0xe8
                    and text[offset:offset + 4] == bytes(4), "Diagnostic relocation changed instruction kind")
            seen.add(offset)
            displacement = targets[symbol["name"]] + addend - (entry["value"] + offset)
            require(-(1 << 31) <= displacement < 1 << 31, "Unreachable diagnostic allocation target")
            struct.pack_into("<i", text, offset, displacement)
            fixed.append({"offset": offset, "symbol": symbol["name"], "target": targets[symbol["name"]]})
    at = entry["value"] - final_section["address"]
    require(0 <= at <= final_section["bytes"] and len(text) <= final_section["bytes"] - at
            and final_section["data"][at:at + len(text)] == text,
            "Final diagnostic text differs beyond exact allocation fixups")
    segments = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + i * header[9])
                for i in range(header[10])]
    require(not any(row[0] == 1 and row[1] & 3 == 3 for row in segments), "Diagnostic ELF has writable executable memory")
    require(len([row for row in segments if row[0] == 0x6474e552]) == 1, "Missing diagnostic RELRO")
    require(len([row for row in segments if row[0] == 0x6474e551 and row[1] & 1 == 0]) == 1,
            "Diagnostic stack is executable or ambiguous")
    return {"profile": profile, "all_text_bytes_compared": True, "text_bytes": len(text),
            "source_text_sha256": hashlib.sha256(owned[".text"]["data"]).hexdigest(),
            "linked_text_sha256": hashlib.sha256(text).hexdigest(), "relocations": fixed,
            "relro": True, "executable_stack": False, "rwx": False}


def build(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    pinned_toolchain()
    before = sources()
    save(directory / "source-before.json", before)
    for name in before:
        copy = directory / "source" / name
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, copy)
    preflight = directory / "preflight"
    preflight.mkdir()
    _, _, receipt = run(preflight, "audit", COMMAND, cwd=ROOT, timeout=30)
    (preflight / "stdout.raw").write_bytes((preflight / "audit.stdout.raw").read_bytes())
    (preflight / "stderr.raw").write_bytes((preflight / "audit.stderr.raw").read_bytes())
    save(preflight / "receipt.json", receipt)
    require_audit(preflight)
    source, authoring = generate()
    require(source == TARGET.read_bytes(), "V2 replay authoring differs")
    save(directory / "authoring.json", authoring)
    compiler = Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    require(identity(compiler)["sha256"] == COMPILER_SHA256, "Fixed native compiler differs")
    tools = {name: Path("/usr/bin", name).resolve(strict=True) for name in ("ld", "objcopy")}
    tool_before = {name: identity(path) for name, path in tools.items()}
    original = directory / "replay-original.o"
    receipt, core = build_native(TARGET, original, byte_exports=("f0",), kind="object",
                                backend="selfhost", compiler=str(compiler), compiler_sha256=COMPILER_SHA256)
    save(directory / "selfhost-build.json", receipt)
    save(directory / "core.json", core)
    from hepta.hia_agent_assembly import render_assembly
    wire_core = dict(core)
    wire_core["module"] = "selfhost_elf"
    wire = render_assembly(wire_core).encode()
    (directory / "compiler.stdin.raw").write_bytes(wire)
    output, compiler_receipt = held_producer(directory / "held-compiler", wire, compiler)
    require(output == original.read_bytes(), "Independent actual native compiler object differs")
    renamed = directory / "replay-v2.o"
    run(directory, "rename", [tools["objcopy"], "--redefine-sym", "f0=" + ENTRY, original, renamed], cwd=ROOT, timeout=30)
    rename = verify_renamed_hia_object(original.read_bytes(), renamed.read_bytes(), "f0", ENTRY)
    (directory / "owned.map").write_text("{\n global: " + ENTRY + ";\n local: *;\n};\n")
    library = directory / "replay-v2.so"
    run(directory, "link", [tools["ld"], "-m", "elf_x86_64", "-shared", "-z", "defs",
        "-z", "noexecstack", "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both",
        "--version-script=" + str(directory / "owned.map"), renamed, "-lc", "-o", library], cwd=ROOT, timeout=30)
    inspection = inspect_product(library, original)
    after = sources()
    save(directory / "source-after.json", after)
    require(before == after and tool_before == {name: identity(path) for name, path in tools.items()}
            and identity(compiler)["sha256"] == COMPILER_SHA256,
            "V2 replay source/tool identity changed during construction")
    result = {"schema": "trnm.worker-automatic-replay-diagnostic-build.v2", "status": "PASS",
              "artifact": identity(library), "source_unchanged": True, "source_inputs": before,
              "authoring": authoring, "compiler": compiler_receipt, "rename": rename, "inspection": inspection,
              "v1_sources_preserved": True, "production_dispatch_changed": False,
              "complete_filesystem_owner": False, "semantic_qualification_by_this_build": False,
              "allocator_panic_unwind_equivalence": False, "whole_worker_native": False}
    save(directory / "build.json", result)
    return library, result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    artifact, result = build(args.output)
    print(json.dumps({"status": result["status"], "artifact": str(artifact), **identity(artifact)}, sort_keys=True))
