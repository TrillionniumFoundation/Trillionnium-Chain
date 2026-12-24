"""Compare real native proc/file I/O with the retained Rust owner functions."""
from __future__ import annotations

import argparse
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import select
import struct
import subprocess
import sys
import time
import tomllib

from hia.platform.build import new_output, sealed_executable
from hia.platform.worker_proc_identity.build import build
from hia.tests.test_worker_proc_identity import ORIGINAL, ORIGINAL_SHA256, stat

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MAXIMUM = 1024 * 1024
SECONDS = 5


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def reference_source():
    raw = ORIGINAL.read_bytes()
    require(sha256(raw) == ORIGINAL_SHA256, "Retained active Worker source changed")
    patterns = {
        "maximum": rb"(?m)^        const MAX_PROC_BYTES: u64 = [^\n]+;\n",
        "identity_type": rb"(?ms)^        #\[derive\([^\n]+\)\]\n        struct Identity \{\n.*?^        \}\n",
        "read_bounded": rb"(?ms)^        fn read_bounded\(path: &Path\) -> Result<Vec<u8>> \{\n.*?^        \}\n",
        "parse_identity": rb"(?ms)^        fn parse_identity\(bytes: &\[u8\]\) -> Result<Identity> \{\n.*?^        \}\n",
        "identity": rb"(?ms)^        fn identity\(pid: u32\) -> Result<Option<Identity>> \{\n.*?^        \}\n",
    }
    driver = (HERE / "rust_reference.rs").read_bytes()
    selected = {}
    for name, pattern in patterns.items():
        matches = re.findall(pattern, raw)
        require(len(matches) == 1, "Ambiguous original declaration: " + name)
        marker = ("include_original_" + name + "!();").encode()
        require(driver.count(marker) == 1, "Ambiguous original driver marker: " + name)
        driver = driver.replace(marker, matches[0])
        selected[name] = sha256(matches[0])
    return driver, selected


def compile_original(directory):
    driver, declarations = reference_source()
    source, binary = directory / "original.rs", directory / "original"
    source.write_bytes(driver)
    rustc = os.environ.get("RUSTC", "rustc")
    expected = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = subprocess.check_output([rustc, "--version"], timeout=10).decode().split()
    require(version[:2] == ["rustc", expected], "The exact retained Rust toolchain is required")
    result = subprocess.run([rustc, "--edition=2021", "-Dwarnings", source, "-o", binary],
                            capture_output=True, timeout=30)
    (directory / "rustc.stdout").write_bytes(result.stdout)
    (directory / "rustc.stderr").write_bytes(result.stderr)
    require(result.returncode == 0 and not result.stdout and not result.stderr,
            "Original fixture compilation refused; see rustc.stderr")
    return binary, {"original_source_sha256": ORIGINAL_SHA256,
                    "original_declarations_sha256": declarations,
                    "driver_sha256": sha256(driver), "rustc_version": " ".join(version),
                    "original_executable_sha256": sha256(binary.read_bytes())}


class SockFilter(ctypes.Structure):
    _fields_ = [("code", ctypes.c_ushort), ("jt", ctypes.c_ubyte),
                ("jf", ctypes.c_ubyte), ("k", ctypes.c_uint)]


class SockProgram(ctypes.Structure):
    _fields_ = [("length", ctypes.c_ushort), ("filter", ctypes.POINTER(SockFilter))]


def owned_fault(number, value):
    """Install a kernel fault in this harness-owned child only, before exec."""
    require(number in (0, 3, 257) and 0 < value <= 4095, "Unexpected qualification fault")
    if number == 0:
        rows = [(0x20, 0, 0, 0), (0x15, 0, 3, 0), (0x20, 0, 0, 16),
                (0x35, 0, 1, 3), (0x06, 0, 0, 0x50000 | value),
                (0x06, 0, 0, 0x7FFF0000)]
    else:
        rows = [(0x20, 0, 0, 0), (0x15, 0, 1, number),
                (0x06, 0, 0, 0x50000 | value), (0x06, 0, 0, 0x7FFF0000)]
    filters = (SockFilter * len(rows))(*(SockFilter(*row) for row in rows))
    program = SockProgram(len(rows), filters)
    libc = ctypes.CDLL(None, use_errno=True)

    def install():
        if libc.prctl(38, 1, 0, 0, 0) or libc.prctl(22, 2, ctypes.byref(program), 0, 0):
            raise OSError(ctypes.get_errno(), "Cannot install owned seccomp fault")

    return install


def decode(raw):
    require(len(raw) == 64 and raw[:8] == b"WPIO0001", "Incomplete native result record")
    kind, detail, requested, stage, count, pid, parent, group, start, reserved, closed = \
        struct.unpack_from("<IIIIQIIIQIq", raw, 8)
    require(reserved == 0 and kind in range(5) and stage in range(1, 5),
            "Native result shape differs")
    require(count <= MAXIMUM + 1, "Native reader exceeded original bounded take")
    require(kind == 0 or raw[32:52] == bytes(20), "Failed read exposed an identity")
    return {"outcome": kind, "detail": detail, "requested_pid": requested,
            "stage": stage, "bytes_read": count,
            "identity": {"pid": pid, "parent": parent, "group": group, "starttime": start},
            "close_return": closed}


def projection(raw):
    decode(raw)
    return raw[8:16] + raw[32:52]


def read_exact(fd, count):
    data = bytearray()
    deadline = time.monotonic() + SECONDS
    while len(data) < count:
        remaining = deadline - time.monotonic()
        require(remaining > 0 and select.select([fd], [], [], max(remaining, 0))[0],
                "Owned process output deadline expired")
        part = os.read(fd, count - len(data))
        require(bool(part), "Owned process output ended early")
        data.extend(part)
    return bytes(data)


class Qualification:
    def __init__(self, output):
        self.output = output
        self.rows = []
        self.paths, self.build = build(output / "native", with_held_fixture=True)
        self.images = {name: path.read_bytes() for name, path in self.paths.items()}
        self.original, self.original_proof = compile_original(output)

    def native(self, label, payload=b"", *, held=None, fault=None, arguments=(),
               fragments=False, expected_exit=0):
        case = self.output / label
        case.mkdir(mode=0o700)
        name = "held-reader-fixture" if held is not None else "proc-identity"
        raw = self.images[name]
        executable = sealed_executable(raw, label)
        started = time.monotonic_ns()
        proc = None
        try:
            proc = subprocess.Popen(["/proc/self/fd/" + str(executable), *arguments],
                                    stdin=held if held is not None else subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    pass_fds=(executable,), env={"PATH": ""}, cwd=case,
                                    start_new_session=True,
                                    preexec_fn=owned_fault(*fault) if fault else None)
        finally:
            os.close(executable)
        timed_out = False
        try:
            if fragments:
                for byte in payload:
                    proc.stdin.write(bytes([byte]))
                    proc.stdin.flush()
                    time.sleep(0.005)
                proc.stdin.close()
                proc.stdin = None
                stdout, stderr = proc.communicate(timeout=SECONDS)
            else:
                stdout, stderr = proc.communicate(payload if held is None else None, timeout=SECONDS)
        except subprocess.TimeoutExpired:
            timed_out = True
            proc.kill()
            stdout, stderr = proc.communicate(timeout=SECONDS)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=SECONDS)
        (case / "stdin.raw").write_bytes(payload)
        (case / "stdout.raw").write_bytes(stdout)
        (case / "stderr.raw").write_bytes(stderr)
        row = {"label": label, "entry": name, "artifact_sha256": sha256(raw),
               "stdin_sha256": sha256(payload), "stdout_sha256": sha256(stdout),
               "stdout_bytes": len(stdout), "stderr_hex": stderr.hex(),
               "exit_code": proc.returncode, "timed_out": timed_out,
               "wall_limit_seconds": SECONDS, "elapsed_ns": time.monotonic_ns() - started,
               "fault": list(fault) if fault else None, "fragmented_transport": fragments,
               "extra_arguments": list(arguments)}
        self.rows.append(row)
        (case / "receipt.json").write_text(json.dumps(row, indent=2, sort_keys=True) + "\n")
        require(not timed_out and proc.returncode == expected_exit and not stderr,
                "Native runtime failed: " + label)
        if expected_exit == 0:
            row["record"] = decode(stdout)
        else:
            require(not stdout, "Protocol refusal published a partial result")
        return stdout, row

    def oracle(self, label, operation, argument, fault=None):
        target = self.output / label
        target.mkdir(mode=0o700, exist_ok=True)
        number, error = fault or (-1, 0)
        result = subprocess.run([self.original, operation, str(argument), str(number), str(error)],
                                capture_output=True, timeout=SECONDS, env={"PATH": ""})
        (target / "original.stdout").write_bytes(result.stdout)
        (target / "original.stderr").write_bytes(result.stderr)
        require(result.returncode == 0 and not result.stderr and len(result.stdout) == 28,
                "Original process observation failed: " + label)
        return result.stdout

    def pid(self, label, pid, *, fault=None, fragments=False):
        raw, row = self.native(label, struct.pack("<I", pid), fault=fault, fragments=fragments)
        original = self.oracle(label, "pid", pid, fault)
        require(projection(raw) == original, "Native identity differs from original: " + label)
        row["original_projection_sha256"] = sha256(original)
        row["independent_original_match"] = True
        record = row["record"]
        require(record["requested_pid"] == pid, "PID transport altered requested identity")
        if record["stage"] == 1:
            require(record["close_return"] == -4096 and record["bytes_read"] == 0,
                    "Failed open invented a closed descriptor")
        else:
            expected_close = -fault[1] if fault and fault[0] == 3 else 0
            require(record["close_return"] == expected_close, "Held proc descriptor close differs")
        return raw, row

    def live_children(self):
        code = r'''
import ctypes, os, sys
assert ctypes.CDLL(None).prctl(15, b"w) Z )\n\xff", 0, 0, 0) == 0
os.write(1, b"i")
assert sys.stdin.buffer.read(1) == b"v"
assert ctypes.CDLL(None).prctl(15, b"w) R )\nname", 0, 0, 0) == 0
os.write(1, b"v")
assert sys.stdin.buffer.read(1) == b"x"
'''
        child = subprocess.Popen([sys.executable, "-IB", "-c", code], stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 start_new_session=True)
        descriptor = os.pidfd_open(child.pid)
        try:
            require(read_exact(child.stdout.fileno(), 1) == b"i", "Child invalid comm setup failed")
            invalid, row = self.pid("live-invalid-utf8", child.pid)
            require((row["record"]["outcome"], row["record"]["detail"]) == (3, 1),
                    "Actual invalid comm did not reach UTF-8 failure")
            child.stdin.write(b"v")
            child.stdin.flush()
            require(read_exact(child.stdout.fileno(), 1) == b"v", "Child valid comm setup failed")
            valid, row = self.pid("live-valid-fragmented-pid", child.pid, fragments=True)
            require(row["record"]["identity"]["pid"] == child.pid
                    and row["record"]["identity"]["parent"] == os.getpid()
                    and row["record"]["identity"]["group"] == child.pid,
                    "Live owned child identity fields differ")
            self.closed_before_publish(child.pid, projection(valid))
            child.stdin.write(b"x")
            child.stdin.flush()
            require(select.select([descriptor], [], [], SECONDS)[0] == [descriptor],
                    "Owned child did not exit within qualification deadline")
            stat_raw = Path(f"/proc/{child.pid}/stat").read_bytes()
            require(stat_raw.rsplit(b")", 1)[1].split()[0] == b"Z", "Zombie observation was not physical")
            zombie, row = self.pid("live-unreaped-zombie", child.pid)
            require(projection(zombie) == projection(valid), "Stable owned identity changed at exit")
            require(child.wait(timeout=SECONDS) == 0 and not child.stderr.read(),
                    "Owned child fixture failed")
            missing, row = self.pid("reaped-owned-child", child.pid)
            require((row["record"]["outcome"], row["record"]["detail"]) == (1, errno.ENOENT),
                    "Reaped owned child was not genuinely absent")
        finally:
            os.close(descriptor)
            if child.poll() is None:
                child.kill()
                child.wait(timeout=SECONDS)
            for stream in (child.stdin, child.stdout, child.stderr):
                stream.close()

    def closed_before_publish(self, pid, expected):
        """Hold the writer alive after read+close, then inspect its actual fd table."""
        read_fd, write_fd = os.pipe()
        executable = sealed_executable(self.images["proc-identity"], "wpio-close-observer")
        process = None
        filled = 0
        try:
            os.set_blocking(write_fd, False)
            while True:
                try:
                    filled += os.write(write_fd, b"\xA6" * 4096)
                except BlockingIOError:
                    break
            os.set_blocking(write_fd, True)
            process = subprocess.Popen([f"/proc/self/fd/{executable}"], stdin=subprocess.PIPE,
                                       stdout=write_fd, stderr=subprocess.PIPE, env={"PATH": ""},
                                       pass_fds=(executable,), start_new_session=True)
            os.close(write_fd)
            write_fd = -1
            process.stdin.write(struct.pack("<I", pid))
            process.stdin.close()
            deadline = time.monotonic() + SECONDS
            seen = ""
            while time.monotonic() < deadline:
                seen = Path(f"/proc/{process.pid}/syscall").read_text()
                if seen.split()[:2] == ["1", "0x1"]:
                    break
                require(process.poll() is None, "Native writer exited before descriptor observation")
                time.sleep(0.005)
            require(seen.split()[:2] == ["1", "0x1"], "Native writer was not physically blocked in write")
            links = {p.name: os.readlink(p) for p in Path(f"/proc/{process.pid}/fd").iterdir()}
            require(f"/proc/{pid}/stat" not in links.values(), "Proc descriptor still open at publication")
            stream = read_exact(read_fd, filled + 64)
            require(stream[:filled] == b"\xA6" * filled, "Output pipe control bytes changed")
            result = stream[filled:]
            require(projection(result) == expected and decode(result)["close_return"] == 0,
                    "Blocked native writer changed the independently observed identity")
            require(process.wait(timeout=SECONDS) == 0 and not process.stderr.read(),
                    "Blocked native writer did not complete cleanly")
            case = self.output / "close-before-publish"
            case.mkdir()
            (case / "stdout.raw").write_bytes(result)
            row = {"label": "close-before-publish", "entry": "proc-identity",
                   "blocked_syscall": seen.strip(), "held_fd_links": links,
                   "held_proc_descriptor_absent": True, "record": decode(result),
                   "stdout_sha256": sha256(result), "filled_pipe_bytes": filled,
                   "wall_limit_seconds": SECONDS}
            self.rows.append(row)
            (case / "receipt.json").write_text(json.dumps(row, indent=2, sort_keys=True) + "\n")
        finally:
            if process is not None and process.poll() is None:
                process.kill()
                process.wait(timeout=SECONDS)
            if process is not None:
                process.stdin.close()
                process.stderr.close()
            os.close(executable)
            os.close(read_fd)
            if write_fd >= 0:
                os.close(write_fd)

    def fixtures(self):
        ordinary = stat()
        maximum = stat(name=b"x" * (MAXIMUM - len(stat(name=b""))))
        require(len(maximum) == MAXIMUM, "Maximum fixture extent differs")
        frames = [
            ("valid", ordinary, 0, 0), ("empty", b"", 3, 2),
            ("utf8", ordinary + b"\xff", 3, 1),
            ("shape", b"29 no close", 3, 2), ("prefix", b"29) Z", 3, 3),
            ("empty-number", b" (x) Z", 3, 4),
            ("digit", stat(parent=b"bad"), 3, 5),
            ("overflow", stat(start=b"18446744073709551616"), 3, 6),
            ("fields", stat(count=19), 3, 7),
            ("maximum", maximum, 0, 0),
            ("maximum-utf8", maximum[:-1] + b"\xff", 3, 1),
            ("one-over", maximum + b"\xff", 4, 100),
            ("long-tail", maximum + b"q" * MAXIMUM, 4, 100),
        ]
        for label, frame, kind, detail in frames:
            path = self.output / ("fixture-" + label + ".input")
            path.write_bytes(frame)
            with path.open("rb") as stream:
                raw, row = self.native("held-" + label, held=stream)
                position = stream.tell()
            original = self.oracle("held-" + label, "path", path)
            require(projection(raw) == original, "Shared real-file reader differs from original: " + label)
            record = row["record"]
            observed = min(len(frame), MAXIMUM + 1)
            require((record["outcome"], record["detail"], record["bytes_read"],
                     record["close_return"], record["requested_pid"], position) ==
                    (kind, detail, observed, 0, 0, observed),
                    "Shared held descriptor bound/close differs: " + label)
            row.update({"actual_file_bytes": len(frame), "shared_file_offset_after": position,
                        "original_projection_sha256": sha256(original),
                        "independent_original_match": True})
        directory = self.output / "real-directory"
        directory.mkdir()
        descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            raw, row = self.native("held-real-eisdir", held=descriptor)
        finally:
            os.close(descriptor)
        original = self.oracle("held-real-eisdir", "path", directory)
        require(projection(raw) == original and row["record"]["detail"] == errno.EISDIR
                and row["record"]["stage"] == 2 and row["record"]["close_return"] == 0,
                "Physical read error was not closed and preserved")
        row.update({"independent_original_match": True, "original_projection_sha256": sha256(original)})

    def protocol_and_faults(self):
        for pid in (0, 0xFFFFFFFF):
            _, row = self.pid("absent-" + str(pid), pid)
            require(row["record"]["outcome"] == 1, "Impossible kernel PID became an identity")
        for length in range(4):
            self.native("short-pid-" + str(length), bytes(length), expected_exit=64)
        for suffix in (b"x", b"claimed-identity-record"):
            self.native("extra-input-" + str(len(suffix)), struct.pack("<I", os.getpid()) + suffix,
                        expected_exit=64)
        self.native("no-fd-runtime-option", struct.pack("<I", os.getpid()),
                    arguments=("--fd=0",), expected_exit=64)
        cases = (("open-eacces", 257, errno.EACCES), ("open-enoent", 257, errno.ENOENT),
                 ("read-eio", 0, errno.EIO), ("read-enoent", 0, errno.ENOENT),
                 ("read-esrch", 0, errno.ESRCH), ("read-ebadf", 0, errno.EBADF),
                 ("close-eio-once", 3, errno.EIO), ("close-eintr-once", 3, errno.EINTR))
        for label, number, value in cases:
            _, row = self.pid(label, os.getpid(), fault=(number, value))
            if number == 3:
                # seccomp denies the close syscall itself; exit performs final
                # descriptor teardown. This row does not claim pre-exit closure.
                require(row["record"]["outcome"] == 0, "Close failure incorrectly replaced original result")
                row["descriptor_closed_before_exit_claimed"] = False
                row["close_syscall_denied_by_owned_filter"] = True
            else:
                expected_kind = 1 if value == errno.ENOENT else 2
                require(row["record"]["outcome"] == expected_kind, "OS error was silently converted to none")

    def execute(self):
        self.live_children()
        self.fixtures()
        self.protocol_and_faults()
        for row in self.rows:
            (self.output / row["label"] / "receipt.json").write_text(
                json.dumps(row, indent=2, sort_keys=True) + "\n")


def qualify(output):
    output = new_output(Path(output))
    captures = {path: path.read_bytes() for path in
                (HERE / "qualify.py", HERE / "rust_reference.rs", ORIGINAL,
                 ROOT / "hia/tests/test_worker_proc_identity.py")}
    session = None
    try:
        session = Qualification(output)
        session.execute()
        require(all(path.read_bytes() == raw for path, raw in captures.items()),
                "Qualification source closure changed during execution")
        proof = {
            "schema": "trnm.worker-proc-identity-qualification.v1", "status": "PASS",
            "source_inputs": {str(path.relative_to(ROOT)): sha256(raw) for path, raw in captures.items()},
            "build": session.build, "original": session.original_proof,
            "observations": session.rows, "observation_count": len(session.rows),
            "independent_original_matches": sum(bool(row.get("independent_original_match"))
                                                for row in session.rows),
            "physical_live_proc_observations": 4, "bounded_file_fixtures": 14,
            "published_identity_comes_from_actual_descriptor": True,
            "normal_runtime_accepts_path_or_fd": False,
            "fixture_entry_is_production_interface": False,
            "forced_single_eintr_completion_observed": False,
            "syscall_trace_observed": False,
            "embedded_operation_deadline": False, "process_control_authority": False,
            "production_activation": False,
        }
        (output / "qualification.json").write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
        return proof
    except BaseException as error:
        failed = {"schema": "trnm.worker-proc-identity-qualification.v1", "status": "FAIL",
                  "error": repr(error), "observations": session.rows if session else []}
        (output / "qualification.failed.json").write_text(json.dumps(failed, indent=2, sort_keys=True) + "\n")
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = qualify(args.output)
    print(json.dumps({key: proof[key] for key in
                      ("status", "observation_count", "independent_original_matches")}, sort_keys=True))


if __name__ == "__main__":
    main()
