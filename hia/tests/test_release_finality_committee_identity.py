"""Compare typed committee admission and canonical identity to retained Rust."""
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bindings import COMMITTEE, CONTEXT
from hia.tests.test_release_finality_vote_transcript import ROOT, ORIGINAL, LOCK, build_original, run, sha

SOURCE = ROOT / "hia/src/consensus/release_finality_committee_identity.hepta"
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
        let word = |i: usize| u64::from_le_bytes(raw[i..i+8].try_into().unwrap());
        let members: Vec<_> = raw[64..].chunks_exact(32).map(hex::encode).collect();
        let m = serde_json::json!({
            "epoch": word(8), "fault_bound": word(16), "quorum": word(24),
            "genesis": hex::encode(&raw[32..64]), "members": members,
            "schema": "trnm-release-committee-v2"
        });
        // Context shape is first downstream of fully admitted committee.
        match verify_certificate(b"{}", &canonical(&m).unwrap(), b"{}") {
            Err(VerificationError::Shape) => println!("0 {}", hex::encode(identity(&m).unwrap())),
            Err(VerificationError::Integer) => println!("16"),
            Err(VerificationError::Committee) => println!("17"),
            other => panic!("Unexpected original committee result: {other:?}"),
        }
    }
    Ok(())
}
"""


def frame(epoch, faults, quorum, genesis, keys):
    return (b"RLFI0001" + struct.pack("<QQQ", epoch, faults, quorum)
            + bytes.fromhex(genesis) + b"".join(bytes.fromhex(key) for key in keys))


class ReleaseFinalityCommitteeIdentityTests(unittest.TestCase):
    def test_original_committee_identity_and_native_emitters(self):
        sources = ORIGINAL, LOCK, COMMITTEE, CONTEXT
        pinned = tuple(map(sha, sources))
        fixture = json.loads(COMMITTEE.read_bytes())
        genesis = fixture["genesis"]
        sample = frame(fixture["epoch"], fixture["fault_bound"], fixture["quorum"],
                       genesis, fixture["members"])
        samples = [sample]
        with tempfile.TemporaryDirectory(prefix="trnm-release-committee-id-") as tmp:
            root = Path(tmp)
            adapter = root / "committee_reference.rs"
            adapter.write_bytes(ADAPTER)
            oracle, env, combined, libs = build_original(root, reference=adapter)
            keys = sorted(run([str(oracle), "--keys"], env=env, timeout=20).stdout.splitlines())
            self.assertEqual(len(set(keys)), 33)
            for n in range(33):
                for f, q in ((0, n), (0, n + 1), (0, 0), (n // 3, n - n // 3),
                             (n // 3, (n + n // 3) // 2 + 1), (2**63, 1),
                             (0, 2**63), (0, 1)):
                    samples.append(frame(0, f, q, genesis, keys[:n]))
            for epoch in (9, 10, 99, 100, 2**63-1, 2**63, 2**64-1):
                samples.append(frame(epoch, 10, 22, ("a5" * 32), keys[:32]))
            samples.extend(frame(0, 1, 3, genesis, roster) for roster in (
                keys[:4][::-1], [keys[0], keys[1], keys[1], keys[3]],
            ))
            result = run([str(oracle)], env=env, timeout=30,
                         stdin="".join(x.hex() + "\n" for x in samples))
            self.assertFalse(result.stderr)
            expected = []
            for line in result.stdout.splitlines():
                parts = line.split()
                code = int(parts[0])
                expected.append((code, bytes.fromhex(parts[1]) if code == 0 else b""))
            self.assertEqual(len(expected), len(samples))
            self.assertEqual({code for code, _ in expected}, {0, 16, 17})
            self.assertEqual(expected[0], (0, bytes.fromhex(json.loads(CONTEXT.read_bytes())["committee"])))
            print(json.dumps({"original_sha256": pinned[0], "cargo_lock_sha256": pinned[1],
                              "combined_sha256": combined, "dependency_artifact_sha256": libs,
                              "oracle_output": hashlib.sha256(result.stdout.encode()).hexdigest()},
                             sort_keys=True), flush=True)
        self.assertEqual(tuple(map(sha, sources)), pinned)
        out, scratch = b"O" * 41, b"S" * 4096 + b"Z" * 19
        cases = [(x, out, scratch, code, data) for x, (code, data)
                 in zip(samples, expected, strict=True)]
        controls = [(x, out, scratch, 1, b"") for x in (
            b"", sample[:-1], sample + b"x", b"x" + sample[1:],
            frame(0, 0, 33, genesis, keys),
        )] + [
            (sample, out[:31], scratch, 2, b""),
            (sample, out, scratch[:4095], 2, b""),
            (sample, out[:32], scratch[:4096], *expected[0]),
        ]
        cases += controls
        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), NativeModule(
                SOURCE, byte_exports=("f0",), backend=backend
            ) as native:
                for i in range(0, len(cases), 48):
                    batch = cases[i:i + 48]
                    got = native.call_many([("f0", [r, o, w]) for r, o, w, _, _ in batch])
                    for response, (r, o, w, code, data) in zip(got, batch, strict=True):
                        self.assertEqual(response.require_returned().value, code)
                        self.assertEqual(response.arguments[:2], [r, data + o[len(data):]])
                        self.assertEqual(response.arguments[2][4096:], w[4096:])
                        if code:
                            self.assertEqual(response.arguments[2], w)
                print(json.dumps({"backend": backend, "artifact_sha256": native.artifact_sha256,
                                  "original_compared": len(samples), "abi_controls": len(controls)},
                                 sort_keys=True), flush=True)
