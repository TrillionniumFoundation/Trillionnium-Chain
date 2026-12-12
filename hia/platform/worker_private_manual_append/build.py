"""Build the native private owner with separately bound genuine HIA decisions."""
from pathlib import Path
import argparse
import json
import os
import shutil
import struct
import subprocess
from hia.platform.build import new_output
from hia.platform.qualification_preflight import COMMAND, require_audit
from hia.platform.worker_journal_file import build as file_build, contract as file_contract
from hia.platform.worker_journal_next_task.contract import verify_renamed_object
from hia.platform.worker_journal_write.contract import elf
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, pinned_toolchain, build_native
from . import contract
from .authoring.generate_emitter import generate, reference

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
    names.update("hia/" + p for p in file_contract.BUILD_INPUTS)
    names.update(file_contract.ROOT_INPUTS)
    names.update(p.relative_to(ROOT).as_posix()
                 for p in (ROOT / "trillionnium/crates").glob("*/Cargo.toml"))
    names.update(("hia/platform/worker_journal_lock/adapter_linux_x64.S",
                  "hia/components.json",
                  "hia/platform/worker_journal_lock/contract.py",
                  "hia/platform/worker_journal_write/contract.py",
                  "hia/platform/worker_journal_append/fixtures.py",
                  "hia/platform/worker_journal_append/contract.py",
                  "hia/platform/worker_journal_read/contract.py",
                  "hia/platform/worker_journal_next_task/contract.py",
                  "hia/platform/worker_journal_next_task/state_parser.py",
                  "hia/platform/elf_object_storage.py", "hia/platform/elf_object_storage.md",
                  "hia/tests/test_elf_object_storage.py",
                  "hia/platform/worker_journal_file/original.py",
                  "hia/platform/worker_journal_file/rust_reference.rs",
                  "hia/platform/worker_journal_file/verification.py",
                  "hia/platform/worker_journal_file/observe.py",
                  "hia/platform/worker_subreaper_install/libc_profile.py",
                  "hia/tests/test_worker_proc_identity.py",
                  "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs",
                  "hia/platform/worker_subreaper_install/original.py",
                  "hia/platform/worker_pipe_drain/original.py",
                  "hia/platform/worker_pipe_drain/contract.py",
                  "hia/tests/original_locked_graph.py", "hia/tools/ml_dsa_original.py",
                  "trillionnium/crates/trnm-worker-agent/src/commit_salt.rs",
                  "trillionnium/Cargo.lock", "rust-toolchain.toml"))
    test = "hia/tests/test_worker_private_manual_append.py"
    names.add(test)
    names.add("hia/tests/test_worker_private_manual_readback.py")
    return {name: identity(ROOT / name) for name in sorted(names)}


def inspect_product(path, file_image, policy_object):
    raw = Path(path).read_bytes()
    header, sections, symbols, _ = elf(raw)
    contract.require(header[1] == 3, "Native owner is not an ordinary shared ELF")
    segments = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + i * header[9])
                for i in range(header[10])]
    contract.require(all((row[1] & 3) != 3 for row in segments if row[0] == 1),
                     "Native owner has a writable executable segment")
    contract.require([row[1] for row in segments if row[0] == 0x6474e551] == [6],
                     "Native owner stack must be non-executable")
    contract.require(len([row for row in segments if row[0] == 0x6474e552]) == 1,
                     "Native owner needs actual GNU RELRO")
    rx, rw = sections[".wpm_file_rx"], sections[".wpm_file_rw"]
    contract.require((rx["bytes"], rw["bytes"], rx["flags"], rw["flags"])
                     == (8192, 4096, 6, 3) and rw["address"] == rx["address"] + 8192
                     and rx["data"] + rw["data"] == file_image,
                     "Linking changed immutable file bytes or their shared state address")
    _, original_sections, original_symbols, _ = elf(Path(policy_object).read_bytes())
    body = original_sections[".text"]["data"]
    contract.require(not any(s["bytes"] for n, s in original_sections.items()
                             if n.startswith((".rela", ".rel."))),
                     "Genuine HIA policy unexpectedly needs relocations")
    entries = [row for row in original_symbols(".symtab") if row["name"] == "f0"]
    contract.require(len(entries) == 1 and entries[0]["value"] == 0,
                     "Genuine HIA object entry no longer begins its whole text")
    entries = [row for row in symbols(".symtab") if row["name"] == "wpm_policy_hia"]
    contract.require(len(entries) == 1, "Actual genuine HIA policy is absent or ambiguous")
    entry = entries[0]
    section = next(s for s in sections.values() if s["index"] == entry["section"])
    offset = entry["value"] - section["address"]
    contract.require(section["flags"] == 6 and section["data"][offset:offset + len(body)] == body,
                     "Final owner changed the genuine HIA business instructions")
    exports = subprocess.check_output([TOOLS["nm"], "-D", "--defined-only", path], timeout=15)
    contract.require([line.split()[-1] for line in exports.decode().splitlines()] == list(contract.PUBLIC),
                     "Private owner export surface changed")
    return {"format": "ELF64LE", "machine": "x86_64", "type": "ET_DYN", "rwx": False,
            "stack": "RW", "relro": True, "file_sha256": contract.digest(file_image),
            "genuine_hia_policy_text": {"bytes": len(body), "sha256": contract.digest(body)},
            "public_exports": list(contract.PUBLIC), "singleton_context_per_loaded_owner_image": True}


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
    actual_file, file_proof = file_build.build(out / "file")
    file_image = actual_file.read_bytes()
    contract.file_image(file_image)
    expected = reference(file_image, out / "platform-reference")
    contract.require((HERE / "emitter.hepta").read_bytes() == generate(file_image),
                     "Source-owned ISA object constructor differs from reviewed instructions")
    calls = []
    with NativeModule(HERE / "emitter.hepta", backend="selfhost", byte_exports=("f0",)) as emitter:
        request = contract.REQUEST + file_image
        for name, supplied, capacity in (("exact", request, len(expected) + 17),
                                         ("empty", b"", len(expected)),
                                         ("wrong", b"wrongtag" + file_image, len(expected)),
                                         ("long", request + b"x", len(expected)),
                                         ("short-output", request, len(expected) - 1)):
            args = [supplied, b"\xa7" * capacity, b"private-manual-platform-constructor"]
            observed = emitter.call("f0", args, timeout=60).require_returned()
            if name == "exact":
                contract.require(observed.value == len(expected) and observed.arguments ==
                                 [request, expected + b"\xa7" * 17, args[2]],
                                 "Actual HIA constructor emitted a different ISA object")
                (out / "adapter.o").write_bytes(observed.arguments[1][:len(expected)])
            else:
                contract.require(observed.value == 0xfffffffe and observed.arguments == args,
                                 "ISA constructor refusal changed caller-owned allocations")
            calls.append({"case": name, "value": observed.value, "abi_status": observed.abi_status})
        save(out / "constructor-build.json", emitter.receipt)
        save(out / "constructor-core.json", emitter.document)
        shutil.copy2(emitter.library, out / "constructor.so")
    compiler = Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    contract.require(identity(compiler)["sha256"] == contract.COMPILER_SHA256,
                     "Exact retained native compiler required")
    policy, document = build_native(HERE / "policy.hepta", out / "policy.o", backend="selfhost",
        kind="object", byte_exports=("f0",), compiler=str(compiler), compiler_sha256=contract.COMPILER_SHA256)
    save(out / "policy-build.json", policy)
    save(out / "policy-core.json", document)
    _, _, adapter_symbols, _ = elf((out / "adapter.o").read_bytes())
    internal_names = {"wpm_context", "wpm_context_acquire", "wpm_context_release", "wpm_file_metadata",
                      "wpm_file_close", "wpm_create_dirs", "wpm_path_parent", "wpm_statx_state"}
    internal = [row for row in adapter_symbols(".symtab") if row["name"] in internal_names]
    contract.require({row["name"] for row in internal} == internal_names
                     and len(internal) == len(internal_names)
                     and all(row["info"] >> 4 == 1 and row["other"] == 2 and row["section"] for row in internal),
                     "Future adapters cannot resolve the one shared hidden owner context/boundary")
    renamed = out / "policy-private.o"
    rename = subprocess.run([TOOLS["objcopy"], "--redefine-sym", "f0=wpm_policy_hia",
                             out / "policy.o", renamed], capture_output=True, timeout=30)
    (out / "rename.stdout.raw").write_bytes(rename.stdout)
    (out / "rename.stderr.raw").write_bytes(rename.stderr)
    contract.require(rename.returncode == 0 and not rename.stdout and not rename.stderr,
                     "Private HIA symbol rename failed")
    rename_proof = verify_renamed_object((out / "policy.o").read_bytes(), renamed.read_bytes(),
                                       "f0", "wpm_policy_hia")
    objects = [out / "adapter.o", renamed]
    object_before = {str(path): identity(path) for path in objects}
    for name in ("owned.map", "owner_sections.ld"):
        shutil.copy2(HERE / name, out / name)
    target = out / "owner.so"
    argv = [str(TOOLS["ld"]), "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
            "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both", "-Bsymbolic-functions",
            "--version-script=" + str(out / "owned.map"), "-T", str(out / "owner_sections.ld"), "-t",
            *map(str, objects), "-lc", "-o", str(target)]
    linked = subprocess.run(argv, capture_output=True, timeout=30, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
    (out / "link.stdout.raw").write_bytes(linked.stdout)
    (out / "link.stderr.raw").write_bytes(linked.stderr)
    contract.require(linked.returncode == 0 and not linked.stderr,
                     "Complete native private owner link failed: " + linked.stderr.decode(errors="replace"))
    trace = linked.stdout.decode().splitlines()
    contract.require(trace[:len(objects)] == list(map(str, objects)), "Native linker object roster differs")
    platform_inputs = {name: identity(name) for name in trace[len(objects):]}
    inspection = inspect_product(target, file_image, out / "policy.o")
    contract.require({str(path): identity(path) for path in objects} == object_before,
                     "Source-bound native object changed while linking")
    contract.require(all(identity(path) == tools[name] for name, path in TOOLS.items()),
                     "Native build tool changed")
    contract.require(all(identity(name) == value for name, value in platform_inputs.items()),
                     "Native platform link input changed")
    contract.require(identity(compiler)["sha256"] == contract.COMPILER_SHA256,
                     "Pinned native compiler changed during construction")
    after = sources()
    save(out / "source-after.json", after)
    contract.require(before == after, "Private manual source changed during native construction")
    proof = {"schema": "trnm.worker-private-manual-append-build.v2", "status": "PASS",
             "source_inputs": before, "source_after": after, "build_tools": tools,
             "file": file_proof, "constructor_calls": calls, "adapter_object": identity(out / "adapter.o"),
             "policy": policy, "policy_rename": rename_proof, "artifact": identity(target),
             "shared_internal_symbols": internal,
             "inspection": inspection, "link": {"argv": argv, "exit_code": linked.returncode,
             "inputs": trace, "object_identities": object_before}, "platform_inputs": platform_inputs,
             "genuine_hia_business_decisions": True, "platform_isa_boundary": True,
             "emitted_object_literals_are_business_hia": False, "runtime_host_business_proxy": False,
             "automatic_submission_implemented": False, "whole_worker_native": False,
             "allocator_panic_unwind_equivalence": False, "production_activation": False,
             "semantic_qualification_by_this_build": False}
    save(out / "build.json", proof)
    return target, proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    path, proof = build(args.output)
    print(json.dumps({"status": proof["status"], "artifact": str(path), **identity(path)}))
