"""Qualify the bounded M13 ordered delta selectors against the locked Rust owner."""
import hashlib
import random
import struct
import tempfile
import unittest
from pathlib import Path

from hia.tests.native_support import MAX_EXTENT, NativeModule
from hia.tests.test_state_import_snapshot_shadow import CRATE, LOCK, MANIFEST, _build_original, _run

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/state_import/incremental_delta_derive_selectors.hepta"
ADAPTER = ROOT / "hia/tests/rust_state_import_incremental_delta_derive_selectors_reference.rs"
WORK = 768
OUT = b"\xa5" * 21


def wire(base, target):
    def row(ns, key, value):
        return struct.pack("<IIII", len(ns), len(key), len(value), 1) + ns + key + value

    return struct.pack(">QQ", len(base), len(target)) + b"".join(row(*r) for r in (*base, *target))


def corpus():
    same = (b"a", b"\x00", b"unchanged")
    wide = MAX_EXTENT - 52
    fixtures = [
        ((), (), b""),
        ((same,), (same,), b""),
        ((same,), (), b"\x00"),
        ((), (same,), b"\x80"),
        (
            (same, (b"a", b"\x00\xff", b"delete"), (b"a", b"\xff", b"old"), (b"z", b"k", b"")),
            (same, (b"a", b"\x01", b""), (b"a", b"\xff", b"new"), (b"aa", b"\x00", b"new")),
            b"\x01\x81\x82\x83\x03",
        ),
        (((b"a", b"k", b"pre"),), ((b"a", b"k", b"prefix"),), b"\x80"),
        (((b"a", b"k", b"x" * wide),), ((b"a", b"k", b""),), b"\x80"),
        (
            tuple((b"0", bytes([i]), b"") for i in range(8)),
            tuple((b"1", bytes([i]), b"") for i in range(8)),
            bytes([*range(8), *range(128, 136)]),
        ),
    ]
    rng = random.Random(11013)
    keys = [(b"a", b"\x00"), (b"a", b"\x00\xff"), (b"a", b"\xff"),
            (b"aa", b"b"), (b"b", b"a"), (b"\xff", b"\x00")]
    values = [b"", b"\x00", b"\xff", b"\xff\x00", b"x" * 31]
    for _ in range(32):
        a = tuple((*k, rng.choice(values)) for k in keys if rng.randrange(2))
        b = tuple((*k, rng.choice(values)) for k in keys if rng.randrange(2))
        old = {(n, k): (i, v) for i, (n, k, v) in enumerate(a)}
        new = {(n, k): (i, v) for i, (n, k, v) in enumerate(b)}
        golden = bytes(
            (128 + new[k][0]) if k in new else old[k][0]
            for k in sorted(old.keys() | new.keys())
            if k not in old or k not in new or old[k][1] != new[k][1]
        )
        fixtures.append((a, b, golden))
    good = [(wire(a, b), 0, bytes((len(g),)) + g) for a, b, g in fixtures]
    assert len(good[6][0]) == MAX_EXTENT
    return good + [
        (wire((same, same), ()), 109, b""),
        (wire((), (same, same)), 109, b""),
        (wire(((b"z", b"a", b""), same), ()), 109, b""),
        (wire(((b"validator_signing_state-extra", b"k", b""),), ()), 118, b""),
        (wire((), ((b"operator_recovery_key", b"k", b""),)), 118, b""),
        (wire((), ((b"", b"k", b""),)), 118, b""),
        (wire(((b"a", b"", b""),), ()), 118, b""),
        (wire((), ((b"a" * 129, b"k", b""),)), 118, b""),
        (wire((), ((b"a", b"k" * 65537, b""),)), 118, b""),
        # First base refusal precedes a different target refusal.
        (wire((same, same), ((b"", b"k", b""),)), 109, b""),
    ]


class StateImportIncrementalDeltaDeriveSelectors(unittest.TestCase):
    def test_original_rust_observes_exact_selectors_and_refusal_order(self):
        cases = corpus()
        files = (MANIFEST, LOCK, CRATE / "Cargo.toml", CRATE / "src/lib.rs", ADAPTER)
        unchanged = tuple(hashlib.sha256(p.read_bytes()).digest() for p in files)
        with tempfile.TemporaryDirectory(prefix="m13-original-derive-") as tmp:
            binary, _ = _build_original(Path(tmp), ADAPTER)
            packets = b"".join(struct.pack("<I", len(raw)) + raw for raw, _, _ in cases)
            obs = _run([binary], input=packets)
        self.assertEqual(obs.stderr, b"")
        self.assertEqual(obs.stdout, b"".join(bytes((status,)) + result for _, status, result in cases))
        self.assertEqual(tuple(hashlib.sha256(p.read_bytes()).digest() for p in files), unchanged)

    def run_native(self, backend):
        normal = corpus()
        empty, _, _ = normal[0]
        one, _, _ = normal[1]
        controls = [
            (b"", 100, b"", WORK, len(OUT)),
            (empty[:-1], 100, b"", WORK, len(OUT)),
            (one[:-1], 100, b"", WORK, len(OUT)),
            (one + b"\0", 100, b"", WORK, len(OUT)),
            (one[:28] + b"\0" + one[29:], 100, b"", WORK, len(OUT)),
            (empty, 102, b"", WORK - 1, len(OUT)),
            (empty, 102, b"", WORK, 16),
            (struct.pack(">QQ", 9, 0), 102, b"", WORK, len(OUT)),
            (struct.pack(">QQ", 0, 9), 102, b"", WORK, len(OUT)),
        ]
        vectors = [(raw, rc, data, WORK + 5, len(OUT)) for raw, rc, data in normal] + controls
        with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as module:
            results = module.call_many([
                ("f0", [raw, OUT[:out_size], b"\x6d" * scratch])
                for raw, _, _, scratch, out_size in vectors
            ], timeout=55)
        self.assertEqual(len(results), len(vectors))
        for i, (result, (raw, rc, data, scratch, out_size)) in enumerate(zip(results, vectors)):
            with self.subTest(vector=i):
                self.assertEqual(result.require_returned().value, rc)
                initial = OUT[:out_size]
                self.assertEqual(result.arguments[:2], [raw, data + initial[len(data):]])
                self.assertEqual(result.arguments[2][WORK:], b"\x6d" * max(0, scratch - WORK))

    def test_direct_native(self):
        self.run_native("direct")

    def test_selfhost_native(self):
        self.run_native("selfhost")
