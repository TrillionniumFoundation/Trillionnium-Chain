"""Separate experimental explicit mixed single-result scalar/three-loan LP64 f0.

This module is opt-in. It never modifies or calls the byte-only admission
as a mixed admission, and leaves stock scalar and byte APIs unchanged.
The complete implicit Core scalar roster must be individually representable
by the existing C scalar wrappers. No multi-result, nominal, owner, task,
explicit export-contract, noncanonical layout, or foreign-pointer provenance
extension is admitted. Existing Core verification and reviewed borrowed
numeric guards remain authoritative. Only relocatable object emission is
provided; no execution, physical architecture, or deployment is implied.
"""
from __future__ import annotations
from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import tempfile

from . import hia_program_llvm as stock
from . import hia_program_llvm_byte_probe as borrowed
from .hia_native_byte_abi import MAX_EXTENT, _reference_normalize_exports

PROFILE = "hepta.hia.program.experimental-llvm-explicit-single-result-mixed-f0-object.v1"
TARGETS = frozenset({stock.TARGET, stock.TARGET_AARCH64})
SCALARS = frozenset(stock._WIDTHS) | {"bool"}


def _reject(message):
    stock._reject(message, "E_HIA_LLVM_MIXED_PROBE")


def _implementation_hash():
    return sha256(b"mixed-probe\0" + borrowed._implementation_hash().encode("ascii")
                  + b"\0" + Path(__file__).read_bytes()).hexdigest()


@dataclass(frozen=True)
class MixedProbeIR:
    text: str
    sha256: str
    core_sha256: str
    input_sha256: str
    implementation_sha256: str
    target: str
    extent: int
    scalar_exports: tuple[str, ...]
    exports: tuple[str, ...]
    profile: str = PROFILE


class _MixedEmitter(stock._Emitter):
    def __init__(self, document, target, scalar_exports, extent):
        super().__init__(document, target, frozenset(scalar_exports), layout="canonical")
        self.extent = extent

    def wrapper(self, fn, index):
        if fn["name"] == "f0":
            # Borrowed wrapper itself enforces precise f0 index and ordering,
            # and emits the four existing numeric refusals before Core entry.
            return borrowed._ByteEmitter.wrapper(self, fn, index)
        return stock._Emitter.wrapper(self, fn, index)


def emit_mixed_probe(program, *, target, borrowed_exports, scalar_exports):
    if type(target) is not str or target not in TARGETS:
        _reject("explicit GNU/Linux x86-64 or AArch64 LP64 target required")
    before = _implementation_hash()
    verified = stock._verified(program)
    doc = verified.as_dict()
    if doc["schema"] != "hepta.hia.program.v8" or "exports" in doc or verified.structured_bytes is not None:
        _reject("only implicit standalone primitive Core v8 admitted")
    if (type(scalar_exports) is not tuple or not 1 <= len(scalar_exports) <= 127
            or any(type(n) is not str for n in scalar_exports)
            or tuple(sorted(set(scalar_exports))) != scalar_exports
            or set(scalar_exports) != set(verified.scalar_entrypoints)
            or "f0" in scalar_exports):
        _reject("complete immutable canonical Core scalar roster required")
    if (type(borrowed_exports) is not tuple or len(borrowed_exports) != 1
            or type(borrowed_exports[0]) is not tuple or len(borrowed_exports[0]) != 2
            or borrowed_exports[0][0] != "f0" or type(borrowed_exports[0][1]) is not int
            or not 1 <= borrowed_exports[0][1] <= MAX_EXTENT):
        _reject("exact immutable single f0 borrowed roster required")
    # This existing reference admits only implicit Core, validates names,
    # loan/scalar shape, max ranges and immutable bounded extent.
    checked = _reference_normalize_exports(borrowed_exports, verified)
    if checked != borrowed_exports:
        _reject("borrowed roster differs")
    extent = checked[0][1]
    fn = doc["functions"][0]
    if (fn["name"] != "f0" or [p["type"] for p in fn["params"]] != ["readbuf","mutbuf","mutbuf"]
            or fn["returns"] != ["u32"] or not set(fn["effects"]) <= {"read","write","trap"}):
        _reject("exact first three-loan f0 required")
    functions = {f["name"]: f for f in doc["functions"]}
    # Deliberately restrict the entire module, including unreachable helpers,
    # to primitive scalars, borrowed loans and no allocating/task/owner type.
    primitive = SCALARS | {"readbuf", "mutbuf", "unit"}
    for candidate in doc["functions"]:
        kinds = [a["type"] for a in candidate["params"]] + candidate["returns"]
        for block in candidate["blocks"]:
            kinds.extend(a["type"] for a in block["params"])
            for op in block["ops"]:
                kinds.extend(a["type"] for a in op["out"])
        if (not set(candidate["effects"]) <= {"read", "write", "trap"}
                or not set(kinds) <= primitive):
            _reject("whole module must remain nonallocating primitive scalar/borrowed data")
    for name in scalar_exports:
        f = functions[name]
        if (any(p["type"] not in SCALARS for p in f["params"])
                or len(f["returns"]) != 1 or f["returns"][0] not in SCALARS
                or not set(f["effects"]) <= {"read","write","trap"}):
            _reject("scalar contract not representable as one C result")
    expected = tuple(sorted(("f0", *scalar_exports)))
    emitter = _MixedEmitter(doc, target, scalar_exports, extent)
    text = emitter.render()
    if (tuple(sorted(emitter.exports)) != expected or len(emitter.exports) != len(expected)
            or not text.isascii() or len(text.encode()) > stock.MAX_LLVM_BYTES):
        _reject("complete mixed wrapper inventory differs")
    if _implementation_hash() != before:
        _reject("implementation changed during emission")
    return MixedProbeIR(text, sha256(text.encode()).hexdigest(), verified.sha256,
                        verified.input_sha256, before, target, extent, scalar_exports, expected)


def compile_mixed_probe(ir, *, program, output, clang, command_log=None):
    if command_log is not None and type(command_log) is not list:
        _reject("command log must be plain list")
    if type(ir) is not MixedProbeIR or ir != emit_mixed_probe(
            program, target=ir.target, borrowed_exports=(("f0",ir.extent),),scalar_exports=ir.scalar_exports):
        _reject("mixed IR differs from independent regeneration")
    host = stock.native_host_profile()
    found = shutil.which(clang)
    if not found:
        _reject("actual Clang 20+ required")
    compiler=Path(found).resolve(); compiler_hash=stock.digest_executable(compiler)
    version=stock._run_logged([str(compiler),"--version"],command_log=command_log,timeout=10,stdout_limit=65536,stderr_limit=65536)
    target=stock._run_logged([str(compiler),"-dumpmachine"],command_log=command_log,timeout=10,stdout_limit=65536,stderr_limit=65536)
    if (version.returncode or target.returncode
            or re.search(r"clang version (?:2[0-9]|[3-9][0-9])\.",version.stdout) is None
            or not stock.native_driver_matches_host(target.stdout.strip(),host)):
        _reject("actual Clang 20+ GNU/Linux driver matching measured host required")
    destination=Path(os.path.abspath(output))
    if destination.exists() or destination.is_symlink() or not destination.parent.is_dir():
        _reject("new output path required")
    with tempfile.TemporaryDirectory(prefix=".hia-mixed-probe-",dir=destination.parent) as directory:
        src=Path(directory)/"program.ll";artifact=Path(directory)/"program.o";src.write_text(ir.text,encoding="ascii")
        flags=["--target="+ir.target,"-x","ir","-O3","-fPIC","-c"]
        result=stock._run_logged([str(compiler),*flags,str(src),"-o",str(artifact)],command_log=command_log,
                                timeout=60,stdout_limit=65536,stderr_limit=1048576)
        if result.returncode:
            _reject("Clang refused experimental verified LLVM: "+result.stderr[:3000])
        data=stock._read_artifact(artifact);machine=62 if ir.target==stock.TARGET else 183
        symbols=stock.inspect_object_symbols(data,"ELF64",machine); imports=symbols.get("undefined")
        if symbols.get("defined")!=frozenset(ir.exports) or imports is None or not imports<=stock._IMPORTS:
            _reject("complete mixed object inventory differs")
        if stock.digest_executable(compiler)!=compiler_hash or _implementation_hash()!=ir.implementation_sha256:
            _reject("compiler or implementation changed during compilation")
        published=stock.publish_verified(artifact,destination,data)
        try:
            if stock.digest_executable(compiler)!=compiler_hash or _implementation_hash()!=ir.implementation_sha256:
                _reject("compiler or implementation changed during publication")
            stock.verify_published(artifact,destination,data)
        except Exception:
            stock.withdraw_own_link(artifact,destination)
            raise
    return {"schema":PROFILE,"status":"experimental_mixed_object_compiled_not_executed","target":ir.target,
            "cross_target_compilation":ir.target!=host["target"],"extent":ir.extent,"scalar_exports":list(ir.scalar_exports),
            "exports":list(ir.exports),"core_sha256":ir.core_sha256,"input_sha256":ir.input_sha256,
            "llvm_ir_sha256":ir.sha256,"implementation_sha256":ir.implementation_sha256,
            "artifact_sha256":published["sha256"],"artifact_bytes":published["bytes"],
            "binary_inventory":{k:sorted(v) for k,v in symbols.items()},
            "compiler_sha256":compiler_hash,"compiler_version":version.stdout.splitlines()[0],
            "native_execution_qualified":False,"allocation_provenance_proved":False,
            "stock_byte_only_abi_changed":False,"stock_scalar_abi_changed":False}
