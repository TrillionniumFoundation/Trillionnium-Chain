//! A local pipe carries only the public fixture trust settings and an existing
//! signed registry anchor to a fresh process. This is a test adapter for the
//! fixed development profile, not a persisted format or a trust bootstrap.
use std::io::{Read, Write};
use std::path::Path;
use std::process::{Command, Stdio};

use codex_hepta_learning_artifacts::{
    ArtifactOwnerCurrentReaderV1, ArtifactOwnerTrustV1, ArtifactState, RegistryHeadWitnessV1,
    SignedCurrentArtifactHeadV1, TrustedArtifactSignerV1,
};
use codex_hepta_types::{Digest32, Generation, StableId};

const ROOT: &str = "PEN_READONLY_FIXTURE";

fn fixed_id(value: &str) -> StableId {
    StableId::new(value.to_owned()).unwrap()
}

fn anchor(trust: &ArtifactOwnerTrustV1, head: &SignedCurrentArtifactHeadV1) -> Vec<u8> {
    let [signer] = trust.head_signers.as_slice() else {
        panic!("one fixture signer")
    };
    let w = &head.witness;
    let mut data = Vec::new();
    data.extend_from_slice(&signer.verifying_key);
    for time in [
        signer.valid_from,
        signer.expires_at,
        w.generation.get(),
        w.issued_at,
        w.expires_at,
    ] {
        data.extend_from_slice(&time.to_le_bytes());
    }
    for digest in [
        &head.withdrawal_scope_digest,
        &head.binding,
        &w.head_digest,
        &w.predecessor_head_digest,
    ] {
        data.extend_from_slice(digest.as_array());
    }
    data.extend_from_slice(&head.signature);
    let (settings, pin) = decode(&data);
    assert_eq!(trust, &settings);
    assert_eq!(head, &pin);
    data
}

fn take<const N: usize>(bytes: &mut &[u8]) -> [u8; N] {
    let mut field = [0; N];
    bytes.read_exact(&mut field).unwrap();
    field
}

fn decode(mut bytes: &[u8]) -> (ArtifactOwnerTrustV1, SignedCurrentArtifactHeadV1) {
    let verifying_key = take(&mut bytes);
    let valid_from = u64::from_le_bytes(take(&mut bytes));
    let expires_at = u64::from_le_bytes(take(&mut bytes));
    let number = u64::from_le_bytes(take(&mut bytes));
    let issued = u64::from_le_bytes(take(&mut bytes));
    let expires = u64::from_le_bytes(take(&mut bytes));
    let scope = Digest32::from_array(take(&mut bytes));
    let binding = Digest32::from_array(take(&mut bytes));
    let head_digest = Digest32::from_array(take(&mut bytes));
    let predecessor_head_digest = Digest32::from_array(take(&mut bytes));
    let signature = take(&mut bytes);
    assert!(bytes.is_empty());
    let signer = TrustedArtifactSignerV1 {
        signer_id: fixed_id("source-test-publisher-key"),
        verifying_key,
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 1,
        valid_from,
        expires_at,
        revoked_at: None,
    };
    let trust = ArtifactOwnerTrustV1 {
        registry_id: fixed_id("source-test-artifacts"),
        withdrawal_scope_digest: scope,
        minimum_registry_generation: Generation::new(1).unwrap(),
        genesis_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: 1,
        writer_signers: vec![signer.clone()],
        head_signers: vec![signer.clone()],
    };
    let witness = RegistryHeadWitnessV1 {
        registry_id: trust.registry_id.clone(),
        generation: Generation::new(number).unwrap(),
        head_digest,
        predecessor_head_digest,
        authority_epoch: 1,
        signer_id: signer.signer_id,
        signing_key_digest: Digest32::of_bytes(&verifying_key),
        issued_at: issued,
        expires_at: expires,
    };
    (
        trust,
        SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: scope,
            binding,
            witness,
            signature,
        },
    )
}

pub fn observe(root: &Path, trust: &ArtifactOwnerTrustV1, head: &SignedCurrentArtifactHeadV1) {
    let data = anchor(trust, head);
    let mut child = Command::new(std::env::current_exe().unwrap())
        .env_clear()
        .env(ROOT, root)
        .args([
            "--exact",
            "reopen::check_registry",
            "--ignored",
            "--nocapture",
            "--test-threads=1",
        ])
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    assert_ne!(child.id(), std::process::id());
    child.stdin.take().unwrap().write_all(&data).unwrap();
    let result = child.wait_with_output().unwrap();
    assert!(
        result.status.success(),
        "reader failed: {}",
        String::from_utf8_lossy(&result.stderr)
    );
    let output = String::from_utf8(result.stdout).unwrap();
    assert!(output.contains("1 passed; 0 failed"));
    let generation = head.witness.generation.get();
    let (eligible, revoked) = match generation {
        4 => (4, 0),
        5 => (0, 4),
        _ => panic!("unexpected generation"),
    };
    let message = format!("OBSERVED generation={generation} eligible={eligible} revoked={revoked}");
    assert_eq!(output.matches(&message).count(), 1);
    println!("PROCESS_CHECK {message} pipe={}", data.len());
}

#[test]
#[ignore = "launched by the parent replay with a local fixture pipe"]
fn check_registry() {
    let root = std::env::var_os(ROOT).unwrap();
    assert!(std::env::vars_os().all(|(key, _)| key == ROOT));
    let mut data = Vec::new();
    std::io::stdin().take(265).read_to_end(&mut data).unwrap();
    assert_eq!(data.len(), 264);
    let (trust, head) = decode(&data);
    let reader = ArtifactOwnerCurrentReaderV1::open_existing(
        Path::new(&root),
        trust,
        head.clone(),
        crate::common::now(),
    )
    .unwrap();
    let view = reader.current_registry_view(crate::common::now()).unwrap();
    assert_eq!(view.receipt().head_digest, head.witness.head_digest);
    let mut eligible = 0;
    let mut revoked = 0;
    for n in 1..=4 {
        let id = fixed_id(&format!("native-release-{n}"));
        let state = view.registry().state(&id).unwrap();
        if state == ArtifactState::Revoked {
            revoked += 1;
        }
        if view.registry().is_eligible(&id) {
            eligible += 1;
        }
    }
    let generation = head.witness.generation.get();
    println!("OBSERVED generation={generation} eligible={eligible} revoked={revoked}");
}
