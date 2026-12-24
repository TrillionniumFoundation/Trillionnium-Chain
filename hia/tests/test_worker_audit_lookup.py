"""Native opaque audit-label lookup paired with the complete original Rust functions."""
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import re
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
AUDIT = ROOT / "trillionnium/crates/trnm-worker-agent/src/audit.rs"
MAIN = ROOT / "trillionnium/crates/trnm-worker-agent/src/main.rs"
HIA = ROOT / "hia/src/worker_agent/audit_lookup.hepta"
INVALID, CAPACITY = 0xffffffff, 0xfffffffe
FILL, SCRATCH = b"\xa5", b"\x19\x7e\xa3\x00\xff"
EVIDENCE_ROOT = None
ORIGINALS = {
    "is_invisible_filler": (1205, "1064a78befdcc1194eb7ee6bedb593f46329f120fee1b91e96e8c9d1a4bf799c"),
    "normalized_optional_field": (184, "c59e5a45832adb590e0455eb5ad2e93fbfe32db927fa7fc7b2b2879033c11070"),
    "trim_boundary_audit_fillers": (163, "9aee024c4e24f5f1df7fdb8b55e70aabb6b24fa4228f9e5af037e82e4cdda32c"),
    "normalized_provenance_label": (436, "e7e038b694df17f7cb74d469549356d816e4fc4b6d790b2f7071a3d8afbc14be"),
    "normalize_provenance_fingerprint_lookup": (1472, "e6a0e61a6f38c7c12fd8ad48a4cd475c45d1cea2f0601be8d1cefe236334f049"),
}
FILLERS = (0xfeff, 0x200b, 0x200c, 0x200d, 0x200e, 0x200f, 0x061c,
           0x2060, 0x2061, 0x2062, 0x2063, 0x2064, 0x2066, 0x2067, 0x2068,
           0x2069, 0x00ad, 0x034f, 0x180e, 0xfe0e, 0xfe0f)
SPACES = (*range(9, 14), 0x20, 0x85, 0xa0, 0x1680, *range(0x2000, 0x200b),
          0x2028, 0x2029, 0x202f, 0x205f, 0x3000)
WRAPPERS = ("'", '"', chr(96), "\\'", '\\"', "\\" + chr(96))


def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def original_sources(audit=None, main=None):
    audit = AUDIT.read_bytes() if audit is None else audit
    main = MAIN.read_bytes() if main is None else main
    originals = {}
    for name, (count, digest) in ORIGINALS.items():
        if name == "normalize_provenance_fingerprint_lookup":
            matches = re.findall(
                rb"(?ms)^(?:pub\(crate\) fn normalize_provenance_fingerprint_lookup|"
                rb"fn normalize_provenance_fingerprint_lookup_original)\([^\n]*\n.*?^\}\n", audit)
            retained = []
            for block in matches:
                if block.startswith(b"fn normalize_provenance_fingerprint_lookup_original("):
                    if (b"#[cfg(any(not(worker_decisions_hia), test))]\n" + block) not in audit:
                        raise AssertionError("Retained original lookup cfg changed")
                    block = block.replace(b"fn normalize_provenance_fingerprint_lookup_original(",
                                          b"pub(crate) fn normalize_provenance_fingerprint_lookup(", 1)
                if identity(block) == {"bytes": count, "sha256": digest}:
                    retained.append(block)
            if len(retained) != 1:
                raise AssertionError("Exactly one byte-exact ordinary lookup is required")
            originals[name] = retained[0]
        else:
            pattern = (rb"(?ms)^(?:pub\(crate\) )?fn " + name.encode()
                       + rb"\([^\n]*\n.*?^\}\n")
            matches = re.findall(pattern, main)
            if len(matches) != 1 or identity(matches[0]) != {"bytes": count, "sha256": digest}:
                raise AssertionError("Actual ordinary lookup helper changed: " + name)
            originals[name] = matches[0]
    return originals


RUNNER = r'''
use std::io::{self, Read, Write};

fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().lock().read_to_end(&mut input)?;
    let mut output = io::stdout().lock();
    let mut at: usize = 0;
    while at < input.len() {
        let header_end = at.checked_add(8).expect("oracle header extent");
        let length = u64::from_le_bytes(input[at..header_end].try_into().unwrap());
        at = header_end;
        let end = at.checked_add(usize::try_from(length).unwrap()).expect("oracle input extent");
        let value = std::str::from_utf8(&input[at..end]).expect("oracle UTF-8");
        at = end;
        match normalize_provenance_fingerprint_lookup(value) {
            None => {
                output.write_all(&[0])?;
                output.write_all(&0_u64.to_le_bytes())?;
            }
            Some(value) => {
                output.write_all(&[1])?;
                output.write_all(&(value.len() as u64).to_le_bytes())?;
                output.write_all(value.as_bytes())?;
            }
        }
    }
    Ok(())
}
'''


def build_oracle(directory):
    originals = original_sources()
    directory.mkdir(exist_ok=False)
    source = b"\n".join(originals.values()) + RUNNER.encode()
    for name, raw in originals.items():
        (directory / (name + ".rs")).write_bytes(raw)
    source_path, binary = directory / "oracle.rs", directory / "oracle"
    source_path.write_bytes(source)
    rustc = os.environ.get("RUSTC", "rustc")
    version = subprocess.run([rustc, "--version"], capture_output=True, timeout=15)
    if (version.returncode or version.stderr
            or version.stdout.decode().split()[:2] != ["rustc", "1.95.0"]):
        raise AssertionError("Pinned rustc 1.95.0 required")
    command = [rustc, "--edition=2021", "-Dwarnings", "-Copt-level=1", "-Cdebuginfo=0",
               str(source_path), "-o", str(binary)]
    result = subprocess.run(command, capture_output=True, timeout=180)
    (directory / "compiler.stdout.raw").write_bytes(result.stdout)
    (directory / "compiler.stderr.raw").write_bytes(result.stderr)
    proof = {"originals": {name: identity(raw) for name, raw in originals.items()},
             "source": identity(source), "rustc": version.stdout.decode().strip(),
             "argv": command, "returncode": result.returncode,
             "stdout": identity(result.stdout), "stderr": identity(result.stderr),
             "scope": "Only byte-exact ordinary text functions; standard library only."}
    if result.returncode == 0:
        proof["binary"] = identity(binary.read_bytes())
    (directory / "proof.json").write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
    if result.returncode:
        raise AssertionError("Original lookup oracle compilation failed: "
                             + result.stderr.decode(errors="replace"))
    return binary, proof


def ask_oracle(binary, values, evidence=None):
    encoded = [value.encode("utf-8") for value in values]
    request = b"".join(struct.pack("<Q", len(raw)) + raw for raw in encoded)
    result = subprocess.run([str(binary)], input=request, capture_output=True, timeout=60)
    if evidence is not None:
        evidence.mkdir(exist_ok=False)
        (evidence / "request.raw").write_bytes(request)
        (evidence / "stdout.raw").write_bytes(result.stdout)
        (evidence / "stderr.raw").write_bytes(result.stderr)
        (evidence / "process.json").write_text(json.dumps({
            "argv": [str(binary)], "returncode": result.returncode,
            "request": identity(request), "stdout": identity(result.stdout),
            "stderr": identity(result.stderr)}, indent=2, sort_keys=True) + "\n")
    if result.returncode or result.stderr:
        raise AssertionError("Original ordinary lookup oracle refused its valid UTF-8 input")
    at, answers = 0, []
    for _ in values:
        if at + 9 > len(result.stdout):
            raise AssertionError("Original lookup oracle response is truncated")
        tag, length = result.stdout[at], int.from_bytes(result.stdout[at + 1:at + 9], "little")
        at += 9
        if (tag not in (0, 1) or at + length > len(result.stdout)
                or (tag == 0) != (length == 0) or length > 128):
            raise AssertionError("Original lookup oracle response is malformed")
        raw = result.stdout[at:at + length]
        raw.decode("utf-8")
        answers.append(None if tag == 0 else raw)
        at += length
    if at != len(result.stdout):
        raise AssertionError("Original lookup oracle returned extra bytes")
    return answers


def wrapped(value, depth, token):
    for _ in range(depth):
        value = token + value + token
    return value


def semantic_cases():
    values = ["", " ", "\x00", "\r\n", "AbC", "  AbC \t", "***",
              "0XAA", "sha256:ABC", "{index_path}", "A|B", "A B", "A\\B",
              "e\u0301", "\u0301e", "東京😀", "\U0010ffff",
              "".join(chr(i) for i in range(33, 127))]
    for count in (0, 1, 2, 15, 16, 17, 31, 32, 33, 63, 64, 127, 128, 129, 255, 4097):
        for raw in ("A" * count, " " + "A" * count + " ", "\x00" + "A" * count + "\u200b"):
            values.append(raw)
    for cp in (*FILLERS, *SPACES, *range(0, 32), *range(127, 160)):
        c = chr(cp)
        values.extend((c, c + " AbC " + c, c + "'AbC'" + c,
                       "'" + c + "AbC" + c + "'", "A" + c + "B"))
    for cp in range(128):
        c = chr(cp)
        values.extend((c, "A" + c + "B", c + "AbC" + c))
    for depth in (0, 1, 2, 3, 15, 16, 17, 18, 31, 32, 33, 34, 40, 63, 64, 65):
        for token in WRAPPERS:
            for value in ("AbC", "", "  ", "***", "\u200b AbC \x00", "A" * 128, "A" * 129):
                values.append(wrapped(value, depth, token))
        value = "MiXeD"
        for i in range(depth):
            value = WRAPPERS[i % len(WRAPPERS)] + "\u200b " + value + " \x00" + WRAPPERS[i % len(WRAPPERS)]
        values.append(value)
    for left in WRAPPERS:
        for right in WRAPPERS:
            values.extend((left + "AbC" + right, left + right,
                           left + " \u200b AbC \x00 " + right))
    values.extend((" " * 65537 + "A" * 128 + "\u200b" * 9000,
                   "\x00" * 65537 + "A" * 128 + "\x7f" * 65537,
                   "'" + "\u200b" * 10000 + "A" * 128 + "\t" * 10000 + "'",
                   " " * 32769 + "A" * 129 + " " * 32769))
    rng = random.Random(0x57464c31)
    alphabet = "abcABC012 !#$%&()*+,-./:;<=>?@[\\]^_{|}~'\"" + chr(96) + "\x00\t\n\u200b\u3000é漢😀"
    for _ in range(256):
        value = "".join(rng.choice(alphabet) for _ in range(rng.randrange(140)))
        for _ in range(rng.randrange(20)):
            value = wrapped(value, 1, rng.choice(WRAPPERS))
        values.append(value)
    return list(dict.fromkeys(values))


def malformed_frames():
    values = [b"", b"W", b"WF", b"WFL", b"WFL0", b"BAD!abc", b"wfl1abc"]
    invalid = [bytes([b]) for b in range(128, 256)]
    invalid += [b"\xc0\xa0", b"\xc1\xbf", b"\xe0\x80\x80", b"\xed\xa0\x80",
                b"\xf0\x80\x80\x80", b"\xf4\x90\x80\x80", b"\xf5\x80\x80\x80",
                b"\xe2\x80", b"\xf0\x9f\x98", b"\xc2A", b"\xe2A\x80"]
    for payload in invalid:
        values.extend((b"WFL1" + payload, b"WFL1'" + payload + b"'",
                       b"WFL1" + b"A" * 129 + payload))
    values += [b"WFL1" + b" " * 65537 + b"\xff",
               b"WFL1" + b"A" * 262001 + b"\xff"]
    return list(dict.fromkeys(values))


class WorkerAuditLookup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if EVIDENCE_ROOT is None:
            temporary = tempfile.TemporaryDirectory(prefix="worker-audit-lookup-")
            cls.addClassCleanup(temporary.cleanup)
            root = Path(temporary.name)
            cls.evidence = None
        else:
            root = Path(EVIDENCE_ROOT)
            cls.evidence = root
        cls.oracle, cls.oracle_proof = build_oracle(root / "oracle")
        cls.cases = semantic_cases()
        evidence = None if cls.evidence is None else cls.evidence / "semantic-oracle"
        cls.answers = ask_oracle(cls.oracle, cls.cases, evidence)
        cls.modules, cls.native_calls, cls.process_serial = {}, {}, 0
        for backend in ("selfhost", "direct"):
            native = NativeModule(HIA, backend=backend, byte_exports=("f0",))
            cls.addClassCleanup(native.close)
            cls.modules[backend] = native
            cls.native_calls[backend] = 0
            if cls.evidence is not None:
                (cls.evidence / (backend + ".so")).write_bytes(native.library.read_bytes())
                (cls.evidence / (backend + ".receipt.json")).write_text(
                    json.dumps(native.receipt, indent=2, sort_keys=True) + "\n")
                (cls.evidence / (backend + ".core.json")).write_text(
                    json.dumps(native.document, sort_keys=True) + "\n")
        print("lookup original oracle " + json.dumps({
            "functions": cls.oracle_proof["originals"], "binary": cls.oracle_proof["binary"],
            "rustc": cls.oracle_proof["rustc"], "semantic_cases": len(cls.cases)},
            sort_keys=True), flush=True)

    @classmethod
    def tearDownClass(cls):
        if cls.evidence is not None:
            (cls.evidence / "native-call-counts.json").write_text(
                json.dumps(cls.native_calls, indent=2, sort_keys=True) + "\n")
        print("lookup native calls " + json.dumps(cls.native_calls, sort_keys=True), flush=True)

    def calls(self, backend, plans, batch_size=32):
        native = self.modules[backend]
        returned = []
        for start in range(0, len(plans), batch_size):
            batch = plans[start:start + batch_size]
            actual_run = subprocess.run
            evidence = None
            if self.evidence is not None:
                evidence = self.evidence / "native-processes" / (
                    f"{type(self).process_serial:05d}-{backend}")
                type(self).process_serial += 1
                evidence.mkdir(parents=True, exist_ok=False)

            def record_run(command, **kwargs):
                request = kwargs["input"]
                request = request.encode() if isinstance(request, str) else request
                if evidence is not None:
                    (evidence / "request.raw").write_bytes(request)
                    (evidence / "argv.json").write_text(json.dumps(command) + "\n")
                try:
                    result = actual_run(command, **kwargs)
                except subprocess.TimeoutExpired as error:
                    if evidence is not None:
                        for name, stream in (("stdout", error.stdout), ("stderr", error.stderr)):
                            data = b"" if stream is None else stream.encode() if isinstance(stream, str) else stream
                            (evidence / (name + ".partial.raw")).write_bytes(data)
                        (evidence / "observation.json").write_text(json.dumps({
                            "timed_out": True, "returncode": None, "timeout": error.timeout,
                            "exception": str(error), "request": identity(request),
                            "partial_streams_only": True}, indent=2, sort_keys=True) + "\n")
                    raise

                if evidence is not None:
                    stdout = result.stdout.encode() if isinstance(result.stdout, str) else result.stdout
                    stderr = result.stderr.encode() if isinstance(result.stderr, str) else result.stderr
                    (evidence / "stdout.raw").write_bytes(stdout)
                    (evidence / "stderr.raw").write_bytes(stderr)
                    (evidence / "observation.json").write_text(json.dumps({
                        "timed_out": False, "returncode": result.returncode,
                        "request": identity(request), "stdout": identity(stdout),
                        "stderr": identity(stderr), "artifact_sha256": native.artifact_sha256},
                        indent=2, sort_keys=True) + "\n")
                return result

            with patch("hia.tests.native_support.subprocess.run", new=record_run):
                actual = native.call_many(
                    [("f0", (raw, initial, scratch)) for raw, initial, scratch, _, _ in batch],
                    timeout=60)
            returned.extend(actual)
            self.native_calls[backend] += len(batch)
            self.assertEqual(len(actual), len(batch))
            for observed, (raw, initial, scratch, status, expected) in zip(actual, batch, strict=True):
                observed.require_returned()
                self.assertEqual((observed.value, tuple(observed.arguments)),
                                 (status, (raw, expected, scratch)),
                                 (backend, raw[:120], len(raw), len(initial)))

        return returned

    @staticmethod
    def plan(raw, answer, capacity=None, scratch=SCRATCH):
        payload = b"\x00" if answer is None else b"\x01" + answer
        if capacity is None:
            capacity = len(payload) + 13
        initial = FILL * capacity
        if capacity < len(payload):
            return raw, initial, scratch, CAPACITY, initial
        return raw, initial, scratch, len(payload), payload + initial[len(payload):]

    def test_complete_original_normalization_on_both_backends(self):
        self.assertEqual(len(SPACES), 25)
        self.assertEqual(len(FILLERS), 21)
        self.assertGreater(len(self.cases), 1000)
        self.assertEqual(self.answers[self.cases.index("***")], b"***")
        self.assertEqual(self.answers[self.cases.index("  AbC \t")], b"abc")
        plans = [self.plan(b"WFL1" + value.encode(), answer)
                 for value, answer in zip(self.cases, self.answers, strict=True)]
        for backend in ("selfhost", "direct"):
            self.calls(backend, plans)

    def test_full_utf8_validation_precedes_semantics_and_atomic_capacity(self):
        malformed = malformed_frames()
        plans = [(raw, initial, scratch, INVALID, initial)
                 for raw in malformed for initial in (b"", FILL, FILL * 129)
                 for scratch in (b"", SCRATCH)]
        for backend in ("selfhost", "direct"):
            self.calls(backend, plans)
        if self.evidence is not None:
            (self.evidence / "malformed-coverage.json").write_text(json.dumps({
                "frames": len(malformed), "output_capacities": [0, 1, 129],
                "scratch_spans": [0, len(SCRATCH)], "backends": 2,
                "whole_utf8_precedes_normalization_and_capacity": True},
                indent=2, sort_keys=True) + "\n")

    def test_sixteen_layers_and_actual_second_normalization_preserve_non_idempotence(self):
        cases = [(token, depth, value, wrapped(value, depth, token))
                 for token in WRAPPERS for depth in (0, 1, 15, 16, 17, 18, 31, 32, 33, 34, 63, 64)
                 for value in ("AbC", "")]
        values = [row[3] for row in cases]
        root = None if self.evidence is None else self.evidence / "first-call-oracle"
        first = ask_oracle(self.oracle, values, root)
        second_values = [answer.decode() for answer in first if answer is not None]
        root = None if self.evidence is None else self.evidence / "second-call-oracle"
        second = ask_oracle(self.oracle, second_values, root)
        first_by_case = {(token, depth, value): answer
                         for (token, depth, value, _), answer in zip(cases, first, strict=True)}
        second_by_input = dict(zip(second_values, second, strict=True))
        for token in WRAPPERS:
            for depth in (16, 17, 32, 33):
                first_expected = wrapped("abc", max(0, depth - 16), token).encode()
                second_expected = wrapped("abc", max(0, depth - 32), token).encode()
                self.assertEqual(first_by_case[token, depth, "AbC"], first_expected)
                self.assertEqual(second_by_input[first_expected.decode()], second_expected)
            empty_first = first_by_case[token, 17, ""]
            self.assertEqual(empty_first, (token + token).encode())
            self.assertIsNone(second_by_input[empty_first.decode()])
        for backend in ("selfhost", "direct"):
            first_actual = self.calls(backend, [self.plan(b"WFL1" + value.encode(), answer)
                                               for value, answer in zip(values, first, strict=True)])
            native_second_inputs = [got.arguments[1][1:got.value].decode()
                                    for got in first_actual if got.value > 1]
            self.assertEqual(native_second_inputs, second_values)
            self.calls(backend, [self.plan(b"WFL1" + value.encode(), answer)
                                 for value, answer in zip(native_second_inputs, second, strict=True)])
        if self.evidence is not None:
            (self.evidence / "two-call-coverage.json").write_text(json.dumps({
                "first_calls_per_backend": len(first), "second_calls_per_backend": len(second),
                "second_inputs_from_actual_first_native_outputs": True,
                "non_idempotent_depths": [17, 32, 33],
                "first_some_second_none": True}, indent=2, sort_keys=True) + "\n")


    def test_raw_width_original_source_guards_and_capacity_suffixes(self):
        values = ["", "\x00" * 257, "A", "A" * 127, "A" * 128, "A" * 129,
                  "***", "A\x00B", "\u200b" * 10000 + "A" * 128 + "\x7f" * 32769,
                  " " * 131073 + "A" * 128 + "\u3000" * 10000]
        root = None if self.evidence is None else self.evidence / "capacity-oracle"
        answers = ask_oracle(self.oracle, values, root)
        self.assertEqual(answers[-2:], [b"a" * 128, b"a" * 128])
        self.assertGreater(len(values[-1].encode()), 16000)
        plans = []
        for value, answer in zip(values, answers, strict=True):
            needed = 1 if answer is None else len(answer) + 1
            for capacity in sorted({0, 1, needed - 1, needed, needed + 37}):
                for scratch in (b"", SCRATCH * 97):
                    plans.append(self.plan(b"WFL1" + value.encode(), answer, capacity, scratch))
        for backend in ("selfhost", "direct"):
            self.calls(backend, plans, batch_size=4)
        audit, main = AUDIT.read_bytes(), MAIN.read_bytes()
        originals = original_sources(audit, main)
        original = originals["normalize_provenance_fingerprint_lookup"]
        retained = original if original in audit else original.replace(
            b"pub(crate) fn normalize_provenance_fingerprint_lookup(",
            b"fn normalize_provenance_fingerprint_lookup_original(", 1)
        self.assertEqual(audit.count(retained), 1)
        mutations = ((b"for _ in 0..16 {", b"for _ in 0..17 {"),
                     (b"bytes.len() >= 2", b"bytes.len() >= 3"),
                     (b"bytes.len() >= 4", b"bytes.len() >= 5"),
                     (b"normalized.as_str()), 128)", b"normalized.as_str()), 129)"),
                     (b"v.to_ascii_lowercase()", b"v.to_ascii_uppercase()"))
        for before, after in mutations:
            self.assertEqual(retained.count(before), 1)
            changed = audit.replace(retained, retained.replace(before, after, 1), 1)
            with self.assertRaisesRegex(AssertionError, "byte-exact ordinary lookup"):
                original_sources(changed, main)
        for name, raw in originals.items():
            if name == "normalize_provenance_fingerprint_lookup":
                continue
            self.assertEqual(main.count(raw), 1)
            changed = main.replace(raw, raw.replace(b"\n", b"\n ", 1), 1)
            with self.assertRaisesRegex(AssertionError, "Actual ordinary lookup helper changed"):
                original_sources(audit, changed)
        with tempfile.TemporaryDirectory(prefix="lookup-original-refusal-") as name:
            root = Path(name)
            modified = root / "audit.rs"
            modified.write_bytes(audit.replace(retained, retained.replace(*mutations[0], 1), 1))
            destination = root / "must-not-exist"
            with patch.dict(globals(), {"AUDIT": modified}), patch.object(subprocess, "run") as compiler:
                with self.assertRaisesRegex(AssertionError, "byte-exact ordinary lookup"):
                    build_oracle(destination)
                compiler.assert_not_called()
                self.assertFalse(destination.exists())


if __name__ == "__main__":
    unittest.main()
