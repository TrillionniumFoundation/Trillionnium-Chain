"""Real standalone HIA guard ELF versus the complete frozen Rust implementation."""
from __future__ import annotations

import json
import os
from pathlib import Path
import resource
import struct
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

from hia.platform.build import run_native
from hia.platform.control_guard_cli.build import build, identity, inspect_static
from hia.tests import test_control_guard as fixture

CAP = 1 << 20
MASK = (1 << 64) - 1


class ControlGuardCli(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="trnm-hia-guard-cli-")
        cls.addClassCleanup(cls.tmp.cleanup)
        configured = os.environ.get("TRNM_HIA_GUARD_CLI_OUTPUT")
        cls.directory = Path(configured).absolute() if configured else Path(cls.tmp.name) / "evidence"
        cls.directory.mkdir(mode=0o700)
        paths = ["trillionnium/Cargo.toml", "trillionnium/Cargo.lock", "rust-toolchain.toml",
                 "hia/tests/control_guard_original.rs", "hia/tests/rust_crypto_reference.rs",
                 "hia/tests/test_control_guard.py", "hia/tests/test_control_guard_cli.py"]
        inputs = [fixture.ROOT / p for p in paths]
        for name in ("trnm-control-plane", "trnm-crypto-primitives", "trnm-protocol"):
            crate = fixture.ROOT / "trillionnium/crates" / name
            inputs.extend((crate / "Cargo.toml", *sorted((crate / "src").rglob("*.rs"))))
        cls.source_before = {path: identity(path) for path in inputs}
        cls.report = build(cls.directory / "native")
        cls.executable = cls.directory / "native/control-guard"
        cls.image = cls.executable.read_bytes()
        cls.addClassCleanup(cls.assert_sources)
        # Reuse the existing retained original crate tests and full input oracle.
        # Do not admit the optional externally built dependency shortcut here.
        oracle = type("ExactStandaloneGuardOracle", (fixture.ControlGuardNative,), {})
        oracle.directory = cls.directory / "rust"
        oracle.directory.mkdir(mode=0o700)
        (oracle.directory / "blobs").mkdir(mode=0o700)
        oracle.temporary = cls.tmp
        oracle.current_test, oracle.processes = "offline-cli", []
        with patch.dict(os.environ):
            os.environ.pop("HIA_CONTROL_PLANE_SHA2", None)
            os.environ["CARGO_NET_OFFLINE"] = "true"
            os.environ["CARGO_BUILD_JOBS"] = "2"
            oracle.build_original()
        cls.oracle = oracle
        cls.cpu_cases = cls.directory / "standalone"
        cls.cpu_cases.mkdir(mode=0o700)

    @classmethod
    def assert_sources(cls):
        for path, expected in cls.source_before.items():
            if identity(path) != expected:
                raise AssertionError("Original/qualification source changed: " + str(path))
        for name, expected in cls.report["sources"].items():
            if identity(fixture.ROOT / "hia" / name) != expected:
                raise AssertionError("HIA delivery source changed: " + name)
        expected = {n: cls.report["executable"][n] for n in ("bytes", "sha256")}
        if identity(cls.executable) != expected:
            raise AssertionError("CLI image changed during qualification")

    def exact(self, cases):
        cases = list(cases)
        request = b"".join(raw.hex().encode() + b"\n" for _, raw, _, _ in cases)
        original = self.oracle.process([self.oracle.original], request, kind=self._testMethodName)
        self.assertEqual(original.stderr, b"")
        lines = original.stdout.splitlines()
        self.assertEqual(len(lines), len(cases))
        for line, (name, raw, status, expected_rows) in zip(lines, cases, strict=True):
            code, encoded = line.split(b" ", 1)
            body = b"" if encoded == b"-" else bytes.fromhex(encoded.decode("ascii"))
            self.assertEqual(int(code), status, name)
            observed, receipt = run_native(self.image, raw, self.cpu_cases, name)
            self.assertEqual((receipt["exit_code"], observed, receipt["timed_out"], receipt["stderr_hex"],
                              receipt["cleanup"]), (status, body, False, "", None), name)
            self.assertEqual({p.name for p in Path(receipt["cwd"]).iterdir()},
                             {"stdin.raw", "stdout.raw", "stderr.raw", "receipt.json"}, name)
            if status == 0:
                self.assertEqual([(cat, err) for cat, err, _ in fixture.decode_output(body)], expected_rows, name)
            else:
                self.assertEqual(body, b"", name)

    def test_full_receipts_and_refusals_with_real_rust_signing(self):
        plan = fixture.plan(signer=fixture.SIGNER)
        request = [b"S " + fixture.SEED.hex().encode() + b" " + (domain + plan[280:312]).hex().encode() + b"\n"
                   for domain in (fixture.MESSAGE_DOMAIN, b"old-plan-domain")]
        signed = self.oracle.process([self.oracle.signer], b"".join(request), kind="rust-signing")
        rows = [tuple(bytes.fromhex(y.decode()) for y in x.split()) for x in signed.stdout.splitlines()]
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(public == fixture.PUBLIC for public, _ in rows))
        valid, wrong = (signature for _, signature in rows)
        changed = bytes([valid[0] ^ 1]) + valid[1:]
        def eval_sig(signature, **facts):
            marked = plan[:248] + fixture.domain_hash(fixture.SIGNATURE_DOMAIN, signature) + plan[280:]
            return fixture.evaluation(marked, **facts)
        good = eval_sig(valid)
        self.exact([
            ("signed-repeat-and-window", fixture.session([good, eval_sig(valid, height=201), good],
                signatures=[valid]), 0, [(0, 0), (1, 15), (0, 0)]),
            ("signature-bytes-mutated", fixture.session([eval_sig(changed)], signatures=[changed]), 0, [(2, 3)]),
            ("wrong-signing-domain", fixture.session([eval_sig(wrong)], signatures=[wrong]), 0, [(2, 3)]),
            ("missing-signature", fixture.session([good]), 0, [(2, 2)]),
            ("constructor-refusal", fixture.session([good], generation=0, signatures=[valid]), 12, None),
            ("constructor-invalid-bound", fixture.session(bounds=[fixture.bound(minimum=2, maximum=1)]), 10, None),
            ("constructor-duplicate-bound", fixture.session(bounds=[fixture.bound(), fixture.bound()]), 11, None),
            ("no-retained-signature-across-process", fixture.session([good]), 0, [(2, 2)]),
        ])

    def test_exact_eof_and_transport_capacity(self):
        forged = bytearray(self.image)
        struct.pack_into("<I", forged, 64 + 56 + 4, 7)  # RX text cannot be writable.
        for invalid in (self.image[:20], bytes(forged), self.image + b"\0"):
            with self.assertRaises(ValueError):
                inspect_static(invalid)
        value, signature = fixture.signed_plan()
        raw = fixture.session([fixture.evaluation(value)], signatures=[signature])
        cases = [(f"truncated-{i}", raw[:i], 100, None) for i in (0, 1, 7, 8, 111, 127, 135, 136, len(raw)-1)]
        cases.append(("trailing-byte", raw + b"\0", 100, None))
        for offset in (112, 120, 128):
            bad = bytearray(raw)
            struct.pack_into("<Q", bad, offset, MASK)
            cases.append((f"unrepresentable-count-{offset}", bytes(bad), 100, None))
        # The maximum-sized typed session contains no evaluations; no input or
        # signature bytes appear in the returned empty receipt table.
        exact = fixture.session(bounds=[fixture.bound(parameter=b"p" * 56)],
                                signatures=[signature] * ((CAP-256)//64))
        self.assertEqual(len(exact), CAP)
        cases.append(("exact-input-capacity", exact, 0, []))
        self.exact(cases)
        out, receipt = run_native(self.image, exact + b"\0", self.cpu_cases, "one-past-capacity")
        self.assertEqual((receipt["exit_code"], out, receipt["stderr_hex"]), (111, b"", ""))
        invalid_args = subprocess.run([self.executable, "extra"], capture_output=True, input=raw,
                                      cwd=self.cpu_cases, env={}, timeout=30, check=False)
        self.assertEqual((invalid_args.returncode, invalid_args.stdout, invalid_args.stderr), (110, b"", b""))

    def test_kernel_memory_limit_never_publishes(self):
        page = os.sysconf("SC_PAGE_SIZE")
        raw = fixture.session(bounds=[])
        self.assertLess(len(raw) + 176 + 16, page)
        for scratch_pages in (0, 1, 2):
            with subprocess.Popen([self.executable], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, cwd=self.cpu_cases, env={}) as child:
                try:
                    proc = Path(f"/proc/{child.pid}")
                    deadline = time.monotonic() + 3
                    while (proc / "exe").resolve(strict=True) != self.executable:
                        self.assertLess(time.monotonic(), deadline)
                        time.sleep(0.001)
                    initial_pages = int((proc / "statm").read_text().split()[0])
                    cap = (initial_pages + scratch_pages) * page
                    resource.prlimit(child.pid, resource.RLIMIT_AS, (cap, cap))
                    out, err = child.communicate(raw, timeout=30)
                finally:
                    if child.poll() is None:
                        child.kill()
                        child.wait(timeout=3)
            row = {"soft_and_hard_address_space_bytes": cap, "initial_vm_pages": initial_pages,
                   "page_size": page, "extra_pages": scratch_pages, "exit": child.returncode,
                   "stdout_hex": out.hex(), "stderr_hex": err.hex()}
            (self.cpu_cases / f"limited-pages-{scratch_pages}.json").write_text(json.dumps(row) + "\n")
            self.assertEqual((child.returncode, out, err), (103, b"", b""))


if __name__ == "__main__":
    unittest.main()
