"""Read the authenticated Cargo snapshot from the existing original Worker tree.

The active workspace lock is recorded separately. It is never substituted for
the historical graph, and missing Git objects are hard qualification failures.
"""
from hashlib import sha256
from pathlib import Path
import os
import subprocess

ROOT = Path(__file__).resolve().parents[2]
RUST_TREE = "738781c06b435f19267409b39bbda6eefcc90ca3"
LOCK_SHA256 = "6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f"
MAIN_SHA256 = "479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d"


def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def validate_original_worker_pair(lock, main):
    if sha256(lock).hexdigest() != LOCK_SHA256 or sha256(main).hexdigest() != MAIN_SHA256:
        raise ValueError("Frozen original Worker lock/main source differs")
    return lock


def _git_blob(root, relative):
    root = Path(root).absolute()
    if not root.is_dir() or any(path.is_symlink() for path in (root, *root.parents)):
        raise ValueError("Original Worker repository is missing or aliased")
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
                 "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_REPLACE_REF_BASE"):
        if os.environ.get(name):
            raise ValueError("Unbound original Git input: " + name)
    result = subprocess.run(["git", "--no-replace-objects", "show", RUST_TREE + ":" + relative],
                            cwd=root, capture_output=True, timeout=30, check=False)
    if result.returncode:
        raise ValueError("Pinned original Worker Git object is unavailable: " + relative)
    return result.stdout


def read_original_worker_lock(root=ROOT):
    return validate_original_worker_pair(
        _git_blob(root, "Cargo.lock"),
        _git_blob(root, "crates/trnm-worker-agent/src/main.rs"),
    )


def original_worker_lock_binding(root=ROOT):
    raw = read_original_worker_lock(root)
    active = Path(root) / "trillionnium/Cargo.lock"
    if (not active.is_file() or active.stat().st_nlink != 1
            or any(path.is_symlink() for path in (active, *active.parents))):
        raise ValueError("Active Worker lock is missing or aliased")
    return {"frozen_rust_tree": RUST_TREE, "frozen_lock": identity(raw),
            "frozen_main_sha256": MAIN_SHA256, "active_lock": identity(active.read_bytes()),
            "reader": identity(Path(__file__).read_bytes()),
            "missing_original_is_failure": True, "active_graph_substituted": False}
