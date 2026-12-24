"""Compare HIA with the original predicate and a disposable SQLite writer."""
from contextlib import closing
from hashlib import sha256
import os
from pathlib import Path
import random
import re
import sqlite3
import struct
import subprocess
import tempfile
import tomllib
import unittest

from hia.tests.native_support import NativeModule


ROOT = Path(__file__).resolve().parents[2]
HIA = ROOT / "hia/src/node/admission_readback.hepta"
DRIVER = Path(__file__).with_name("rust_admission_readback_reference.rs")
STORE = Path("trillionnium/crates/trnm-pon-node/src/store.rs")
ERRORS = Path("trillionnium/crates/trnm-pon-node/src/lib.rs")
PINS = (
    "9d79fd3c37db4a664d0a01b89e943276e07d2800cc64cb4986a1452ccf8fb820",
    "baafb16f125fda88b09d2342a0b6badb253497742c9a106921e8416e930f108d",
)
ROW = (("a", None, b""), ("b", b"\0", None), ("测试", b"before", b"after"))
PACKET = bytes((n * 37 + 11) % 256 for n in range(49_508))
BLOCK = bytes(range(32))


def run(command, *, data=None, cwd=ROOT, env=None):
    try:
        return subprocess.run(command, input=data, capture_output=True, check=True,
                              timeout=30, cwd=cwd, env=env)
    except subprocess.CalledProcessError as err:
        raise ValueError(err.stderr.decode("utf-8", "replace")) from err


def frozen():
    run(["git", "diff", "--quiet", "HEAD", "--", STORE, ERRORS])
    originals = [(ROOT / path).read_bytes() for path in (STORE, ERRORS)]
    if tuple(sha256(raw).hexdigest() for raw in originals) != PINS:
        raise ValueError("Original admission readback inputs changed")
    store, errs = originals[0].split(b"    fn persist_admission_execution(", 1)[1], originals[1]
    pat = (rb"(?ms)^            ensure\(\n                self\.delta_rows_with_progress"
           rb".*?^            \.map_err\(Error::local_integrity\)\?;\n")
    predicates = re.findall(pat, store)
    ensures = re.findall(rb"(?ms)^pub\(crate\) fn ensure\(.*?^}\n", errs)
    if len(predicates) != 1 or len(ensures) != 1:
        raise ValueError("Frozen admission readback was not unique")
    return (ensures[0] + b"impl OriginalBoundary<'_> {\n"
            + b"    fn exact_readback(&self, expected_deltas: Vec<Delta>, bytes: &[u8]) -> Result<()> {\n"
            + b"        let id = [0; 32];\n        let progress = |_| Ok(());\n"
            + predicates[0] + b"        Ok(())\n    }\n}\n")


def sqlite_contract():
    # frozen() binds the exact source containing both SQL strings and the two
    # table declarations. The original decoder is deliberately NOT emulated.
    frozen()
    raw = (ROOT / STORE).read_text()
    delta = re.findall(r'"(SELECT key,before,after FROM deltas WHERE block=\? ORDER BY key)"', raw)
    stored = re.findall(r'(?s)const STORED_PACKET_SQL: &str = "(.*?)";', raw)
    schema = re.findall(r"(?m)^CREATE TABLE (?:blocks|deltas)\(.*\);$", raw)
    if len(delta) != 1 or len(stored) != 1 or len(schema) != 2:
        raise ValueError("Original legacy SQL declarations were not unique")
    return delta[0], stored[0], schema


def rust_compare(frames):
    source, driver = frozen(), DRIVER.read_bytes()
    wire = b"".join(struct.pack("<I", len(row)) + row for row in frames)
    tool = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    configured = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = run([tool, "--version"]).stdout
    sysroot = Path(run([tool, "--print", "sysroot"]).stdout.decode().strip()).resolve(strict=True)
    rustc = sysroot / "bin/rustc"
    if version.decode().split()[:2] != ["rustc", configured] or run([rustc, "--version"]).stdout != version:
        raise ValueError("Pinned original rustc required")
    with tempfile.TemporaryDirectory(prefix="trnm-admission-readback-original-") as d:
        work = Path(d)
        (work / "frozen_admission_readback.rs").write_bytes(source)
        (work / "main.rs").write_bytes(driver)
        binary = work / "original"
        completed = run([rustc, "--edition=2021", "-Dwarnings", "main.rs", "-o", binary], cwd=work)
        actual = run([binary], data=wire, cwd=work, env={})
        if (completed.stderr or actual.stderr or len(actual.stdout) != len(frames)
                or not set(actual.stdout) <= {0, 1, 100} or frozen() != source
                or DRIVER.read_bytes() != driver or (work / "main.rs").read_bytes() != driver
                or (work / "frozen_admission_readback.rs").read_bytes() != source):
            raise ValueError("Invalid original admission readback result")
        return list(actual.stdout)


def le(value):
    return struct.pack("<Q", value)


def ordered(rows):
    encoded = bytearray(le(len(rows)))
    for key, before, after in rows:
        for val in (key.encode(), before, after):
            encoded += le(2**64 - 1) if val is None else le(len(val)) + val
    return bytes(encoded)


def pack(parts):
    return b"HIAARB01" + b"".join(le(len(p)) for p in parts) + b"".join(parts)


def frame(wanted, seen, packet, observed_packet):
    return pack((ordered(wanted), ordered(seen), packet, observed_packet))


def parity_cases():
    same = frame(ROW, ROW, PACKET, PACKET)
    tests = [(same, 0), (frame((), (), b"", b""), 0)]
    for observed in (ROW[::-1], ROW[:-1], (*ROW, ("z", b"a", None)),
                     (("a", b"", b""), *ROW[1:]), (("a\0", None, b""), *ROW[1:])):
        tests.append((frame(ROW, observed, PACKET, PACKET), 1))
    for packet in (PACKET[:-1], PACKET + b"\0", PACKET[:-1] + bytes((PACKET[-1] ^ 255,)), b""):
        tests.append((frame(ROW, ROW, PACKET, packet), 1))
    rng = random.Random(316)
    for count in (0, 1, 2, 32, 128, 255, 256):
        rows = tuple((f"k{i:03}", None if i % 2 == 0 else rng.randbytes(i % 41),
                      None if i % 3 == 0 else rng.randbytes(i % 19)) for i in range(count))
        tests += [(frame(rows, rows, b"\0", b"\0"), 0), (frame(rows, rows, b"\0", b""), 1)]
        if rows:
            tests.append((frame(rows, (*rows[:-1], ("!", None, b"")), b"~", b"~"), 1))
    payload = (1_048_576 - 56)//2
    max_frame = frame((), (), b"x"*payload, b"x"*payload)
    tests += [(max_frame, 0), (max_frame+b"\0", 100)]
    malformed = [
        b"",
        same[:39],
        same[:-1],
        b"L" + same[1:],
        same[:8] + le(2**64 - 1) + same[16:],
        pack((le(257), ordered(ROW), b"", b"")),
        pack((le(0) + b"x", ordered(()), b"", b"")),
        pack((le(1) + le(2**64 - 1), ordered(()), b"", b"")),
        pack((le(1) + le(1) + b"x" + le(16), ordered(()), b"", b"")),
        pack((le(1) + le(1) + b"x" + le(0), ordered(()), b"", b"")),
        pack((b"", ordered(()), b"", b"")),
    ]
    return tests + [(raw, 100) for raw in malformed]


def decision(native, row):
    out, scratch = b"\xa5"*16, b"\xa6"*128
    result = native.call("f0", [row, out, scratch]).require_returned()
    if list(result.arguments) != [row, out, scratch]:
        raise ValueError("HIA modified an owner buffer")
    return result.value


class AdmissionReadback(unittest.TestCase):
    def test_original_readback_and_both_native_compilers(self):
        cases = parity_cases()
        self.assertEqual(rust_compare([row for row, _ in cases]), [v for _, v in cases])
        for backend in ("direct", "selfhost"):
            with NativeModule(HIA, backend=backend, byte_exports=("f0",)) as native:
                self.assertEqual(native.exports, frozenset({"f0"}))
                for row, expect in cases:
                    with self.subTest(backend=backend, size=len(row), expected=expect):
                        # The stock public test wrapper rejects >1 MiB before
                        # invocation; the inner HIA check uses the same ceiling.
                        if len(row) > 1_048_576:
                            with self.assertRaises(ValueError):
                                decision(native, row)
                        else:
                            self.assertEqual(decision(native, row), expect)

    def test_wal_commit_rollback_and_independent_readback(self):
        delta, packet, schema = sqlite_contract()
        for backend in ("direct", "selfhost"):
            with NativeModule(HIA, backend=backend, byte_exports=("f0",)) as native:
                self.assertEqual(native.exports, frozenset({"f0"}))
                for shift, mode in enumerate(("correct", "missing", "null", "packet", "abort")):
                    with self.subTest(backend=backend, mode=mode):
                        observed, outcome = self.drive(native, delta, packet, schema, shift, mode)
                        original = rust_compare([observed])[0]
                        self.assertEqual(original, 0 if mode in ("correct", "abort") else 1)
                        self.assertEqual(outcome, mode == "correct")

    def drive(self, native, delta, packet, schema, shift, mode):
        key = bytes([shift])*32
        with tempfile.TemporaryDirectory(prefix="trnm-hia-admission-readback-") as folder:
            path = Path(folder) / "history.sqlite"
            with closing(sqlite3.connect(path, isolation_level=None, timeout=0)) as db:
                self.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
                db.execute("PRAGMA synchronous=FULL")
                self.assertEqual(db.execute("PRAGMA synchronous").fetchone(), (2,))
                for ddl in schema:
                    db.execute(ddl)
                db.execute("BEGIN IMMEDIATE")
                db.execute("INSERT INTO blocks VALUES(?,?,?,?,?,?)",
                           (key, BLOCK, 1, b"work", PACKET, b"state"))
                db.executemany("INSERT INTO deltas VALUES(?,?,?,?)",
                               ((key, *r) for r in reversed(ROW)))
                if mode == "missing":
                    db.execute("DELETE FROM deltas WHERE block=? AND key=?", (key, "a"))
                elif mode == "null":
                    db.execute("UPDATE deltas SET after=NULL WHERE block=? AND key=?", (key, "a"))
                elif mode == "packet":
                    db.execute("UPDATE blocks SET packet=? WHERE id=?", (PACKET[:-1], key))
                actual_rows = tuple(db.execute(delta, (key,)))
                actual_packet = db.execute(packet, (key,)).fetchone()[0]
                wire = frame(ROW, actual_rows, PACKET, actual_packet)
                before = path.stat()
                with closing(sqlite3.connect(path, isolation_level=None, timeout=0)) as peer:
                    self.assertEqual(list(peer.execute(delta, (key,))), [])
                    self.assertIsNone(peer.execute(packet, (key,)).fetchone())
                permit = decision(native, wire)
                self.assertEqual(permit, 0 if mode in ("correct", "abort") else 1)
                db.execute("COMMIT" if permit == 0 and mode != "abort" else "ROLLBACK")
            after = path.stat()
            self.assertEqual((before.st_dev, before.st_ino), (after.st_dev, after.st_ino))
            with closing(sqlite3.connect(path, isolation_level=None, timeout=0)) as peer:
                durable_packet = peer.execute(packet, (key,)).fetchone()
                durable_rows = tuple(peer.execute(delta, (key,)))
                self.assertEqual(durable_packet, (PACKET,) if mode == "correct" else None)
                self.assertEqual(durable_rows, ROW if mode == "correct" else ())
            return wire, durable_packet is not None
