"""Build and independently bind the genuine HIA journal semantic validator.

Python is a build/qualification driver only. The read owner calls the extracted
position-independent machine entry directly with three private byte spans.
"""
from pathlib import Path
import fcntl
import json
import math
import os
import struct
import subprocess
import time

from hia.platform.worker_journal_read import contract
from hia.platform.worker_journal_read.original import digest, identity, require
from hia.tools.toolchain import HIA_ROOT, build_native

SOURCE = "src/worker_agent/journal_stream_validate.hepta"
CORE_FILE_SHA256 = "cdbe2d995fc3411971b85d7672be35e5d030ffeada48d5edff1f9fb1033d98b7"
CORE_SHA256 = "753388e1cde7e369cd39b78eaa6e20f92d2a57fab76b916b1b1f9129acd1bcd4"
WIRE_SHA256 = "0357e11a3f6cf1fe8ea51f670b6c5b1392fa62db38352613307f79c36a7243cf"
OBJECT_SHA256 = "0011b347f41f4f728fab4e6dd134c251144a094a49d2be9d3dbe4d53b1088206"
SOURCE_SHA256 = "a362756aa832dfee6ec8d09f3fbf4d432c72caba720b13087348f075fd47a72f"


def text_from_object(raw):
    """Read the exact reviewed object; no relocation, import or data fixup."""
    require(len(raw) == 30296 and digest(raw) == OBJECT_SHA256,
            "Reviewed HIA validator object differs")
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    require(header[:6] == (b"\x7fELF\x02\x01\x01"+bytes(9), 1, 62, 1, 0, 0)
            and header[7:] == (0, 64, 0, 0, 64, 6, 4),
            "Validator must be the reviewed ELF64 relocatable object")
    rows = [struct.unpack_from("<IIQQQQIIQQ", raw, header[6]+64*i) for i in range(6)]
    strings = raw[rows[4][4]:rows[4][4]+rows[4][5]]
    named = {}
    for index, row in enumerate(rows):
        require(row[4]+row[5] <= len(raw), "Validator section outside object")
        name = strings[row[0]:].split(b"\0", 1)[0].decode("ascii")
        require(name not in named, "Duplicate validator section")
        named[name] = (index, row)
    require(set(named) == {"", ".text", ".symtab", ".strtab", ".shstrtab", ".note.GNU-stack"}
            and not any(row[1] in (4, 9) for row in rows),
            "Validator has relocations or additional runtime sections")
    index, row = named[".text"]
    require(index == 1 and row[1:4] == (1, 6, 0) and row[8:] == (16, 0)
            and row[5] == contract.VALIDATOR_TEXT_BYTES,
            "Validator machine text layout differs")
    text = raw[row[4]:row[4]+row[5]]
    require(digest(text) == contract.VALIDATOR_TEXT_SHA256, "Validator machine text differs")
    _, sym = named[".symtab"]
    require(sym[1] == 2 and sym[5] == 72 and sym[6:10] == (3, 2, 8, 24),
            "Validator symbol roster differs")
    symbols = [struct.unpack_from("<IBBHQQ", raw, sym[4]+24*i) for i in range(3)]
    require(symbols == [(0, 0, 0, 0, 0, 0), (0, 3, 0, 1, 0, 0), (1, 18, 0, 1, 0, 78)],
            "Validator entry or unresolved symbols differ")
    _, names = named[".strtab"]
    require(raw[names[4]:names[4]+names[5]] == b"\0f0\0",
            "Validator must export only f0 at machine-text offset zero")
    return text


def _save(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2)+"\n")


def build(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    source = HIA_ROOT / SOURCE
    source_bytes = source.read_bytes()
    require(digest(source_bytes) == SOURCE_SHA256, "Reviewed HIA validation source differs")
    compiler = Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    compiler_bytes = compiler.read_bytes()
    require(digest(compiler_bytes) == contract.COMPILER_SHA256, "Exact native HIA compiler required")
    (directory / "native-compiler.elf").write_bytes(compiler_bytes)
    object_receipt, document = build_native(source, directory / "validator.o", byte_exports=("f0",),
        kind="object", backend="selfhost", compiler=str(compiler),
        compiler_sha256=contract.COMPILER_SHA256)
    from hepta.hia_agent_assembly import render_assembly
    selected = dict(document)
    selected["module"] = "selfhost_elf"
    wire = render_assembly(selected).encode()
    (directory / "validator.wire").write_bytes(wire)
    _save(directory / "validator.core.json", document)
    _save(directory / "validator.receipt.json", object_receipt)
    raw = (directory / "validator.o").read_bytes()
    text = text_from_object(raw)
    require(digest((directory / "validator.core.json").read_bytes()) == CORE_FILE_SHA256
            and digest(json.dumps(document, sort_keys=True, separators=(",", ":")).encode()) == CORE_SHA256
            and digest(wire) == WIRE_SHA256, "Reviewed validator core/wire differs")
    fd = os.memfd_create("trnm-journal-read-validator-compiler", os.MFD_ALLOW_SEALING)
    try:
        at = 0
        while at < len(compiler_bytes):
            count = os.write(fd, compiler_bytes[at:])
            require(count > 0, "Short held compiler write")
            at += count
        os.fchmod(fd, 0o500)
        fcntl.fcntl(fd, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
        seals = fcntl.fcntl(fd, getattr(fcntl, "F_GET_SEALS", 1034))
        require(seals == 15, "Actual validator compiler not sealed")
        argv = ["/proc/self/fd/"+str(fd)]
        started = time.monotonic()
        try:
            result = subprocess.run(argv, input=wire, capture_output=True, timeout=30,
                env={"PATH": ""}, pass_fds=(fd,), cwd=HIA_ROOT.parent)
            stdout, stderr, code, timed_out = result.stdout, result.stderr, result.returncode, False
        except subprocess.TimeoutExpired as error:
            stdout, stderr, code, timed_out = error.stdout or b"", error.stderr or b"", None, True
        for name, content in (("stdin", wire), ("stdout", stdout), ("stderr", stderr)):
            (directory / ("compiler-invocation."+name+".raw")).write_bytes(content)
        call = {"argv": argv, "cwd": str(HIA_ROOT.parent), "environment": {"PATH": ""},
            "pass_fds": [fd], "seals": seals, "compiler_sha256": contract.COMPILER_SHA256,
            "stdin_sha256": digest(wire), "stdout_sha256": digest(stdout), "stderr_sha256": digest(stderr),
            "exit_code": code, "timed_out": timed_out, "timeout_seconds": 30,
            "seconds": time.monotonic()-started}
        _save(directory / "compiler-invocation.receipt.json", call)
        require(code == 0 and not timed_out and not stderr and stdout == raw,
                "Actual held HIA compiler did not reproduce validator object")
    finally:
        os.close(fd)
    require(source.read_bytes() == source_bytes and compiler.read_bytes() == compiler_bytes,
            "Validator producer input changed")
    (directory / "validator.text").write_bytes(text)
    proof = {"schema": "trnm.worker-journal-read-hia-validator.v1", "status": "PASS",
        "source": SOURCE, "source_sha256": SOURCE_SHA256,
        "core_file_sha256": CORE_FILE_SHA256, "core_sha256": CORE_SHA256,
        "wire_sha256": WIRE_SHA256, "object_sha256": OBJECT_SHA256,
        "text": {"bytes": len(text), "sha256": digest(text)}, "entry_offset": 0,
        "imports": [], "relocations": [], "runtime_host_business_proxy": False,
        "runtime_host_language": False, "object_receipt": object_receipt,
        "compiler_invocation": call}
    _save(directory / "build.json", proof)
    return text, proof


def verify(directory, proof, sources, executed):
    """Re-read source, fixed products, exact producer and callable text custody."""
    directory, executed = Path(directory), Path(executed)
    require(json.loads((directory / "build.json").read_text()) == proof
            and proof["schema"] == "trnm.worker-journal-read-hia-validator.v1"
            and proof["status"] == "PASS" and proof["source"] == SOURCE
            and proof["source_sha256"] == SOURCE_SHA256
            and proof["core_file_sha256"] == CORE_FILE_SHA256 and proof["core_sha256"] == CORE_SHA256
            and proof["wire_sha256"] == WIRE_SHA256 and proof["object_sha256"] == OBJECT_SHA256
            and proof["text"] == {"bytes": contract.VALIDATOR_TEXT_BYTES,
                                   "sha256": contract.VALIDATOR_TEXT_SHA256}
            and proof["entry_offset"] == 0 and proof["imports"] == [] and proof["relocations"] == []
            and proof["runtime_host_business_proxy"] is False and proof["runtime_host_language"] is False,
            "Genuine HIA validator construction omitted")
    require(identity(directory / "native-compiler.elf")["sha256"] == contract.COMPILER_SHA256,
            "Actual validator compiler omitted")
    require(identity(directory / "validator.core.json")["sha256"] == CORE_FILE_SHA256
            and identity(directory / "validator.wire")["sha256"] == WIRE_SHA256,
            "Retained validator Core/wire differs")
    core = json.loads((directory / "validator.core.json").read_text())
    require(digest(json.dumps(core, sort_keys=True, separators=(",", ":")).encode()) == CORE_SHA256,
            "Validator canonical Core differs")
    raw = (directory / "validator.o").read_bytes()
    text = text_from_object(raw)
    require(text == (directory / "validator.text").read_bytes(), "Extracted validator instructions differ")
    source_bytes = (directory.parent / "source" / SOURCE).read_bytes()
    require(digest(source_bytes) == SOURCE_SHA256 == sources["hia/"+SOURCE]["sha256"],
            "Validator retained/current source differs")
    manifest = json.loads((directory.parent / "source/components.json").read_text())
    require(manifest["includes"].get(SOURCE, []) == [], "Unexpected validator source composition")
    expected_chain = {"backend": "selfhost", "composed_source_sha256": digest(source_bytes.rstrip()+b"\n"),
        "core_sha256": CORE_SHA256, "hosted_build_driver": True,
        "inputs": [{"path": name, "sha256": sources["hia/"+name]["sha256"]}
                   for name in (SOURCE, "components.json")],
        "source_sha256": SOURCE_SHA256, "toolchain_repository": "TrillionniumFoundation/Hepta",
        "toolchain_revision": "f33d8da316de8fdf27b504371f1a5310997ff548", "whole_chain_native": False}
    row = json.loads((directory / "validator.receipt.json").read_text())
    require(row == proof["object_receipt"] and row["schema"] == "trnm.hia.selfhost-build.v1"
            and row["ok"] is True and row["status"] == "native_emitted_not_executed"
            and row["kind"] == "object" and row["exports"] == ["f0"]
            and row["borrowed_entry_profile"] == "legacy-f0-private-buffers"
            and row["output_profile_selection"] == "selfhost_elf" and row["chain_migration"] == expected_chain
            and row["compiler_sha256"] == contract.COMPILER_SHA256 and row["compiler_wire_sha256"] == WIRE_SHA256
            and row["object_sha256"] == OBJECT_SHA256
            and identity(directory / "validator.o") == {"bytes": row["artifact_bytes"],
                                                       "sha256": row["artifact_sha256"]}
            and row["output"] == str(executed / "validator.o")
            and row["claims"] == {"direct_machine_code": True, "external_linker_used": False,
                "fallback_used": False, "python_emitter_used": False, "self_hosted": True,
                "whole_native_delivery_qualified": False}, "Actual validator producer binding differs")
    call = json.loads((directory / "compiler-invocation.receipt.json").read_text())
    require(call == proof["compiler_invocation"] and call["exit_code"] == 0 and call["timed_out"] is False
            and call["compiler_sha256"] == contract.COMPILER_SHA256 and call["seals"] == 15
            and call["environment"] == {"PATH": ""} and len(call["pass_fds"]) == 1
            and call["timeout_seconds"] == 30 and type(call["seconds"]) in (int, float)
            and math.isfinite(call["seconds"]) and call["seconds"] >= 0
            and call["argv"] == ["/proc/self/fd/"+str(call["pass_fds"][0])],
            "Actual sealed validator compiler invocation differs")
    for name in ("stdin", "stdout", "stderr"):
        require(digest((directory / ("compiler-invocation."+name+".raw")).read_bytes()) ==
                call[name+"_sha256"], "Validator compiler raw stream differs")
    require((directory / "compiler-invocation.stdin.raw").read_bytes() == (directory / "validator.wire").read_bytes()
            and (directory / "compiler-invocation.stdout.raw").read_bytes() == raw
            and not (directory / "compiler-invocation.stderr.raw").read_bytes(),
            "Actual validator producer bytes differ")
    return text
