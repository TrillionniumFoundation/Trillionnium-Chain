"""Stock native interruption handling over inert provider response transcripts."""
import struct
import unittest
from pathlib import Path

from hia.tests.native_support import NativeModule

SOURCE = Path(__file__).resolve().parents[1] / "src/node"


def words(*values):
    return struct.pack("<" + "Q" * len(values), *values)


class HistoryCteInterrupt(unittest.TestCase):
    def test_only_native_cleanup_after_sqlite_interrupt(self):
        db, stmt = 601, 703  # Inert provider tokens; no foreign objects are opened.
        setup = [(1, 2, None, words(0, db, 0))]
        for stage in range(4):
            setup += [(2, 5, db, (0, stmt)), (4, 7, stmt, words(101, 0, 0)),
                      (6, 9, stmt, words(0, 0, 0))]
        setup += [(2, 5, db, (0, stmt)), (8, 13, stmt, words(0, 11, 0))]
        setup += [(3, 6, stmt, words(0, 0, 0))] * 4
        one_row = [(4, 7, stmt, words(100, 0, 0))]
        one_row += [(5, 8, stmt, words(0, 1, 8, i)) for i in range(11)]
        for suffix, size in (("", 8192), ("_64", 65536)):
            for backend in ("direct", "selfhost"):
                with NativeModule(SOURCE / f"history_cte_acquire{suffix}.hepta",
                                  backend=backend, byte_exports=("f0",)) as native:
                    for label, prefix, interrupted, finalize, closed, ending in (
                        ("before-row", [], words(9, 0, 0), words(9, 0, 0), words(0, 0, 0), 10),
                        ("after-row", one_row, words(9, 0, 0), words(0, 0, 0), words(0, 0, 0), 10),
                        ("close-error", [], words(9, 0, 0), words(9, 0, 0), words(5, 0, 0), 10),
                        ("invalid-finalize-reply", [], words(9, 0, 0), words(9, 0), None, 9),
                        ("truncated-step-reply", [], words(9, 0), None, None, 4),
                    ):
                        with self.subTest(profile=suffix, backend=backend, case=label):
                            transcript = setup + prefix + [(4, 7, stmt, interrupted)]
                            if finalize is not None:
                                transcript += [(9, 9, stmt, finalize)]
                            if closed is not None:
                                transcript += [(10, 3, db, closed)]
                            self.replay(native, size, transcript, ending, 100, 0)
                    happy = setup + [(4, 7, stmt, words(101, 0, 0)),
                                     (6, 9, stmt, words(0, 0, 0)),
                                     (2, 5, db, (0, stmt)),
                                     (4, 7, stmt, words(101, 0, 0)),
                                     (6, 9, stmt, words(0, 0, 0)),
                                     (7, 3, db, words(0, 0, 0))]
                    self.replay(native, size, happy, 7, 0, 8)

    def replay(self, native, size, transcript, terminal_phase, code, publication):
        raw, state = words(0), bytes(size)
        for phase, op, token, reply in transcript:
            call = native.call("f0", [raw, state, b""]).require_returned()
            state = call.arguments[1]
            actual_phase, operation, requested, published = struct.unpack_from("<4Q", state)
            self.assertEqual((call.value, actual_phase, operation, published), (198, phase, op, 0))
            if token is not None:
                self.assertEqual(state[256:264], words(token))
            if op in (3, 7, 9, 13):
                self.assertEqual(requested, 8)
            if isinstance(reply, tuple):
                reply = words(*reply, requested - 16)
            raw = reply
        final = native.call("f0", [raw, state, b""]).require_returned()
        self.assertEqual(final.value, code)
        self.assertEqual(struct.unpack_from("<Q", final.arguments[1])[0], terminal_phase)
        self.assertEqual(struct.unpack_from("<Q", final.arguments[1], 24)[0], publication)
