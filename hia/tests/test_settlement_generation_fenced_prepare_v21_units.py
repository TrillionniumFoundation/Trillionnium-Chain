"""Actual native GP21 admission and full held-snapshot checkpoint comparison.

Python SHA-512 is an independent test oracle only. Both candidate hashes execute
inside the separately compiled HIA fence, with no host hash callback.
"""
import hashlib
from pathlib import Path
import unittest

from hia.tests.native_support import NativeModule

HERE = Path(__file__).resolve().parents[1] / "platform/generation_sqlite_fenced_prepare_v21"


def checkpoint(config, journal, events, root):
    context = hashlib.sha512(b"TRNM/M12/full-generation-recovery/context/v3\0"
                             + (100).to_bytes(8, "big") + config + journal).digest()
    sequence = (events + 1).to_bytes(8, "big")
    return sequence + hashlib.sha512(b"TRNM/M12/full-generation-recovery/checkpoint/v3\0"
                                     + context + sequence + root).digest()


def snapshot(events=3):
    raw = bytearray(1048576)
    for at, value in ((0, 24), (24, 172), (32, 7), (4228, events)):
        raw[at:at + 8] = value.to_bytes(8, "little")
    raw[4096:4128] = bytes(range(1, 33))
    raw[4128:4228] = bytes(range(100))
    raw[4236:4268] = bytes(range(32, 64))
    point = checkpoint(raw[4128:4228], raw[4096:4128], events, raw[4236:4268])
    return raw, bytearray(point + raw[4096:4228])


def request(path=b"x"):
    raw, expected = snapshot()
    packet = bytearray(b"GP21" + (1).to_bytes(4, "little") + raw[4096:4228]
                       + bytes(4 + 608) + len(path).to_bytes(4, "little") + path)
    packet += expected[:72]
    return packet


class GenerationFencedPrepareV21Units(unittest.TestCase):
    def test_actual_native_frame_admission_and_private_copy(self):
        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), NativeModule(
                HERE / "frame.hepta", byte_exports=("f0",), backend=backend,
            ) as module:
                for path in (b"x", b"p" * 512):
                    wire = request(path)
                    out = bytearray(b"\xa5" * 1504)
                    answer = module.call("f0", [wire, out, b""]).require_returned()
                    self.assertEqual(answer.value, 0)
                    actual = answer.arguments[1]
                    self.assertEqual(actual[:72], wire[-72:])
                    self.assertEqual(actual[72:204], wire[8:140])
                    self.assertEqual(actual[204:204 + len(wire) - 72], b"GP12" + wire[4:-72])
                    self.assertEqual(actual[1472:], b"\xa5" * 32)
                wire = request()
                cases = [wire[:-1], wire + b"x", request(b""), request(b"p" * 513), request(b"\0")]
                for at in (0, 4, 140, 752):
                    wrong = wire.copy()
                    wrong[at] ^= 1
                    cases.append(wrong)
                for point in (bytes(8) + wire[-64:], (1 << 63).to_bytes(8, "big") + wire[-64:],
                              wire[-72:-64] + bytes(64)):
                    cases.append(wire[:-72] + point)
                for wrong in cases:
                    initial = bytes([0xA5]) * 1472
                    result = module.call("f0", [wrong, initial, b""]).require_returned()
                    self.assertEqual(result.value, 100)
                    self.assertEqual(result.arguments[1], initial)
                short = module.call("f0", [wire, b"\xa5" * 1471, b""]).require_returned()
                self.assertEqual(short.value, 102)
                self.assertEqual(short.arguments[1], b"\xa5" * 1471)

    def test_actual_native_fence_checks_all_checkpoint_bytes_and_context(self):
        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), NativeModule(
                HERE / "fence.hepta", byte_exports=("f0",), backend=backend,
            ) as module:
                raw, expected = snapshot()

                def invoke(data, wanted, code, work=bytes(1048576)):
                    answer = module.call("f0", [data, wanted, work]).require_returned()
                    self.assertEqual(answer.value, code)
                    self.assertEqual(answer.arguments[1], wanted)

                invoke(raw, expected, 0)
                for at in range(72):
                    changed = expected.copy()
                    changed[at] ^= 1
                    invoke(raw, changed, 121)
                for at in (4096, 4127, 4128, 4227, 4228, 4236, 4267):
                    changed = raw.copy()
                    changed[at] ^= 1
                    invoke(changed, expected, 121)
                for at in (4096, 4128, 4227):
                    changed = raw.copy()
                    changed[at] ^= 1
                    same_context = expected.copy()
                    same_context[72:204] = changed[4096:4228]
                    invoke(changed, same_context, 121)
                    same_context[:72] = checkpoint(changed[4128:4228], changed[4096:4128],
                                                   3, changed[4236:4268])
                    invoke(changed, same_context, 0)
                for count in (0, 1, (1 << 63) - 2):
                    data, wanted = snapshot(count)
                    invoke(data, wanted, 0)
                for count in ((1 << 63) - 1, 1 << 63):
                    data, wanted = snapshot(count)
                    invoke(data, wanted, 121)
                for at, value in ((0, 23), (8, 1), (16, 1), (24, 171),
                                  (24, 1044481), (32, 0), (40, 1), (224, 1), (248, 1)):
                    changed = raw.copy()
                    changed[at:at + 8] = value.to_bytes(8, "little")
                    invoke(changed, expected, 100)
                invoke(raw[:-1], expected, 100)
                invoke(raw, expected[:-1], 102)
                invoke(raw, expected, 102, bytes(1048575))


if __name__ == "__main__":
    unittest.main()
