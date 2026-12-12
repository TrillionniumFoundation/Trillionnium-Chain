"""Build the complete native journal-to-accepted-set owner.

The existing typed reader is freshly built. HIA owns accepted selection, sorting,
deduplication and membership. The platform adapter remains explicit reviewed ISA.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess

from hia.platform.build import new_output
from hia.platform.worker_journal_ack_lookup.authoring.generate_emitter import REQUEST, generate, reference
from hia.platform.worker_journal_next_task.contract import verify_renamed_object
from hia.platform.worker_journal_typed_read import build as typed_build
from hia.platform.worker_journal_typed_read import contract as typed_contract
from hia.platform.worker_journal_write.contract import elf
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain

HERE = Path(__file__).resolve().parent
ROOT = HIA_ROOT.parent
PUBLIC = tuple("trnm_worker_journal_ack_lookup_" + name + "_v1" for name in
               ("contains", "is_task_acked", "load", "release", "view"))


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def require(value, message):
    if not value:
        raise ValueError(message)


def sources():
    paths = set(typed_build.source_paths())
    paths.update(p for p in HERE.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    paths.update(ROOT / name for name in (
        "hia/src/worker_agent/journal_ack_set.hepta",
        "hia/src/worker_agent/journal_ack_contains.hepta",
        "hia/src/worker_agent/journal_ack_set.md",
        "hia/tests/test_worker_journal_ack_lookup.py"))
    return {p.relative_to(ROOT).as_posix(): identity(p) for p in sorted(paths)}


def inspect_product(path, components, reader):
    raw = Path(path).read_bytes()
    hdr, sections, symbols, _ = elf(raw)
    require(hdr[1] == 3, "Ack lookup must be a shared native owner")
    programs = [struct.unpack_from("<IIQQQQQQ", raw, hdr[5] + i * hdr[9]) for i in range(hdr[10])]
    require(all(p[1] & 3 != 3 for p in programs if p[0] == 1), "Unexpected RWX mapping")
    require([p[1] for p in programs if p[0] == 0x6474e551] == [6], "Non-executable native stack required")
    require(sections[".wjt_read_rx"]["data"] + sections[".wjt_read_rw"]["data"] == reader,
            "Linked reader image changed")
    require(sections[".wjt_read_rw"]["address"] - sections[".wjt_read_rx"]["address"] == 49152,
            "Reader relative state moved")
    table = symbols(".symtab")
    text = sections[".text"]
    observed = {}
    for name, object_path in components.items():
        _, original, _, _ = elf(Path(object_path).read_bytes())
        body = original[".text"]["data"]
        entry = [r for r in table if r["name"] == name and r["section"]]
        require(len(entry) == 1, "Missing native HIA symbol " + name)
        at = entry[0]["value"] - text["address"] + text["offset"]
        require(raw[at:at + len(body)] == body, "Linked HIA text changed: " + name)
        observed[name] = {"text_bytes": len(body), "text_sha256": hashlib.sha256(body).hexdigest()}
    exported = subprocess.check_output(["/usr/bin/nm", "-D", "--defined-only", str(path)], timeout=15)
    require([line.split()[-1] for line in exported.decode().splitlines()] == list(PUBLIC),
            "Ack lookup public exports differ")
    return {"genuine_hia_text": observed, "reader_image_unchanged": True, "rwx": False,
            "public_exports": list(PUBLIC), "platform_isa_semantics_proved": False}


def build(output, *, typed_output=None):
    out = new_output(Path(output))
    pinned_toolchain()
    before = sources()
    save(out / "source-before.json", before)
    for name in before:
        target = out / "source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)
    gate = subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"], cwd=ROOT, capture_output=True, timeout=30)
    (out / "preflight.stdout.raw").write_bytes(gate.stdout)
    (out / "preflight.stderr.raw").write_bytes(gate.stderr)
    require(gate.returncode == 0, "Project preflight failed")
    build_tools = {name: identity(Path("/usr/bin", name).resolve(strict=True))
                   for name in ("as", "ld", "nm", "objcopy")}
    if typed_output is None:
        typed = out / "typed-read"
        _, typed_proof = typed_build.build(typed)
    else:
        typed = Path(typed_output).resolve(strict=True)
        typed_proof = json.loads((typed / "build.json").read_bytes())
        require(typed_proof["status"] == "PASS" and typed_proof["source_inputs"] == typed_build.sources()
                and typed_proof["source_after"] == typed_proof["source_inputs"],
                "Retained typed reader is not this exact source")
    # Capture every typed link input, independently check its fixed product pin
    # and scoped rename, then link only these copies. A prior PASS string alone
    # is never admission for an external artifact directory.
    captured_typed = out / "typed-inputs"
    captured_typed.mkdir()
    raw_owner = (typed / "owner.o").read_bytes()
    typed_contract.inspect_object(raw_owner)
    require(identity(typed / "owner.o") == typed_proof["owner_object"], "Typed reader ownership object changed")
    (captured_typed / "owner.o").write_bytes(raw_owner)
    reader = (typed / "reader/owner.elf").read_bytes()
    typed_contract.reader(reader)
    (captured_typed / "reader.elf").write_bytes(reader)
    fixed = {"wjt_plan": typed_contract.PLANNER_SHA256,
             "wjt_ack": typed_build.ack_build.OBJECT_SHA256,
             "wjt_ingress": typed_build.ingress_build.OBJECT_SHA256}
    for name, expected in fixed.items():
        raw, renamed = (typed / name / "owner.o").read_bytes(), (typed / (name + ".o")).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == expected, "Typed HIA object pin differs: " + name)
        require(identity(typed / name / "owner.o") == typed_proof["renames"][name]["before"]
                and identity(typed / (name + ".o")) == typed_proof["renames"][name]["after"],
                "Typed HIA rename receipt differs: " + name)
        verify_renamed_object(raw, renamed, "f0", name)
        (captured_typed / (name + "-raw.o")).write_bytes(raw)
        (captured_typed / (name + ".o")).write_bytes(renamed)
    expected = reference(out / "platform-reference")
    require((HERE / "emitter.hepta").read_bytes() == generate(), "Ack lookup HIA constructor source differs")
    calls = []
    with NativeModule(HERE / "emitter.hepta", backend="selfhost", byte_exports=("f0",)) as emitter:
        for label, request, capacity in (("exact", REQUEST, len(expected) + 17),
                                         ("empty", b"", len(expected)),
                                         ("wrong", b"wrongtag", len(expected)),
                                         ("short", REQUEST, len(expected) - 1)):
            args = [request, b"\xa7" * capacity, b"private-constructor-scratch"]
            observed = emitter.call("f0", args, timeout=60).require_returned()
            if label == "exact":
                require(observed.value == len(expected) and observed.arguments ==
                        [request, expected + b"\xa7" * 17, args[2]], "Actual HIA constructor output differs")
                (out / "owner.o").write_bytes(observed.arguments[1][:len(expected)])
            else:
                require(observed.value == 0xfffffffe and observed.arguments == args,
                        "Constructor refused input changed writable spans")
            calls.append({"case": label, "value": observed.value, "abi_status": observed.abi_status})
        save(out / "constructor-build.json", emitter.receipt)
        shutil.copy2(emitter.library, out / "constructor.so")
    compiler = Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    require(identity(compiler)["sha256"] == typed_contract.COMPILER_SHA256,
            "The fixed native HIA compiler is required")
    components = {name: captured_typed / (name + "-raw.o") for name in fixed}
    objects = [out / "owner.o", captured_typed / "owner.o"] + [captured_typed / (name + ".o") for name in components]
    receipts = {}
    for name, stem in (("wjal_set_hia", "journal_ack_set"), ("wjal_contains_hia", "journal_ack_contains")):
        original, renamed = out / (name + "-raw.o"), out / (name + ".o")
        proof, core = build_native(HIA_ROOT / ("src/worker_agent/" + stem + ".hepta"), original,
            backend="selfhost", kind="object", byte_exports=("f0",), compiler=str(compiler),
            compiler_sha256=typed_contract.COMPILER_SHA256)
        save(out / (name + "-build.json"), proof)
        save(out / (name + "-core.json"), core)
        run = subprocess.run(["/usr/bin/objcopy", "--redefine-sym", "f0=" + name,
                              str(original), str(renamed)], capture_output=True, timeout=30)
        require(run.returncode == 0 and not run.stdout and not run.stderr, "HIA entry rename failed")
        rename_proof = verify_renamed_object(original.read_bytes(), renamed.read_bytes(), "f0", name)
        receipts[name] = {"build": proof, "rename": rename_proof, "object": identity(renamed)}
        components[name] = original
        objects.append(renamed)
    target = out / "owner.so"
    link_objects = {str(p): identity(p) for p in objects}
    argv = ["/usr/bin/ld", "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
            "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both", "-Bsymbolic-functions",
            "--version-script=" + str(HERE / "owned.map"),
            "-T", str(ROOT / "hia/platform/worker_journal_typed_read/owner_sections.ld"), "-t",
            *map(str, objects), "-lc", "-o", str(target)]
    linked = subprocess.run(argv, capture_output=True, timeout=30, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
    (out / "link.stdout.raw").write_bytes(linked.stdout)
    (out / "link.stderr.raw").write_bytes(linked.stderr)
    require(linked.returncode == 0 and not linked.stderr, "Ack lookup link failed: " + linked.stderr.decode(errors="replace"))
    traces = linked.stdout.decode().splitlines()
    require(traces[:len(objects)] == list(map(str, objects)), "Linker inputs differ from actual HIA products")
    platform_inputs = {name: identity(name) for name in traces[len(objects):]}
    inspections = inspect_product(target, components, reader)
    require({str(p): identity(p) for p in objects} == link_objects,
            "Actual native link inputs changed during linking")
    require(all(identity(Path("/usr/bin", name).resolve(strict=True)) == value
                for name, value in build_tools.items()), "A native build tool changed")
    require(all(identity(name) == value for name, value in platform_inputs.items()),
            "A platform library changed during linking")
    after = sources()
    save(out / "source-after.json", after)
    require(after == before, "Ack lookup source changed during build")
    proof = {"schema": "trnm.worker-journal-ack-lookup-build.v1", "status": "PASS",
             "source_inputs": before, "source_after": after, "typed_reader": typed_proof,
             "constructor_calls": calls, "platform_owner_object": identity(out / "owner.o"),
             "components": receipts, "artifact": identity(target), "inspection": inspections,
             "link": {"argv": argv, "exit_code": linked.returncode, "inputs": traces,
                      "object_identities": link_objects},
             "platform_inputs": platform_inputs, "build_tools": build_tools,
             "genuine_hia_business_logic": True,
             "runtime_host_business_proxy": False, "platform_isa_boundary": True,
             "semantic_qualification_by_this_build": False, "whole_worker_native": False,
             "production_activation": False}
    save(out / "build.json", proof)
    return target, proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--typed-output")
    args = parser.parse_args()
    path, proof = build(args.output, typed_output=args.typed_output)
    print(json.dumps({"status": proof["status"], "artifact": str(path), **identity(path)}))
