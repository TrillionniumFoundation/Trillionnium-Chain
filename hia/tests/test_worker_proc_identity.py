"""Execute the unchanged Worker identity parser and both native emitters."""
import hashlib
import json
import os
from pathlib import Path
import random
import re
import select
import struct
import subprocess
import sys
import tempfile
import tomllib
import unittest

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/worker_agent/proc_identity.hepta"
ORIGINAL = ROOT / "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs"
DRIVER = Path(__file__).with_name("rust_worker_proc_identity.rs")
ORIGINAL_SHA256 = "c22179eee51a6d0bc5fd980c45eba7c02d554d2a8ff41ee51868c7bf69629040"
MAX_INPUT = 1024 * 1024
WHITESPACE = "\t\n\v\f\r \u0085\u00a0\u1680" + "".join(map(chr, range(0x2000, 0x200B))) + "\u2028\u2029\u202f\u205f\u3000"


def fixture_source():
    source = ORIGINAL.read_bytes()
    if hashlib.sha256(source).hexdigest() != ORIGINAL_SHA256:
        raise ValueError("Frozen active Worker process owner changed")
    identity, = re.findall(rb"(?ms)^        #\[derive\([^\n]+\)\]\n        struct Identity \{\n.*?^        \}\n", source)
    parser, = re.findall(rb"(?ms)^        fn parse_identity\(bytes: &\[u8\]\) -> Result<Identity> \{\n.*?^        \}\n", source)
    # This is the active parser used by the owned proc reader, not a parallel model.
    if source.count(b"Ok(bytes) => Ok(Some(parse_identity(&bytes)?)),") != 1:
        raise ValueError("Active original proc identity call changed")
    driver = DRIVER.read_bytes()
    for marker, body in ((b"include_original_identity!();", identity),
                         (b"include_original_parse_identity!();", parser)):
        if driver.count(marker) != 1:
            raise ValueError("Ambiguous original identity fixture insertion")
        driver = driver.replace(marker, body)
    return driver, hashlib.sha256(identity + parser).hexdigest()


def original_observations(directory, frames):
    driver, selected_digest = fixture_source()
    source = directory / "worker_proc_identity.rs"
    binary = directory / "worker_proc_identity"
    source.write_bytes(driver)
    rustc = os.environ.get("RUSTC", "rustc")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = subprocess.check_output([rustc, "--version"], timeout=10).decode().split()
    if version[:2] != ["rustc", pin]:
        raise ValueError("The exact retained Rust toolchain is required")
    subprocess.run([rustc, "--edition=2021", "-Dwarnings", str(source), "-o", str(binary)],
                   check=True, capture_output=True, timeout=30)
    wire = b"".join(struct.pack("<I", len(raw)) + raw for raw in frames)
    result = subprocess.run([str(binary)], input=wire, check=True,
                            capture_output=True, timeout=20)
    if result.stderr or len(result.stdout) != 24 * len(frames):
        raise ValueError("Incomplete original Worker identity output")
    observations = [struct.unpack_from("<I", result.stdout, offset)[0:1] +
                    (result.stdout[offset + 4:offset + 24],)
                    for offset in range(0, len(result.stdout), 24)]
    return observations, {
        "original_source_sha256": ORIGINAL_SHA256,
        "original_declarations_sha256": selected_digest,
        "fixture_sha256": hashlib.sha256(driver).hexdigest(),
        "original_executable_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
        "input_sha256": hashlib.sha256(wire).hexdigest(),
        "output_sha256": hashlib.sha256(result.stdout).hexdigest(),
        "cases": len(frames),
    }


def stat(pid=b"29", parent=b"17", group=b"29", start=b"987654321", *,
         name=b"command with ) spaces", delimiter=b" ", trailing=b"", count=20):
    fields = [b"Z", parent, group, *([b"0"] * 16), start]
    return pid + b" (" + name + b")" + delimiter + delimiter.join(fields[:count]) + trailing


def scripted_frames():
    ordinary = stat()
    cases = [ordinary, stat(pid=b"0", parent=b"0", group=b"0", start=b"0"),
             stat(pid=b"4294967295", parent=b"4294967295", group=b"4294967295", start=b"18446744073709551615"),
             stat(pid=b"+29", parent=b"+17", group=b"+29", start=b"+987654321"),
             b"29 no opening parenthesis)" + ordinary.rsplit(b")", 1)[1],
             stat(name=b"a) Z 1 2\n() x", trailing=b"\n"),
             stat(trailing=b" bogus nonnumeric ignored extras \x00"),
             b"", b"29 (missing", b"29) Z", b" (x) Z", b"+ (x) Z", b"x (x) Z",
             stat(count=19), stat(parent=b"bad", count=19),
             ordinary + b")", ordinary + b"\xff", b"\xff", b")", b" )"]
    for whitespace in WHITESPACE:
        sep = whitespace.encode()
        cases.extend((stat(delimiter=sep), stat(delimiter=sep * 3, trailing=sep),
                      stat(name=("名" + whitespace + ")字").encode(), delimiter=sep)))
    # Rust's Unicode White_Space excludes these, unlike some language split APIs.
    for nonspace in ("\x1c", "\x1d", "\x1e", "\x1f", "\u180e", "\u200b", "\ufeff"):
        cases.append(stat(delimiter=nonspace.encode()))
    numerals = [b"", b"+", b"-0", b"-1", b"++1", b"+1", b"1_0", b" 1", b"1 ",
                b"4294967295", b"4294967296", b"42949672960x", b"429496729x0",
                b"18446744073709551615", b"18446744073709551616", b"184467440737095516160x",
                b"000000000000000000000000000000001", b"+000000000000000000000000000000001",
                b"9" * 100, b"0" * 100, "１".encode(), b"\x00", b"\xff"]
    for number in numerals:
        for field in ("pid", "parent", "group", "start"):
            cases.append(stat(**{field: number}))
    # Specific precedence: UTF-8, final ')', first ASCII prefix space, PID,
    # field cardinality, parent, group, starttime. Later failures cannot win.
    cases.extend((b"x)", b"x (y)", stat(parent=b"x", group=b"9" * 100),
                  stat(parent=b"9" * 100, group=b"x"), stat(group=b"x", start=b"9" * 100),
                  stat(start=b"x", trailing=b"\xff"), ordinary.replace(b"29 (", b"29\t("),
                  stat(name=b"a\x00b", trailing=b"\n\n")))
    rng = random.Random(0x57504931)
    for _ in range(160):
        numbers = [str(rng.randrange(1 << 32)).encode() for _ in range(3)]
        start = str(rng.randrange(1 << 64)).encode()
        name = "".join(rng.choice("abc ()\n\t雪😀\0") for _ in range(rng.randrange(40))).encode()
        sep = "".join(rng.choice(WHITESPACE) for _ in range(1, 5)).encode()
        cases.append(stat(*numbers, start, name=name, delimiter=sep))
    large = stat(name=b"x" * (MAX_INPUT - len(stat(name=b"")) - 1), trailing=b"\n")
    if len(large) != MAX_INPUT:
        raise AssertionError("Maximum original proc input vector differs")
    cases.append(large)
    return cases


def live_child_frames(test):
    code = r'''
import ctypes, os, sys
assert ctypes.CDLL(None).prctl(15, b"w) Z )\n\xff", 0, 0, 0) == 0
os.write(1, b"invalid\n")
assert sys.stdin.buffer.read(1) == b"v"
assert ctypes.CDLL(None).prctl(15, b"w) R )\nname", 0, 0, 0) == 0
os.write(1, b"valid\n")
assert sys.stdin.buffer.read(1) == b"x"
'''
    rows = []
    with subprocess.Popen([sys.executable, "-IB", "-c", code], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          start_new_session=True) as child:
        descriptor = None
        try:
            descriptor = os.pidfd_open(child.pid)
            path = Path("/proc") / str(child.pid) / "stat"
            for expected, resume in ((b"invalid\n", b"v"), (b"valid\n", b"x")):
                test.assertEqual(select.select([child.stdout], [], [], 10)[0], [child.stdout])
                test.assertEqual(child.stdout.readline(), expected)
                rows.append(path.read_bytes())
                child.stdin.write(resume)
                child.stdin.flush()
            test.assertEqual(select.select([descriptor], [], [], 10)[0], [descriptor])
            rows.append(path.read_bytes())  # Genuine zombie; leader has not been reaped.
            test.assertEqual(child.wait(timeout=10), 0)
            test.assertEqual(child.stderr.read(), b"")
        finally:
            if descriptor is not None:
                os.close(descriptor)
            if child.poll() is None:
                child.kill()
                child.wait(timeout=10)
    return rows, (child.pid, os.getpid(), child.pid)


class WorkerProcIdentityTests(unittest.TestCase):
    def test_original_identity_errors_unicode_full_widths_and_live_child(self):
        frames = scripted_frames()
        live, expected_process = live_child_frames(self)
        frames.extend(live)
        with tempfile.TemporaryDirectory(prefix="trnm-worker-proc-") as directory:
            expected, proof = original_observations(Path(directory), frames)
        self.assertEqual(expected[0], (0, struct.pack("<IIIQ", 29, 17, 29, 987654321)))
        self.assertEqual(expected[1], (0, bytes(20)))
        self.assertEqual(expected[2], (0, b"\xff" * 20))
        self.assertEqual(expected[3], expected[0])
        self.assertEqual([row[0] for row in expected[7:20]], [2, 2, 3, 4, 5, 5, 7, 7, 7, 1, 1, 3, 4])
        self.assertEqual(expected[-3][0], 1)
        for status, value in expected[-2:]:
            self.assertEqual(status, 0)
            self.assertEqual(struct.unpack_from("<III", value), expected_process)
        self.assertEqual(expected[-2][1], expected[-1][1])
        proof["physical_proc_rows"] = len(live)
        proof["native"] = {}
        output, scratch = b"\xa5" * 27, b"\x71" * 13
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as native:
                result = native.call_many([("f0", [raw, output, scratch]) for raw in frames], timeout=60)
                for index, (frame, want, got) in enumerate(zip(frames, expected, result, strict=True)):
                    with self.subTest(backend=backend, case=index):
                        got.require_returned()
                        status, record = want
                        changed = record + output[20:] if status == 0 else output
                        self.assertEqual((got.value, got.arguments), (status, [frame, changed, scratch]))
                proof["native"][backend] = {"artifact_sha256": native.artifact_sha256,
                                             "source_closure": native.receipt["chain_migration"]}
        self.assertEqual(hashlib.sha256(ORIGINAL.read_bytes()).hexdigest(), ORIGINAL_SHA256)
        if target := os.environ.get("HIA_WORKER_PROC_IDENTITY_PROOF"):
            Path(target).write_text(json.dumps(proof, sort_keys=True, indent=2) + "\n")
        print("Worker identity", len(frames), "original comparisons per backend,",
              len(live), "physical proc rows; original", proof["original_declarations_sha256"], flush=True)

    def test_private_extent_and_atomic_output_refusals(self):
        valid = stat()
        scratch = b"\x92" * 17
        for backend in ("direct", "selfhost"):
            options = {"max_input_extent": 2 * MAX_INPUT} if backend == "selfhost" else {}
            with NativeModule(SOURCE, backend=backend, byte_exports=("f0",), **options) as native:
                # Original semantic errors precede this private output capacity check.
                cases = [(valid, b"\xcc" * length, 102) for length in (0, 1, 19)]
                cases.extend(((b"\xff", b"", 1), (b"", b"", 2),
                              (stat(parent=b"x"), b"", 5), (stat(count=19), b"", 7)))
                if backend == "selfhost":
                    cases.append((b"x" * (MAX_INPUT + 1), b"\xcc" * 25, 100))
                for result, (raw, output, status) in zip(native.call_many(
                        [("f0", [raw, output, scratch]) for raw, output, _ in cases]), cases, strict=True):
                    result.require_returned()
                    self.assertEqual((result.value, result.arguments), (status, [raw, output, scratch]))
