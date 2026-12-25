"""Disposable local observations; no Python business implementation is linked."""
from pathlib import Path
import argparse
import ctypes
import errno
import fcntl
import json
import os
import stat

from hia.platform.worker_journal_file_aarch64_v1.observe import sealed, PTR, U64
from hia.platform.worker_journal_lock_aarch64_v1.observe import Calls as JournalCalls
from .contract import identity, save
from .contract import require
from hia.platform.worker_task_lock.cases import CASES, MAX


class Calls(JournalCalls):
    def __init__(self, backend, artifact, task):
        self.backend, self.artifact, self.task = backend, identity(artifact), task
        self.fd = sealed(Path(artifact).read_bytes(), "trnm-task-lock-" + backend)
        self.base, self.maps = None, []
        self.library = ctypes.CDLL("/proc/self/fd/" + str(self.fd))
        prefix = "trnm_worker_task_lock_" if backend == "native" else "trnm_original_task_lock_"
        for name, parameters in (("acquire", [PTR, U64, U64, PTR, PTR]),
                                 ("snapshot", [PTR, PTR]), ("release", [PTR])):
            call = getattr(self.library, prefix + name + "_v1")
            call.argtypes, call.restype = parameters, U64
            setattr(self, name, call)
        self.try_lock_path = lambda path, size, output, acquired: self.acquire(path, size, self.task, output, acquired)


def tree(root):
    root = os.fsencode(root)
    rows = []
    def visit(parent, prefix):
        for name in sorted(os.listdir(parent)):
            path = parent + b"/" + name
            relative = prefix + name
            metadata = os.lstat(path)
            row = {"path_hex": relative.hex(), "mode": metadata.st_mode, "uid": metadata.st_uid,
                   "gid": metadata.st_gid, "nlink": metadata.st_nlink, "dev": metadata.st_dev,
                   "ino": metadata.st_ino}
            if stat.S_ISLNK(metadata.st_mode):
                row.update(kind="symlink", target_hex=os.readlink(path).hex())
            elif stat.S_ISDIR(metadata.st_mode):
                row.update(kind="directory")
            elif stat.S_ISREG(metadata.st_mode):
                with open(path, "rb") as stream:
                    raw = stream.read()
                row.update(kind="file", size=len(raw), content_hex=raw.hex())
            else:
                raise ValueError("Unexpected fixture object")
            rows.append(row)
            if row["kind"] == "directory":
                visit(path, relative + b"/")
    visit(root, b"")
    return sorted(rows, key=lambda row: row["path_hex"])


def comparable_tree(rows):
    return [{key: value for key, value in row.items() if key not in ("dev", "ino")} for row in rows]


def prepare(row):
    sidecar = bytes.fromhex(row["sidecar_hex"])
    setup = row["setup"]
    if setup == "empty":
        return
    def file(path, raw=b"retained lock bytes\n", mode=0o600):
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
        try:
            require(os.write(fd, raw) == len(raw), "Fixture write was incomplete")
        finally:
            os.close(fd)
    if setup == "existing":
        file(sidecar)
    elif setup == "parent-file":
        file(b"blocked")
    elif setup == "parent-symlink-directory":
        os.mkdir(b"target")
        os.symlink(b"target", b"link")
    elif setup == "parent-symlink-file":
        file(b"target")
        os.symlink(b"target", b"link")
    elif setup == "parent-dangling":
        os.symlink(b"absent", b"link")
    elif setup == "parent-loop":
        os.symlink(b"link", b"link")
    elif setup == "leaf-directory":
        os.mkdir(sidecar)
    elif setup == "leaf-symlink":
        file(b"target")
        os.symlink(b"target", sidecar)
    elif setup == "leaf-hardlink":
        file(b"target")
        os.link(b"target", sidecar)
    elif setup == "leaf-writable":
        file(sidecar)
        os.chmod(sidecar, 0o666)
    elif setup == "ack-directory":
        os.mkdir(b"acks")
    elif setup == "ack-symlink":
        os.symlink(b"absent-ack", b"acks")
    else:
        raise ValueError("Unknown ordinary scenario")


def observe(backend, artifact, directory, name):
    row, = [row for row in CASES if row["name"] == name]
    directory = Path(directory).absolute()
    os.chdir(directory)
    os.umask(row["umask"])
    prepare(row)
    before = tree(directory)
    calls = Calls(backend, artifact, row["task"])
    ack, sidecar = bytes.fromhex(row["ack_hex"]), bytes.fromhex(row["sidecar_hex"])
    owner, first = calls.construct("try", ack)
    require(first["status"] == row["expected"], "Original/native task status differs from ordinary case: " + name)
    operations = [first]
    observations, lifetime = [], {}
    if owner is not None:
        first_snapshot = calls.observe(owner, directory)
        observations.append(first_snapshot)
        require(first_snapshot["words"][2] == len(sidecar), "Task path representation length changed")
        descriptor = first_snapshot["words"][1]
        duplicate = os.dup(descriptor)
        contender = os.open(sidecar, os.O_RDWR | os.O_CLOEXEC)
        try:
            try:
                fcntl.flock(contender, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as error:
                require(error.errno in (errno.EAGAIN, errno.EWOULDBLOCK), "Unexpected live contention errno")
            else:
                raise ValueError("Live task owner did not retain its lock")
            busy_owner, busy = calls.construct("try", ack)
            require(busy_owner is None and busy["status"] == 0 and busy["acquired"] == 0,
                    "Same task nonblocking acquisition did not report busy")
            operations.append(busy)
            operations.append(calls.drop(owner, descriptor))
            require(fcntl.fcntl(duplicate, fcntl.F_GETFD) >= 0, "Retained duplicate was closed")
            fcntl.flock(contender, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(contender, fcntl.LOCK_UN)
            next_owner, again = calls.construct("try", ack)
            require(next_owner is not None and again["acquired"] == 1, "Released task could not be reacquired")
            operations.append(again)
            second_snapshot = calls.observe(next_owner, directory)
            observations.append(second_snapshot)
            require(first_snapshot["words"][3:5] == second_snapshot["words"][3:5],
                    "Task sidecar inode changed across normal release")
            operations.append(calls.drop(next_owner, second_snapshot["words"][1]))
            lifetime = {"live_contender_busy": True, "same_task_busy": True,
                        "retained_dup_explicit_unlock": True, "reacquired_with_dup_live": True,
                        "stable_inode": True, "owned_fds_closed": True}
        finally:
            os.close(contender)
            os.close(duplicate)
    else:
        require(first["status"] != 0 and first["acquired"] == MAX, "Unexpected absent original/native owner")
    calls.close()
    after = tree(directory)
    return {"schema": "trnm.worker-task-lock-observation.v1", "status": "PASS", "backend": backend,
            "case": row, "artifact": identity(artifact), "before": before, "after": after,
            "operations": operations, "snapshots": observations, "lifetime": lifetime}


def comparable(result):
    return {"case": result["case"], "before": comparable_tree(result["before"]),
            "after": comparable_tree(result["after"]), "lifetime": result["lifetime"],
            "operations": [{key: value for key, value in row.items()
                            if key in ("action", "path_hex", "status", "acquired", "owner_present",
                                       "input_unchanged", "actual_fd_closed")}
                           for row in result["operations"]],
            "snapshots": [{"words": [value for i, value in enumerate(row["words"]) if i not in (1, 3, 4)],
                           "flags": row["flags"], "fd_flags": row["fd_flags"],
                           "resolved_private_path_hex": row["resolved_private_path_hex"]}
                          for row in result["snapshots"]]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("native", "original"), required=True)
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--directory", required=True)
    parser.add_argument("--case", required=True)
    args = parser.parse_args()
    print(json.dumps(observe(args.backend, Path(args.artifact).absolute(), args.directory, args.case), sort_keys=True))
