"""Actual fixed SQLite rows framed by HIA and consumed by the existing fold."""
import re
import sqlite3
import struct
import unittest
from contextlib import closing
from hashlib import sha256
from pathlib import Path

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
NODE = ROOT / "hia/src/node"
HISTORY = ROOT / "trillionnium/crates/trnm-pon-node/src/store/history_page.rs"
QUERY = "a91020ba58b5cf16d5436bf509a24ad2d79960dfed49f38edba8859a0c357111"
CANARY = b"\xa7"


def words(*xs):
    return struct.pack("<" + "Q" * len(xs), *xs)


def identity(n):
    return words(n) + b"W" * 24


def typed(value):
    if value is None:
        return 0, b""
    if type(value) is int:
        return 1, struct.pack("<q", value)
    assert type(value) is bytes
    return 4, value


def descriptor(cell):
    return words(cell[0], len(cell[1]))


def directory(cells):
    return b"".join(map(descriptor, cells))


def values(cells):
    return b"".join(cell[1] for cell in cells)


def witness(query, start, after, seed, missing=None, wrong_child_height=False):
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE blocks(id BLOB PRIMARY KEY,parent,height,chainwork,state_root)")
        db.executemany("INSERT INTO blocks VALUES (?,?,?,?,?)", [
            (identity(i), identity(i - 1) if i else None, -1 if wrong_child_height and i == start else i,
             bytes([i]) * 64, bytes([i ^ 0x5a]) * 32)
            for i in range(67) if i != missing
        ])
        db.commit()
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        rows = db.execute(query, (identity(start), identity(after), identity(0), 64)).fetchall()
        db.rollback()
    bound = words(16, len(seed)) + b"".join(map(identity, (start, after, 0, *seed)))
    raw = bytearray(b"HCA00001" + words(0) + bound + words(len(rows)))
    expected = bytearray(b"HPF00001" + words(len(rows)) + bound)
    for row in rows:
        assert len(row) == 11
        cells = [typed(v) for v in row]
        raw.extend(b"".join(descriptor(cell) + cell[1] for cell in cells))
        child, parent, join = cells[:4], cells[4:8], cells[8:]
        left = b"HIR1\x00\x00\x00\x00" + directory(child) + values(child)
        right = b"HIR1\x00\x00\x00\x00" + directory(parent) + values(parent)
        expected.extend(directory(join) + words(len(left), len(right)) + values(join) + left + right)
    return bytes(raw), words(len(expected)) + expected, len(rows)


class HistoryCteFrame(unittest.TestCase):
    def test_original_column_order_to_existing_fold_on_stock_backends(self):
        [query] = re.findall(rb'"(WITH RECURSIVE ancestry.*?ORDER BY a.ordinal)"',
                             HISTORY.read_bytes(), re.DOTALL)
        self.assertEqual(sha256(query).hexdigest(), QUERY)
        query = query.decode()
        cases = [
            ("limit", 66, 0, [100, 101], None, False, 64, 0),
            ("short", 66, 63, [67], None, False, 3, 0),
            ("empty", 66, 66, [], None, False, 0, 40),
            ("missing-join", 66, 0, [], 65, False, 1, 41),
            ("negative-height", 66, 63, [], None, True, 3, 14),
        ]
        for backend in ("direct", "selfhost"):
            with NativeModule(NODE / "history_cte_frame.hepta", backend=backend, byte_exports=("f0",)) as frame, \
                 NativeModule(NODE / "history_page_fold.hepta", backend=backend, byte_exports=("f0",)) as fold:
                runs = []
                for name, start, after, seed, missing, bad_height, count, status in cases:
                    raw, expected, n = witness(query, start, after, seed, missing, bad_height)
                    self.assertEqual(n, count)
                    runs.append((name, start, seed, count, status, raw, expected))
                for name, start, seed, count, status, raw, expected in runs:
                    with self.subTest(backend=backend, case=name):
                        actual = frame.call("f0", [raw, CANARY * (len(expected) + 13), b""]).require_returned()
                        self.assertEqual((actual.value, actual.arguments[1]), (0, expected + CANARY * 13))
                        folded = fold.call("f0", [actual.arguments[1][8:len(expected)],
                                                 CANARY * 584, CANARY * 519]).require_returned()
                        self.assertEqual(folded.value, status)
                        self.assertEqual(folded.arguments[2][512:], CANARY * 7)
                        if not status:
                            keep = (seed + list(range(start, start - count, -1)))[-16:]
                            out = (words(count) + identity(start - count) + words(len(keep), 1, count, len(keep))
                                   + b"".join(map(identity, keep)))
                            self.assertEqual(folded.arguments[1], out + CANARY * (584 - len(out)))
                        else:
                            self.assertEqual(folded.arguments[1], CANARY * 584)
                _, _, _, _, _, raw, expected = runs[0]
                # Corrected framing must remain all-or-nothing on short output
                # and malformed or incomplete inert projections.
                prefix = 128 + 2 * 32
                first = prefix + 8
                for data, room, arena, code in [
                    (raw, len(expected) - 1, b"", 102),
                    (raw, len(expected), b"x", 100),
                    (raw[:-1], len(expected), b"", 100),
                    (raw + b"x", len(expected), b"", 100),
                    (raw[:prefix] + words(65) + raw[first:], len(expected), b"", 100),
                    (raw[:first] + words(3) + raw[first + 8:], len(expected), b"", 100),
                ]:
                    got = frame.call("f0", [data, CANARY * room, arena]).require_returned()
                    self.assertEqual((got.value, got.arguments[1]), (code, CANARY * room))
