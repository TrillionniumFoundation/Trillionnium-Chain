"""Actual clock static linking, Rust boundary controls, and text/edge refusals."""
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest

from hia.platform.worker_clock import static_build as static
from hia.platform.worker_journal_write.contract import elf
from hia.tests.test_worker_clock import request, run, vectors


class WorkerClockStatic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        name = os.environ.get("HIA_WORKER_CLOCK_STATIC_EVIDENCE")
        if name:
            cls.out = Path(name).absolute()
            cls.out.mkdir(parents=True, exist_ok=False)
        else:
            cls.temporary = tempfile.TemporaryDirectory(prefix="trnm-worker-clock-static-")
            cls.addClassCleanup(cls.temporary.cleanup)
            cls.out = Path(cls.temporary.name)
        cls.before = static.source_map()
        static.save(cls.out / "source-before.json", cls.before)
        existing = os.environ.get("HIA_WORKER_CLOCK_STATIC_NATIVE")
        cls.native = Path(existing).absolute() if existing else static.build(cls.out / "native")
        manifest = json.loads((cls.native / static.PUBLICATION[0]).read_bytes())
        static.require(manifest["sources"] == cls.before, "Supplied clock static source is stale")
        cls.archive = cls.native / static.ARCHIVE_NAME
        cls.fixture = cls.out / "clock-fixture.so"
        run(cls.out, "compile-static-clock-fixture", ["/usr/bin/gcc", "-std=c11", "-O2", "-Wall",
            "-Wextra", "-Werror", "-fPIC", "-shared", "-Wl,-z,noexecstack",
            static.HERE / "qualification/clock_fixture.c", "-o", cls.fixture])
        cls.binary = cls.out / "static-clock-caller"
        run(cls.out, "compile-static-clock-caller", ["/usr/bin/gcc", "-std=c11", "-O2", "-Wall",
            "-Wextra", "-Werror", "-I", static.HERE, static.HERE / "qualification/caller.c",
            cls.fixture, cls.archive, "-Wl,-rpath," + str(cls.out), "-Wl,-z,noexecstack", "-o", cls.binary])
        cls.image = cls.binary.read_bytes()
        cls.inspection = static.inspect_linked_text(cls.image, cls.native)
        static.save(cls.out / "static-clock-linked-text.json", cls.inspection)

    @classmethod
    def tearDownClass(cls):
        after = static.source_map()
        static.save(cls.out / "source-after.json", after)
        static.save(cls.out / "source-comparison.json", {"source_unchanged": cls.before == after,
                    "source_count": len(after)})
        if after != cls.before:
            raise AssertionError("Clock static qualification source changed")

    def test_actual_static_owner_preserves_complete_conversion_and_clock_count(self):
        rows = vectors()
        raw, stderr = run(self.out, "static-clock-fixed", [self.binary],
                          raw=b"".join(request(1, *row) for row in rows))
        self.assertEqual(stderr, b"")
        self.assertEqual(len(raw), len(rows) * 80)
        for index, (seconds, nanos) in enumerate(rows):
            status, count, magic, phase, framed, sec, ns, low, high, core = struct.unpack_from("<10Q", raw, index * 80)
            expected = seconds * 1000 + nanos // 1000000 if seconds >= 0 else 0
            self.assertEqual((status, count, phase, framed, core), (0, 1, 3, 0, 0))
            self.assertEqual(magic, int.from_bytes(b"WWCLKR01", "little"))
            self.assertEqual((sec, ns), (seconds & ((1 << 64) - 1), nanos))
            self.assertEqual(low | high << 64, expected)
        self.assertTrue(self.inspection["full_genuine_conversion_text"])
        self.assertEqual([row["symbol"] for row in self.inspection["objects"]], list(static.SYMBOLS))

    def test_linked_text_and_each_declared_call_edge_are_bound(self):
        _, sections, _, _ = elf(self.image)
        def file_offset(address):
            rows = [row for row in sections.values() if row["flags"] == 6
                    and row["address"] <= address < row["address"] + row["bytes"]]
            self.assertEqual(len(rows), 1)
            return rows[0]["offset"] + address - rows[0]["address"]
        changes = [row["text_address"] for row in self.inspection["objects"]]
        changes += [row["call_address"] + 1 for row in self.inspection["calls"]]
        for address in changes:
            with self.subTest(address=address):
                changed = bytearray(self.image)
                changed[file_offset(address)] ^= 1
                with self.assertRaises(ValueError):
                    static.inspect_linked_text(bytes(changed), self.native)
        self.assertEqual(self.binary.read_bytes(), self.image)

    def test_checked_rust_carrier_controls_use_the_exact_staged_module(self):
        rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
        version, _ = run(self.out, "clock-carrier-rust-version", [rustc, "--version"])
        self.assertEqual(version.split()[:2], [b"rustc", b"1.95.0"])
        source = static.BOUNDARY / "src/clock.rs"
        before = static.identity(source.read_bytes())
        program = self.out / "clock-carrier-controls"
        run(self.out, "compile-clock-carrier-controls", [rustc, "--edition=2021", "--test", "-Dwarnings",
            source, "-L", "native=" + str(self.native), "-l", "static=trnm_worker_clock_hia", "-o", program])
        roster, stderr = run(self.out, "clock-carrier-controls-roster", [program, "--list"])
        self.assertEqual(stderr, b"")
        expected = {
            "tests::accepts_full_width_timestamp_and_signed_os_error_only_in_their_phases",
            "tests::refuses_malformed_status_phase_and_preservation_without_a_clock_retry",
            "tests::os_refusal_preserves_the_original_unwrap_panic_payload",
        }
        self.assertEqual({line.removesuffix(b": test").decode() for line in roster.splitlines()
                          if line.endswith(b": test")}, expected)
        result, _ = run(self.out, "clock-carrier-controls", [program, "--test-threads=1"])
        self.assertIn(b"3 passed; 0 failed", result)
        self.assertEqual(before, static.identity(source.read_bytes()))


if __name__ == "__main__":
    unittest.main()
