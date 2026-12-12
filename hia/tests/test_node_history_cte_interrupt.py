"""Stock native failure cleanup over inert provider response transcripts."""
import struct
import unittest
from pathlib import Path

from hia.tests.native_support import NativeModule

SOURCE = Path(__file__).resolve().parents[1] / "src/node"


def words(*values):
    return struct.pack("<" + "Q" * len(values), *values)


class HistoryCteInterrupt(unittest.TestCase):
    def test_only_native_cleanup_after_sqlite_step_failure(self):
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
                    # All cases start from an immutable snapshot of the real native prefix.
                    # Only the injected reply differs, so replaying setup per case adds no coverage.
                    opened = self.drive(native, (words(0), bytes(size)), setup)
                    after_row = self.drive(native, opened, one_row)
                    for status in (9, 5, 6):  # SQLITE_INTERRUPT, BUSY, LOCKED
                        other_status = 5 if status != 5 else 6
                        for (label, prefix, step, finalize, closed, ending) in (
                            ("before-row", opened, words(status, 0, 0), words(status, 0, 0), words(0, 0, 0), 10),
                            ("after-row", after_row, words(status, 0, 0), words(0, 0, 0), words(0, 0, 0), 10),
                            ("close-error", opened, words(status, 0, 0), words(status, 0, 0), words(5, 0, 0), 10),
                            ("invalid-finalize-reply", opened, words(status, 0, 0), words(status, 0), None, 9),
                            ("different-finalize-status", opened, words(status, 0, 0), words(other_status, 0, 0), None, 9),
                            ("truncated-step-reply", opened, words(status, 0), None, None, 4),
                            ("non-scalar-step-reply", opened, words(status, 1, 0), None, None, 4),
                            ("non-scalar-finalize-reply", opened, words(status, 0, 0), words(0, 0, 1), None, 9),
                        ):
                            with self.subTest(profile=suffix, backend=backend, status=status, case=label):
                                transcript = [(4, 7, stmt, step)]
                                if finalize is not None:
                                    transcript += [(9, 9, stmt, finalize)]
                                if closed is not None:
                                    transcript += [(10, 3, db, closed)]
                                self.replay(native, prefix, transcript, ending, 100, 0)
                    happy = [(4, 7, stmt, words(101, 0, 0)),
                                     (6, 9, stmt, words(0, 0, 0)),
                                     (2, 5, db, (0, stmt)),
                                     (4, 7, stmt, words(101, 0, 0)),
                                     (6, 9, stmt, words(0, 0, 0)),
                                     (7, 3, db, words(0, 0, 0))]
                    self.replay(native, opened, happy, 7, 0, 8)

    def drive(self, native, start, transcript):
        raw, state = start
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
        return raw, state

    def replay(self, native, start, transcript, terminal_phase, code, publication):
        raw, state = self.drive(native, start, transcript)
        final = native.call("f0", [raw, state, b""]).require_returned()
        self.assertEqual(final.value, code)
        self.assertEqual(struct.unpack_from("<Q", final.arguments[1])[0], terminal_phase)
        self.assertEqual(struct.unpack_from("<Q", final.arguments[1], 24)[0], publication)
