"""Build a real HIA-emitted standalone native Worker journal file and lock owner."""
from pathlib import Path
import argparse
import json
import os
import subprocess
import fcntl
import time
from hia.platform.build import new_output
from hia.platform.qualification_preflight import COMMAND, require_audit
from hia.platform.worker_proc_identity.build import TOOLS, run_tool, instructions
from hia.platform.worker_journal_file.authoring.generate_emitter import reference, generate
from hia.platform.worker_journal_file import contract
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, pinned_toolchain, build_native

HERE = Path(__file__).resolve().parent


def build(output):
    out = new_output(Path(output))
    pinned_toolchain()
    captured = {name: contract.digest((HIA_ROOT / name).read_bytes()) for name in contract.BUILD_INPUTS}
    tools = {name: contract.digest(path.read_bytes()) for name, path in TOOLS.items()}
    repository = HIA_ROOT.parent
    root_names = set(contract.ROOT_INPUTS)
    root_names.update(path.relative_to(repository).as_posix()
                      for path in (repository / "trillionnium/crates").glob("*/Cargo.toml"))
    root_inputs = {name: contract.digest((repository / name).read_bytes()) for name in sorted(root_names)}
    preflight = out / "preflight"; preflight.mkdir()
    result = subprocess.run(COMMAND, cwd=repository, capture_output=True, timeout=30)
    for stream in ("stdout", "stderr"):
        (preflight / (stream+".raw")).write_bytes(getattr(result, stream))
    preflight_receipt = {"argv": COMMAND, "cwd": str(repository), "exit_code": result.returncode,
        "timed_out": False, "timeout_seconds": 30,
        "stdout": {"bytes": len(result.stdout), "sha256": contract.digest(result.stdout)},
        "stderr": {"bytes": len(result.stderr), "sha256": contract.digest(result.stderr)}}
    (preflight / "receipt.json").write_text(json.dumps(preflight_receipt, sort_keys=True, indent=2)+"\n")
    require_audit(preflight)
    (out / "inspection-tools").mkdir()
    for name, path in TOOLS.items():
        (out / "inspection-tools" / name).write_bytes(path.read_bytes())
    if contract.digest((HERE / "adapter_linux_x64.S").read_bytes()) != contract.ASSEMBLY_SHA256:
        raise ValueError("Reviewed complete syscall owner source changed")
    if (HERE / "emitter.hepta").read_bytes() != generate():
        raise ValueError("Source-owned journal emitter differs")
    expected, body = reference()
    if (len(body), contract.digest(body)) != (contract.BODY_BYTES, contract.BODY_SHA256):
        raise ValueError("Reviewed complete syscall instructions changed")
    (out / "adapter.text").write_bytes(body)
    rows, decoded = instructions(out / "adapter.text")
    if any(op in ("int", "int3", "sysenter") for _, op, _ in rows):
        raise ValueError("Unexpected kernel entry in journal owner")
    (out / "adapter.disassembly.txt").write_text(decoded)
    obj = out / "adapter.o"
    run_tool("as", "--64", HERE / "adapter_linux_x64.S", "-o", obj)
    symbols = run_tool("readelf", "-sW", obj).decode()
    for name, offset in contract.ENTRIES.items():
        found = [line.split() for line in symbols.splitlines() if line.split()[-1:] == ["wjf_" + name]]
        if len(found) != 1 or int(found[0][1], 16) != offset - 232:
            raise ValueError("Native journal entry offset differs: " + name)
    for name, offset in contract.COMPOSITION_ENTRIES.items():
        symbol = {"metadata": "actual_metadata", "checked_close": "checked_file_close"}.get(name, name)
        found = [line.split() for line in symbols.splitlines() if line.split()[-1:] == [symbol]]
        if len(found) != 1 or int(found[0][1], 16) != offset - contract.ENTRY:
            raise ValueError("Native journal composition offset differs: " + name)
    compiler = Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    if contract.digest(compiler.read_bytes()) != contract.COMPILER_SHA256:
        raise ValueError("Exact pinned native compiler required")
    (out / "native-compiler.elf").write_bytes(compiler.read_bytes())
    calls = []
    def capture_call(name, arguments, result):
        directory = out / "emitter-calls" / name
        directory.mkdir(parents=True)
        for index, label in enumerate(("request", "output", "scratch")):
            (directory / (label+".before.raw")).write_bytes(arguments[index])
            (directory / (label+".after.raw")).write_bytes(result.arguments[index])
        value = {"name": name, "status": result.status, "process_exit_code": result.returncode,
                 "abi_status": result.abi_status, "value": result.value, "stderr": result.stderr}
        (directory / "receipt.json").write_text(json.dumps(value,sort_keys=True,indent=2)+"\n")
        calls.append(value)
    with NativeModule(HERE / "emitter.hepta", byte_exports=("f0",), backend="selfhost") as emitter:
        args = [contract.REQUEST, b"\xa5" * (contract.IMAGE_BYTES + 17), b"retained-canary"]
        observed = emitter.call("f0", args).require_returned()
        if ((observed.abi_status, observed.value) != (0, contract.IMAGE_BYTES)
                or observed.arguments != [contract.REQUEST, expected + b"\xa5"*17, b"retained-canary"]):
            raise ValueError("HIA image differs from independently assembled complete syscall owner")
        raw = observed.arguments[1][:contract.IMAGE_BYTES]
        capture_call("exact",args,observed)
        failures = [(name, request, size) for name, request, size in (
            ("empty", b"", contract.IMAGE_BYTES), ("short", contract.REQUEST[:-1], contract.IMAGE_BYTES),
            ("long", contract.REQUEST+b"x", contract.IMAGE_BYTES),
            ("wrong", b"wrongtag", contract.IMAGE_BYTES),
            ("empty-output", contract.REQUEST, 0), ("short-output", contract.REQUEST, contract.IMAGE_BYTES-1),
            ("invalid-before-capacity", b"wrongtag", 0))]
        refusal_rows = []
        for name, request, size in failures:
            args = [request, b"\xa5"*size, b"unchanged"]
            result = emitter.call("f0", args).require_returned()
            if (result.abi_status, result.value, result.arguments) != (0, 0xfffffffe, args):
                raise ValueError("Native journal emitter refusal is not atomic: " + name)
            refusal_rows.append({"name": name, "abi_status": result.abi_status,
                                 "return_code": result.value, "unchanged": True})
            capture_call(name,args,result)
        receipt = emitter.receipt
        document = emitter.document
        (out / "emitter.so").write_bytes(emitter.library.read_bytes())
    if receipt["claims"]["fallback_used"] or receipt["claims"]["python_emitter_used"]:
        raise ValueError("Native journal emitter selected a fallback")
    from hepta.hia_agent_assembly import render_assembly
    selected = dict(document)
    selected["module"] = "selfhost_elf"
    wire = render_assembly(selected).encode()
    (out / "emitter.wire").write_bytes(wire)
    (out / "emitter.core.json").write_text(json.dumps(document,sort_keys=True,indent=2)+"\n")
    object_receipt, object_document = build_native(HERE / "emitter.hepta",out / "emitter.o",
        byte_exports=("f0",),kind="object",backend="selfhost",compiler=str(compiler),
        compiler_sha256=contract.COMPILER_SHA256)
    if object_document != document or object_receipt["object_sha256"] != receipt["object_sha256"]:
        raise ValueError("Fresh captured native object differs from actual emitter object")
    (out / "emitter-object.receipt.json").write_text(json.dumps(object_receipt,sort_keys=True,indent=2)+"\n")
    # Preserve one complete actual producer invocation of the exact held native
    # compiler. Its bytes must equal both earlier source-bound object outputs.
    compiler_fd=os.memfd_create("trnm-worker-journal-compiler",os.MFD_ALLOW_SEALING)
    (out / "compiler-invocation.stdin.raw").write_bytes(wire)
    try:
        compiler_bytes=(out / "native-compiler.elf").read_bytes()
        position=0
        while position<len(compiler_bytes):
            count=os.write(compiler_fd,compiler_bytes[position:])
            if count<=0:raise OSError("short held native compiler capture")
            position+=count
        os.fchmod(compiler_fd,0o500)
        fcntl.fcntl(compiler_fd,getattr(fcntl,"F_ADD_SEALS",1033),15)
        seals=fcntl.fcntl(compiler_fd,getattr(fcntl,"F_GET_SEALS",1034))
        if seals!=15:raise ValueError("Actual native compiler capture not sealed")
        command=["/proc/self/fd/"+str(compiler_fd)]
        started=time.monotonic()
        try:
            result=subprocess.run(command,input=wire,capture_output=True,timeout=30,
                                  env={"PATH":""},pass_fds=(compiler_fd,),cwd=HIA_ROOT.parent)
            stdout,stderr,exit_code,timed_out=result.stdout,result.stderr,result.returncode,False
        except subprocess.TimeoutExpired as error:
            stdout,stderr,exit_code,timed_out=error.stdout or b"",error.stderr or b"",None,True
        (out / "compiler-invocation.stdout.raw").write_bytes(stdout)
        (out / "compiler-invocation.stderr.raw").write_bytes(stderr)
        compiler_call={"argv":command,"cwd":str(HIA_ROOT.parent),"environment":{"PATH":""},
                       "pass_fds":[compiler_fd],"seals":seals,"compiler_sha256":contract.COMPILER_SHA256,
                       "stdin_sha256":contract.digest(wire),"stdout_sha256":contract.digest(stdout),
                       "stderr_sha256":contract.digest(stderr),"exit_code":exit_code,
                       "timed_out":timed_out,"timeout_seconds":30,"seconds":time.monotonic()-started}
        (out / "compiler-invocation.receipt.json").write_text(json.dumps(compiler_call,sort_keys=True,indent=2)+"\n")
        if exit_code!=0 or timed_out or stderr or stdout!=(out / "emitter.o").read_bytes():
            raise ValueError("Retained actual native compiler invocation differs")
        (out / "emitter.o").write_bytes(stdout)
    finally:
        os.close(compiler_fd)
    linker = Path("/usr/bin/ld").resolve(strict=True)
    linker_hash = contract.digest(linker.read_bytes())
    (out / "linker.elf").write_bytes(linker.read_bytes())
    command = [str(linker),"-m","elf_x86_64","-shared","-z","defs","-z","noexecstack",
               "-z","relro","-z","now","--build-id=none","--hash-style=both",str(out / "emitter.o"),
               "-lc","-o",str(out / "emitter-relinked.so")]
    result = subprocess.run(command,capture_output=True,timeout=30,env={"PATH":"/usr/bin:/bin","LC_ALL":"C"})
    (out / "emitter-link.stdout.raw").write_bytes(result.stdout)
    (out / "emitter-link.stderr.raw").write_bytes(result.stderr)
    if result.returncode or result.stdout or result.stderr or (out / "emitter-relinked.so").read_bytes() != (out / "emitter.so").read_bytes():
        raise ValueError("Retained actual HIA object did not reproduce the executed emitter")
    link_receipt = {"argv":command,"exit_code":result.returncode,"timed_out":False,"timeout_seconds":30,
                    "linker_sha256":contract.digest(linker.read_bytes())}
    (out / "emitter-link.receipt.json").write_text(json.dumps(link_receipt,sort_keys=True,indent=2)+"\n")
    if contract.digest(compiler.read_bytes()) != contract.COMPILER_SHA256:
        raise ValueError("Actual native compiler changed")
    for row in receipt["chain_migration"]["inputs"]:
        name, value = row["path"], row["sha256"]
        if name in captured and captured[name] != value:
            raise ValueError("Native journal input changed between stages")
        captured[name] = value
    for name, expected_hash in captured.items():
        if contract.digest((HIA_ROOT / name).read_bytes()) != expected_hash:
            raise ValueError("Native journal input changed: " + name)
        path = out / "source" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((HIA_ROOT / name).read_bytes())
    if any(contract.digest(TOOLS[name].read_bytes()) != value for name, value in tools.items()):
        raise ValueError("Native journal inspection tool changed")
    for name, expected_hash in root_inputs.items():
        source = repository / name
        if source.is_symlink() or contract.digest(source.read_bytes()) != expected_hash:
            raise ValueError("Journal preflight source changed: "+name)
        target = out / "repository-source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
    if contract.digest(linker.read_bytes()) != linker_hash:
        raise ValueError("Journal linker changed during construction")
    contract.validate_image(raw)
    path = out / "owner.elf"
    path.write_bytes(raw)
    path.chmod(0o500)
    proof = {"schema": "trnm.worker-journal-file-build.v1", "status": "PASS",
             "artifact": {"bytes": len(raw), "sha256": contract.digest(raw), "elf": contract.inspect_image(raw)},
             "entries": contract.ENTRIES, "composition_entries": contract.COMPOSITION_ENTRIES,
             "source_inputs": captured, "source_after": captured.copy(),
             "repository_source_inputs": root_inputs, "repository_source_after": root_inputs.copy(),
             "preflight": preflight_receipt, "build_tools_sha256": tools, "emitter": receipt, "emitter_refusals": refusal_rows,
             "emitter_calls":calls,"emitter_object_receipt":object_receipt,"emitter_link_receipt":link_receipt,
             "compiler_invocation":compiler_call,
             "runtime_host_language": False, "runtime_host_business_proxy": False,
             "whole_worker_native": False, "production_activation": False}
    (out / "build.json").write_text(json.dumps(proof, indent=2, sort_keys=True)+"\n")
    return path, proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    path, proof = build(args.output)
    print(json.dumps({"path": str(path), **proof["artifact"]}, sort_keys=True))
