"""Complete retained-group HIA selection/binding against exact original Rust."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from hia.tests.native_support import NativeModule
from hia.platform.mempool_durable_batch_v1.build import build
from hia.platform.mempool_durable_batch_v1.corpus import corpus, group, maximum_cases, projection, request
from hia.platform.mempool_durable_batch_v1.reference import HERE, original_results, retained_sections
from hia.platform.mempool_durable_batch_v1 import reference

SOURCE = HERE / "batch.hepta"
FILL = b"\xa7"
SCRATCH = b"\x5a" * 13
OBSERVATIONS = []


def native_compare(test, cases, expected, backend, *, wide=False):
    kwargs = {"max_input_extent": 2 << 20} if wide else {}
    with NativeModule(SOURCE, backend=backend, byte_exports=("f0",), **kwargs) as native:
        for start in range(0, len(cases), 20):
            selected = cases[start:start + 20]
            answers = expected[start:start + 20]
            calls = [("f0", [wire, FILL * (len(answer[1]) + 17 if answer[0] == 0 else 97), SCRATCH])
                     for (_, wire), answer in zip(selected, answers, strict=True)]
            result = native.call_many(calls, timeout=60)
            test.assertEqual(len(result), len(selected))
            for (label, _), (_, arguments), observed, (code, output) in zip(selected, calls, result, answers, strict=True):
                with test.subTest(backend=backend, case=label):
                    observed.require_returned()
                    test.assertEqual(observed.value, code)
                    test.assertEqual(observed.arguments[0], arguments[0])
                    test.assertEqual(observed.arguments[2], SCRATCH)
                    if code:
                        test.assertEqual(observed.arguments[1], arguments[1])
                    else:
                        test.assertEqual(observed.arguments[1], output + FILL * 17)
        OBSERVATIONS.append({"scope": "native", "backend": backend, "calls": len(cases),
                             "receipt": native.receipt, "wide_private_input": wide})


class MempoolDurableBatchTests(unittest.TestCase):
    def test_build_and_qualification_refuse_redirected_output_before_creation(self):
        from hia.platform.mempool_durable_batch_v1 import build as builder, qualify
        with tempfile.TemporaryDirectory(prefix="trnm-batch-output-controls-") as temporary:
            directory = Path(temporary).resolve()
            root = directory / "repo"
            root.mkdir()
            external = directory / "external"
            external.mkdir()
            link = directory / "redirect"
            link.symlink_to(root, target_is_directory=True)
            dangling = directory / "dangling"
            dangling.symlink_to(root / "leaf", target_is_directory=True)
            paths = (root / "direct", link / "symlink-parent", dangling,
                     external / ".." / "repo" / "dotdot", external)
            for output in paths:
                with self.subTest(path=str(output)), patch.object(builder, "ROOT", root):
                    with self.assertRaisesRegex(ValueError, "Fresh output directory"):
                        build(output, compiler="must-not-be-executed")
                with self.subTest(evidence=str(output)), patch.object(qualify, "ROOT", root), \
                        patch("sys.argv", ["qualify", "--out", str(output)]):
                    with self.assertRaisesRegex(ValueError, "Fresh external evidence"):
                        qualify.main()
                self.assertEqual(list(root.iterdir()), [])
                self.assertEqual(list(external.iterdir()), [])
        OBSERVATIONS.append({"scope": "fresh_external_output", "negative_controls": 10,
                             "destination_creation_before_refusal": False})

    def test_actual_original_complete_selection_and_binding(self):
        cases = corpus()
        expected, original = original_results(cases)
        self.assertGreater(len(cases), 800)
        self.assertEqual(expected[0], (0, projection([], [])))
        OBSERVATIONS.append({"scope": "actual_original_rust", **original})
        for backend in ("direct", "selfhost"):
            native_compare(self, cases, expected, backend)

    def test_source_bindings_are_exact_current_original_operations(self):
        sections, current = retained_sections()
        self.assertEqual(len(sections), 3)
        self.assertEqual(len(current), 64)
        for name, raw in sections.items():
            self.assertGreater(len(raw), 100, name)
        original_owner = reference.OWNER.read_bytes()
        original_metadata = (HERE / "original-binding.json").read_bytes()
        with tempfile.TemporaryDirectory(prefix="trnm-batch-source-controls-") as temporary:
            root = Path(temporary)
            here = root / "candidate"
            here.mkdir()
            owner = root / "trillionnium/crates/trnm-pon-node/src/store/mempool.rs"
            owner.parent.mkdir(parents=True)
            for mutation in ("section", "manifest", "duplicate-owner", "missing-owner"):
                for name, raw in sections.items():
                    (here / name).write_bytes(raw)
                owner.write_bytes(original_owner)
                (here / "original-binding.json").write_bytes(original_metadata)
                if mutation == "section":
                    (here / "original-selection.rs").write_bytes(sections["original-selection.rs"] + b" ")
                elif mutation == "manifest":
                    value = json.loads(original_metadata)
                    value["sections"]["original-binding.rs"]["sha256"] = "0" * 64
                    (here / "original-binding.json").write_text(json.dumps(value))
                elif mutation == "duplicate-owner":
                    owner.write_bytes(original_owner + sections["original-selection.rs"])
                else:
                    owner.write_bytes(original_owner.replace(sections["original-selection.rs"], b""))
                with self.subTest(mutation=mutation), patch.multiple(reference, ROOT=root, HERE=here, OWNER=owner):
                    with self.assertRaises(AssertionError):
                        retained_sections()
        OBSERVATIONS.append({"scope": "original_source_integrity", "negative_controls": 4,
                             "owner_source_sha256": current})

    def test_malformed_frames_and_refusals_do_not_publish(self):
        valid = request([group(1, 0, b"abc")])
        cases = [(valid[:n], 200, 1) for n in range(64)]
        def change(offset, value, original=valid):
            wire = bytearray(original)
            wire[offset:offset + 8] = struct.pack("<Q", value)
            return bytes(wire)
        cases.extend([(b"badmagic" + valid[8:], 200, 1), (change(8, 2), 200, 1),
                      (change(16, 0), 200, 4), (change(24, 524289), 200, 4),
                      (change(48, 1), 200, 1), (change(56, 1), 200, 1),
                      (change(32, 257), 200, 3), (change(96, 4), 200, 3),
                      (change(104, 0), 200, 3), (change(104, 17), 200, 3),
                      (change(112, 0), 200, 3), (change(112, 2049), 200, 3),
                      (valid, 74, 2), (request([]), 31, 2)])
        for cut in range(64, len(valid)):
            truncated = bytearray(valid[:cut])
            truncated[40:48] = struct.pack("<Q", cut)
            cases.append((bytes(truncated), 200, 3))
        extra = bytearray(valid + b"extra")
        extra[40:48] = struct.pack("<Q", len(extra))
        cases.append((bytes(extra), 200, 3))
        bad_ids = request([group(1, 0, b"abc")], batch=([b"x" * 32], [b"abc"]))
        bad_raw = request([group(1, 0, b"abc")], batch=([group(1, 0)[0]], [b"abd"]))
        cases.extend([(bad_ids, 0, 5), (bad_raw, 0, 5),
                      (change(8, 1), 200, 1),
                      (change(16, 0, change(96, 4)), 200, 4)])
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as native:
                calls = [("f0", [wire, FILL * n, SCRATCH]) for wire, n, _ in cases]
                observed = native.call_many(calls, timeout=60)
                for at, ((_, _, code), call, result) in enumerate(zip(cases, calls, observed, strict=True)):
                    with self.subTest(backend=backend, case=at):
                        result.require_returned()
                        self.assertEqual(result.value, code)
                        self.assertEqual(result.arguments, call[1])
                OBSERVATIONS.append({"scope": "native_atomic_refusals", "backend": backend,
                                     "calls": len(cases), "receipt": native.receipt})

    def test_full_original_source_capacity_and_full_byte_comparison(self):
        maximum = maximum_cases()
        native_compare(self, [(maximum[0][0], maximum[0][1])], [(0, maximum[0][2])], "direct")
        cases = [(label, wire) for label, wire, _ in maximum]
        expected = [(0, output) for _, _, output in maximum]
        changed = bytearray(maximum[1][1]); changed[-1] ^= 1
        cases.append(("last-byte-of-full-capacity-binding", bytes(changed)))
        expected.append((5, b""))
        native_compare(self, cases, expected, "selfhost", wide=True)

    def test_callable_static_c_abi_and_typed_rust_boundary(self):
        cases = corpus()[0:8] + corpus()[-2:]
        maximum = maximum_cases()
        cases.extend((name, wire) for name, wire, _ in maximum)
        expected, original = original_results(cases)
        with tempfile.TemporaryDirectory(prefix="trnm-batch-static-") as temporary:
            directory = Path(temporary)
            archive, receipt = build(directory / "native")
            exe = directory / "c-client"
            subprocess.run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-I", str(HERE),
                            str(HERE / "c_abi.c"), str(archive), "-o", str(exe)],
                           capture_output=True, check=True, timeout=60)
            query = "".join(str(len(output) + 17 if code == 0 else 97) + " " + wire.hex() + "\n"
                            for (_, wire), (code, output) in zip(cases, expected, strict=True))
            p = subprocess.run([str(exe)], input=query, text=True, capture_output=True, check=True, timeout=60)
            lines = p.stdout.splitlines()
            self.assertEqual(len(lines), len(cases))
            for row, (code, output) in zip(lines, expected, strict=True):
                actual_code, encoded = row.split(" ", 1)
                self.assertEqual(int(actual_code), code)
                self.assertEqual(bytes.fromhex(encoded), output + FILL * 17 if code == 0 else FILL * 97)
            rustc = os.environ.get("RUSTC", "rustc")
            rust_exe = directory / "typed-client"
            subprocess.run([rustc, "--edition=2021", "--test", "-O", "-Dwarnings", str(HERE / "consumer_tests.rs"),
                            "-L", "native=" + str(archive.parent), "-l", "static=trnm_mempool_durable_batch_v1",
                            "-o", str(rust_exe)], capture_output=True, check=True, timeout=60)
            typed = subprocess.run([str(rust_exe)], capture_output=True, text=True, check=True, timeout=60)
            self.assertIn("4 passed; 0 failed", typed.stdout)
            OBSERVATIONS.append({"scope": "callable_static_c_and_typed_rust", "calls": len(cases),
                                 "archive": receipt, "original": original, "typed_result": typed.stdout,
                                 "c_stdout_sha256": hashlib.sha256(p.stdout.encode()).hexdigest()})


if __name__ == "__main__":
    unittest.main()
