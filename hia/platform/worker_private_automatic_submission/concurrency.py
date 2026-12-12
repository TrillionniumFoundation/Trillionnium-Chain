"""Owned ordinary cross-API locking and actual metadata/name interleavings."""
from pathlib import Path
import ctypes
import fcntl
import os
import signal
import subprocess
import time
import traceback
from hia.platform.worker_journal_append import fixtures
from hia.platform.worker_private_manual_append.concurrency import (
    Registers, WAIT_SECONDS, syscall_observation, read_line, after_actual_file_sync)
from . import cases
from .build import identity, save
from .contract import require
from .observe import (CHILD_SECONDS, ENVIRONMENT, command, capture_files, compare_files,
                      compare_replies, parse_reply)


def after_actual_event(process, descriptor, release, action, directory, selected):
    """Read only this owned child's registers; every real syscall is unchanged."""
    require(selected in ("metadata", "eof"), "Unknown ordinary observation phase")
    libc = ctypes.CDLL(None, use_errno=True)
    libc.ptrace.restype = ctypes.c_long
    libc.ptrace.argtypes = [ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p]
    deadline = time.monotonic() + WAIT_SECONDS
    def trace(operation, data=0):
        pointer = ctypes.c_void_p(data) if isinstance(data, int) else ctypes.cast(data, ctypes.c_void_p)
        if libc.ptrace(operation, process.pid, None, pointer) == -1:
            raise OSError(ctypes.get_errno(), "Owned automatic syscall observation failed")
    def stopped():
        while time.monotonic() < deadline:
            waited, status = os.waitpid(process.pid, os.WNOHANG | 0x40000000)
            if waited:
                if not os.WIFSTOPPED(status):
                    process.returncode = os.waitstatus_to_exitcode(status)
                require(os.WIFSTOPPED(status), "Owned automatic child exited before its observation window")
                return os.WSTOPSIG(status)
            time.sleep(0.001)
        raise AssertionError("Owned automatic child did not reach the real observation phase")
    events, metadata, found, attached = [], [], None, False
    try:
        trace(0x4206, 0x100001); attached = True
        trace(0x4207); stopped(); release()
        while found is None:
            trace(24)
            stop = stopped()
            if stop != (signal.SIGTRAP | 0x80):
                require(stop == signal.SIGTRAP, "Unexpected owned automatic syscall signal")
                continue
            regs = Registers(); trace(12, ctypes.byref(regs))
            returned = ctypes.c_longlong(regs.rax).value
            event = {"syscall": regs.orig_rax, "return": returned, "fd": regs.rdi,
                     "rdx": regs.rdx, "r10": regs.r10, "ip": regs.rip,
                     "observed_monotonic": time.monotonic()}
            events.append(event)
            if returned == 0 and regs.rdi == descriptor:
                is_metadata = (regs.orig_rax == 5 or (regs.orig_rax == 332 and regs.rdx & 0x1000)
                               or (regs.orig_rax == 262 and regs.r10 & 0x1000))
                if is_metadata:
                    metadata.append(event)
                if (selected == "metadata" and is_metadata) or (selected == "eof" and regs.orig_rax == 0):
                    require(metadata, "Actual retained File metadata was not observed before EOF")
                    found = event
        action(); trace(17); attached = False
    finally:
        if attached:
            try:
                trace(17)
            except OSError:
                pass
        save(Path(directory) / "kernel-window.json", {"pid": process.pid, "events": events,
             "metadata": metadata, "selected": selected, "selected_event": found,
             "file_descriptor": descriptor, "wait_observation_seconds": WAIT_SECONDS,
             "registers_or_memory_modified": False, "syscall_results_replaced": False})
    return {"selected": selected, "selected_event": found, "actual_file_metadata": metadata,
            "trace": identity(Path(directory) / "kernel-window.json"),
            "registers_or_memory_modified": False, "syscall_results_replaced": False}


def named_cases():
    rows = []
    for branch in ("new", "retained"):
        for kind in ("replace", "unlink", "early-unlink"):
            expected = cases.domain(4) if kind == "early-unlink" else (
                cases.standard(2) if kind == "unlink" else cases.domain(13 if branch == "retained" else 14))
            rows.append(cases.specimen(branch + "-" + kind,
                cases.line(cases.record()) if branch == "retained" else b"",
                branch=branch, race=kind, expect=expected,
                clock_calls=int(branch == "new" and kind != "early-unlink")))
    return rows


def mutation_cases():
    return [cases.specimen("grow-after-initial-metadata", b"", race="grow", branch="metadata",
                expect=cases.domain(5), clock_calls=0),
            cases.specimen("shrink-after-initial-metadata", cases.padded(cases.MAX_BYTES - 1),
                race="shrink", branch="metadata", expect=cases.domain(5), clock_calls=1)]


def inode_role(caller, library, role, specification, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    requested, physical = fixtures.prepare(directory / "fs", specification)
    (directory / "path.raw").write_bytes(requested)
    (directory / "request.raw").write_bytes(fixtures.materialize(specification["line"]))
    capture_files(directory, "before")
    descriptor = os.open(physical, os.O_RDWR | os.O_CLOEXEC)
    retained = os.fstat(descriptor); fcntl.flock(descriptor, fcntl.LOCK_EX)
    inputs = {str(p): identity(p) for p in (Path(caller), Path(library), directory / "path.raw", directory / "request.raw")}
    argv = command(caller, library, role, directory, specification)
    process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, close_fds=True, env=ENVIRONMENT)
    start = time.monotonic()
    controls, failure, timed_out = {}, None, False
    try:
        controls["flock"] = syscall_observation(process.pid, process.pid, 73, time.monotonic() + WAIT_SECONDS)
        child_fd = int(controls["flock"]["syscall"].split()[1], 16)
        held = Path(f"/proc/{process.pid}/fd/{child_fd}").stat()
        require((held.st_dev, held.st_ino) == (retained.st_dev, retained.st_ino), "Child holds a different private inode")
        controls.update(retained_device=held.st_dev, retained_inode=held.st_ino)
        def mutate():
            kind = specification["race"]
            if kind == "replace":
                os.rename(physical, directory / "fs/held-original")
                with open(physical, "wb") as stream:
                    stream.write(b"replacement\n")
                os.chmod(physical, 0o600)
            elif kind in ("unlink", "early-unlink"):
                os.unlink(physical)
            elif kind == "grow":
                os.ftruncate(descriptor, cases.MAX_BYTES + 2)
            elif kind == "shrink":
                os.ftruncate(descriptor, 0)
            else:
                raise ValueError("Unknown owned inode action")
            controls.update(action=kind, action_monotonic=time.monotonic(),
                            retained_links_after_action=os.fstat(descriptor).st_nlink,
                            retained_bytes_after_action=os.fstat(descriptor).st_size)
        release = lambda: fcntl.flock(descriptor, fcntl.LOCK_UN)
        if specification["race"] == "early-unlink":
            mutate(); release(); controls["phase"] = "before-file-metadata"
        elif specification["branch"] == "new":
            controls["kernel_window"] = after_actual_file_sync(process, child_fd, release, mutate, directory)
            controls["phase"] = "after-successful-file-sync"
        else:
            phase = "metadata" if specification["branch"] == "metadata" else "eof"
            controls["kernel_window"] = after_actual_event(process, child_fd, release, mutate, directory, phase)
            controls["phase"] = "after-actual-" + phase
        remaining = CHILD_SECONDS - (time.monotonic() - start)
        require(remaining > 0, "Owned inode caller deadline exceeded")
        stdout, stderr = process.communicate(timeout=remaining)
        length = os.fstat(descriptor).st_size
        import lzma
        with lzma.open(directory / "held-inode.xz", "wb", preset=1) as stream:
            offset = 0
            while offset < length:
                raw = os.pread(descriptor, min(1 << 20, length - offset), offset)
                require(raw, "Short actual retained inode readback")
                stream.write(raw); offset += len(raw)
        controls["held_inode"] = {**identity(directory / "held-inode.xz"), "raw_bytes": length}
    except BaseException as error:
        timed_out = isinstance(error, subprocess.TimeoutExpired); failure = traceback.format_exc()
        process.kill(); stdout, stderr = process.communicate()
    finally:
        fcntl.flock(descriptor, fcntl.LOCK_UN); os.close(descriptor)
    (directory / "stdout.raw").write_bytes(stdout); (directory / "stderr.raw").write_bytes(stderr)
    capture_files(directory, "after")
    receipt = {"argv": argv, "inputs": inputs, "exit_code": process.returncode, "timed_out": timed_out,
               "timeout_seconds": CHILD_SECONDS, "seconds": time.monotonic() - start,
               "wait_observation_seconds": WAIT_SECONDS, "controls": controls, "failure": failure,
               "stdout": identity(directory / "stdout.raw"), "stderr": identity(directory / "stderr.raw"),
               "before": identity(directory / "before.json"), "after": identity(directory / "after.json")}
    save(directory / "observation.json", receipt)
    require(failure is None and process.returncode == 0 and not stderr, "Owned automatic inode observation failed: " + str(directory))
    require(all(identity(p) == value for p, value in inputs.items()), "Inode observation input changed")
    reply = parse_reply(stdout); save(directory / "reply.json", reply)
    if role == "native":
        result = reply["result"]
        require(result[8:10] == [retained.st_dev, retained.st_ino], "Native retained inode identity changed")
        if specification["race"] == "early-unlink":
            require(result[2] == 7 and result[7] == 0, "Early unlink bypassed original nlink privacy admission")
        if specification["race"] == "grow":
            require(result[5:7] == [0, cases.MAX_BYTES + 1] and result[7] == 0,
                    "Read cap did not use actual complete held-file bytes")
        if specification["race"] == "shrink":
            require(result[5:7] == [cases.MAX_BYTES - 1, 0] and result[7] == 0,
                    "Late capacity did not use the original retained metadata length")
    return reply


def inode_pair(caller, original, native, specification, directory):
    directory = Path(directory); directory.mkdir(parents=True, exist_ok=False)
    save(directory / "case.json", specification)
    replies = {role: inode_role(caller, library, role, specification, directory / role)
               for role, library in (("original", original), ("native", native))}
    compare_replies(replies["original"], replies["native"], specification)
    for label in ("before", "after"):
        compare_files(directory / "original", directory / "native", label)
    import lzma
    with lzma.open(directory / "original/held-inode.xz", "rb") as left, lzma.open(directory / "native/held-inode.xz", "rb") as right:
        while True:
            a, b = left.read(1 << 20), right.read(1 << 20)
            require(a == b, "Complete actual held inode bytes differ")
            if not a:
                break
    proof = {"status": "PASS", "name": specification["name"], "status_code": replies["original"]["header"][1],
             "native_result": replies["native"]["result"], "clock_calls": replies["original"]["header"][7],
             "complete_before_after_bytes_compared": True, "complete_held_inode_bytes_compared": True,
             "actual_kernel_phase_observed": True, "syscall_results_replaced": False}
    save(directory / "comparison.json", proof)
    return proof


def mixed_mutex_role(caller, library, role, directory, first_automatic):
    directory = Path(directory); directory.mkdir(parents=True, exist_ok=False)
    root = directory / "fs"; root.mkdir()
    first = root / "first.log"; first.write_bytes(b""); first.chmod(0o600)
    capture_files(directory, "before")
    descriptor = os.open(first, os.O_RDWR | os.O_CLOEXEC); fcntl.flock(descriptor, fcntl.LOCK_EX)
    inputs = {str(p): identity(p) for p in (Path(caller), Path(library))}
    argv = [str(caller), str(library), role, str(root), str(int(first_automatic))]
    process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               close_fds=True, env=ENVIRONMENT)
    start = time.monotonic()
    chunks, controls, failure = [], {}, None
    try:
        line, buffer = read_line(process, b"", chunks, time.monotonic() + WAIT_SECONDS)
        fields = line.split()
        require(fields[:2] == [b"thread", b"1"] and len(fields) == 3, "First mixed owner thread missing")
        controls["first_flock"] = syscall_observation(process.pid, int(fields[2]), 73, time.monotonic() + WAIT_SECONDS)
        process.stdin.write(b"B"); process.stdin.flush()
        line, buffer = read_line(process, buffer, chunks, time.monotonic() + WAIT_SECONDS)
        fields = line.split()
        require(fields[:2] == [b"thread", b"2"] and len(fields) == 3, "Second mixed owner thread missing")
        controls["second_mutex"] = syscall_observation(process.pid, int(fields[2]), 202, time.monotonic() + WAIT_SECONDS)
        arguments = controls["second_mutex"]["syscall"].split()
        require(int(arguments[2], 16) & 0x7f in (0, 9), "Mixed API thread is not in an actual mutex futex wait")
        require((root / "second-parent").is_dir() and not (root / "second-parent/journal").exists()
                and first.read_bytes() == b"", "Automatic and manual APIs did not serialize through one mutex")
        capture_files(directory, "blocked")
        controls.update(parent_created_before_mutex=True, second_file_not_opened=True)
        fcntl.flock(descriptor, fcntl.LOCK_UN); controls["released_monotonic"] = time.monotonic()
        remaining = CHILD_SECONDS - (time.monotonic() - start)
        require(remaining > 0, "Mixed API caller deadline exceeded")
        stdout, stderr = process.communicate(timeout=remaining); stdout = b"".join(chunks) + stdout
    except BaseException:
        failure = traceback.format_exc()
        process.kill(); stdout, stderr = process.communicate(); stdout = b"".join(chunks) + stdout
    finally:
        fcntl.flock(descriptor, fcntl.LOCK_UN); os.close(descriptor)
    (directory / "stdout.raw").write_bytes(stdout); (directory / "stderr.raw").write_bytes(stderr)
    capture_files(directory, "after")
    receipt = {"argv": argv, "inputs": inputs, "exit_code": process.returncode,
               "timeout_seconds": CHILD_SECONDS, "wait_observation_seconds": WAIT_SECONDS,
               "seconds": time.monotonic() - start, "controls": controls, "failure": failure,
               "stdout": identity(directory / "stdout.raw"), "stderr": identity(directory / "stderr.raw")}
    save(directory / "observation.json", receipt)
    require(failure is None and process.returncode == 0 and not stderr, "Actual mixed API mutex observation failed: " + str(directory))
    require(all(identity(p) == value for p, value in inputs.items()), "Mixed owner input changed")
    require(len(stdout.splitlines()) == 3 and stdout.splitlines()[-1] == b"done 1 0 1 0", "Complete mixed owner results differ")
    encoded = cases.line(cases.record(salt=cases.PROPOSED, timestamp=cases.MILLIS))
    require(first.read_bytes() == (encoded if first_automatic else b"first-owned-thread\n")
            and (root / "second-parent/journal").read_bytes() == (b"second-owned-thread\n" if first_automatic else encoded),
            "Actual mixed owner file contents differ from the complete operations")
    return receipt


def mixed_mutex_pair(caller, original, native, directory, first_automatic):
    directory = Path(directory); directory.mkdir(parents=True, exist_ok=False)
    rows = {role: mixed_mutex_role(caller, library, role, directory / role, first_automatic)
            for role, library in (("original", original), ("native", native))}
    for label in ("before", "blocked", "after"):
        compare_files(directory / "original", directory / "native", label)
    proof = {"status": "PASS", "first_automatic": first_automatic,
             "actual_cross_api_mutex_wait": True, "actual_retained_inode_flock_wait": True,
             "complete_before_blocked_after_bytes_compared": True, "roles": rows}
    save(directory / "comparison.json", proof)
    return proof
