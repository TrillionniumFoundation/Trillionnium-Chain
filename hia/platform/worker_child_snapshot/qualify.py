"""Qualify real directory ownership, original child_ids, and one shared native scan."""
from __future__ import annotations

import argparse
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import select
import signal
import struct
import subprocess
import time

from hia.platform.build import new_output, sealed_executable
from hia.platform.worker_child_snapshot.contract import (
    HEADER_BYTES, BORROWED_ENTRY, BORROWED_RELEASE, SCAN_ENTRY, RESULT_BUILDER,
    REQUIRED_NATIVE_INPUTS, validate_image,
)
from hia.platform.worker_child_snapshot.original import compile_original
from hia.platform.worker_subreaper_install.libc_profile import current_profile, require_current, require_process

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SECONDS = 5
QUALIFICATION_INPUTS = (
    "rust-toolchain.toml", "trillionnium/Cargo.lock",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
    "hia/platform/worker_subreaper_install/original.py",
    "hia/tests/test_worker_proc_identity.py", "hia/tests/test_worker_child_snapshot.py",
    "hia/platform/build.py",
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


class SockFilter(ctypes.Structure):
    _fields_ = [("code", ctypes.c_ushort), ("jt", ctypes.c_ubyte), ("jf", ctypes.c_ubyte),
                ("value", ctypes.c_uint)]


class SockProgram(ctypes.Structure):
    _fields_ = [("length", ctypes.c_ushort), ("filters", ctypes.POINTER(SockFilter))]


def filter_wire(kind, value, *, directory_fd, file_fd):
    allow = (6, 0, 0, 0x7FFF0000)
    fault = (6, 0, 0, 0x50000 | value)
    if kind in ("directory-open", "children-open"):
        jt, jf = (0, 1) if kind == "directory-open" else (1, 0)
        rows = [(0x20, 0, 0, 0), (0x15, 0, 3, 257), (0x20, 0, 0, 32),
                (0x45, jt, jf, 0x10000), fault, allow]
    elif kind == "children-read":
        rows = [(0x20, 0, 0, 0), (0x15, 0, 3, 0), (0x20, 0, 0, 16),
                (0x35, 0, 1, 3), fault, allow]
    elif kind == "directory-stat":
        rows = [(0x20, 0, 0, 0), (0x15, 1, 0, 5), (0x15, 0, 1, 262), fault, allow]
    elif kind == "stat-and-close":
        rows = [(0x20, 0, 0, 0), (0x15, 3, 0, 3), (0x15, 1, 0, 5),
                (0x15, 0, 2, 262), fault, (6, 0, 0, 0x50000 | errno.EIO), allow]
    elif kind in ("getfd", "directory-getfd", "file-getfd"):
        rows = [(0x20, 0, 0, 0), (0x15, 0, 3 if kind == "getfd" else 5, 72),
                (0x20, 0, 0, 24), (0x15, 0, 1 if kind == "getfd" else 3, 1)]
        if kind != "getfd":
            target = file_fd if kind == "file-getfd" else directory_fd
            rows += [(0x20, 0, 0, 16), (0x15, 0, 1, target)]
        rows += [fault, allow]
    else:
        number = {"getdents": 217, "close": 3}[kind]
        rows = [(0x20, 0, 0, 0), (0x15, 0, 1, number), fault, allow]
    return b"".join(struct.pack("<HBBI", *row) for row in rows)


def own_filter(raw):
    libc = ctypes.CDLL(None, use_errno=True)

    def install():
        rows = [SockFilter(*struct.unpack_from("<HBBI", raw, at)) for at in range(0, len(raw), 8)]
        filters = (SockFilter * len(rows))(*rows)
        program = SockProgram(len(rows), filters)
        if libc.prctl(38, 1, 0, 0, 0) or libc.prctl(22, 2, ctypes.byref(program), 0, 0):
            raise OSError(ctypes.get_errno(), "Actual owned seccomp installation failed")

    return install


def read_exact(fd, length, deadline):
    output = bytearray()
    while len(output) != length:
        remaining = deadline - time.monotonic()
        require(remaining > 0 and select.select([fd], [], [], max(remaining, 0))[0],
                "Snapshot response deadline expired")
        raw = os.read(fd, length - len(output))
        require(raw, "Snapshot owner ended before complete output")
        output.extend(raw)
    return bytes(output)


def native_record(raw):
    require(len(raw) >= HEADER_BYTES and raw[:8] == b"WCHD0001", "Incomplete actual native snapshot")
    command, outcome, stage, detail, changed, reserved = struct.unpack_from("<IIIIII", raw, 8)
    count, ordinal, deadline, observed, tasks, missing, read_bytes, getdents, close, files = \
        struct.unpack_from("<QQQQQQQQqQ", raw, 32)
    require(command == 1 and outcome <= 9 and changed in (0, 1) and reserved == 0,
            "Unexpected snapshot record domain")
    size = HEADER_BYTES + count * 4
    require(len(raw) >= size, "Truncated native child set")
    children = list(struct.unpack_from("<" + "I" * count, raw, HEADER_BYTES))
    require(children == sorted(set(children)), "Actual native union is not BTreeSet order")
    require(outcome == 0 or (count == 0 and changed == 0), "Failure published a partial snapshot")
    if outcome == 2:
        require(observed >= deadline, "Native deadline error did not use the actual absolute deadline")
    if changed:
        require(missing > 0, "changed_tasks has no actual missing-file observation")
    return {"command": command, "outcome": outcome, "stage": stage, "detail": detail,
            "changed_tasks": bool(changed), "children": children, "ordinal": ordinal,
            "deadline": deadline, "last_clock": observed, "tasks": tasks, "missing": missing,
            "read_bytes": read_bytes, "getdents": getdents, "directory_close": close,
            "files": files}, size


def original_record(raw):
    require(len(raw) >= 48, "Incomplete original snapshot projection")
    outcome, detail, changed, reserved, count, deadline, sample, window = struct.unpack_from("<IIIIQQQQ", raw)
    size = 48 + 4 * count
    require(len(raw) >= size and reserved == 0 and outcome <= 9 and changed in (0, 1),
            "Invalid original snapshot projection")
    children = list(struct.unpack_from("<" + "I" * count, raw, 48))
    require(children == sorted(set(children)), "Original snapshot set order changed")
    return {"outcome": outcome, "detail": detail, "changed_tasks": bool(changed),
            "children": children, "deadline": deadline, "clock_sample": sample,
            "conversion_window_ns": window}, size


def equivalent(native, original):
    return all(native[key] == original[key] for key in ("outcome", "detail", "changed_tasks", "children", "deadline"))


def maps(pid):
    rows = []
    for line in Path(f"/proc/{pid}/maps").read_text().splitlines():
        start, end = (int(value, 16) for value in line.split()[0].split("-"))
        rows.append((start, end, line))
    return rows


def require_ranges(pid, footprints, *, present):
    actual = maps(pid)
    for start, length in footprints:
        if not length:
            require(start == 0, "Empty owned mapping retained a nonzero pointer")
            continue
        matches = [row for row in actual if row[0] < start + length and start < row[1]]
        if present:
            require(any(a <= start and b >= start+length and " rw-p " in text for a, b, text in matches),
                    "Held native result is not backed by its actual private mapping")
        else:
            require(not matches, "Released native snapshot still owns a mapped range")


class Process:
    def __init__(self, raw, label, directory, *, mode=None, fault=None, controls=0, late=False):
        self.directory, self.label, self.raw, self.mode = directory, label, raw, mode
        self.sent, self.received, self.frames = bytearray(), bytearray(), []
        self.libc_profile = current_profile() if mode is not None else None
        self.loaded_libc = None
        self.pipes = [os.pipe2(os.O_CLOEXEC) for _ in range(controls)]
        self.child_read_fds = [read for read, _ in self.pipes]
        self.writers = [write for _, write in self.pipes]
        fd = sealed_executable(raw, label)
        inherited = {0, 1, 2, fd, *self.child_read_fds}
        directory_fd = next(value for value in range(3, 1000) if value not in inherited)
        file_fd = next(value for value in range(3, 1000) if value not in inherited and value != directory_fd)
        self.expected_directory_fd, self.expected_file_fd = directory_fd, file_fd
        self.filter = filter_wire(*fault, directory_fd=directory_fd, file_fd=file_fd) if fault else b""
        if self.filter:
            (directory / (label + ".filter")).write_bytes(self.filter)
        args = [f"/proc/self/fd/{fd}"]
        if mode is not None:
            filter_path = str(directory / (label + ".filter")) if fault else "-"
            args += [mode, ("late:" if late else "") + filter_path]
        require(not late or (mode is not None and fault is not None), "Late controls belong only to explicit qualification")
        try:
            self.process = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                            stderr=subprocess.PIPE, pass_fds=(fd, *self.child_read_fds),
                                            env={"PATH": ""}, start_new_session=True,
                                            preexec_fn=own_filter(self.filter) if mode is None and fault else None)
        finally:
            os.close(fd)
            for read in self.child_read_fds:
                os.close(read)
        self.started = time.monotonic_ns()

    def send(self, command=1, value=None):
        if value is None:
            value = time.monotonic_ns() + 2_000_000_000
        wire = struct.pack("<BQ", command, value)
        self.sent.extend(wire)
        self.process.stdin.write(wire)
        self.process.stdin.flush()
        return value

    def response(self):
        fd = self.process.stdout.fileno()
        response_deadline = time.monotonic() + SECONDS
        if self.mode is None:
            header = read_exact(fd, HEADER_BYTES, response_deadline)
            count = struct.unpack_from("<Q", header, 32)[0]
            require(count == 0, "Fresh standalone protocol owner unexpectedly has children")
            self.received.extend(header)
            record, size = native_record(header)
            require(size == len(header), "Standalone result extent differs")
            frame = {"kind": "native-executable", "native": record}
        else:
            header = read_exact(fd, 24, response_deadline)
            require(header[:8] == b"WSQH0001", "Unexpected original/native qualification framing")
            command, kind, size = struct.unpack_from("<IIQ", header, 8)
            require(size <= 8 * 1024 * 1024, "Qualification fixture output exceeded its bounded observation envelope")
            payload = read_exact(fd, size, response_deadline)
            self.received.extend(header + payload)
            frame = {"command": command, "kind": kind}
            pos = 0
            if kind in (1, 3):
                frame["original"], pos = original_record(payload)
            if kind in (2, 3, 4):
                items = []
                for _ in range(2 if kind == 4 else 1):
                    values = struct.unpack_from("<QQQQQQ", payload, pos)
                    footprints = list(zip(values[::2], values[1::2]))
                    record, length = native_record(payload[pos+48:])
                    items.append({"record": record, "footprints": footprints})
                    pos += 48 + length
                frame["native_results"] = items
                if kind != 4:
                    frame["native"] = items[0]["record"]
            if kind == 0:
                require(len(payload) == 32, "Malformed actual owned-fixture receipt")
                pid, tid, children, threads, owner = struct.unpack("<IIQQQ", payload)
                frame["control"] = {"pid": pid, "tid": tid, "children": children, "threads": threads, "owner": owner}
                require(owner == self.process.pid, "Fixture owner identity differs from actual process")
                pos = len(payload)
            require(pos == len(payload), "Qualification record has trailing or missing bytes")
            if kind == 3:
                require(equivalent(frame["native"], frame["original"]), "Same-process complete original child_ids mismatch")
        if self.libc_profile is not None and self.loaded_libc is None:
            self.loaded_libc = require_process(self.process.pid, self.libc_profile)
        self.frames.append(frame)
        return frame

    def request(self, command=1, value=None):
        self.send(command, value)
        return self.response()

    def idle(self):
        deadline = time.monotonic() + SECONDS
        while time.monotonic() < deadline:
            text = Path(f"/proc/{self.process.pid}/syscall").read_text()
            if text.split()[:2] == ["0", "0x0"]:
                break
            require(self.process.poll() is None, "Snapshot process ended between requests")
            time.sleep(0.001)
        require(text.split()[:2] == ["0", "0x0"], "Snapshot process did not return to actual command read")
        links = {p.name: os.readlink(p) for p in Path(f"/proc/{self.process.pid}/fd").iterdir()}
        proc_fds = {fd: path for fd, path in links.items()
                    if path.startswith(f"/proc/{self.process.pid}/task")}
        return {"syscall": text.strip(), "stack_pointer": int(text.split()[-2], 16),
                "fd_links": links, "owned_proc_descriptors": proc_fds,
                "maps": [row[2] for row in maps(self.process.pid)]}

    def retire(self, index):
        fd = self.writers[index]
        require(fd is not None, "Owned fixture pipe was already retired")
        os.write(fd, b"x")
        os.close(fd)
        self.writers[index] = None

    def finish(self, *, failed=False):
        for index, fd in enumerate(self.writers):
            if fd is not None:
                os.close(fd)
                self.writers[index] = None
        if failed and self.process.poll() is None:
            self.process.kill()
        if self.process.stdin is not None:
            try:
                self.process.stdin.close()
            except BrokenPipeError:
                pass
            self.process.stdin = None
        timed_out = False
        try:
            tail, errors = self.process.communicate(timeout=SECONDS)
        except subprocess.TimeoutExpired:
            timed_out = True
            self.process.kill()
            tail, errors = self.process.communicate(timeout=SECONDS)
        self.received.extend(tail)
        for suffix, value in (("stdin", self.sent), ("stdout", self.received), ("stderr", errors)):
            (self.directory / (self.label + "." + suffix)).write_bytes(value)
        proof = {"pid": self.process.pid, "mode": self.mode, "artifact_sha256": digest(self.raw),
                 "filter_sha256": digest(self.filter), "exit_code": self.process.returncode,
                 "loaded_libc": self.loaded_libc,
                 "extra_stdout_bytes": len(tail), "timed_out": timed_out,
                 "stdout_sha256": digest(self.received), "stderr_sha256": digest(errors),
                 "stderr_bytes": len(errors), "elapsed_ns": time.monotonic_ns() - self.started,
                 "wall_limit_seconds": SECONDS, "frames": self.frames}
        (self.directory / (self.label + ".json")).write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
        return proof


class Registers(ctypes.Structure):
    _fields_ = [(name, ctypes.c_ulonglong) for name in (
        "r15", "r14", "r13", "r12", "rbp", "rbx", "r11", "r10", "r9", "r8", "rax", "rcx", "rdx", "rsi", "rdi",
        "orig_rax", "rip", "cs", "eflags", "rsp", "ss", "fs_base", "gs_base", "ds", "es", "fs", "gs")]


def actual_task_race(process, tids, directory, deadline_ns):
    """Observe real syscall exits; never replace registers, return values, or bytes."""
    libc = ctypes.CDLL(None, use_errno=True)
    libc.ptrace.restype = ctypes.c_long
    libc.ptrace.argtypes = [ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p]
    pid = process.process.pid

    def trace(operation, data=0):
        pointer = ctypes.c_void_p(data) if isinstance(data, int) else ctypes.cast(data, ctypes.c_void_p)
        if libc.ptrace(operation, pid, None, pointer) == -1:
            raise OSError(ctypes.get_errno(), "Actual owned-child ptrace operation failed")

    def stopped():
        while time.monotonic_ns() < deadline_ns:
            waited, status = os.waitpid(pid, os.WNOHANG | 0x40000000)
            if waited:
                if not os.WIFSTOPPED(status):
                    process.process.returncode = os.waitstatus_to_exitcode(status)
                require(os.WIFSTOPPED(status), "Owned snapshot process exited during kernel race window")
                return os.WSTOPSIG(status)
            time.sleep(0.001)
        raise ValueError("Original absolute race deadline expired")

    windows, events = [], []
    trace(0x4206, 0x100001)  # SEIZE, TRACESYSGOOD | EXITKILL, this owned process only.
    attached = True
    try:
        trace(0x4207)
        stopped()
        process.send(1, deadline_ns)
        signal_to_deliver = 0
        while len(windows) < len(tids):
            trace(24, signal_to_deliver)
            stop_signal = stopped()
            signal_to_deliver = 0
            if stop_signal != (signal.SIGTRAP | 0x80):
                require(stop_signal == signal.SIGTRAP, "Unexpected signal in owned syscall trace")
                continue
            registers = Registers()
            trace(12, ctypes.byref(registers))
            returned = ctypes.c_longlong(registers.rax).value
            events.append({"syscall": registers.orig_rax, "return": returned, "ip": registers.rip})
            if registers.orig_rax != 217 or returned <= 0:
                continue
            index, tid = len(windows), tids[len(windows)]
            fd = os.open(f"/proc/{pid}/mem", os.O_RDONLY | os.O_CLOEXEC)
            try:
                raw = os.pread(fd, returned, registers.rsi)
            finally:
                os.close(fd)
            require(len(raw) == returned, "Could not observe actual completed getdents bytes")
            names, offset = [], 0
            while offset < len(raw):
                size = struct.unpack_from("<H", raw, offset+16)[0]
                require(size >= 20 and offset+size <= len(raw), "Invalid actual kernel directory record")
                names.append(raw[offset+19:offset+size].split(b"\0", 1)[0])
                offset += size
            require(str(tid).encode() in names, "Actual getdents snapshot did not contain the retiring owned task")
            (directory / f"getdents-{index}.bin").write_bytes(raw)
            process.retire(index)
            while Path(f"/proc/{pid}/task/{tid}").exists() and time.monotonic_ns() < deadline_ns:
                time.sleep(0.001)
            require(not Path(f"/proc/{pid}/task/{tid}").exists(), "Owned task did not actually disappear")
            windows.append({"tid": tid, "syscall": 217, "return": returned, "directory_fd": registers.rdi,
                            "buffer_pointer": registers.rsi, "instruction_pointer": registers.rip,
                            "kernel_bytes_sha256": digest(raw), "names_hex": [name.hex() for name in names],
                            "disappeared_before_resume_ns": time.monotonic_ns(),
                            "absolute_deadline_ns": deadline_ns})
        trace(17)
        attached = False
    finally:
        if attached:
            try:
                trace(17)
            except OSError:
                pass
        (directory / "kernel-race.json").write_text(json.dumps({"windows": windows, "events": events,
                                                                "registers_or_memory_modified": False},
                                                               indent=2, sort_keys=True) + "\n")
    frame = process.response()
    require(frame["kind"] == 3 and frame["native"]["changed_tasks"]
            and frame["original"]["changed_tasks"] and equivalent(frame["native"], frame["original"]),
            "A real disappearing task did not preserve the complete-scan retry signal")
    return frame, windows


class Qualification:
    def __init__(self, output, image, native_build):
        self.output, self.image, self.build = output, image, native_build
        reference, self.original_build = compile_original(output, image)
        self.reference = reference.read_bytes()
        require(self.original_build["libc_profile"] == self.build["libc_profile"],
                "Original and native snapshot selected different libc profiles")
        self.observations, self.protocols = [], []

    def compare_executables(self, name, *, fault=None, expired=False, repeats=2, fatal=None,
                            native_mode=None, late=False):
        directory = self.output / name
        directory.mkdir()
        actual = Process(self.image if native_mode is None else self.reference, "native", directory,
                         mode=native_mode, fault=fault, late=late)
        reference = None
        complete, frames = False, []
        try:
            reference = Process(self.reference, "original", directory, mode="original", fault=fault, late=late)
            commands = [1] * (3 if late else repeats)
            if late:
                commands += [9]
            if fatal is not None and not late:
                commands = []
            for index, command in enumerate(commands):
                deadline = (0 if expired else time.monotonic_ns() + 2_000_000_000) if command == 1 else 0
                native = actual.request(command, deadline)
                original = reference.request(command, deadline)
                if command == 1:
                    require(equivalent(native["native"], original["original"]), "Complete child_ids mismatch: " + name)
                    if name == "normal-repeated":
                        require(native["native"]["files"] == 1 and not native["native"]["changed_tasks"],
                                "This execution environment does not expose actual proc children; full snapshot qualification refused")
                    for result in native.get("native_results", []):
                        require_ranges(actual.process.pid, result["footprints"], present=False)
                native_idle, original_idle = actual.idle(), reference.idle()
                denied = fault is not None and fault[0] in ("close", "stat-and-close")
                if not denied or late:
                    require(not native_idle["owned_proc_descriptors"] and not original_idle["owned_proc_descriptors"],
                            "Ordinary snapshot path leaked a task or children descriptor")
                if actual.mode is None and frames:
                    require(native_idle["stack_pointer"] == frames[0]["native_idle"]["stack_pointer"],
                            "Normal persistent scan lost stack balance")
                frames.append({"native": native, "original": original, "native_idle": native_idle,
                               "original_idle": original_idle})
            if fatal is not None:
                deadline = time.monotonic_ns() + 2_000_000_000
                actual.send(1, deadline); reference.send(1, deadline)
            complete = True
        finally:
            a = actual.finish(failed=not complete)
            b = reference.finish(failed=not complete) if reference else None
            expected = fatal if fatal is not None else 0
            matched = complete and b is not None and all(
                not row["timed_out"] and row["exit_code"] == expected and row["extra_stdout_bytes"] == 0
                for row in (a, b))
            observation = {"name": name, "fault": list(fault) if fault else None,
                           "native_mode": native_mode or "normal-executable", "late_fault": late,
                           "same_original_outcome": matched, "frames": frames, "native": a, "original": b}
            self.observations.append(observation)
            (directory / "comparison.json").write_text(json.dumps(observation, indent=2, sort_keys=True) + "\n")
            if complete:
                require(matched, "Snapshot termination or fatal prefix differs: " + name)
        return frames

    def borrowed_owned_children(self):
        directory = self.output / "same-process-owned-children"
        directory.mkdir()
        process = Process(self.reference, "same-process", directory, mode="pair", controls=3)
        complete, observations, children = False, [], []
        try:
            for _ in range(2):
                children.append(process.request(2, 0)["control"]["pid"])
            for fd in process.child_read_fds:
                control = process.request(4, fd)["control"]
                require(Path(f"/proc/{process.process.pid}/task/{control['tid']}").is_dir(),
                        "Owned fixture did not create an actual task")
                children.append(control["pid"])
            # A newer main-thread child makes cross-task merges consume both
            # the earlier and later numeric sides of the existing sorted set.
            children.append(process.request(2, 0)["control"]["pid"])
            for _ in range(16):
                frame = process.request()
                require(frame["native"]["children"] == sorted(children)
                        and not frame["native"]["changed_tasks"] and frame["native"]["tasks"] == 4,
                        "Actual multithreaded children were omitted, duplicated or reordered")
                process.idle()
                require(not process.idle()["owned_proc_descriptors"], "Borrowed scan leaked an actual proc FD")
                for result in frame["native_results"]:
                    require_ranges(process.process.pid, result["footprints"], present=False)
                observations.append(frame)
            process.request(8, 0)
            deadline = time.monotonic() + SECONDS
            for pid in children:
                while time.monotonic() < deadline:
                    raw = Path(f"/proc/{pid}/stat").read_bytes()
                    if raw.rsplit(b")", 1)[1].split()[0] == b"Z":
                        break
                    time.sleep(0.001)
                require(raw.rsplit(b")", 1)[1].split()[0] == b"Z", "Owned child did not really become unreaped")
            frame = process.request()
            require(frame["native"]["children"] == sorted(children), "Unreaped owned children vanished from the snapshot")
            observations.append(frame)
            process.request(3, 0)
            frame = process.request()
            require(frame["native"]["children"] == [] and not frame["native"]["changed_tasks"],
                    "Reaped owned children remained in the complete snapshot")
            observations.append(frame)
            for index in range(3):
                process.retire(index)
            process.request(5, 0)
            frame = process.request()
            require(frame["native"]["tasks"] == 1 and frame["native"]["children"] == [],
                    "A later complete scan retained departed task state")
            observations.append(frame)
            complete = True
        finally:
            receipt = process.finish(failed=not complete)
            self.observations.append({"name": directory.name, "complete": complete,
                                      "same_process_comparisons": len(observations), "observations": observations,
                                      "process": receipt})
            if complete:
                require(receipt["exit_code"] == 0 and not receipt["extra_stdout_bytes"], "Owned fixture did not finish cleanly")

    def borrowed_lifetimes(self):
        directory = self.output / "independent-owned-result-lifetimes"
        directory.mkdir()
        process = Process(self.reference, "native-host", directory, mode="native", controls=1)
        complete, observation = False, {}
        try:
            process.request(2, 0)
            process.request(4, process.child_read_fds[0])
            frame = process.request(6)
            process.idle()
            ranges = []
            for item in frame["native_results"]:
                require_ranges(process.process.pid, item["footprints"], present=True)
                ranges.extend((start, start+size) for start, size in item["footprints"] if size)
            require(len(ranges) == 6 and all(a1 <= b0 or b1 <= a0
                                           for i, (a0, a1) in enumerate(ranges)
                                           for b0, b1 in ranges[i+1:]),
                    "Two owned native snapshots alias or omit actual mappings")
            held_maps = [row[2] for row in maps(process.process.pid)]
            process.request(7, 0)
            process.idle()
            for item in frame["native_results"]:
                require_ranges(process.process.pid, item["footprints"], present=False)
            observation = {"held": frame, "held_maps": held_maps,
                           "released_maps": [row[2] for row in maps(process.process.pid)]}
            process.request(3, 0); process.retire(0); process.request(5, 0)
            complete = True
        finally:
            receipt = process.finish(failed=not complete)
            self.observations.append({"name": directory.name, "complete": complete,
                                      "observation": observation, "process": receipt})
            if complete:
                require(receipt["exit_code"] == 0 and not receipt["extra_stdout_bytes"], "Owned-result release failed")

    def real_task_race(self):
        directory = self.output / "same-process-actual-task-disappearance"
        directory.mkdir()
        process = Process(self.reference, "race", directory, mode="pair", controls=2)
        complete, observation = False, {}
        try:
            controls = [process.request(4, fd)["control"] for fd in process.child_read_fds]
            process.idle()
            deadline = time.monotonic_ns() + SECONDS * 1_000_000_000
            frame, windows = actual_task_race(process, [row["tid"] for row in controls], directory, deadline)
            require(frame["native"]["children"] == sorted(row["pid"] for row in controls),
                    "Actual disappearing-task snapshot lost the independently held children")
            process.request(5, 0)
            recovered = process.request()
            require(not recovered["native"]["changed_tasks"] and recovered["native"]["children"] == frame["native"]["children"],
                    "A new complete scan did not clear the actual partial-task signal")
            observation = {"race": frame, "windows": windows, "complete_rescan": recovered}
            process.request(3, 0)
            complete = True
        finally:
            receipt = process.finish(failed=not complete)
            self.observations.append({"name": directory.name, "complete": complete,
                                      "observation": observation, "process": receipt})
            if complete:
                require(receipt["exit_code"] == 0 and not receipt["extra_stdout_bytes"], "Actual task-race fixture did not close")

    def protocol(self, name, payload, *, args=(), expected=64, records=0):
        directory = self.output / name
        directory.mkdir()
        fd = sealed_executable(self.image, name)
        try:
            result = subprocess.run([f"/proc/self/fd/{fd}", *args], input=payload, capture_output=True,
                                    pass_fds=(fd,), env={"PATH": ""}, timeout=SECONDS)
        finally:
            os.close(fd)
        (directory / "stdout.raw").write_bytes(result.stdout)
        (directory / "stderr.raw").write_bytes(result.stderr)
        require(result.returncode == expected and len(result.stdout) == HEADER_BYTES*records and not result.stderr,
                "Ordinary snapshot entry admitted a qualification command or malformed protocol")
        self.protocols.append({"name": name, "input_hex": payload.hex(), "args": list(args),
                               "exit_code": result.returncode, "stdout_bytes": len(result.stdout),
                               "stdout_sha256": digest(result.stdout)})

    def execute(self):
        self.compare_executables("normal-repeated", repeats=16)
        self.compare_executables("normal-expired", expired=True)
        faults = [("directory-open", errno.ENOENT), ("directory-open", errno.EACCES),
                  ("directory-open", errno.EINTR), ("directory-stat", errno.EIO),
                  ("directory-stat", errno.EINTR), ("getdents", errno.EIO), ("getdents", errno.EINTR),
                  ("getdents", errno.ENOENT), ("getdents", 0), ("children-open", errno.ENOENT),
                  ("children-open", errno.EACCES), ("children-read", errno.EIO),
                  ("children-read", errno.ESRCH), ("children-read", errno.ENOENT),
                  ("children-read", errno.EBADF), ("stat-and-close", errno.EACCES),
                  ("close", errno.EINTR), ("getfd", errno.EIO), ("getfd", errno.EINTR),
                  ("directory-getfd", errno.EBADF)]
        for kind, value in faults:
            self.compare_executables(f"normal-{kind}-{value}", fault=(kind, value))
        for kind, value in (("getdents", errno.EIO), ("getdents", errno.ENOENT), ("directory-open", errno.EACCES)):
            self.compare_executables(f"expired-{kind}-{value}", fault=(kind, value), expired=True)
        for kind, value, exit_code in (("close", errno.EIO, 101), ("close", errno.EBADF, 101),
                                      ("getfd", errno.EBADF, -6), ("file-getfd", errno.EBADF, -6)):
            self.compare_executables(f"normal-fatal-{kind}-{value}", fault=(kind, value), fatal=exit_code)
        for kind, value in (("getdents", errno.EIO), ("children-read", errno.ESRCH),
                            ("children-open", errno.ENOENT)):
            self.compare_executables(f"borrowed-{kind}-{value}", fault=(kind, value), native_mode="native")
        for kind, value, exit_code in (("close", errno.EIO, 101), ("getfd", errno.EBADF, -6)):
            self.compare_executables(f"borrowed-late-fatal-{kind}", fault=(kind, value),
                                     native_mode="native", fatal=exit_code, late=True)
        self.borrowed_owned_children()
        self.borrowed_lifetimes()
        self.real_task_race()
        for command in (0, 2, 3, 4, 5, 6, 7, 8, 9, 255):
            self.protocol("protocol-command-" + str(command), struct.pack("<BQ", command, 0))
        for size in (1, 4, 8):
            self.protocol("protocol-short-" + str(size), b"\x01" + bytes(size-1))
        self.protocol("protocol-no-borrowed-option", b"", args=("--borrowed",))
        self.protocol("protocol-empty", b"", expected=0)
        self.protocol("protocol-prefix-before-refusal", struct.pack("<BQ", 1, 0) + struct.pack("<BQ", 2, 0), records=1)


def source_inputs():
    paths = [p for p in HERE.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    paths.extend(ROOT / name for name in QUALIFICATION_INPUTS)
    require(all(path.is_file() and not path.is_symlink() for path in paths),
            "Snapshot qualification input is missing or linked")
    return {path: digest(path.read_bytes()) for path in paths}


def prepared_image(directory):
    directory = Path(directory)
    proof = json.loads((directory / "build.json").read_bytes())
    image = (directory / "worker-child-snapshot.elf").read_bytes()
    validate_image(image)
    require_current(proof["libc_profile"])
    artifact = proof["artifacts"]["worker-child-snapshot"]
    require(proof["schema"] == "trnm.worker-child-snapshot-build.v1" and proof["status"] == "PASS"
            and digest(image) == artifact["sha256"] and len(image) == artifact["bytes"],
            "Transferred native snapshot image differs from its actual build")
    for key, value in (("borrowed_qualification_entry_offset", BORROWED_ENTRY),
                       ("borrowed_qualification_release_offset", BORROWED_RELEASE),
                       ("normal_and_borrowed_use_same_scan_offset", SCAN_ENTRY),
                       ("normal_and_borrowed_use_same_result_builder_offset", RESULT_BUILDER)):
        require(proof[key] == value, "Transferred snapshot call contract differs: " + key)
    require(set(proof["source_inputs"]) == REQUIRED_NATIVE_INPUTS,
            "Transferred snapshot source closure is incomplete or unreviewed")
    return image, proof


def qualify(output, *, prepared=None):
    output = new_output(Path(output))
    inputs = {}
    session = None
    try:
        inputs = source_inputs()
        if prepared is None:
            from hia.platform.worker_child_snapshot.build import build
            paths, native_build = build(output / "native")
            image = paths["worker-child-snapshot"].read_bytes()
        else:
            image, native_build = prepared_image(prepared)
        for name, value in native_build["source_inputs"].items():
            path = ROOT / "hia" / name
            require(path.is_file() and not path.is_symlink() and digest(path.read_bytes()) == value
                    and inputs.get(path, value) == value,
                    "Actual native snapshot source differs: " + name)
            inputs[path] = value
        session = Qualification(output, image, native_build)
        session.execute()
        require_current(session.build["libc_profile"])
        require(all(p.is_file() and not p.is_symlink() and digest(p.read_bytes()) == value for p, value in inputs.items()),
                "Snapshot sources changed during actual qualification")
        require(all(digest(Path(path).read_bytes()) == value
                    for path, value in session.original_build["dependency_inputs"].items()),
                "Complete original snapshot dependency closure changed during qualification")
        proof = {"schema": "trnm.worker-child-snapshot-qualification.v1", "status": "PASS",
                 "source_inputs": {str(p.relative_to(ROOT)): value for p, value in inputs.items()},
                 "build": native_build, "original_build": session.original_build,
                 "observations": session.observations, "protocol_observations": session.protocols,
                 "observation_count": len(session.observations), "protocol_count": len(session.protocols),
                 "normal_elf_executed_separately": True, "same_process_full_original_compared": True,
                 "real_getdents_to_task_disappearance_windows": 2,
                 "borrowed_result_mappings_released_and_independently_observed": True,
                 "qualification_host_did_not_supply_pid_lists_or_proc_bytes": True,
                 "ordinary_native_runtime_has_host_language": False,
                 "full_descendant_owner_complete": False, "production_activation": False}
        (output / "qualification.json").write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
        return proof
    except BaseException as error:
        proof = {"schema": "trnm.worker-child-snapshot-qualification.v1", "status": "FAIL",
                 "error": repr(error),
                 "source_inputs_before_failure": {str(p.relative_to(ROOT)): value for p, value in inputs.items()},
                 "observations": session.observations if session else []}
        (output / "qualification.failed.json").write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--prepared", type=Path)
    args = parser.parse_args()
    proof = qualify(args.output, prepared=args.prepared)
    print(json.dumps({key: proof[key] for key in ("status", "observation_count", "protocol_count")}, sort_keys=True))


if __name__ == "__main__":
    main()
