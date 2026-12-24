"""Finite complete TaskExecutionLock owner and immutable journal composition."""
from pathlib import Path
import hashlib
from hia.platform.worker_journal_lock import contract as lock_contract
from hia.platform.worker_journal_write.contract import elf

HERE = Path(__file__).resolve().parent
REQUEST = b"WTLOBJ01"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
LOCK_SHA256 = "9b203eaccfdbbd4e60bca40043b0bbf5eeca68b523819c46dd5bdcd07ede79c1"
ORIGINAL_SHA256 = "479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d"
PUBLIC = ("trnm_worker_task_lock_acquire_v1", "trnm_worker_task_lock_release_v1",
          "trnm_worker_task_lock_snapshot_v1")
PATH_SOURCE = "hia/src/worker_agent/task_lock_path.hepta"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def lock_image(raw):
    require(lock_contract.IMAGE_SHA256 == LOCK_SHA256 and digest(raw) == LOCK_SHA256,
            "Immutable journal lock dependency changed")
    return lock_contract.inspect_image(raw)


def offsets():
    return "".join(f".set wtl_{name},wtl_lock_image+{offset}\n"
                   for name, offset in lock_contract.ENTRIES.items())


def image_holes(raw):
    header, sections, _, _ = elf(raw)
    require(header[1] == 1, "Expected a native platform relocatable object")
    result = []
    for name, size, start in ((".wtl_lock_rx", 16384, 0), (".wtl_lock_rw", 4096, 16384)):
        section = sections[name]
        require(section["bytes"] == size and section["offset"] % 8 == 0,
                "Immutable journal image object extent changed")
        result.append((section["offset"], size, start))
    return result
