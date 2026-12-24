"""Qualify the entry-ready classical authentication owner on one current graph.

The historical pre-bridge qualifier remains unchanged. This successor compares
actual default and selected native binaries on the same current Cargo.lock;
it neither substitutes a current binary for the historical original nor
claims that a different historical dependency graph is identical.
"""
from __future__ import annotations
import os
from pathlib import Path
import stat
import subprocess

from hia.platform.node_authenticated_ingress import qualify as legacy
from hia.platform.node_authenticated_ingress.ready_build_v1 import (
    NAMES, NATIVE, ROOT,
)

MODULE = "hia/platform/node_authenticated_ingress/"
READY_MANIFEST = NATIVE + "entry_ready_v1_manifest.json"
CURRENT_QUALIFIER = MODULE + "ready_ci.py"
CURRENT_SUPPORT = MODULE + "ready_current_support.py"
SOURCE_ROOTS = {"trillionnium", "config", "formal", "hia", "docs", "scripts", ".cargo"}
# The actual current distributed source inventory embeds exactly these four
# repository-root files. Do not open the source copy to arbitrary root files.
ROOT_SOURCE_FILES = frozenset({"AGENTS.md", "PROJECT_BOUNDARY.json", "PROJECT_ID", "rust-toolchain.toml"})
EXCLUDED = {"target", "__pycache__", ".pytest_cache", ".git"}
READY_FILES = tuple(NATIVE + name + "_ready_v1.elf" for name in NAMES)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exact_current_copy(repository: Path, destination: Path, ready: dict):
    """Copy explicit current regular Git inputs; retain sparse omission roster.

    Actual Cargo compilation is mandatory: absent referenced files cannot be
    substituted by historical inputs or accepted through this manifest.
    """
    raw = subprocess.check_output(
        ["git", "-C", str(repository), "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    )
    names = {os.fsdecode(p) for p in raw.split(b"\0") if p}
    required = set(ready["source_inputs"]) | set(READY_FILES) | ROOT_SOURCE_FILES | {
        READY_MANIFEST, CURRENT_QUALIFIER, CURRENT_SUPPORT, legacy.REFERENCE, legacy.INGRESS,
        "scripts/ci/native_all_features_profiles.sh",
        "trillionnium/Cargo.lock", "trillionnium/Cargo.toml",
    }
    names.update(required)
    destination.mkdir(mode=0o700)
    rows, missing = {}, []
    for name in sorted(names):
        relative = Path(name)
        require(not relative.is_absolute() and ".." not in relative.parts, "invalid source path")
        if (not relative.parts
                or (relative.parts[0] not in SOURCE_ROOTS and name not in ROOT_SOURCE_FILES)
                or any(part in EXCLUDED for part in relative.parts)):
            continue
        source = repository / relative
        try:
            metadata = source.lstat()
        except FileNotFoundError:
            require(name not in required, "missing required current source: " + name)
            missing.append(name)
            continue
        require(stat.S_ISREG(metadata.st_mode) and not source.is_symlink(),
                "nonregular current source: " + name)
        require(source.resolve(strict=True).is_relative_to(repository), "source escapes current tree")
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        data = source.read_bytes()
        with target.open("xb") as f:
            f.write(data)
        target.chmod(stat.S_IMODE(metadata.st_mode))
        rows[name] = legacy.identity(data)
    require(required <= set(rows), "current ready source closure not copied")
    for name, observed in ready["source_inputs"].items():
        require(rows[name] == observed, "actual producer source differs: " + name)
    return rows, missing


def verify_ready_publication(repository: Path, actual: Path, ready: dict):
    require(ready["schema"] == "trnm.node-authenticated-ingress-entry-ready-v1"
            and ready["status"] == "EMITTED_NOT_NODE_QUALIFIED"
            and ready["original_build_status"] == "PASS"
            and ready["original_complete_elf_reconstructable"] is True
            and ready["production_activation"] is False
            and ready["entry_marker"] == legacy.identity(b"R"),
            "unexpected actual current ready producer")
    require((repository / READY_MANIFEST).read_bytes() == (actual / "manifest.json").read_bytes(),
            "current ready manifest differs from actual producer")
    for name in NAMES:
        old = legacy.regular(repository, NATIVE + name + ".elf")
        current = legacy.regular(repository, NATIVE + name + "_ready_v1.elf")
        rebuilt = actual / (name + "_ready_v1.elf")
        require(legacy.file_identity(old) == ready["images"][name]["original"]
                and legacy.file_identity(current) == ready["images"][name]["ready"]
                and current.read_bytes() == rebuilt.read_bytes(),
                "current ready machine publication differs: " + name)


def exact_hook(tree: Path, reference: Path | None = None):
    ingress = tree / legacy.INGRESS
    hook = reference or tree / legacy.REFERENCE
    before = ingress.read_bytes()
    require(b"mod hia_node_ingress_reference" not in before, "reference hook already present")
    target = ingress.parent / legacy.HOOK_NAME
    with target.open("xb") as stream:
        stream.write(hook.read_bytes())
    ingress.write_bytes(before + legacy.HOOK)
    return {"ingress_before": legacy.identity(before),
            "ingress_after": legacy.file_identity(ingress),
            "reference_hook": legacy.file_identity(target)}


def expect_rejection(label, action, expected):
    try:
        action()
    except ValueError as error:
        require(expected in str(error), "wrong integrity refusal: " + label)
        return {"name": label, "result": "REFUSED", "reason": str(error)}
    raise ValueError("integrity mutation accepted: " + label)


def verify_workers(profile, receipt, ready_size, *, require_worker=False):
    workers = receipt["actual_native_workers"]
    if profile != "native":
        require(not workers, "unselected owner unexpectedly invoked selected native verifier")
    else:
        require(all(row["image_bytes"] == ready_size for row in workers),
                "actual selected owner used a non-ready image")
        if require_worker:
            require(bool(workers), "actual selected owner did not execute ready image")
