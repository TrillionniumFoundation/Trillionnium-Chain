"""Native Ack decision ABI against the unchanged Rust value-core extraction.

The extraction deliberately excludes file I/O and normalization. Paired tests
inside the ordinary Worker exercise those complete original call semantics.
No Python decision algorithm supplies expected valid verdicts.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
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
from hia.tests import worker_ack_flush_original as reference

SOURCE = ROOT / "hia/src/worker_agent/ack_flush_verdict.hepta"
OBSERVER = Path(__file__).with_name("rust_worker_ack_flush_value_observer.rs")
FILL = b"\xa5"
WORK = b"\x9c" * 17
TAGS = {
    b"idempotent_ok": 0,
    b"missing_tx_hash_receipt": 1,
    b"commit_rejected_skip_reveal": 2,
    b"deterministic_rejection": 3,
    b"retry_exhausted_or_transient": 4,
}


def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def save(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def original_results(directory, rows):
    compiler = os.environ.get("TRNM_HIA_RUSTC", os.environ.get("RUSTC", "rustc"))
    version = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    observed = subprocess.check_output([compiler, "--version"], timeout=10).decode().split()[:2]
    if observed != ["rustc", version]:
        raise ValueError("Pinned Rust compiler required for the original Ack core")
    core = reference.original_value_core((ROOT / reference.FLUSH).read_bytes())
    source, binary = directory / "original.rs", directory / "original"
    source.write_bytes(br'''type Result<T> = std::result::Result<T, std::convert::Infallible>;
struct Stage { rc: i32, terminal: bool }
fn original(facts: [bool; 6], commit_rc: i32, reveal_rc: i32)
    -> Result<(&'static str, &'static str, String)> {
    let [commit_idempotent_ok, reveal_idempotent_ok, commit_hash_observed,
         reveal_hash_observed, commit_terminal, reveal_terminal] = facts;
    let commit_res = Stage { rc: commit_rc, terminal: commit_terminal };
    let reveal_res = Stage { rc: reveal_rc, terminal: reveal_terminal };
''' + core + b"}\n" + OBSERVER.read_bytes())
    request = b"".join(raw + struct.pack("<ii", commit_rc, reveal_rc)
                       for raw, commit_rc, reveal_rc in rows)
    commands = []
    for label, argv, payload in (
        ("build", [compiler, "--edition=2021", "-Dwarnings", str(source), "-o", str(binary)], None),
        ("run", [str(binary)], request),
    ):
        result = subprocess.run(argv, input=payload, capture_output=True, timeout=30, check=False)
        (directory / (label + ".stdout.raw")).write_bytes(result.stdout)
        (directory / (label + ".stderr.raw")).write_bytes(result.stderr)
        commands.append({"argv": argv, "exit_code": result.returncode,
                         "stdout": identity(result.stdout), "stderr": identity(result.stderr)})
        save(directory / "commands.json", commands)
        if result.returncode or result.stderr:
            raise AssertionError((label, result.returncode, result.stderr))
    (directory / "input.bin").write_bytes(request)
    lines = result.stdout.splitlines()
    if len(lines) != len(rows):
        raise AssertionError("Original Ack oracle did not return every request")
    answers = []
    for line in lines:
        status, reason, detail = line.split(b"\t")
        if reason not in TAGS or status not in (b"accepted", b"failed", b"rejected") or not detail:
            raise AssertionError("Original Ack oracle returned an unexpected protocol record")
        answers.append(bytes([TAGS[reason], 0, 0, 0, 0]))
    save(directory / "binding.json", {
        "original": reference.original_ack_binding(), "extracted_core": identity(core),
        "fixture_source": identity(source.read_bytes()), "binary": identity(binary.read_bytes()),
        "cases": len(rows), "scope": "unchanged_value_core_excluding_io_and_normalization",
    })
    return answers


class WorkerAckFlushVerdict(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        retained = os.environ.get("HIA_WORKER_ACK_VERDICT_EVIDENCE")
        if retained:
            cls.directory = Path(retained)
            cls.directory.mkdir(parents=True, exist_ok=False)
        else:
            temporary = tempfile.TemporaryDirectory(prefix="trnm-ack-verdict-")
            cls.addClassCleanup(temporary.cleanup)
            cls.directory = Path(temporary.name)
        paths = (SOURCE, ROOT / reference.FLUSH, Path(__file__), OBSERVER,
                 Path(reference.__file__), ROOT / "hia/components.json",
                 ROOT / "hia/toolchain.lock.json", ROOT / "hia/tools/toolchain.py",
                 ROOT / "hia/tests/native_support.py", ROOT / "rust-toolchain.toml")
        cls.before = {p.relative_to(ROOT).as_posix(): identity(p.read_bytes()) for p in paths}
        save(cls.directory / "source-before.json", cls.before)
        cls.modules, cls.observations = {}, []
        for backend in ("direct", "selfhost"):
            native = NativeModule(SOURCE, backend=backend, byte_exports=("f0",))
            cls.addClassCleanup(native.close)
            cls.modules[backend] = native
            shutil.copyfile(native.library, cls.directory / (backend + ".so"))
            save(cls.directory / (backend + "-receipt.json"), native.receipt)

    @classmethod
    def tearDownClass(cls):
        after = {name: identity((ROOT / name).read_bytes()) for name in cls.before}
        save(cls.directory / "source-after.json", after)
        save(cls.directory / "observations.json", {
            "cases": cls.observations, "source_unchanged": after == cls.before,
            "whole_worker_native": False, "production_activation": False,
        })
        if after != cls.before:
            raise AssertionError("Ack qualification sources changed during execution")

    def check_calls(self, cases, group):
        for backend, native in self.modules.items():
            for offset in range(0, len(cases), 256):
                batch = cases[offset:offset + 256]
                calls = [("f0", [raw, FILL * capacity, WORK]) for raw, _, _, capacity in batch]
                results = native.call_many(calls)
                for index, (observed, (raw, status, answer, capacity)) in enumerate(zip(results, batch, strict=True)):
                    with self.subTest(backend=backend, group=group, case=offset + index):
                        self.assertEqual(observed.require_returned().value, status)
                        self.assertEqual(observed.arguments,
                                         [raw, answer + FILL * (capacity - len(answer)), WORK])
                        self.observations.append({"backend": backend, "group": group,
                                                  "case": offset + index, "input": identity(raw),
                                                  "capacity": capacity, "status": status,
                                                  "output": identity(observed.arguments[1])})

    def test_all_fact_patterns_match_unchanged_rust_value_core(self):
        frames = [bytes((mask >> bit) & 1 for bit in range(6)) for mask in range(64)]
        codes = [(0, 0), (-(1 << 31), (1 << 31) - 1), ((1 << 31) - 1, -(1 << 31)), (-1, 17)]
        rows = [(raw, commit, reveal) for raw in frames for commit, reveal in codes]
        directory = self.directory / "original"
        directory.mkdir()
        answers = original_results(directory, rows)
        self.assertEqual({answer[0] for answer in answers}, set(range(5)))
        cases = [(row[0], 0, answer, 5 + index % 13)
                 for index, (row, answer) in enumerate(zip(rows, answers, strict=True))]
        self.check_calls(cases, "original-rust-all-64-facts-and-full-i32")

    def test_every_nonboolean_flag_refuses_without_writes(self):
        cases = []
        for position in range(6):
            for value in range(2, 256):
                raw = bytearray(b"\1" * 6)
                raw[position] = value
                cases.append((bytes(raw), 1, b"", 22))
        self.check_calls(cases, "all-1524-invalid-flag-bytes")

    def test_exact_frame_and_output_capacity_refuse_atomically(self):
        frames = [b"\0" * size for size in range(17) if size != 6]
        cases = [(raw, 1, b"", 22) for raw in frames]
        cases += [(b"\1" * 6, 1, b"", capacity) for capacity in range(5)]
        self.check_calls(cases, "framing-and-capacity")


if __name__ == "__main__":
    unittest.main()
