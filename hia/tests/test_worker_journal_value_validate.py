"""Full Value admission: actual HIA machine code against pinned serde_json.

The Rust reference executes serde_json::from_slice::<Value>, and also checks
from_str on every UTF-8 fixture. No host JSON parser supplies native results.
The large caller uses the genuine Selfhost f0 with private live buffers and
leaves NativeModule's transport bounds and 60-second worker budget unchanged.
"""
from __future__ import annotations
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/worker_agent/journal_value_validate.hepta"
ORIGINAL = ROOT / "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs"
RESULT = struct.Struct("<8Q")
MAGIC = 0x3130414948564a57
FILL = b"\xa7"
MAX_LOG_BYTES = 64 << 20

RUST_ORACLE = r'''
use std::io::{self, Read};
use serde_json::{Value, error::Category};
fn describe(result: Result<Value, serde_json::Error>) -> [u64; 4] {
    match result {
        Ok(_) => [0, 0, 0, 0],
        Err(e) => {
            let text = e.to_string();
            let message = text.rsplit_once(" at line ").expect("position").0;
            let reason = match message {
                "EOF while parsing a list" => 1,
                "EOF while parsing an object" => 2,
                "EOF while parsing a string" => 3,
                "EOF while parsing a value" => 4,
                "expected `:`" => 5,
                "expected `,` or `]`" => 6,
                "expected `,` or `}`" => 7,
                "expected ident" => 8,
                "expected value" => 9,
                "expected `\"`" => 10,
                "invalid escape" => 11,
                "invalid number" => 12,
                "number out of range" => 13,
                "invalid unicode code point" => 14,
                "control character (\\u0000-\\u001F) found while parsing a string" => 15,
                "key must be a string" => 16,
                "invalid value: expected key to be a number in quotes" => 17,
                "float key must be finite (got NaN or +/-inf)" => 18,
                "lone leading surrogate in hex escape" => 19,
                "trailing comma" => 20,
                "trailing characters" => 21,
                "unexpected end of hex escape" => 22,
                "recursion limit exceeded" => 23,
                _ => panic!("unmapped original Value error: {text}"),
            };
            let category = match e.classify() {
                Category::Syntax => 1, Category::Data => 2,
                Category::Eof => 3, Category::Io => 4,
            };
            [reason, category, e.line() as u64, e.column() as u64]
        }
    }
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut position = 0;
    let mut rows = Vec::new();
    while position < input.len() {
        let length = u64::from_le_bytes(input[position..position+8].try_into()?) as usize;
        position += 8;
        let raw = &input[position..position+length];
        position += length;
        let result = describe(serde_json::from_slice::<Value>(raw));
        if let Ok(text) = std::str::from_utf8(raw) {
            assert_eq!(result, describe(serde_json::from_str::<Value>(text)));
        }
        rows.push(result);
    }
    println!("{}", serde_json::to_string(&rows)?);
    Ok(())
}
'''

def original_projection(directory):
    source = ORIGINAL.read_text()
    if (source.count("let _: serde_json::Value = serde_json::from_str(line)?;") != 1
            or "pub(crate) fn append(" not in source):
        raise AssertionError("Original append Value admission changed")
    lock = tomllib.loads((ROOT / "trillionnium/Cargo.lock").read_text())
    original_packages = {row["name"]: row for row in lock["package"]}
    if original_packages["serde_json"]["version"] != "1.0.149":
        raise AssertionError("Original serde_json pin changed")
    rustc = os.environ.get("RUSTC", "rustc")
    version = subprocess.check_output([rustc, "--version"], timeout=15).decode().strip()
    if version.split()[:2] != ["rustc", "1.95.0"]:
        raise AssertionError("Pinned Rust 1.95.0 is required")
    project = directory / "original"
    (project / "src").mkdir(parents=True)
    (project / "src/main.rs").write_text(RUST_ORACLE)
    (project / "Cargo.toml").write_text(
        '[package]\nname="trnm-journal-value-reference"\nversion="0.0.0"\nedition="2021"\n'
        '[workspace]\n[dependencies]\nserde_json="=1.0.149"\n')
    shutil.copy2(ROOT / "trillionnium/Cargo.lock", project / "Cargo.lock")
    command = ["cargo", "build", "--offline", "--release", "--manifest-path", str(project / "Cargo.toml")]
    compiled = subprocess.run(command, capture_output=True, timeout=60)
    (directory / "original-build.stdout").write_bytes(compiled.stdout)
    (directory / "original-build.stderr").write_bytes(compiled.stderr)
    if compiled.returncode:
        raise AssertionError(compiled.stderr.decode(errors="replace"))
    used = tomllib.loads((project / "Cargo.lock").read_text())
    for package in used["package"]:
        if "source" in package:
            expected = original_packages[package["name"]]
            if any(package.get(key) != expected.get(key) for key in ("version", "source", "checksum")):
                raise AssertionError("Reference dependency drift: " + package["name"])
    receipt = {"rustc": version, "serde_json": "1.0.149", "features": ["default", "std"],
               "original_sha256": hashlib.sha256(ORIGINAL.read_bytes()).hexdigest(),
               "source_sha256": hashlib.sha256((project / "src/main.rs").read_bytes()).hexdigest(),
               "cargo_lock_sha256": hashlib.sha256((project / "Cargo.lock").read_bytes()).hexdigest()}
    (directory / "original-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return project / "target/release/trnm-journal-value-reference"

def location_offset(raw, line, column):
    if line == 0:
        return len(raw)
    offset = 0
    for _ in range(line - 1):
        offset = raw.index(b"\n", offset) + 1
    return offset + column

def fixture(row):
    return (base64.b64decode(row["prefix"], validate=True)
            + base64.b64decode(row["unit"], validate=True) * row["repeat"]
            + base64.b64decode(row["suffix"], validate=True))

def described(prefix, unit, repeat, suffix):
    return {"prefix": base64.b64encode(prefix).decode("ascii"),
            "unit": base64.b64encode(unit).decode("ascii"), "repeat": repeat,
            "suffix": base64.b64encode(suffix).decode("ascii")}


def large_worker():
    import ctypes
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    request = json.load(sys.stdin)
    library_path = Path(request["library"])
    if hashlib.sha256(library_path.read_bytes()).hexdigest() != request["sha256"]:
        raise AssertionError("Native product changed")
    library = ctypes.CDLL(str(library_path))
    function = library.f0
    function.argtypes = (ctypes.c_void_p, ctypes.c_uint64) * 3
    function.restype = ctypes.c_uint64
    rows = []
    for specification in request["rows"]:
        raw = fixture(specification)
        before = hashlib.sha256(raw).hexdigest()
        source = ctypes.create_string_buffer(raw, max(1, len(raw)))
        output = ctypes.create_string_buffer(FILL * 80, 80)
        workspace = ctypes.create_string_buffer(FILL * 2080, 2080)
        started = time.monotonic()
        value = function(source, len(raw), output, 80, workspace, 2080)
        seconds = time.monotonic() - started
        if value >> 32:
            raise AssertionError("Native ABI refused or trapped")
        if hashlib.sha256(source.raw[:len(raw)]).hexdigest() != before:
            raise AssertionError("Read-only input changed")
        if output.raw[64:] != FILL * 16 or workspace.raw[2048:] != FILL * 32:
            raise AssertionError("Caller-owned tail changed")
        rows.append({"status": value, "result": list(RESULT.unpack(output.raw[:64])),
                     "size": len(raw), "sha256": before, "seconds": seconds})
    if any(name.startswith("hepta") for name in sys.modules):
        raise AssertionError("Compiler module loaded in native caller")
    print(json.dumps(rows, separators=(",", ":")))

class WorkerJournalValueValidate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from hia.tests.native_support import NativeModule
        retained = os.environ.get("TRNM_JOURNAL_VALUE_EVIDENCE")
        if retained:
            cls.directory = Path(retained).absolute()
            cls.directory.mkdir(parents=True, exist_ok=False)
        else:
            cls.temporary = tempfile.TemporaryDirectory(prefix="trnm-journal-value-")
            cls.addClassCleanup(cls.temporary.cleanup)
            cls.directory = Path(cls.temporary.name)
        cls.original = original_projection(cls.directory)
        cls.modules = {}
        cls.observations = []
        for backend in ("direct", "selfhost"):
            module = NativeModule(SOURCE, backend=backend, byte_exports=("f0",))
            cls.modules[backend] = module
            cls.addClassCleanup(module.close)
            shutil.copy2(module.library, cls.directory / (backend + ".so"))
            (cls.directory / (backend + "-build.json")).write_text(json.dumps(module.receipt, indent=2) + "\n")

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "observations"):
            (cls.directory / "observations.json").write_text(json.dumps(cls.observations, indent=2) + "\n")

    def oracle(self, cases):
        wire = b"".join(struct.pack("<Q", len(raw)) + raw for raw in cases)
        completed = subprocess.run([str(self.original)], input=wire, capture_output=True, timeout=60)
        self.assertEqual(completed.returncode, 0, completed.stderr.decode(errors="replace"))
        rows = json.loads(completed.stdout)
        self.assertEqual(len(rows), len(cases))
        return rows

    def expected(self, raw, original):
        reason, category, line, column = original
        return [MAGIC, len(raw), reason, category,
                location_offset(raw, line, column), line, column, 0]

    def compare(self, cases):
        cases = list(dict.fromkeys(cases))
        original = self.oracle(cases)
        for backend, module in self.modules.items():
            for at in range(0, len(cases), 128):
                batch = cases[at:at + 128]
                workspaces = [bytes((index % 251,)) * 2080 for index in range(at, at + len(batch))]
                calls = module.call_many([("f0", [raw, FILL * 80, work])
                                          for raw, work in zip(batch, workspaces, strict=True)], timeout=60)
                for index, (raw, call, work) in enumerate(zip(batch, calls, workspaces, strict=True), at):
                    with self.subTest(backend=backend, bytes=len(raw), sample=raw[:96]):
                        call.require_returned()
                        result = list(RESULT.unpack(call.arguments[1][:64]))
                        expected = self.expected(raw, original[index])
                        self.assertEqual(call.value, expected[2])
                        self.assertEqual(result, expected)
                        self.assertEqual(call.arguments[1][64:], FILL * 16)
                        self.assertEqual(call.arguments[2][2048:], work[2048:])
                        self.observations.append({"test": self._testMethodName, "backend": backend,
                                                  "input_hex": raw.hex(), "result": result})

    def test_scalar_container_grammar_and_positions(self):
        bases = [b"null", b"true", b"false", b"0", b"-0", b'""', b"[]", b"{}",
                 b'[1,2,{"a":true,"b":[null,false]}]', b'{"a":1,"a":2}',
                 b' [ \n 1 , \r\n {"a" : 2} ] \t ', b'{"":{}}']
        cases = list(bases)
        for raw in bases:
            cases.extend(raw[:at] for at in range(len(raw)))
            cases.extend(raw + suffix for suffix in (b"x", b" null", b"\ntrue", b",", b"\xff"))
            for at in range(len(raw)):
                for replacement in (b",", b":", b"]", b"}", b"\n", b"x"):
                    cases.append(raw[:at] + replacement + raw[at + 1:])
        cases += [bytes((byte,)) for byte in range(256)]
        cases += [b"[", b"[ ", b"[1 ", b"[1,", b"[1, ]", b"[1 2]",
                  b"{", b'{"a"', b'{"a" ', b'{"a":', b'{"a":1,', b'{"a":1,}',
                  b'{"a":1 2}', b'{1:2}', b'{"a":1,false:2}', b"\xef\xbb\xbfnull",
                  b"\xc2\xa0null", b"\n\n", b"\r\n[true,\n]\n"]
        self.compare(cases)

    def test_strings_utf8_surrogates_and_error_order(self):
        cases = [b'""', b'"\\\"\\\\\\/\\b\\f\\n\\r\\t"']
        for code in (0, 1, 31, 32, 0x7f, 0x80, 0x7ff, 0x800, 0xd7ff, 0xe000,
                     0xffff, 0x10000, 0x10ffff):
            cases.append(json.dumps(chr(code), ensure_ascii=True).encode())
            cases.append(b'"' + chr(code).encode() + b'"')
        for byte in range(256):
            cases += [b'"' + bytes((byte,)) + b'"', b'"\\' + bytes((byte,)) + b'"']
        for text in (b"0000", b"0041", b"00e9", b"D7FF", b"D800", b"DBFF", b"DC00", b"DFFF",
                     b"E000", b"FFFF", b"x000", b"0x00", b"00x0", b"000x", b"\xff000"):
            cases.append(b'"\\u' + text + b'"')
            for suffix in (b"", b"\\", b"x", b"\\x", b"\\u", b"\\u0000", b"\\uDC00", b"\\uDFFF"):
                cases.append(b'"\\u' + text + suffix + b'"')
        for invalid in (b"\xff", b"\x80", b"\xc2", b"\xc2x", b"\xe0\x80\x80", b"\xed\xa0\x80",
                        b"\xf0\x80\x80\x80", b"\xf4\x90\x80\x80", b"\xf0\x90\x80"):
            for suffix in (b'"', b"", b"\\", b"\\x", b"\\u12", b"\\u000x", b"\\uD800x", b"\x01"):
                cases.append(b'"' + invalid + suffix)
        cases += [b'{"\\u0061":0,"a":1}', b'{"\xff":0}', b'{"\xff\\x":0}',
                  b'"\\uD834\\uDD1E"', b'"\\udbff\\udfff"', b'"\\ud800\\ud800"']
        self.compare(cases)

    def test_number_range_rounding_and_lexical_precedence(self):
        numbers = [b"0", b"-0", b"0.0", b"-0.0", b"-9223372036854775808", b"-9223372036854775809",
                   b"9223372036854775807", b"9223372036854775808", b"18446744073709551615",
                   b"18446744073709551616", b"1.7976931348623157e308", b"1.7976931348623158e308",
                   b"1.7976931348623159e308", b"2.2250738585072014e-308", b"5e-324", b"1e-999",
                   b"1e999", b"0e999", b"-0e999", b"-", b"+1", b"01", b"-01", b"00.1", b"1.",
                   b"1.e2", b"1e", b"1e+", b"1e-", b"1ex", b"1e+x", b"0x1", b"NaN", b"Infinity"]
        for sign in (b"", b"-"):
            for mantissa in (b"0", b"1", b"0.0", b"0.0001", b"9" * 400, b"0." + b"0" * 400 + b"1"):
                for exponent in (b"0", b"308", b"309", b"-308", b"-400", b"2147483647", b"2147483648",
                                 b"21474836480", b"-2147483648", b"-21474836480", b"9" * 96):
                    numbers.append(sign + mantissa + b"e" + exponent)
        for size in (18, 19, 20, 21, 308, 309, 400, 4096):
            numbers += [b"9" * size, b"1" + b"0" * size, b"0." + b"9" * size]
        cases = []
        for raw in numbers:
            cases.extend((raw, b"[" + raw + b"]", raw + b"x", b'{"v":' + raw + b",\"v\":0}"))
        self.compare(cases)

    def test_depth_duplicates_and_first_error(self):
        cases = []
        for depth in (0, 1, 2, 126, 127, 128, 129):
            for opening, closing in ((b"[", b"]"), (b'{"a":', b"}")):
                for value in (b"0", b"null", b'"v"', b"1e999", b'"\\ud800"'):
                    cases.append(opening * depth + value + closing * depth)
                    cases.append(opening * depth + value)
            cases.append(b'[{"a":' * depth + b"0" + b"}]" * depth)
        cases += [b'{"same":1e999,"same":0}', b'{"same":"\\ud800","same":null}',
                  b'{"same":{"x":[1,]},"same":[]}', b'{"same":0,"same":1e999}',
                  b'{"a":1e214748364899x,"b":}', b'{"a":"\xff\\x","b":1e999}',
                  b"[" + b"0," * 9999 + b"0]"]
        self.compare(cases)

    def test_private_workspace_and_short_buffer_contract(self):
        for backend, module in self.modules.items():
            cases = [("f0", [b"null", FILL * out, FILL * work])
                     for out, work in ((0, 0), (63, 2048), (64, 2047), (80, 0), (0, 2080))]
            for sent, call in zip(cases, module.call_many(cases), strict=True):
                with self.subTest(backend=backend, out=len(sent[1][1]), work=len(sent[1][2])):
                    call.require_returned()
                    self.assertEqual(call.value, 100)
                    self.assertEqual(call.arguments, sent[1])
        self.compare([b"0", b"1.25e308", b'[null,{"a":[1,true]}]'])

    def test_one_call_selfhost_input_above_journal_capacity(self):
        rows = [described(b'"', b"a", MAX_LOG_BYTES, b'"'),
                described(b'"', b"a", MAX_LOG_BYTES, b'\\x"'),
                described(b" ", b" ", MAX_LOG_BYTES, b"null"),
                described(b"0.", b"0", MAX_LOG_BYTES, b""),
                described(b"1e-", b"9", MAX_LOG_BYTES, b""),
                described(b"0e", b"9", MAX_LOG_BYTES, b"")]
        module = self.modules["selfhost"]
        request = {"library": str(module.library), "sha256": module.artifact_sha256, "rows": rows}
        completed = subprocess.run([sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()),
                                    "--native-large-worker"], input=json.dumps(request), text=True,
                                   capture_output=True, timeout=60)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        actual = json.loads(completed.stdout)
        self.assertEqual(len(actual), len(rows))
        for specification, observed in zip(rows, actual, strict=True):
            raw = fixture(specification)
            original, = self.oracle([raw])
            expected = self.expected(raw, original)
            self.assertGreater(len(raw), MAX_LOG_BYTES)
            self.assertEqual(observed["sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(observed["status"], expected[2])
            self.assertEqual(observed["result"], expected)
            self.observations.append({"test": self._testMethodName, "backend": "selfhost",
                                      "fixture": specification, **observed})

if __name__ == "__main__":
    if sys.argv[1:] == ["--native-large-worker"]:
        large_worker()
    else:
        unittest.main()
