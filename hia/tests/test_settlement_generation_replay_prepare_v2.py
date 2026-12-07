"""Actual original Prepare transition and native immutable roster projection."""
import hashlib
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_event_root_v2 import original as actual_journals
from hia.tests.test_settlement_generation_replay_intent_v2 import projection as intent_projection
from hia.tests.test_settlement_generation_replay_local_v2 import ROOT, reference
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/src/service_settlement/generation_replay_prepare_v2.hepta"
REFERENCE = Path(__file__).with_name("rust_generation_replay_prepare_v2_reference.rs")
WORK = 1264


def replace(raw, at, payload):
    return raw[:at] + payload + raw[at + len(payload):]


def flip(raw, at):
    return replace(raw, at, bytes([raw[at] ^ 1]))


def n64(n):
    return n.to_bytes(8, "little")


def frame(event, *, cap=16, cfg=None, prior=None, roster=()):
    current = event[1:97] if cfg is None else cfg
    prior_frame = bytes([prior is not None]) + (bytes(176) if prior is None else prior)
    return event + current + struct.pack("<I", cap) + prior_frame + struct.pack("<I", len(roster)) + b"".join(roster)


def event_id(raw):
    domain = b"native-w1-generation-statement-v2"
    return hashlib.sha256(n64(len(domain)) + domain + n64(569) + raw[217:786]).digest()


class GenerationPrepareReplayTests(unittest.TestCase):
    def test_original_state_apply_with_real_committed_events(self):
        with tempfile.TemporaryDirectory(prefix="m12-generation-prepare-") as temp:
            tmp = Path(temp)
            events = [rows[0][1] for _, rows, _, _ in actual_journals(tmp)]
            self.assertEqual(len(events), 2)
            e = events[0]
            self.assertEqual(len(e), 866)
            event_anchor, task, identity = e[1:177], e[218:250], event_id(e)
            prior_lower = replace(event_anchor, 168, n64(0))
            prior_higher = replace(event_anchor, 168, n64(2))
            roster = tuple(bytes([0xF0]) * 30 + i.to_bytes(2, "little")
                           + bytes([0xF1]) * 30 + i.to_bytes(2, "little") for i in range(4096))
            cases = [frame(payload) for payload in events]
            cases += [frame(e, prior=x) for x in (event_anchor, prior_lower, prior_higher, flip(event_anchor, 115))]
            cases += [frame(e, cfg=flip(e[1:97], i)) for i in (0, 32, 64)]
            cases += [frame(replace(e, at, bytes(32))) for at in (570, 602, 690, 722, 754)]
            cases += [frame(replace(e, at, n64(n))) for at, n in (
                (634, 1000), (642, 100), (650, 0), (209, 99), (209, 100),
                (209, 999), (209, 1000), (161, 20), (850, 0), (858, 21))]
            cases += [frame(flip(e, at)) for at in (177, 208, 786, 818)]
            cases += [frame(e, cap=0), frame(e, cap=1, roster=roster[:1]),
                      frame(e, roster=(identity + bytes(32),)),
                      frame(e, roster=(bytes(32) + task,)),
                      frame(e, cap=4096, roster=roster[:4095]),
                      frame(e, cap=4096, roster=roster),
                      frame(e, cap=4096, roster=(*roster[:4094], identity + bytes(32))),
                      frame(replace(e, 850, n64(0)), cap=0),
                      frame(flip(e, 177), prior=prior_higher)]
            raw = execute([reference(tmp, adapter=REFERENCE)], input=b"".join(
                struct.pack("<I", len(row)) + row for row in cases)).stdout
        expected = []
        for _ in cases:
            code = int.from_bytes(raw[:4], "little")
            size = 240 if code == 0 else 0
            expected.append((code, raw[4:4+size]))
            raw = raw[4+size:]
        self.assertFalse(raw)
        self.assertEqual({s for s, _ in expected}, set(range(8)))
        self.assertEqual(expected[0], (0, identity + task + event_anchor))
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as native:
                for i in range(0, len(cases), 6):
                    frames = cases[i:i+6]
                    batch = [("f0", [r, b"o"*244, b"w"*(WORK+4)]) for r in frames]
                    for result, args, (code, payload) in zip(
                            native.call_many(batch), batch, expected[i:i+6], strict=True):
                        got = result.require_returned()
                        self.assertEqual(got.value, code)
                        self.assertEqual(got.arguments[:2], [args[1][0], payload + b"o"*(244-len(payload))])
                        self.assertEqual(got.arguments[2][WORK:], b"w"*4)

    def test_real_prepare_intent_bind_history_from_native_projections(self):
        with tempfile.TemporaryDirectory(prefix="m12-generation-replay-chain-") as directory:
            journals = actual_journals(Path(directory))
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as prepare, NativeModule(
                    SOURCE.with_name("generation_replay_intent_v2.hepta"),
                    byte_exports=("f0",), backend=backend) as intent, NativeModule(
                    SOURCE.with_name("generation_replay_local_v2.hepta"),
                    byte_exports=("f0",), backend=backend) as local:
                for _, event_rows, _, _ in journals:
                    raw_prepare, raw_intent, raw_bind = [row[1] for row in event_rows]
                    first = prepare.call("f0", [frame(raw_prepare), bytes(240), bytes(WORK)]).require_returned()
                    self.assertEqual(first.value, 0)
                    row = first.arguments[1]
                    candidate_id, candidate_task, candidate_anchor = row[:32], row[32:64], row[64:]
                    self.assertEqual(candidate_task, raw_prepare[218:250])
                    self.assertEqual(candidate_id, raw_intent[1:33])
                    winner, due, chain = struct.unpack_from("<QQQ", raw_prepare, 634)
                    projected = intent_projection(
                        raw_intent, prior=candidate_anchor, cfg=candidate_anchor[:96],
                        record=candidate_id, clock=raw_prepare[602:634], winner=winner, due=due,
                        chain=chain, operation=raw_prepare[690:722],
                    )
                    second = intent.call("f0", [projected, bytes(241), b""]).require_returned()
                    self.assertEqual(second.value, 0)
                    advanced = second.arguments[1]
                    self.assertEqual(advanced[1:177], raw_intent[33:209])
                    self.assertEqual(advanced[177:209], raw_prepare[690:722])
                    self.assertEqual(advanced[209:241], candidate_id)
                    bind_input = advanced[:1] + advanced[209:241] + raw_prepare[658:754] + raw_bind
                    third = local.call("f0", [bind_input, bytes(9), b""]).require_returned()
                    self.assertEqual(third.value, 0)
                    flags, at, size = struct.unpack("<BII", third.arguments[1])
                    self.assertEqual(flags, 7)  # record exists, intent, and bound job
                    self.assertEqual(bind_input[at:at+size], raw_bind[33:])

    def test_private_extent_precedes_work_and_output(self):
        good = frame(bytes(866))
        malformed = [good[:-1], good+b"x", flip(good, 0), flip(good, 217), replace(good, 966, b"\x02"),
                     replace(good, 1143, struct.pack("<I", 4097))]
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as native:
                for r, o, w, code in [(r, b"", b"", 101) for r in malformed] + [
                        (good, bytes(239), bytes(WORK), 102),
                        (good, bytes(240), bytes(WORK-1), 102)]:
                    got = native.call("f0", [r,o,w]).require_returned()
                    self.assertEqual((got.value, got.arguments), (code, [r,o,w]))
