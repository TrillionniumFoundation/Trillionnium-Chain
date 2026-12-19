"""One native Event decode/dispatch and original State::apply comparison.

The caller supplies a bounded state projection, never a decoded event, a
transition decision or payload ranges. This is not a persistent journal owner.
"""
from collections import Counter
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_event_root_v2 import original as journals
from hia.tests.test_settlement_generation_replay_local_v2 import ROOT, reference
from hia.tests.test_task_operation_binding_v2 import execute


SOURCE = ROOT / "hia/src/service_settlement/generation_replay_dispatch_v2.hepta"
REFERENCE = Path(__file__).with_name("rust_generation_replay_dispatch_v2_reference.rs")
WORK = 1264
BASE = 935
PROFILE = b"trnm-w1-risc0-3.0.6-poseidon2-join-v2"


def blob(raw):
    return struct.pack("<I", len(raw)) + raw


def statement_id(statement):
    domain = b"native-w1-generation-statement-v2"
    return hashlib.sha256(struct.pack("<Q", len(domain)) + domain
                          + struct.pack("<Q", len(statement)) + statement).digest()


def frame(event, *, cfg=bytes(96), prior=None, flags=0, record=bytes(32),
          statement=bytes(569), settlement=bytes(32), whole=0, cap=4096,
          roster=(), operations=()):
    raw = (b"GRD2" + struct.pack("<4I", len(event), len(roster), len(operations), cap)
           + cfg + bytes([prior is not None]) + (bytes(176) if prior is None else prior)
           + bytes([flags]) + record + statement + settlement + struct.pack("<Q", whole))
    assert len(raw) == BASE
    return raw + event + b"".join(roster) + b"".join(operations)


def fixture(prepare):
    statement = prepare[217:786]
    identity = statement_id(statement)
    head, clock = prepare[1:177], prepare[177:217]
    operation = b"s" * 32
    whole = int.from_bytes(prepare[850:858], "little")
    verdict = (bytes(32) + statement[129:289] + blob(PROFILE) + blob(b"3.0.6")
               + statement[321:353] + b"e" * 32 + statement[537:569])
    variants = [
        prepare,
        b"\x01" + identity + head + clock,
        b"\x02" + identity + statement[441:537] + blob("真实作业💎".encode()),
        b"\x03" + identity + head + clock + verdict,
        b"\x04" + identity + b"\x00" + b"f" * 32 + b"\x01" + statement[537:569],
        b"\x05" + identity + b"c" * 32,
        b"\x06" + identity + head + clock + operation + blob(b"\x00\xff selected-wire"),
        b"\x07" + identity + head + b"\x02" + statement[1:33] + identity
        + statement[65:97] + operation + struct.pack("<QQ", whole, whole),
    ]
    context = dict(cfg=head[:96], prior=head, record=identity, statement=statement,
                   settlement=operation, whole=whole)
    return variants, context


def changed(raw, at, value):
    return raw[:at] + value + raw[at + len(value):]


def observe(binary, rows, *, history=False):
    result = execute([binary, *( ["--history"] if history else [])],
                     input=b"".join(blob(row) for row in rows), timeout=55)
    if result.stderr:
        raise ValueError("Original dispatch adapter produced unexpected diagnostics")
    data = result.stdout
    results = []
    for _ in rows:
        code, size = struct.unpack_from("<II", data)
        body, data = data[8:8 + size], data[8 + size:]
        if code and body:
            raise ValueError("Original refusal published a candidate")
        results.append((code, body))
    if data:
        raise ValueError("Original dispatch observation had trailing data")
    return results


class GenerationReplayDispatchV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stack = ExitStack()
        cls.addClassCleanup(cls.stack.close)
        cls.temp = Path(cls.stack.enter_context(tempfile.TemporaryDirectory(prefix="m12-dispatch-")))
        original_dir = cls.temp / "original"
        original_dir.mkdir()
        cls.oracle = reference(original_dir, adapter=REFERENCE)
        journal_dir = cls.temp / "journals"
        journal_dir.mkdir()
        cls.journals = journals(journal_dir)
        cls.events, cls.context = fixture(cls.journals[0][1][0][1])
        cls.native = {
            backend: cls.stack.enter_context(NativeModule(SOURCE, byte_exports=("f0",), backend=backend))
            for backend in ("selfhost", "direct")
        }

    def compare(self, rows, *, expected_codes=None):
        expected = observe(self.oracle, rows)
        if expected_codes is not None:
            self.assertEqual([row[0] for row in expected], expected_codes)
        for backend, native in self.native.items():
            for first in range(0, len(rows), 48):
                subset = rows[first:first + 48]
                calls = [("f0", [row, b"o" * 306, b"w" * (WORK + 7)]) for row in subset]
                for index, (result, (_, args), (code, body)) in enumerate(zip(
                        native.call_many(calls, timeout=55), calls, expected[first:first + 48], strict=True)):
                    with self.subTest(backend=backend, index=first + index):
                        got = result.require_returned()
                        self.assertEqual(got.value, code)
                        self.assertEqual(got.arguments[:2], [args[0], body + args[1][len(body):]])
                        self.assertEqual(got.arguments[2][WORK:], args[2][WORK:])
                        if code == 0:
                            self.assertEqual(body[:4], b"GRC2")
                            self.assertEqual(body[4], args[0][BASE])
                            self.assertEqual(body[5:8], bytes(3))
                            self.assertEqual(len(body), 44 + struct.unpack_from("<I", body, 8)[0])
        print(json.dumps({"generation_dispatch": self._testMethodName, "original_cases": len(rows),
                          "native_calls": 2 * len(rows),
                          "statuses": dict(Counter(code for code, _ in expected))}, sort_keys=True), flush=True)
        return expected

    def test_all_eight_dispatches_and_every_state_bit(self):
        good_flags = (0, 1, 3, 7, 3, 1, 15, 79)
        good = [frame(event, flags=flag, **self.context)
                for event, flag in zip(self.events, good_flags, strict=True)]
        self.compare(good, expected_codes=[0] * 8)
        rows = [frame(self.events[tag], flags=flags, **self.context)
                for tag in range(1, 8) for flags in range(256)]
        results = self.compare(rows)
        self.assertEqual({code for code, _ in results}, {0, 1, 3, 4, 6})

    def test_codec_refusals_capacities_and_exact_extent(self):
        rows = []
        good_flags = (0, 1, 3, 7, 3, 1, 15, 79)
        for event, flags in zip(self.events, good_flags, strict=True):
            rows.extend(frame(raw, flags=flags, **self.context)
                        for raw in (event[:-1], event + b"x", b"\x08" + event[1:]))
        rows += [frame(b"", **self.context), frame(b"\xff", **self.context),
                 frame(self.events[2][:129] + blob(b"\xc0\x80"), flags=3, **self.context),
                 frame(changed(self.events[4], 33, b"\x04"), flags=3, **self.context),
                 frame(changed(self.events[4], 66, b"\x02"), flags=3, **self.context),
                 frame(changed(self.events[7], 209, b"\x04"), flags=79, **self.context)]
        baseline = frame(self.events[1], flags=1, **self.context)
        rows += [baseline[:-1], baseline + b"x", b"bad!" + baseline[4:],
                 changed(baseline, 4, struct.pack("<I", 0xFFFFFFFF)),
                 changed(baseline, 8, struct.pack("<I", 4097)),
                 changed(baseline, 12, struct.pack("<I", 4097)),
                 changed(baseline, 116, b"\x02"), changed(baseline, 326, b"\x01")]
        self.compare(rows, expected_codes=[101] * len(rows))
        for native in self.native.values():
            for event, flags in zip(self.events, good_flags, strict=True):
                raw = frame(event, flags=flags, **self.context)
                expected = observe(self.oracle, [raw])[0][1]
                for output, work in ((bytes(len(expected) - 1), bytes(WORK)),
                                     (bytes(len(expected)), bytes(WORK - 1))):
                    args = [raw, output, work]
                    got = native.call("f0", args).require_returned()
                    self.assertEqual((got.value, got.arguments), (102, args))
            args = [frame(b"\xff", **self.context), b"", b""]
            got = native.call("f0", args).require_returned()
            self.assertEqual((got.value, got.arguments), (101, args))

    def test_original_error_order_payloads_and_census_limits(self):
        rows = []
        expected = []
        for size in (0, 1, 512, 513, 16384 - 133):
            event = self.events[2][:129] + blob(b"x" * size)
            rows.append(frame(event, flags=3, **self.context))
            expected.append(0 if 1 <= size <= 512 else 2)
        for text in (b"\0", "\u0080".encode(), "\u009f".encode(), "\u00a0".encode()):
            rows.append(frame(self.events[2][:129] + blob(text), flags=3, **self.context))
            expected.append(0 if text == "\u00a0".encode() else 2)
        for size in (0, 1, 4096, 4097, 16099, 16100):
            rows.append(frame(self.events[6][:281] + blob(b"x" * size), flags=15, **self.context))
            expected.append(101 if size == 16100 else 0 if 1 <= size <= 4096 else 6)
        for tag, flags in ((1, 1), (3, 7), (6, 15), (7, 79)):
            raw = frame(self.events[tag], flags=flags, **self.context)
            # The immutable config check precedes unknown-record and bad-clock failures.
            wrong = changed(raw, 20, bytes([raw[20] ^ 1]))
            rows.append(changed(wrong, 293, b"\x00"))
            expected.append(1)
            unknown = changed(raw, 293, b"\x00")
            rows.append(unknown)
            expected.append(3)
        rows.append(changed(frame(self.events[7], flags=79, **self.context), 294, b"z"))
        expected.append(105)
        for amount in (0, 1, 2**32 - 1, 2**32, 2**63, 2**64 - 1):
            raw = self.events[7][:338] + struct.pack("<QQ", amount, amount)
            context = {**self.context, "whole": amount}
            rows.append(frame(raw, flags=79, **context))
            expected.append(0)
        roster = tuple(i.to_bytes(32, "little") + (i + 5000).to_bytes(32, "little")
                       for i in range(4096))
        rows.append(frame(self.events[0], roster=roster[:-1], **self.context))
        expected.append(0)
        rows.append(frame(self.events[0], roster=roster, **self.context))
        expected.append(6)
        operations = tuple(i.to_bytes(32, "little") for i in range(4096))
        for tag, flags in ((1, 1), (6, 15)):
            rows.append(frame(self.events[tag], flags=flags, operations=operations, **self.context))
            expected.append(0)
            operation = self.context["statement"][473:505] if tag == 1 else self.context["settlement"]
            rows.append(frame(self.events[tag], flags=flags, operations=(*operations[:-1], operation),
                              **self.context))
            expected.append(6)
        self.compare(rows, expected_codes=expected)

    def test_native_candidates_drive_original_ordered_histories(self):
        for _, stored, _, _ in self.journals:
            original_events = [row[1] for row in stored]
            variants, context = fixture(original_events[0])
            for tags in ((0, 1, 2, 3, 6, 7), (0, 1, 2, 4, 5), (0, 5)):
                events = [original_events[tag] if tag < 3 else variants[tag] for tag in tags]
                for backend, native in self.native.items():
                    current = {**context, "prior": None}
                    selected_flags = 0
                    operations = []
                    frames, native_results = [], []
                    for event in events:
                        request = frame(event, flags=selected_flags, operations=operations, **current)
                        got = native.call("f0", [request, b"o" * 306, b"w" * WORK]).require_returned()
                        self.assertEqual(got.value, 0, (backend, tags, event[0]))
                        size = struct.unpack_from("<I", got.arguments[1], 8)[0]
                        result = got.arguments[1][:44 + size]
                        frames.append(request)
                        native_results.append((got.value, result))
                        body = result[44:]
                        if event[0] == 0:
                            selected_flags = 1
                            current["record"] = body[:32]
                            current["prior"] = body[64:240]
                        else:
                            selected_flags = body[0]
                            if event[0] in (1, 3, 6, 7):
                                current["prior"] = body[1:177]
                            if event[0] in (1, 6):
                                operations.append(body[177:209])
                            if event[0] in (2, 4, 5, 3, 6, 7):
                                span_at = 1 if event[0] in (2, 4, 5) else 241 if event[0] == 6 else 209
                                at, length = struct.unpack_from("<II", body, span_at)
                                self.assertLessEqual(at + length, len(request))
                                self.assertEqual(request[at:at + length], event[at - BASE:at - BASE + length])
                    self.assertEqual(native_results, observe(self.oracle, frames, history=True))

    def test_actual_allocation_failures_release_private_buffers(self):
        observer = self.temp / "allocation-observer"
        execute(["cc", "-O2", "-Wall", "-Wextra", "-Werror", "-Wl,--export-dynamic",
                 ROOT / "hia/tests/control_plane_alloc.c", "-ldl", "-o", observer], timeout=30)
        for tag, flags, count in ((0, 0, 3), (1, 1, 3), (2, 3, 3), (3, 7, 3),
                                  (4, 3, 3), (5, 1, 3), (6, 15, 3), (7, 79, 4)):
            raw = frame(self.events[tag], flags=flags, **self.context)
            source = self.temp / f"allocation-event-{tag}.bin"
            source.write_bytes(raw)
            wanted = observe(self.oracle, [raw])[0][1]
            native = self.native["selfhost"]
            for fail_at in range(count + 1):
                result = execute([observer, native.library, source, "306", str(fail_at)], timeout=30)
                self.assertFalse(result.stderr)
                self.assertEqual(len(result.stdout), 338)
                code, calls, denied, live = struct.unpack_from("<4Q", result.stdout)
                self.assertEqual((code, calls, denied, live),
                                 (104, fail_at, 1, 0) if fail_at else (0, count, 0, 0))
                body = b"" if fail_at else wanted
                self.assertEqual(result.stdout[32:], body + b"\xa5" * (306 - len(body)))
