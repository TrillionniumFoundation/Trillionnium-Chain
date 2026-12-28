"""Native HIA versus the byte-exact original Rust terminal-GC loop."""
from __future__ import annotations
import hashlib
import itertools
import json
import os
from pathlib import Path
import random
import shutil
import struct
import subprocess
import tempfile
import unittest
from unittest import mock
from hia.platform.mempool_terminal_gc_v1 import original_oracle, static_build
from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "hia/platform/mempool_terminal_gc_v1"
INVALID = (1 << 32) - 1
SHORT = INVALID - 1
U64 = (1 << 64) - 1


def frame(groups, *, height=10, new_records=1, new_bytes=199, max_records=None, max_bytes=524288):
    records = sum(len(rows) for _, rows in groups)
    retained_bytes = sum(row[0] for _, rows in groups for row in rows)
    maximum = max(records, new_records, 1) if max_records is None else max_records
    words = [826492756, height, new_records, new_bytes, maximum, max_bytes,
             len(groups), records, retained_bytes]
    for status, rows in groups:
        words.extend((status, len(rows)))
        for row in rows:
            words.extend(row)
    return struct.pack("<" + "Q" * len(words), *words)


def overwrite(raw, offset, value):
    changed = bytearray(raw)
    struct.pack_into("<Q", changed, offset, value)
    return bytes(changed)


class TerminalGcNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=ROOT,
                       check=True, capture_output=True, timeout=30)
        rustc = os.environ.get("RUSTC") or shutil.which("rustc")
        if not rustc:
            raise RuntimeError("actual Rust compiler required for the original-loop differential oracle")
        cls.rustc = rustc
        selected = os.environ.get("TRNM_TGC_QUALIFICATION_DIR")
        cls.temporary = None
        if selected:
            cls.out = Path(selected).absolute()
            if cls.out.is_relative_to(ROOT) or cls.out.exists():
                raise ValueError("fresh external qualification output required")
            cls.out.mkdir(parents=True)
        else:
            cls.temporary = tempfile.TemporaryDirectory(prefix="trnm-terminal-gc-")
            cls.out = Path(cls.temporary.name)
        cls.build = static_build.build(cls.out / "archives")
        cls.oracle, cls.oracle_receipt = original_oracle.build(cls.out / "original", rustc)
        cls.rustc = cls.oracle_receipt["compiler"]["executable"]["path"]
        cls.native = {}
        cls.calls = {backend: 0 for backend in ("direct", "selfhost")}
        cls.oracle_frames = 0
        for backend in ("direct", "selfhost"):
            module = NativeModule(HERE / "decision.hepta", byte_exports=("f0",), backend=backend)
            cls.native[backend] = module
            (cls.out / (backend + ".so")).write_bytes(module.library.read_bytes())
            (cls.out / (backend + ".emission.json")).write_text(json.dumps(module.receipt, indent=2, sort_keys=True) + "\n")

    @classmethod
    def tearDownClass(cls):
        for module in cls.native.values():
            module.close()
        (cls.out / "observations.json").write_text(json.dumps({
            "schema": "trnm.mempool-terminal-gc.native-observations.v1",
            "native_calls_checked": cls.calls, "original_rust_frames": cls.oracle_frames,
            "original_source_sha256": original_oracle.SOURCE_SHA256,
            "unittest_exit_status_is_the_qualification_result": True,
            "sqlite_writer_integrated": False,
        }, indent=2, sort_keys=True) + "\n")
        if cls.temporary:
            cls.temporary.cleanup()

    def original(self, frames):
        packet = b"".join(struct.pack("<I", len(item)) + item for item in frames)
        proc = subprocess.run([str(self.oracle)], input=packet, capture_output=True, timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stderr.decode(errors="replace"))
        lines = proc.stdout.decode().splitlines()
        self.assertEqual(len(lines), len(frames))
        answers = []
        for line in lines:
            parts = line.split(" ", 3)
            code = int(parts[0])
            if code:
                self.assertIn(code, (2, 3, 4))
                answers.append((code, 0, 0, []))
            else:
                self.assertEqual(len(parts), 4)
                indices = [] if not parts[3] else [int(v) for v in parts[3].split(",")]
                answers.append((0, int(parts[1]), int(parts[2]), indices))
        type(self).oracle_frames += len(frames)
        return answers

    def compare(self, frames, expected=None, capacities=None):
        if expected is None:
            expected = self.original(frames)
        sizes = capacities if capacities is not None else [2089] * len(frames)
        self.assertEqual(len(frames), len(expected))
        self.assertEqual(len(frames), len(sizes))
        for backend, module in self.native.items():
            for start in range(0, len(frames), 64):
                requests = [("f0", [raw, b"\xa5" * size, b"immutable-scratch\x00\xff"])
                            for raw, size in zip(frames[start:start+64], sizes[start:start+64])]
                answers = module.call_many(requests, timeout=60)
                for k, (request, answer) in enumerate(zip(requests, answers), start):
                    answer.require_returned()
                    code, records, byte_count, indices = expected[k]
                    wanted = b""
                    if code == 0:
                        wanted = struct.pack("<" + "Q" * (3 + len(indices)),
                                             len(indices), records, byte_count, *indices)
                        if sizes[k] < len(wanted):
                            code = SHORT
                    self.assertEqual(answer.value, code, (backend, k))
                    self.assertEqual(answer.arguments[0], request[1][0])
                    self.assertEqual(answer.arguments[2], request[1][2])
                    desired = (wanted + b"\xa5" * (sizes[k] - len(wanted))) if code == 0 else request[1][1]
                    self.assertEqual(answer.arguments[1], desired, (backend, k, code))
                type(self).calls[backend] += len(requests)

    def test_original_source_identity_and_extraction(self):
        raw = (ROOT / original_oracle.SOURCE).read_bytes()
        selected = original_oracle.extract(raw)
        self.assertEqual((self.out / "original/original_loop.rs").read_bytes(), selected)
        self.assertEqual(self.oracle_receipt["extracted_sha256"], hashlib.sha256(selected).hexdigest())
        self.assertEqual(self.oracle_receipt["extracted_sha256"], original_oracle.EXTRACTED_SHA256)
        self.assertEqual(self.oracle_receipt["historical_owner_source_sha256"], original_oracle.HISTORICAL_SOURCE_SHA256)
        self.assertIn(b".collect::<Result<Vec<bool>>>()?", selected)
        with self.assertRaisesRegex(ValueError, "source identity"):
            original_oracle.extract(raw + b"\n")
        changed = raw.replace(b"kept_records + raws.len() <= limits.max_records", b"kept_records + raws.len() < limits.max_records", 1)
        self.assertNotEqual(changed, raw)
        with mock.patch.object(original_oracle, "SOURCE_SHA256", hashlib.sha256(changed).hexdigest()):
            with self.assertRaisesRegex(ValueError, "extracted loop identity"):
                original_oracle.extract(changed)

    def test_original_compiler_identity_rejects_wrong_release_or_host(self):
        compiler = self.oracle_receipt["compiler"]
        raw = compiler["version_verbose"].encode()
        self.assertEqual(original_oracle.require_pinned_version(raw), raw.decode())
        self.assertEqual(original_oracle.file_identity(Path(compiler["executable"]["path"])),
                         compiler["executable"])
        rejected = [raw.replace(b"1.95.0", b"1.94.0"),
                    raw.replace(b"x86_64-unknown-linux-gnu", b"aarch64-unknown-linux-gnu")]
        for index, version in enumerate(rejected):
            out = self.out / f"rejected-rustc-{index}"
            process = subprocess.CompletedProcess([self.rustc, "--version", "--verbose"], 0, version, b"")
            with mock.patch.object(original_oracle.subprocess, "run", return_value=process) as run:
                with self.assertRaisesRegex(ValueError, "pinned original Rust"):
                    original_oracle.build(out, self.rustc)
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0], [self.rustc, "--version", "--verbose"])
            self.assertFalse((out / "original_gc.rs").exists())
            self.assertFalse((out / "original_gc").exists())
            self.assertFalse(json.loads((out / "identity-rejection.json").read_text())["compilation_started"])

    def test_original_control_flow_and_error_order(self):
        live = (199, 10, 2, 1, 0)
        consumed = (199, 10, 1, 1, 0)
        error = (199, 10, 1, 0, 1)
        expired_error = (199, 9, 1, 0, 1)
        cases = [
            frame([], max_records=1), frame([(1, [error])], max_records=2),
            frame([(1, [consumed])]), frame([(1, [live])]),
            frame([(2, [live, error])]), frame([(2, [expired_error])]),
            frame([(0, [error])]), frame([(3, [error])]),
            frame([(1, [consumed]), (2, [error])]),
            frame([(1, [live]), (2, [consumed])]), frame([(1, [live, consumed])]),
            frame([(2, [consumed])], max_records=2, max_bytes=199),
            frame([(2, [live])], max_records=2, max_bytes=199),
            frame([(2, [live])], max_records=1, max_bytes=199),
            frame([(2, [error])], max_records=1, max_bytes=199),
            frame([(1, [expired_error, consumed])]),
        ]
        expected = [
            (0, 0, 0, []), (0, 1, 199, []), (0, 0, 0, [0]), (3, 0, 0, []),
            (2, 0, 0, []), (0, 0, 0, [0]), (3, 0, 0, []), (3, 0, 0, []),
            (0, 1, 199, [0]), (0, 1, 199, [1]), (3, 0, 0, []),
            (0, 0, 0, [0]), (4, 0, 0, []), (3, 0, 0, []), (2, 0, 0, []),
            (0, 0, 0, [0]),
        ]
        self.assertEqual(self.original(cases), expected)
        self.compare(cases, expected)
        self.compare(cases, expected, [0] * len(cases))

    def test_full_width_boundary_cartesian(self):
        edges = (0, 1, (1 << 63) - 1, 1 << 63, U64)
        frames = [frame([(state, [(199, expiry, nonce, chain, 0)])], height=height)
                  for state, height, expiry, nonce, chain in itertools.product((1, 2), edges, edges, edges, edges)]
        frames += [frame([(state, [(199, expiry, U64, 0, 1)])], height=height)
                   for state, height, expiry in itertools.product(range(4), edges, edges)]
        self.compare(frames)

    def test_randomized_ordered_groups(self):
        rng = random.Random(0x54474331)
        cases = []
        edges = (0, 1, (1 << 63) - 1, 1 << 63, U64)
        for _ in range(1200):
            groups = []
            height = rng.choice(edges) if rng.randrange(3) == 0 else rng.getrandbits(64)
            for _ in range(rng.randrange(9)):
                rows = []
                for _ in range(rng.randrange(1, 9)):
                    expiry = rng.choice(edges + (height, max(0, height - 1)))
                    nonce = rng.choice(edges) if rng.randrange(2) else rng.getrandbits(64)
                    observed = rng.choice(edges + (nonce,))
                    rows.append((rng.randrange(1, 2049), expiry, nonce, observed, int(rng.randrange(11) == 0)))
                groups.append((rng.randrange(4), rows))
            retained = sum(len(rows) for _, rows in groups)
            retained_bytes = sum(row[0] for _, rows in groups for row in rows)
            new_records = rng.randrange(1, 17)
            new_bytes = rng.randrange(new_records, 2048 * new_records + 1)
            max_records = min(256, max(retained, new_records) + rng.randrange(4))
            max_bytes = min(524288, max(retained_bytes, new_bytes) + rng.randrange(4096))
            cases.append(frame(groups, height=height, new_records=new_records, new_bytes=new_bytes,
                               max_records=max_records, max_bytes=max_bytes))
        self.compare(cases)

    def test_maximum_frame_full_output_and_early_stop(self):
        groups = [(2, [(1, 1, 0, 0, 1)]) for _ in range(256)]
        all_groups = frame(groups, height=2, new_records=16, new_bytes=32768,
                           max_records=256, max_bytes=32768)
        self.assertEqual(len(all_groups), 14408)
        expected = [(0, 0, 0, list(range(256)))]
        self.assertEqual(self.original([all_groups]), expected)
        self.compare([all_groups] * 4, expected * 4, [0, 2071, 2072, 2089])
        large = [(1, [(2048, U64, U64, U64, 0)] * 16) for _ in range(16)]
        maximum_bytes = frame(large, height=U64, new_records=16, new_bytes=32768,
                              max_records=256, max_bytes=524288)
        self.compare([maximum_bytes])

    def test_malformed_frames_refuse_without_writing(self):
        valid = frame([(1, [(199, 10, 1, 1, 0), (199, 10, 1, 1, 0)]),
                       (2, [(199, 10, 1, 1, 0)])])
        cases = [valid[:length] for length in range(len(valid))]
        cases += [valid + b"x", b"\x00" * 14409]
        mutations = [(0, 0), (16, 0), (16, 17), (24, 0), (24, 2049),
                     (32, 0), (32, 257), (40, 0), (40, 524289), (48, 257),
                     (56, 2), (64, 598), (72, 4), (80, 0), (80, 17),
                     (88, 0), (88, 2049), (120, 2)]
        cases += [overwrite(valid, at, value) for at, value in mutations]
        cases += [overwrite(valid, at, U64) for at in (16, 24, 32, 40, 48, 56, 64, 72, 80, 88, 120)]
        expected = [(INVALID, 0, 0, [])] * len(cases)
        self.compare(cases, expected)
        self.compare(cases, expected, [0] * len(cases))

    def test_static_c_and_rust_typed_consumers(self):
        for backend in ("direct", "selfhost"):
            archive = Path(self.build["backends"][backend]["archive"]["path"])
            c_binary = self.out / (backend + "-c-consumer")
            rust_binary = self.out / (backend + "-rust-consumer")
            c_flags = ["-DTRNM_TGC_DIRECT_TEST_ABI"] if backend == "direct" else []
            rust_flags = ["--cfg", "trnm_tgc_direct_test_abi"] if backend == "direct" else []
            commands = [
                ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-Wpedantic", "-O2",
                 *c_flags, str(HERE / "c_consumer.c"), str(archive), "-o", str(c_binary)],
                [str(c_binary)],
                [self.rustc, "--edition=2021", "--test", "-D", "warnings", "-C", "opt-level=2",
                 *rust_flags, str(HERE / "rust_consumer.rs"), "-L", str(archive.parent), "-l",
                 "static=trnm_mempool_terminal_gc_" + backend, "-o", str(rust_binary)],
                [str(rust_binary), "--test-threads=1"],
            ]
            for index, command in enumerate(commands):
                proc = subprocess.run(command, capture_output=True, timeout=120)
                prefix = self.out / (backend + f"-consumer-{index}")
                prefix.with_suffix(".stdout").write_bytes(proc.stdout)
                prefix.with_suffix(".stderr").write_bytes(proc.stderr)
                prefix.with_suffix(".json").write_text(json.dumps({"argv": command, "returncode": proc.returncode}) + "\n")
                self.assertEqual(proc.returncode, 0, proc.stderr.decode(errors="replace"))

    def test_foreign_provider_faults_fail_closed_in_c_and_rust(self):
        for backend in ("direct", "selfhost"):
            c_flags = ["-DTRNM_TGC_DIRECT_TEST_ABI"] if backend == "direct" else []
            rust_flags = ["--cfg", "trnm_tgc_direct_test_abi"] if backend == "direct" else []
            provider = self.out / (backend + "-fault-provider.o")
            c_binary = self.out / (backend + "-c-fault-consumer")
            rust_binary = self.out / (backend + "-rust-fault-consumer")
            commands = [
                ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-Wpedantic", "-O2",
                 *c_flags, "-c", str(HERE / "fault_provider.c"), "-o", str(provider)],
                ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-Wpedantic", "-O2",
                 *c_flags, str(HERE / "c_fault_consumer.c"), str(provider), "-o", str(c_binary)],
                [str(c_binary)],
                [self.rustc, "--edition=2021", "--test", "-D", "warnings", "-C", "opt-level=2",
                 *rust_flags, str(HERE / "rust_fault_consumer.rs"), "-C", "link-arg=" + str(provider),
                 "-o", str(rust_binary)],
                [str(rust_binary), "--test-threads=1", "--nocapture"],
            ]
            for index, command in enumerate(commands):
                proc = subprocess.run(command, capture_output=True, timeout=120)
                prefix = self.out / (backend + f"-fault-{index}")
                prefix.with_suffix(".stdout").write_bytes(proc.stdout)
                prefix.with_suffix(".stderr").write_bytes(proc.stderr)
                prefix.with_suffix(".json").write_text(json.dumps({"argv": command, "returncode": proc.returncode}) + "\n")
                self.assertEqual(proc.returncode, 0, proc.stderr.decode(errors="replace"))


if __name__ == "__main__":
    unittest.main()
