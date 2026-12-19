"""Build genuine HIA task paths and the explicit native lock lifetime owner."""
from pathlib import Path
import argparse
import json
import os
import shutil
import struct
import subprocess
from hia.platform.build import new_output
from hia.platform.qualification_preflight import COMMAND, require_audit
from hia.platform.worker_journal_lock import build as lock_build, contract as lock_contract
from hia.platform.worker_journal_next_task.contract import verify_renamed_object
from hia.platform.worker_journal_write.contract import elf
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, pinned_toolchain, build_native
from . import contract
from .authoring.generate_emitter import generate, reference
from .authoring.generate_path import generate as generate_path, HELPERS

HERE = Path(__file__).resolve().parent
ROOT = HIA_ROOT.parent
TOOLS = {name: Path("/usr/bin", name).resolve(strict=True)
         for name in ("as", "ld", "objcopy", "nm", "readelf")}


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": contract.digest(raw)}


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def sources():
    names = {p.relative_to(ROOT).as_posix() for p in HERE.rglob("*")
             if p.is_file() and "__pycache__" not in p.parts}
    names.update("hia/" + p for p in lock_contract.BUILD_INPUTS)
    names.update(lock_contract.ROOT_INPUTS)
    names.update(p.relative_to(ROOT).as_posix()
                 for p in (ROOT / "trillionnium/crates").glob("*/Cargo.toml"))
    names.update("hia/" + name for name in HELPERS)
    names.update((contract.PATH_SOURCE, "hia/components.json",
        "hia/tools/generate_worker_commitment_hash.py",
        "hia/tools/generate_worker_automatic_submission_replay.py",
        "hia/platform/worker_journal_write/contract.py",
        "hia/platform/worker_journal_next_task/contract.py",
        "hia/platform/worker_journal_next_task/state_parser.py",
        "hia/platform/worker_journal_append/contract.py",
        "hia/platform/worker_journal_read/contract.py",
        "hia/platform/worker_journal_lock/original.py",
        "hia/platform/worker_journal_lock/observe.py", "hia/platform/worker_journal_file/observe.py",
        "hia/platform/worker_journal_lock/rust_reference.rs",
        "hia/platform/worker_journal_file/original.py",
        "hia/platform/worker_pipe_drain/original.py",
        "hia/platform/worker_pipe_drain/contract.py",
        "hia/platform/worker_subreaper_install/original.py",
        "hia/platform/elf_object_storage.py", "hia/platform/elf_object_storage.md",
        "hia/tests/test_elf_object_storage.py", "hia/tests/original_locked_graph.py",
        "hia/tools/ml_dsa_original.py",
        "trillionnium/crates/trnm-worker-agent/src/main.rs",
        "trillionnium/Cargo.lock", "rust-toolchain.toml"))
    test = "hia/tests/test_worker_task_lock.py"
    if (ROOT / test).exists():
        names.add(test)
    return {name: identity(ROOT / name) for name in sorted(names)}


def inspect_product(path, lock_image, path_object):
    raw = Path(path).read_bytes()
    header, sections, symbols, _ = elf(raw)
    contract.require(header[1] == 3, "Native task owner must be an ordinary shared ELF")
    segments = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + i * header[9])
                for i in range(header[10])]
    contract.require(all((row[1] & 3) != 3 for row in segments if row[0] == 1),
                     "Task owner has a writable executable segment")
    contract.require([row[1] for row in segments if row[0] == 0x6474e551] == [6],
                     "Task owner stack must be non-executable")
    contract.require(len([row for row in segments if row[0] == 0x6474e552]) == 1,
                     "Task owner needs actual GNU RELRO")
    rx, rw = sections[".wtl_lock_rx"], sections[".wtl_lock_rw"]
    contract.require((rx["bytes"], rw["bytes"], rx["flags"], rw["flags"])
                     == (16384, 4096, 6, 3) and rw["address"] == rx["address"] + 16384
                     and rx["data"] + rw["data"] == lock_image,
                     "Final owner changed immutable lock/file bytes or shared cache address")
    _, origin, origin_symbols, _ = elf(Path(path_object).read_bytes())
    body = origin[".text"]["data"]
    contract.require(not any(s["bytes"] for n, s in origin.items()
                             if n.startswith((".rela", ".rel."))),
                     "Genuine HIA path object unexpectedly needs relocations")
    entries = [row for row in origin_symbols(".symtab") if row["name"] == "f0"]
    contract.require(len(entries) == 1 and entries[0]["value"] == 0,
                     "Genuine HIA object entry no longer begins its complete text")
    entries = [row for row in symbols(".symtab") if row["name"] == "wtl_path_hia"]
    contract.require(len(entries) == 1, "Genuine HIA task path is absent or ambiguous")
    entry = entries[0]
    section = next(s for s in sections.values() if s["index"] == entry["section"])
    offset = entry["value"] - section["address"]
    contract.require(section["flags"] == 6 and section["data"][offset:offset + len(body)] == body,
                     "Final owner changed genuine HIA path instructions")
    exports = subprocess.check_output([TOOLS["nm"], "-D", "--defined-only", path], timeout=15)
    contract.require([line.split()[-1] for line in exports.decode().splitlines()] == list(contract.PUBLIC),
                     "Task owner export surface changed")
    imports = subprocess.check_output([TOOLS["nm"], "-D", "--undefined-only", path], timeout=15)
    contract.require(not imports, "Task owner unexpectedly imports runtime functions")
    return {"format": "ELF64LE", "machine": "x86_64", "type": "ET_DYN", "rwx": False,
            "stack": "RW", "relro": True, "lock_sha256": contract.digest(lock_image),
            "genuine_hia_path_text": {"bytes": len(body), "sha256": contract.digest(body)},
            "public_exports": list(contract.PUBLIC), "runtime_imports": [],
            "one_embedded_file_statx_cache": True}


def build(output):
    out = new_output(Path(output))
    pinned_toolchain()
    before = sources()
    save(out / "source-before.json", before)
    for name in before:
        target = out / "source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)
    tools = {name: identity(path) for name, path in TOOLS.items()}
    preflight = out / "preflight"
    preflight.mkdir()
    gate = subprocess.run(COMMAND, cwd=ROOT, capture_output=True, timeout=30)
    (preflight / "stdout.raw").write_bytes(gate.stdout)
    (preflight / "stderr.raw").write_bytes(gate.stderr)
    save(preflight / "receipt.json", {"argv": COMMAND, "cwd": str(ROOT), "exit_code": gate.returncode,
         "timed_out": False, "timeout_seconds": 30, "stdout": identity(preflight / "stdout.raw"),
         "stderr": identity(preflight / "stderr.raw")})
    require_audit(preflight)
    actual_lock, lock_proof = lock_build.build(out / "lock")
    lock_image = actual_lock.read_bytes()
    contract.lock_image(lock_image)
    expected = reference(lock_image, out / "platform-reference")
    contract.require((HERE / "emitter.hepta").read_bytes() == generate(lock_image),
                     "Source-owned ISA constructor differs from reviewed instructions")
    contract.require((ROOT / contract.PATH_SOURCE).read_bytes() == generate_path(),
                     "Genuine HIA task path differs from pinned authoring inputs")
    calls = []
    with NativeModule(HERE / "emitter.hepta", backend="selfhost", byte_exports=("f0",)) as emitter:
        request = contract.REQUEST + lock_image
        for name, supplied, capacity in (("exact", request, len(expected) + 17),
                                         ("empty", b"", len(expected)),
                                         ("wrong", b"wrongtag" + lock_image, len(expected)),
                                         ("long", request + b"x", len(expected)),
                                         ("short-output", request, len(expected) - 1)):
            args = [supplied, b"\xa7" * capacity, b"task-lock-platform-constructor"]
            observed = emitter.call("f0", args, timeout=60).require_returned()
            if name == "exact":
                contract.require(observed.value == len(expected) and observed.arguments ==
                                 [request, expected + b"\xa7" * 17, args[2]],
                                 "Actual HIA constructor emitted a different ISA object")
                (out / "adapter.o").write_bytes(observed.arguments[1][:len(expected)])
            else:
                contract.require(observed.value == 0xfffffffe and observed.arguments == args,
                                 "ISA constructor refusal changed caller allocations")
            calls.append({"case": name, "value": observed.value, "abi_status": observed.abi_status})
        save(out / "constructor-build.json", emitter.receipt)
        shutil.copy2(emitter.library, out / "constructor.so")
    compiler = Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    contract.require(identity(compiler)["sha256"] == contract.COMPILER_SHA256,
                     "Exact retained native compiler required")
    path_proof, document = build_native(ROOT / contract.PATH_SOURCE, out / "path.o", backend="selfhost",
        kind="object", byte_exports=("f0",), compiler=str(compiler), compiler_sha256=contract.COMPILER_SHA256)
    save(out / "path-build.json", path_proof)
    save(out / "path-core.json", document)
    renamed = out / "path-private.o"
    rename = subprocess.run([TOOLS["objcopy"], "--redefine-sym", "f0=wtl_path_hia",
                             out / "path.o", renamed], capture_output=True, timeout=30)
    (out / "rename.stdout.raw").write_bytes(rename.stdout)
    (out / "rename.stderr.raw").write_bytes(rename.stderr)
    contract.require(rename.returncode == 0 and not rename.stdout and not rename.stderr,
                     "Private HIA symbol rename failed")
    rename_proof = verify_renamed_object((out / "path.o").read_bytes(), renamed.read_bytes(), "f0", "wtl_path_hia")
    objects = [out / "adapter.o", renamed]
    object_before = {str(path): identity(path) for path in objects}
    for name in ("owned.map", "owner_sections.ld"):
        shutil.copy2(HERE / name, out / name)
    target = out / "owner.so"
    argv = [str(TOOLS["ld"]), "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
            "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both", "-Bsymbolic-functions",
            "--version-script=" + str(out / "owned.map"), "-T", str(out / "owner_sections.ld"), "-t",
            *map(str, objects), "-o", str(target)]
    linked = subprocess.run(argv, capture_output=True, timeout=30, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
    (out / "link.stdout.raw").write_bytes(linked.stdout)
    (out / "link.stderr.raw").write_bytes(linked.stderr)
    contract.require(linked.returncode == 0 and not linked.stderr,
                     "Complete task owner link failed: " + linked.stderr.decode(errors="replace"))
    trace = linked.stdout.decode().splitlines()
    contract.require(trace == list(map(str, objects)), "Native linker input roster differs")
    inspection = inspect_product(target, lock_image, out / "path.o")
    contract.require({str(path): identity(path) for path in objects} == object_before,
                     "Source-bound native object changed while linking")
    contract.require(all(identity(path) == tools[name] for name, path in TOOLS.items()), "Native build tool changed")
    contract.require(identity(compiler)["sha256"] == contract.COMPILER_SHA256, "Pinned compiler changed")
    after = sources()
    save(out / "source-after.json", after)
    contract.require(before == after, "Task owner source changed during construction")
    proof = {"schema": "trnm.worker-task-lock-build.v1", "status": "PASS",
             "source_inputs": before, "source_after": after, "build_tools": tools,
             "lock": lock_proof, "constructor_calls": calls, "adapter_object": identity(out / "adapter.o"),
             "path": path_proof, "path_rename": rename_proof, "artifact": identity(target),
             "inspection": inspection, "link": {"argv": argv, "exit_code": linked.returncode,
             "inputs": trace, "object_identities": object_before},
             "genuine_hia_path_decisions": True, "platform_isa_boundary": True,
             "emitted_object_literals_are_business_hia": False, "runtime_host_business_proxy": False,
             "whole_worker_native": False, "allocator_panic_unwind_equivalence": False,
             "production_activation": False, "semantic_qualification_by_this_build": False}
    save(out / "build.json", proof)
    return target, proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    path, proof = build(args.output)
    print(json.dumps({"status": proof["status"], "artifact": str(path), **identity(path)}))
