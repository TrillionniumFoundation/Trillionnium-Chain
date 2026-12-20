"""Complete Worker display strings from actual Direct and Selfhost HIA code.

The Rust test compiles unchanged original functions and never substitutes a
reference when the pinned Rust compiler is unavailable. Other tests use a
small independent value oracle, shell-token readback and ordinary large owned
native calls. The generated shell strings are never executed.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from hia.tests.native_support import NativeModule
from hia.tests.worker_workflow_original import read_original_workflow
from hia.tests.test_worker_audit_active_scope import active_block

SOURCE = ROOT / "hia/src/worker_agent/workflow_templates.hepta"
ORIGINAL = ROOT / "trillionnium/crates/trnm-worker-agent/src/workflow_ops.rs"
ORIGINAL_SHA256 = "4f77f09be956af006e3d240297b34dabdf2a0a5131f22c72bc0e2bfb47cda2e5"
TAG = b"WFTMPL01"
MAX = (1 << 64) - 1
FILL = b"\xa7"
WORK = b"\x81" * 31
SAFE = frozenset(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-./:@+=")


def frame(kind, task, nonce, first, second):
    return TAG + struct.pack("<5Q", kind, task, nonce, len(first), len(second)) + first + second


def token(value):
    value.decode("utf-8")
    if value and all(byte in SAFE for byte in value):
        return value
    return b"'" + value.replace(b"'", b"'\\''") + b"'"


def expected(kind, task, nonce, first, second):
    action = b"commit-result" if kind == 1 else b"reveal-result"
    result = b"trnm-node tx " + action + b" " + str(task).encode() + b" " + token(first) + b" " + token(second)
    if kind == 1:
        result += b" " + str(nonce).encode()
    return struct.pack("<Q", len(result)) + result


def vectors():
    samples = [(b"", b""), (b"abc-_.:/@+=", b"Z19"), (b"two values", b"quoted'field"),
               ("中文👋".encode(), "e\u0301 / é".encode()), (b"\0\r\n", b"\t\0")]
    samples += [(bytes([byte]), bytes([127 - byte])) for byte in range(128)]
    samples += [(chr(cp).encode(), chr(cp).encode())
                for cp in (0x7f, 0x80, 0x7ff, 0x800, 0xd7ff, 0xe000, 0xffff, 0x10000, 0x10ffff)]
    rng = random.Random(0x57465431)
    alphabet = "Aaz019-_'\" \0©🧮中\t;()$\\\n"
    samples += [("".join(rng.choice(alphabet) for _ in range(rng.randrange(80))).encode(),
                 "".join(rng.choice(alphabet) for _ in range(rng.randrange(80))).encode())
                for _ in range(40)]
    ids = [0, 1, 9, 10, 99, 100, (1 << 32) - 1, 1 << 32, (1 << 63) - 1, 1 << 63, MAX]
    result = []
    for index, (first, second) in enumerate(samples):
        task = ids[index % len(ids)]
        for kind in (1, 2):
            result.append((kind, task, ids[-(index % len(ids)) - 1] if kind == 1 else 0, first, second))
    # Both fields cross the prior token fixture's 64 KiB input ceiling.
    result += [(1, MAX, MAX, b"'" * 65537, b"a" * 131073),
               (2, MAX, 0, "界".encode() * 65537, b"'" * 131073)]
    return result


def unchanged_original_templates(rows, directory):
    raw = read_original_workflow(ORIGINAL)
    if sha256(raw).hexdigest() != ORIGINAL_SHA256:
        raise ValueError("Active original workflow functions changed")
    compiler = os.environ.get("RUSTC", "rustc")
    version = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    observed = subprocess.check_output([compiler, "--version"], timeout=10).decode().split()[:2]
    if observed != ["rustc", version]:
        raise ValueError("Pinned Rust compiler required for original comparison")
    signatures = (b"fn command_shell_token(", b"pub(crate) fn commit_template(", b"pub(crate) fn reveal_template(")
    original_functions = b"\n".join(active_block(raw, signature) for signature in signatures)
    source, binary = directory / "original.rs", directory / "original"
    source.write_bytes(original_functions + br'''
use std::io::{self, Read, Write};
fn word(bytes: &[u8], offset: usize) -> u64 {
    u64::from_le_bytes(bytes[offset..offset + 8].try_into().unwrap())
}
fn main() -> io::Result<()> {
    let mut bytes = Vec::new();
    io::stdin().read_to_end(&mut bytes)?;
    let mut rest = bytes.as_slice();
    let mut output = io::BufWriter::new(io::stdout().lock());
    while !rest.is_empty() {
        assert_eq!(&rest[..8], b"WFTMPL01");
        let kind = word(rest, 8);
        let task = word(rest, 16);
        let nonce = word(rest, 24);
        let first_len = usize::try_from(word(rest, 32)).unwrap();
        let second_len = usize::try_from(word(rest, 40)).unwrap();
        let end = 48 + first_len + second_len;
        let first = std::str::from_utf8(&rest[48..48 + first_len]).unwrap();
        let second = std::str::from_utf8(&rest[48 + first_len..end]).unwrap();
        let text = match kind {
            1 => commit_template(task, first, second, nonce),
            2 => { assert_eq!(nonce, 0); reveal_template(task, first, second) },
            _ => panic!("unknown reference fixture kind"),
        };
        output.write_all(&(text.len() as u64).to_le_bytes())?;
        output.write_all(text.as_bytes())?;
        rest = &rest[end..];
    }
    output.flush()
}
''')
    build = subprocess.run([compiler, "--edition=2021", "-Dwarnings", str(source), "-o", str(binary)],
                           capture_output=True, timeout=30, check=False)
    (directory / "original-build.stdout.raw").write_bytes(build.stdout)
    (directory / "original-build.stderr.raw").write_bytes(build.stderr)
    if build.returncode:
        raise AssertionError(build.stderr.decode(errors="replace"))
    request = b"".join(frame(*row) for row in rows)
    call = subprocess.run([str(binary)], input=request, capture_output=True, timeout=30, check=False)
    (directory / "original-input.bin").write_bytes(request)
    (directory / "original-output.bin").write_bytes(call.stdout)
    (directory / "original.stderr.raw").write_bytes(call.stderr)
    if call.returncode or call.stderr:
        raise AssertionError((call.returncode, call.stderr))
    return call.stdout


def large_worker():
    """Call only the freshly built trusted Selfhost product with owned spans."""
    import ctypes
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    request = json.load(sys.stdin)
    library_path = Path(request["library"])
    if sha256(library_path.read_bytes()).hexdigest() != request["sha256"]:
        raise ValueError("Native artifact identity changed")
    library = ctypes.CDLL(str(library_path))
    function = library.f0
    function.argtypes = (ctypes.c_void_p, ctypes.c_uint64) * 3
    function.restype = ctypes.c_uint64
    row = (1, MAX, MAX, b"x" * ((1 << 20) + 1), b"'" * ((1 << 19) + 1))
    raw, answer = frame(*row), expected(*row)
    source = ctypes.create_string_buffer(raw, len(raw))
    result = []
    for capacity in (len(answer) - 1, len(answer), len(answer) + 29):
        before = FILL * capacity
        output = ctypes.create_string_buffer(before, capacity)
        work = ctypes.create_string_buffer(WORK, len(WORK))
        status = function(source, len(raw), output, capacity, work, len(WORK))
        want = 102 if capacity < len(answer) else 0
        if status != want or source.raw != raw or work.raw != WORK:
            raise AssertionError("Owned call status or input/work preservation differs")
        observed = output.raw
        expected_output = before if want else answer + FILL * (capacity - len(answer))
        if observed != expected_output:
            raise AssertionError("Complete native output or atomic capacity refusal differs")
        result.append({"status": status, "capacity": capacity, "output_sha256": sha256(observed).hexdigest()})
    print(json.dumps({"input_bytes": len(raw), "template_bytes": len(answer) - 8,
                      "input_sha256": sha256(raw).hexdigest(), "answer_sha256": sha256(answer).hexdigest(),
                      "cases": result, "owned_input_and_work_unchanged": True}))


class WorkerWorkflowTemplates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        retained = os.environ.get("HIA_WORKER_TEMPLATES_EVIDENCE")
        if retained:
            cls.directory = Path(retained)
            cls.directory.mkdir(parents=True, exist_ok=False)
        else:
            cls.temporary = tempfile.TemporaryDirectory(prefix="trnm-workflow-templates-")
            cls.addClassCleanup(cls.temporary.cleanup)
            cls.directory = Path(cls.temporary.name)
        cls.rows, cls.modules, cls.observations = vectors(), {}, []
        for backend in ("direct", "selfhost"):
            native = NativeModule(SOURCE, backend=backend, byte_exports=("f0",))
            cls.addClassCleanup(native.close)
            cls.modules[backend] = native
            shutil.copyfile(native.library, cls.directory / (backend + ".so"))
            (cls.directory / (backend + "-receipt.json")).write_text(json.dumps(native.receipt, indent=2) + "\n")
        cls.source_before = {str(path.relative_to(ROOT)): sha256(path.read_bytes()).hexdigest()
                             for path in (SOURCE, ORIGINAL, Path(__file__).resolve(), ROOT / "hia/components.json",
                                          ROOT / "hia/src/codec/json_primitives.hepta",
                                          ROOT / "hia/src/crypto/sha256_stream.hepta",
                                          ROOT / "hia/tools/generate_worker_workflow_templates.py",
                                          ROOT / "hia/tests/worker_workflow_original.py")}

    @classmethod
    def tearDownClass(cls):
        current = {relative: sha256((ROOT / relative).read_bytes()).hexdigest() for relative in cls.source_before}
        if current != cls.source_before:
            raise AssertionError("Workflow qualification source changed during execution")
        (cls.directory / "observations.json").write_text(json.dumps({
            "source_inputs": cls.source_before, "cases": cls.observations,
            "whole_worker_native": False, "production_activation": False,
        }, indent=2) + "\n")

    def check_calls(self, cases, label):
        for backend, native in self.modules.items():
            for offset in range(0, len(cases), 16):
                batch = cases[offset:offset + 16]
                calls = [("f0", [raw, FILL * capacity, WORK]) for raw, _, _, capacity in batch]
                results = native.call_many(calls)
                for index, (observed, (raw, status, output, capacity)) in enumerate(zip(results, batch, strict=True)):
                    with self.subTest(backend=backend, case=offset + index, group=label):
                        self.assertEqual(observed.require_returned().value, status)
                        self.assertEqual(observed.arguments, [raw, output + FILL * (capacity - len(output)), WORK])
                        self.observations.append({"group": label, "backend": backend, "case": offset + index,
                                                  "input_sha256": sha256(raw).hexdigest(), "status": status,
                                                  "output_sha256": sha256(observed.arguments[1]).hexdigest()})

    def test_complete_templates_and_shell_token_readback(self):
        self.assertEqual(sha256(read_original_workflow(ORIGINAL)).hexdigest(), ORIGINAL_SHA256)
        cases = []
        for index, row in enumerate(self.rows):
            raw, output = frame(*row), expected(*row)
            cases.append((raw, 0, output, len(output) + index % 7))
            kind, task, nonce, first, second = row
            parsed = shlex.split(output[8:].decode(), posix=True)
            want = ["trnm-node", "tx", "commit-result" if kind == 1 else "reveal-result", str(task),
                    first.decode(), second.decode()]
            if kind == 1:
                want.append(str(nonce))
            self.assertEqual(parsed, want)
        self.check_calls(cases, "complete")

    def test_original_rust_complete_template_parity(self):
        observed = unchanged_original_templates(self.rows, self.directory)
        self.assertEqual(observed, b"".join(expected(*row) for row in self.rows))
        cases, position = [], 0
        for row in self.rows:
            size, = struct.unpack_from("<Q", observed, position)
            end = position + 8 + size
            cases.append((frame(*row), 0, observed[position:end], end - position))
            position = end
        self.assertEqual(position, len(observed))
        self.check_calls(cases, "unchanged-original-rust")

    def test_framing_utf8_and_capacity_are_atomic(self):
        valid = frame(1, MAX, MAX, b"first", b"second")
        malformed = [valid[:size] for size in range(48)]
        malformed += [b"wrongtag" + valid[8:], valid + b"extra"]
        for offset, value in ((8, 0), (8, 3), (8, MAX), (32, MAX), (32, 12), (40, MAX), (40, 5)):
            changed = bytearray(valid)
            struct.pack_into("<Q", changed, offset, value)
            malformed.append(bytes(changed))
        malformed.append(frame(2, 1, 1, b"a", b"b"))
        for invalid in (b"\x80", b"\xc0\xaf", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\xf0\x9f"):
            malformed.extend([frame(1, 1, 2, invalid, b"ok"), frame(2, 1, 0, b"ok", invalid)])
        cases = [(raw, 100, b"", capacity) for raw in malformed for capacity in (0, 129)]
        for row in self.rows[:8] + self.rows[-2:]:
            answer = expected(*row)
            capacities = range(len(answer)) if len(answer) < 160 else (0, 7, 8, 65536, len(answer) - 1)
            cases.extend((frame(*row), 102, b"", capacity) for capacity in capacities)
        self.check_calls(cases, "atomic-refusal")

    def test_real_selfhost_input_and_output_above_fixture_extent(self):
        native = self.modules["selfhost"]
        request = {"library": str(native.library), "sha256": native.artifact_sha256}
        call = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--large-worker"],
                              input=json.dumps(request), text=True, capture_output=True, timeout=60, check=False)
        (self.directory / "large.stdout.raw").write_text(call.stdout)
        (self.directory / "large.stderr.raw").write_text(call.stderr)
        self.assertEqual(call.returncode, 0, call.stderr)
        result = json.loads(call.stdout)
        self.assertGreater(result["input_bytes"], 1 << 20)
        self.assertGreater(result["template_bytes"], 3 << 20)
        self.assertEqual([case["status"] for case in result["cases"]], [102, 0, 0])
        self.observations.append({"group": "large-owned-selfhost", **result})

    def test_unsigned_decimal_and_checked_measurement_boundaries(self):
        additions = [(0, 0), (0, MAX), (1, MAX), (MAX, 0), (MAX - 1, 0),
                     (MAX - 1, 1), (MAX - 2, 1), (MAX - 2, 2), (1 << 63, 1 << 63)]
        numbers = [0, MAX, (1 << 63) - 1, 1 << 63]
        numbers += [n for power in range(1, 20) for n in (10 ** power - 1, 10 ** power, 10 ** power + 1)]
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, backend=backend) as native:
                calls = [("wft_checked_add", [a, b]) for a, b in additions]
                calls += [("wft_decimal_size", [number]) for number in numbers]
                results = native.call_many(calls)
                expected_values = [a + b if a + b < MAX else MAX for a, b in additions]
                expected_values += [len(str(number)) for number in numbers]
                self.assertEqual([row.require_returned().value for row in results], expected_values)
                self.observations.append({"group": "scalar-arithmetic", "backend": backend,
                                          "calls": len(calls), "artifact_sha256": native.artifact_sha256})


if __name__ == "__main__":
    if sys.argv[1:] == ["--large-worker"]:
        large_worker()
    else:
        unittest.main()
