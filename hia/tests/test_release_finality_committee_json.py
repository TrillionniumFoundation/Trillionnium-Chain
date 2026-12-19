"""Original canonical JSON committee input through all three native stages."""
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bindings import COMMITTEE, CONTEXT
from hia.tests.test_release_finality_vote_transcript import ROOT, ORIGINAL, LOCK, build_original, run, sha

DIR = ROOT / "hia/src/consensus"
PARSER = DIR / "release_finality_committee_json.hepta"
KEYS = DIR / "release_finality_committee_keys.hepta"
IDENTITY = DIR / "release_finality_committee_identity.hepta"
ADAPTER = b"""
fn main() -> std::io::Result<()> {
    use std::io::BufRead as _;
    for line in std::io::stdin().lock().lines() {
        let raw = hex::decode(line?).unwrap();
        match verify_certificate(b"{}", &raw, b"{}") {
            Err(VerificationError::Shape) => {
                let typed = load(&raw).unwrap();
                if shape(&typed, "schema genesis epoch members fault_bound quorum").is_ok() {
                    println!("ok {}", hex::encode(identity(&typed).unwrap()));
                } else {
                    println!("denied");
                }
            }
            Err(_) => println!("denied"),
            Ok(_) => panic!("Unexpected phase success"),
        }
    }
    Ok(())
}
"""


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("ascii")


class ReleaseFinalityCommitteeJsonTests(unittest.TestCase):
    def test_original_raw_committee_through_typed_native_stages(self):
        fixture_bytes = COMMITTEE.read_bytes()
        m = json.loads(fixture_bytes)
        accepted = [fixture_bytes]
        accepted += [canonical({**m, "epoch": e}) for e in (1, 9, 10, 99, 100, 2**63-1)]
        accepted += [canonical({**m, "epoch": 0, "fault_bound": 0, "quorum": 1,
                                "members": [m["members"][0]], "genesis": "00"*32})]
        bad_syntax = [
            b"", fixture_bytes[:-1], fixture_bytes+b"\n", b" "+fixture_bytes,
            fixture_bytes.replace(b'"epoch":0', b'"epoch": 0'),
            fixture_bytes.replace(b'"epoch":0', b'"epoch":0,"epoch":0'),
            fixture_bytes.replace(b'"epoch":0', b'"epo\\u0063h":0'),
            fixture_bytes.replace(b'"epoch":0', b'"epoch":00'),
            fixture_bytes.replace(b'"epoch":0', b'"epoch":-0'),
            fixture_bytes.replace(b'"epoch":0', b'"epoch":0e0'),
            fixture_bytes.replace(b'"epoch":0', b'"epoch":0.0'),
            fixture_bytes.replace(b'"epoch":0', b'"epoch":9223372036854775808'),
            fixture_bytes.replace(b'"epoch":0', b'"epoch":99999999999999999999999999999'),
            fixture_bytes.replace(b'"trnm-release-committee-v2"', b'"other"'),
            fixture_bytes.replace(b'"epoch":0', b'"epoch":0,"extra":0'),
            canonical({k: v for k, v in m.items() if k != "quorum"}),
            canonical({**m, "members": []}),
            canonical({**m, "members": ["00"*32]*33}),
            canonical({**m, "genesis": "FF"*32}),
            canonical({**m, "genesis": "a"*63}),
            fixture_bytes.replace(b'"epoch":0,"fault_bound":1', b'"fault_bound":1,"epoch":0'),
        ]
        downstream = [
            canonical({**m, "members": m["members"][::-1]}),
            canonical({**m, "members": ["00"*32, *m["members"][1:]]}),
            canonical({**m, "quorum": 1}),
            canonical({**m, "quorum": 0}),
        ]
        original_paths = ORIGINAL, LOCK, COMMITTEE, CONTEXT
        before = tuple(map(sha, original_paths))
        all_rows = accepted + bad_syntax + downstream
        with tempfile.TemporaryDirectory(prefix="trnm-raw-committee-") as tmp:
            root = Path(tmp)
            adapter = root / "verify.rs"
            adapter.write_bytes(ADAPTER)
            oracle, env, source_id, deps = build_original(root, reference=adapter)
            original = run([str(oracle)], env=env, timeout=30,
                           stdin="".join(row.hex()+"\n" for row in all_rows))
            self.assertFalse(original.stderr)
            expected = original.stdout.splitlines()
            self.assertTrue(all(x.startswith("ok ") for x in expected[:len(accepted)]))
            self.assertEqual(expected[len(accepted):], ["denied"]*(len(bad_syntax)+len(downstream)))
            self.assertEqual(expected[0], "ok " + json.loads(CONTEXT.read_bytes())["committee"])
        self.assertEqual(before, tuple(map(sha, original_paths)))
        for backend in ("selfhost", "direct"):
            with (
                self.subTest(backend=backend),
                NativeModule(PARSER, byte_exports=("f0",), backend=backend) as parser,
                NativeModule(KEYS, byte_exports=("f0",), backend=backend) as keys,
                NativeModule(IDENTITY, byte_exports=("f0",), backend=backend) as identity,
            ):
                out, scratch = b"O" * 1100, b"S" * 1088 + b"Z" * 13
                requests = [("f0", [row, out, scratch]) for row in all_rows]
                observations = parser.call_many(requests)
                for idx, (row, outcome) in enumerate(zip(all_rows, observations, strict=True)):
                    outcome.require_returned()
                    self.assertEqual(outcome.arguments[0], row)
                    self.assertEqual(outcome.arguments[2][1088:], scratch[1088:])
                    if len(accepted) <= idx < len(accepted) + len(bad_syntax):
                        self.assertEqual(outcome.value, 1, row)
                        self.assertEqual(outcome.arguments[1], out)
                        continue
                    self.assertEqual(outcome.value, 0, row)
                    b = outcome.arguments[1]
                    width, = struct.unpack("<Q", b[:8])
                    typed = b[8:8 + width]
                    self.assertEqual(len(typed), width)
                    self.assertEqual(b[8 + width:], out[8 + width:])
                    key_result = keys.call("f0", [typed[64:], b"", bytes(140800)]).require_returned()
                    if key_result.value:
                        self.assertEqual(expected[idx], "denied")
                        continue
                    digest = identity.call("f0", [typed, b"O"*32, bytes(4096)]).require_returned()
                    actual = "ok " + digest.arguments[1].hex() if digest.value == 0 else "denied"
                    self.assertEqual(actual, expected[idx], row)
                for short_o, short_w in ((bytes(8), scratch), (out, scratch[:1087])):
                    refusal = parser.call("f0", [fixture_bytes, short_o, short_w]).require_returned()
                    self.assertEqual(refusal.value, 2)
                    self.assertEqual(refusal.arguments[1], short_o)
                print(json.dumps({
                    "backend": backend, "parser_sha256": parser.artifact_sha256,
                    "original_cases": len(all_rows), "rust_oracle_source_sha256": source_id,
                    "rust_dependencies": deps, "rust_stdout_sha256":
                    hashlib.sha256(original.stdout.encode()).hexdigest(),
                }, sort_keys=True), flush=True)
