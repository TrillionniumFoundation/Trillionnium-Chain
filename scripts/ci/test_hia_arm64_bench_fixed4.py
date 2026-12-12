#!/usr/bin/env python3
"""Local source/Core/IR and transport tests; no ARM64 execution claim."""
import io
from pathlib import Path
import struct
import sys
import tarfile
import tempfile
import unittest
import zipfile

import hia_arm64_bench_fixed4 as q


class FixedFourGateTests(unittest.TestCase):
    def test_exact_composition_core_and_stock_arm64_ir(self):
        core, ir, inputs = q.assemble(q.ROOT, HEPTA)
        self.assertEqual((core.sha256, ir.sha256, ir.exports), (q.CORE, q.IR, (q.EXPORT,)))
        self.assertEqual(set(inputs), {q.SOURCE, "hia/components.json",
                                      "hia/src/bench/decimal.hepta", "hia/src/bench/workload.hepta"})
        self.assertIn(b'target triple = "aarch64-unknown-linux-gnu"', ir.text.encode())

    def test_locked_rust_observer_and_independent_expected_transport(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)
            src, exe = path / "ref.rs", path / "ref"
            src.write_bytes(q.reference_source(q.ROOT))
            ver = q.run(["rustc", "-vV"])
            self.assertIn(b"release: 1.95.0\n", ver)
            self.assertIn(f"commit-hash: {q.RUST}\n".encode(), ver)
            q.run(["rustc", "--edition=2021", "-O", src, "-o", exe])
            observed = q.run([exe], data=q.original_request())
            request, expected = q.native_request_oracle(observed)
        self.assertEqual(len(q.finite_bits()), 144)
        self.assertEqual(len(q.controls()), 31)
        self.assertEqual(len(request.splitlines()), 175)
        self.assertIn(b"-0.0000\n", observed.splitlines(keepends=True))
        self.assertTrue(expected.splitlines()[0].startswith(b"0 0600000000000000302e30303030"))
        with self.assertRaisesRegex(ValueError, "frozen cross-check"):
            q.native_request_oracle(observed[:-1])
        for code in (b"1", b"2", b"3", b"100"):
            self.assertIn(code, expected.splitlines()[144:])
        self.assertEqual(q.controls()[17][1:], (0, 0, 2))

    def test_wrong_elf_and_duplicate_receipt_keys_fail_closed(self):
        wrong_machine = b"\x7fELF\x02\x01\x01" + bytes(9) + struct.pack("<HHI", 1, 62, 1) + bytes(40)
        with self.assertRaisesRegex(ValueError, "ARM64 ELF"):
            q.elf(wrong_machine, {1})
        with self.assertRaisesRegex(ValueError, "duplicate"):
            q.unique([("target", "aarch64"), ("target", "x86_64")])

    def test_archive_digest_and_member_fences(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "artifact.zip"
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("../unexpected", b"bad")
            raw = path.read_bytes()
            args = [q.ROOT, path, "", "a" * 40, "b" * 40, "1", "1"]
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                q.verify_archive(*args)
            args[2] = q.digest(raw)
            with self.assertRaisesRegex(ValueError, "archive layout"):
                q.verify_archive(*args)
            payload = io.BytesIO()
            with tarfile.open(fileobj=payload, mode="w", format=tarfile.USTAR_FORMAT) as ar:
                m = tarfile.TarInfo("../not-an-artifact")
                m.size = 1
                ar.addfile(m, io.BytesIO(b"x"))
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("hia-arm64-bench-fixed4.tar", payload.getvalue())
            args[2] = q.digest(path.read_bytes())
            with self.assertRaisesRegex(ValueError, "evidence member"):
                q.verify_archive(*args)

    @unittest.skipUnless(q.platform.machine() == "x86_64", "optional local x86-64 Direct execution")
    def test_same_core_really_executes_locally_without_claiming_arm64(self):
        core, ir, _ = q.assemble(q.ROOT, HEPTA)
        self.assertEqual((core.sha256, ir.sha256), (q.CORE, q.IR))
        from hepta.hia_program_native import compile_program_machine, emit_program_machine
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)
            obj, code, ref = path / "local.o", path / "local", path / "ref"
            reference = path / "reference.rs"
            reference.write_bytes(q.reference_source(q.ROOT))
            q.run(["rustc", "--edition=2021", "-O", reference, "-o", ref])
            receipt = compile_program_machine(emit_program_machine(core), program=core, output=obj, kind="object")
            self.assertEqual(receipt["target"], "x86_64-unknown-linux-gnu")
            q.run(["rustc", "--edition=2021", "-O", "-C", f"link-arg={obj}", q.ROOT / q.DRIVER, "-o", code])
            req, expected = q.native_request_oracle(q.run([ref], data=q.original_request()))
            actual = q.run([code], data=req, timeout=90)
            self.assertEqual(actual, expected)
            self.assertEqual(q.digest(actual), "133e6e54c8031aacc6f6a7b1e5254d93e5d6d5b8f868d42af56083fc0ec5ea18")

    @unittest.skipIf(q.platform.machine() == "aarch64", "non-ARM host negative control")
    def test_wrong_host_cannot_issue_a_hosted_qualification(self):
        with self.assertRaisesRegex(ValueError, "actual hosted"):
            q.host()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: test_hia_arm64_bench_fixed4.py pinned-hepta-checkout")
    HEPTA = Path(sys.argv.pop()).resolve(strict=True)
    unittest.main(verbosity=2)
