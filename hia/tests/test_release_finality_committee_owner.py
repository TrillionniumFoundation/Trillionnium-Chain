"""Verify raw committee admission in one linked native entry point."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bindings import COMMITTEE, CONTEXT
from hia.tests.test_release_finality_committee_json import ADAPTER, canonical
from hia.tests.test_release_finality_vote_transcript import ROOT, ORIGINAL, LOCK, build_original, run, sha

OWNER = ROOT / "hia/src/consensus/release_finality_committee_owner.hepta"


class ReleaseFinalityCommitteeOwnerTests(unittest.TestCase):
    def test_one_native_call_matches_original_raw_committee_admission(self):
        raw = COMMITTEE.read_bytes()
        committee = json.loads(raw)
        cases = [raw]
        for epoch in (1, 9, 10, 2**63-1):
            cases.append(canonical({**committee, "epoch": epoch}))
        for bad in (
            {"quorum": 0}, {"quorum": 1}, {"epoch": 2**63},
            {"genesis": "AB"*32}, {"schema": "other"},
            {"members": []}, {"members": committee["members"] * 9},
            {"members": committee["members"][::-1]},
            {"members": [committee["members"][0]] * 4},
            {"members": ["00"*32, *committee["members"][1:]]},
            {"fault_bound": 4}, {"fault_bound": 2**63},
        ):
            cases.append(canonical({**committee, **bad}))
        cases += [raw[:-1], raw+b"\n", b" "+raw,
                  raw.replace(b'"epoch":0', b'"epo\\u0063h":0'),
                  raw.replace(b'"epoch":0', b'"epoch":0,"epoch":0'),
                  raw.replace(b'"fault_bound":1', b'"fault_bound":01')]
        paths = ORIGINAL, LOCK, COMMITTEE, CONTEXT
        pinned = tuple(map(sha, paths))
        with tempfile.TemporaryDirectory(prefix="trnm-native-committee-owner-") as tmp:
            root = Path(tmp)
            adapter = root / "verify.rs"
            adapter.write_bytes(ADAPTER)
            oracle, env, combined, libs = build_original(root, reference=adapter)
            result = run([str(oracle)], env=env, timeout=30,
                         stdin="".join(row.hex()+"\n" for row in cases))
            self.assertFalse(result.stderr)
            expected = result.stdout.splitlines()
            self.assertEqual(len(expected), len(cases))
            self.assertEqual(expected[0], "ok " + json.loads(CONTEXT.read_bytes())["committee"])
            self.assertTrue(all(x.startswith("ok ") for x in expected[:5]))
            self.assertEqual(expected[5:], ["denied"]*(len(cases)-5))
        self.assertEqual(tuple(map(sha, paths)), pinned)
        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), NativeModule(
                OWNER, byte_exports=("f0",), backend=backend
            ) as native:
                out, work = b"O"*47, b"W"*140800 + b"Z"*13
                for start in range(0, len(cases), 10):
                    datum = cases[start:start+10]
                    observed = native.call_many([("f0", [row, out, work]) for row in datum])
                    for row, actual, wanted in zip(
                        datum, observed, expected[start:start+10], strict=True
                    ):
                        actual.require_returned()
                        self.assertEqual(actual.arguments[0], row)
                        self.assertEqual(actual.arguments[2][140800:], work[140800:])
                        if wanted.startswith("ok "):
                            self.assertEqual(actual.value, 0)
                            self.assertEqual(actual.arguments[1], bytes.fromhex(wanted[3:])+out[32:])
                        else:
                            self.assertIn(actual.value, (1, 16, 17))
                            self.assertEqual(actual.arguments[1], out)
                for o, w in ((out[:31], work), (out, work[:140799])):
                    refusal = native.call("f0", [raw, o, w]).require_returned()
                    self.assertEqual(refusal.value, 2)
                    self.assertEqual(refusal.arguments, [raw, o, w])
                print(json.dumps({
                    "backend": backend, "native_artifact_sha256": native.artifact_sha256,
                    "original_cases": len(cases), "abi_controls": 2,
                    "original_source": combined, "original_dependencies": libs,
                    "oracle_stdout_sha256": hashlib.sha256(result.stdout.encode()).hexdigest(),
                }, sort_keys=True), flush=True)
