"""Checked current registration for the finite four-branch source composition."""
from pathlib import Path
import hashlib
import os
import stat
import types

ROOT = Path(__file__).resolve().parents[2]
MODULE = "hia/tools/worker_followup_combined_migration_v1.py"
HISTORY = "hia/platform/worker_followup_combined_profile_source_v1/source_history.py"
HISTORY_IDENTITY = {'bytes': 84567, 'sha256': '315f9fda21d9ab2355654298b947fcd35d71c9e1f79dbbc0ee98cc80629fe5c5'}
STATE_FIELDS = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid",
                "st_gid", "st_size", "st_mtime_ns", "st_ctime_ns")
LOADED = Path(__file__).read_bytes()


def _reader(root):
    root = Path(root)
    if not root.is_absolute() or root.resolve(strict=True) != root:
        raise ValueError("combined migration: canonical root required")
    path = root / HISTORY
    first = path.lstat()
    state = lambda value: tuple(getattr(value, field) for field in STATE_FIELDS)
    if (path.resolve(strict=True) != path or not stat.S_ISREG(first.st_mode)
            or first.st_nlink != 1 or stat.S_IMODE(first.st_mode) != 0o644
            or first.st_size != HISTORY_IDENTITY["bytes"]):
        raise ValueError("combined migration: source-history file shape differs")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        if state(os.fstat(fd)) != state(first):
            raise ValueError("combined migration: history changed before open")
        raw = b""
        while len(raw) <= first.st_size:
            block = os.read(fd, min(1 << 20, first.st_size + 1 - len(raw)))
            if not block:
                break
            raw += block
        if ({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} != HISTORY_IDENTITY
                or state(os.fstat(fd)) != state(first)
                or state(path.lstat()) != state(first)):
            raise ValueError("combined migration: complete history identity differs")
        module = types.ModuleType("_trnm_verified_worker_followup_history_v1")
        module.__file__ = str(path)
        exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
        if (module.ROOT != root or module.LOADED != raw
                or state(os.fstat(fd)) != state(first)
                or state(path.lstat()) != state(first)):
            raise ValueError("combined migration: loaded source interval differs")
        return module, state(first)
    finally:
        os.close(fd)


def validate_relation(root=ROOT, extra=None):
    root = Path(root)
    module, before = _reader(root)
    result = module.validate_registration(root, extra)
    path = root / HISTORY
    after = tuple(getattr(path.lstat(), field) for field in STATE_FIELDS)
    if before != after or path.read_bytes() != module.LOADED:
        raise ValueError("combined migration: full history execution interval changed")
    return result


def verify_existing(root, head):
    root = Path(root)
    module, before = _reader(root)
    tree = module.commit(root, head, clean=True)
    result = module.validate_registration(root)
    with module.Capture(root) as held:
        for name in result["sources"]:
            held.take(name)
        if module.encoded(held.portable()) != module.encoded(result["sources"]):
            raise ValueError("combined migration: complete current source interval changed")
        module.committed_files(root, head, held)
    if module.commit(root, head, clean=True) != tree:
        raise ValueError("combined migration: current tree changed")
    after = tuple(getattr((root / HISTORY).lstat(), field) for field in STATE_FIELDS)
    if before != after or (root / HISTORY).read_bytes() != module.LOADED:
        raise ValueError("combined migration: full history execution interval changed")
    return {**result, "head": head, "tree": tree, "committed_source_verified": True}
