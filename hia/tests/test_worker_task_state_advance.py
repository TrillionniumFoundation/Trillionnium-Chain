"""Private Worker state ABI: eight LE input bytes, eight LE result bytes then JSON.

The native owner has no filesystem authority. It refuses malformed, exhausted
and short buffers with distinct statuses, before changing any output bytes.
"""
from pathlib import Path
import random
import unittest

from hia.tests.native_support import NativeModule

SOURCE = Path(__file__).resolve().parents[1] / "src/worker_agent/task_state_advance.hepta"
MALFORMED, SHORT, EXHAUSTED = 0xffffffff, 0xfffffffe, 0xfffffffd
MAXIMUM = (1 << 64) - 1


def encoded(task):
    return task.to_bytes(8, "little") + f'{{\n  "last_task_id": {task}\n}}\n'.encode()


class TaskStateAdvance(unittest.TestCase):
    def test_native_increment_format_and_atomic_refusals(self):
        old_ids = {0, 999, 1000, 1001, (1 << 63) - 1, 1 << 63, MAXIMUM - 1}
        old_ids.update(10**n + offset for n in range(1, 20) for offset in (-2, -1, 0))
        rng = random.Random(948727)
        old_ids.update(rng.getrandbits(64) for _ in range(128))
        cases = []
        for old in sorted(old_ids):
            frame, expected = old.to_bytes(8, "little"), encoded(old + 1)
            cases += [(frame, cap, expected, len(expected))
                      for cap in (len(expected), len(expected) + 11)]
            cases.append((frame, len(expected) - 1, b"", SHORT))
        cases += [(bytes(size), cap, b"", MALFORMED)
                  for size in (*range(8), 9, 16, 128) for cap in (0, 51)]
        cases += [(MAXIMUM.to_bytes(8, "little"), cap, b"", EXHAUSTED)
                  for cap in (0, 31, 32, 50, 51, 64)]
        scratch = bytes(range(17))
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as native:
                self.assertEqual(native.exports, frozenset({"f0"}))
                for start in range(0, len(cases), 64):
                    batch = cases[start:start + 64]
                    calls = [("f0", [frame, b"\xa5" * cap, scratch])
                             for frame, cap, _, _ in batch]
                    for got, (frame, cap, expected, status) in zip(native.call_many(calls), batch, strict=True):
                        with self.subTest(backend=backend, frame=frame.hex(), capacity=cap):
                            self.assertEqual(got.require_returned().value, status)
                            self.assertEqual(got.arguments,
                                             [frame, expected + b"\xa5" * (cap - len(expected)), scratch])


if __name__ == "__main__":
    unittest.main()
