"""Explicit pinned direct HIA object targets, separate from the stock build API."""
from __future__ import annotations

import importlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import toolchain as _stock_toolchain

HIA_ROOT = Path(__file__).resolve().parents[1]
sha256 = _stock_toolchain.sha256
_unique_keys = _stock_toolchain._unique_keys
compose_source = _stock_toolchain.compose_source


DIRECT_TARGET_LOCK = HIA_ROOT / "toolchain-targets.lock.json"
_DIRECT_TARGET_AUDIT_CONTEXT = None


def _direct_target_contract(target: str) -> tuple[dict, bytes]:
    """Read the separate explicit direct-object target contract."""
    if DIRECT_TARGET_LOCK.is_symlink():
        raise ValueError("Symlinked direct target lock")
    raw = DIRECT_TARGET_LOCK.read_bytes()
    document = json.loads(raw, object_pairs_hook=_unique_keys)
    if (not isinstance(document, dict)
            or set(document) != {"schema", "targets"}
            or document["schema"] != "trnm.hia.direct-target-lock.v1"
            or not isinstance(document["targets"], dict)):
        raise ValueError("Unsupported direct target lock")
    if not isinstance(target, str) or target not in document["targets"]:
        raise ValueError("Direct object target is not explicitly locked")
    pin = document["targets"][target]
    required = {"repository", "revision", "tree", "language_schema", "backend",
                "object_format", "elf_machine", "profile", "foreign_buffer_exports",
                "composition_helper_bytes", "composition_helper_sha256"}
    if (not isinstance(pin, dict) or set(pin) != required
            or pin["repository"] != "https://github.com/TrillionniumFoundation/Hepta"
            or not isinstance(pin["revision"], str)
            or re.fullmatch(r"[0-9a-f]{40}", pin["revision"]) is None
            or not isinstance(pin["tree"], str)
            or re.fullmatch(r"[0-9a-f]{40}", pin["tree"]) is None
            or pin["language_schema"] != "hepta.hia.program.v8"
            or target != "aarch64-unknown-linux-gnu"
            or pin["backend"] != "aarch64-direct"
            or pin["object_format"] != "ELF64" or pin["elf_machine"] != 183
            or pin["profile"] != "hepta.hia.program.direct-linux-aarch64-borrowed-bytes-main-reference.v1"
            or pin["foreign_buffer_exports"] != ["f0"]
            or type(pin["composition_helper_bytes"]) is not int
            or pin["composition_helper_bytes"] <= 0
            or not isinstance(pin["composition_helper_sha256"], str)
            or re.fullmatch(r"[0-9a-f]{64}", pin["composition_helper_sha256"]) is None):
        raise ValueError("Unsupported direct object profile")
    return pin, raw


def _direct_target_checkout(pin: dict, configured) -> tuple[Path, dict]:
    """Admit the exact clean compiler checkout without acquiring any source."""
    if configured is None:
        configured = os.environ.get("HIA_DIRECT_TARGET_TOOLCHAIN_ROOT")
    if not configured:
        raise RuntimeError("Set HIA_DIRECT_TARGET_TOOLCHAIN_ROOT or pass toolchain_root")
    root = Path(configured).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Direct target compiler root is not a directory")
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
               GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    for name in ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
                 "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES"):
        env.pop(name, None)
    state = {}
    for name, args in (("revision", ["rev-parse", "HEAD"]),
                       ("tree", ["rev-parse", "HEAD^{tree}"]),
                       ("dirty", ["status", "--porcelain=v1", "--untracked-files=all"])):
        result = subprocess.run(["git", "-C", str(root), *args], env=env,
                                check=True, capture_output=True, text=True, timeout=10)
        state[name] = result.stdout.strip()
    if state["revision"] != pin["revision"] or state["tree"] != pin["tree"]:
        raise RuntimeError("Direct target compiler revision or tree differs from its lock")
    if state["dirty"]:
        raise RuntimeError("Direct target compiler checkout is not clean")
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    package = importlib.import_module("hepta")
    if Path(package.__file__).resolve() != root / "hepta" / "__init__.py":
        raise RuntimeError("A different hepta package is already loaded")
    return root, state


def _direct_target_audit_context():
    """Guard only the current emission context; normal build tools stay usable."""
    global _DIRECT_TARGET_AUDIT_CONTEXT
    if _DIRECT_TARGET_AUDIT_CONTEXT is None:
        from contextvars import ContextVar
        context = ContextVar("trnm_hia_direct_target_external_attempts", default=None)

        def audit(event, args):
            attempts = context.get()
            if attempts is not None and event in {
                    "subprocess.Popen", "os.system", "os.posix_spawn", "os.exec",
                    "os.fork", "os.forkpty", "os.spawn"}:
                attempts.append(event)
                raise RuntimeError("External execution during direct HIA object emission")

        sys.addaudithook(audit)
        _DIRECT_TARGET_AUDIT_CONTEXT = context
    return _DIRECT_TARGET_AUDIT_CONTEXT


def build_direct_target_object(source: Path, output: Path, *,
                               target="aarch64-unknown-linux-gnu",
                               byte_exports=(), toolchain_root=None) -> tuple[dict, dict]:
    """Build an explicitly pinned direct AArch64 object from original HIA.

    This object-only API is separate from the stock direct/selfhost API. Its
    current locked profile requires an explicit f0 borrowed-buffer export.
    The compiler may run on a different host; producing an object does not
    qualify target execution or compiler self hosting.
    """
    helper_raw = Path(__file__).read_bytes()
    pin, pin_raw = _direct_target_contract(target)
    composition_path = HIA_ROOT / "tools" / "toolchain.py"
    composition_raw = composition_path.read_bytes()
    if (composition_path.is_symlink()
            or Path(_stock_toolchain.__file__).resolve() != composition_path
            or _stock_toolchain.HIA_ROOT != HIA_ROOT
            or len(composition_raw) != pin["composition_helper_bytes"]
            or sha256(composition_raw) != pin["composition_helper_sha256"]):
        raise ValueError("Original HIA composition helper differs from the target lock")
    if isinstance(byte_exports, str):
        raise ValueError("Pass explicit borrowed export names as a sequence")
    names = tuple(byte_exports)
    if names != tuple(pin["foreign_buffer_exports"]):
        raise ValueError("The locked target profile requires exactly byte_exports=('f0',)")
    original_output = Path(output)
    if original_output.exists() or original_output.is_symlink():
        raise FileExistsError(original_output)
    output = original_output.parent.resolve(strict=True) / original_output.name
    if not output.parent.is_dir():
        raise ValueError("Direct object output parent must exist")
    root, compiler_before = _direct_target_checkout(pin, toolchain_root)
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_core_api import build_core
    from hepta.object_symbols import inspect_object_symbols

    attempts = []
    context = _direct_target_audit_context()
    token = context.set(attempts)
    try:
        raw, inputs = compose_source(Path(source))
        checked = assemble_program(raw)
        core = checked.as_dict()
        if core["schema"] != pin["language_schema"]:
            raise ValueError("Direct target requires the locked Core schema")
        entry = next((fn for fn in core["functions"] if fn["name"] == "f0"), None)
        if (entry is None or [item["type"] for item in entry["params"]]
                != ["readbuf", "mutbuf", "mutbuf"] or entry["returns"] != ["u32"]):
            raise ValueError("Direct target borrowed entry contract differs")
        receipt = build_core(checked, output, backend=pin["backend"], target=target,
                             foreign_buffer_exports=tuple((name, 1 << 20) for name in names))
    finally:
        context.reset(token)
    if attempts:
        raise RuntimeError("Direct emission attempted external execution")
    if output.is_symlink() or not output.is_file():
        raise ValueError("Direct compiler did not produce a regular object")
    object_bytes = output.read_bytes()
    claims = receipt.get("claims", {})
    if (receipt.get("ok") is not True
            or receipt.get("status") != "native_emitted_not_executed"
            or receipt.get("kind") != "object"
            or receipt.get("target") != target or receipt.get("profile") != pin["profile"]
            or receipt.get("artifact_sha256") != sha256(object_bytes)
            or receipt.get("artifact_bytes") != len(object_bytes)
            or claims.get("direct_machine_code") is not True
            or claims.get("standalone_core_reverified") is not True
            or any(claims.get(name) is not False for name in (
                "fallback_used", "self_hosted", "external_linker_used", "assembler_used",
                "c_codegen_used", "rust_codegen_used", "llvm_codegen_used", "llvm_ir_used",
                "native_execution_qualified"))):
        raise ValueError("Direct target producer receipt differs from the locked object profile")
    inventory = inspect_object_symbols(object_bytes, pin["object_format"], pin["elf_machine"])
    if (not set(names) <= inventory["defined"]
            or not inventory["undefined"] <= {
                "abort", "calloc", "free", "malloc", "memcpy", "memmove", "memset"}):
        raise ValueError("Direct object import/export inventory differs")
    source_identity = receipt.get("source_identity")
    if not isinstance(source_identity, dict) or not source_identity:
        raise ValueError("Direct compiler source identities are absent")
    for name, digest in source_identity.items():
        relative = Path(name)
        if (relative.is_absolute() or ".." in relative.parts
                or relative.as_posix() != name or not isinstance(digest, str)
                or re.fullmatch(r"[0-9a-f]{64}", digest) is None):
            raise ValueError("Noncanonical compiler source identity")
        path = root / "hepta" / relative
        if (path.is_symlink() or path.resolve(strict=True) != path
                or sha256(path.read_bytes()) != digest):
            raise ValueError("Direct compiler source identity differs")
    for input_path, captured_bytes in inputs:
        if input_path.is_symlink() or input_path.read_bytes() != captured_bytes:
            raise ValueError("HIA source or dependency changed during direct target build")
    if (DIRECT_TARGET_LOCK.read_bytes() != pin_raw
            or Path(__file__).read_bytes() != helper_raw
            or composition_path.read_bytes() != composition_raw):
        raise ValueError("Direct target build contract changed during emission")
    _, compiler_after = _direct_target_checkout(pin, root)
    if compiler_after != compiler_before or output.read_bytes() != object_bytes:
        raise ValueError("Direct target compiler or artifact changed during emission")
    receipt["chain_migration"] = {
        "toolchain_repository": pin["repository"], "toolchain_revision": pin["revision"],
        "toolchain_tree": pin["tree"], "source_sha256": sha256(inputs[0][1]),
        "composed_source_sha256": sha256(raw), "core_sha256": checked.sha256,
        "inputs": [{"path": path.relative_to(HIA_ROOT).as_posix(),
                    "sha256": sha256(value)} for path, value in inputs],
        "backend": pin["backend"], "target": target, "target_lock_sha256": sha256(pin_raw),
        "helper_sha256": sha256(helper_raw),
        "composition_helper_sha256": sha256(composition_raw), "hosted_build_driver": True,
        "external_execution_attempts": attempts,
        "verified_compiler_source_files": len(source_identity),
        "object_symbols": {"defined": sorted(inventory["defined"]),
                           "undefined": sorted(inventory["undefined"])},
        "stock_toolchain_contract_selected": False,
        "native_execution_qualified": False, "self_hosted_compiler": False,
        "whole_chain_native": False,
    }
    return receipt, core
