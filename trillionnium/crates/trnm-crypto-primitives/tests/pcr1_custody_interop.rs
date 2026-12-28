#![cfg(all(unix, feature = "pq-native-openssl"))]
//! One public retrieval, then an identical retry after the journal reopens.
//! The resulting local observations confer no custody or payment authority.

use std::io::Write;
use std::path::Path;
use std::process::{Command, Stdio};

use openssl::pkey::PKey;
use serde_json::{json, Value};
use trnm_crypto_primitives::pq_auth::{PqNativeSigningKey, PqNativeVerifier};
use trnm_protocol::pq_frame::{ml_dsa_65_key_id_from_spki, PqFrameExpectation, TPQ1_SIGNED_BYTES};
use zeroize::Zeroizing;

// Rebuild the original test_pq_cell_custody.py fixture on both calls.
// The reader derives its expected catalog independently of the response.
const REFERENCE: &str = r#"
import json, os, sys, tempfile
from pathlib import Path
sys.path.insert(0, os.getcwd())
import pq_cell_custody as pc
from pq_envelope import make_unsigned, public_key_id

req = json.load(sys.stdin)
pem = req["public_pem"].encode("ascii")
provider = public_key_id(pem)
network, release = bytes(range(1, 33)), bytes(range(50, 98))
chunks = (b"a" * 32, b"b" * 32, b"c" * 17)
catalog = pc.catalog_from_chunks(network, release, 9, chunks, 32)
nonce, requester = bytes([1])*32, bytes([2])*32
challenge = pc.Challenge(network, pc.catalog_id(catalog), nonce, requester,
                         provider, 9, 7, 2, 100, 200)
if "packet" not in req:
    pc._check_challenge(catalog, challenge, 150)
    path = pc.chunk_proof(chunks, 2)
    leaf = pc.verify_chunk(catalog, 2, chunks[2], path)
    payload = pc._payload(catalog, challenge, leaf, path)
    context = pc._context(catalog, challenge)
    msg = make_unsigned(purpose=5, network=network, context=context,
        signer_key_id=provider, owner_generation=9, operation_sequence=7,
        expires_at=200, payload=payload)
    print(json.dumps(dict(catalog=catalog.encode().hex(), challenge=challenge.encode().hex(),
        path=b"".join(path).hex(), leaf=leaf.hex(), context=context.hex(),
        payload=payload.hex(), message=msg.encode().hex())))
else:
    c, q = bytes.fromhex(req["catalog"]), bytes.fromhex(req["challenge"])
    if pc.parse_catalog(c) != catalog or pc.parse_challenge(q) != challenge:
        raise ValueError("fixture readback")
    packet = bytes.fromhex(req["packet"])
    records = []
    with tempfile.TemporaryDirectory(prefix="pcr1-interop-") as directory:
        for _ in range(2):
            journal = pc.OfflineOneUseJournal(Path(directory) / "retrieval.sqlite")
            try:
                status, result = journal.record(packet, catalog_bytes=c, challenge_bytes=q,
                    provider_public_pem=pem, expected_release=release,
                    expected_catalog_digest=pc.catalog_id(catalog), expected_requester=requester,
                    expected_nonce=nonce, expected_provider_key_id=bytes.fromhex(req["pin"]), now=150)
                records.append([status, result.challenge_id.hex(), result.response_digest.hex(),
                                result.provider_key_id.hex(), result.chunk_leaf.hex()])
            finally:
                journal.close()
    print(json.dumps(records))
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
fn data_custody_signed_last_chunk_reads_back_after_journal_reopen() {
    let seed = Zeroizing::new([12; 32]);
    let spki = PqNativeSigningKey::public_spki_from_seed(&seed);
    let pin = ml_dsa_65_key_id_from_spki(&spki).unwrap();
    let key = PqNativeSigningKey::from_owned_seed(seed, pin).unwrap();
    let public = PKey::public_key_from_der(&spki).unwrap();
    let pem = String::from_utf8(public.public_key_to_pem().unwrap()).unwrap();
    let input = reference(json!({"public_pem": pem}));
    let decode = |v: &Value| hex::decode(v.as_str().unwrap()).unwrap();
    assert_eq!(decode(&input["catalog"]).len(), 157);
    assert_eq!(decode(&input["challenge"]).len(), 217);
    let payload = decode(&input["payload"]);
    let message = decode(&input["message"]);
    let expected = PqFrameExpectation {
        purpose: 5,
        network: std::array::from_fn(|i| i as u8 + 1),
        owner_context: decode(&input["context"]).try_into().unwrap(),
        signer_key_id: pin,
        owner_generation: 9,
        operation_sequence: 7,
        expires_at: 200,
        now: 150,
        payload: &payload,
    };
    let frame = key.sign_statement(&message, &expected).unwrap();
    let verifier = PqNativeVerifier::from_pinned_spki(&spki, pin).unwrap();
    let observed = verifier.verify(&frame, &expected).unwrap();
    assert_eq!(observed.authenticated_statement(), message.as_slice());
    assert_eq!(*observed.signer_key_id(), pin);

    // PCR1 contains the exact last 17 bytes and two 48-byte path entries.
    let path = decode(&input["path"]);
    assert_eq!(path.len(), 2 * 48);
    let mut packet = b"PCR1".to_vec();
    packet.extend_from_slice(&2_u32.to_be_bytes());
    packet.extend_from_slice(&17_u32.to_be_bytes());
    packet.extend_from_slice(&[b'c'; 17]);
    packet.push(2);
    packet.extend_from_slice(&path);
    packet.extend_from_slice(&frame);
    assert_eq!(packet.len(), 126 + TPQ1_SIGNED_BYTES);

    let records = reference(json!({
        "public_pem": pem, "pin": hex::encode(pin), "packet": hex::encode(&packet),
        "catalog": input["catalog"], "challenge": input["challenge"],
    }));
    let rows = records.as_array().unwrap();
    assert_eq!(rows.len(), 2);
    let first = rows[0].as_array().unwrap();
    let second = rows[1].as_array().unwrap();
    assert_eq!(first.len(), 5);
    assert_eq!(first[0], "FIRST_RECORD");
    assert_eq!(second[0], "ALREADY_RECORDED");
    assert_eq!(first[1..], second[1..]);
    assert_eq!(decode(&first[1]).len(), 48);
    assert_eq!(decode(&first[2]).len(), 48);
    assert_eq!(decode(&first[3]), pin);
    assert_eq!(first[4], input["leaf"]);
    println!(
        "PCR1_INTEROP {}",
        json!({
            "purpose": 5, "index": 2, "chunk_bytes": 17, "packet_bytes": packet.len(),
            "journal": [first[0], second[0]], "challenge_id": first[1],
            "response_digest": first[2], "leaf": first[4],
            "production_activation": false, "research_only": true,
        })
    );
}
