"""Build source-bound ingress snapshots from the real typed reader and HIA hash."""
from pathlib import Path
import json
import os
import shutil
import subprocess

from hia.platform.build import new_output
from hia.platform.worker_journal_typed_read import build as typed_build
from hia.platform.worker_journal_next_task.contract import verify_renamed_object
from hia.platform.worker_journal_ingress_snapshot_v2 import contract
from hia.platform.worker_journal_ingress_snapshot_v2.authoring.generate_emitter import generate, reference
from hia.platform.worker_journal_ingress_snapshot_v2.compose_adapter import compose
from hia.platform.worker_journal_ingress_snapshot_v2 import generate_capture
from hia.platform.worker_journal_ack_decode import build as decoder_build
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain

HERE = Path(__file__).resolve().parent
ROOT = HIA_ROOT.parent
DIGEST = HIA_ROOT / "src/worker_agent/journal_snapshot_digest.hepta"
CAPTURE = HERE / "capture.hepta"
identity = typed_build.identity
save = typed_build.save


def sources():
    paths = set(typed_build.source_paths())
    paths.update(p for p in HERE.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    paths.update((DIGEST, HIA_ROOT / "src/worker_agent/journal_snapshot_digest.md",
                  HIA_ROOT / "src/crypto/sha256_stream.hepta",
                  HIA_ROOT / "src/crypto/sha256.hepta",
                  HERE.parent / "worker_journal_ingress_snapshot/adapter_linux_x64.S",
                  HERE.parent / "worker_journal_ingress_snapshot/original.py",
                  HERE.parent / "worker_journal_ingress_snapshot/native.py",
                  HIA_ROOT / "tools/generate_worker_automatic_submission_replay.py",
                  HIA_ROOT / "tools/generate_worker_commitment_hash.py"))
    for name in ("test_worker_journal_ingress_snapshot_v2.py", "test_worker_journal_ingress_snapshot_v2_rust.py"):
        path = HIA_ROOT / "tests" / name
        if path.exists():
            paths.add(path)
    for path in paths:
        contract.require(path.is_file() and not path.is_symlink(), "Missing snapshot source: " + str(path))
    return {p.relative_to(ROOT).as_posix(): identity(p) for p in sorted(paths)}


def build(output):
    out = new_output(Path(output))
    pinned_toolchain()
    contract.require(CAPTURE.read_bytes() == generate_capture.generate(),
                     "V2 diagnostic capture source differs from its authoring")
    before = sources()
    save(out / "source-before.json", before)
    build_tools = {name: identity(path) for name, path in typed_build.TOOLS.items()}
    for name in before:
        target = out / "source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)

    # These are fresh actual products, not a host record/hash callback or an
    # unverified reused library. Preserve all original builder observations.
    _, typed_proof = typed_build.build(out / "typed")
    # Reader build uses an explicit returned image filename. Obtain it from
    # its retained build result rather than assuming the process ELF is raw.
    from hia.platform.worker_journal_read import contract as reader_contract
    candidates = [p for p in (out / "typed/reader").iterdir()
                  if p.is_file() and p.stat().st_size == 53248
                  and contract.digest(p.read_bytes()) == reader_contract.IMAGE_SHA256]
    contract.require(len(candidates) == 1, "Missing exact typed reader image")
    image = candidates[0].read_bytes()
    contract.reader(image)
    contract.require((HERE / "adapter_linux_x64.S").read_bytes() == compose(), "Snapshot adapter changed")
    expected = reference(image, out / "reference")
    contract.inspect_object(expected)
    contract.require((HERE / "emitter.hepta").read_bytes() == generate(image), "Snapshot constructor changed")
    request = contract.REQUEST + image
    constructor = out / "constructor"
    constructor.mkdir()
    calls = []
    with NativeModule(HERE / "emitter.hepta", backend="selfhost", byte_exports=("f0",)) as emitter:
        supplied = [request, b"\xa5" * (len(expected) + 17), b"private-snapshot-constructor"]
        observed = emitter.call("f0", supplied, timeout=60).require_returned()
        contract.require(observed.value == len(expected)
                         and observed.arguments == [request, expected + b"\xa5" * 17, supplied[2]],
                         "HIA snapshot constructor output differs")
        for label, raw in zip(("request", "output", "scratch"), observed.arguments, strict=True):
            (constructor / (label + ".raw")).write_bytes(raw)
        owner = observed.arguments[1][:len(expected)]
        calls.append({"case": "exact", "status": observed.value})
        for label, value, capacity in (("empty", b"", len(expected)),
                                       ("wrong-tag", b"invalid!" + image, len(expected)),
                                       ("long", request + b"x", len(expected)),
                                       ("short-output", request, len(expected) - 1)):
            supplied = [value, b"\xa5" * capacity, b"private-snapshot-constructor"]
            observed = emitter.call("f0", supplied, timeout=60).require_returned()
            contract.require(observed.value == 0xfffffffe and observed.arguments == supplied,
                             "Snapshot constructor refusal differs: " + label)
            calls.append({"case": label, "status": observed.value})
        save(constructor / "receipt.json", emitter.receipt)
        shutil.copy2(emitter.library, constructor / "emitter.so")
    (out / "owner.o").write_bytes(owner)

    compiler = Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    contract.require(identity(compiler)["sha256"] == contract.COMPILER_SHA256, "Compiler pin changed")
    digest_dir = out / "digest"
    digest_dir.mkdir()
    receipt, core = build_native(DIGEST, digest_dir / "owner.o", backend="selfhost", kind="object",
                                 byte_exports=("f0",), compiler=str(compiler),
                                 compiler_sha256=contract.COMPILER_SHA256)
    save(digest_dir / "receipt.json", receipt)
    save(digest_dir / "core.json", core)
    digest_raw = (digest_dir / "owner.o").read_bytes()
    contract.require(contract.digest(digest_raw) == contract.DIGEST_OBJECT_SHA256,
                     "Genuine HIA digest object changed")
    renamed = out / "wjt_digest.o"
    argv = ["/usr/bin/objcopy", "--redefine-sym", "f0=wjt_digest", str(digest_dir / "owner.o"), str(renamed)]
    completed = subprocess.run(argv, capture_output=True, timeout=30)
    contract.require(completed.returncode == 0 and not completed.stdout and not completed.stderr,
                     "Digest symbol rename failed")
    verify_renamed_object(digest_raw, renamed.read_bytes(), "f0", "wjt_digest")

    objects = [out / "owner.o"]
    components = {"wjt_digest": digest_raw}
    for name in ("wjt_plan", "wjt_ack", "wjt_ingress"):
        components[name] = (out / "typed" / name / "owner.o").read_bytes()
        objects.append(out / "typed" / (name + ".o"))
    objects.append(renamed)
    capture_dir = out / "capture"
    capture_dir.mkdir()
    capture_receipt, capture_core = build_native(
        CAPTURE, capture_dir / "owner.o", backend="selfhost", kind="object",
        byte_exports=("f0",), compiler=str(compiler), compiler_sha256=contract.COMPILER_SHA256)
    save(capture_dir / "receipt.json", capture_receipt)
    save(capture_dir / "core.json", capture_core)
    capture_raw = (capture_dir / "owner.o").read_bytes()
    contract.require(contract.digest(capture_raw) == contract.CAPTURE_OBJECT_SHA256,
                     "Genuine HIA diagnostic capture object changed")
    from hepta.hia_agent_assembly import render_assembly
    selected = dict(capture_core)
    selected["module"] = "selfhost_elf"
    wire = render_assembly(selected).encode()
    (capture_dir / "source.wire").write_bytes(wire)
    reproduced, invocation = decoder_build.held_producer(capture_dir / "producer", wire, compiler)
    contract.require(reproduced == capture_raw, "Held compiler diagnostic capture output differs")
    capture_renamed = out / "wjt_capture.o"
    capture_argv = ["/usr/bin/objcopy", "--redefine-sym", "f0=wjt_capture",
                    str(capture_dir / "owner.o"), str(capture_renamed)]
    completed = subprocess.run(capture_argv, capture_output=True, timeout=30)
    contract.require(completed.returncode == 0 and not completed.stdout and not completed.stderr,
                     "Diagnostic capture symbol rename failed")
    verify_renamed_object(capture_raw, capture_renamed.read_bytes(), "f0", "wjt_capture")
    objects.append(capture_renamed)
    components["wjt_capture"] = capture_raw
    link_objects = {str(path): identity(path) for path in objects}
    target = out / "owner.so"
    link = ["/usr/bin/ld", "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
            "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both", "-Bsymbolic-functions",
            "--version-script=" + str(HERE / "owned.map"), "-T",
            str(HERE.parent / "worker_journal_typed_read/owner_sections.ld"), "-t",
            *map(str, objects), "-lc", "-o", str(target)]
    completed = subprocess.run(link, capture_output=True, timeout=30,
                               env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
    (out / "link.stdout.raw").write_bytes(completed.stdout)
    (out / "link.stderr.raw").write_bytes(completed.stderr)
    contract.require(completed.returncode == 0 and not completed.stderr,
                     "Native snapshot link failed: " + completed.stderr.decode(errors="replace"))
    trace = completed.stdout.decode().splitlines()
    contract.require(trace[:len(objects)] == list(map(str, objects)), "Snapshot object link inputs differ")
    platform_inputs = {}
    for name in trace[len(objects):]:
        path = Path(name)
        contract.require(path.is_absolute() and path.is_file(), "Unaccounted snapshot platform input")
        platform_inputs[name] = identity(path)
    linked = typed_build.inspect_linked(target.read_bytes(), image, "shared", components)
    exports = subprocess.check_output(["/usr/bin/nm", "-D", "--defined-only", str(target)], timeout=15)
    (out / "exports.txt").write_bytes(exports)
    contract.require([line.split()[-1] for line in exports.decode().splitlines()] == list(contract.PUBLIC),
                     "Snapshot public exports differ")
    target.chmod(0o500)
    after = sources()
    save(out / "source-after.json", after)
    contract.require(after == before, "Snapshot sources changed during build")
    for name, value in link_objects.items():
        contract.require(identity(name) == value, "Snapshot link object changed during build")
    for name, path in typed_build.TOOLS.items():
        contract.require(identity(path) == build_tools[name], "Snapshot build tool changed")
    for name, value in platform_inputs.items():
        contract.require(identity(name) == value, "Snapshot platform input changed during build")
    proof = {"schema": "trnm.worker-journal-ingress-snapshot-build.v2", "status": "PASS",
             "source_inputs": before, "source_after": after, "typed_read_build": typed_proof,
             "build_tools": build_tools, "link_objects": link_objects,
             "constructor_calls": calls, "owner_object": identity(out / "owner.o"),
             "digest_object": identity(digest_dir / "owner.o"), "digest_receipt": receipt,
             "capture_object": identity(capture_dir / "owner.o"), "capture_receipt": capture_receipt,
             "capture_held_producer": invocation,
             "capture_rename": {"argv": capture_argv, "all_other_object_bytes_and_semantics_preserved": True},
             "rename": {"argv": argv, "all_other_object_bytes_and_semantics_preserved": True},
             "link": {"argv": link, "exit_code": completed.returncode, "traced_inputs": trace},
             "platform_inputs": platform_inputs, "elf": linked, "artifact": identity(target),
             "same_raw_owner_held_through_decode_and_hash": True,
             "same_failed_decoder_scratch_copied_before_cleanup": True,
             "raw_utf8_failure_bytes_retained": False,
             "genuine_hia_digest_and_record_business_code": True,
             "reviewed_isa_ownership_and_abi_boundary": True,
             "runtime_host_business_proxy": False, "whole_worker_native": False,
             "production_activation": False, "retirement_accepted": False}
    save(out / "build.json", proof)
    return target, proof


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    library, proof = build(args.output)
    print(json.dumps({"status": proof["status"], "library": str(library), "artifact": proof["artifact"]}))
