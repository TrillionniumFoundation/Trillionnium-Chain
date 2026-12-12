"""Original real memfd cursor/read observations, versus both native stocks."""
from pathlib import Path
import struct

from hia.tests.native_support import NativeModule
from hia.tests.test_da_cell_adoption_transition import ROOT, run

SOURCE = ROOT / "hia/src/data_availability/cell_sealed_member_cursor.hepta"
PROBE = Path(__file__).with_name("rust_da_cell_sealed_member_cursor_probe.rs")
READ_ZERO = b"""        if self.position >= self.declared.payload_bytes || output.is_empty() {
            return Ok(0);
        }
"""
READ_IO = b"""        let read = self.file.read_at(&mut output[..length], self.position)?;
        self.position += read as u64;
"""
SEEK = b"""        self.position = u64::try_from(position)
            .map_err(|_| io::Error::new(io::ErrorKind::InvalidInput, "sealed loader seek"))?;
"""
HOOKS = (
    (READ_ZERO, READ_ZERO.replace(b"            return Ok(0);", b"""            #[cfg(test)]
            self.observe_hia_read(output.len(), 0, 0, self.position);
            return Ok(0);""")),
    (READ_IO, b"""        #[cfg(test)]
        let before = self.position;
""" + READ_IO + b"""        #[cfg(test)]
        self.observe_hia_read(output.len(), length, read, before);
"""),
    (SEEK, b"""        let checked = u64::try_from(position)
            .map_err(|_| io::Error::new(io::ErrorKind::InvalidInput, "sealed loader seek"));
        #[cfg(test)]
        self.observe_hia_seek(from, checked.as_ref().ok().copied());
        self.position = checked?;
"""),
)
ORIGINAL_CASES = (
    "independent_reader_cursors_and_failed_seek_do_not_change_other_readers",
    "native_tensor_parser_reads_declared_sealed_container",
)


def frame(op, pos, extent, arg, got):
    return struct.pack("<BQQQQ", op, pos, extent, arg & ((1 << 64)-1), got)


def instrument(original):
    annotated = original
    for before, after in HOOKS:
        if original.count(before) != 1:
            raise ValueError("unexpected original member cursor hook")
        annotated = annotated.replace(before, after)
    leaf = b"\n" + PROBE.read_bytes()
    annotated += leaf
    restored = annotated.removesuffix(leaf)
    for before, after in HOOKS:
        restored = restored.replace(after, before)
    if restored != original:
        raise ValueError("original reader changed outside exact test annotations")
    return annotated


def collect(test, root, binary):
    all_rows = []
    for case, exact_count in zip(ORIGINAL_CASES, (14, 22), strict=True):
        p = run([binary, "--exact", "cell::residency::sealed_loader::tests::"+case,
                 "--nocapture", "--test-threads=1"], cwd=root, timeout=45)
        test.assertIn(b"1 passed; 0 failed", p.stdout)
        test.assertEqual(p.stderr, b"")
        rows = [tuple(map(int, line.split(b"HIA_CURSOR ", 1)[1].split()))
                for line in p.stdout.splitlines() if b"HIA_CURSOR " in line]
        test.assertEqual(len(rows), exact_count)
        test.assertTrue(all(len(row) == 10 and row[-1] == 0 for row in rows))
        all_rows.append(rows)
    return all_rows


def verify(test, actual):
    first, tensor = actual
    test.assertEqual(len({(row[-3], row[-2]) for row in first}), 1)
    test.assertEqual(len({(row[-3], row[-2]) for row in tensor}), 2)
    test.assertGreaterEqual(sum(row[5] == 1 for row in first), 2)
    test.assertTrue(any(row[:1] == (3,) and row[1] > 0 and row[6] == 16 for row in first))
    test.assertTrue(any(row[0] == 3 and row[1] == row[2] and row[6] == 0 for row in first))
    raw_cases = [(frame(*row[:5]), row[5], row[6]) for group in actual for row in group]
    max_u64 = (1 << 64)-1
    # Only these additional private inputs model a short host result and
    # malformed receipt; the original real regular descriptors did not short-read.
    for fields, status, want in (
        ((4, 9, 100, 12, 3), 0, 12),
        ((4, 99, 100, 40, 2), 2, 0),
        ((4, max_u64, 100, 40, 1), 2, 0),
        ((4, 8, 100, 0, 1), 2, 0),
        ((4, 8, 100, 0, 0), 0, 8),
        ((1, 1 << 63, 100, -(1 << 63), 0), 0, 0),
        ((1, (1 << 63)-1, 100, -(1 << 63), 0), 1, 0),
        ((2, 5, 100, -101, 0), 1, 0),
        ((2, 5, 100, 17, 0), 0, 117),
        ((255, 0, 100, 0, 0), 256, 0),
    ):
        raw_cases.append((frame(*fields), status, want))
    guard = b"\xa5" * 13
    checks = [(raw, guard, status, struct.pack("<Q", want)+guard[8:] if status == 0 else guard)
              for raw, status, want in raw_cases]
    checks.extend(((b"", guard, 256, guard), (bytes(34), guard, 256, guard),
                   (raw_cases[0][0], guard[:7], 102, guard[:7])))
    for stock in ("direct", "selfhost"):
        with NativeModule(SOURCE, byte_exports=("f0",), backend=stock) as native:
            test.assertEqual(native.exports, frozenset({"f0"}))
            for acted, (raw, cap, status, expected) in zip(
                    native.call_many([("f0", (raw, cap, b"scratch"))
                                      for raw, cap, _, _ in checks]), checks, strict=True):
                acted.require_returned()
                test.assertEqual((acted.value, tuple(acted.arguments)),
                                 (status, (raw, expected, b"scratch")))
    return {"original_independent_cursor_observations":len(first),
            "original_tensor_reader_cursor_observations":len(tensor),
            "native_cursor_cases_per_stock":len(checks),
            "native_cursor_stocks":["direct","selfhost"],
            "original_shared_os_cursor":0}
