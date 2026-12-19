"""Actual load witness + conservative semantic classifier versus locked Node."""
from contextlib import ExitStack
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bindings import COMMITTEE, CONTEXT
from hia.tests.test_release_finality_load_precedence import SOURCE as LOAD
from hia.tests.test_release_finality_node_public import build_public_probe
from hia.tests.test_release_finality_raw_pipeline import canonical
from hia.tests.test_release_finality_raw_prepare import frame
from hia.tests.test_release_finality_vote_transcript import ROOT, FIXTURE

SOURCE = ROOT / "hia/src/consensus/release_finality_semantic_refusal.hepta"
PREFIX, UNKNOWN, REJECT_COMMITTEE, REJECT_CONTEXT, REJECT_STATEMENT = 0, 3, 10, 11, 12


class ReleaseFinalitySemanticRefusalTests(unittest.TestCase):
    def test_original_classification_after_actual_raw_load_on_identical_frame(self):
        b, m, c = [p.read_bytes() for p in (FIXTURE, COMMITTEE, CONTEXT)]
        bundle, members, context = map(json.loads, (b,m,c))
        def edit_statement(**kwargs):
            return canonical({**bundle, "statement": {**bundle["statement"], **kwargs}})
        def edit_context(**kwargs):
            return canonical({**context, **kwargs})
        def edit_committee(**kwargs):
            return canonical({**members, **kwargs})

        wrong_subject = edit_statement(context="ee"*32)
        stale_context = edit_context(parent="ee"*32)
        wrong_quorum = edit_committee(quorum=1)
        weak = sorted(["01"+"00"*31, *members["members"][1:]])
        bad_sig = json.loads(b)
        sig = bytearray.fromhex(bad_sig["commit"]["votes"][0]["signature"])
        sig[-1] ^= 128
        bad_sig["commit"]["votes"][0]["signature"] = sig.hex()
        cases = [
            ((b,m,c), 0, PREFIX, "Verified"),
            ((wrong_subject,m,c), 0, REJECT_STATEMENT, "Statement"),
            ((b,m,stale_context), 0, REJECT_CONTEXT, "Context"),
            ((b,m,edit_context(genesis="ee"*32)), 0, REJECT_CONTEXT, "Context"),
            ((b,m,edit_context(committee="ee"*32)), 0, REJECT_CONTEXT, "Context"),
            ((b,m,edit_context(epoch=1)), 0, REJECT_CONTEXT, "Context"),
            ((wrong_subject,m,stale_context), 0, REJECT_CONTEXT, "Context"),
            ((wrong_subject,wrong_quorum,stale_context), 0, REJECT_COMMITTEE, "Committee"),
            ((b,edit_committee(members=weak),c), 0, REJECT_COMMITTEE, "Committee"),
            ((b,edit_committee(members=members["members"][::-1]),c), 0, REJECT_COMMITTEE, "Committee"),
            ((b,edit_committee(quorum=0),c), 0, UNKNOWN, "Integer"),
            ((b,edit_committee(schema="unrecognized"),c), 0, UNKNOWN, "Committee"),
            ((edit_statement(context="broken"),m,c), 0, UNKNOWN, "Digest"),
            ((edit_statement(retention_height=0),m,c), 0, UNKNOWN, "Integer"),
            ((b,canonical({**members,"other":0}),c), 0, UNKNOWN, "Shape"),
            ((edit_statement(context="bad"),m,stale_context), 0, UNKNOWN, "Context"),
            ((canonical(bad_sig),m,c), 0, PREFIX, "Signature"),
            ((wrong_subject,wrong_quorum,c+b"\n"), 2, None, "Canonical"),
            ((wrong_subject+b" ",wrong_quorum,c), 2, None, "Canonical"),
        ]
        with tempfile.TemporaryDirectory(prefix="trnm-native-semantic-refusal-") as tmp:
            root = Path(tmp)
            probe, env, original = build_public_probe(root)
            paths = [root / f"arg-{i}.json" for i in range(3)]
            for triple, _, _, classified in cases:
                for path, value in zip(paths, triple):
                    path.write_bytes(value)
                got = subprocess.run([str(probe), *map(str, paths)], env=env,
                                     timeout=30, capture_output=True, check=False)
                self.assertIn(got.returncode, (0,21))
                self.assertEqual("Verified" if got.returncode == 0 else got.stderr.decode().strip(),
                                 classified)

        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), ExitStack() as stack:
                load, semantic = [stack.enter_context(NativeModule(
                    path, backend=backend, byte_exports=("f0",)
                )) for path in (LOAD, SOURCE)]
                queries = [(frame(*triple), first, second, rust) for triple, first, second, rust in cases]
                load_calls = load.call_many([("f0", [data,b"O",b"W"*8192]) for data,_,_,_ in queries])
                ready = []
                for query, result in zip(queries, load_calls, strict=True):
                    data, first, _second, rust = query
                    result.require_returned()
                    self.assertEqual(result.value, first, rust)
                    self.assertEqual(result.arguments[:2], [data,b"O"])
                    if result.value == 0:
                        ready.append(query)
                scratch = b"W"*140800+b"Z"*8
                outputs = semantic.call_many(
                    [("f0", [data,b"O",scratch]) for data,_,_,_ in ready], timeout=40)
                for (data, _, second, rust), result in zip(ready, outputs, strict=True):
                    result.require_returned()
                    self.assertEqual(result.value, second, rust)
                    self.assertEqual(result.arguments[:2], [data,b"O"])
                    self.assertEqual(result.arguments[2][140800:], b"Z"*8)
                for data, work in ((queries[0][0][:-1], scratch), (queries[0][0], scratch[:140799])):
                    result = semantic.call("f0", [data,b"O",work]).require_returned()
                    self.assertEqual(result.value, UNKNOWN)
                    self.assertEqual(result.arguments, [data,b"O",work])
                print(json.dumps({"backend": backend, "artifact_sha256": semantic.artifact_sha256,
                                  "load_artifact_sha256": load.artifact_sha256, "original_node": original,
                                  "original_cases": len(cases), "classified": len(ready)},
                                 sort_keys=True), flush=True)
