"""Build one shared native manual/automatic owner and real HIA value stages."""
from pathlib import Path
import argparse
import json
import os
import shutil
import subprocess
from hia.platform.build import new_output
from hia.platform.qualification_preflight import COMMAND, require_audit
from hia.platform.worker_private_manual_append import build as manual_build
from hia.platform.worker_clock import build as clock_build
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain
from . import contract
from .authoring.generate_emitter import REQUEST, generate, reference
from .authoring.generate_policy import generate as policy_source

HERE = Path(__file__).resolve().parent
ROOT = HIA_ROOT.parent
TOOLS = {name: Path("/usr/bin", name).resolve(strict=True) for name in ("as", "ld", "objcopy", "nm", "readelf")}
KERNELS = {
    "policy": ("platform/worker_private_automatic_submission/policy.hepta", "wpa_policy_hia"),
    "replay": ("src/worker_agent/automatic_submission_replay.hepta", "wpa_replay_hia"),
    "commitment": ("src/worker_agent/commitment_hash.hepta", "wpa_commitment_hia"),
    "record": ("src/worker_agent/automatic_submission_record.hepta", "wpa_record_hia"),
}


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": contract.digest(raw)}


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def sources():
    names = set(manual_build.sources()) | set(clock_build.sources())
    names.update(p.relative_to(ROOT).as_posix() for p in HERE.rglob("*")
                 if p.is_file() and "__pycache__" not in p.parts)
    names.update(contract.frozen_dependencies(ROOT))
    manifest = json.loads((HIA_ROOT / "components.json").read_bytes())
    visited = set()
    def collect(name):
        if name in visited:
            return
        visited.add(name)
        names.add("hia/" + name)
        for row in manifest["includes"].get(name, []):
            collect(row["source"])
    for name, _ in KERNELS.values():
        collect(name)
    names.update(("hia/tests/original_locked_graph.py", "hia/tests/test_worker_audit_active_scope.py",
                  "hia/tests/test_worker_commitment_hash.py", "hia/tests/worker_automatic_submission_replay_original.py",
                  "hia/tools/generate_worker_automatic_submission_replay.py",
                  "hia/tools/generate_worker_automatic_submission_record.py",
                  "hia/tools/generate_worker_commitment_hash.py",
                  "hia/platform/worker_proc_identity/authoring/generate_emitter.py",
                  "hia/tests/test_worker_automatic_submission_replay.py",
                  "hia/tests/test_worker_workflow_templates.py",
                  "trillionnium/crates/trnm-worker-agent/src/main.rs",
                  "trillionnium/crates/trnm-worker-agent/src/workflow_ops.rs"))
    test = "hia/tests/test_worker_private_automatic_submission.py"
    if (ROOT / test).exists():
        names.add(test)
    return {name: identity(ROOT / name) for name in sorted(names)}


def build(output):
    out = new_output(Path(output))
    pinned_toolchain()
    before = sources()
    save(out / "source-before.json", before)
    for name in before:
        target = out / "source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)
    build_tools = {name: identity(path) for name, path in TOOLS.items()}
    compiler = Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    contract.require(identity(compiler)["sha256"] == contract.COMPILER_SHA256,
                     "Exact pinned native compiler required")
    preflight = out / "preflight"
    preflight.mkdir()
    gate = subprocess.run(COMMAND, cwd=ROOT, capture_output=True, timeout=30)
    (preflight / "stdout.raw").write_bytes(gate.stdout)
    (preflight / "stderr.raw").write_bytes(gate.stderr)
    save(preflight / "receipt.json", {"argv": COMMAND, "cwd": str(ROOT), "exit_code": gate.returncode,
         "timed_out": False, "timeout_seconds": 30, "stdout": identity(preflight / "stdout.raw"),
         "stderr": identity(preflight / "stderr.raw")})
    require_audit(preflight)
    # Each dependency is freshly built through its complete ordinary builder.
    # The final link uses their actual HIA-emitted objects, not a second image.
    _, manual = manual_build.build(out / "manual")
    _, clock = clock_build.build(out / "clock")
    file_image = (out / "manual/file/owner.elf").read_bytes()
    expected = reference(out / "platform-reference")
    contract.require((HERE / "emitter.hepta").read_bytes() == generate(),
                     "Automatic owner ISA constructor differs from reviewed assembly")
    contract.require((HERE / "policy.hepta").read_text() == policy_source(),
                     "Genuine automatic owner HIA policy differs from authoring")
    constructors = []
    with NativeModule(HERE / "emitter.hepta", backend="selfhost", byte_exports=("f0",)) as emitter:
        for label, request, capacity in (("exact", REQUEST, len(expected) + 17),
                                         ("empty", b"", len(expected)),
                                         ("wrong", b"wrongtag", len(expected)),
                                         ("long", REQUEST + b"x", len(expected)),
                                         ("short-output", REQUEST, len(expected) - 1)):
            arguments = [request, b"\xa7" * capacity, b"automatic-platform-constructor-preserved"]
            got = emitter.call("f0", arguments, timeout=60).require_returned()
            if label == "exact":
                contract.require(got.value == len(expected) and got.arguments ==
                                 [request, expected + b"\xa7" * 17, arguments[2]],
                                 "Actual HIA constructor emitted a different platform object")
                (out / "adapter.o").write_bytes(got.arguments[1][:len(expected)])
            else:
                contract.require(got.value == 0xfffffffe and got.arguments == arguments,
                                 "Automatic ISA constructor refusal changed caller allocations")
            constructors.append({"case": label, "status": got.value, "abi_status": got.abi_status})
        save(out / "constructor-build.json", emitter.receipt)
        shutil.copy2(emitter.library, out / "constructor.so")
    objects = [out / "adapter.o", out / "manual/adapter.o", out / "manual/policy-private.o",
               out / "clock/adapter.o", out / "clock/conversion-renamed.o"]
    genuine = {"wpm_policy_hia": out / "manual/policy.o", "wnow_millis_hia": out / "clock/conversion.o"}
    kernels, renamings = {}, {}
    for name, (source, entry) in KERNELS.items():
        object_path = out / (name + ".o")
        receipt, core = build_native(HIA_ROOT / source, object_path, backend="selfhost", kind="object",
            byte_exports=("f0",), compiler=str(compiler), compiler_sha256=contract.COMPILER_SHA256)
        save(out / (name + "-build.json"), receipt)
        save(out / (name + "-core.json"), core)
        renamed = out / (name + "-private.o")
        command = [str(TOOLS["objcopy"]), "--redefine-sym", "f0=" + entry, str(object_path), str(renamed)]
        result = subprocess.run(command, capture_output=True, timeout=30)
        (out / (name + "-rename.stdout.raw")).write_bytes(result.stdout)
        (out / (name + "-rename.stderr.raw")).write_bytes(result.stderr)
        contract.require(result.returncode == 0 and not result.stdout and not result.stderr,
                         "Actual genuine HIA symbol rename failed: " + name)
        renamings[name] = contract.verify_renamed_hia_object(object_path.read_bytes(), renamed.read_bytes(), "f0", entry)
        objects.append(renamed)
        genuine[entry] = object_path
        kernels[name] = receipt
    for name, path in (("owned.map", HERE / "owned.map"),
                       ("owner_sections.ld", manual_build.HERE / "owner_sections.ld")):
        shutil.copy2(path, out / name)
    before_link = {str(path): identity(path) for path in objects}
    target = out / "owner.so"
    argv = [str(TOOLS["ld"]), "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
            "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both", "-Bsymbolic-functions",
            "--version-script=" + str(out / "owned.map"), "-T", str(out / "owner_sections.ld"), "-t",
            *map(str, objects), "-lc", "-o", str(target)]
    result = subprocess.run(argv, capture_output=True, timeout=30, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
    (out / "link.stdout.raw").write_bytes(result.stdout)
    (out / "link.stderr.raw").write_bytes(result.stderr)
    contract.require(result.returncode == 0 and not result.stderr,
                     "Complete native private automatic owner failed to link: " + result.stderr.decode(errors="replace"))
    trace = result.stdout.decode().splitlines()
    contract.require(trace[:len(objects)] == list(map(str, objects)), "Combined native object roster changed")
    platform = {name: identity(name) for name in trace[len(objects):]}
    inspection = contract.inspect_product(target, genuine, file_image)
    contract.require({str(path): identity(path) for path in objects} == before_link,
                     "Actual native object changed during combined link")
    contract.require(all(identity(path) == build_tools[name] for name, path in TOOLS.items()),
                     "Automatic native build tool changed")
    contract.require(all(identity(path) == value for path, value in platform.items()),
                     "Automatic native platform link input changed")
    contract.require(identity(compiler)["sha256"] == contract.COMPILER_SHA256,
                     "Pinned native compiler changed during construction")
    after = sources()
    save(out / "source-after.json", after)
    contract.require(before == after, "Automatic owner source interval changed")
    proof = {"schema": "trnm.worker-private-automatic-build.v1", "status": "PASS",
             "source_inputs": before, "source_after": after, "tools": build_tools,
             "manual": manual, "clock": clock, "kernels": kernels, "renamings": renamings,
             "constructor_calls": constructors, "artifact": identity(target), "inspection": inspection,
             "link": {"argv": argv, "objects": before_link, "platform": platform},
             "one_shared_manual_automatic_owner": True, "genuine_hia_business_decisions": True,
             "platform_isa_boundary": True, "emitted_object_literals_are_business_hia": False,
             "runtime_host_business_proxy": False, "semantic_qualification_by_this_build": False,
             "allocator_panic_unwind_equivalence": False, "whole_worker_native": False,
             "production_activation": False}
    save(out / "build.json", proof)
    return target, proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    arguments = parser.parse_args()
    path, proof = build(arguments.output)
    print(json.dumps({"artifact": str(path), "status": proof["status"], **identity(path)}))
