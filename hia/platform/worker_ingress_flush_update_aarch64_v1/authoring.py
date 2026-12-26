"""Explicit ARM authoring admission for the unchanged ingress update program.

The stock Linux x64 admission remains unchanged. This build-only view executes
the original authoring implementation with one explicit compiler-admission
call replaced. It requires the separately locked ARM compiler and compares the
whole generated HIA and full original authoring receipt through the original
current-authoring validator.
"""
from pathlib import Path
import hashlib
import importlib
import json
import stat
import sys
from types import FunctionType

ROOT = Path(__file__).resolve().parents[3]
AUTHOR = "hia/platform/worker_ingress_flush_update/authoring/generate_update.py"
CURRENT = "hia/platform/worker_profiles_successor_v5/ingress_flush_update.py"
AUTHOR_PIN = {"bytes": 26768, "sha256": "bea7ab694804d80644c2bb7d880fe0ec318b0d186a9534b4253285193d3094a7"}
CURRENT_PIN = {"bytes": 15434, "sha256": "98ce61f2fe66c72225a50a224e1ec0816f09ae3b9198eacfea027cd55e994200"}
TARGET = "aarch64-unknown-linux-gnu"


def need(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path):
    path = Path(path)
    before = path.lstat()
    need(path.is_absolute() and path.resolve() == path
         and stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
         "Canonical independent source required")
    raw = path.read_bytes()
    after = path.lstat()
    need(all(getattr(before, key) == getattr(after, key)
             for key in ("st_dev", "st_ino", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns")),
         "Source changed during whole read")
    return raw


def admit(compiler):
    compiler = Path(compiler).resolve(strict=True)
    original_paths = list(sys.path)
    try:
        sys.path.insert(0, str(compiler))
        sys.path.insert(0, str(ROOT / "hia/tools"))
        api = importlib.import_module("direct_target")
        need(Path(api.__file__).resolve() == ROOT / "hia/tools/direct_target.py"
             and api.HIA_ROOT == ROOT / "hia", "Actual shared ARM API origin")
        pin, lock = api._direct_target_contract(TARGET)
        compiler_root, state = api._direct_target_checkout(pin, compiler)
        composition = ROOT / "hia/tools/toolchain.py"
        need(Path(api._stock_toolchain.__file__).resolve() == composition
             and api._stock_toolchain.HIA_ROOT == ROOT / "hia"
             and identity(read(composition)) == {
                 "bytes": pin["composition_helper_bytes"],
                 "sha256": pin["composition_helper_sha256"]},
             "Complete original composition helper from the direct target lock")
        raw = read(ROOT / AUTHOR)
        need(identity(raw) == AUTHOR_PIN, "Complete original authoring implementation")
        current_raw = read(ROOT / CURRENT)
        need(identity(current_raw) == CURRENT_PIN, "Complete original current-authoring validator")
        before, after = "    pinned_toolchain()\n", "    require_explicit_arm_compiler()\n"
        text = raw.decode()
        need(text.count(before) == 1 and after not in text, "One explicit authoring admission call")
        view = text.replace(before, after)
        need(view.replace(after, before) == text, "Whole authoring view inverse")
        def check_compiler():
            actual, current_state = api._direct_target_checkout(pin, compiler)
            need(actual == compiler_root and current_state == state
                 and api.DIRECT_TARGET_LOCK.read_bytes() == lock,
                 "Fixed ARM compiler and separate target lock remain unchanged")
        scope = {"__name__": "trnm_ingress_flush_update_explicit_arm_authoring",
                 "__file__": str(ROOT / AUTHOR),
                 "__package__": "hia.platform.worker_ingress_flush_update.authoring",
                 "require_explicit_arm_compiler": check_compiler}
        exec(compile(view, str(ROOT / AUTHOR), "exec"), scope)
        current = importlib.import_module("hia.platform.worker_profiles_successor_v5.ingress_flush_update")
        need(Path(current.__file__).resolve() == ROOT / CURRENT, "Original current-authoring module origin")
        current_scope = dict(vars(current), generate=scope["generate"])
        selected = FunctionType(current._current_authoring.__code__, current_scope,
                                current._current_authoring.__name__,
                                current._current_authoring.__defaults__,
                                current._current_authoring.__closure__)
        current_scope["_current_authoring"] = selected
        collect = FunctionType(current.sources.__code__, current_scope, current.sources.__name__,
                               current.sources.__defaults__, current.sources.__closure__)
        metadata, proof = selected()
        sources = collect()
        need(selected() == (metadata, proof), "Complete authoring proof reproducibility")
        check_compiler()
        need(read(ROOT / AUTHOR) == raw and read(ROOT / CURRENT) == current_raw,
             "Original authoring and validator source intervals")
        return api, {
            "schema": "trnm.ingress-flush-update.explicit-arm-authoring.v1",
            "original_authoring": AUTHOR_PIN, "original_current_validator": CURRENT_PIN,
            "view": identity(view.encode()), "exact_inverse": {"before": before, "after": after, "count": 1},
            "compiler": str(compiler_root), "compiler_state": state,
            "direct_target_lock": identity(lock), "target": TARGET,
            "original_current_authoring_proof": proof, "metadata": metadata,
            "sources": sources, "original_x64_admission_executed": False,
            "original_source_or_global_module_modified": False,
            "native_emission_executed": False,
        }
    finally:
        sys.path[:] = original_paths
