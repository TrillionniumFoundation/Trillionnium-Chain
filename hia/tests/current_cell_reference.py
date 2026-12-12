"""Explicit current Cell/reference source admission, separate from old evidence.

This binds source inputs only. Existing producers still own real compiler,
feature, extraction, artifact, ABI and complete-corpus checks.
"""
from functools import wraps
import hashlib
from pathlib import Path
import subprocess

from hia.platform.worker_journal_next_task import dependency_profile
from hia.tools import current_rust_reference

SCHEMA = "trnm.hia.current-cell-rust-reference.v1"
CURRENT_RUST_TREE = "855dc7eaf692071502add9ae71e8696d6a53cdc9"
CURRENT_LOCK_SHA256 = dependency_profile.LOCKS["trillionnium/Cargo.lock"]["sha256"]
HISTORICAL_RUST_TREE = "738781c06b435f19267409b39bbda6eefcc90ca3"
HISTORICAL_LOCK_SHA256 = "6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f"
HISTORICAL_COMMIT = "5486e16b5b8c13e6c5fdfe13cb450a2365714fa2"
HISTORICAL_LOCK = Path(__file__).with_name("oracles") / "cell_rust_5486_legacy_v1.Cargo.lock"
HISTORICAL_DEPS = ("serde 1.0.229", "serde_json 1.0.149")
CURRENT_DEPS = ("serde 1.0.230", "serde_json 1.0.157")


def historical_lock():
    """Read the exact old graph only for historical projection controls."""
    if HISTORICAL_LOCK.is_symlink() or not HISTORICAL_LOCK.is_file():
        raise ValueError("Historical Cell lock fixture must remain a regular file")
    raw = HISTORICAL_LOCK.read_bytes()
    if hashlib.sha256(raw).hexdigest() != HISTORICAL_LOCK_SHA256:
        raise ValueError("Historical Cell lock fixture changed")
    return raw


def current_workspace(repository):
    """Do not select a historical tree or accept dirty current Rust bytes."""
    root = Path(repository).absolute()
    if root.resolve(strict=True) != root:
        raise ValueError("Direct current Cell workspace required")
    result = subprocess.run(
        ["git", "--no-replace-objects", "-C", str(root), "rev-parse", "HEAD:trillionnium"],
        check=True, capture_output=True, timeout=30,
    )
    if result.stdout.decode().strip() != CURRENT_RUST_TREE:
        raise ValueError("Current Cell Rust workspace tree differs")
    subprocess.run(
        ["git", "--no-replace-objects", "-C", str(root),
         "diff", "--quiet", "HEAD", "--", "trillionnium"],
        check=True, capture_output=True, timeout=30,
    )
    return dependency_profile.require_current_locks(root)


def capture(repository, *, readers):
    """Capture source admission without claiming linked Serde feature evidence."""
    current_workspace(repository)
    value = current_rust_reference.capture(
        repository, readers=(Path(__file__), *readers),
    )
    # This shared record is also used by std-only and SQLite-only projections.
    # Their existing producer records, not this source identity, own the actual
    # emitted dependency/feature observations.
    return {
        "schema": SCHEMA,
        "rust_subtree": CURRENT_RUST_TREE,
        "lock_profile": value["lock_profile"],
        "source_inputs": value["source_inputs"],
        "source_set_sha256": value["source_set_sha256"],
        "compiled_features_attested": False,
        "native_or_production_qualification_granted": False,
    }


def require_record(record, repository, *, readers):
    current = capture(repository, readers=readers)
    if current_rust_reference.canonical(record) != current_rust_reference.canonical(current):
        raise ValueError("Current Cell source reference differs")
    return current


def admitted(function):
    """Keep existing producer checks and add current-source checks on both sides."""
    @wraps(function)
    def checked(*args, **kwargs):
        repository = function.__globals__["ROOT"]
        readers = (Path(function.__code__.co_filename),)
        record = capture(repository, readers=readers)
        result = function(*args, **kwargs)
        require_record(record, repository, readers=readers)
        return result
    return checked


def source_profile():
    profile = dependency_profile.profile()
    return {
        "schema": "trnm.hia.current-cell-source-profile.v1",
        "rust_subtree": CURRENT_RUST_TREE,
        "lock_profile": {key: value for key, value in profile.items()
                         if key != "serde_json_features"},
        "historical_results_requalified": False,
        "compiled_features_attested": False,
    }


def require_source_profile(bundle, *, schema):
    if not isinstance(bundle, dict) or bundle.get("schema") != schema:
        raise ValueError("Current Cell source bundle namespace differs")
    if current_rust_reference.canonical(bundle.get("current_profile")) != \
            current_rust_reference.canonical(source_profile()):
        raise ValueError("Current Cell source bundle profile differs")
