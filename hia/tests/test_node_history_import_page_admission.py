"""Original bounded History page admission, without packet decoding or Node effects."""
from pathlib import Path
import random
import struct
import tempfile
import unittest

from hia.tests.history_import_page_original import original
from hia.tests.native_support import NativeModule


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/node/history_import_page_admission.hepta"
SCHEMAS = (b"pon-native-history-v1", b"pon-native-pq-history-v6")
MAX_TEXT = 2_096_128
EXPECTED = tuple(bytes((i * 19 + j * 71) % 256 for j in range(32)) for i in range(5))


def wire(pq=0, complete=0, sizes=(50_000,), *, matches_tip=False, changes=()):
    ids = (*EXPECTED[:4], EXPECTED[3] if matches_tip else EXPECTED[4])
    fields = [SCHEMAS[pq], *(value.hex().encode() for value in ids)]
    for index, replacement in changes:
        fields[index] = replacement
    return (b"HIAHIP01" + struct.pack("<3Q", pq, complete, len(sizes))
            + b"".join(ids) + struct.pack("<6Q", *(len(field) for field in fields))
            + b"".join(fields) + struct.pack(f"<{len(sizes)}Q", *sizes))


def semantic_cases():
    cases = []
    for mode in (0, 1):
        mixed = b"0" * 64
        wrong = SCHEMAS[1 - mode]
        cases.extend([
            (wire(mode), 0),
            (wire(mode, 1, (), matches_tip=True), 0),
            (wire(mode, 0, (), matches_tip=True), 3),
            (wire(mode, 1, ()), 3),
            (wire(mode, 0, ()), 3),
            (wire(mode, 0, (MAX_TEXT,)), 0),
            (wire(mode, 0, (MAX_TEXT + 1,)), 4),
            (wire(mode, 0, (65_536, MAX_TEXT - 65_536)), 0),
            (wire(mode, 0, (65_536, MAX_TEXT - 65_535)), 4),
            (wire(mode, 0, (55_555,) * 16), 0),
            (wire(mode, 0, (55_555,) * 17), 2),
            (wire(mode, 0, (55_555,) * 64), 2),
            (wire(mode, changes=((0, wrong),)), 1),
            (wire(mode, changes=((0, "页面".encode()),)), 1),
            (wire(mode, changes=((0, SCHEMAS[mode] + b" "),)), 1),
            (wire(mode, 0, (), changes=((1, mixed), (4, mixed))), 1),
            (wire(mode, 0, (), changes=((4, mixed),)), 2),
            (wire(mode, 0, (MAX_TEXT + 1,), changes=((5, mixed),)), 2),
            (wire(mode, 0, (MAX_TEXT + 1,), changes=((3, mixed), (5, mixed))), 1),
        ])
        for index, identity in enumerate(EXPECTED, 1):
            raw = identity.hex().encode()
            for variant in (raw.upper(), raw[:-1], raw + b"a",
                            (b"f" if raw[0:1] != b"f" else b"0") + raw[1:]):
                cases.append((wire(mode, changes=((index, variant),)), 1 if index <= 3 else 2))
    rng = random.Random(7301)
    for attempt in range(32):
        sizes = tuple(rng.randrange(49_508, 150_000) for _ in range(attempt % 17 + 1))
        base = wire(attempt % 2, sizes=sizes)
        cases.append((base, 2 if len(sizes) > 16 else 0 if sum(sizes) <= MAX_TEXT else 4))
    return cases


def private_cases():
    sample = wire()
    cases = [b"", sample[:239], sample[:-1], sample + b"t", b"X" + sample[1:],
             sample + bytes(4096)]
    for offset, changed in [(8, 2), (16, 2), (24, 65), (192, 4096),
                            (232, 2**64 - 1)]:
        cases.append(sample[:offset] + struct.pack("<Q", changed) + sample[offset + 8:])
    return cases


class HistoryImportPageAdmission(unittest.TestCase):
    def test_exact_source_and_both_stock_machines(self):
        cases = semantic_cases()
        frames, expected = zip(*cases, strict=True)
        with tempfile.TemporaryDirectory(prefix="trnm-history-import-original-") as directory:
            compared = original(Path(directory), list(frames))
        self.assertEqual(list(compared), list(expected))
        self.check_stock(cases + [(frame, 100) for frame in private_cases()])

    def check_stock(self, cases):
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as native:
                for offset in range(0, len(cases), 20):
                    batch = cases[offset:offset + 20]
                    calls = [("f0", [frame, bytes([0xa5 + i % 2]) * (i % 17),
                                     bytes([0xd0 + i % 2]) * (i % 31)])
                             for i, (frame, _) in enumerate(batch)]
                    observed = native.call_many(calls, timeout=30)
                    for (_, supplied), result, (_, status) in zip(calls, observed, batch, strict=True):
                        with self.subTest(backend=backend, bytes=len(supplied[0]), status=status):
                            result.require_returned()
                            self.assertEqual(result.value, status)
                            self.assertEqual(list(result.arguments), supplied)
