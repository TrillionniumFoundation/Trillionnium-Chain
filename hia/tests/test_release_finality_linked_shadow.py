"""One real linked call; both native phases private, no Rust production hook."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from hia.platform.release_finality_shadow.build import ENTRY, LinkedShadow
from hia.tests.test_release_finality_bindings import COMMITTEE, CONTEXT
from hia.tests.test_release_finality_node_public import build_public_probe
from hia.tests.test_release_finality_raw_pipeline import canonical
from hia.tests.test_release_finality_raw_prepare import frame
from hia.tests.test_release_finality_vote_transcript import FIXTURE


class ReleaseFinalityLinkedShadowTests(unittest.TestCase):
    def test_linked_native_stages_match_locked_node(self):
        bundle, committee, context = [p.read_bytes() for p in (FIXTURE, COMMITTEE, CONTEXT)]
        changed = json.loads(bundle)
        sig = bytearray.fromhex(changed["commit"]["votes"][-1]["signature"])
        sig[-1] ^= 128
        changed["commit"]["votes"][-1]["signature"] = sig.hex()
        triples = [
            (bundle, committee, context),
            (canonical(changed), committee, context),
            (bundle, committee, canonical({**json.loads(context), "parent": "ff"*32})),
            (bundle, b" "+committee, context),
            (bundle+b"\n", committee, context),
        ]
        expected = []
        with tempfile.TemporaryDirectory(prefix="trnm-linked-finality-oracle-") as tmp:
            root = Path(tmp)
            probe, env, original = build_public_probe(root)
            paths = [root / f"arg-{i}.json" for i in range(3)]
            for triple in triples:
                for path, value in zip(paths, triple):
                    path.write_bytes(value)
                got = subprocess.run([str(probe), *map(str, paths)], env=env,
                                     timeout=30, capture_output=True, check=False)
                self.assertEqual(got.returncode, 0 if len(expected) == 0 else 21)
                expected.append(got.stdout)
        self.assertEqual(len(expected[0]), 402)
        self.assertEqual(expected[1:], [b""]*4)

        sample = frame(*triples[0])
        guard = b"G"*410
        queries = [([frame(*triple), guard], accepted) for triple, accepted in zip(triples, expected)]
        queries += [([sample, guard[:401]], b""), ([sample[:-1], guard], b""),
                    ([b"RLF2P001"+sample[8:], guard], b""),
                    ([sample, guard], expected[0])]
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), LinkedShadow(backend) as linked:
                self.assertEqual(linked.receipt["exports"], [ENTRY])
                self.assertFalse(linked.receipt["production_authority"])
                names = {data["symbol"] for data in linked.receipt["units"].values()}
                self.assertEqual(len(names), 2)
                self.assertLessEqual(names, set(linked.receipt["bridge_symbols"]["undefined"]))
                self.assertTrue(names.isdisjoint(linked.receipt["dynamic"]["unresolved_imports"]))
                emitted = linked.call_many([(ENTRY, p) for p, _ in queries])
                for (args, accepted), call in zip(queries, emitted, strict=True):
                    call.require_returned()
                    self.assertEqual(call.arguments[0], args[0])
                    self.assertEqual(call.value == 0, bool(accepted))
                    self.assertEqual(call.arguments[1], accepted+args[1][len(accepted):])
                print(json.dumps({"backend": backend, "elf_sha256": linked.artifact_sha256,
                                  "facts_sha256": hashlib.sha256(expected[0]).hexdigest(),
                                  "original_node_sha256": original, "denied": 7,
                                  "dynamic": linked.receipt["dynamic"]}, sort_keys=True), flush=True)
