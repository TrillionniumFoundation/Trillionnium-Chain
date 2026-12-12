"""Build complete typed manual submission in the one shared private owner."""
from pathlib import Path
import argparse
import json
import os
import shutil
import subprocess
from hia.platform.build import new_output
from hia.platform.qualification_preflight import COMMAND, require_audit
from hia.platform.worker_private_automatic_submission import build as automatic_build
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain
from . import contract
from .authoring.generate_emitter import REQUEST, generate, reference
from .authoring.generate_values import prepare, record

HERE = Path(__file__).resolve().parent
ROOT = HIA_ROOT.parent
TOOLS = {name: Path("/usr/bin", name).resolve(strict=True) for name in ("as", "ld", "objcopy", "nm", "readelf")}
KERNELS = {
    "prepare": ("platform/worker_private_manual_submission/prepare.hepta", "wms_prepare_hia"),
    "record": ("platform/worker_private_manual_submission/record.hepta", "wms_record_hia"),
    "template": ("src/worker_agent/workflow_templates.hepta", "wms_template_hia"),
    "encode": ("src/worker_agent/journal_log_record_encode.hepta", "wms_encode_hia"),
}


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": contract.digest(raw)}


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def sources():
    names = set(automatic_build.sources())
    names.update(path.relative_to(ROOT).as_posix() for path in HERE.rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts)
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
    test = "hia/tests/test_worker_private_manual_submission.py"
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
    tools = {name: identity(path) for name, path in TOOLS.items()}
    compiler = Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    contract.require(identity(compiler)["sha256"] == contract.COMPILER_SHA256, "Pinned native compiler required")
    preflight = out / "preflight"; preflight.mkdir()
    gate = subprocess.run(COMMAND, cwd=ROOT, capture_output=True, timeout=30)
    (preflight / "stdout.raw").write_bytes(gate.stdout); (preflight / "stderr.raw").write_bytes(gate.stderr)
    save(preflight / "receipt.json", {"argv": COMMAND, "cwd": str(ROOT), "exit_code": gate.returncode,
         "timed_out": False, "timeout_seconds": 30, "stdout": identity(preflight / "stdout.raw"),
         "stderr": identity(preflight / "stderr.raw")})
    require_audit(preflight)
    _, dependency = automatic_build.build(out / "automatic")
    contract.require((HERE / "prepare.hepta").read_text() == prepare()
                     and (HERE / "record.hepta").read_text() == record(), "Typed manual genuine HIA authoring differs")
    expected = reference(out / "platform-reference")
    contract.require((HERE / "emitter.hepta").read_bytes() == generate(),
                     "Typed manual platform constructor differs from reviewed assembly")
    observations = []
    with NativeModule(HERE / "emitter.hepta", backend="selfhost", byte_exports=("f0",)) as emitter:
        for label, request, capacity in (("exact", REQUEST, len(expected) + 17),
                                        ("short-output", REQUEST, len(expected) - 1),
                                        ("empty", b"", len(expected)),
                                        ("wrong-tag", b"wrongtag", len(expected)),
                                        ("extra-byte", REQUEST + b"x", len(expected))):
            inputs = [request, b"\xa7" * capacity, b"manual-platform-constructor"]
            got = emitter.call("f0", inputs, timeout=60).require_returned()
            contract.require(got.abi_status == 0, "Typed constructor did not return through the admitted ABI")
            if label == "exact":
                contract.require(got.value == len(expected) and got.arguments ==
                                 [request, expected + b"\xa7" * 17, inputs[2]],
                                 "Genuine constructor emitted a different typed platform object")
                (out / "adapter.o").write_bytes(got.arguments[1][:len(expected)])
            else:
                contract.require(got.value == 0xfffffffe and got.arguments == inputs,
                                 "Typed platform constructor refusal changed caller buffers")
            observations.append({"case": label, "value": got.value, "abi_status": got.abi_status})
        save(out / "constructor-build.json", emitter.receipt)
        shutil.copy2(emitter.library, out / "constructor.so")
    objects = [Path(path) for path in dependency["link"]["objects"]]
    objects.append(out / "adapter.o")
    genuine = {"wpm_policy_hia": out / "automatic/manual/policy.o",
               "wnow_millis_hia": out / "automatic/clock/conversion.o"}
    genuine.update({entry: out / "automatic" / (name + ".o")
                    for name, (_, entry) in automatic_build.KERNELS.items()})
    kernels, renamings = {}, {}
    for name, (source, entry) in KERNELS.items():
        object_path = out / (name + ".o")
        receipt, core = build_native(HIA_ROOT / source, object_path, backend="selfhost", kind="object",
            byte_exports=("f0",), compiler=str(compiler), compiler_sha256=contract.COMPILER_SHA256)
        save(out / (name + "-build.json"), receipt); save(out / (name + "-core.json"), core)
        renamed = out / (name + "-private.o")
        command = [str(TOOLS["objcopy"]), "--redefine-sym", "f0=" + entry, str(object_path), str(renamed)]
        changed = subprocess.run(command, capture_output=True, timeout=30)
        (out / (name + "-rename.stdout.raw")).write_bytes(changed.stdout)
        (out / (name + "-rename.stderr.raw")).write_bytes(changed.stderr)
        contract.require(changed.returncode == 0 and not changed.stdout and not changed.stderr,
                         "Genuine typed HIA symbol rename failed: " + name)
        renamings[name] = contract.verify_renamed_hia_object(object_path.read_bytes(), renamed.read_bytes(), "f0", entry)
        objects.append(renamed); genuine[entry] = object_path; kernels[name] = receipt
    for name, path in (("owned.map", HERE / "owned.map"), ("owner_sections.ld", out / "automatic/owner_sections.ld")):
        shutil.copy2(path, out / name)
    original_objects = {str(path): identity(path) for path in objects}
    library = out / "owner.so"
    argv = [str(TOOLS["ld"]), "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
            "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both", "-Bsymbolic-functions",
            "--version-script=" + str(out / "owned.map"), "-T", str(out / "owner_sections.ld"), "-t",
            *map(str, objects), "-lc", "-o", str(library)]
    linked = subprocess.run(argv, capture_output=True, timeout=30, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
    (out / "link.stdout.raw").write_bytes(linked.stdout); (out / "link.stderr.raw").write_bytes(linked.stderr)
    contract.require(linked.returncode == 0 and not linked.stderr,
                     "Typed combined owner link failed: " + linked.stderr.decode(errors="replace"))
    trace = linked.stdout.decode().splitlines()
    contract.require(trace[:len(objects)] == list(map(str, objects)), "Typed linked object roster differs")
    platform = {name: identity(name) for name in trace[len(objects):]}
    file_image = (out / "automatic/manual/file/owner.elf").read_bytes()
    inspection = contract.inspect_product(library, genuine, file_image)
    contract.require({str(path): identity(path) for path in objects} == original_objects,
                     "A native object changed during typed-owner linking")
    contract.require(all(identity(path) == tools[name] for name, path in TOOLS.items())
                     and all(identity(name) == value for name, value in platform.items())
                     and identity(compiler)["sha256"] == contract.COMPILER_SHA256,
                     "A native compiler, link tool or platform input changed")
    after = sources(); save(out / "source-after.json", after)
    contract.require(before == after, "Typed owner source changed during native construction")
    proof = {"schema": "trnm.worker-private-manual-submission-build.v1", "status": "PASS",
             "source_inputs": before, "source_after": after, "tools": tools,
             "automatic_dependency": dependency, "constructor_calls": observations,
             "kernels": kernels, "renamings": renamings, "inspection": inspection,
             "artifact": identity(library), "link": {"argv": argv, "objects": original_objects, "platform": platform},
             "genuine_hia_business_decisions": True, "platform_isa_boundary": True,
             "one_shared_context_for_all_submission_APIs": True,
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
