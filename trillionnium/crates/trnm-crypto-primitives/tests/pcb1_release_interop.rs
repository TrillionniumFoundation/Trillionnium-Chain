#![cfg(feature = "pq-native-openssl")]
//! Offline PCB1 application interoperability. The reference observation
//! covers this public example only. It grants no publication or adoption.

use std::io::Write;
use std::path::Path;
use std::process::{Command, Stdio};

use openssl::pkey::PKey;
use serde_json::{json, Value};
use trnm_crypto_primitives::pq_auth::{PqNativeSigningKey, PqNativeVerifier};
use trnm_protocol::pq_frame::{ml_dsa_65_key_id_from_spki, PqFrameExpectation};
use zeroize::Zeroizing;

// Reuse the public two-Cell fixture from test_pq_cell_release.py. Neither
// private keys nor new signing logic cross this reference boundary.
const REFERENCE: &str = r#"
import json, os, sys
sys.path.insert(0, os.getcwd())
import pq_cell_release as pcb
from pq_envelope import make_unsigned, public_key_id

req = json.load(sys.stdin)
pem = tuple(x.encode("ascii") for x in req["public_pem"])
ids = tuple(public_key_id(p) for p in pem)
network, family, parent = bytes(range(32)), bytes(range(32, 64)), bytes(32)
base = b"shared immutable encoder weights - development fixture"
cells = {bytes([1])*32: b"cell one head weights v9",
         bytes([2])*32: b"cell two head weights v9"}
plan = bytes([0xC3])*48
if "frames" not in req:
    bundle = pcb.CellBundle(network, family, parent, 9, pcb.content_id(base), len(base),
        tuple(pcb.CellRef(i, 9, pcb.content_id(b), len(b)) for i,b in sorted(cells.items())))
    review = pcb._evaluation_payload(bundle, plan)
    release = pcb._release_payload(bundle, plan, tuple(sorted(ids[:2])))
    context = pcb._context(bundle)
    cases = []
    for purpose, index, payload in [(3,0,review), (3,1,review), (4,3,release)]:
        msg = make_unsigned(purpose=purpose, network=network, context=context,
            signer_key_id=ids[index], owner_generation=9, operation_sequence=7,
            expires_at=2000, payload=payload)
        cases.append([payload.hex(), msg.encode().hex()])
    print(json.dumps(dict(manifest=bundle.encode().hex(),
        manifest_id=pcb.manifest_id(bundle).hex(), context=context.hex(), cases=cases)))
else:
    a, b, release = map(bytes.fromhex, req["frames"])
    receipt = pcb.verify_release_research(bytes.fromhex(req["manifest"]),
        base_weights=base, cell_weights=cells, evaluation_plan_id=plan,
        release_public_pem=pem[3], release_frame=release,
        reviewer_frames=((pem[0], a), (pem[1], b)),
        trusted_release_key_id=ids[3], trusted_reviewer_ids=frozenset(ids[:3]),
        expected_network=network, expected_family=family, expected_parent=parent,
        expected_generation=9, expected_sequence=7, now=1999)
    print(json.dumps(dict(manifest_id=receipt.manifest_id.hex(),
        reviewers=[k.hex() for k in receipt.observed_reviewer_key_ids],
        objects=receipt.content_objects_checked)))
"#;

fn reference(request: Value) -> Value {
    let mut child = Command::new("python3")
        .args(["-I", "-B", "-c", REFERENCE])
        .current_dir(Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../formal/pon-nakamoto-v1"))
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()
        .unwrap();
    child
        .stdin
        .take()
        .unwrap()
        .write_all(request.to_string().as_bytes())
        .unwrap();
    let result = child.wait_with_output().unwrap();
    assert!(result.status.success());
    serde_json::from_slice(&result.stdout).unwrap()
}

#[test]
fn two_evaluation_receipts_and_model_release_read_back_as_one_pcb1() {
    // The last key is the release owner. The third reviewer does not sign.
    let keys = [7, 12, 19, 23].map(|byte| {
        let seed = Zeroizing::new([byte; 32]);
        let spki = PqNativeSigningKey::public_spki_from_seed(&seed);
        let id = ml_dsa_65_key_id_from_spki(&spki).unwrap();
        PqNativeSigningKey::from_owned_seed(seed, id).unwrap()
    });
    let public = keys.each_ref().map(|key| {
        let der = PKey::public_key_from_der(key.public_spki()).unwrap();
        String::from_utf8(der.public_key_to_pem().unwrap()).unwrap()
    });
    let input = reference(json!({"public_pem": public}));
    let decode = |v: &Value| hex::decode(v.as_str().unwrap()).unwrap();
    let manifest = decode(&input["manifest"]);
    assert_eq!(manifest.len(), 166 + 2 * 96);
    assert_eq!(&manifest[..5], b"PCB1\x01");
    let context: [u8; 32] = decode(&input["context"]).try_into().unwrap();
    let cases = input["cases"].as_array().unwrap();
    assert_eq!(cases.len(), 3);
    let mut frames = Vec::new();
    for (case, (purpose, index)) in cases.iter().zip([(3, 0_usize), (3, 1), (4, 3)]) {
        let key = &keys[index];
        let payload = decode(&case[0]);
        let message = decode(&case[1]);
        let expected = PqFrameExpectation {
            purpose,
            network: std::array::from_fn(|i| i as u8),
            owner_context: context,
            signer_key_id: key.public_key_id(),
            owner_generation: 9,
            operation_sequence: 7,
            expires_at: 2000,
            now: 1999,
            payload: &payload,
        };
        let frame = key.sign_statement(&message, &expected).unwrap();
        let verifier =
            PqNativeVerifier::from_pinned_spki(key.public_spki(), key.public_key_id()).unwrap();
        let observed = verifier.verify(&frame, &expected).unwrap();
        assert_eq!(observed.authenticated_statement(), message.as_slice());
        assert_eq!(*observed.signer_key_id(), key.public_key_id());
        frames.push(hex::encode(frame));
    }
    let result = reference(json!({
        "public_pem": public, "manifest": input["manifest"], "frames": frames,
    }));
    let mut reviewers = [keys[0].public_key_id(), keys[1].public_key_id()];
    reviewers.sort_unstable();
    assert_eq!(result["reviewers"], json!(reviewers.map(hex::encode)));
    assert_eq!(result["manifest_id"], input["manifest_id"]);
    assert_eq!(result["objects"], 3);
    println!(
        "PCB1_INTEROP {}",
        json!({
            "manifest_id": result["manifest_id"], "content_objects_checked": result["objects"],
            "purpose_ids": [3, 3, 4], "reviewers": reviewers.len(), "roster": 3,
            "research_only": true, "production_activation": false,
        })
    );
}
