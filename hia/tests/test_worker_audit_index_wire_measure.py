"""The native WIX1 measurement pass validates the whole original wire.

Only the newly exported f0 is tested here. Its wx helpers are imported
verbatim from the original serializer; neither mutable span is used.
"""
from contextlib import ExitStack
import json
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_worker_audit_index_wire import MAPS, request
from hia.tests.test_worker_audit_jsonl_row import ROOT
from hia.tests.test_worker_audit_select import BACKENDS, INVALID, INSUFFICIENT

MEASURE = ROOT / "hia/src/worker_agent/audit_index_wire_measure.hepta"
WIRE = ROOT / "hia/src/worker_agent/audit_index_wire.hepta"


class WorkerAuditIndexMeasureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stack = ExitStack()
        cls.addClassCleanup(cls.stack.close)
        cls.native = {
            backend: (
                cls.stack.enter_context(NativeModule(MEASURE, backend=backend, byte_exports=("f0",))),
                cls.stack.enter_context(NativeModule(WIRE, backend=backend, byte_exports=("f0",))),
            ) for backend in BACKENDS
        }

    def test_measure_exact_empty_and_escaped_utf8_without_mutating_any_span(self):
        cases = [(0, [[] for _ in MAPS]),
                 (3, [[("10", [0, 2]), ("2", [1])], [], [],
                      [('A"\\\x00\n\t', [0]), ("é中🙂", [1, 2])], [], [], [], []])]
        for records, maps in cases:
            data = request(records, maps)
            parsed = {"version": 1, "total_records": records,
                      **{name: dict(values) for name, values in zip(MAPS, maps)}}
            expected = json.dumps(parsed, ensure_ascii=False, indent=2).encode("utf-8")
            for backend, (measure, wire) in self.native.items():
                with self.subTest(backend=backend, records=records):
                    for output, scratch in ((b"", b""), (b"do not write", b"or use scratch")):
                        result = measure.call("f0", [data, output, scratch]).require_returned()
                        self.assertEqual((result.value, result.arguments),
                                         (len(expected), [data, output, scratch]))
                    emitted = wire.call("f0", [data, b"\xa7" * (len(expected) + 11), b"stable"]).require_returned()
                    self.assertEqual((emitted.value, emitted.arguments[1], emitted.arguments[2]),
                                     (len(expected), expected + b"\xa7" * 11, b"stable"))
                    short = wire.call("f0", [data, b"\xa7" * (len(expected) - 1), b"stable"]).require_returned()
                    self.assertEqual((short.value, short.arguments[1]),
                                     (INSUFFICIENT, b"\xa7" * (len(expected) - 1)))
                    if not records:
                        self.assertEqual(len(expected), 236)

    def test_measure_rejects_all_late_wire_errors_before_touching_mutable_spans(self):
        prefix = [[("10", [0]), ("2", [2])], *([[]] * 6)]
        malformed = [
            request(3, prefix + [tail]) for tail in (
                [("2", [0]), ("10", [1])], [("same", [0]), ("same", [2])],
                [(b"", [0])], [(b"\xc3", [1])], [("none", [])],
                [("rank", [3])], [("rank", [2, 1])], [("rank", [1, 1])],
                [("a", [0, 1]), ("b", [1, 2])],
            )
        ]
        valid = request(3, prefix + [[("last", [0, 2])]])
        malformed += [b"", valid[:-1], valid + b"x", b"WIX2" + valid[4:],
                      request(100001, [[]] * 8), request(0, prefix + [[]])]
        for backend, (measure, _) in self.native.items():
            with self.subTest(backend=backend):
                for index, data in enumerate(malformed):
                    with self.subTest(mutation=index):
                        answer = measure.call("f0", [data, b"unchanged output", b"unchanged scratch"]).require_returned()
                        self.assertEqual((answer.value, answer.arguments),
                                         (INVALID, [data, b"unchanged output", b"unchanged scratch"]))
