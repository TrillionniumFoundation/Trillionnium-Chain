"""Strict whole-byte source recovery for the ordinary shell-classifier cut."""
from hashlib import sha256
import json
from pathlib import Path
import stat

INVERSE_PATH = "hia/platform/worker_shell_program_v1/source_inverse.json"
INVERSE_IDENTITY = {'bytes': 13885, 'sha256': 'cf575bd55bae59a586268a21e6607760797d7d0b326aa108a7c66c1387ed1287'}
MAIN_PATH = 'trillionnium/crates/trnm-worker-agent/src/main.rs'

def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}

def regular(path):
    path = Path(path).absolute()
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError("Shell classifier source is aliased")
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("Shell classifier source is not one regular file")
    raw = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    if any(getattr(after, key) != getattr(before, key) for key in fields):
        raise ValueError("Shell classifier source changed during read")
    return raw

def contract(root):
    raw = regular(Path(root) / INVERSE_PATH)
    if identity(raw) != INVERSE_IDENTITY:
        raise ValueError("Shell classifier inverse identity differs")
    result = json.loads(raw)
    if result["schema"] != "trnm.worker-shell-program.source-inverse.v1":
        raise ValueError("Shell classifier inverse schema differs")
    return result

def recover_source(root, relative, raw):
    item = contract(root)["sources"][relative]
    if identity(raw) != item["candidate"]:
        raise ValueError("Shell classifier current source differs")
    recovered = raw
    for region in reversed(item["regions"]):
        old = region["candidate"].encode()
        if recovered.count(old) != 1:
            raise ValueError("Shell classifier inverse region differs")
        recovered = recovered.replace(old, region["parent"].encode(), 1)
    if identity(recovered) != item["parent"]:
        raise ValueError("Shell classifier complete parent differs")
    return recovered

def read_original_main(root):
    root = Path(root)
    return recover_source(root, MAIN_PATH, regular(root / MAIN_PATH))
