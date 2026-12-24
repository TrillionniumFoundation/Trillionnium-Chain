"""Original raw positive and negative bundles against one linked paired phase call."""
from contextlib import ExitStack
import copy
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bindings import COMMITTEE, CONTEXT, SOURCE as BIND, frame as binding_frame
from hia.tests.test_release_finality_certificate_json import ADAPTER, PARSER, canonical
from hia.tests.test_release_finality_committee_json import PARSER as COMMITTEE_JSON
from hia.tests.test_release_finality_committee_owner import OWNER as COMMITTEE_OWNER
from hia.tests.test_release_finality_phase_assemble import invoke
from hia.tests.test_release_finality_vote_transcript import ROOT, FIXTURE, build_original, run

SOURCE = ROOT / "hia/src/consensus/release_finality_pair.hepta"


def frame(pins, roster, availability, commit):
    return (b"RLF2P001"+pins+struct.pack("<QQ", len(roster), len(availability))
            + roster + availability + commit)


class ReleaseFinalityPairTests(unittest.TestCase):
    def test_atomic_availability_and_commit_match_original(self):
        raw = FIXTURE.read_bytes()
        original = json.loads(raw)
        pairs = [(original, 0)]
        for kind in ("availability", "commit"):
            changed = copy.deepcopy(original)
            signature = bytearray.fromhex(changed[kind]["votes"][-1]["signature"])
            signature[-1] ^= 128
            changed[kind]["votes"][-1]["signature"] = signature.hex()
            pairs.append((changed, 19))
        empty = copy.deepcopy(original)
        empty["commit"]["votes"] = []
        pairs.append((empty, 18))
        changed = copy.deepcopy(original)
        changed["commit"]["votes"][-1]["body"]["context"] = "fe"*32
        pairs.append((changed, 17))
        with tempfile.TemporaryDirectory(prefix="trnm-atomic-phase-pair-") as tmp:
            root = Path(tmp)
            adapter = root / "verify.rs"
            adapter.write_bytes(ADAPTER)
            oracle, env, source, deps = build_original(root, reference=adapter)
            bundle_wire = "".join(canonical(b).hex()+"\n" for b, _ in pairs)
            observation = run([str(oracle), str(COMMITTEE), str(CONTEXT)], env=env,
                              timeout=30, stdin=bundle_wire)
            self.assertFalse(observation.stderr)
            self.assertEqual(observation.stdout.splitlines(), ["ok 1 4 4"]+["denied"]*4)

        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), ExitStack() as stack:
                def enter(path):
                    return stack.enter_context(NativeModule(
                        path, backend=backend, byte_exports=("f0",)
                    ))
                cj, co, bind, parser, paired = map(enter, (COMMITTEE_JSON, COMMITTEE_OWNER, BIND, PARSER, SOURCE))
                committee_bytes = COMMITTEE.read_bytes()
                cjson = invoke(cj, committee_bytes, 1096, 1088)
                self.assertEqual(cjson.value, 0)
                width, = struct.unpack("<Q", cjson.arguments[1][:8])
                roster = cjson.arguments[1][8:8+width]
                native_id = invoke(co, committee_bytes, 32, 140800)
                self.assertEqual(native_id.value, 0)
                m, c = json.loads(committee_bytes), json.loads(CONTEXT.read_bytes())
                request = binding_frame(m, c, original["context"], original["statement"])
                request = request[:48]+native_id.arguments[1]+request[80:]
                bound = invoke(bind, request, 64, 2304)
                self.assertEqual(bound.value, 0)
                pins = bound.arguments[1]

                def projection(value):
                    parsed = invoke(parser, canonical(value), 5720, 5720)
                    self.assertEqual(parsed.value, 0)
                    count, = struct.unpack("<Q", parsed.arguments[1][:8])
                    return parsed.arguments[1][:88+176*count]

                good = None
                for candidate, expected in pairs:
                    raw_input = frame(pins, roster, projection(candidate["availability"]),
                                      projection(candidate["commit"]))
                    if good is None:
                        good = raw_input
                    got = invoke(paired, raw_input, 29, 140809)
                    self.assertEqual(got.value, expected)
                    self.assertEqual(got.arguments[0], raw_input)
                    self.assertEqual(got.arguments[2][140800:], b"W"*9)
                    want = struct.pack("<QQQ", 1, 4, 4)+b"O"*5 if expected == 0 else b"O"*29
                    self.assertEqual(got.arguments[1], want)
                swapped = frame(pins, roster, projection(original["commit"]),
                                projection(original["availability"]))
                wrong_pins = good[:8]+bytes(64)+good[72:]
                for invalid, status in ((swapped, 17), (wrong_pins, 17), (good[:-1], 1),
                                        (good[:72]+bytes(8)+good[80:], 1), (b"bad"+good[3:], 1)):
                    refused = invoke(paired, invalid, 24, 140800)
                    self.assertEqual(refused.value, status)
                    self.assertEqual(refused.arguments[1], b"O"*24)
                for o, w in ((23, 140800), (24, 140799)):
                    refused = invoke(paired, good, o, w)
                    self.assertEqual(refused.value, 2)
                    self.assertEqual(refused.arguments, [good, b"O"*o, b"W"*w])
                print(json.dumps({"backend": backend, "artifact_sha256": paired.artifact_sha256,
                                  "original_oracle_source": source, "original_dependencies": deps,
                                  "oracle_stdout_sha256": hashlib.sha256(observation.stdout.encode()).hexdigest(),
                                  "original_cases": len(pairs), "abi_and_pin_controls": 7},
                                 sort_keys=True), flush=True)
