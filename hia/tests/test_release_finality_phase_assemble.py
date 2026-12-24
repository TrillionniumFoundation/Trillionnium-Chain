"""Actual native producer bytes into the native phase assembler and verifier."""
import copy
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest
from contextlib import ExitStack

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bindings import (
    COMMITTEE, CONTEXT, SOURCE as BIND, frame as binding_frame,
)
from hia.tests.test_release_finality_certificate_json import ADAPTER, PARSER, VERIFY, canonical
from hia.tests.test_release_finality_committee_json import (
    PARSER as COMMITTEE_PARSER, KEYS, IDENTITY,
)
from hia.tests.test_release_finality_vote_transcript import ROOT, FIXTURE, build_original, run

ASSEMBLE = ROOT / "hia/src/consensus/release_finality_phase_assemble.hepta"


def invoke(module, raw, out_width, work_width):
    return module.call("f0", [raw, b"O"*out_width, b"W"*work_width]).require_returned()


class ReleaseFinalityPhaseAssembleTests(unittest.TestCase):
    def test_native_assembler_uses_actual_decoded_and_bound_inputs(self):
        raw = FIXTURE.read_bytes()
        good = json.loads(raw)
        bad = copy.deepcopy(good)
        corrupted = bytearray.fromhex(bad["commit"]["votes"][-1]["signature"])
        corrupted[-1] ^= 128
        bad["commit"]["votes"][-1]["signature"] = corrupted.hex()
        original_test = [raw, canonical(bad)]
        with tempfile.TemporaryDirectory(prefix="trnm-native-phase-assembly-") as tmp:
            root = Path(tmp)
            adapter = root / "original.rs"
            adapter.write_bytes(ADAPTER)
            oracle, env, source, deps = build_original(root, reference=adapter)
            observed = run([str(oracle), str(COMMITTEE), str(CONTEXT)], env=env, timeout=30,
                           stdin="".join(x.hex()+"\n" for x in original_test))
            self.assertFalse(observed.stderr)
            self.assertEqual(observed.stdout.splitlines(), ["ok 1 4 4", "denied"])
        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), ExitStack() as stack:
                def enter(path):
                    return stack.enter_context(NativeModule(
                        path, backend=backend, byte_exports=("f0",)
                    ))
                commit_json, keys, identity, bind = map(enter, (COMMITTEE_PARSER, KEYS, IDENTITY, BIND))
                raw_phase, assemble, verify = map(enter, (PARSER, ASSEMBLE, VERIFY))
                parsed = invoke(commit_json, COMMITTEE.read_bytes(), 1096, 1088)
                self.assertEqual(parsed.value, 0)
                roster_width, = struct.unpack("<Q", parsed.arguments[1][:8])
                roster = parsed.arguments[1][8:8+roster_width]
                self.assertEqual(invoke(keys, roster[64:], 0, 140800).value, 0)
                committee_identity = invoke(identity, roster, 32, 4096)
                self.assertEqual(committee_identity.value, 0)
                m, c = (json.loads(path.read_bytes()) for path in (COMMITTEE, CONTEXT))
                binding = binding_frame(m, c, good["context"], good["statement"])
                binding = binding[:48] + committee_identity.arguments[1] + binding[80:]
                bound = invoke(bind, binding, 64, 2304)
                self.assertEqual(bound.value, 0)
                pins = bound.arguments[1]
                jobs = [(good, "availability", 0), (good, "commit", 0), (bad, "commit", 19)]
                for payload, phase, expect in jobs:
                    decoded = invoke(raw_phase, canonical(payload[phase]), 5720, 5720)
                    self.assertEqual(decoded.value, 0)
                    votes, = struct.unpack("<Q", decoded.arguments[1][:8])
                    projection = decoded.arguments[1][:88+176*votes]
                    frame = (b"RLFJ0001" + struct.pack("<Q", phase == "commit")
                             + pins + struct.pack("<Q", len(roster)) + roster + projection)
                    output_width = len(frame) - 64
                    typed = invoke(assemble, frame, output_width + 9, 11)
                    self.assertEqual(typed.value, 0)
                    self.assertEqual(typed.arguments[0], frame)
                    self.assertEqual(typed.arguments[1][output_width:], b"O"*9)
                    self.assertEqual(typed.arguments[2], b"W"*11)
                    typed_frame = typed.arguments[1][:output_width]
                    self.assertEqual(typed_frame[88:152], pins)
                    self.assertEqual(typed_frame[176:176+len(roster)-64], roster[64:])
                    self.assertEqual(typed_frame[176+len(roster)-64:], projection[88:])
                    result = invoke(verify, typed_frame, 16, 140800)
                    self.assertEqual(result.value, expect)
                    self.assertEqual(result.arguments[1], (
                        struct.pack("<QQ", phase == "commit", votes) if expect == 0 else b"O"*16
                    ))
                for malformed in (
                    frame[:271], frame[:-1], frame+b"x", b"Z"+frame[1:],
                    frame[:8]+struct.pack("<Q", 2)+frame[16:],
                    frame[:80]+struct.pack("<Q", 2**64-1)+frame[88:],
                    frame[:88]+b"B"+frame[89:],
                    frame[:112]+bytes(8)+frame[120:],
                    frame[:88+len(roster)]+struct.pack("<Q", 33)+frame[96+len(roster):],
                ):
                    refused = invoke(assemble, malformed, output_width, 0)
                    self.assertEqual(refused.value, 1)
                    self.assertEqual(refused.arguments[1], b"O"*output_width)
                refused = invoke(assemble, frame, output_width-1, 0)
                self.assertEqual(refused.value, 2)
                self.assertEqual(refused.arguments[1], b"O"*(output_width-1))
                print(json.dumps({"backend": backend, "artifact_sha256": assemble.artifact_sha256,
                                  "original_oracle_source": source, "original_dependencies": deps,
                                  "native_pins_sha256": hashlib.sha256(pins).hexdigest(),
                                  "phase_cases": len(jobs), "abi_controls": 10},
                                 sort_keys=True), flush=True)
