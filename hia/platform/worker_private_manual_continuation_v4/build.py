"""Build complete unselected raw/typed continuations beside the automatic owner."""
from pathlib import Path
import argparse
import json
import shutil
import struct
import subprocess

from hia.platform.build import new_output
from hia.platform.worker_clock.elf_profile import inspect_owned_shared_elf
from hia.platform.worker_journal_write.contract import elf
from hia.platform.worker_private_automatic_submission import build as automatic_build
from hia.platform.worker_private_automatic_submission import contract
from hia.platform.worker_private_automatic_submission_v2 import build_owner
from hia.platform.worker_private_automatic_continuation_v3 import build as continuation_build
from hia.platform.worker_private_manual_submission import build as manual_build
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, pinned_toolchain
from .generate import REQUEST, generate, reference

HERE = Path(__file__).resolve().parent
ROOT = HIA_ROOT.parent
identity, save = build_owner.identity, build_owner.save
NEW_PUBLIC = (
    "trnm_worker_private_raw_prepare_v4",
    "trnm_worker_private_typed_prepare_v4",
    "trnm_worker_private_manual_acquire_v4",
    "trnm_worker_private_typed_resume_v4",
    "trnm_worker_private_manual_view_v4",
    "trnm_worker_private_manual_release_resources_v4",
    "trnm_worker_private_manual_destroy_v4",
)
PUBLIC = tuple(sorted((*continuation_build.PUBLIC, *NEW_PUBLIC)))
TOOLS = {name: Path("/usr/bin", name).resolve(strict=True) for name in ("as", "ld")}


def sources():
    names = set(continuation_build.sources())
    wrapper = "hia/tests/test_worker_private_manual_continuation_v4.py"
    if (ROOT / wrapper).exists():
        names.add(wrapper)
    names.update(p.relative_to(ROOT).as_posix() for p in HERE.rglob("*")
                 if p.is_file() and "__pycache__" not in p.parts)
    names.update(("hia/platform/worker_private_automatic_submission_v2/generate_owner.py",
                  "hia/platform/worker_private_manual_submission/original.py",
                  "hia/platform/worker_clock/qualification/clock_fixture.c",
                  "trillionnium/crates/trnm-worker-task-state-boundary/src/private_owner.rs"))
    return {name: identity(ROOT / name) for name in sorted(names)}


def genuine_objects(directory):
    directory = Path(directory)
    objects = {
        "wpm_policy_hia": directory / "v1/automatic/manual/policy.o",
        "wnow_millis_hia": directory / "v1/automatic/clock/conversion.o",
        "wpav2_replay_hia": directory / "diagnostic/replay-original.o",
    }
    objects.update({entry: directory / "v1/automatic" / (name + ".o")
                    for name, (_, entry) in automatic_build.KERNELS.items()})
    objects.update({entry: directory / "v1" / (name + ".o")
                    for name, (_, entry) in manual_build.KERNELS.items()})
    return objects


def inspect_product(library, directory):
    directory = Path(directory)
    raw = Path(library).read_bytes()
    profile = inspect_owned_shared_elf(raw, PUBLIC)
    contract.require(tuple(profile["unresolved_imports"]) == contract.IMPORTS,
                     "Manual continuation introduced a runtime import")
    header, sections, symbols, _ = elf(raw)
    segments = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + index * header[9])
                for index in range(header[10])]
    contract.require(len([row for row in segments if row[0] == 0x6474e552]) == 1
                     and not any(row[0] == 1 and row[1] & 3 == 3 for row in segments),
                     "Manual continuation requires RELRO and no RWX")
    rx, rw = sections[".wpm_file_rx"], sections[".wpm_file_rw"]
    file_image = (directory / "v1/automatic/manual/file/owner.elf").read_bytes()
    contract.require((rx["bytes"], rw["bytes"], rx["flags"], rw["flags"]) == (8192, 4096, 6, 3)
                     and rw["address"] == rx["address"] + 8192
                     and rx["data"] + rw["data"] == file_image,
                     "Manual continuation changed the qualified File image/cache")
    table = symbols(".symtab")
    shared = {}
    for name in ("wpm_context", "wpm_context_acquire", "wpm_context_release", "wpm_statx_state"):
        matches = [row for row in table if row["name"] == name and row["section"]]
        contract.require(len(matches) == 1, "Expected exactly one shared symbol: " + name)
        shared[name] = matches[0]["value"]
    contract.require(shared["wpm_statx_state"] == rw["address"], "File cache is not shared")
    return {"profile": profile, "shared_symbols": shared,
            "immutable_file_sha256": contract.digest(file_image),
            "genuine_hia_text": contract.verify_hia_text(library, genuine_objects(directory)),
            "exactly_one_native_context_for_all_exports": True,
            "new_resource_code_is_platform_isa": True,
            "new_resource_code_is_business_hia": False}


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
    _, dependency = continuation_build.build(out / "automatic")
    expected = reference(out / "platform-reference")
    contract.require((HERE / "emitter.hepta").read_bytes() == generate(),
                     "Manual continuation constructor differs from reviewed platform source")
    calls = []
    with NativeModule(HERE / "emitter.hepta", backend="selfhost", byte_exports=("f0",)) as emitter:
        for label, request, capacity in (
            ("exact", REQUEST, len(expected) + 17),
            ("short-output", REQUEST, len(expected) - 1),
            ("empty", b"", len(expected)),
            ("wrong-tag", b"wrongtag", len(expected)),
            ("extra-byte", REQUEST + b"x", len(expected)),
        ):
            supplied = [request, b"\xa7" * capacity, b"manual-continuation-constructor-v4"]
            got = emitter.call("f0", supplied, timeout=60).require_returned()
            contract.require(got.abi_status == 0, "Continuation constructor ABI did not return")
            if label == "exact":
                contract.require(got.value == len(expected)
                                 and got.arguments == [request, expected + b"\xa7" * 17, supplied[2]],
                                 "Continuation constructor changed the complete platform object")
                (out / "continuation.o").write_bytes(got.arguments[1][:len(expected)])
            else:
                contract.require(got.value == 0xfffffffe and got.arguments == supplied,
                                 "Continuation constructor refusal changed caller buffers")
            calls.append({"case": label, "value": got.value, "abi_status": got.abi_status})
        save(out / "constructor-build.json", emitter.receipt)
        shutil.copyfile(emitter.library, out / "constructor.so")
    objects = [Path(path) for path in dependency["link"]["objects"]] + [out / "continuation.o"]
    object_before = {str(path): identity(path) for path in objects}
    (out / "owned.map").write_text("{\n global:\n  " + ";\n  ".join(PUBLIC) + ";\n local: *;\n};\n")
    shutil.copyfile(out / "automatic/owner_sections.ld", out / "owner_sections.ld")
    library = out / "libtrnm_worker_private_manual_continuation_v4.so"
    argv = [str(TOOLS["ld"]), "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
            "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both", "-Bsymbolic-functions",
            "--version-script=" + str(out / "owned.map"), "-T", str(out / "owner_sections.ld"), "-t",
            *map(str, objects), "-lc", "-o", str(library)]
    linked = subprocess.run(argv, capture_output=True, timeout=30,
                            env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
    (out / "link.stdout.raw").write_bytes(linked.stdout)
    (out / "link.stderr.raw").write_bytes(linked.stderr)
    contract.require(linked.returncode == 0 and not linked.stderr,
                     "Manual continuation link failed: " + linked.stderr.decode(errors="replace"))
    trace = linked.stdout.decode().splitlines()
    contract.require(trace[:len(objects)] == list(map(str, objects)), "Continuation object roster differs")
    platform = {name: identity(name) for name in trace[len(objects):]}
    inspection = inspect_product(library, out / "automatic/custody/v2")
    contract.require({str(path): identity(path) for path in objects} == object_before
                     and all(identity(path) == tools[name] for name, path in TOOLS.items())
                     and all(identity(path) == value for path, value in platform.items()),
                     "Continuation build input changed during construction")
    after = sources()
    save(out / "source-after.json", after)
    contract.require(before == after, "Manual continuation source changed during construction")
    proof = {"schema": "trnm.worker-private-manual-continuation-build.v4", "status": "PASS",
             "source_inputs": before, "source_after": after, "tools": tools,
             "dependency": dependency, "constructor_calls": calls, "inspection": inspection,
             "artifact": identity(library), "platform_isa_boundary": True,
             "emitted_object_literals_are_business_hia": False,
             "link": {"argv": argv, "objects": object_before, "platform": platform},
             "native_resource_custody_implemented": True,
             "complete_raw_typed_continuations_implemented": True,
             "legacy_entries_use_rust_custodian": False,
             "allocator_panic_unwind_equivalence": False,
             "whole_worker_native": False, "production_activation": False,
             "semantic_qualification_by_this_build": False}
    save(out / "build.json", proof)
    return library, proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    artifact, proof = build(args.output)
    print(json.dumps({"status": proof["status"], "artifact": str(artifact), **identity(artifact)}))
