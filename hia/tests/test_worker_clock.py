"""Actual GNU clock boundary, genuine HIA u128 conversion and unchanged Rust."""
from pathlib import Path
import ast
import hashlib
import os
import random
import shutil
import struct
import subprocess
import tempfile
import time
import unittest

from hia.tests.worker_retry_main_original import read_original_main
from hia.platform.worker_clock import build as owner
from hia.platform.worker_clock import elf_profile
from hia.tests.native_support import NativeModule
from hia.tests.test_worker_audit_active_scope import active_block
from hia.tools.generate_worker_clock_millis import generate
from hia.tools.ml_dsa_original import check_environment

ROOT, HERE = owner.ROOT, owner.HERE
MAIN = ROOT / "trillionnium/crates/trnm-worker-agent/src/main.rs"
MAIN_SHA256 = "479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d"
MASK = (1 << 64) - 1


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def run(directory, label, argv, *, raw=b"", timeout=60):
    directory = Path(directory)
    args = list(map(str, argv))
    (directory / (label + ".stdin.raw")).write_bytes(raw)
    start = time.monotonic()
    try:
        p = subprocess.run(args, input=raw, capture_output=True, timeout=timeout)
        stdout, stderr, code, timed_out = p.stdout, p.stderr, p.returncode, False
    except subprocess.TimeoutExpired as error:
        stdout, stderr, code, timed_out = error.stdout or b"", error.stderr or b"", None, True
    for name, data in (("stdout", stdout), ("stderr", stderr)):
        (directory / (label + "." + name + ".raw")).write_bytes(data)
    owner.save(directory / (label + ".json"), {"argv": args, "exit_code": code, "timed_out": timed_out,
               "seconds": time.monotonic() - start, "timeout_seconds": timeout,
               "stdin_sha256": digest(raw), "stdout_sha256": digest(stdout), "stderr_sha256": digest(stderr)})
    owner.require(code == 0 and not timed_out, "Actual retained clock command failed: " + label)
    return stdout, stderr


def vectors():
    seconds = {-(1 << 63), -(1 << 63) + 1, -1001, -1, 0, 1, 999, 1000,
               (1 << 31) - 1, 1 << 31, (1 << 32) - 1, 1 << 32, (1 << 63) - 1,
               ((1 << 64) - 1) // 1000, ((1 << 64) - 1) // 1000 + 1}
    for n in (1, 2, 3, 31, 32, 54, 62):
        seconds.update(((1 << n) - 1, 1 << n, (1 << n) + 1))
    result = [(s, n) for s in sorted(seconds) for n in (0, 1, 999999, 1000000, 1000001, 999000000, 999999999)]
    rng = random.Random(0x434C4F434B)
    result += [(rng.randrange(-(1 << 63), 1 << 63), rng.randrange(1000000000)) for _ in range(96)]
    return result


def request(mode, seconds=0, nanos=0, error=0):
    return struct.pack("<4Q", mode, seconds & MASK, nanos & MASK, error)


def original_source(path=MAIN):
    try:
        raw = read_original_main(path)
    except ValueError as error:
        raise ValueError("Exact original Worker source changed") from error
    owner.require(digest(raw) == MAIN_SHA256, "Exact original Worker source changed")
    body = active_block(raw, b"pub(crate) fn now_ms()")
    template = (HERE / "qualification/original.rs").read_bytes()
    marker = b"include_original_now_ms!();"
    owner.require(template.count(marker) == 1 and raw.count(b"pub(crate) fn now_ms()") == 1,
                  "Ambiguous original clock body")
    return template.replace(marker, body), body


class WorkerClock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        name = os.environ.get("HIA_WORKER_CLOCK_EVIDENCE")
        if name:
            cls.out = Path(name).absolute()
            cls.out.mkdir(parents=True, exist_ok=False)
        else:
            cls.temporary = tempfile.TemporaryDirectory(prefix="trnm-worker-clock-")
            cls.addClassCleanup(cls.temporary.cleanup)
            cls.out = Path(cls.temporary.name)
        cls.before = owner.sources()
        owner.save(cls.out / "source-before.json", cls.before)
        cls.modules, cls.calls = {}, []
        for backend in ("direct", "selfhost"):
            module = NativeModule(owner.SOURCE, backend=backend, byte_exports=("f0",))
            cls.addClassCleanup(module.close)
            cls.modules[backend] = module
            owner.save(cls.out / (backend + ".receipt.json"), module.receipt)
            shutil.copy2(module.library, cls.out / (backend + ".so"))
        cls.library, cls.build = owner.build(cls.out / "native")
        cls.fixture = cls.out / "libtrnm_clock_fixture.so"
        run(cls.out, "compile-clock-observer", ["/usr/bin/gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
             "-fPIC", "-shared", "-Wl,-z,noexecstack", HERE / "qualification/clock_fixture.c", "-o", cls.fixture])
        cls.clients = []
        for compiler, language in (("gcc", "c11"), ("g++", "c++17")):
            for optimization in ("O0", "O2"):
                name = compiler + "-" + optimization
                binary = cls.out / name
                run(cls.out, "compile-" + name, ["/usr/bin/" + compiler, "-std=" + language, "-" + optimization,
                    "-Wall", "-Wextra", "-Werror", "-I", HERE, HERE / "qualification/caller.c",
                    cls.fixture, cls.library, "-Wl,-rpath," + str(cls.out), "-Wl,-z,noexecstack", "-o", binary])
                cls.clients.append(binary)

    @classmethod
    def tearDownClass(cls):
        after = owner.sources()
        owner.save(cls.out / "source-after.json", after)
        owner.save(cls.out / "native-calls.json", cls.calls)
        owner.save(cls.out / "source-comparison.json", {"source_unchanged": cls.before == after,
                   "source_count": len(after), "scope": "source identity only; unittest outcome is independent"})
        if cls.before != after:
            raise AssertionError("Clock qualification source changed during execution")

    def native(self, backend, raw, capacity=24, scratch=b"unchanged"):
        args = [raw, b"\xa7" * capacity, scratch]
        observed = self.modules[backend].call("f0", args, timeout=60).require_returned()
        self.assertEqual(observed.abi_status, 0)
        self.assertEqual(observed.arguments[0], raw)
        self.assertEqual(observed.arguments[2], scratch)
        self.calls.append({"backend": backend, "input": raw.hex(), "capacity": capacity,
                           "status": observed.value, "output": observed.arguments[1].hex()})
        return observed.value, observed.arguments[1]

    def test_full_signed_seconds_exact_u128_milliseconds_on_both_backends(self):
        self.assertEqual(owner.SOURCE.read_text(), generate())
        for backend in self.modules:
            for seconds, nanos in vectors():
                with self.subTest(backend=backend, seconds=seconds, nanos=nanos):
                    value = seconds * 1000 + nanos // 1000000 if seconds >= 0 else 0
                    status, out = self.native(backend, struct.pack("<qQ", seconds, nanos))
                    self.assertEqual((status, out), (0, value.to_bytes(16, "little") + b"\xa7" * 8))

    def test_private_frames_capacity_precedence_and_preservation(self):
        for backend in self.modules:
            valid = struct.pack("<qQ", 0, 1000000)
            for raw in (b"", valid[:15], valid + b"x"):
                self.assertEqual(self.native(backend, raw, 0), (100, b""))
            for nanos in (1000000000, 1000000001, 1 << 63, MASK):
                for capacity in (0, 15, 16, 32):
                    self.assertEqual(self.native(backend, struct.pack("<qQ", -1, nanos), capacity),
                                     (102, b"\xa7" * capacity))
            for capacity in range(16):
                self.assertEqual(self.native(backend, valid, capacity, b""), (101, b"\xa7" * capacity))

    def test_exact_elf_profile_and_genuine_instruction_binding(self):
        from hepta import elf_shared_abi
        self.assertEqual(elf_profile._ALLOWED_UNDEFINED,
                         elf_shared_abi._ALLOWED_UNDEFINED | {"clock_gettime", "__errno_location"})
        def structure(path):
            body = ast.parse(Path(path).read_text()).body
            return ast.dump(ast.Module(body=[node for node in body if not isinstance(node, ast.Expr)
                and not (isinstance(node, ast.Assign) and any(isinstance(t, ast.Name)
                    and t.id == "_ALLOWED_UNDEFINED" for t in node.targets))], type_ignores=[]))
        self.assertEqual(structure(elf_profile.__file__), structure(elf_shared_abi.__file__))
        with self.assertRaises(elf_shared_abi.ELFSharedABIRejected):
            elf_shared_abi.inspect_owned_shared_elf(self.library.read_bytes(), owner.PUBLIC)
        self.assertEqual(owner.inspect_product(self.library, self.out / "native/conversion-renamed.o"), self.build["shape"])

    def test_ordinary_c_and_cpp_callers_clock_order_errno_and_real_time(self):
        rows = vectors()
        payload = b"".join(request(1, *row) for row in rows)
        for client in self.clients:
            raw, stderr = run(self.out, client.name + "-fixed", [client], raw=payload)
            self.assertFalse(stderr)
            self.assertEqual(len(raw), len(rows) * 80)
            for i, (seconds, nanos) in enumerate(rows):
                value = seconds * 1000 + nanos // 1000000 if seconds >= 0 else 0
                status, calls, *data = struct.unpack_from("<10Q", raw, i * 80)
                self.assertEqual((status, calls), (0, 1))
                self.assertEqual(data, [int.from_bytes(b"WWCLKR01", "little"), 3, 0,
                    seconds & MASK, nanos, value & MASK, value >> 64, 0])
            failures = b"".join(request(2, error=e) + request(1, 1, 999999999) for e in (5, 13, 22)) + request(3)
            raw, _ = run(self.out, client.name + "-refusals-and-recovery", [client], raw=failures)
            frames = [struct.unpack_from("<10Q", raw, i) for i in range(0, len(raw), 80)]
            for i, error in enumerate((5, 13, 22)):
                self.assertEqual(frames[i * 2][0:2], ((6 << 32) | error, 1))
                self.assertEqual(frames[i * 2][3:5], (1, (6 << 32) | error))
                self.assertEqual(frames[i * 2][7:9], (0, 0))
                self.assertEqual(frames[i * 2 + 1][0:2], (0, 1))
                self.assertEqual(frames[i * 2 + 1][7:9], (1999, 0))
            self.assertEqual(frames[-1], ((4 << 32) | 1, 0, *([int.from_bytes(b"\xa7" * 8, "little")] * 8)))
            before = time.time_ns() // 1000000
            live, _ = run(self.out, client.name + "-actual-clock", [client], raw=request(0))
            after = time.time_ns() // 1000000
            frame = struct.unpack("<10Q", live)
            self.assertEqual(frame[:2], (0, 1))
            actual = frame[7] + (frame[8] << 64)
            self.assertLessEqual(before, actual)
            self.assertLessEqual(actual, after)

    def test_unchanged_original_now_ms_with_actual_pinned_rust_and_clock_abi(self):
        check_environment(ROOT, os.environ)
        rust = Path(shutil.which("rustc")).resolve(strict=True)
        version, stderr = run(self.out, "rust-version", [rust, "-Vv"], timeout=15)
        self.assertFalse(stderr)
        self.assertTrue(version.startswith(b"rustc 1.95.0 "))
        self.assertIn(b"host: x86_64-unknown-linux-gnu\n", version)
        source, body = original_source()
        (self.out / "original.rs").write_bytes(source)
        (self.out / "now_ms.rs.raw").write_bytes(body)
        sysroot, _ = run(self.out, "rust-sysroot", [rust, "--print", "sysroot"], timeout=15)
        stdlib = Path(sysroot.decode().strip()) / "lib/rustlib/x86_64-unknown-linux-gnu/lib"
        libraries = sorted(stdlib.glob("*.rlib"))
        self.assertTrue(libraries)
        pinned = {str(p): owner.identity(p) for p in [rust, *libraries]}
        owner.save(self.out / "original-tools-before.json", pinned)
        binary = self.out / "original"
        run(self.out, "compile-original", [rust, "--edition=2021", "-C", "opt-level=0", self.out / "original.rs",
            "-L", "native=" + str(self.out), "-l", "dylib=trnm_clock_fixture",
            "-C", "link-arg=-Wl,-rpath," + str(self.out), "-o", binary])
        rows = vectors()
        payload = b"".join(request(1, *row) for row in rows)
        raw, stderr = run(self.out, "original-fixed-timespecs", [binary], raw=payload)
        self.assertFalse(stderr)
        self.assertEqual(len(raw), len(rows) * 32)
        for i, (seconds, nanos) in enumerate(rows):
            value = seconds * 1000 + nanos // 1000000 if seconds >= 0 else 0
            self.assertEqual(struct.unpack_from("<4Q", raw, i * 32), (0, 1, value & MASK, value >> 64))
        failures = b"".join(request(2, error=e) + request(1, -1, 999999999) for e in (5, 13, 22))
        raw, stderr = run(self.out, "original-panics-and-recovery", [binary], raw=failures)
        self.assertTrue(stderr)
        for i in range(3):
            self.assertEqual(struct.unpack_from("<4Q", raw, i * 64), (1, 1, MASK, MASK))
            self.assertEqual(struct.unpack_from("<4Q", raw, i * 64 + 32), (0, 1, 0, 0))
        self.assertEqual(pinned, {str(p): owner.identity(p) for p in [rust, *libraries]})
        check_environment(ROOT, os.environ)
        owner.save(self.out / "original-tools-after.json", pinned)

    def test_original_source_guard_and_no_unreviewed_import(self):
        with tempfile.TemporaryDirectory(prefix="clock-original-refusal-") as tmp:
            changed = Path(tmp) / "main.rs"
            changed.write_bytes(MAIN.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "Exact original Worker source changed"):
                original_source(changed)
        source = self.out / "unreviewed.c"
        source.write_text('extern int puts(const char*); unsigned long long trnm_worker_now_ms_v1(unsigned char *p) { return puts((const char*)p); }\n')
        target = self.out / "unreviewed.so"
        run(self.out, "compile-unreviewed-import", ["/usr/bin/gcc", "-shared", "-fPIC", "-Wl,-z,noexecstack",
            "-Wl,-z,relro,-z,now", "-Wl,--version-script=" + str(HERE / "owned.map"), source, "-o", target])
        with self.assertRaises(elf_profile.ELFSharedABIRejected):
            elf_profile.inspect_owned_shared_elf(target.read_bytes(), owner.PUBLIC)
