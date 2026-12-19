"""Orchestrate actual emitted typed stages without substituting any verdict."""
import copy
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bindings import (
    SOURCE as BINDINGS, COMMITTEE, CONTEXT, SCRATCH as BINDINGS_SCRATCH,
    frame as binding_frame,
)
from hia.tests.test_release_finality_certificate import (
    SOURCE as CERTIFICATE, SCRATCH as CERTIFICATE_SCRATCH,
    frame as certificate_frame,
)
from hia.tests.test_release_finality_vote_transcript import (
    FIXTURE, ORIGINAL, LOCK, build_original, run, sha,
)


ORIGINAL_ORCHESTRATION_ADAPTER = b"""// Test-only source appended to unchanged retained Rust.
fn main() -> std::io::Result<()> {
    let mut paths = std::env::args().skip(1);
    let committee = std::fs::read(paths.next().unwrap())?;
    let context = std::fs::read(paths.next().unwrap())?;
    for path in paths {
        let bundle = std::fs::read(path)?;
        match verify_certificate(&bundle, &committee, &context) {
            Ok(value) => {
                assert!(value.finality_certificate_valid());
                assert!(!value.production_activation());
                assert!(!value.model_quality_accepted());
                assert!(!value.long_term_availability_accepted());
                assert!(!value.hepta_final_use());
                let (availability_count, commit_count) = value.signer_counts();
                println!("ok {} {} {} {}", hex::encode(value.value()),
                    value.commit_view(), availability_count, commit_count);
            }
            Err(VerificationError::Signature) => println!("signature"),
            other => panic!("Unexpected original finality response: {other:?}"),
        }
    }
    Ok(())
}
"""


class ReleaseFinalityNativeOrchestrationTests(unittest.TestCase):
    def test_original_signed_bundle_joined_from_actual_native_bindings_and_phase_results(self):
        frozen_paths = (FIXTURE, COMMITTEE, CONTEXT, ORIGINAL, LOCK)
        frozen_ids = tuple(map(sha, frozen_paths))
        committee, context, fixture = (
            json.loads(path.read_bytes()) for path in (COMMITTEE, CONTEXT, FIXTURE)
        )
        corrupted = copy.deepcopy(fixture)
        signature = bytearray.fromhex(corrupted["commit"]["votes"][-1]["signature"])
        signature[-1] ^= 128
        corrupted["commit"]["votes"][-1]["signature"] = signature.hex()
        with tempfile.TemporaryDirectory(prefix="trnm-release-finality-native-sequence-") as tmp:
            root = Path(tmp)
            helper = root / "orchestration_reference.rs"
            helper.write_bytes(ORIGINAL_ORCHESTRATION_ADAPTER)
            tampered = root / "bad-commit.json"
            # Merely marshal JSON for the original Rust reader. Native inputs
            # use immutable typed frames and internally derived C/S identities.
            tampered.write_bytes(json.dumps(
                corrupted, sort_keys=True, separators=(",", ":")
            ).encode("ascii"))
            oracle, env, combined, libraries = build_original(root, reference=helper)
            ret = run([str(oracle), str(COMMITTEE), str(CONTEXT), str(FIXTURE), str(tampered)],
                      env=env, timeout=30)
            self.assertFalse(ret.stderr)
            accepted, denied = ret.stdout.splitlines()
            status, statement_id, view, avail_count, commit_count = accepted.split()
            self.assertEqual((status, denied), ("ok", "signature"))
            original = int(view), int(avail_count), int(commit_count)
            print(json.dumps({
                "original_source_sha256": frozen_ids[3], "cargo_lock_sha256": frozen_ids[4],
                "bundle_fixture_sha256": frozen_ids[0], "committee_fixture_sha256": frozen_ids[1],
                "context_fixture_sha256": frozen_ids[2], "combined_source_sha256": combined,
                "dependency_artifact_sha256": libraries,
                "oracle_stdout_sha256": hashlib.sha256(ret.stdout.encode()).hexdigest(),
            }, sort_keys=True), flush=True)

        self.assertEqual(frozen_ids, tuple(map(sha, frozen_paths)))
        bound_request = binding_frame(committee, context, fixture["context"], fixture["statement"])
        key_roster, quorum = committee["members"], committee["quorum"]
        transcript_witnesses = []
        for backend in ("selfhost", "direct"):
            with (
                self.subTest(backend=backend),
                NativeModule(BINDINGS, byte_exports=("f0",), backend=backend) as bindings,
                NativeModule(CERTIFICATE, byte_exports=("f0",), backend=backend) as cert,
            ):
                bound = bindings.call("f0", [
                    bound_request, bytes(64), bytes(BINDINGS_SCRATCH),
                ]).require_returned()
                self.assertEqual(bound.value, 0)
                derived = bound.arguments[1]
                # Never replace these with the precomputed IDs carried in the
                # wire fixture. They are exactly the emitted stage's output.
                context_native, statement_native = derived[:32].hex(), derived[32:].hex()
                self.assertEqual(statement_native, statement_id)
                self.assertEqual(context_native, fixture["statement"]["context"])
                transcript_witnesses.append(derived)

                case_phases = [(fixture, "availability", 0),
                               (fixture, "commit", 0),
                               (corrupted, "availability", 0),
                               (corrupted, "commit", 19)]
                requests = []
                output_canary = b"P" * 23
                for bundle, phase, _ in case_phases:
                    payload = bundle[phase]
                    data = certificate_frame(
                        payload["body"], payload["votes"], key_roster, quorum,
                        expected_phase=phase, context=context_native, value=statement_native,
                    )
                    requests.append(("f0", [data, output_canary, bytes(CERTIFICATE_SCRATCH)]))
                observations = cert.call_many(requests, timeout=45)
                self.assertEqual(
                    [ob.require_returned().value for ob in observations],
                    [status for _, _, status in case_phases],
                )
                a, c, a_bad, c_bad = (ob.arguments[1] for ob in observations)
                self.assertEqual(a, struct.pack("<QQ", 0, original[1]) + output_canary[16:])
                self.assertEqual(c, struct.pack("<QQ", original[0], original[2]) + output_canary[16:])
                self.assertEqual(a_bad, a)
                self.assertEqual(c_bad, output_canary)
                print(json.dumps({
                    "backend": backend, "bindings_artifact_sha256": bindings.artifact_sha256,
                    "certificate_artifact_sha256": cert.artifact_sha256,
                    "native_identity_witness_sha256": hashlib.sha256(derived).hexdigest(),
                    "availability_signer_count": original[1], "commit_signer_count": original[2],
                    "tampered_commit_refused": True,
                }, sort_keys=True), flush=True)
        self.assertEqual(*transcript_witnesses)
