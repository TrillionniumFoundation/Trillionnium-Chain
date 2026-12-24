"""Actual native terminal reconciliation; unit inputs do not assert real auth."""
import struct
import unittest
from pathlib import Path
from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / 'hia/platform/generation_witness_owned_transport_v25'
V23 = ROOT / 'hia/platform/generation_witness_physical_result_v23/decision.hepta'
POINT = (7).to_bytes(8, 'big') + bytes(range(1, 65))
SCRATCH = bytes(range(41))


def terminal(*, operation=1, prior=0, fence=0, entered=0, present=0,
             original=119, unavailable=0, decision=bytes(80), native_return=0):
    return struct.pack('<8s7Q', b'WFT25V1\0', operation, prior, fence, entered,
                       present, original, unavailable) + decision + POINT + struct.pack('<Q', native_return)


def decision(*, operation=1, code=2301):
    kind = {107:255, 119:1, 2301:2, 2302:3, 2303:4}[code]
    phase = 1 if code in (107, 119, 2302, 2303) else 2
    sent = 3554 if phase == 2 else 12
    return struct.pack('<10Q', code, 1, operation - 1, 0, kind,
                       110 if code == 2303 else 0, phase, sent, 0, 0)


def complete():
    return struct.pack('<10Q', 198, 0, 0, 5, 0, 0, 3, 3554, 3481, 3481)


class GenerationWitnessOwnedTransportV25Units(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modules = []
        try:
            for backend in ('selfhost', 'direct'):
                cls.modules.append((backend, NativeModule(HERE / 'terminal.hepta', byte_exports=('f0',), backend=backend),
                                    NativeModule(V23, byte_exports=('f0',), backend=backend)))
        except BaseException:
            cls.tearDownClass()
            raise

    @classmethod
    def tearDownClass(cls):
        for _, native, physical in cls.modules:
            native.close()
            physical.close()

    def check(self, module, rows):
        actual = module.call_many([('f0', [raw, bytes([0xa5]) * cap, SCRATCH])
                                   for name, raw, code, unavailable, fence, fatal, cap in rows])
        for row, answer in zip(rows, actual):
            name, raw, code, unavailable, fence, fatal, cap = row
            with self.subTest(case=name):
                answer.require_returned()
                self.assertEqual(answer.value, code)
                self.assertEqual(answer.arguments[0], raw)
                self.assertEqual(answer.arguments[2], SCRATCH)
                output = answer.arguments[1]
                if code in (100, 102) and unavailable is None:
                    self.assertEqual(output, bytes([0xa5]) * cap)
                    continue
                self.assertEqual(struct.unpack('<4Q', output[:32]),
                                 (code, unavailable, fence, int.from_bytes(raw[48:56], 'little')))
                expected_decision = raw[64:144] if int.from_bytes(raw[40:48], 'little') else bytes(32) + (255).to_bytes(8, 'little') + bytes(40)
                self.assertEqual(output[32:112], expected_decision)
                self.assertEqual(output[112:184], POINT if code == 0 else bytes(72))
                self.assertEqual(int.from_bytes(output[184:192], 'little'), fatal)
                self.assertEqual(output[192:], bytes([0xa5]) * (cap - 192))

    @staticmethod
    def row(name, raw, code, unavailable=0, fence=0, fatal=0, cap=211):
        return name, raw, code, unavailable, fence, fatal, cap

    def test_actual_v23_terminal_results_require_original_failed_closed_branch(self):
        for backend, native, physical in self.modules:
            with self.subTest(backend=backend):
                cases, labels = [], []
                for operation in (1, 2):
                    for code in (107, 119, 2301, 2302, 2303):
                        record = struct.unpack('<10Q', decision(operation=operation, code=code))
                        _, _, _, _, kind, errno, phase, sent, received, _ = record
                        raw = struct.pack('<8s11Q', b'WPR23V1\0', operation, 0, 1, 100, 101,
                                          kind, phase, errno, sent, received, 0)
                        cases.append(('f0', [raw, bytes([0xa5]) * 80, SCRATCH]))
                        labels.append((operation, code))
                answers = physical.call_many(cases)
                rows = []
                for (operation, code), answer in zip(labels, answers):
                    answer.require_returned()
                    self.assertEqual(answer.value, code)
                    raw = terminal(operation=operation, entered=1, present=1,
                                   original=114, unavailable=1, decision=answer.arguments[1], native_return=code)
                    rows.append(self.row(f'{operation}-{code}', raw, code, 1, operation - 1))
                self.check(native, rows)

    def test_complete_is_only_pending_authentication_and_keeps_original_errors(self):
        rows = []
        for operation in (1, 2):
            for code in (0, 107, 111, 115, 116, 117, 118, 119, 121):
                raw = terminal(operation=operation, entered=1, present=1, original=code,
                               unavailable=int(code != 0), decision=complete(), native_return=198)
                rows.append(self.row(f'complete-{operation}-{code}', raw, code,
                                     int(code != 0), int(operation == 2 and code != 0)))
        for backend, native, _ in self.modules:
            with self.subTest(backend=backend):
                self.check(native, rows)

    def test_original_preparation_and_validation_order_and_prior_cas_fence(self):
        rows = []
        for code in (100, 111, 112, 113, 117, 118, 119, 120):
            rows.append(self.row(f'local-{code}', terminal(operation=2, original=code), code))
        for code in (100, 109, 117, 118, 120):
            rows.append(self.row(f'prior-failure-local-{code}', terminal(operation=2,
                prior=1, fence=1, original=code, unavailable=1), code, 1, 1))
        for backend, native, _ in self.modules:
            with self.subTest(backend=backend):
                self.check(native, rows)

    def test_mismatched_native_and_typed_contract_never_publishes_checkpoint(self):
        rows = []
        for inner in (0, 111, 113, 115, 119, 121):
            rows.append(self.row(f'terminal-underlying-{inner}', terminal(operation=2,
                entered=1, present=1, original=inner, unavailable=int(inner != 0),
                decision=decision(operation=2), native_return=2301), 107, 1, 1, 1))
        for offset in (64, 72, 80, 88, 96, 104, 112, 120, 128, 136, 216):
            raw = bytearray(terminal(operation=2, entered=1, present=1, original=0,
                                    decision=complete(), native_return=198))
            raw[offset] ^= 1
            rows.append(self.row(f'complete-header-{offset}', bytes(raw), 107, 1, 1, 1))
        rows.append(self.row('no-transport-success', terminal(operation=2, original=0), 107, 1, 0, 1))
        for backend, native, _ in self.modules:
            with self.subTest(backend=backend):
                self.check(native, rows)

    def test_exact_frame_and_output_bounds(self):
        raw = terminal()
        rows = [self.row('short-input', raw[:-1], 100, None),
                self.row('long-input', raw + b'\0', 100, None),
                self.row('bad-magic', b'BAD' + raw[3:], 100, None),
                self.row('short-output', raw, 102, None, cap=191)]
        for offset in (16, 24, 32, 40, 56):
            invalid = bytearray(raw)
            invalid[offset] = 2
            rows.append(self.row(f'nonboolean-{offset}', bytes(invalid), 100, None))
        for backend, native, _ in self.modules:
            with self.subTest(backend=backend):
                self.check(native, rows)


if __name__ == '__main__':
    unittest.main()
