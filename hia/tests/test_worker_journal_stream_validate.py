"""Streaming HIA journal admission vs the original Rust byte contract.

The isolated child retains the actual native checkpoint between calls. Large
cases keep the existing 1 MiB per-call bound; no host validator supplies state.
"""
from __future__ import annotations
import base64
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
NATIVE = ROOT / "hia/src/worker_agent/journal_stream_validate.hepta"
ORIGINAL = ROOT / "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs"
MAX_BYTES = 64 * 1024 * 1024
MAX_RECORDS = 100_000
CALL_BYTES = 1 << 20
STATE = struct.Struct("<12Q")
RESULT = struct.Struct("<4Q")
U64_MAX = (1 << 64) - 1
FILL = b"\xa7"
SPACES = (*range(9, 14), 32, 133, 160, 5760, *range(8192, 8203),
          8232, 8233, 8239, 8287, 12288)

def encoded(raw):
    return base64.b64encode(raw).decode("ascii")

def payload(row):
    if "chunks" in row:
        return b"".join(base64.b64decode(value, validate=True) for value in row["chunks"])
    return (base64.b64decode(row.get("prefix", ""), validate=True)
            + base64.b64decode(row["unit"], validate=True) * row["repeat"]
            + base64.b64decode(row.get("suffix", ""), validate=True))

def stream_worker():
    import ctypes
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    request = json.load(sys.stdin)
    library_path = Path(request["library"])
    if hashlib.sha256(library_path.read_bytes()).hexdigest() != request["sha256"]:
        raise AssertionError("Native artifact changed before execution")
    library = ctypes.CDLL(str(library_path))
    function = library.f0
    function.argtypes = (ctypes.c_void_p, ctypes.c_uint64) * 3
    function.restype = ctypes.c_uint64
    observed = []
    for row in request["rows"]:
        if "chunks" in row:
            chunks = [base64.b64decode(value, validate=True) for value in row["chunks"]]
        else:
            raw = payload(row)
            width = row.get("chunk_size", CALL_BYTES)
            if not 0 < width <= CALL_BYTES:
                raise AssertionError("Per-call fixture bound changed")
            chunks = (raw[at:at + width] for at in range(0, len(raw), width))
        state_capacity = row.get("state_capacity", STATE.size + 7)
        result_capacity = row.get("result_capacity", RESULT.size + 11)
        initial = STATE.pack(*row.get("state_words", [0] * 12))
        state_bytes = (initial + FILL * state_capacity)[:state_capacity]
        state = ctypes.create_string_buffer(state_bytes, max(1, state_capacity))
        calls = []
        if "chunks" in row:
            final_flags = row.get("final_flags", [0] * (len(chunks) - 1) + [1])
            items = zip(chunks, final_flags, strict=True)
        else:
            number = (len(raw) + width - 1) // width
            items = ((chunk, int(index + 1 == number)) for index, chunk in enumerate(chunks))
        for chunk, final in items:
            if len(chunk) > CALL_BYTES:
                raise AssertionError("Native call exceeds unchanged fixture bound")
            if state_capacity >= 8:
                flags = struct.unpack("<Q", state.raw[:8])[0]
                flags = (flags & ~1) | final
                ctypes.memmove(state, struct.pack("<Q", flags), 8)
            before_state = state.raw[:state_capacity]
            output = ctypes.create_string_buffer(FILL * result_capacity, max(1, result_capacity))
            source = ctypes.create_string_buffer(chunk, max(1, len(chunk)))
            value = function(source, len(chunk), output, result_capacity, state, state_capacity)
            if value >> 32:
                raise AssertionError("Native ABI refused or trapped")
            code = value & 0xffffffff
            after_state = state.raw[:state_capacity]
            result_bytes = output.raw[:result_capacity]
            if source.raw[:len(chunk)] != chunk:
                raise AssertionError("Read-only chunk changed")
            if after_state[STATE.size:] != before_state[STATE.size:]:
                raise AssertionError("Checkpoint tail changed")
            if result_bytes[RESULT.size:] != FILL * max(0, result_capacity - RESULT.size):
                raise AssertionError("Result tail changed")
            if code not in (0, 1) and after_state != before_state:
                raise AssertionError("Refusal changed continuation checkpoint")
            if code not in (0, 1, 4) and result_bytes != FILL * result_capacity:
                raise AssertionError("Refusal changed result bytes")
            calls.append({
                "status": code,
                "state": list(STATE.unpack(after_state[:STATE.size])) if state_capacity >= STATE.size else None,
                "result": list(RESULT.unpack(result_bytes[:RESULT.size])) if code in (0, 1, 4) else None,
            })
        observed.append(calls)
    if any(name.startswith("hepta") for name in sys.modules):
        raise AssertionError("Compiler module loaded in native execution child")
    print(json.dumps(observed, separators=(",", ":")))

def original_projection(directory):
    """Compile the exact original count iterator, EOF guard and UTF-8 decoder."""
    source = ORIGINAL.read_bytes()
    _, marker, body = source.partition(b"fn read_locked(")
    if not marker:
        raise AssertionError("Original read_locked is missing")
    body = body.split(b"pub(crate) fn read_raw(", 1)[0]
    guard = b'bytes.is_empty() || bytes.ends_with(b"\\n")'
    iterator = (b"raw.lines()\n            .filter(|line| !line.trim().is_empty())"
                b"\n            .take(MAX_LOG_RECORDS + 1)\n            .count()")
    if (body.count(guard) != 1 or body.count(iterator) != 1
            or body.count(b"std::str::from_utf8(&bytes)?") != 1
            or body.count(b"bytes.len() as u64 <= MAX_LOG_BYTES") != 1
            or b"pub(crate) const MAX_LOG_BYTES: u64 = 64 * 1024 * 1024;" not in source
            or b"pub(crate) const MAX_LOG_RECORDS: usize = 100_000;" not in source):
        raise AssertionError("Original journal reader contract changed")
    order = [body.index(expression) for expression in (
        b"bytes.len() as u64 <= MAX_LOG_BYTES", guard,
        b"std::str::from_utf8(&bytes)?", iterator)]
    if order != sorted(order):
        raise AssertionError("Original journal refusal precedence changed")
    program = br'''
use std::io::{self, Read};
const MAX_LOG_BYTES: u64 = 64 * 1024 * 1024;
const MAX_LOG_RECORDS: usize = 100_000;
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut bytes = Vec::new();
    io::stdin().read_to_end(&mut bytes)?;
    if bytes.len() as u64 > MAX_LOG_BYTES { println!("2 0 0 0"); return Ok(()); }
    if !(ORIGINAL_GUARD) { println!("3 0 0 0"); return Ok(()); }
    let raw = match std::str::from_utf8(&bytes) {
        Ok(value) => value,
        Err(error) => {
            println!("4 0 {} {}", error.valid_up_to(), error.error_len().unwrap_or(0));
            return Ok(());
        }
    };
    let count = ORIGINAL_ITERATOR;
    if count > MAX_LOG_RECORDS { println!("5 0 0 0"); return Ok(()); }
    println!("1 {} {} 0", count, u64::MAX);
    Ok(())
}
'''.replace(b"ORIGINAL_GUARD", guard).replace(b"ORIGINAL_ITERATOR", iterator)
    rustc = os.environ.get("RUSTC", "rustc")
    version = subprocess.check_output([rustc, "--version"], timeout=15).decode().strip()
    if version.split()[:2] != ["rustc", "1.95.0"]:
        raise AssertionError("Pinned Rust 1.95.0 is required")
    path = directory / "original_journal_stream.rs"
    binary = directory / "original_journal_stream"
    path.write_bytes(program)
    compiled = subprocess.run([rustc, "--edition=2024", "-C", "debuginfo=0", str(path), "-o", str(binary)],
                              capture_output=True, timeout=30)
    if compiled.returncode:
        raise AssertionError(compiled.stderr.decode(errors="replace"))
    return binary

class WorkerJournalStreamValidate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from hia.tests.native_support import NativeModule
        cls.temporary = tempfile.TemporaryDirectory(prefix="trnm-journal-stream-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.original = original_projection(Path(cls.temporary.name))
        cls.modules = {}
        for backend in ("direct", "selfhost"):
            module = NativeModule(NATIVE, backend=backend, byte_exports=("f0",))
            cls.modules[backend] = module
            cls.addClassCleanup(module.close)

    def observe(self, backend, rows):
        native = self.modules[backend]
        request = {"library": str(native.library), "sha256": native.artifact_sha256, "rows": rows}
        completed = subprocess.run([sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()),
                                    "--native-stream-worker"],
                                   input=json.dumps(request), text=True, capture_output=True, timeout=60)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def compare_original(self, row, calls):
        data = payload(row)
        original = subprocess.run([str(self.original)], input=data, capture_output=True, timeout=30)
        self.assertEqual(original.returncode, 0, original.stderr)
        status, count, offset, length = map(int, original.stdout.split())
        self.assertEqual(calls[-1]["status"], status)
        if status == 1:
            self.assertEqual(calls[-1]["result"], [len(data), count, U64_MAX, 0])
            self.assertEqual(calls[-1]["state"][0], 3)
        elif status == 4:
            self.assertEqual(calls[-1]["result"][0], len(data))
            self.assertEqual(calls[-1]["result"][2:], [offset, length])
        for call in calls[:-1]:
            self.assertEqual(call["status"], 0)

    def test_every_split_unicode_whitespace_crlf_and_empty_chunks(self):
        spaces = "".join(chr(code) for code in SPACES).encode()
        scalar_edges = "".join(chr(code) for code in (
            0x80, 0x7ff, 0x800, 0xd7ff, 0xe000, 0xffff, 0x10000, 0x10ffff)).encode()
        data = (spaces + b"\r\n" + "first β🙂\r\n\u200b\r\r\n\ufeff\n".encode()
                + spaces + b"\n" + scalar_edges + "\u2060\nlast\n".encode())
        rows = [{"chunks": [encoded(data[:at]), "", encoded(data[at:]), ""]}
                for at in range(len(data) + 1)]
        rows.extend([{"chunks": [""]}, {"chunks": ["", "", ""]}])
        for backend in self.modules:
            with self.subTest(backend=backend):
                for row, calls in zip(rows, self.observe(backend, rows), strict=True):
                    self.compare_original(row, calls)

    def test_original_error_order_and_exact_utf8_error_spans(self):
        invalid = (b"\xff\n", b"a\xc2x\n", b"b\xe0\x80\x80\n",
                   b"c\xed\xa0\x80\n", b"d\xf4\x90\x80\x80\n",
                   b"e\xe2\x82\n", b"f\xf0\x90\x80\n")
        rows = []
        for raw in invalid:
            for at in range(len(raw) + 1):
                rows.append({"chunks": [encoded(raw[:at]), encoded(raw[at:])]})
            rows.append({"chunks": [encoded(raw[:-1]), ""]})
        rows.extend({"chunks": [encoded(raw), ""]}
                    for raw in (b"unfinished", b"\xc2", b"\xe2\x82", b"\xf0\x90\x80"))
        for backend in self.modules:
            with self.subTest(backend=backend):
                for row, calls in zip(rows, self.observe(backend, rows), strict=True):
                    self.compare_original(row, calls)

    def test_original_record_capacity_and_deferred_error_precedence(self):
        rows = [
            {"unit": encoded(b"x\n"), "repeat": MAX_RECORDS, "chunk_size": 65537},
            {"unit": encoded(b"x\n"), "repeat": MAX_RECORDS + 1, "chunk_size": 65537},
            {"unit": encoded(b"x\n"), "repeat": MAX_RECORDS + 1,
             "suffix": encoded(b"\xff\n"), "chunk_size": 65537},
            {"unit": encoded(b"x\n"), "repeat": MAX_RECORDS + 1,
             "suffix": encoded(b"\xff"), "chunk_size": 65537},
            {"unit": encoded("\u3000\r\n".encode()), "repeat": MAX_RECORDS + 1,
             "chunk_size": 65537},
        ]
        for backend in self.modules:
            with self.subTest(backend=backend):
                for row, calls in zip(rows, self.observe(backend, rows), strict=True):
                    self.compare_original(row, calls)

    def test_original_64_mib_capacity_without_widening_call_extent(self):
        rows = [
            {"unit": encoded(b" "), "repeat": MAX_BYTES - 1, "suffix": encoded(b"\n")},
            {"unit": encoded(b" "), "repeat": MAX_BYTES, "suffix": encoded(b"\n")},
        ]
        for backend in self.modules:
            for row in rows:
                with self.subTest(backend=backend, size=row["repeat"] + 1):
                    calls = self.observe(backend, [row])[0]
                    self.compare_original(row, calls)
                    self.assertGreaterEqual(len(calls), 64)

    def test_private_state_shape_short_buffers_and_sealed_checkpoint(self):
        invalid_states = []
        for field, value in ((0, 2), (1, MAX_BYTES + 1), (2, 1), (3, 1),
                             (4, 4), (5, 1), (6, 128), (7, 191), (8, 1),
                             (9, 1), (10, 1), (11, 1)):
            state = [0] * 12
            state[field] = value
            invalid_states.append({"chunks": [""], "state_words": state})
        for state in (
            [0, 1, 0, 0, 2, 0, 128, 191, 0, 0, 0, 0],
            [0, 1, 0, 0, 3, 4, 128, 191, 0, 0, 0, 0],
            [0, 2, 0, 0, 1, 864, 128, 191, 0, 0, 0, 0],
            [0, 3, 0, 0, 1, 17408, 128, 191, 0, 0, 0, 0],
        ):
            invalid_states.append({"chunks": [""], "state_words": state})
        rows = invalid_states + [
            {"chunks": [encoded(b"x\n")], "state_capacity": 95},
            {"chunks": [encoded(b"x\n")], "result_capacity": 31},
            {"chunks": [encoded(b"x\n"), ""], "final_flags": [1, 1]},
        ]
        for backend in self.modules:
            with self.subTest(backend=backend):
                got = self.observe(backend, rows)
                self.assertEqual([calls[-1]["status"] for calls in got],
                                 [100] * len(invalid_states) + [101, 101, 100])
                self.assertEqual(got[-1][0]["status"], 1)

if __name__ == "__main__":
    if sys.argv[1:] == ["--native-stream-worker"]:
        stream_worker()
    else:
        unittest.main()
