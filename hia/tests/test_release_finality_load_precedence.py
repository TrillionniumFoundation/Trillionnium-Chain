"""Conservative ordered raw-load classification versus actual public Node API."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from hia.tests.native_support import MAX_SELFHOST_PRIVATE_INPUT, NativeModule
from hia.tests.test_release_finality_bindings import COMMITTEE, CONTEXT
from hia.tests.test_release_finality_node_public import build_public_probe
from hia.tests.test_release_finality_raw_prepare import frame
from hia.tests.test_release_finality_vote_transcript import ROOT, FIXTURE

SOURCE = ROOT / "hia/src/consensus/release_finality_load_precedence.hepta"
LIMIT = 2_097_152
OK, SIZE, CANONICAL, UNKNOWN = range(4)


class ReleaseFinalityLoadPrecedenceTests(unittest.TestCase):
    def test_actual_public_error_order_on_independent_raw_loans(self):
        b, m, c = [p.read_bytes() for p in (FIXTURE, COMMITTEE, CONTEXT)]
        large = b" "*LIMIT+b" "
        grows = b" ["+b"1e9,"*200_000+b"1e9]"
        short = [
            ((b,m,c), OK, "Verified"),
            ((b"{}", b"{}", b"{}"), OK, "Shape"),
            ((b"null", b"true", b'["a",9]'), OK, "Shape"),
            ((b"",m,c), CANONICAL, "Canonical"),
            ((b,m+b"\n",c), CANONICAL, "Canonical"),
            ((b,m,b"\t"+c), CANONICAL, "Canonical"),
            ((b'{"x":-1}',m,c), UNKNOWN, "Shape"),
            ((b'{"a":1.0}',m,c), UNKNOWN, "Shape"),
            ((b'{"a":1e+0}',m,c), UNKNOWN, "Canonical"),
            ((b'{"a":1000000000000000000}',m,c), UNKNOWN, "Shape"),
            ((b'{"a":"\\n"}',m,c), UNKNOWN, "Shape"),
            ((b'{"a":0,"a":0}',m,c), UNKNOWN, "Canonical"),
            ((b'{"a":0,}',m,c), UNKNOWN, "Canonical"),
            ((b"["*126+b"0"+b"]"*126,m,c), OK, "Shape"),
            ((b"["*127+b"0"+b"]"*127,m,c), OK, "Shape"),
            ((b"["*128+b"0"+b"]"*128,m,c), UNKNOWN, "Canonical"),
            ((b'["a",]',m,c), UNKNOWN, "Canonical"),
            ((b'{"z":0,"a":0}',m,c), UNKNOWN, "Canonical"),
        ]
        wide = [
            ((large,m,c), SIZE, "Size"),
            ((b,large,c), SIZE, "Size"),
            ((b,m,large), SIZE, "Size"),
            ((b" ",large,c), CANONICAL, "Canonical"),
            ((b,large,b" "+c), SIZE, "Size"),
            ((b,b" "+m,large), CANONICAL, "Canonical"),
            ((b"{}",large,c), SIZE, "Size"),
            ((large[:-1],m,c), CANONICAL, "Canonical"),
            ((b'{"x":-1}',large,c), UNKNOWN, "Size"),
            ((grows,m,c), UNKNOWN, "Size"),
        ]
        with tempfile.TemporaryDirectory(prefix="trnm-native-finality-load-") as tmp:
            root = Path(tmp)
            probe, env, original = build_public_probe(root)
            paths = [root / f"arg-{i}.json" for i in range(3)]
            for triple, _, original_status in short + wide:
                for path, value in zip(paths, triple):
                    path.write_bytes(value)
                got = subprocess.run([str(probe), *map(str, paths)], env=env,
                                     timeout=30, capture_output=True, check=False)
                observed = "Verified" if got.returncode == 0 else got.stderr.decode().strip()
                self.assertIn(got.returncode, (0,21))
                self.assertEqual(observed, original_status)

        for backend in ("direct", "selfhost"):
            extent = {"max_input_extent": MAX_SELFHOST_PRIVATE_INPUT} if backend == "selfhost" else {}
            common = short + (wide if extent else [])
            with self.subTest(backend=backend), NativeModule(
                SOURCE, backend=backend, byte_exports=("f0",), **extent
            ) as module:
                # Keep large boundary loans in separate child batches.
                for rows in (short, *([x] for x in common[len(short):])):
                    out = module.call_many([("f0", [frame(*t), b"O"*8, b"W"*8192+b"Z"*8]) for t, _, _ in rows])
                    for (triple, result, _), call in zip(rows, out, strict=True):
                        call.require_returned()
                        self.assertEqual(call.value, result, [part[:48] for part in triple])
                        self.assertEqual(call.arguments[:2], [frame(*triple), b"O"*8])
                        self.assertEqual(call.arguments[2][8192:], b"Z"*8)
                for malformed, scratch, result in (
                    (frame(b,m,c)[:-1], b"W"*8192, 4),
                    (frame(b,m,c), b"W"*8191, UNKNOWN),
                ):
                    got = module.call("f0", [malformed, b"O", scratch]).require_returned()
                    self.assertEqual(got.value, result)
                    self.assertEqual(got.arguments, [malformed, b"O", scratch])
                print(json.dumps({"backend": backend, "artifact_sha256": module.artifact_sha256,
                                  "original_library": original, "compared": len(common)},
                                 sort_keys=True), flush=True)
