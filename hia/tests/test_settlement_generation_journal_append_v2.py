"""Candidate append CAS fields compared with original SQLite-produced rows."""
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_event_root_v2 import expected, original, raw_event
from hia.tests.test_settlement_generation_recovery_checkpoint_v3 import ROOT

SOURCE = ROOT / "hia/src/service_settlement/generation_journal_append_v2.hepta"
WORK = 1328
U64 = (1 << 64) - 1


def head(sequence, root):
    return struct.pack("<Q", sequence) + root


def frame(journal, previous, sequence, capacity, payload):
    return journal + previous + struct.pack("<QI", sequence, capacity) + payload


class GenerationJournalAppendV2Tests(unittest.TestCase):
    def test_real_original_writes_match_both_native_candidates(self):
        with tempfile.TemporaryDirectory(prefix="m12-journal-append-") as tmp:
            committed = original(Path(tmp))
        cases = []
        for jid, events, _, _ in committed:
            previous = bytes(32)
            for sequence, payload, root in events:
                cases.append((frame(jid, previous, sequence - 1, 16, payload),
                              0, head(sequence - 1, previous) + head(sequence, root)))
                previous = root
        self.check(cases)

    def test_arithmetic_and_boundaries(self):
        cases = []
        jid, prior = b"j"*32, b"p"*32
        for old, capacity, payload in ((0, 1, b""), (11, 1, b"a"),
                                       (49151, 4096, b"x"*16384),
                                       (12*((1<<32)-1)-1, (1<<32)-1, b"")):
            root = expected(raw_event(jid, prior, old+1, payload))
            cases.append((frame(jid, prior, old, capacity, payload), 0,
                          head(old, prior) + head(old+1, root)))
        cases += [(frame(jid, prior, U64, 0, b"q"), 1, b""),
                  (frame(jid, prior, U64, 0, b"q"*16385), 101, b""),
                  (frame(jid, prior, 12, 1, b"x"), 2, b""),
                  (frame(jid, prior, 0, 0, b"x"), 2, b""),
                  (bytes(75), 101, b"")]
        self.check(cases)

    def check(self, cases):
        cases = [(raw, 87, WORK+4, rc, body) for raw, rc, body in cases]
        first = cases[0][0]
        cases += [(first, 79, WORK, 102, b""), (first, 80, WORK-1, 102, b"")]
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(
                    SOURCE, byte_exports=("f0",), backend=backend) as kernel:
                requests = [("f0", [raw, b"o"*out, b"w"*scratch])
                            for raw, out, scratch, _, _ in cases]
                for result, (_, args), (_, _, _, rc, body) in zip(
                        kernel.call_many(requests), requests, cases, strict=True):
                    got = result.require_returned()
                    self.assertEqual(got.value, rc)
                    self.assertEqual(got.arguments[:2], [args[0], body + args[1][len(body):]])
                    self.assertEqual(got.arguments[2][WORK:], args[2][WORK:])
                    if rc:
                        self.assertEqual(got.arguments[2], args[2])
