"""Test native M12 row admission against retained SQLite observations."""
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_event_root_v2 import expected, original, raw_event
from hia.tests.test_settlement_generation_recovery_checkpoint_v3 import ROOT

SOURCE = ROOT / "hia/src/service_settlement/generation_journal_row_v2.hepta"
CODEC = SOURCE.with_name("generation_event_codec_v2.hepta")
WORK = 1328


def frame(journal, prior, seq, prior_seq, count, root, payload):
    return (raw_event(journal, prior, seq, b"") + struct.pack("<QQ", prior_seq, count)
            + root + payload)


class GenerationJournalRowTests(unittest.TestCase):
    def test_original_cold_reopen_rows_and_candidate_admission(self):
        with tempfile.TemporaryDirectory(prefix="m12-journal-row-") as path:
            observed = original(Path(path))
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(
                    SOURCE, byte_exports=("f0",), backend=backend) as native, NativeModule(
                    CODEC, byte_exports=("f0",), backend=backend) as codec:
                for journal, events, _, _ in observed:
                    prev = bytes(32)
                    for seq, payload, root in events:
                        def packet(row_seq=seq, prior_seq=seq-1, count=len(events),
                                   stored=root, body=payload):
                            return frame(journal, prev, row_seq, prior_seq, count, stored, body)
                        good = packet()
                        broken = bytes([root[0] ^ 1]) + root[1:]
                        vectors = [(good, 0, struct.pack("<Q", seq) + root),
                                   (packet(count=seq-1, stored=broken), 1, b""),
                                   (packet(row_seq=seq+1), 1, b""),
                                   (packet(stored=broken), 2, b""),
                                   (packet(body=payload+b"x"), 2, b"")]
                        out, work = b"o"*43, b"w"*(WORK+5)
                        calls = native.call_many([("f0", [raw, out, work]) for raw, _, _ in vectors])
                        for result, (raw, code, body) in zip(calls, vectors, strict=True):
                            got = result.require_returned()
                            self.assertEqual(got.value, code)
                            self.assertEqual(got.arguments[:2], [raw, body + out[len(body):]])
                            self.assertEqual(got.arguments[2][WORK:], b"w"*5)
                            if code == 1:
                                self.assertEqual(got.arguments[2], work)
                        admitted = calls[0].arguments
                        prev = admitted[1][8:40]
                        event = codec.call("f0", [admitted[0][120:], bytes(49), bytes(1264)])
                        self.assertEqual(event.require_returned().value, 0)

    def test_frame_bounds_and_unsigned_sequence(self):
        journal, previous = b"j"*32, b"p"*32
        top = (1 << 64) - 1
        vectors = []
        for body in (b"", b"v"*16384):
            root = expected(raw_event(journal, previous, top, body))
            wire = frame(journal, previous, top, top-1, top, root, body)
            vectors += [(wire, 40, WORK, 0, struct.pack("<Q", top) + root),
                        (wire, 39, WORK, 102, b""), (wire, 40, WORK-1, 102, b"")]
        vectors += [(vectors[-3][0] + b"x", 40, WORK, 101, b""),
                    (bytes(119), 40, WORK, 101, b""),
                    (frame(journal, previous, 0, top, top, bytes(32), b""),
                     40, WORK, 1, b"")]
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as native:
                sends = [("f0", [raw, b"o"*nout, b"w"*nwork])
                         for raw, nout, nwork, _, _ in vectors]
                for result, (_, args), (_, _, _, code, body) in zip(
                        native.call_many(sends), sends, vectors, strict=True):
                    got = result.require_returned()
                    self.assertEqual(got.value, code)
                    self.assertEqual(got.arguments[:2], [args[0], body + args[1][len(body):]])
                    if code:
                        self.assertEqual(got.arguments[2], args[2])
