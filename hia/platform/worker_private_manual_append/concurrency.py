"""Ordinary owned mutex/flock interleavings, with actual kernel wait evidence."""
from pathlib import Path
import ctypes
import fcntl
import json
import os
import select
import signal
import subprocess
import time
import traceback
from hia.platform.worker_journal_append import fixtures
from .build import identity, save
from .contract import require
from .observe import (CHILD_SECONDS, capture_files, compare_files, parse_reply,
                      compare_replies, verify_pair)

WAIT_SECONDS = 5


class Registers(ctypes.Structure):
    _fields_ = [(name, ctypes.c_ulonglong) for name in (
        "r15", "r14", "r13", "r12", "rbp", "rbx", "r11", "r10", "r9", "r8", "rax", "rcx", "rdx", "rsi", "rdi",
        "orig_rax", "rip", "cs", "eflags", "rsp", "ss", "fs_base", "gs_base", "ds", "es", "fs", "gs")]


def after_actual_file_sync(process, file_descriptor, release_flock, mutate_name, directory):
    """Observe this owned child's real syscalls; never replace results or memory.

    A blocked flock is before privacy metadata. A late named-inode control must
    wait for the actual successful file fsync, not assume metadata is already
    complete. This uses the same read-only owned-child ptrace pattern as the
    existing worker_child_snapshot qualification. Every filesystem syscall
    executes normally; only the parent-owned fixture pathname is changed.
    """
    libc = ctypes.CDLL(None, use_errno=True)
    libc.ptrace.restype = ctypes.c_long
    libc.ptrace.argtypes = [ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p]
    deadline = time.monotonic() + WAIT_SECONDS

    def trace(operation, data=0):
        pointer = ctypes.c_void_p(data) if isinstance(data, int) else ctypes.cast(data, ctypes.c_void_p)
        if libc.ptrace(operation, process.pid, None, pointer) == -1:
            raise OSError(ctypes.get_errno(), "Owned private caller syscall observation failed")

    def stopped():
        while time.monotonic() < deadline:
            waited, status = os.waitpid(process.pid, os.WNOHANG | 0x40000000)
            if waited:
                if not os.WIFSTOPPED(status):
                    process.returncode = os.waitstatus_to_exitcode(status)
                require(os.WIFSTOPPED(status), "Owned private caller exited before its named-inode window")
                return os.WSTOPSIG(status)
            time.sleep(0.001)
        raise AssertionError("Owned private caller did not complete file sync within the control deadline")

    events, metadata, sync = [], [], None
    attached = False
    try:
        trace(0x4206, 0x100001)  # SEIZE, TRACESYSGOOD | EXITKILL, this owned child only.
        attached = True
        trace(0x4207)  # INTERRUPT without replacing a syscall or register.
        stopped()
        release_flock()
        while sync is None:
            trace(24)  # PTRACE_SYSCALL; both entry and exit observations retained.
            stop = stopped()
            if stop != (signal.SIGTRAP | 0x80):
                require(stop == signal.SIGTRAP, "Unexpected signal in owned private syscall window")
                continue
            regs = Registers()
            trace(12, ctypes.byref(regs))  # GETREGS only; no SETREGS or target memory access.
            returned = ctypes.c_longlong(regs.rax).value
            event = {"syscall": regs.orig_rax, "return": returned, "fd": regs.rdi,
                     "rdx": regs.rdx, "r10": regs.r10, "ip": regs.rip,
                     "observed_monotonic": time.monotonic()}
            events.append(event)
            if returned == 0 and regs.rdi == file_descriptor:
                if (regs.orig_rax == 5 or (regs.orig_rax == 332 and regs.rdx & 0x1000)
                        or (regs.orig_rax == 262 and regs.r10 & 0x1000)):
                    metadata.append(event)
                if regs.orig_rax == 74:
                    require(metadata, "Actual file sync was not preceded by observed retained File metadata")
                    sync = event
        mutate_name()
        trace(17)  # DETACH and resume at the real successful fsync exit.
        attached = False
    finally:
        if attached:
            try:
                trace(17)
            except OSError:
                pass
        save(Path(directory) / "kernel-window.json", {
            "pid": process.pid, "events": events, "metadata": metadata, "file_sync": sync,
            "file_descriptor": file_descriptor, "wait_observation_seconds": WAIT_SECONDS,
            "registers_or_memory_modified": False, "syscall_results_replaced": False})
    return {"actual_file_metadata": metadata, "actual_file_sync": sync,
            "trace": identity(Path(directory) / "kernel-window.json"),
            "registers_or_memory_modified": False, "syscall_results_replaced": False}


def syscall_observation(pid, tid, expected, deadline):
    path = Path(f"/proc/{pid}/task/{tid}/syscall")
    samples = []
    while time.monotonic() < deadline:
        try:
            raw = path.read_text().strip()
        except FileNotFoundError:
            raw = "exited"
        if not samples or samples[-1] != raw:
            samples.append(raw)
        fields = raw.split()
        if fields and fields[0].lstrip("-").isdigit() and int(fields[0]) == expected:
            return {"pid": pid, "tid": tid, "syscall": raw, "samples": samples,
                    "observed_monotonic": time.monotonic()}
        time.sleep(0.005)
    raise AssertionError("Owned child did not enter the required ordinary kernel wait: " + str(samples[-10:]))


def read_line(process, buffer, chunks, deadline):
    while b"\n" not in buffer:
        remaining = deadline - time.monotonic()
        require(remaining > 0, "Owned client control response deadline exceeded")
        readable, _, _ = select.select([process.stdout.fileno()], [], [], remaining)
        require(bool(readable), "Owned client control response timed out")
        raw = os.read(process.stdout.fileno(), 8192)
        require(raw, "Owned client closed control stdout early")
        chunks.append(raw)
        buffer += raw
    line, buffer = buffer.split(b"\n", 1)
    return line, buffer


def shared_mutex_role(caller, library, role, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    root = directory / "fs"
    root.mkdir()
    first = root / "first.log"
    first.write_bytes(b"old\n")
    first.chmod(0o600)
    capture_files(directory, "before")
    descriptor = os.open(first, os.O_RDWR | os.O_CLOEXEC)
    fcntl.flock(descriptor, fcntl.LOCK_EX)
    inputs = {str(path): identity(path) for path in (Path(caller), Path(library))}
    argv = [str(caller), str(library), role, str(root)]
    process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               close_fds=True, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
    start = time.monotonic()
    chunks, controls, failure = [], {}, None
    try:
        line, buffer = read_line(process, b"", chunks, time.monotonic() + WAIT_SECONDS)
        fields = line.split()
        require(fields[:2] == [b"thread", b"1"] and len(fields) == 3, "Unexpected first thread announcement")
        controls["first_flock"] = syscall_observation(process.pid, int(fields[2]), 73,
                                                       time.monotonic() + WAIT_SECONDS)
        process.stdin.write(b"B")
        process.stdin.flush()
        line, buffer = read_line(process, buffer, chunks, time.monotonic() + WAIT_SECONDS)
        fields = line.split()
        require(fields[:2] == [b"thread", b"2"] and len(fields) == 3, "Unexpected second thread announcement")
        controls["second_mutex"] = syscall_observation(process.pid, int(fields[2]), 202,
                                                        time.monotonic() + WAIT_SECONDS)
        arguments = controls["second_mutex"]["syscall"].split()
        require(int(arguments[2], 16) & 0x7f in (0, 9), "Second thread is not in an actual futex wait")
        require((root / "second-parent").is_dir() and not (root / "second-parent/journal").exists()
                and first.read_bytes() == b"old\n", "Shared owner did not serialize different journal paths")
        capture_files(directory, "blocked")
        controls["parent_created_before_shared_mutex"] = True
        controls["second_file_not_opened_while_first_mutex_held"] = True
        fcntl.flock(descriptor, fcntl.LOCK_UN)
        controls["released_monotonic"] = time.monotonic()
        remaining = CHILD_SECONDS - (time.monotonic() - start)
        require(remaining > 0, "Owned shared owner child deadline exceeded")
        stdout, stderr = process.communicate(timeout=remaining)
        stdout = b"".join(chunks) + stdout
    except BaseException:
        failure = traceback.format_exc()
        process.kill()
        stdout, stderr = process.communicate()
        stdout = b"".join(chunks) + stdout
    finally:
        fcntl.flock(descriptor, fcntl.LOCK_UN)
        os.close(descriptor)
    (directory / "stdout.raw").write_bytes(stdout)
    (directory / "stderr.raw").write_bytes(stderr)
    capture_files(directory, "after")
    receipt = {"argv": argv, "inputs": inputs, "exit_code": process.returncode,
               "timeout_seconds": CHILD_SECONDS, "wait_observation_seconds": WAIT_SECONDS,
               "seconds": time.monotonic() - start, "controls": controls, "failure": failure,
               "stdout": identity(directory / "stdout.raw"), "stderr": identity(directory / "stderr.raw")}
    save(directory / "observation.json", receipt)
    require(failure is None and process.returncode == 0 and not stderr,
            "Actual shared owner concurrency observation failed: " + str(directory))
    require(all(identity(path) == value for path, value in inputs.items()), "Shared owner input changed")
    lines = stdout.splitlines()
    require(len(lines) == 3 and lines[2] == b"done 1 0 1 0", "Complete shared owner thread result differs")
    require(first.read_bytes() == b"old\nfirst-owned-thread\n"
            and (root / "second-parent/journal").read_bytes() == b"second-owned-thread\n",
            "Shared owner lost or duplicated an actual append")
    return receipt


def shared_mutex_pair(caller, original, native, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    rows = {role: shared_mutex_role(caller, library, role, directory / role)
            for role, library in (("original", original), ("native", native))}
    for label in ("before", "blocked", "after"):
        compare_files(directory / "original", directory / "native", label)
    result = {"status": "PASS", "actual_different_path_mutex_serialization": True,
              "actual_inode_flock_wait": True, "complete_before_blocked_after_files_compared": True,
              "roles": rows}
    save(directory / "comparison.json", result)
    return result


def named_race_role(caller, library, role, specification, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    requested, physical = fixtures.prepare(directory / "fs", specification)
    (directory / "path.raw").write_bytes(requested)
    (directory / "line.raw").write_bytes(fixtures.materialize(specification["line"]))
    before = capture_files(directory, "before")
    descriptor = os.open(physical, os.O_RDWR | os.O_CLOEXEC)
    retained_identity = os.fstat(descriptor)
    fcntl.flock(descriptor, fcntl.LOCK_EX)
    inputs = {str(p): identity(p) for p in (Path(caller), Path(library), directory / "path.raw", directory / "line.raw")}
    argv = [str(caller), str(library), role, str(directory / "fs"), str(directory / "path.raw"),
            str(directory / "line.raw"), "0", "0"]
    process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, close_fds=True,
                               env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
    start = time.monotonic()
    controls, failure, timed_out = {}, None, False
    try:
        controls["flock"] = syscall_observation(process.pid, process.pid, 73,
                                                 time.monotonic() + WAIT_SECONDS)
        child_fd = int(controls["flock"]["syscall"].split()[1], 16)
        held = Path(f"/proc/{process.pid}/fd/{child_fd}").stat()
        require((held.st_dev, held.st_ino) == (retained_identity.st_dev, retained_identity.st_ino),
                "Child is not actually waiting on the retained owned inode")
        controls["retained_device"] = held.st_dev
        controls["retained_inode"] = held.st_ino
        def named_action():
            if specification["race"] == "replace":
                os.rename(physical, directory / "fs/held-original")
                with open(physical, "wb") as stream:
                    stream.write(b"replacement\n")
                os.chmod(physical, 0o600)
            else:
                require(specification["race"] in ("unlink", "early-unlink"), "Unknown owned named-inode control")
                os.unlink(physical)
            controls["named_action"] = specification["race"]
            controls["named_action_monotonic"] = time.monotonic()
            controls["retained_links_after_action"] = os.fstat(descriptor).st_nlink

        if specification["race"] == "early-unlink":
            named_action()
            controls["phase"] = "before-file-metadata"
            fcntl.flock(descriptor, fcntl.LOCK_UN)
        else:
            controls["kernel_window"] = after_actual_file_sync(
                process, child_fd, lambda: fcntl.flock(descriptor, fcntl.LOCK_UN), named_action, directory)
            controls["phase"] = "after-successful-file-sync"
        remaining = CHILD_SECONDS - (time.monotonic() - start)
        require(remaining > 0, "Named-inode caller deadline exceeded")
        stdout, stderr = process.communicate(timeout=remaining)
        length = os.fstat(descriptor).st_size
        retained_bytes = os.pread(descriptor, length + 1, 0)
        require(len(retained_bytes) == length, "Incomplete held-inode observation")
        (directory / "held-inode.raw").write_bytes(retained_bytes)
        controls["held_inode_bytes"] = identity(directory / "held-inode.raw")
    except BaseException as error:
        timed_out = isinstance(error, subprocess.TimeoutExpired)
        failure = traceback.format_exc()
        process.kill()
        stdout, stderr = process.communicate()
    finally:
        fcntl.flock(descriptor, fcntl.LOCK_UN)
        os.close(descriptor)
    (directory / "stdout.raw").write_bytes(stdout)
    (directory / "stderr.raw").write_bytes(stderr)
    capture_files(directory, "after")
    receipt = {"argv": argv, "cwd": str(Path.cwd()), "inputs": inputs,
               "exit_code": process.returncode, "timed_out": timed_out,
               "timeout_seconds": CHILD_SECONDS, "wait_observation_seconds": WAIT_SECONDS,
               "seconds": time.monotonic() - start, "controls": controls, "failure": failure,
               "stdout": identity(directory / "stdout.raw"), "stderr": identity(directory / "stderr.raw"),
               "before": identity(directory / "before.json"), "after": identity(directory / "after.json")}
    save(directory / "observation.json", receipt)
    require(failure is None and process.returncode == 0 and not stderr,
            "Actual owned named-inode observation failed: " + str(directory))
    require(all(identity(p) == value for p, value in inputs.items()), "Named-inode caller input changed")
    reply = parse_reply(stdout)
    save(directory / "reply.json", reply)
    early = specification["race"] == "early-unlink"
    expected = b"old\n" if early else b"old\nnew\n"
    require((directory / "held-inode.raw").read_bytes() == expected,
            "Actual retained inode bytes differ from the source-owned interleaving")
    if role == "native":
        require(reply["result"][7:9] == [retained_identity.st_dev, retained_identity.st_ino]
                and reply["result"][12:14] == ([0, 0] if early else [1, 0]),
                "Native held inode identity or synchronization differs")
        if early:
            require(reply["result"][2] == 7 and reply["result"][6] == 0,
                    "Unlink before metadata did not preserve original nlink privacy admission")
    return reply


def named_race_pair(caller, original, native, specification, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    save(directory / "case.json", specification)
    replies = {role: named_race_role(caller, library, role, specification, directory / role)
               for role, library in (("original", original), ("native", native))}
    compare_replies(replies["original"], replies["native"], specification)
    for label in ("before", "after"):
        compare_files(directory / "original", directory / "native", label)
    require((directory / "original/held-inode.raw").read_bytes()
            == (directory / "native/held-inode.raw").read_bytes(), "Complete retained inode bytes differ")
    proof = {"status": "PASS", "name": specification["name"],
             "status_code": replies["original"]["header"][1],
             "complete_before_after_bytes_compared": True, "complete_held_inode_bytes_compared": True,
             "synchronized_on_actual_child_flock_wait": True}
    save(directory / "comparison.json", proof)
    return proof
