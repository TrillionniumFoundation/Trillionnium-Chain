"""Real private-directory observations of complete original/native lock helpers."""
from pathlib import Path
import argparse
import ctypes
import errno
import fcntl
import json
import os
import stat
import time

from hia.platform.worker_journal_file_aarch64_v1.observe import LIBC, PTR, U64, sealed
from hia.platform.worker_journal_lock_aarch64_v1 import contract
from hia.platform.worker_journal_lock.original import digest, identity, require, save

SENTINEL = 0x7162538495a6b7c8
MAX64 = (1 << 64) - 1
PATH_CASES = (
    "new", "nested", "existing", "raw-bytes", "dot-relative", "repeat-separator",
    "parent-dotdot", "trailing-slash", "trailing-dot", "empty", "dot", "dotdot",
    "nul-leaf", "nul-parent", "nul-before-dotdot", "parent-file",
    "parent-file-intermediate", "parent-symlink-directory", "parent-symlink-nested",
    "parent-symlink-file", "parent-dangling", "parent-loop", "leaf-directory",
    "leaf-symlink", "leaf-hardlink", "leaf-writable", "overlong-leaf",
    "umask-077", "umask-002", "parent-mode",
)
SCENARIOS = tuple(kind + "-" + case for kind in ("try", "snapshot") for case in PATH_CASES) + (
    "try-contention", "snapshot-contention", "snapshot-destination-directory",
    "snapshot-destination-symlink", "try-independent-owners", "snapshot-independent-owners",
)


class Calls:
    def __init__(self, backend, artifact):
        self.backend = backend
        self.artifact = identity(artifact)
        raw = Path(artifact).read_bytes()
        self.fd = sealed(raw, "trnm-lock-" + backend)
        self.base = None
        if backend == "native":
            contract.inspect_image(raw)
            self.base = LIBC.mmap(None, len(raw), 3, 2, self.fd, 0)
            require(self.base not in (None, MAX64), "Native image mapping failed")
            require(LIBC.mprotect(self.base, contract.RX_BYTES, 5) == 0, "Native RX mapping failed")
            self.maps = [line for line in Path("/proc/self/maps").read_text().splitlines()
                         if self.base <= int(line.split("-", 1)[0], 16) < self.base + len(raw)]
            require(len(self.maps) == 2 and self.maps[0].split()[1] == "r-xp"
                    and self.maps[1].split()[1] == "rw-p", "Native image permissions differ")
            functions = {name: self.base + offset for name, offset in contract.ENTRIES.items()}
            self.try_lock_path = ctypes.CFUNCTYPE(U64, PTR, U64, PTR, PTR)(functions["try_lock_path"])
            self.lock_snapshot = ctypes.CFUNCTYPE(U64, PTR, U64, PTR)(functions["lock_snapshot"])
            self.snapshot = ctypes.CFUNCTYPE(U64, PTR, PTR)(functions["snapshot"])
            self.release = ctypes.CFUNCTYPE(U64, PTR)(functions["release"])
        else:
            self.library = ctypes.CDLL("/proc/" + str(os.getpid()) + "/fd/" + str(self.fd))
            for name, arguments in (
                ("try_lock_path", [PTR, U64, PTR, PTR]),
                ("lock_snapshot", [PTR, U64, PTR]),
                ("snapshot", [PTR, PTR]), ("release", [PTR]),
            ):
                function = getattr(self.library, "trnm_original_lock_" + name)
                function.argtypes = arguments
                function.restype = U64
                setattr(self, name, function)
            self.maps = []

    def construct(self, kind, path):
        raw = ctypes.create_string_buffer(path, len(path) + 1)
        owner = PTR(SENTINEL)
        acquired = U64(MAX64)
        before = time.monotonic_ns()
        if kind == "try":
            status = int(self.try_lock_path(raw, len(path), ctypes.byref(owner), ctypes.byref(acquired)))
            published = status == 0 and acquired.value == 1
        else:
            status = int(self.lock_snapshot(raw, len(path), ctypes.byref(owner)))
            published = status == 0
        elapsed = time.monotonic_ns() - before
        if status:
            require(owner.value == SENTINEL and acquired.value == MAX64,
                    "Refusal changed constructor output")
        elif not published:
            require(kind == "try" and acquired.value == 0 and owner.value == SENTINEL,
                    "Busy try changed the unpublished owner")
        else:
            require(owner.value not in (None, SENTINEL), "Successful lock published no owner")
        require(raw.raw == path + b"\0", "Constructor changed caller path bytes")
        return (owner.value if published else None), {
            "action": kind, "path_hex": path.hex(), "status": status,
            "acquired": acquired.value, "owner_present": published,
            "owner_output": owner.value, "output_sentinel": SENTINEL,
            "elapsed_ns": elapsed, "input_unchanged": True,
        }

    def observe(self, owner, fixture):
        output = ctypes.create_string_buffer(b"\xa5" * 113, 113)
        status = int(self.snapshot(owner, output))
        require(status == 0 and output.raw[96:] == b"\xa5" * 17, "Snapshot failed or crossed output")
        words = list((U64 * 12).from_buffer_copy(output.raw[:96]))
        require(words[0] == contract.MAGIC, "Observation magic differs")
        fd = words[1]
        live = os.fstat(fd)
        require(words[3:9] == [live.st_dev, live.st_ino, live.st_mode, live.st_nlink,
                               live.st_uid, live.st_size], "Observation differs from actual FD metadata")
        require(words[9:] == [1, 1, 2], "Constructor did not retain the exclusive writable file")
        flags, fdflags = fcntl.fcntl(fd, fcntl.F_GETFL), fcntl.fcntl(fd, fcntl.F_GETFD)
        require(flags & os.O_ACCMODE == os.O_RDWR and flags & os.O_NONBLOCK
                and flags & os.O_NOFOLLOW and fdflags & fcntl.FD_CLOEXEC,
                "Actual descriptor open flags differ")
        linked = os.fsencode(os.readlink("/proc/self/fd/" + str(fd)))
        prefix = os.fsencode(fixture) + b"/"
        require(linked.startswith(prefix), "Returned descriptor escaped private fixture")
        return {"words": words, "flags": flags, "fd_flags": fdflags,
                "actual_fd_metadata": [live.st_dev, live.st_ino, live.st_mode, live.st_nlink,
                                       live.st_uid, live.st_size],
                "resolved_private_path_hex": linked[len(prefix):].hex()}

    def drop(self, owner, fd):
        mapped_before = None
        if self.backend == "native":
            mapped_before = [line for line in Path('/proc/self/maps').read_text().splitlines()
                             if int(line.split('-', 1)[0], 16) <= owner
                             < int(line.split('-', 1)[1].split()[0], 16)]
            require(len(mapped_before) == 1 and mapped_before[0].split()[1] == 'rw-p',
                    'Actual owned file mapping is absent or executable')
        status = int(self.release(owner))
        require(status == 0, "Valid owner release failed")
        try:
            fcntl.fcntl(fd, fcntl.F_GETFD)
        except OSError as error:
            require(error.errno == errno.EBADF, "Unexpected released descriptor result")
        else:
            raise ValueError("Released owner retained a live FD")
        mapped_after = None
        if self.backend == "native":
            mapped_after = [line for line in Path('/proc/self/maps').read_text().splitlines()
                            if int(line.split('-', 1)[0], 16) <= owner
                            < int(line.split('-', 1)[1].split()[0], 16)]
            require(not mapped_after, 'Released native owner mapping remains live')
        return {"action": "release", "status": status, "actual_fd_closed": True,
                "owner": owner, "native_owner_maps_before": mapped_before,
                "native_owner_maps_after": mapped_after}

    def close(self):
        if self.base is not None:
            require(LIBC.munmap(self.base, contract.IMAGE_BYTES) == 0, "Image unmap failed")
            self.base = None
        os.close(self.fd)


def tree(root):
    root = os.fsencode(root)
    result = []
    def descend(directory, prefix=b""):
        with os.scandir(directory) as entries:
            items = sorted(entries, key=lambda entry: entry.name)
        for entry in items:
            name = prefix + entry.name
            meta = entry.stat(follow_symlinks=False)
            row = {"path_hex": name.hex(), "mode": stat.S_IMODE(meta.st_mode),
                   "uid": meta.st_uid, "nlink": meta.st_nlink}
            if stat.S_ISDIR(meta.st_mode):
                row["kind"] = "directory"
                result.append(row)
                descend(entry.path, name + b"/")
            elif stat.S_ISLNK(meta.st_mode):
                row.update(kind="symlink", target_hex=os.readlink(entry.path).hex())
                result.append(row)
            else:
                require(stat.S_ISREG(meta.st_mode), "Unexpected fixture object type")
                raw = Path(os.fsdecode(entry.path)).read_bytes()
                require(len(raw) <= 4096, "Fixture unexpectedly grew")
                row.update(kind="file", bytes=len(raw), data_hex=raw.hex())
                result.append(row)
    descend(root)
    return result


def seed_file(path, raw=b"retained-lock-bytes\n", mode=0o600):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    try:
        require(os.write(descriptor, raw) == len(raw), "Short private fixture write")
    finally:
        os.close(descriptor)
    os.chmod(path, mode)


def fixture_case(kind, name):
    leaf = b"lock" if kind == "try" else b"state"
    path = leaf
    guarded = leaf if kind == "try" else b"." + leaf + b".snapshot.lock"
    umask = 0o022
    if name in ("nested", "umask-077", "umask-002"):
        path = b"new/deep/" + leaf
        if name.startswith("umask-"):
            umask = int(name[-3:], 8)
    elif name == "existing":
        seed_file(guarded)
        if kind == "snapshot":
            seed_file(leaf, b"destination-stays\n")
    elif name == "raw-bytes":
        path = b"dir-\xff/" + leaf + b"-\xfe"
    elif name == "dot-relative":
        path = b"./parent/./" + leaf
    elif name == "repeat-separator":
        path = b"a//b///" + leaf
    elif name == "parent-dotdot":
        path = b"made/../" + leaf
    elif name == "trailing-slash":
        path += b"/"
    elif name == "trailing-dot":
        path += b"/."
    elif name == "empty":
        path = b""
    elif name == "dot":
        path = b"."
    elif name == "dotdot":
        path = b".."
    elif name == "nul-leaf":
        path = b"new/" + leaf + b"\0tail"
    elif name == "nul-parent":
        path = b"bad\0parent/" + leaf
    elif name == "nul-before-dotdot":
        path = b"bad\0parent/.."
    elif name in ("parent-file", "parent-file-intermediate"):
        seed_file(b"parent")
        path = b"parent/" + (b"deeper/" if name.endswith("intermediate") else b"") + leaf
    elif name in ("parent-symlink-directory", "parent-symlink-nested"):
        os.mkdir(b"actual", 0o700)
        os.symlink(b"actual", b"alias")
        path = b"alias/" + (b"deeper/" if name.endswith("nested") else b"") + leaf
    elif name == "parent-symlink-file":
        seed_file(b"actual")
        os.symlink(b"actual", b"alias")
        path = b"alias/" + leaf
    elif name == "parent-dangling":
        os.symlink(b"absent-target", b"alias")
        path = b"alias/" + leaf
    elif name == "parent-loop":
        os.symlink(b"alias", b"alias")
        path = b"alias/" + leaf
    elif name == "leaf-directory":
        os.mkdir(guarded, 0o700)
    elif name == "leaf-symlink":
        seed_file(b"target")
        os.symlink(b"target", guarded)
    elif name == "leaf-hardlink":
        seed_file(b"target")
        os.link(b"target", guarded)
    elif name == "leaf-writable":
        seed_file(guarded, mode=0o666)
    elif name == "overlong-leaf":
        path = b"created/" + b"x" * (256 if kind == "try" else 241)
    elif name == "parent-mode":
        os.mkdir(b"shared-parent", 0o777)
        os.chmod(b"shared-parent", 0o777)
        path = b"shared-parent/" + leaf
    elif name == "destination-directory":
        require(kind == "snapshot", "Wrong destination fixture")
        os.mkdir(leaf, 0o700)
    elif name == "destination-symlink":
        require(kind == "snapshot", "Wrong destination fixture")
        seed_file(b"target", b"untouched-destination\n")
        os.symlink(b"target", leaf)
    elif name not in ("new", "contention", "independent-owners"):
        raise ValueError("Unknown complete lock fixture: " + name)
    return path, umask


def normalize(report):
    operations = []
    for row in report["operations"]:
        if row["action"] == "release":
            operations.append({key: row[key] for key in ('action', 'status', 'actual_fd_closed')})
            continue
        selected = {key: row[key] for key in
                    ("action", "path_hex", "status", "acquired", "owner_present", "input_unchanged")}
        if "observation" in row:
            snapshot = row["observation"]
            words = snapshot["words"]
            selected["observation"] = {
                "magic": words[0], "path_length": words[2], "mode": words[5],
                "nlink": words[6], "uid": words[7], "size": words[8],
                "writable_create_lock_mode": words[9:], "flags": snapshot["flags"],
                "fd_flags": snapshot["fd_flags"],
                "resolved_private_path_hex": snapshot["resolved_private_path_hex"],
            }
        operations.append(selected)
    return {"scenario": report["scenario"], "operations": operations,
            "before": report["before"], "after": report["after"],
            "stable_inode_on_reacquisition": report.get("stable_inode_on_reacquisition")}


def observe(backend, artifact, scenario, directory):
    require(scenario in SCENARIOS, "Unknown complete lock scenario")
    directory = Path(directory).absolute()
    directory.mkdir(parents=True, exist_ok=False)
    fixture = directory / "fixture"
    fixture.mkdir(mode=0o700)
    old_cwd = Path.cwd()
    old_umask = os.umask(0o022)
    calls = None
    live = {}
    report = {"schema": "trnm.worker-journal-lock-observation.v1",
              "backend": backend, "scenario": scenario, "artifact": identity(artifact),
              "runtime_host_business_proxy": False, "fault_injection": False,
              "memory_write_fault_probe": False, "status": "FAIL", "operations": []}
    try:
        calls = Calls(backend, artifact)
        os.chdir(fixture)
        kind, name = scenario.split("-", 1)
        path, mask = fixture_case(kind, name)
        os.umask(mask)
        report.update(umask=mask, before=tree(fixture))
        def construct(selected=path):
            owner, row = calls.construct(kind, selected)
            if owner is not None:
                row["observation"] = calls.observe(owner, fixture)
                live[owner] = row["observation"]["words"][1]
            report["operations"].append(row)
            return owner, row
        def release(owner):
            report["operations"].append(calls.drop(owner, live.pop(owner)))
        first, first_row = construct()
        if name == "contention":
            require(first is not None, "First real lock was not held")
            other, other_row = construct()
            require(other is None, "Competing open descriptor acquired held exclusive lock")
            if kind == "try":
                require(other_row["status"] == 0 and other_row["acquired"] == 0,
                        "Nonblocking contention did not return None")
            else:
                require(other_row["status"] == (3 << 32) | 5
                        and other_row["elapsed_ns"] >= 450_000_000,
                        "Snapshot contention did not preserve its real deadline")
            before_inode = first_row["observation"]["words"][3:5]
            release(first)
            third, third_row = construct()
            require(third is not None and third_row["observation"]["words"][3:5] == before_inode,
                    "Reacquisition replaced the persistent lock inode")
            report["stable_inode_on_reacquisition"] = True
            release(third)
        elif name == "independent-owners":
            require(first is not None, "First independent owner absent")
            other, _ = construct(b"another-" + path)
            require(other is not None and other != first, "Independent file owner missing")
            release(first)
            calls.observe(other, fixture)
            release(other)
        elif first is not None:
            release(first)
        report.update(after=tree(fixture), status="PASS", owners_remaining=len(live),
                      native_maps=calls.maps,
                      native_statx_state=None if calls.base is None else
                      ctypes.c_uint8.from_address(calls.base + contract.STATX_STATE_OFFSET).value)
        require(not live, "Observation leaked a published owner")
        report["normalized"] = normalize(report)
    except BaseException as error:
        report["failure"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        for owner, fd in list(live.items()):
            if calls is not None:
                calls.drop(owner, fd)
        if calls is not None:
            calls.close()
        os.chdir(old_cwd)
        os.umask(old_umask)
        save(directory / "observation.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("original", "native"), required=True)
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--scenario", choices=SCENARIOS, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    observed = observe(args.backend, args.artifact.absolute(), args.scenario, args.output)
    print(json.dumps({"status": observed["status"], "scenario": args.scenario,
                      "normalized": observed["normalized"]}, sort_keys=True))
