"""Two actual native calls: raw preparation then atomic paired verification."""
from contextlib import ExitStack
import copy
import json
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_raw_pipeline import ADAPTER, canonical
from hia.tests.test_release_finality_bindings import COMMITTEE, CONTEXT
from hia.tests.test_release_finality_vote_transcript import ROOT, FIXTURE, build_original, run

DIR = ROOT / "hia/src/consensus"
PREPARE = DIR / "release_finality_raw_prepare.hepta"
PAIR = DIR / "release_finality_pair.hepta"


def frame(bundle, committee, context):
    return b"RLFR0001"+struct.pack("<QQQ", len(bundle), len(committee), len(context))+bundle+committee+context


class ReleaseFinalityRawPrepareTests(unittest.TestCase):
    def test_exact_raw_triple_in_two_hia_calls_matches_original(self):
        bundle, committee, context = [x.read_bytes() for x in (FIXTURE, COMMITTEE, CONTEXT)]
        decoded = json.loads(bundle)
        bad = copy.deepcopy(decoded)
        sig = bytearray.fromhex(bad["commit"]["votes"][-1]["signature"])
        sig[-1] ^= 128
        bad["commit"]["votes"][-1]["signature"] = sig.hex()
        wrong_pin = canonical({**json.loads(context), "parent": "ff"*32})
        cases = [(bundle, committee, context), (canonical(bad), committee, context),
                 (bundle+b"\n", committee, context), (bundle, b" "+committee, context),
                 (bundle, committee, wrong_pin), (bundle[:-1], committee, context)]
        with tempfile.TemporaryDirectory(prefix="trnm-raw-pair-prep-") as tmp:
            root = Path(tmp)
            oracle_source = root / "verify.rs"
            oracle_source.write_bytes(ADAPTER)
            oracle, env, combined, _ = build_original(root, reference=oracle_source)
            args = [str(oracle)]
            for i, trio in enumerate(cases):
                for j, part in enumerate(trio):
                    filename = root / f"part-{i}-{j}.json"
                    filename.write_bytes(part)
                    args.append(str(filename))
            result = run(args, env=env, timeout=30)
            self.assertFalse(result.stderr)
        expected = result.stdout.splitlines()
        self.assertTrue(expected[0].startswith("ok "))
        self.assertEqual(expected[1:], ["denied"]*5)

        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), ExitStack() as stack:
                prep, pair = [stack.enter_context(NativeModule(
                    path, backend=backend, byte_exports=("f0",)
                )) for path in (PREPARE, PAIR)]
                out, work = b"P"*12640, b"W"*140800 + b"Z"*11
                actual = []
                for index, trio in enumerate(cases):
                    query = frame(*trio)
                    built = prep.call("f0", [query, out, work]).require_returned()
                    self.assertEqual(built.arguments[0], query)
                    self.assertEqual(built.arguments[2][140800:], work[140800:])
                    if index >= 2:
                        self.assertNotEqual(built.value, 0)
                        self.assertEqual(built.arguments[1], out)
                        actual.append("denied")
                        continue
                    self.assertEqual(built.value, 0)
                    packed = built.arguments[1]
                    length, = struct.unpack("<Q", packed[:8])
                    native = packed[8:8+length]
                    self.assertEqual(packed[8+length:], out[8+length:])
                    observed = pair.call("f0", [native, b"O"*24, work]).require_returned()
                    self.assertEqual(observed.arguments[0], native)
                    if index == 0:
                        self.assertEqual(observed.value, 0)
                        view, availability, commit = struct.unpack("<QQQ", observed.arguments[1])
                        actual.append(f"ok {native[40:72].hex()} {view} {availability} {commit}")
                    else:
                        self.assertEqual(observed.value, 19)
                        self.assertEqual(observed.arguments[1], b"O"*24)
                        actual.append("denied")
                self.assertEqual(actual, expected)
                valid = frame(*cases[0])
                for output, scratch, status in (
                    (out[:32], work, 2), (out, work[:140799], 2),
                    (out, work, 1),
                ):
                    query = valid if status == 2 else valid[:-1]
                    refusal = prep.call("f0", [query, output, scratch]).require_returned()
                    self.assertEqual(refusal.value, status)
                    self.assertEqual(refusal.arguments[1], output)
                print(json.dumps({"backend": backend, "prep_sha256": prep.artifact_sha256,
                                  "paired_sha256": pair.artifact_sha256, "original_source": combined,
                                  "original_compared": len(cases), "abi_controls": 3},
                                 sort_keys=True), flush=True)
