"""Finite GE32 and pinned-HIA error-leaf checks; no Node or native SQL execution."""
import importlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import unittest

from hia.platform.generation_streaming_prepare_v32.error_abi import (
    CommitPhase, CONTRACT, DISPATCH, ErrorPacket, INVALID_CODES, INVALID_REASONS,
    Kind, UNMAPPED, decode_error, dispatch_error, encode_error,
)

ROOT = Path(__file__).resolve().parents[2]
PROFILE = ROOT / 'hia/platform/generation_streaming_prepare_v32'
PIN = 'f33d8da316de8fdf27b504371f1a5310997ff548'


def projection(tag, records=0, operations=0):
    raw = bytearray(936 + 64 * records + 32 * operations)
    struct.pack_into('<4sIII', raw, 0, b'GRD2', 1, records, operations)
    raw[935] = tag
    return raw


class GenerationStreamingPrepareV32ErrorPackets(unittest.TestCase):
    def test_all_original_invalid_causes_have_distinct_canonical_packets(self):
        self.assertEqual(len(INVALID_CODES), 57)
        self.assertEqual(sorted(INVALID_REASONS), list(range(1, 58)))
        for code in INVALID_REASONS:
            for phase in CommitPhase:
                packet = ErrorPacket(Kind.INVALID, code, commit_phase=phase)
                raw = encode_error(packet)
                self.assertEqual(len(raw), 64)
                self.assertEqual(decode_error(raw), packet)
        distinct = ('GENERATION_CLOCK_CONTINUITY_UNKNOWN', 'GENERATION_ORIGINAL_DEADLINE',
                    'GENERATION_NATIVE_SOURCE', 'GENERATION_NATIVE_SOURCE_MISSING',
                    'GENERATION_NATIVE_SOURCE_CLOSED', 'GENERATION_NATIVE_OUTPUT',
                    'GENERATION_NATIVE_ROW', 'GENERATION_NATIVE_PIN')
        self.assertEqual(len({INVALID_CODES[name] for name in distinct}), len(distinct))

    def test_rust_invalid_table_and_original_reason_roster_agree(self):
        rust = (ROOT / 'trillionnium/crates/trnm-generation-prepare-boundary/src/errors.rs').read_text()
        original_root = Path(os.environ.get('TRNM_V32_ORIGINAL_SOURCE', ROOT))
        files = [original_root / 'trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs',
                 original_root / 'trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2/recovery_checkpoint_v3.rs']
        original = set()
        for path in files:
            original.update(re.findall(r'"(GENERATION_[A-Z0-9_]+)"', path.read_text()))
        self.assertEqual(original, set(INVALID_CODES))
        rust_list = rust.split('pub const INVALID_REASONS:', 1)[1].split('];', 1)[0]
        actual = re.findall(r'"(GENERATION_[A-Z0-9_]+)"', rust_list)
        self.assertEqual(actual, [INVALID_REASONS[index] for index in range(1, 58)])

    def test_original_error_objects_use_tokens_and_never_text_reconstruction(self):
        for kind in (Kind.CALLBACK, Kind.STORE, Kind.IO):
            for token in (1, 91, (1 << 64) - 1):
                packet = ErrorPacket(kind, 0, token)
                self.assertEqual(decode_error(encode_error(packet)), packet)
            for packet in (ErrorPacket(kind, 0), ErrorPacket(kind, 1, 91),
                           ErrorPacket(kind, 0, 91, payload0=b'fake original error')):
                with self.subTest(packet=packet), self.assertRaises(ValueError):
                    encode_error(packet)

    def test_private_aggregate_diagnostics_are_not_original_invalid_causes(self):
        for old in (0, 100, 101, 102, 103, 104, 105, 106, 110, 111, 112, 113, 115, 121, 198):
            with self.subTest(code=old), self.assertRaises(ValueError):
                encode_error(ErrorPacket(Kind.INVALID, old))

    def test_malformed_packets_and_fake_checkpoint_suffixes_are_rejected(self):
        raw = encode_error(ErrorPacket(Kind.STORE, 0, 7))
        invalid = [b'', raw[:63], raw + bytes(8)]
        for at in (0, 4, 24, 32, 40, 52, 56):
            changed = bytearray(raw)
            changed[at] ^= 1
            invalid.append(changed)
        for at, value in ((8, 0), (8, 198), (12, 1), (48, 3)):
            changed = bytearray(raw)
            struct.pack_into('<I', changed, at, value)
            invalid.append(changed)
        for changed in invalid:
            with self.subTest(raw=bytes(changed[:16])), self.assertRaises(ValueError):
                decode_error(changed)

    def test_commit_progress_is_only_error_metadata(self):
        for phase in CommitPhase:
            for kind in (Kind.STORE, Kind.IO):
                packet = ErrorPacket(kind, 0, 1, commit_phase=phase)
                self.assertEqual(decode_error(encode_error(packet)), packet)
        for phase in (CommitPhase.ATTEMPTED_UNCERTAIN, CommitPhase.ACKNOWLEDGED):
            with self.assertRaises(ValueError):
                encode_error(ErrorPacket(Kind.CALLBACK, 0, 1, commit_phase=phase))
        self.assertEqual(CONTRACT['packet_bytes'], 64)

    def test_all_39_semantic_results_keep_the_original_event_specific_reason(self):
        checks = 0
        for event in DISPATCH['events']:
            raw = projection(event['tag'])
            for item in event['errors']:
                expected = INVALID_CODES[item['reason']]
                self.assertEqual(dispatch_error(raw, item['original_code']), expected)
                checks += 1
            for ambiguous in DISPATCH['unclassified_native_codes']:
                self.assertEqual(dispatch_error(raw, ambiguous), UNMAPPED)
        self.assertEqual(checks, 39)

    def test_projection_capacity_and_malformed_frames_do_not_change_classification(self):
        full = projection(0, 4096, 8192)
        self.assertLessEqual(len(full), 1024 * 1024)
        self.assertEqual(dispatch_error(full, 6), INVALID_CODES['GENERATION_TASK_REPLAY'])
        for raw in (b'', projection(8), projection(0, 4097, 0), projection(0, 0, 8193),
                    full[:-1], full + b'\0'):
            self.assertEqual(dispatch_error(raw, 0), UNMAPPED)
        for at, value in ((0, 0), (116, 2), (326, 1)):
            raw = projection(0)
            raw[at] = value
            self.assertEqual(dispatch_error(raw, 1), UNMAPPED)
        self.assertEqual(dispatch_error(projection(2), 4), UNMAPPED)
        self.assertEqual(dispatch_error(projection(0), -1), UNMAPPED)


# The interpreter admits only scalar public inputs. This private fixture creates
# the actual borrowed GRD2 span inside HIA, calls the production helper, ends the
# loan and drops the owner. Mode 1 exercises the full 4096/8192 projection.
HIA_FIXTURE = r"""
fn g32_error_fixture(tag:u8,c:u32,mode:u8) -> (u64) effects(alloc,read,write,trap) entry(entry)
block entry(tag:u8,c:u32,mode:u8)
  one:u8 = const() {"value":1}
  wide:bool = compare.eq(mode,one)
  small_n:usize = const() {"value":936}
  wide_n:usize = const() {"value":525224}
  n:usize = select(wide,wide_n,small_n)
  held:buffer,made:bool = buffer.try_new(n)
  branch made fill(tag,c,mode,wide,held) oom(held)
block fill(ft:u8,fc:u32,fm:u8,fw:bool,fh:buffer)
  dst:mutbuf = borrow.mut(fh)
  z:usize = const() {"value":0}
  p1:usize = const() {"value":1}
  p2:usize = const() {"value":2}
  p3:usize = const() {"value":3}
  p4:usize = const() {"value":4}
  p9:usize = const() {"value":9}
  p13:usize = const() {"value":13}
  ptag:usize = const() {"value":935}
  bad_mode:u8 = const() {"value":2}
  bad:bool = compare.eq(fm,bad_mode)
  invalid:u8 = const() {"value":0}
  g:u8 = const() {"value":71}
  r:u8 = const() {"value":82}
  d:u8 = const() {"value":68}
  two:u8 = const() {"value":50}
  first:u8 = select(bad,invalid,g)
  one_f:u8 = const() {"value":1}
  sixteen:u8 = const() {"value":16}
  thirty_two:u8 = const() {"value":32}
  record_high:u8 = select(fw,sixteen,invalid)
  operation_high:u8 = select(fw,thirty_two,invalid)
  _ = buffer.store(dst,z,first)
  _ = buffer.store(dst,p1,r)
  _ = buffer.store(dst,p2,d)
  _ = buffer.store(dst,p3,two)
  _ = buffer.store(dst,p4,one_f)
  _ = buffer.store(dst,p9,record_high)
  _ = buffer.store(dst,p13,operation_high)
  _ = buffer.store(dst,ptag,ft)
  _ = loan.end(dst)
  view:readbuf = borrow.read(fh)
  answer:u64 = call(view,fc) {"function":"g32_dispatch_error"}
  _ = loan.end(view)
  _ = owner.drop(fh)
  ret(answer)
block oom(oh:buffer)
  _ = owner.drop(oh)
  refused:u64 = const() {"value":18446744073709551615}
  ret(refused)
end
"""


class GenerationStreamingPrepareV32HiaErrors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        toolchain = Path(os.environ['HIA_TOOLCHAIN_ROOT']).resolve(strict=True)
        actual = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=toolchain,
                                check=True, capture_output=True, text=True, timeout=10).stdout.strip()
        if actual != PIN:
            raise AssertionError('Error-leaf checks require the original pinned Hepta source')
        sys.path.insert(0, str(toolchain))
        assembly = importlib.import_module('hepta.hia_agent_assembly')
        runtime = importlib.import_module('hepta.hia_program_runtime')
        if Path(assembly.__file__).resolve() != toolchain / 'hepta/hia_agent_assembly.py':
            raise AssertionError('The HIA error-leaf reader came from another producer')
        cls.program = assembly.assemble_program((PROFILE / 'error_leaf.hepta').read_text() + HIA_FIXTURE)
        cls.execute = staticmethod(runtime.execute_program)

    def observe(self, tag, code, mode=0):
        result = self.execute(self.program, 'g32_error_fixture', [tag, code, mode],
                              max_steps=2000, max_heap_bytes=1024 * 1024)
        self.assertEqual(result['status'], 'returned')
        self.assertEqual(result['resources']['allocations'], 1)
        self.assertEqual(result['resources']['frees'], 1)
        self.assertEqual(result['resources']['live_local_loans'], 0)
        return result['values'][0]

    def test_actual_hia_helper_preserves_each_original_semantic_reason(self):
        for event in DISPATCH['events']:
            for item in event['errors']:
                with self.subTest(tag=event['tag'], original=item['original_code']):
                    self.assertEqual(self.observe(event['tag'], item['original_code']),
                                     INVALID_CODES[item['reason']])

    def test_actual_hia_helper_refuses_aggregate_codes_and_preserves_full_capacity(self):
        for tag in range(8):
            self.assertEqual(self.observe(tag, 0), 0)
            self.assertEqual(self.observe(tag, 101), UNMAPPED)
        self.assertEqual(self.observe(0, 6, 1), INVALID_CODES['GENERATION_TASK_REPLAY'])
        self.assertEqual(self.observe(0, 1, 2), UNMAPPED)
        self.assertEqual(self.observe(8, 1), UNMAPPED)
        self.assertEqual(self.observe(2, 4), UNMAPPED)


if __name__ == '__main__':
    unittest.main()
