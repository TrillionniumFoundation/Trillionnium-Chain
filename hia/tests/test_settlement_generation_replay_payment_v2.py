"""Original historical observation reduction; no payment or external authority."""
import hashlib
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_replay_local_v2 import ROOT, reference
from hia.tests.test_settlement_generation_replay_prepare_v2 import flip, n64, replace
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/src/service_settlement/generation_replay_payment_v2.hepta"
REFERENCE = Path(__file__).with_name("rust_generation_replay_payment_v2_reference.rs")
CFG, TASK, PROVIDER, OP = bytes([4])*96, bytes([9])*32, bytes([8])*32, bytes([7])*32
STATEMENT = replace(replace(bytes(569), 1, TASK), 65, PROVIDER)
DOMAIN = b"native-w1-generation-statement-v2"
ID = hashlib.sha256(n64(len(DOMAIN))+DOMAIN+n64(569)+STATEMENT).digest()
ANCHOR = CFG + bytes([5])*64 + n64(1) + n64(2)


def event(*, anchor=ANCHOR, record=ID, where=2, task=TASK, subject=ID, beneficiary=PROVIDER,
          operation=OP, debit=42, credit=42):
    return (bytes([7]) + record + anchor + bytes([where]) + task + subject + beneficiary
            + operation + n64(debit) + n64(credit))


def frame(raw=None, *, cfg=CFG, prior=None, flags=73, settlement=OP, whole=42):
    return ((event() if raw is None else raw) + cfg + bytes([prior is not None])
            + (bytes(176) if prior is None else prior) + bytes([flags])
            + ID + TASK + PROVIDER + settlement + n64(whole))


def corpus():
    for mask in range(256):
        yield frame(flags=mask)
    for wrong in (event(where=0), event(where=1), event(where=3), event(record=bytes(32)),
                  event(task=bytes(32)), event(subject=bytes(32)), event(beneficiary=bytes(32)),
                  event(operation=bytes(32)), event(debit=41), event(credit=41)):
        yield frame(wrong)
    for qty in (0, 1, 2**32-1, 2**32, 2**63, 2**64-1):
        yield frame(event(debit=qty, credit=qty), whole=qty)
    for prior in (ANCHOR, flip(ANCHOR, 130), replace(ANCHOR, 168, n64(0)),
                  replace(ANCHOR, 168, n64(3))):
        yield frame(prior=prior)
    for index in (0, 32, 64):
        yield frame(event(record=bytes(32)), cfg=flip(CFG, index))
    yield frame(event(record=bytes(32), credit=0), prior=flip(ANCHOR, 130))
    yield frame(event(credit=0), flags=1)
    yield frame(event(operation=bytes(32), where=3))
    yield frame(settlement=bytes(32))


class GenerationPaymentReplayTests(unittest.TestCase):
    def test_locked_original_historical_payment_candidate(self):
        cases = list(corpus())
        with tempfile.TemporaryDirectory(prefix="m12-payment-replay-") as directory:
            data = execute([reference(Path(directory), adapter=REFERENCE)], input=b"".join(cases)).stdout
        rows = []
        for _ in cases:
            code = int.from_bytes(data[:4], "little")
            size = 530 if code == 0 else 0
            rows.append((code, data[4:4+size]))
            data = data[4+size:]
        self.assertFalse(data)
        self.assertEqual({s for s, _ in rows}, set(range(6)))
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as module:
                for at in range(0, len(cases), 40):
                    subset = cases[at:at+40]
                    calls = module.call_many([("f0", [raw,b"p"*222,b"w"]) for raw in subset])
                    for raw, call, (code, original) in zip(subset, calls, rows[at:at+40], strict=True):
                        got = call.require_returned()
                        self.assertEqual(got.value, code)
                        body = b""
                        if code == 0:
                            body = original[:209] + struct.pack("<II", 33, 321)
                            self.assertEqual(original[209:], raw[33:354])
                        self.assertEqual(got.arguments, [raw, body+b"p"*(222-len(body)), b"w"])

    def test_local_shape_and_capacity_are_atomic(self):
        raw = frame()
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as module:
                for data, size, code in ((raw[:-1],0,101),(raw+b"t",0,101),(flip(raw,0),0,101),
                                         (replace(raw,209,b"\x04"),0,101),
                                         (replace(raw,450,b"\x02"),0,101),(raw,216,102)):
                    args = [data, bytes(size), b"untouched"]
                    got = module.call("f0", args).require_returned()
                    self.assertEqual((got.value, got.arguments), (code, args))
