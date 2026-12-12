"""Bind current Rust reference evidence to exact locks, features and reader bytes.

This is evidence admission only.  It does not qualify a native implementation,
reuse historical results, or change any runtime authority.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from hia.platform.worker_journal_next_task import dependency_profile


SCHEMA = "trnm.hia-current-rust-reference.v1"
SELF = "hia/tools/current_rust_reference.py"
PROFILE = "hia/platform/worker_journal_next_task/dependency_profile.py"
DEFAULT_FEATURES = (("default", "std"),)
ORACLE_FEATURES = (("default", "std"), ("arbitrary_precision", "default", "std"))


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode()


def capture(repository, *, readers, features=DEFAULT_FEATURES):
    """Observe the current inputs; callers retain and independently recheck them."""
    root = Path(repository).absolute()
    if root.resolve(strict=True) != root or not root.is_dir():
        raise ValueError("Direct current reference repository required")
    if features not in (DEFAULT_FEATURES, ORACLE_FEATURES):
        raise ValueError("Exact current serde_json feature profiles required")
    if Path(__file__).resolve(strict=True) != root / SELF \
            or Path(dependency_profile.__file__).resolve(strict=True) != root / PROFILE:
        raise ValueError("Current reference helper was imported from another source")
    profile = dependency_profile.require_current_locks(root)
    # A lock profile is common to both Oracle feature configurations.  Keep
    # actual selected features explicit instead of labelling arbitrary_precision
    # as the Worker's default/std artifact profile.
    lock_profile = {key: value for key, value in profile.items()
                    if key != "serde_json_features"}
    names = {SELF, PROFILE, *dependency_profile.LOCKS}
    if not isinstance(readers, tuple) or not readers:
        raise ValueError("Exact current reader source roster required")
    for reader in readers:
        path = Path(reader).absolute()
        if path.resolve(strict=True) != path or not path.is_relative_to(root):
            raise ValueError("Current reader is not a direct repository source")
        names.add(path.relative_to(root).as_posix())
    inputs = {}
    for name in sorted(names):
        path = root / name
        if path.resolve(strict=True) != path or path.is_symlink() or not path.is_file():
            raise ValueError("Current reference input is not a direct regular file: " + name)
        raw = path.read_bytes()
        inputs[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    if any(inputs[name] != expected for name, expected in dependency_profile.LOCKS.items()):
        raise ValueError("Current reference lock changed during observation")
    return {"schema": SCHEMA, "lock_profile": lock_profile,
            "serde_json_feature_profiles": [list(row) for row in features],
            "source_inputs": inputs,
            "source_set_sha256": hashlib.sha256(canonical(inputs)).hexdigest()}


def require_record(record, repository, *, readers, features=DEFAULT_FEATURES):
    """Reject absent, historical or changed reference evidence without fallback."""
    current = capture(repository, readers=readers, features=features)
    if canonical(record) != canonical(current):
        raise ValueError("Exact current Rust reference evidence differs")
    return current
