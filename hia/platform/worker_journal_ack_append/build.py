"""Build complete clock-dependent native append_ack from unchanged owners."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import subprocess

from hia.platform.build import new_output
from hia.platform.qualification_preflight import COMMAND, require_audit
from hia.platform.worker_journal_append import build as append_build
from hia.platform.worker_journal_append import contract as append_contract
from hia.platform.worker_journal_ack_encode import build as encoder_build
from hia.platform.worker_journal_next_task.contract import verify_renamed_object
from hia.platform.worker_journal_write.contract import elf
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, pinned_toolchain
from .authoring.generate_emitter import REQUEST, generate, reference
from .authoring import generate_append_shared as append_shared
from .contract import PUBLIC
from hia.platform.worker_clock import build as clock_build
from hia.platform.worker_clock.elf_profile import inspect_owned_shared_elf

HERE = Path(__file__).resolve().parent
ROOT = HIA_ROOT.parent
APPEND_OBJECT_SHA256 = "b6d60c3d6e13d9e2a65a5a5d28a7bd44369b08fad0e44e8481544996568ed540"


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def require(value, message):
    if not value:
        raise ValueError(message)


def sources():
    paths = set(append_build.sources())
    paths.update(clock_build.sources())
    for directory in (HERE, ROOT / "hia/platform/worker_journal_ack_encode"):
        paths.update(p.relative_to(ROOT).as_posix() for p in directory.rglob("*")
                     if p.is_file() and "__pycache__" not in p.parts)
    paths.update("hia/" + name for name in encoder_build.INPUTS)
    paths.update(("hia/tests/test_worker_journal_ack_append.py",
                  "hia/tests/test_worker_journal_ack_encode.py",
                  "hia/platform/worker_journal_log_append/qualify.py",
                  "hia/platform/worker_journal_log_append/cases.py",
                  "hia/platform/worker_journal_log_encode/qualification/cases.py",
                  "hia/tests/test_worker_clock.py",
                  "hia/platform/worker_journal_next_task/contract.py",
                  "hia/platform/worker_journal_next_task/state_parser.py",
                  "trillionnium/crates/trnm-worker-agent/src/main.rs"))
    return {name: identity(ROOT / name) for name in sorted(paths)}


def inspect_product(path, objects, reader):
    raw = Path(path).read_bytes()
    shape = append_build.inspect_linked(raw, reader, "shared")
    _, sections, symbols, _ = elf(raw)
    table = symbols(".symtab")
    profile = inspect_owned_shared_elf(raw, PUBLIC)
    imports = sorted({x["name"] for x in symbols(".dynsym") if x["name"] and not x["section"]})
    require(imports == ["__errno_location", "clock_gettime"], "Exact Ack/clock imports differ")
    observed = {}
    for symbol, object_path in objects.items():
        _, original, _, _ = elf(Path(object_path).read_bytes())
        body = original[".text"]["data"]
        entries = [row for row in table if row["name"] == symbol and row["section"]]
        require(len(entries) == 1, "Missing genuine HIA entry: " + symbol)
        at = entries[0]["value"] - sections[".text"]["address"] + sections[".text"]["offset"]
        require(raw[at:at + len(body)] == body, "Linking changed genuine HIA instructions: " + symbol)
        observed[symbol] = {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}
    exported = subprocess.check_output(["/usr/bin/nm", "-D", "--defined-only", str(path)], timeout=15)
    require([line.split()[-1] for line in exported.decode().splitlines()] == list(PUBLIC),
            "Ack append private exports differ")
    return {**shape, "genuine_hia_text": observed, "public_exports": list(PUBLIC),
            "platform_profile": profile, "imports": imports}


def build_shared_append(out, original, reader):
    """Actually emit the source-owned shared projection and retain all refusals."""
    out.mkdir()
    expected = append_shared.reference(reader, out / "reference")
    source = HERE / "append_shared_emitter.hepta"
    require(source.read_bytes() == append_shared.generate(reader),
            "Shared append constructor source differs")
    request = append_shared.REQUEST + reader
    calls = []
    with NativeModule(source, backend="selfhost", byte_exports=("f0",)) as emitter:
        for name, supplied, capacity in (
                ("exact", request, len(expected) + 17),
                ("empty", b"", len(expected)),
                ("wrong", b"wrongtag" + reader, len(expected)),
                ("long", request + b"x", len(expected)),
                ("short-output", request, len(expected) - 1)):
            arguments = [supplied, b"\xa7" * capacity, b"shared-append-constructor-canary"]
            observed = emitter.call("f0", arguments, timeout=60).require_returned()
            case = out / name
            case.mkdir()
            for index, label in enumerate(("request", "output", "scratch")):
                (case / (label + ".before.raw")).write_bytes(arguments[index])
                (case / (label + ".after.raw")).write_bytes(observed.arguments[index])
            if name == "exact":
                require(observed.value == len(expected) and observed.arguments ==
                        [request, expected + b"\xa7" * 17, arguments[2]],
                        "Actual HIA shared constructor output differs")
                (out / "owner.o").write_bytes(observed.arguments[1][:len(expected)])
            else:
                require(observed.value == 0xfffffffe and observed.arguments == arguments,
                        "Shared constructor refusal changed caller allocations: " + name)
            calls.append({"case": name, "value": observed.value, "abi_status": observed.abi_status})
        save(out / "constructor-build.json", emitter.receipt)
        shutil.copy2(emitter.library, out / "constructor.so")
    projection = append_shared.verify_projection(original.read_bytes(), (out / "owner.o").read_bytes())
    proof = {"projection": projection, "constructor_calls": calls,
             "object": identity(out / "owner.o"), "constructor_source": identity(source)}
    save(out / "build.json", proof)
    return out / "owner.o", proof


def build(output):
    out = new_output(Path(output))
    pinned_toolchain()
    before = sources()
    save(out / "source-before.json", before)
    for name in before:
        target = out / "source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)
    preflight = out / "preflight"
    preflight.mkdir()
    gate = subprocess.run(COMMAND, cwd=ROOT, capture_output=True, timeout=30)
    (preflight / "stdout.raw").write_bytes(gate.stdout)
    (preflight / "stderr.raw").write_bytes(gate.stderr)
    save(preflight / "receipt.json", {
        "argv": COMMAND, "cwd": str(ROOT), "exit_code": gate.returncode,
        "timed_out": False, "timeout_seconds": 30,
        "stdout": identity(preflight / "stdout.raw"), "stderr": identity(preflight / "stderr.raw")})
    require_audit(preflight)
    build_tools = {name: identity(Path("/usr/bin", name).resolve(strict=True))
                   for name in ("as", "ld", "nm", "objcopy")}
    append = out / "append"
    _, append_proof = append_build.build(append)
    require(identity(append / "owner.o")["sha256"] == APPEND_OBJECT_SHA256,
            "Existing ordinary append object changed")
    reader = (append / "reader/owner.elf").read_bytes()
    append_contract.reader(reader)
    shared_append, shared_append_proof = build_shared_append(out / "append-shared", append / "owner.o", reader)
    encoder = out / "encoder"
    _, encoder_proof = encoder_build.build(encoder, "selfhost")
    encoder_build.inspect_selfhost((encoder / "owner.o").read_bytes())
    clock = out / "clock"
    _, clock_proof = clock_build.build(clock)
    renamed = out / "encoder.o"
    copied = subprocess.run(["/usr/bin/objcopy", "--redefine-sym", "f0=wjaa_encode_hia",
                             str(encoder / "owner.o"), str(renamed)], capture_output=True, timeout=30)
    (out / "rename.stdout.raw").write_bytes(copied.stdout)
    (out / "rename.stderr.raw").write_bytes(copied.stderr)
    require(copied.returncode == 0 and not copied.stdout and not copied.stderr,
            "Private encoder symbol rename failed")
    rename = verify_renamed_object((encoder / "owner.o").read_bytes(), renamed.read_bytes(),
                                  "f0", "wjaa_encode_hia")
    expected = reference(out / "platform-reference")
    require((HERE / "emitter.hepta").read_bytes() == generate(), "Source-owned ack append constructor differs")
    calls = []
    with NativeModule(HERE / "emitter.hepta", backend="selfhost", byte_exports=("f0",)) as emitter:
        for label, request, capacity in (("exact", REQUEST, len(expected) + 17),
                                         ("empty", b"", len(expected)),
                                         ("wrong", b"wrongtag", len(expected)),
                                         ("short", REQUEST, len(expected) - 1)):
            args = [request, b"\xa7" * capacity, b"private-ack-append-constructor"]
            observed = emitter.call("f0", args, timeout=60).require_returned()
            if label == "exact":
                require(observed.value == len(expected) and observed.arguments ==
                        [request, expected + b"\xa7" * 17, args[2]], "Actual HIA constructor output differs")
                (out / "adapter.o").write_bytes(observed.arguments[1][:len(expected)])
            else:
                require(observed.value == 0xfffffffe and observed.arguments == args,
                        "Constructor refusal changed caller allocations")
            calls.append({"case": label, "value": observed.value, "abi_status": observed.abi_status})
        save(out / "constructor-build.json", emitter.receipt)
        shutil.copy2(emitter.library, out / "constructor.so")
    objects = [out / "adapter.o", shared_append, append / "policy.o", renamed,
               clock / "adapter.o", clock / "conversion-renamed.o"]
    link_objects = {str(path): identity(path) for path in objects}
    for name, source in (("owned.map", HERE / "owned.map"),
                         ("owner_sections.ld", append_build.HERE / "owner_sections.ld")):
        shutil.copy2(source, out / name)
    target = out / "owner.so"
    argv = ["/usr/bin/ld", "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
            "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both", "-Bsymbolic-functions",
            "--version-script=" + str(out / "owned.map"), "-T", str(out / "owner_sections.ld"), "-t",
            *map(str, objects), "-lc", "-o", str(target)]
    linked = subprocess.run(argv, capture_output=True, timeout=30, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
    (out / "link.stdout.raw").write_bytes(linked.stdout)
    (out / "link.stderr.raw").write_bytes(linked.stderr)
    require(linked.returncode == 0 and not linked.stderr,
            "Ack append native link failed: " + linked.stderr.decode(errors="replace"))
    trace = linked.stdout.decode().splitlines()
    require(trace[:len(objects)] == list(map(str, objects)), "Actual native link inputs differ")
    platform_inputs = {name: identity(name) for name in trace[len(objects):]}
    inspection = inspect_product(target, {"f0": append / "policy.o", "wjaa_encode_hia": encoder / "owner.o",
                                          "wnow_millis_hia": clock / "conversion.o"}, reader)
    inspection["append_shared_text"] = append_shared.verify_linked_projection(target.read_bytes(), shared_append.read_bytes())
    require({str(path): identity(path) for path in objects} == link_objects,
            "Actual native object input changed during linking")
    require(all(identity(Path("/usr/bin", name).resolve(strict=True)) == value
                for name, value in build_tools.items()), "Actual native build tool changed")
    require(all(identity(name) == value for name, value in platform_inputs.items()),
            "Actual native platform library changed")
    after = sources()
    save(out / "source-after.json", after)
    require(after == before, "Ack append source changed during construction")
    proof = {"schema": "trnm.worker-journal-ack-append-build.v1", "status": "PASS",
             "source_inputs": before, "source_after": after, "append": append_proof,
             "append_shared_projection": shared_append_proof,
             "clock": clock_proof, "encoder": encoder_proof, "encoder_rename": rename, "constructor_calls": calls,
             "adapter_object": identity(out / "adapter.o"), "artifact": identity(target), "inspection": inspection,
             "link": {"argv": argv, "exit_code": linked.returncode, "inputs": trace,
                      "object_identities": link_objects}, "platform_inputs": platform_inputs, "build_tools": build_tools,
             "genuine_hia_serialization": True, "genuine_hia_journal_admission": True,
             "platform_isa_boundary": True, "runtime_host_business_proxy": False,
             "semantic_qualification_by_this_build": False, "whole_worker_native": False,
             "private_submission_implemented": False, "clock_dependent_ack_implemented": True, "panic_unwind_equivalence": False,
             "production_activation": False}
    save(out / "build.json", proof)
    return target, proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    path, proof = build(args.output)
    print(json.dumps({"status": proof["status"], "artifact": str(path), **identity(path)}))
