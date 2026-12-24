"""Build a complete automatic v2 owner with owned same-invocation diagnostics."""
from pathlib import Path
import argparse
import json
import os
import shutil
import struct
import subprocess

from hia.platform.build import new_output
from hia.platform.worker_clock.elf_profile import inspect_owned_shared_elf
from hia.platform.worker_journal_write.contract import elf
from hia.platform.worker_private_automatic_submission import build as automatic_build
from hia.platform.worker_private_automatic_submission import contract
from hia.platform.worker_private_manual_submission import build as manual_build
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, pinned_toolchain
from . import build_replay
from .generate_owner import REQUEST, adapter, generate, reference

HERE = Path(__file__).resolve().parent
ROOT = HIA_ROOT.parent
TOOLS = {name: Path("/usr/bin", name).resolve(strict=True)
         for name in ("as", "ld", "objcopy", "nm", "readelf")}
PUBLIC = (
    "trnm_worker_private_automatic_diagnostic_release_v2",
    "trnm_worker_private_automatic_submission_v1",
    "trnm_worker_private_automatic_submission_v2",
    "trnm_worker_private_manual_append_v1",
    "trnm_worker_private_manual_submission_v1",
    "trnm_worker_private_owner_context_v1",
)


def identity(path):
    data = Path(path).read_bytes()
    return {"bytes": len(data), "sha256": contract.digest(data)}


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def sources():
    names = set(manual_build.sources()) | set(build_replay.sources())
    test = "hia/tests/test_worker_private_automatic_owner_v2.py"
    if (ROOT / test).exists():
        names.add(test)
    return {name: identity(ROOT / name) for name in sorted(names)}


def inspect_product(library, genuine, file_image):
    raw = Path(library).read_bytes()
    profile = inspect_owned_shared_elf(raw, PUBLIC)
    contract.require(tuple(profile["unresolved_imports"]) == contract.IMPORTS,
                     "v2 owner introduced an unreviewed platform import")
    header, sections, symbols, _ = elf(raw)
    segments = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + index * header[9])
                for index in range(header[10])]
    contract.require(len([row for row in segments if row[0] == 0x6474e552]) == 1,
                     "v2 owner requires one GNU RELRO")
    contract.require(not any(row[0] == 1 and row[1] & 3 == 3 for row in segments),
                     "v2 owner contains writable executable memory")
    rx, rw = sections[".wpm_file_rx"], sections[".wpm_file_rw"]
    contract.require((rx["bytes"], rw["bytes"], rx["flags"], rw["flags"]) == (8192, 4096, 6, 3)
                     and rw["address"] == rx["address"] + 8192
                     and rx["data"] + rw["data"] == file_image,
                     "v2 owner changed the immutable File image or metadata cache")
    table = symbols(".symtab")
    shared = {}
    for name in ("wpm_context", "wpm_context_acquire", "wpm_context_release", "wpm_statx_state"):
        rows = [row for row in table if row["name"] == name and row["section"]]
        contract.require(len(rows) == 1, "Expected one shared owner symbol: " + name)
        shared[name] = rows[0]["value"]
    contract.require(shared["wpm_statx_state"] == rw["address"], "v2 metadata cache differs")
    return {"profile": profile, "shared_symbols": shared, "immutable_file_sha256": contract.digest(file_image),
            "genuine_hia_text": contract.verify_hia_text(library, genuine),
            "exactly_one_context_for_all_submission_APIs": True, "rwx": False,
            "emitted_object_literals_are_business_hia": False}


def build(output):
    out = new_output(Path(output))
    pinned_toolchain()
    before = sources()
    save(out / "source-before.json", before)
    for name in before:
        target = out / "source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    tools = {name: identity(path) for name, path in TOOLS.items()}
    compiler = Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    contract.require(identity(compiler)["sha256"] == contract.COMPILER_SHA256,
                     "Pinned native compiler required")
    _, dependency = manual_build.build(out / "v1")
    _, diagnostic = build_replay.build(out / "diagnostic")
    contract.require((HERE / "adapter_linux_x64.S").read_bytes() == adapter(),
                     "v2 platform adapter differs from pinned derivation")
    expected = reference(out / "platform-reference")
    contract.require((HERE / "owner_emitter.hepta").read_bytes() == generate(),
                     "v2 platform constructor differs from reviewed assembly")
    observations = []
    with NativeModule(HERE / "owner_emitter.hepta", backend="selfhost", byte_exports=("f0",)) as emitter:
        for label, request, capacity in (("exact", REQUEST, len(expected) + 17),
                                        ("short-output", REQUEST, len(expected) - 1),
                                        ("empty", b"", len(expected)),
                                        ("wrong-tag", b"wrongtag", len(expected)),
                                        ("extra-byte", REQUEST + b"x", len(expected))):
            inputs = [request, b"\xa7" * capacity, b"automatic-v2-platform-constructor"]
            got = emitter.call("f0", inputs, timeout=60).require_returned()
            contract.require(got.abi_status == 0, "v2 constructor did not return through admitted ABI")
            if label == "exact":
                contract.require(got.value == len(expected) and got.arguments ==
                                 [request, expected + b"\xa7" * 17, inputs[2]],
                                 "Genuine v2 constructor emitted a different platform object")
                (out / "adapter.o").write_bytes(got.arguments[1][:len(expected)])
            else:
                contract.require(got.value == 0xfffffffe and got.arguments == inputs,
                                 "v2 constructor refusal changed caller buffers")
            observations.append({"case": label, "value": got.value, "abi_status": got.abi_status})
        save(out / "constructor-build.json", emitter.receipt)
        shutil.copyfile(emitter.library, out / "constructor.so")
    original = out / "diagnostic/replay-original.o"
    renamed = out / "replay-private.o"
    argv = [str(TOOLS["objcopy"]), "--redefine-sym", "f0=wpav2_replay_hia",
            str(original), str(renamed)]
    changed = subprocess.run(argv, capture_output=True, timeout=30)
    (out / "rename.stdout.raw").write_bytes(changed.stdout)
    (out / "rename.stderr.raw").write_bytes(changed.stderr)
    contract.require(changed.returncode == 0 and not changed.stdout and not changed.stderr,
                     "v2 genuine HIA symbol rename failed")
    rename = contract.verify_renamed_hia_object(original.read_bytes(), renamed.read_bytes(),
                                               "f0", "wpav2_replay_hia")
    objects = [Path(path) for path in dependency["link"]["objects"]]
    objects.extend((out / "adapter.o", renamed))
    genuine = {"wpm_policy_hia": out / "v1/automatic/manual/policy.o",
               "wnow_millis_hia": out / "v1/automatic/clock/conversion.o",
               "wpav2_replay_hia": original}
    genuine.update({entry: out / "v1/automatic" / (name + ".o")
                    for name, (_, entry) in automatic_build.KERNELS.items()})
    genuine.update({entry: out / "v1" / (name + ".o")
                    for name, (_, entry) in manual_build.KERNELS.items()})
    (out / "owned.map").write_text("{\n global:\n  " + ";\n  ".join(PUBLIC) + ";\n local: *;\n};\n")
    shutil.copyfile(out / "v1/owner_sections.ld", out / "owner_sections.ld")
    object_before = {str(path): identity(path) for path in objects}
    library = out / "owner.so"
    argv = [str(TOOLS["ld"]), "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
            "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both", "-Bsymbolic-functions",
            "--version-script=" + str(out / "owned.map"), "-T", str(out / "owner_sections.ld"), "-t",
            *map(str, objects), "-lc", "-o", str(library)]
    linked = subprocess.run(argv, capture_output=True, timeout=30,
                            env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
    (out / "link.stdout.raw").write_bytes(linked.stdout)
    (out / "link.stderr.raw").write_bytes(linked.stderr)
    contract.require(linked.returncode == 0 and not linked.stderr,
                     "v2 combined owner link failed: " + linked.stderr.decode(errors="replace"))
    trace = linked.stdout.decode().splitlines()
    contract.require(trace[:len(objects)] == list(map(str, objects)), "v2 linked object roster differs")
    platform = {name: identity(name) for name in trace[len(objects):]}
    inspection = inspect_product(library, genuine,
                                 (out / "v1/automatic/manual/file/owner.elf").read_bytes())
    contract.require({str(path): identity(path) for path in objects} == object_before,
                     "A native object changed during v2 owner linking")
    contract.require(all(identity(path) == tools[name] for name, path in TOOLS.items())
                     and all(identity(name) == value for name, value in platform.items())
                     and identity(compiler)["sha256"] == contract.COMPILER_SHA256,
                     "A compiler, link tool or platform input changed")
    after = sources()
    save(out / "source-after.json", after)
    contract.require(before == after, "v2 owner source changed during native construction")
    proof = {"schema": "trnm.worker-private-automatic-owner-build.v2", "status": "PASS",
             "source_inputs": before, "source_after": after, "tools": tools,
             "v1_dependency": dependency, "diagnostic_dependency": diagnostic,
             "constructor_calls": observations, "rename": rename, "inspection": inspection,
             "artifact": identity(library),
             "link": {"argv": argv, "objects": object_before, "platform": platform},
             "genuine_hia_business_decisions": True, "platform_isa_boundary": True,
             "one_shared_context_for_all_submission_APIs": True,
             "first_decoder_failure_captured_in_same_invocation": True,
             "runtime_host_business_proxy": False, "emitted_object_literals_are_business_hia": False,
             "allocator_panic_unwind_equivalence": False, "whole_worker_native": False,
             "production_activation": False, "semantic_qualification_by_this_build": False}
    save(out / "build.json", proof)
    return library, proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    artifact, proof = build(args.output)
    print(json.dumps({"status": proof["status"], "artifact": str(artifact), **identity(artifact)}))
