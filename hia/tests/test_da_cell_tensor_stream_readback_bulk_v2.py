"""Offline Cell tensor byte-stream digest transcript; never layout or owner authority.

The original private Rust observer still validates the full contract, held file
length, canonical ranges, deadlines, EOF and payload digest.  HIA here only
observes synthetic same-byte updates in bounded 64 KiB loans.  A host cannot
turn this transcript into any resident handle, provenance or acceptance.
"""
import hashlib
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.tensor_stream_readback_bulk_v2 import verify_bulk as verify_composed
from hia.tests.test_cell_tensor_contract import file, row as tensor
from hia.tests.test_da_cell_tensor_reader_framing import container, loan
from hia.tests.tensor_layout_original import real_layout

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/data_availability/cell_tensor_stream_readback_bulk_v2.hepta"
CAP = 1 << 16
MAX_CELL_BYTES = 64 << 30
STATE_SIZE = 1224
OUT = b"\xa5"
STATE = b"\xc7"


def fixture():
    # More than the previous four-MiB fixed-loan layout. Canonical name
    # ordering is disjoint from physical order; all weights are synthetic.
    count = (1 << 20) + 3
    width = count * 4
    header = (
        b'{"b":{"dtype":"F32","shape":[],"data_offsets":[0,4]},'
        + f'"a":{{"dtype":"F32","shape":[{count}],"data_offsets":[4,{width+4}]}}'.encode()
        + b"}"
    )
    pattern = bytes((i * 97 + i // 17 + 29) & 255 for i in range(4093))
    data = (pattern * ((width + 4) // len(pattern) + 1))[:width + 4]
    payload = container(header, data)
    scope = [file(0, tensor(b"a", shape=(count,)), tensor(b"b"))]
    return header, payload, scope


def start(size):
    return b"\0" + struct.pack("<Q", size)


class CellTensorStreamReadback(unittest.TestCase):
    def observed(self, module, frame, state, *, capacity=39, status=0, digest=b"",
                 state_unchanged=False):
        output = OUT * capacity
        got = module.call("f0", [frame, output, state], timeout=45).require_returned()
        self.assertEqual(got.value, status)
        self.assertEqual(got.arguments[0], frame)
        self.assertEqual(got.arguments[1], digest + output[len(digest):])
        actual = got.arguments[2]
        self.assertEqual(actual[STATE_SIZE:], state[STATE_SIZE:])
        if status or state_unchanged:
            self.assertEqual(actual, state)
        return actual

    def test_original_private_layout_and_bounded_native_digest(self):
        verify_composed()
        header, payload, scope = fixture()
        self.assertGreater(len(payload), 4 << 20)
        changed = payload[:-1] + bytes([payload[-1] ^ 1])
        rows = [loan([payload], scope=scope), loan([payload], scope=scope, actual=changed)]
        packet = b"".join(struct.pack("<I",len(x)) + x for x in rows)
        with tempfile.TemporaryDirectory(prefix="trnm-tensor-stream-original-") as tmp:
            observed, original_lib = real_layout(Path(tmp), packet)
        self.assertEqual(len(original_lib),64)
        self.assertEqual(observed[:2],b"\0\0")
        successful = observed[2:2+114+32]
        self.assertEqual(len(successful),146)
        self.assertEqual(struct.unpack_from("<QQ",successful,66),(2,len(payload)))
        expected = successful[82:114]
        self.assertEqual(expected,hashlib.sha256(payload).digest())
        self.assertEqual(list(struct.iter_unpack("<QQ",successful[114:])),
                         [(8+len(header)+4,len(payload)-8-len(header)-4),(8+len(header),4)])
        failure = observed[2+len(successful):]
        self.assertEqual(failure[2:],b"tensor payload digest")
        self.assertEqual(int.from_bytes(failure[:2],"little"),len(failure)-2)
        identities = []
        for backend in ("direct","selfhost"):
            with self.subTest(backend=backend), NativeModule(
                SOURCE,backend=backend,byte_exports=("f0",)
            ) as module:
                identities.append(module.artifact_sha256)
                arena = STATE * (STATE_SIZE+23)
                self.observed(module,start(0),arena,status=102)
                self.observed(module,start(MAX_CELL_BYTES+1),arena,status=102)
                maximum = self.observed(module,start(MAX_CELL_BYTES),arena)
                self.observed(module,b"\2",maximum,status=102)
                state = self.observed(module,start(len(payload)),arena)
                self.observed(module,b"\1",state,status=102)
                self.observed(module,b"\1"+bytes(CAP+1),state,status=102)
                self.observed(module,b"\2",state,status=102)
                # Prefix and header are real original byte order. Feed each
                # further data window at the original 64 KiB ceiling.
                parts = [payload[:8],payload[8:8+len(header)]]
                parts.extend(payload[i:i+CAP] for i in range(8+len(header),len(payload),CAP))
                count = 0
                for part in parts:
                    self.assertTrue(0 < len(part) <= CAP)
                    state = self.observed(module,b"\1"+part,state,capacity=0)
                    count += len(part)
                    self.assertEqual(int.from_bytes(state[1088:1096],"little"),count)
                self.assertEqual(count,len(payload))
                self.observed(module,b"\1x",state,status=102)
                self.observed(module,b"\2",state,capacity=31,status=103)
                finished=self.observed(module,b"\2",state,digest=expected)
                self.observed(module,b"\2",finished,status=101)
                self.observed(module,b"\1x",finished,status=101)
                # The original rejection is independent: this digest-only
                # transcript cannot make a tensor acceptance assertion.
                self.assertNotEqual(hashlib.sha256(changed).digest(),expected)
        self.assertEqual(len(set(identities)),2)

    def test_complete_private_state_matches_previous_at_each_public_update(self):
        verify_composed()
        header, payload, _ = fixture()
        original = ROOT / "hia/src/data_availability/cell_tensor_stream_readback_batched_v1.hepta"
        full = [payload[:8], payload[8:8+len(header)]]
        full.extend(payload[i:i+CAP] for i in range(8+len(header),len(payload),CAP))
        cases = [[payload[:n]] for n in (1,63,64,65,127,128,129)]
        cuts = (0,1,63,64,65,127,128,129)
        cases.append([payload[a:b] for a,b in zip(cuts,cuts[1:])])
        cases.append([payload[:CAP-1],payload[CAP-1:CAP+2],payload[CAP+2:CAP+66]])
        cases.append(full)
        for backend in ("direct","selfhost"):
            with self.subTest(backend=backend), NativeModule(
                original,backend=backend,byte_exports=("f0",)
            ) as before, NativeModule(SOURCE,backend=backend,byte_exports=("f0",)) as after:
                for parts in cases:
                    content=b"".join(parts)
                    arena=STATE*(STATE_SIZE+23)
                    state_before=self.observed(before,start(len(content)),arena)
                    state_after=self.observed(after,start(len(content)),arena)
                    self.assertEqual(state_before,state_after)
                    for part in parts:
                        state_before=self.observed(before,b"\1"+part,state_before,capacity=0)
                        state_after=self.observed(after,b"\1"+part,state_after,capacity=0)
                        self.assertEqual(state_before,state_after)
                    expected=hashlib.sha256(content).digest()
                    state_before=self.observed(before,b"\2",state_before,digest=expected)
                    state_after=self.observed(after,b"\2",state_after,digest=expected)
                    self.assertEqual(state_before,state_after)


if __name__ == "__main__":
    unittest.main()
