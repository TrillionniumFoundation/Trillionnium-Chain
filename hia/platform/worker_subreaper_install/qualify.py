"""Exercise one persistent native installation state against the original."""
from __future__ import annotations

import argparse
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import select
import struct
import subprocess
import time

from hia.platform.build import new_output, sealed_executable
from hia.platform.worker_proc_identity.qualify import SockFilter, SockProgram
from hia.platform.worker_subreaper_install.build import build
from hia.platform.worker_subreaper_install.original import compile_original
from hia.platform.worker_subreaper_install.libc_profile import current_profile, require_current, require_process

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SECONDS = 5
NONE = 0xFFFFFFFF


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def filter_wire(kind, value, *, targets=None):
    """The identical checked classic-BPF bytes feed both actual processes."""
    require(0 <= value <= 4095, "Unexpected kernel fault detail")
    allow, fault = (6, 0, 0, 0x7FFF0000), (6, 0, 0, 0x50000 | value)
    if kind == "self-set":
        # Only the original Some(getpid()) call is denied. Qualification's
        # actual enable with argument 1 remains available after a cached error.
        rows = [(0x20, 0, 0, 0), (0x15, 0, 5, 157), (0x20, 0, 0, 16),
                (0x15, 0, 3, 36), (0x20, 0, 0, 24), (0x15, 0, 1, NONE), fault, allow]
    elif kind == "get-property":
        rows = [(0x20, 0, 0, 0), (0x15, 0, 3, 157), (0x20, 0, 0, 16),
                (0x15, 0, 1, 37), fault, allow]
    elif kind in ("proc-open", "task-open"):
        jt, jf = (1, 0) if kind == "proc-open" else (0, 1)
        rows = [(0x20, 0, 0, 0), (0x15, 0, 3, 257), (0x20, 0, 0, 32),
                (0x45, jt, jf, 0x10000), fault, allow]
    elif kind == "proc-read":
        rows = [(0x20, 0, 0, 0), (0x15, 0, 3, 0), (0x20, 0, 0, 16),
                (0x35, 0, 1, 3), fault, allow]
    elif kind == "task-stat":
        # libc versions can use fstat or newfstatat for the same opendir check.
        rows = [(0x20, 0, 0, 0), (0x15, 1, 0, 5), (0x15, 0, 1, 262), fault, allow]
    elif kind == "task-stat-and-close":
        rows = [(0x20, 0, 0, 0), (0x15, 3, 0, 3), (0x15, 1, 0, 5),
                (0x15, 0, 2, 262), fault, (6, 0, 0, 0x50000 | errno.EIO), allow]
    elif kind == "getfd":
        rows = [(0x20, 0, 0, 0), (0x15, 0, 3, 72), (0x20, 0, 0, 24),
                (0x15, 0, 1, 1), fault, allow]
    elif kind in ("getfd-file", "getfd-directory", "getfd-pidfd"):
        # Real close=EINTR retains the descriptors opened by the original.
        # Target their roles from the sole inherited executable FD, then check
        # the actual descriptor table. Parent descriptor occupancy can vary.
        require(targets is not None and set(targets) == {"file", "directory", "pidfd"},
                "Missing actual inherited-descriptor plan")
        target = targets[kind.removeprefix("getfd-")]
        rows = [(0x20, 0, 0, 0), (0x15, 6, 0, 3), (0x15, 0, 6, 72),
                (0x20, 0, 0, 24), (0x15, 0, 4, 1), (0x20, 0, 0, 16),
                (0x15, 0, 2, target), fault, (6, 0, 0, 0x50000 | errno.EINTR), allow]
    elif kind == "proc-read-and-getfd":
        rows = [(0x20, 0, 0, 0), (0x15, 5, 0, 72), (0x15, 0, 7, 0),
                (0x20, 0, 0, 16), (0x35, 0, 5, 3),
                (6, 0, 0, 0x50000 | errno.EIO), allow,
                (0x20, 0, 0, 24), (0x15, 0, 1, 1), fault, allow]
    else:
        number = {"pidfd-open": 434, "waitid": 247, "close": 3}[kind]
        rows = [(0x20, 0, 0, 0), (0x15, 0, 1, number), fault, allow]
    return b"".join(struct.pack("<HBBI", *row) for row in rows)


def own_filter(raw):
    libc = ctypes.CDLL(None, use_errno=True)

    def install():
        rows = [list(struct.unpack_from("<HBBI", raw, offset)) for offset in range(0, len(raw), 8)]
        for row in rows:
            if row[3] == NONE:
                row[3] = os.getpid()
        filters = (SockFilter * len(rows))(*(SockFilter(*row) for row in rows))
        program = SockProgram(len(rows), filters)
        if libc.prctl(38, 1, 0, 0, 0) or libc.prctl(22, 2, ctypes.byref(program), 0, 0):
            raise OSError(ctypes.get_errno(), "Cannot install owned qualification filter")

    return install


def decode(raw):
    require(len(raw) == 128 and raw[:8] == b"WSUB0001", "Incomplete native install record")
    command, failed, stage, detail, cache, cached_error, ordinal, attempts, own, prop = \
        struct.unpack_from("<IIIIIIQQII", raw, 8)
    pid, parent, group, start = struct.unpack_from("<IIIQ", raw, 56)
    reader, reader_detail, reserved = struct.unpack_from("<III", raw, 76)
    proc_close, task_close, pidfd_close, waited, reserved_tail = struct.unpack_from("<qqqqQ", raw, 88)
    require(reserved == 0 and reserved_tail == 0 and failed in (0, 1) and cache in (0, 1, 2),
            "Unexpected native install observation shape")
    require(command in range(1, 12) and stage in range(1, 12), "Unexpected native operation/stage")
    require(reader in (NONE, 0, 1, 2, 3, 4), "Unexpected owned reader result")
    require(reader == 0 or raw[56:76] == bytes(20), "Unsuccessful reader exposed stale identity")
    return {"command": command, "failed": failed, "stage": stage, "detail": detail,
            "cache": cache, "cached_errno": cached_error, "ordinal": ordinal,
            "set_attempts": attempts, "self_pid": own, "subreaper": prop,
            "identity": {"pid": pid, "parent": parent, "group": group, "starttime": start},
            "reader_outcome": reader, "reader_detail": reader_detail,
            "proc_close": proc_close, "task_close": task_close, "pidfd_close": pidfd_close,
            "wait_return": waited}


def projection(raw):
    decode(raw)
    return raw[8:48] + raw[52:56] + raw[76:80] + raw[112:120] + raw[80:84] + bytes(4)


def read_exact(fd, count):
    output = bytearray()
    deadline = time.monotonic() + SECONDS
    while len(output) < count:
        remaining = deadline - time.monotonic()
        require(remaining > 0 and select.select([fd], [], [], max(remaining, 0))[0],
                "Installation owner response deadline expired")
        raw = os.read(fd, count - len(output))
        require(bool(raw), "Installation owner exited before a complete response")
        output.extend(raw)
    return bytes(output)


def descriptor_targets(executable_fd):
    require(executable_fd >= 3, "Qualification requires three actual standard descriptors")
    occupied = {0, 1, 2, executable_fd}
    targets = {}
    for role in ("file", "directory", "pidfd"):
        target = next(fd for fd in range(3, 7) if fd not in occupied)
        targets[role] = target
        occupied.add(target)
    return targets


def require_guard_ownership(row):
    for observer in ("native_idle", "original_idle"):
        links, targets = row[observer]["fd_links"], row[observer]["descriptor_targets"]
        require(links[str(targets["file"])].endswith("/stat")
                and links[str(targets["directory"])].endswith("/task")
                and links[str(targets["pidfd"])] == "anon_inode:[pidfd]",
                "Guard-target descriptors do not match real File/DirStream/pidfd ownership")


class Process:
    def __init__(self, raw, label, directory, *, native, qualification, fault):
        self.raw, self.label, self.directory = raw, label, directory
        self.native = native
        self.libc_profile = current_profile() if not native else None
        self.loaded_libc = None
        self.sent, self.received = bytearray(), bytearray()
        self.observations = []
        fd = sealed_executable(raw, label)
        self.executable_fd = fd
        self.descriptor_targets = descriptor_targets(fd)
        self.filter = filter_wire(*fault, targets=self.descriptor_targets) if fault else b""
        args = [f"/proc/self/fd/{fd}"]
        if not native:
            fault_path = "-"
            if fault:
                fault_path = str(directory / "filter.bin")
                Path(fault_path).write_bytes(self.filter)
            args += ["qualification" if qualification else "normal", fault_path]
        try:
            self.process = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                            stderr=subprocess.PIPE, pass_fds=(fd,), env={"PATH": ""},
                                            start_new_session=True,
                                            preexec_fn=own_filter(self.filter) if native and fault else None)
        finally:
            os.close(fd)
        self.started = time.monotonic_ns()

    def request(self, command):
        self.send(command)
        raw = read_exact(self.process.stdout.fileno(), 128 if self.native else 64)
        self.received.extend(raw)
        if self.libc_profile is not None and self.loaded_libc is None:
            self.loaded_libc = require_process(self.process.pid, self.libc_profile)
        return raw

    def send(self, command):
        self.sent.append(command)
        self.process.stdin.write(bytes([command]))
        self.process.stdin.flush()

    def idle(self):
        deadline = time.monotonic() + SECONDS
        text = ""
        while time.monotonic() < deadline:
            text = Path(f"/proc/{self.process.pid}/syscall").read_text()
            if text.split()[:2] == ["0", "0x0"]:
                break
            require(self.process.poll() is None, "Installation owner exited between requests")
            time.sleep(0.001)
        require(text.split()[:2] == ["0", "0x0"], "Installation owner did not return to its input boundary")
        fields = text.split()
        links = {path.name: os.readlink(path) for path in Path(f"/proc/{self.process.pid}/fd").iterdir()}
        owned = sorted(value for value in links.values()
                       if value in (f"/proc/{self.process.pid}/stat", f"/proc/{self.process.pid}/task")
                       or value == "anon_inode:[pidfd]")
        mapping = []
        if self.native:
            for line in Path(f"/proc/{self.process.pid}/maps").read_text().splitlines():
                words = line.split()
                if len(words) == 5 and words[1] == "rw-p" and words[3:] == ["00:00", "0"]:
                    begin, end = (int(value, 16) for value in words[0].split("-"))
                    mapping.append({"start": begin, "end": end, "bytes": end - begin})
            require(len(mapping) == 1 and mapping[0]["bytes"] == 1114112,
                    "Native owner did not retain exactly one bounded private mapping")
        return {"blocked_syscall": text.strip(), "stack_pointer": int(fields[-2], 16),
                "instruction_pointer": int(fields[-1], 16), "fd_links": links,
                "owned_descriptors_still_open": owned, "private_mapping": mapping,
                "descriptor_targets": self.descriptor_targets, "inherited_executable_fd": self.executable_fd}

    def finish(self, *, failed=False):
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
            extra, errors = self.process.communicate(timeout=SECONDS)
        except subprocess.TimeoutExpired:
            timed_out = True
            self.process.kill()
            extra, errors = self.process.communicate(timeout=SECONDS)
        self.received.extend(extra)
        (self.directory / (self.label + ".stdin")).write_bytes(self.sent)
        (self.directory / (self.label + ".stdout")).write_bytes(self.received)
        (self.directory / (self.label + ".stderr")).write_bytes(errors)
        proof = {"pid": self.process.pid, "artifact_sha256": digest(self.raw),
                 "loaded_libc": self.loaded_libc, "descriptor_targets": self.descriptor_targets,
                 "inherited_executable_fd": self.executable_fd, "filter_sha256": digest(self.filter),
                 "stdin_sha256": digest(self.sent), "stdout_sha256": digest(self.received),
                 "stderr_sha256": digest(errors), "stderr_bytes": len(errors),
                 "extra_stdout_bytes": len(extra),
                 "exit_code": self.process.returncode, "timed_out": timed_out,
                 "elapsed_ns": time.monotonic_ns() - self.started, "wall_limit_seconds": SECONDS}
        (self.directory / (self.label + ".receipt.json")).write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
        return proof


class Qualification:
    def __init__(self, output):
        self.output, self.histories, self.refusals = output, [], []
        paths, self.build = build(output / "native", with_qualification=True)
        self.images = {name: path.read_bytes() for name, path in paths.items()}
        reference, self.original_build = compile_original(output)
        self.original = reference.read_bytes()
        require(self.original_build["libc_profile"] == self.build["libc_profile"],
                "Original and native install selected different libc profiles")

    def history(self, name, commands, *, qualification=False, fault=None, expected_failure=None,
                terminal_command=None, terminal_exit=101,
                terminal_diagnostic=b"unexpected error during closedir"):
        directory = self.output / name
        directory.mkdir()
        native_image = self.images["install-qualification" if qualification else "worker-install"]
        native = Process(native_image, "native", directory, native=True,
                         qualification=qualification, fault=fault)
        filter_raw = native.filter
        original = None
        rows = []
        complete = False
        denied_close = fault[1] if fault and fault[0] == "close" else None
        if fault and fault[0] in ("getfd-file", "getfd-directory", "getfd-pidfd"):
            denied_close = errno.EINTR
        try:
            original = Process(self.original, "original", directory, native=False,
                               qualification=qualification, fault=fault)
            require(native.filter == original.filter
                    and native.descriptor_targets == original.descriptor_targets,
                    "Native/original inherited-descriptor plans or fault bytes differ")
            for ordinal, command in enumerate(commands, 1):
                actual = native.request(command)
                expected = original.request(command)
                require(projection(actual) == expected, f"Complete original install mismatch: {name}/{ordinal}")
                record = decode(actual)
                require(record["ordinal"] == ordinal and record["command"] == command,
                        "Persistent owner lost its command sequence")
                if command == 1:
                    require(record["self_pid"] == native.process.pid, "Native self PID came from an external value")
                    require(record["set_attempts"] == 1, "Original once-only installation was repeated")
                if record["reader_outcome"] == 0:
                    raw = Path(f"/proc/{native.process.pid}/stat").read_bytes()
                    prefix, fields = raw.rsplit(b")", 1)
                    pieces = fields.split()
                    identity = {"pid": int(prefix.split(b" ", 1)[0]), "parent": int(pieces[1]),
                                "group": int(pieces[2]), "starttime": int(pieces[19])}
                    require(record["identity"] == identity, "Native private self identity differs from physical procfs")
                native_idle, original_idle = native.idle(), original.idle()
                if command in (6, 7, 8):
                    denied_close = {6: errno.EIO, 7: errno.EBADF, 8: errno.EINTR}[command]
                if fault and fault[0] == "task-stat-and-close":
                    require(record["failed"] == 1 and record["stage"] == 5
                            and record["detail"] == self.build["libc_profile"]["failed_construction_detail"]
                            and record["proc_close"] == record["task_close"] == -errno.EIO
                            and record["pidfd_close"] == -4096,
                            "Failed opendir cleanup differs from the selected exact libc errno contract")
                    require(len(native_idle["owned_descriptors_still_open"]) == 2 * ordinal
                            and len(original_idle["owned_descriptors_still_open"]) == 2 * ordinal,
                            "Failed-construction close errors were not observed separately")
                elif denied_close is None or command != 1:
                    require(not native_idle["owned_descriptors_still_open"]
                            and not original_idle["owned_descriptors_still_open"],
                            "An ordinary install path leaked an owned descriptor")
                    for field in ("proc_close", "task_close", "pidfd_close"):
                        require(record[field] in (0, -4096), "Uninjected close failed")
                else:
                    require(command == 1 and record["failed"] == 0
                            and record["proc_close"] == record["task_close"] == record["pidfd_close"] == -denied_close,
                            "Close error replaced the original successful installation")
                    prior = len(rows[-1]["native_idle"]["owned_descriptors_still_open"]) if rows else 0
                    require(len(native_idle["owned_descriptors_still_open"]) == prior + 3
                            and len(original_idle["owned_descriptors_still_open"]) == prior + 3,
                            "Filter-denied close observation differs from real open descriptors")
                if rows:
                    require(native_idle["stack_pointer"] == rows[0]["native_idle"]["stack_pointer"]
                            and native_idle["private_mapping"] == rows[0]["native_idle"]["private_mapping"],
                            "Private reader bridge drifted its stack or mapping across calls")
                require(native_idle["stack_pointer"] % 16 == 0, "Native owner stack lost its entry alignment")
                if expected_failure is not None and command == 1:
                    require((record["failed"], record["stage"], record["detail"]) == expected_failure,
                            "Kernel fault did not reach the intended original boundary")
                rows.append({"record": record, "native_projection_sha256": digest(projection(actual)),
                             "original_projection_sha256": digest(expected),
                             "native_idle": native_idle, "original_idle": original_idle})
            if terminal_command is not None:
                native.send(terminal_command)
                original.send(terminal_command)
            complete = True
        finally:
            native_proof = native.finish(failed=not complete)
            original_proof = original.finish(failed=not complete) if original is not None else None
            expected_exit = terminal_exit if terminal_command is not None else 0
            final_match = complete and original_proof is not None and all(
                not proof["timed_out"] and proof["exit_code"] == expected_exit and proof["extra_stdout_bytes"] == 0
                for proof in (native_proof, original_proof)) and native_proof["stderr_bytes"] == 0
            if complete and terminal_command is not None:
                final_match = final_match and terminal_diagnostic in (directory / "original.stderr").read_bytes()
            history = {"name": name, "commands": list(commands), "qualification_entry": qualification,
                       "fault": list(fault) if fault else None, "filter_sha256": digest(filter_raw),
                       "complete_original_match": final_match, "records": rows,
                       "native": native_proof, "original": original_proof,
                       "terminal_command": terminal_command, "expected_terminal_exit": expected_exit,
                       "filter_denied_close_is_not_pre_exit_closure": denied_close is not None}
            self.histories.append(history)
            (directory / "history.json").write_text(json.dumps(history, indent=2, sort_keys=True) + "\n")
            if complete:
                require(final_match, "Installation owner termination differs from original: " + name)
        return rows

    def protocol(self, label, payload, *, arguments=(), expected_exit=64, expected_records=0):
        directory = self.output / label
        directory.mkdir()
        raw = self.images["worker-install"]
        fd = sealed_executable(raw, label)
        try:
            process = subprocess.run([f"/proc/self/fd/{fd}", *arguments], input=payload,
                                     capture_output=True, timeout=SECONDS, pass_fds=(fd,), env={"PATH": ""})
        finally:
            os.close(fd)
        (directory / "stdout.raw").write_bytes(process.stdout)
        (directory / "stderr.raw").write_bytes(process.stderr)
        require(process.returncode == expected_exit and not process.stderr
                and len(process.stdout) == 128 * expected_records,
                "Ordinary install protocol admitted a qualification control")
        row = {"label": label, "input_hex": payload.hex(), "arguments": list(arguments),
               "exit_code": process.returncode, "stdout_bytes": len(process.stdout),
               "stdout_sha256": digest(process.stdout)}
        self.refusals.append(row)
        (directory / "receipt.json").write_text(json.dumps(row, indent=2, sort_keys=True) + "\n")

    def execute(self):
        self.history("repeated-original-install", [1] * 128, expected_failure=(0, 8, 0))
        rows = self.history("property-recheck-and-recovery", [1, 1, 2, 1, 1, 3, 1], qualification=True)
        require([(r["record"]["failed"], r["record"]["stage"]) for r in rows] ==
                [(0, 8), (0, 8), (0, 9), (1, 3), (1, 3), (0, 9), (0, 8)],
                "Each-call property recheck or recovery changed")
        rows = self.history("physical-invalid-comm-and-recovery", [1, 4, 1, 1, 5, 1], qualification=True)
        require([r["record"]["stage"] for r in rows] == [8, 10, 4, 4, 10, 8]
                and all(rows[i]["record"]["reader_outcome"] == 3 and rows[i]["record"]["reader_detail"] == 1
                        for i in (2, 3)), "Ordinary reader errors did not return to the persistent owner")
        self.history("property-enabled-before-first-call", [3, 1, 1], qualification=True)
        rows = self.history("cached-set-permission-after-kernel-recovery", [1, 3, 1, 1],
                            qualification=True, fault=("self-set", errno.EACCES), expected_failure=(1, 1, errno.EACCES))
        require(rows[1]["record"]["subreaper"] == 1
                and all(r["record"]["cache"] == 2 and r["record"]["set_attempts"] == 1 for r in rows),
                "Initial failure cache was lost after actual kernel property recovery")
        self.history("cached-set-interrupted", [1, 3, 1], qualification=True,
                     fault=("self-set", errno.EINTR), expected_failure=(1, 1, errno.EINTR))
        self.history("set-fake-success-is-not-installed", [1, 1],
                     fault=("self-set", 0), expected_failure=(1, 3, 0))
        faults = [
            ("query-eacces", "get-property", errno.EACCES, 2),
            ("query-einval", "get-property", errno.EINVAL, 2),
            ("query-fake-success", "get-property", 0, 3),
            ("proc-open-enoent", "proc-open", errno.ENOENT, 4),
            ("proc-open-eacces", "proc-open", errno.EACCES, 4),
            ("proc-read-eio", "proc-read", errno.EIO, 4),
            ("proc-read-esrch", "proc-read", errno.ESRCH, 4),
            ("proc-read-enoent", "proc-read", errno.ENOENT, 4),
            ("proc-read-ebadf", "proc-read", errno.EBADF, 4),
            ("task-open-enoent", "task-open", errno.ENOENT, 5),
            ("task-open-eacces", "task-open", errno.EACCES, 5),
            ("task-open-eintr", "task-open", errno.EINTR, 5),
            ("task-stat-eio", "task-stat", errno.EIO, 5),
            ("task-stat-eintr", "task-stat", errno.EINTR, 5),
            ("pidfd-unsupported", "pidfd-open", errno.ENOSYS, 6),
            ("pidfd-einval", "pidfd-open", errno.EINVAL, 6),
            ("pidfd-eperm", "pidfd-open", errno.EPERM, 6),
            ("wait-unavailable", "waitid", errno.EINVAL, 7),
            ("wait-unsupported", "waitid", errno.ENOSYS, 7),
            ("wait-fake-success", "waitid", 0, 7),
        ]
        for name, kind, error, stage in faults:
            self.history(name, [1, 1], fault=(kind, error), expected_failure=(1, stage, error))
        self.history("close-denied-eintr", [1, 1], fault=("close", errno.EINTR), expected_failure=(0, 8, 0))
        self.history("failed-opendir-stat-eacces-and-close-eio", [1, 1],
                     fault=("task-stat-and-close", errno.EACCES),
                     expected_failure=(1, 5, self.build["libc_profile"]["failed_construction_detail"]))
        for label, value, command in (("eio", errno.EIO, 6), ("ebadf", errno.EBADF, 7)):
            self.history("directory-drop-" + label, [], fault=("close", value), terminal_command=1)
            self.history("published-prefix-before-directory-drop-" + label, [1, 1, 1, command],
                         qualification=True, terminal_command=1)
        self.history("published-prefix-before-close-eintr", [1, 1, 1, 8, 1, 1],
                     qualification=True)
        io_safety = b"IO Safety violation: owned file descriptor already closed"
        self.history("file-getfd-ebadf", [], fault=("getfd", errno.EBADF),
                     terminal_command=1, terminal_exit=-6, terminal_diagnostic=io_safety)
        self.history("published-prefix-before-file-getfd-ebadf", [1, 1, 1, 9],
                     qualification=True, terminal_command=1, terminal_exit=-6,
                     terminal_diagnostic=io_safety)
        for label, value, command in (("eio", errno.EIO, 10), ("eintr", errno.EINTR, 11)):
            self.history("file-and-pidfd-getfd-" + label, [1, 1], fault=("getfd", value),
                         expected_failure=(0, 8, 0))
            self.history("published-prefix-before-getfd-" + label, [1, 1, 1, command, 1, 1],
                         qualification=True)
        rows = self.history("directory-does-not-use-ownedfd-getfd", [1],
                            fault=("getfd-directory", errno.EBADF), expected_failure=(0, 8, 0))
        require_guard_ownership(rows[0])
        for label, kind in (("file", "getfd-file"), ("pidfd", "getfd-pidfd"),
                            ("proc-read-error", "proc-read-and-getfd")):
            self.history(label + "-ownedfd-getfd-ebadf", [], fault=(kind, errno.EBADF),
                         terminal_command=1, terminal_exit=-6, terminal_diagnostic=io_safety)
        held = []
        try:
            for _ in range(4):
                held.append(os.open(os.devnull, os.O_RDONLY | os.O_CLOEXEC))
            rows = self.history("parent-descriptors-directory-guard", [1],
                                fault=("getfd-directory", errno.EBADF), expected_failure=(0, 8, 0))
            require_guard_ownership(rows[0])
            expected_targets = rows[0]["native_idle"]["descriptor_targets"]
            for label in ("file", "pidfd"):
                self.history("parent-descriptors-" + label + "-guard", [],
                             fault=("getfd-" + label, errno.EBADF), terminal_command=1,
                             terminal_exit=-6, terminal_diagnostic=io_safety)
                for observer in ("native", "original"):
                    require(self.histories[-1][observer]["descriptor_targets"] == expected_targets,
                            "Parent-descriptor regression changed its measured ownership plan")
        finally:
            for fd in held:
                os.close(fd)
        for command in (0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 255):
            self.protocol("protocol-" + str(command), bytes([command]))
        self.protocol("no-runtime-qualification-option", b"\x01", arguments=("--qualification",))
        self.protocol("valid-then-forbidden-control", bytes([1, 2]), expected_records=1)
        self.protocol("empty-stream", b"", expected_exit=0)


def qualify(output):
    output = new_output(Path(output))
    inputs = {path: digest(path.read_bytes()) for path in HERE.rglob("*")
              if path.is_file() and "__pycache__" not in path.parts}
    test_source = ROOT / "hia/tests/test_worker_subreaper_install.py"
    inputs[test_source] = digest(test_source.read_bytes())
    session = None
    try:
        session = Qualification(output)
        session.execute()
        require_current(session.build["libc_profile"])
        require(all(not path.is_symlink() and digest(path.read_bytes()) == value for path, value in inputs.items()),
                "Install source changed during qualification")
        require(all(digest(Path(path).read_bytes()) == value
                    for path, value in session.original_build["dependency_inputs"].items()),
                "Original dependency closure changed during qualification")
        proof = {"schema": "trnm.worker-subreaper-install-qualification.v1", "status": "PASS",
                 "source_inputs": {str(path.relative_to(ROOT)): value for path, value in inputs.items()},
                 "build": session.build,
                 "original_build": {**session.original_build, "complete_original_install_executed": True},
                 "histories": session.histories, "protocol_observations": session.refusals,
                 "history_count": len(session.histories),
                 "original_matched_install_records": sum(len(row["records"]) for row in session.histories),
                 "protocol_observation_count": len(session.refusals),
                 "ordinary_fd_closure_observed": True, "continuous_private_state_observed": True,
                 "reader_stack_balance_and_mapping_stability_observed": True,
                 "file_and_pidfd_ebadf_io_safety_abort_observed": True,
                 "directory_has_no_extra_ownedfd_guard_observed": True,
                 "actual_subreaper_property_recheck_observed": True,
                 "first_set_failure_cache_after_kernel_recovery_observed": True,
                 "normal_runtime_accepts_external_pid_or_identity": False,
                 "full_descendant_owner_complete": False, "native_command_deadline_owner_complete": False,
                 "production_activation": False}
        (output / "qualification.json").write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
        return proof
    except BaseException as error:
        proof = {"schema": "trnm.worker-subreaper-install-qualification.v1", "status": "FAIL",
                 "error": repr(error), "histories": session.histories if session else []}
        (output / "qualification.failed.json").write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = qualify(args.output)
    print(json.dumps({key: proof[key] for key in ("status", "history_count", "original_matched_install_records",
                                                "protocol_observation_count")}, sort_keys=True))


if __name__ == "__main__":
    main()
