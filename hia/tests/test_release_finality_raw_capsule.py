"""Raw fixture to native capsule to atomic native public facts; no host joining."""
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
from hia.tests.test_release_finality_node_public import build_public_probe
from hia.tests.test_release_finality_raw_pipeline import canonical
from hia.tests.test_release_finality_raw_prepare import PREPARE, frame
from hia.tests.test_release_finality_public_result import SOURCE as RESULT
from hia.tests.test_release_finality_vote_transcript import ROOT, FIXTURE

CAPSULE = ROOT / "hia/src/consensus/release_finality_raw_capsule.hepta"


def packet(call):
    width, = struct.unpack_from("<Q", call.arguments[1])
    return call.arguments[1][8:8+width], 8+width


class ReleaseFinalityRawCapsuleTests(unittest.TestCase):
    def test_raw_native_capsule_feeds_public_result_without_host_projection(self):
        raw, committee, context = [p.read_bytes() for p in (FIXTURE, COMMITTEE, CONTEXT)]
        altered = copy.deepcopy(json.loads(raw))
        signature = bytearray.fromhex(altered["commit"]["votes"][-1]["signature"])
        signature[-1] ^= 128
        altered["commit"]["votes"][-1]["signature"] = signature.hex()
        sample = frame(raw, committee, context)
        tampered = frame(canonical(altered), committee, context)
        with tempfile.TemporaryDirectory(prefix="trnm-native-raw-capsule-") as tmp:
            probe, env, original_lib = build_public_probe(Path(tmp))
            original = subprocess.run([str(probe), str(FIXTURE), str(COMMITTEE), str(CONTEXT)],
                                      env=env, timeout=30, capture_output=True, check=True)
            self.assertEqual(len(original.stdout), 402)
        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), ExitStack() as stack:
                capsule, legacy, result = [stack.enter_context(NativeModule(
                    path, byte_exports=("f0",), backend=backend
                )) for path in (CAPSULE, PREPARE, RESULT)]
                work = b"W"*140800+b"Z"*9
                out = b"O"*13000
                first = capsule.call("f0", [sample, out, work]).require_returned()
                self.assertEqual(first.value, 0)
                packed, used = packet(first)
                self.assertEqual(packed[:8], b"RLFP0001")
                self.assertEqual(first.arguments, [sample, first.arguments[1], first.arguments[2]])
                self.assertEqual(first.arguments[1][used:], out[used:])
                self.assertEqual(first.arguments[2][140800:], work[140800:])
                old = legacy.call("f0", [sample, out, work]).require_returned()
                self.assertEqual(old.value, 0)
                legacy_bytes, old_used = packet(old)
                self.assertEqual(legacy_bytes[:8], b"RLF2P001")
                self.assertEqual(legacy_bytes, packed[354:])
                self.assertEqual(old.arguments[1][old_used:], out[old_used:])
                final = result.call("f0", [packed, b"R"*410, work]).require_returned()
                self.assertEqual(final.value, 0)
                self.assertEqual(final.arguments[1], original.stdout+b"R"*8)
                forged = capsule.call("f0", [tampered, out, work]).require_returned()
                self.assertEqual(forged.value, 0)
                rejected = result.call("f0", [packet(forged)[0], b"R"*410, work]).require_returned()
                self.assertEqual(rejected.value, 19)
                self.assertEqual(rejected.arguments[1], b"R"*410)
                bad_inputs = [
                    (frame(raw+b"\n", committee, context), out, work),
                    (frame(raw, committee, canonical({**json.loads(context), "height": 2})), out, work),
                    (sample, out[:used-1], work),
                    (sample, out, work[:140799]),
                ]
                for r, o, w in bad_inputs:
                    bad = capsule.call("f0", [r, o, w]).require_returned()
                    self.assertNotEqual(bad.value, 0)
                    self.assertEqual(bad.arguments[1], o)
                print(json.dumps({
                    "backend": backend, "capsule_sha256": capsule.artifact_sha256,
                    "legacy_sha256": legacy.artifact_sha256, "result_sha256": result.artifact_sha256,
                    "original_node_sha256": original_lib, "facts_sha256":
                    hashlib.sha256(original.stdout).hexdigest(), "negative_controls": 5,
                }, sort_keys=True), flush=True)
