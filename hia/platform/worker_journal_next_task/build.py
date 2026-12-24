"""Build the complete HIA task-identity transaction and its unchanged HIA dependencies."""
from pathlib import Path
import argparse
import fcntl
import json
import os
import subprocess
import time
from hia.platform.build import new_output
from hia.platform.qualification_preflight import COMMAND, require_audit
from hia.platform.worker_journal_next_task.authoring.generate_emitter import reference, generate
from hia.platform.worker_journal_next_task import contract, state_parser
from hia.platform.worker_journal_write.build import build as build_writer
from hia.platform.worker_journal_write import contract as write_contract
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, pinned_toolchain, build_native

HERE = Path(__file__).resolve().parent
TOOLS = {name: Path("/usr/bin", name).resolve(strict=True)
         for name in ("as", "readelf", "objcopy", "objdump", "ld")}


def save_json(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2)+"\n")


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": contract.digest(raw)}


def held_producer(out, wire, compiler):
    raw = compiler.read_bytes()
    contract.require(contract.digest(raw) == contract.COMPILER_SHA256, "Exact native compiler required")
    (out / "native-compiler.elf").write_bytes(raw)
    (out / "compiler.stdin.raw").write_bytes(wire)
    fd = os.memfd_create("trnm-journal-next-task-compiler", os.MFD_ALLOW_SEALING)
    try:
        at = 0
        while at < len(raw):
            count = os.write(fd, raw[at:])
            contract.require(count > 0, "Short held native compiler capture")
            at += count
        os.fchmod(fd, 0o500)
        fcntl.fcntl(fd, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
        seals = fcntl.fcntl(fd, getattr(fcntl, "F_GET_SEALS", 1034))
        contract.require(seals == 15, "Native compiler capture is not sealed")
        argv = ["/proc/self/fd/"+str(fd)]
        started = time.monotonic()
        try:
            result = subprocess.run(argv, input=wire, capture_output=True, timeout=30,
                                    cwd=HIA_ROOT.parent, env={"PATH": ""}, pass_fds=(fd,))
            stdout, stderr, code, timed_out = result.stdout, result.stderr, result.returncode, False
        except subprocess.TimeoutExpired as error:
            stdout, stderr, code, timed_out = error.stdout or b"", error.stderr or b"", None, True
        (out / "compiler.stdout.raw").write_bytes(stdout)
        (out / "compiler.stderr.raw").write_bytes(stderr)
        receipt = {"argv": argv, "cwd": str(HIA_ROOT.parent), "environment": {"PATH": ""},
            "pass_fds": [fd], "seals": seals, "compiler_sha256": contract.digest(raw),
            "timeout_seconds": 30, "timed_out": timed_out, "exit_code": code,
            "seconds": time.monotonic()-started, "stdin_sha256": contract.digest(wire),
            "stdout_sha256": contract.digest(stdout), "stderr_sha256": contract.digest(stderr)}
        save_json(out / "compiler.receipt.json", receipt)
        contract.require(code == 0 and not timed_out and not stderr, "Held native compiler execution failed")
        return stdout, receipt
    finally:
        os.close(fd)


def build(output):
    out = new_output(Path(output))
    pinned_toolchain()
    captured = {name: contract.digest((HIA_ROOT / name).read_bytes()) for name in contract.BUILD_INPUTS}
    tools = {name: identity(path) for name, path in TOOLS.items()}
    repository = HIA_ROOT.parent
    root_names = set(contract.ROOT_INPUTS)
    root_names.update(path.relative_to(repository).as_posix()
                      for path in (repository / "trillionnium/crates").glob("*/Cargo.toml"))
    root_inputs = {name: contract.digest((repository / name).read_bytes()) for name in sorted(root_names)}
    preflight = out / "preflight"
    preflight.mkdir()
    result = subprocess.run(COMMAND, cwd=repository, capture_output=True, timeout=30)
    for name in ("stdout", "stderr"):
        (preflight / (name+".raw")).write_bytes(getattr(result, name))
    preflight_receipt = {"argv": COMMAND, "cwd": str(repository), "exit_code": result.returncode,
        "timed_out": False, "timeout_seconds": 30,
        "stdout": {"bytes": len(result.stdout), "sha256": contract.digest(result.stdout)},
        "stderr": {"bytes": len(result.stderr), "sha256": contract.digest(result.stderr)}}
    save_json(preflight / "receipt.json", preflight_receipt)
    require_audit(preflight)
    (out / "build-tools").mkdir()
    for name, path in TOOLS.items():
        (out / "build-tools" / name).write_bytes(path.read_bytes())
    selected = contract.profile()
    object_bytes = selected["object"]["bytes"]
    expected = reference(out / "reference-storage")
    object_shape = contract.inspect_object(expected)
    (out / "independent-reference.o").write_bytes(expected)
    contract.require((HERE / "emitter.hepta").read_bytes() == generate(),
                     "Source-owned complete next-task HIA emitter differs")
    compiler = Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    contract.require(contract.digest(compiler.read_bytes()) == contract.COMPILER_SHA256,
                     "Exact pinned native compiler required")
    calls = []
    def capture_call(name, arguments, observed):
        directory = out / "emitter-calls" / name
        directory.mkdir(parents=True)
        for index, label in enumerate(("request", "output", "scratch")):
            (directory / (label+".before.raw")).write_bytes(arguments[index])
            (directory / (label+".after.raw")).write_bytes(observed.arguments[index])
        value = {"name": name, "status": observed.status, "process_exit_code": observed.returncode,
                 "abi_status": observed.abi_status, "value": observed.value, "stderr": observed.stderr}
        save_json(directory / "receipt.json", value)
        calls.append(value)
    with NativeModule(HERE / "emitter.hepta", byte_exports=("f0",), backend="selfhost") as emitter:
        args = [contract.REQUEST, b"\xa5"*(object_bytes+17), b"retained-canary"]
        observed = emitter.call("f0", args).require_returned()
        contract.require((observed.abi_status, observed.value) == (0, object_bytes)
                         and observed.arguments == [contract.REQUEST, expected+b"\xa5"*17, b"retained-canary"],
                         "Actual HIA object differs from complete independent native implementation")
        raw = observed.arguments[1][:object_bytes]
        capture_call("exact", args, observed)
        failures = (
            ("empty", b"", object_bytes), ("short", contract.REQUEST[:-1], object_bytes),
            ("long", contract.REQUEST+b"x", object_bytes), ("wrong", b"wrongtag", object_bytes),
            ("empty-output", contract.REQUEST, 0), ("short-output", contract.REQUEST, object_bytes-1),
            ("invalid-before-capacity", b"wrongtag", 0),
        )
        for name, request, size in failures:
            args = [request, b"\xa5"*size, b"unchanged"]
            observed = emitter.call("f0", args).require_returned()
            contract.require((observed.abi_status, observed.value, observed.arguments) == (0, 0xfffffffe, args),
                             "Native next-task emitter refusal changed buffers: "+name)
            capture_call(name, args, observed)
        receipt, document = emitter.receipt, emitter.document
        (out / "emitter.so").write_bytes(emitter.library.read_bytes())
    contract.require(not receipt["claims"]["fallback_used"] and not receipt["claims"]["python_emitter_used"],
                     "Native next-task construction selected a fallback")
    from hepta.hia_agent_assembly import render_assembly
    selected = dict(document)
    selected["module"] = "selfhost_elf"
    wire = render_assembly(selected).encode()
    (out / "emitter.wire").write_bytes(wire)
    save_json(out / "emitter.core.json", document)
    object_receipt, object_document = build_native(HERE / "emitter.hepta", out / "emitter.o",
        byte_exports=("f0",), kind="object", backend="selfhost", compiler=str(compiler),
        compiler_sha256=contract.COMPILER_SHA256)
    contract.require(object_document == document and object_receipt["object_sha256"] == receipt["object_sha256"],
                     "Fresh native emitter object differs from executed producer")
    save_json(out / "emitter-object.receipt.json", object_receipt)
    produced, producer = held_producer(out, wire, compiler)
    contract.require(produced == (out / "emitter.o").read_bytes(), "Held compiler output differs")
    linker = TOOLS["ld"]
    argv = [str(linker), "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
            "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both",
            str(out / "emitter.o"), "-lc", "-o", str(out / "emitter-relinked.so")]
    result = subprocess.run(argv, capture_output=True, timeout=30, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
    (out / "emitter-link.stdout.raw").write_bytes(result.stdout)
    (out / "emitter-link.stderr.raw").write_bytes(result.stderr)
    emitter_link = {"argv": argv, "exit_code": result.returncode, "timed_out": False,
                    "timeout_seconds": 30, "linker_sha256": tools["ld"]["sha256"]}
    save_json(out / "emitter-link.receipt.json", emitter_link)
    contract.require(result.returncode == 0 and not result.stdout and not result.stderr
                     and (out / "emitter-relinked.so").read_bytes() == (out / "emitter.so").read_bytes(),
                     "Retained native emitter object did not reproduce the executed shared producer")
    (out / "owner.o").write_bytes(raw)
    contract.inspect_object(raw)
    # Every business object is produced through the real fixed HIA compiler.
    # Renaming is limited to symbols on private copies; all code/constants and
    # relocation bytes are checked before final multi-object composition.
    writer_path, writer_proof = build_writer(out / "writer")
    writer_before = (writer_path.parent / "owner.o").read_bytes()
    contract.require(contract.digest(writer_before) == write_contract.OBJECT_SHA256,
                     "Frozen HIA atomic writer object changed")
    advance_path = HIA_ROOT / "src/worker_agent/task_state_advance.hepta"
    contract.require(contract.digest(advance_path.read_bytes()) == contract.ADVANCE_SOURCE_SHA256,
                     "Existing HIA task-state advance source changed")
    advance_receipt, advance_document = build_native(advance_path, out / "advance.o",
        byte_exports=("f0",), kind="object", backend="selfhost", compiler=str(compiler),
        compiler_sha256=contract.COMPILER_SHA256)
    advance_before = (out / "advance.o").read_bytes()
    contract.require(contract.digest(advance_before) == contract.ADVANCE_OBJECT_SHA256
                     and not advance_receipt["claims"]["fallback_used"]
                     and not advance_receipt["claims"]["python_emitter_used"],
                     "Actual HIA task advance object/provenance changed")
    save_json(out / "advance.receipt.json", advance_receipt)
    save_json(out / "advance.core.json", advance_document)
    advance_wire_doc = dict(advance_document)
    advance_wire_doc["module"] = "selfhost_elf"
    advance_wire = render_assembly(advance_wire_doc).encode()
    (out / "advance.wire").write_bytes(advance_wire)
    advance_producer_dir = out / "advance-producer"
    advance_producer_dir.mkdir()
    advance_produced, advance_producer = held_producer(advance_producer_dir, advance_wire, compiler)
    contract.require(advance_produced == advance_before, "Held native compiler did not reproduce actual task advance")
    parser_path, parser_proof = state_parser.build(out / 'state-parser', held_producer)
    renames = {}
    for label, source, target, before_name, after_name in (
        ("writer", writer_path.parent / "owner.o", out / "writer-owned.o", "_start", "trnm_wjw_unused_start"),
        ("advance", out / "advance.o", out / "advance-owned.o", "f0", "trnm_worker_task_state_hia_v1"),
        ("state-parser", parser_path, out / "state-parser-owned.o", "f0", "trnm_worker_state_hia_v1"),
    ):
        argv = [str(TOOLS["objcopy"]), "--redefine-sym", before_name + "=" + after_name, str(source), str(target)]
        result = subprocess.run(argv, capture_output=True, timeout=30, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
        (out / (label+"-rename.stdout.raw")).write_bytes(result.stdout)
        (out / (label+"-rename.stderr.raw")).write_bytes(result.stderr)
        command = {"argv": argv, "exit_code": result.returncode, "timed_out": False,
                   "timeout_seconds": 30, "tool_sha256": tools["objcopy"]["sha256"]}
        save_json(out / (label+"-rename.receipt.json"), command)
        contract.require(result.returncode == 0 and not result.stdout and not result.stderr,
                         "Native composition symbol rename failed")
        renames[label] = {**command, **contract.verify_renamed_object(source.read_bytes(), target.read_bytes(),
                                                                   before_name, after_name)}
    contract.require(contract.digest((out / "advance-owned.o").read_bytes()) == contract.ADVANCE_RENAMED_SHA256,
                     "Canonical task advance object rename differs")
    contract.require(contract.digest((out / "state-parser-owned.o").read_bytes()) == state_parser.RENAMED_SHA256,
                     "Canonical genuine state parser object rename differs")
    composition_objects = [out / "owner.o", out / "writer-owned.o", out / "advance-owned.o",
                           out / "state-parser-owned.o"]
    final, platform_inputs, links = {}, {}, {}
    for kind, filename in (("shared", "owner.so"), ("normal", "owner.elf")):
        target = out / filename
        argv = [str(linker), "-m", "elf_x86_64", "-z", "defs", "-z", "noexecstack",
                "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both",
                "-Bsymbolic-functions", "--version-script="+str(HERE / "owned.map"),
                "-T", str(HERE / "owner_sections.ld"), "-t"]
        argv += ["-shared"] if kind == "shared" else ["-e", "_start", "--dynamic-linker="+contract.INTERPRETER]
        argv += [*(str(path) for path in composition_objects), "-lc", "-o", str(target)]
        result = subprocess.run(argv, capture_output=True, timeout=30, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
        (out / (kind+"-link.stdout.raw")).write_bytes(result.stdout)
        (out / (kind+"-link.stderr.raw")).write_bytes(result.stderr)
        link = {"argv": argv, "exit_code": result.returncode, "timed_out": False,
                "timeout_seconds": 30, "linker_sha256": tools["ld"]["sha256"]}
        save_json(out / (kind+"-link.receipt.json"), link)
        contract.require(result.returncode == 0 and not result.stderr, "Actual complete next-task native link failed")
        traced = result.stdout.decode("utf-8").splitlines()
        contract.require(traced[:len(composition_objects)] == [str(path) for path in composition_objects],
                         "Actual complete HIA object composition is absent from link trace")
        for name in traced[len(composition_objects):]:
            path = Path(name)
            contract.require(path.is_absolute() and path.is_file(), "Unaccounted native platform link input")
            value = {"resolved": str(path.resolve(strict=True)), **identity(path)}
            if name in platform_inputs:
                contract.require(platform_inputs[name] == value, "Native platform input changed during linking")
            platform_inputs[name] = value
        links[kind] = {**link, "traced_inputs": traced}
        linked = target.read_bytes()
        final[kind] = {"filename": filename, **identity(target), "elf": contract.inspect_linked(linked, kind)}
        target.chmod(0o500)
        for label, flags in (("headers", ["-lW"]), ("dynamic", ["-dW"]), ("relocations", ["-rW"])):
            observed = subprocess.run([str(TOOLS["readelf"]), *flags, str(target)],
                                      capture_output=True, timeout=30, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
            contract.require(observed.returncode == 0 and not observed.stderr, "Linked complete next-task ELF inspection failed")
            (out / (kind+"-"+label+".txt")).write_bytes(observed.stdout)
    (out / "platform-inputs").mkdir()
    for index, (name, value) in enumerate(sorted(platform_inputs.items())):
        contract.require(identity(name) == {k: value[k] for k in ("bytes", "sha256")},
                         "Platform link input changed after actual linking")
        (out / "platform-inputs" / str(index)).write_bytes(Path(name).read_bytes())
        value["retained"] = "platform-inputs/"+str(index)
    for actual_receipt in (receipt, advance_receipt, parser_proof["compiler_receipt"]):
        for row in actual_receipt["chain_migration"]["inputs"]:
            name, value = row["path"], row["sha256"]
            contract.require(name not in captured or captured[name] == value, "Native source changed between stages")
            captured[name] = value
    for name, value in captured.items():
        path = HIA_ROOT / name
        contract.require(contract.digest(path.read_bytes()) == value, "Native next-task source changed: "+name)
        target = out / "source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())
    for name, value in root_inputs.items():
        path = repository / name
        contract.require(not path.is_symlink() and contract.digest(path.read_bytes()) == value,
                         "Next-task preflight source changed: "+name)
        target = out / "repository-source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())
    contract.require(all(identity(path) == tools[name] for name, path in TOOLS.items()),
                     "Native next-task build tool changed")
    proof = {"schema": "trnm.worker-journal-next-task-build.v1", "status": "PASS",
        "object": {**identity(out / "owner.o"), "elf": object_shape}, "artifacts": final,
        "entries": sorted(contract.ENTRIES), "file_image_sha256": contract.FILE_IMAGE_SHA256,
        "lock_image_sha256": contract.LOCK_IMAGE_SHA256,
        "dependencies": {"writer": writer_proof["object"],
                         "advance": {"bytes": len(advance_before), "sha256": contract.digest(advance_before)},
                         "state_parser": parser_proof["object"]},
        "state_parser": parser_proof, "genuine_hia_state_parser": True,
        "composition_renames": renames, "advance_receipt": advance_receipt,
        "advance_compiler_invocation": advance_producer,
        "source_inputs": captured, "source_after": captured.copy(),
        "repository_source_inputs": root_inputs, "repository_source_after": root_inputs.copy(),
        "build_tools": tools, "preflight": preflight_receipt, "emitter": receipt,
        "emitter_calls": calls, "emitter_object_receipt": object_receipt,
        "compiler_invocation": producer, "emitter_link": emitter_link,
        "native_links": links, "platform_inputs": platform_inputs,
        "dependency_gates": contract.DEPENDENCY_GATES,
        "dynamic_platform_boundary": True, "runtime_host_language": False,
        "runtime_host_business_proxy": False, "whole_worker_native": False,
        "production_activation": False, "semantic_qualification_by_this_build": False}
    save_json(out / "build.json", proof)
    return out / "owner.elf", proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    path, proof = build(args.output)
    print(json.dumps({"path": str(path), "object": proof["object"], "artifacts": proof["artifacts"]}, sort_keys=True))
