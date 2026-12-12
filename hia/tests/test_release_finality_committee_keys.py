"""Original strict key admission compared on complete typed rosters."""
import hashlib
import json
from pathlib import Path
import random
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bindings import COMMITTEE
from hia.tests.test_release_finality_vote_transcript import ROOT, ORIGINAL, LOCK, build_original, run, sha

SOURCE = ROOT / "hia/src/consensus/release_finality_committee_keys.hepta"
SCRATCH = 140800
ADAPTER = b"""
fn main() -> std::io::Result<()> {
    use std::io::BufRead as _;
    if std::env::args().nth(1).as_deref() == Some("--keys") {
        for i in 1..=33 {
            let key = trnm_crypto_primitives::signing_key_from_hex(&format!("{i:064x}")).unwrap();
            println!("{}", trnm_crypto_primitives::public_key_hex(&key));
        }
        return Ok(());
    }
    for line in std::io::stdin().lock().lines() {
        let raw = hex::decode(line?).unwrap();
        let members: Vec<_> = raw.chunks_exact(32).map(hex::encode).collect();
        let m = serde_json::json!({
            "epoch": 0, "fault_bound": 0, "quorum": members.len().max(1),
            "genesis": hex::encode([0u8; 32]), "members": members,
            "schema": "trnm-release-committee-v2"
        });
        match verify_certificate(b"{}", &canonical(&m).unwrap(), b"{}") {
            Err(VerificationError::Shape) => println!("0"),
            Err(VerificationError::Committee) => println!("17"),
            other => panic!("Unexpected original result: {other:?}"),
        }
    }
    Ok(())
}
"""


class ReleaseFinalityCommitteeKeysTests(unittest.TestCase):
    def test_original_full_roster_and_both_native_emitters(self):
        frozen = (ORIGINAL, LOCK, COMMITTEE)
        ids = tuple(map(sha, frozen))
        fixture = json.loads(COMMITTEE.read_bytes())
        baseline = bytes.fromhex("".join(fixture["members"]))
        with tempfile.TemporaryDirectory(prefix="trnm-release-committee-keys-") as tmp:
            root = Path(tmp)
            adapter = root / "keys.rs"
            adapter.write_bytes(ADAPTER)
            oracle, env, combined, deps = build_original(root, reference=adapter)
            keys = sorted(bytes.fromhex(line) for line in
                          run([str(oracle), "--keys"], env=env, timeout=20).stdout.splitlines())
            self.assertEqual(len(set(keys)), 33)
            samples = [baseline, b"", *[b"".join(keys[:count]) for count in (1, 2, 3, 8, 16, 31, 32, 33)]]
            samples += [keys[1] + keys[0], keys[0] * 2]
            p = (1 << 255) - 19
            invalid = [bytes(32), b"\x01" + bytes(31),
                       b"\x01" + bytes(30) + b"\x80",
                       p.to_bytes(32, "little"), (p | (1 << 255)).to_bytes(32, "little"),
                       b"\xff" * 32]
            samples += invalid
            samples += [b"".join(sorted(keys[:31] + [point])) for point in invalid]
            rng = random.Random(0x52434b31)
            samples += [rng.randbytes(32) for _ in range(40)]
            result = run([str(oracle)], env=env, timeout=30,
                         stdin="".join(x.hex() + "\n" for x in samples))
            self.assertFalse(result.stderr)
            expected = list(map(int, result.stdout.splitlines()))
            self.assertEqual(len(expected), len(samples))
            self.assertEqual(expected[:2], [0, 17])
            self.assertEqual(set(expected), {0, 17})
            print(json.dumps({"original_sha256": ids[0], "oracle_input_sha256": combined,
                              "dependencies": deps, "oracle_stdout_sha256":
                              hashlib.sha256(result.stdout.encode()).hexdigest()},
                             sort_keys=True), flush=True)
        self.assertEqual(ids, tuple(map(sha, frozen)))
        out, scratch = b"O"*13, b"S"*SCRATCH + b"Z"*11
        vectors = [(r, scratch, status, False) for r, status in zip(samples, expected, strict=True)]
        controls = [(b"x", scratch, 1, True), (baseline[:-1], scratch, 1, True),
                    (baseline, scratch[:SCRATCH-1], 2, True),
                    (baseline, scratch[:SCRATCH], 0, False)]
        vectors += controls
        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), NativeModule(
                SOURCE, byte_exports=("f0",), backend=backend
            ) as native:
                for start in range(0, len(vectors), 12):
                    cases = vectors[start:start+12]
                    observed = native.call_many([("f0", [r, out, w]) for r, w, _, _ in cases])
                    for got, (r, w, status, untouched) in zip(observed, cases, strict=True):
                        self.assertEqual(got.require_returned().value, status)
                        self.assertEqual(got.arguments[:2], [r, out])
                        self.assertEqual(got.arguments[2][SCRATCH:], w[SCRATCH:])
                        if untouched:
                            self.assertEqual(got.arguments[2], w)
                print(json.dumps({"backend": backend, "artifact_sha256": native.artifact_sha256,
                                  "original_compared": len(samples), "abi_controls": len(controls)},
                                 sort_keys=True), flush=True)
