"""Real native WIG2 grouping across complete ordered audit row sets.

The Python oracle is test-only. The exported HIA f0 receives one complete
WIG2 frame; it owns leaf partitioning, ordinal rebasing and all map merges.
The existing NativeModule limits remain unchanged.
"""
from contextlib import ExitStack
import json
import struct
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_worker_audit_index_group import KEYS, row
from hia.tests.test_worker_audit_index_wire import MAPS, request as wix_request
from hia.tests.test_worker_audit_jsonl_row import ROOT
from hia.tests.test_worker_audit_select import BACKENDS, INVALID, INSUFFICIENT

GROUP = ROOT / "hia/src/worker_agent/audit_index_group_wig2.hepta"
MEASURE = ROOT / "hia/src/worker_agent/audit_index_wire_measure.hepta"
WIRE = ROOT / "hia/src/worker_agent/audit_index_wire.hepta"
OUTPUT_FILL = b"\xa7"
SCRATCH_FILL = b"\x53"
STATUSES = ("rejected", "failed_adapter", "failed_submission", "reveal_submitted")


def scratch_bytes(count):
    if type(count) is not int or not 0 <= count <= 100000:
        raise ValueError("WIG2 row count outside production domain")
    leaves = max(1, (count + 63) // 64)
    return 102400 + 2 * (464 * count + 40 * leaves)


def frame(rows):
    # Format only: no partitioning, grouping, sorting or canonicalization.
    result = bytearray(struct.pack("<4sI", b"WIG2", len(rows)))
    for item in rows:
        labels = [(value.encode("utf-8") if isinstance(value, str)
                   else b"" if value is None else value)
                  for value in (item[key] for key in KEYS)]
        result += struct.pack("<Q6B", item["task_id"], *(len(value) for value in labels))
        result += b"".join(labels)
    return bytes(result)


def oracle(rows):
    # Independent full-domain reference for assertions; never used as HIA input.
    maps = [{} for _ in MAPS]
    for ordinal, item in enumerate(rows):
        values = [str(item["task_id"]), item["status"],
                  "terminal" if item["status"] == "rejected" else "active",
                  *(item[key] for key in KEYS[1:])]
        for groups, value in zip(maps, values):
            if isinstance(value, bytes):
                value = value.decode("utf-8")
            if value:
                groups.setdefault(value, []).append(ordinal)
    pairs = [sorted(groups.items(), key=lambda item: item[0].encode("utf-8"))
             for groups in maps]
    raw = wix_request(len(rows), pairs)
    index = {"version": 1, "total_records": len(rows),
             **{name: dict(values) for name, values in zip(MAPS, pairs)}}
    return raw, json.dumps(index, ensure_ascii=False, indent=2).encode("utf-8"), index


def mixed_rows(count):
    result = []
    for i in range(count):
        result.append(row(
            (2, 10, 0, (1 << 64) - 1, 20, 1, 100)[i % 7],
            STATUSES[i % 4],
            provider=(None, "Acme", "Acme West", 'Acme "X"\\West', "!" * 64)[i % 5],
            model=(None, "X", "X " + "Y" * 126, "X" * 127 + "A", "X" * 127 + "B")[i % 5],
            agent_protocol=(None, "a2a", "mcp")[i % 3],
            compliance_profile=(None, "audit-readonly-v1", "c" * 64)[i % 3],
            provenance_fingerprint=(None, "a" * 64, "b" * 64)[i % 3],
        ))
    return result


def group_call(module, rows, *, data=None, output=None, scratch=None, fill=SCRATCH_FILL):
    data = frame(rows) if data is None else data
    output = 40 + 464 * len(rows) + 17 if output is None else output
    required = scratch_bytes(len(rows))
    scratch = required + 19 if scratch is None else scratch
    initial = fill * scratch
    value = module.call("f0", [data, OUTPUT_FILL * output, initial], timeout=60).require_returned()
    if value.arguments[0] != data or value.arguments[2][required:] != initial[required:]:
        raise AssertionError("Native WIG2 changed input or scratch suffix")
    return value


class WorkerAuditIndexWig2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stack = ExitStack()
        cls.addClassCleanup(cls.stack.close)
        cls.native = {
            backend: {
                name: cls.stack.enter_context(NativeModule(source, backend=backend, byte_exports=("f0",)))
                for name, source in (("group", GROUP), ("measure", MEASURE), ("wire", WIRE))
            }
            for backend in BACKENDS
        }

    def test_complete_balanced_hierarchy_and_unchanged_pretty_serializer(self):
        for count in (0, 1, 63, 64, 65, 127, 128, 129, 513):
            rows = mixed_rows(count)
            want_wire, want_json, index = oracle(rows)
            for backend, modules in self.native.items():
                with self.subTest(count=count, backend=backend):
                    answer = group_call(modules["group"], rows)
                    self.assertEqual(answer.value, len(want_wire))
                    self.assertEqual(answer.arguments[1],
                                     want_wire + OUTPUT_FILL * (len(answer.arguments[1]) - len(want_wire)))
                    measure = modules["measure"].call(
                        "f0", [want_wire, b"output untouched", b"scratch untouched"]).require_returned()
                    self.assertEqual((measure.value, measure.arguments),
                                     (len(want_json), [want_wire, b"output untouched", b"scratch untouched"]))
                    emit = modules["wire"].call(
                        "f0", [want_wire, OUTPUT_FILL * (len(want_json) + 23), b"unused"]).require_returned()
                    self.assertEqual((emit.value, emit.arguments[1], emit.arguments[2]),
                                     (len(want_json), want_json + OUTPUT_FILL * 23, b"unused"))
                    self.assertEqual(json.loads(want_json), index)
                    if count:
                        self.assertEqual(max(hit for hits in index["by_task_id"].values() for hit in hits),
                                         count - 1)
                    else:
                        self.assertEqual((len(want_wire), len(want_json), scratch_bytes(0)), (40, 236, 102480))

    def test_equal_keys_concatenate_across_all_runs_and_decimal_lexical_order(self):
        rows = [row((2, 10, 1, 0, (1 << 64) - 1)[i % 5], "reveal_submitted",
                    provider='Q"\\' + "x" * 61, model="x" * 128,
                    agent_protocol="mcp", compliance_profile="c" * 64,
                    provenance_fingerprint="f" * 64) for i in range(257)]
        want, _, index = oracle(rows)
        self.assertEqual(list(index["by_task_id"]), ["0", "1", "10", "18446744073709551615", "2"])
        self.assertEqual(index["by_model"]["x" * 128], list(range(257)))
        for backend, modules in self.native.items():
            with self.subTest(backend=backend):
                first = group_call(modules["group"], rows, output=len(want), scratch=scratch_bytes(len(rows)))
                second = group_call(modules["group"], rows, output=len(want), fill=b"\x00")
                self.assertEqual((first.value, first.arguments[1]), (len(want), want))
                self.assertEqual((second.value, second.arguments[1]), (len(want), want))

    def test_exact_capacity_and_atomic_refusal_preserve_complete_output(self):
        rows = mixed_rows(129)
        want, _, _ = oracle(rows)
        required = scratch_bytes(len(rows))
        for backend, modules in self.native.items():
            module = modules["group"]
            with self.subTest(backend=backend):
                exact = group_call(module, rows, output=len(want), scratch=required)
                self.assertEqual((exact.value, exact.arguments[1]), (len(want), want))
                for cap in (0, 1, len(want) - 1):
                    result = group_call(module, rows, output=cap)
                    self.assertEqual((result.value, result.arguments[1]), (INSUFFICIENT, OUTPUT_FILL * cap))
                for cap in (0, 102399, required - 1):
                    result = group_call(module, rows, output=len(want) + 5, scratch=cap)
                    self.assertEqual((result.value, result.arguments[1]),
                                     (INSUFFICIENT, OUTPUT_FILL * (len(want) + 5)))
                    self.assertEqual(result.arguments[2], SCRATCH_FILL * cap)

    def test_late_invalid_row_and_trailing_bytes_are_atomic(self):
        rows = mixed_rows(129)
        good = frame(rows)
        malformed = [b"", b"WIG1" + good[4:], good[:-1], good + b"x",
                     struct.pack("<4sI", b"WIG2", 100001),
                     struct.pack("<4sI", b"WIG2", 0) + b"x"]
        for labels in (
            {"status": "pending"}, {"status": "Rejected"}, {"status": "rejected "},
            {"status": ""}, {"provider": "p" * 65}, {"model": "m" * 129},
            {"agent_protocol": "mcpp"}, {"compliance_profile": "c" * 65},
            {"provenance_fingerprint": "f" * 65}, {"model": b"\xff"},
            {"provider": "x\x00y"}, {"compliance_profile": "x\ny"},
        ):
            invalid_rows = [*rows[:-1], {**rows[-1], **labels}]
            malformed.append(frame(invalid_rows))
        for backend, modules in self.native.items():
            with self.subTest(backend=backend):
                for index, data in enumerate(malformed):
                    with self.subTest(mutation=index):
                        result = group_call(modules["group"], rows, data=data, output=71)
                        self.assertEqual((result.value, result.arguments[1]), (INVALID, OUTPUT_FILL * 71))
                short_workspace = group_call(modules["group"], rows, data=malformed[-1], output=71, scratch=0)
                self.assertEqual(short_workspace.value, INSUFFICIENT)
                bad_header = group_call(modules["group"], rows, data=malformed[1], output=71, scratch=0)
                self.assertEqual((bad_header.value, bad_header.arguments[1]), (INVALID, OUTPUT_FILL * 71))
