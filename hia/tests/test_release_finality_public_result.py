"""Verify one native all-or-nothing projection against actual Node facts."""
from contextlib import ExitStack
import copy
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bindings import COMMITTEE, CONTEXT
from hia.tests.test_release_finality_node_public import build_public_probe, SPANS, SUBJECT
from hia.tests.test_release_finality_raw_pipeline import canonical
from hia.tests.test_release_finality_raw_prepare import PREPARE, frame
from hia.tests.test_release_finality_vote_transcript import ROOT, FIXTURE

SOURCE = ROOT / "hia/src/consensus/release_finality_public_result.hepta"


class ReleaseFinalityPublicResultTests(unittest.TestCase):
    def test_native_rebound_public_facts_published_only_after_both_phases(self):
        raw, committee, context = [p.read_bytes() for p in (FIXTURE, COMMITTEE, CONTEXT)]
        bad = copy.deepcopy(json.loads(raw))
        signature = bytearray.fromhex(bad["commit"]["votes"][-1]["signature"])
        signature[-1] ^= 128
        bad["commit"]["votes"][-1]["signature"] = signature.hex()
        corrupted = canonical(bad)
        with tempfile.TemporaryDirectory(prefix="trnm-public-facts-native-") as tmp:
            root = Path(tmp)
            probe, env, node_artifact = build_public_probe(root)
            bad_path = root / "bad_bundle.json"
            bad_path.write_bytes(corrupted)
            good = subprocess.run([str(probe), str(FIXTURE), str(COMMITTEE), str(CONTEXT)],
                                  env=env, check=True, capture_output=True, timeout=20)
            denied = subprocess.run([str(probe), str(bad_path), str(COMMITTEE), str(CONTEXT)],
                                    env=env, check=False, capture_output=True, timeout=20)
            self.assertEqual((denied.returncode, denied.stdout, denied.stderr), (21, b"", b"Signature\n"))
            self.assertEqual(len(good.stdout), 402)

        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), ExitStack() as stack:
                prep, subject, spans, publish = [stack.enter_context(NativeModule(
                    p, byte_exports=("f0",), backend=backend
                )) for p in (PREPARE, SUBJECT, SPANS, SOURCE)]
                work = b"W"*140800 + b"Z"*13
                output = b"O"*417

                def prepare(raw_bundle):
                    split = spans.call("f0", [raw_bundle, bytes(32), bytes(32)]).require_returned()
                    self.assertEqual(split.value, 0)
                    fields = struct.unpack("<8I", split.arguments[1])
                    observed = []
                    for pos, mode, width in ((4, 0, 145), (6, 1, 201)):
                        at, count = fields[pos:pos+2]
                        result = subject.call("f0", [
                            bytes([mode])+raw_bundle[at:at+count], bytes(width), bytes(width),
                        ]).require_returned()
                        self.assertEqual(result.value, 0)
                        observed.append(result.arguments[1])
                    result = prep.call("f0", [frame(raw_bundle, committee, context), bytes(12640), work]).require_returned()
                    self.assertEqual(result.value, 0)
                    packet = result.arguments[1]
                    length, = struct.unpack_from("<Q", packet)
                    return b"RLFP0001" + b"".join(observed) + packet[8:8+length]

                valid = prepare(raw)
                observed = publish.call("f0", [valid, output, work]).require_returned()
                self.assertEqual(observed.value, 0)
                self.assertEqual(observed.arguments[0], valid)
                self.assertEqual(observed.arguments[1], good.stdout+output[402:])
                self.assertEqual(observed.arguments[2][140800:], work[140800:])
                for malformed, code in (
                    (prepare(corrupted), 19),
                    (valid[:186] + bytes(32) + valid[218:], 6),
                    (valid[:362] + bytes(32) + valid[394:], 6),
                    (valid[:322] + b"!" + valid[323:], 1),
                    (valid[:-1], 1),
                ):
                    got = publish.call("f0", [malformed, output, work]).require_returned()
                    self.assertEqual(got.value, code)
                    self.assertEqual(got.arguments[1], output)
                for o, w in ((output[:401], work), (output, work[:140799])):
                    got = publish.call("f0", [valid, o, w]).require_returned()
                    self.assertEqual(got.value, 2)
                    self.assertEqual(got.arguments, [valid, o, w])
                print(json.dumps({"backend": backend, "artifact_sha256": publish.artifact_sha256,
                                  "node_rlib_sha256": node_artifact, "facts_sha256":
                                  hashlib.sha256(good.stdout).hexdigest(), "controls": 7},
                                 sort_keys=True), flush=True)
