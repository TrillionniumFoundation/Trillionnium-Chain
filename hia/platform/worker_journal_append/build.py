"""Build the actual HIA append constructor, policy and complete native owners."""
from pathlib import Path
import argparse
import json
import os
import shutil
import struct
import subprocess
import time
from hia.platform.build import new_output
from hia.platform.qualification_preflight import COMMAND, require_audit
from hia.platform.worker_journal_append import contract
from hia.platform.worker_journal_append.authoring.generate_emitter import reference, generate
from hia.platform.worker_journal_read.build import build as build_reader
from hia.platform.worker_journal_read import contract as reader_contract
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain

HERE = Path(__file__).resolve().parent
REPOSITORY = HIA_ROOT.parent
POLICY = HIA_ROOT / "src/worker_agent/journal_append_policy.hepta"
TOOLS = {name: Path("/usr/bin", name).resolve(strict=True)
         for name in ("as", "ld", "readelf", "nm")}

def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2)+"\n")

def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": contract.digest(raw)}

def sources():
    paths = {path.relative_to(REPOSITORY).as_posix() for path in HERE.rglob("*")
             if path.is_file() and "__pycache__" not in path.parts}
    paths.update("hia/"+name for name in reader_contract.BUILD_INPUTS)
    paths.update(reader_contract.ROOT_INPUTS)
    paths.update({
        "hia/components.json", "hia/src/worker_agent/journal_append_policy.hepta",
        "hia/platform/elf_object_storage.py", "hia/platform/elf_object_storage.md",
        "hia/tests/test_elf_object_storage.py",
        "hia/src/worker_agent/journal_value_validate.hepta",
        "hia/src/worker_agent/journal_value_validate.md",
        "hia/tests/test_worker_journal_value_validate.py",
        "hia/src/codec/json_number.hepta", "hia/src/codec/json_primitives.hepta",
        "hia/src/math/binary64.hepta", "hia/src/crypto/sha256_stream.hepta",
        "hia/platform/worker_journal_lock/adapter_linux_x64.S",
        "hia/platform/worker_journal_lock/contract.py",
        "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs",
        "trillionnium/crates/trnm-worker-agent/Cargo.toml", "trillionnium/Cargo.lock",
        "hia/platform/worker_journal_file/original.py",
        "hia/platform/worker_journal_next_task/original.py",
        "hia/tests/original_locked_graph.py", "hia/tools/ml_dsa_original.py",
        "hia/platform/worker_journal_next_task/dependency_profile.py",
        "hia/tools/current_rust_reference.py", "tests/fuzz/Cargo.lock",
        "rust-toolchain.toml",
    })
    if (REPOSITORY / "hia/tests/test_worker_journal_append.py").exists():
        paths.add("hia/tests/test_worker_journal_append.py")
    return {name: identity(REPOSITORY / name) for name in sorted(paths)}

def inspect_linked(raw, image, kind):
    rows = contract.sections(raw, require_object=False)
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    contract.require(header[1] == (3 if kind == "shared" else 2), "Wrong native product kind")
    segments = [struct.unpack_from("<IIQQQQQQ", raw, header[5]+index*header[9])
                for index in range(header[10])]
    contract.require(all((row[1] & 3) != 3 for row in segments if row[0] == 1),
                     "Native product has a writable executable segment")
    stacks = [row for row in segments if row[0] == 0x6474e551]
    contract.require(len(stacks) == 1 and stacks[0][1] == 6, "Native stack must be RW")
    rx, rw = rows[".wja_read_rx"], rows[".wja_read_rw"]
    contract.require(rw["address"] == rx["address"] + reader_contract.RX_BYTES,
                     "Reader/file shared state is no longer at its bound relative address")
    embedded = raw[rx["offset"]:rx["offset"]+rx["bytes"]] + raw[rw["offset"]:rw["offset"]+rw["bytes"]]
    contract.require(embedded == image, "Linking changed a qualified reader/file byte")
    return {"elf_type": header[1], "rwx": False, "stack": "RW",
            "reader_address": rx["address"], "state_address": rw["address"],
            "reader_sha256": contract.digest(embedded),
            "dynamic_platform_boundary": True,
            "instruction_semantics_verified_by_this_check": False}

def build(output):
    out = new_output(Path(output))
    pinned_toolchain()
    before = sources()
    save(out / "source-before.json", before)
    for name in before:
        target = out / "source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPOSITORY / name, target)
    tools = {name: identity(path) for name, path in TOOLS.items()}
    preflight = out / "preflight"
    preflight.mkdir()
    observed = subprocess.run(COMMAND, cwd=REPOSITORY, capture_output=True, timeout=30)
    (preflight / "stdout.raw").write_bytes(observed.stdout)
    (preflight / "stderr.raw").write_bytes(observed.stderr)
    save(preflight / "receipt.json", {
        "argv": COMMAND, "cwd": str(REPOSITORY), "exit_code": observed.returncode,
        "timed_out": False, "timeout_seconds": 30,
        "stdout": {"bytes": len(observed.stdout), "sha256": contract.digest(observed.stdout)},
        "stderr": {"bytes": len(observed.stderr), "sha256": contract.digest(observed.stderr)}})
    require_audit(preflight)
    reader_path, reader_proof = build_reader(out / "reader")
    image = reader_path.read_bytes()
    contract.reader(image)
    expected = reference(image, out / "reference")
    contract.require((HERE / "emitter.hepta").read_bytes() == generate(image),
                     "Source-owned append constructor differs from its current reviewed adapter")
    request = contract.REQUEST + image
    calls = []
    with NativeModule(HERE / "emitter.hepta", backend="selfhost", byte_exports=("f0",)) as emitter:
        arguments = [request, b"\xa5"*(len(expected)+17), b"private-constructor-canary"]
        observed = emitter.call("f0", arguments, timeout=60).require_returned()
        contract.require(observed.value == len(expected)
                         and observed.arguments == [request, expected+b"\xa5"*17, arguments[2]],
                         "Actual HIA constructor did not emit the exact append object")
        owner = observed.arguments[1][:len(expected)]
        constructor = out / "constructor"
        constructor.mkdir()
        for index, name in enumerate(("request", "output", "scratch")):
            (constructor / (name+".before.raw")).write_bytes(arguments[index])
            (constructor / (name+".after.raw")).write_bytes(observed.arguments[index])
        calls.append({"case": "exact", "value": observed.value, "abi_status": observed.abi_status})
        for name, supplied, capacity in (
            ("empty", b"", len(expected)),
            ("wrong", b"wrongtag"+image, len(expected)),
            ("long", request+b"x", len(expected)),
            ("short-output", request, len(expected)-1),
        ):
            arguments = [supplied, b"\xa5"*capacity, b"private-constructor-canary"]
            observed = emitter.call("f0", arguments, timeout=60).require_returned()
            contract.require(observed.value == 0xfffffffe and observed.arguments == arguments,
                             "Constructor refusal changed caller allocations: "+name)
            calls.append({"case": name, "value": observed.value, "abi_status": observed.abi_status})
        shutil.copy2(emitter.library, constructor / "emitter.so")
        save(constructor / "build.json", emitter.receipt)
        emitter_receipt = emitter.receipt
    (out / "owner.o").write_bytes(owner)
    compiler = os.environ["HIA_NATIVE_COMPILER"]
    contract.require(identity(compiler)["sha256"] == contract.COMPILER_SHA256, "Pinned compiler changed")
    policy_receipt, policy_document = build_native(POLICY, out / "policy.o", backend="selfhost",
        kind="object", byte_exports=("f0",), compiler=compiler, compiler_sha256=contract.COMPILER_SHA256)
    save(out / "policy-build.json", policy_receipt)
    save(out / "policy-core.json", policy_document)
    constructor_receipt, _ = build_native(HERE / "emitter.hepta", out / "constructor/emitter.o",
        backend="selfhost", kind="object", byte_exports=("f0",),
        compiler=compiler, compiler_sha256=contract.COMPILER_SHA256)
    contract.require(constructor_receipt["object_sha256"] == emitter_receipt["object_sha256"],
                     "Executed constructor and retained native object differ")
    save(out / "constructor/object-build.json", constructor_receipt)
    links, artifacts, platform_inputs = {}, {}, {}
    for kind, filename in (("shared", "owner.so"), ("normal", "owner.elf")):
        target = out / filename
        argv = [str(TOOLS["ld"]), "-m", "elf_x86_64", "-z", "defs", "-z", "noexecstack",
                "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both",
                "-Bsymbolic-functions", "--version-script="+str(HERE / "owned.map"),
                "-T", str(HERE / "owner_sections.ld"), "-t"]
        argv += ["-shared"] if kind == "shared" else ["-e", "_start", "--dynamic-linker=/lib64/ld-linux-x86-64.so.2"]
        argv += [str(out / "owner.o"), str(out / "policy.o"), "-lc", "-o", str(target)]
        completed = subprocess.run(argv, capture_output=True, timeout=30,
                                   env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
        (out / (kind+"-link.stdout.raw")).write_bytes(completed.stdout)
        (out / (kind+"-link.stderr.raw")).write_bytes(completed.stderr)
        links[kind] = {"argv": argv, "exit_code": completed.returncode, "timeout_seconds": 30}
        contract.require(completed.returncode == 0 and not completed.stderr,
                         "Native append link failed: "+completed.stderr.decode(errors="replace"))
        trace = completed.stdout.decode().splitlines()
        contract.require(trace[:2] == [str(out / "owner.o"), str(out / "policy.o")],
                         "Actual HIA append products are missing from the link trace")
        links[kind]["traced_inputs"] = trace
        for name in trace[2:]:
            path = Path(name)
            contract.require(path.is_absolute() and path.is_file(), "Unaccounted native platform link input")
            value = {"resolved": str(path.resolve(strict=True)), **identity(path)}
            if name in platform_inputs:
                contract.require(platform_inputs[name] == value, "Native platform input changed")
            platform_inputs[name] = value
        artifacts[kind] = {"filename": filename, **identity(target),
                          "elf": inspect_linked(target.read_bytes(), image, kind)}
        target.chmod(0o500)
        for label, options in (("headers", ["-lW"]), ("dynamic", ["-dW"]), ("relocations", ["-rW"])):
            check = subprocess.run([str(TOOLS["readelf"]), *options, str(target)],
                                   capture_output=True, check=True, timeout=15)
            (out / (kind+"-"+label+".txt")).write_bytes(check.stdout)
        symbols = subprocess.check_output([str(TOOLS["nm"]), "-D", "--defined-only", str(target)], timeout=15)
        (out / (kind+"-exports.txt")).write_bytes(symbols)
        contract.require([line.split()[-1] for line in symbols.decode().splitlines()]
                         == (["trnm_worker_journal_append_v1"] if kind == "shared" else []), "Native public exports changed")
    after = sources()
    contract.require(after == before, "Append source changed during construction")
    for name in before:
        target = out / "source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPOSITORY / name, target)
    (out / "build-tools").mkdir()
    for name, path in TOOLS.items():
        contract.require(identity(path) == tools[name], "Native build tool changed")
        shutil.copy2(path, out / "build-tools" / name)
    (out / "platform-inputs").mkdir()
    for index, (name, value) in enumerate(sorted(platform_inputs.items())):
        contract.require(identity(name) == {key:value[key] for key in ("bytes", "sha256")},
                         "Native platform input changed after linking")
        shutil.copy2(name, out / "platform-inputs" / str(index))
        value["retained"] = "platform-inputs/"+str(index)
    proof = {
        "schema": "trnm.worker-journal-append-build.v1", "status": "PASS",
        "source_inputs": before, "source_after": after, "build_tools": tools,
        "reader": reader_proof, "reader_sha256": contract.READER_SHA256,
        "constructor": emitter_receipt, "constructor_calls": calls,
        "owner_object": identity(out / "owner.o"), "policy": policy_receipt,
        "artifacts": artifacts, "links": links, "platform_inputs": platform_inputs,
        "runtime_host_business_proxy": False, "runtime_host_language": False,
        "genuine_hia_value_admission": True, "shared_file_image": True,
        "whole_worker_native": False, "production_activation": False,
        "semantic_qualification_by_this_build": False,
        "allocator_panic_unwind_equivalence": False,
    }
    save(out / "build.json", proof)
    return out / "owner.elf", proof

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    arguments = parser.parse_args()
    executable, proof = build(arguments.output)
    print(json.dumps({"status": proof["status"], "executable": str(executable),
                      "sha256": identity(executable)["sha256"]}))
