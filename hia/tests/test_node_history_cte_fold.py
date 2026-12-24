"""Single private native call versus separate, independently framed history."""
import re
import unittest
from hashlib import sha256

from hia.tests.native_support import NativeModule
from hia.tests.test_node_history_cte_frame import CANARY, HISTORY, NODE, QUERY, identity, witness, words


class HistoryCteFold(unittest.TestCase):
    def test_scoped_native_fold_matches_separate_exact_extent(self):
        [query] = re.findall(rb'"(WITH RECURSIVE ancestry.*?ORDER BY a.ordinal)"',
                             HISTORY.read_bytes(), re.DOTALL)
        self.assertEqual(sha256(query).hexdigest(), QUERY)
        cases = [
            (66, 0, (100, 101), None, False, 0),
            (66, 63, (67,), None, False, 0),
            (66, 63, tuple(range(100, 116)), None, False, 0),
            (66, 66, (), None, False, 40),
            (66, 0, (), 65, False, 41),
            (66, 63, (), None, True, 14),
        ]
        payloads = [(witness(query.decode(), *case[:-1]), case[-1]) for case in cases]
        for backend in ("direct", "selfhost"):
            with NativeModule(NODE / "history_cte_fold.hepta", backend=backend, byte_exports=("f0",)) as fused, \
                 NativeModule(NODE / "history_page_fold.hepta", backend=backend, byte_exports=("f0",)) as original:
                for case_id, ((raw, frame, _), status) in enumerate(payloads):
                    with self.subTest(backend=backend, case=case_id):
                        output = CANARY * 603
                        reference = original.call("f0", [frame[8:], output, bytes(512)]).require_returned()
                        self.assertEqual(reference.value, status)
                        for spare in (0, 23):
                            actual = fused.call("f0", [raw, output, CANARY * (len(frame) + spare)]).require_returned()
                            self.assertEqual((actual.abi_status, actual.value), (0, status))
                            self.assertEqual(actual.arguments, [raw, reference.arguments[1], frame + CANARY * spare])
                        if status:
                            self.assertEqual(reference.arguments[1], output)
                (raw, frame, _), _ = payloads[0]
                for item, capacity, work_size, status, framed in (
                    (raw[:-1], 603, len(frame), 100, False),
                    (raw + b"x", 603, len(frame), 100, False),
                    (raw, 603, len(frame) - 1, 102, False),
                    (raw, 583, len(frame), 102, True),
                ):
                    out = CANARY * capacity
                    work = CANARY * work_size
                    rejected = fused.call("f0", [item, out, work]).require_returned()
                    self.assertEqual((rejected.abi_status, rejected.value), (0, status))
                    self.assertEqual(rejected.arguments, [item, out, frame if framed else work])

    def test_unchanged_zero_origin_two_batch_call(self):
        [query] = re.findall(rb'"(WITH RECURSIVE ancestry.*?ORDER BY a.ordinal)"',
                             HISTORY.read_bytes(), re.DOTALL)
        self.assertEqual(sha256(query).hexdigest(), QUERY)
        # 66 through 3 fill the first batch; the second consumes only ID 2.
        _, first, first_count = witness(query.decode(), 66, 1, ())
        _, second, second_count = witness(query.decode(), 2, 1, ())
        self.assertEqual((first_count, second_count), (64, 1))
        first_rows, second_rows = first[136:], second[136:]
        first_end = 144 + len(first_rows)
        second_end = first_end + len(second_rows)
        catalogue = b"".join(identity(i) + words(49_508) for i in range(17, 1, -1))
        request = (b"HPT00001" + words(1, 16, 0) + identity(66) + identity(1) + identity(0)
                   + words(first_end, second_end) + first_rows + second_rows + catalogue)
        expected = words(65, 16, 16 * 49_508) + b"".join(identity(i) for i in range(2, 18))
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(
                NODE / "history_page_two_batch.hepta", backend=backend, byte_exports=("f0",)
            ) as native:
                got = native.call("f0", [request, CANARY * 550, CANARY * 519]).require_returned()
                self.assertEqual((got.abi_status, got.value), (0, 0))
                self.assertEqual(got.arguments[:2], [request, expected + CANARY * (550 - len(expected))])
                self.assertEqual(got.arguments[2][512:], CANARY * 7)
