//! Full original public CCH1 observation and candidate-content authentication.
use std::io::{self, Read, Write};
use trnm_crypto_primitives::{
    pq_candidate::{CandidateAlgorithm, CandidateError, CandidateSigningKey},
    pq_content_auth::{verify_candidate_content, ContentAuthenticationError},
    pq_profile_auth::{CandidateProfileVerifier, ProfileAuthenticationError},
};
use trnm_protocol::{
    content_commitment::{
        observe_bytes, ContentClaimV1, ContentCommitmentError, ContentContextV1, ContentKind,
        ContentReadBudget,
    },
    crypto_profile::{
        BoundCryptoProfile, CandidateEnvelope, CandidateVerificationBudget, CryptoProfile,
        CryptoPurpose, ProfileBinding, ProfileError, ProfileScope,
    },
};
use zeroize::Zeroizing;

fn word(raw: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(raw[at..at + 8].try_into().unwrap())
}
fn put(raw: &mut [u8], at: usize, value: u64) {
    raw[at..at + 8].copy_from_slice(&value.to_le_bytes());
}
fn policy(error: ProfileError) -> u64 {
    match error {
        ProfileError::Encoding => 1,
        ProfileError::UnknownProfile => 2,
        ProfileError::ProfileMismatch => 3,
        ProfileError::InvalidBinding => 4,
        ProfileError::Inactive => 5,
        ProfileError::CandidateOnly => 6,
        ProfileError::UnsupportedPurpose => 7,
        ProfileError::HistoricalOnly => 8,
        ProfileError::StaleState => 9,
        ProfileError::WorkProfileBoundary => 10,
        ProfileError::Size => 11,
        ProfileError::SignerSet => 12,
        ProfileError::Budget => 13,
    }
}
fn authentication(error: ProfileAuthenticationError) -> (u64, u64) {
    match error {
        ProfileAuthenticationError::Policy(e) => (2, policy(e)),
        ProfileAuthenticationError::Signature(e) => (
            3,
            match e {
                CandidateError::KeyEncoding => 2,
                CandidateError::PublicKeyLength { .. } => 3,
                CandidateError::MessageTooLarge { .. } => 4,
                CandidateError::SignatureLength { .. } => 5,
                CandidateError::SignatureEncoding => 6,
                CandidateError::SignatureRejected => 7,
                CandidateError::SigningFailed => 8,
            },
        ),
    }
}
fn content_error(error: ContentCommitmentError) -> u64 {
    match error {
        ContentCommitmentError::CandidateOnly => 1,
        ContentCommitmentError::InvalidContext => 2,
        ContentCommitmentError::Encoding => 3,
        ContentCommitmentError::Budget => 4,
        ContentCommitmentError::Truncated => 5,
        ContentCommitmentError::TrailingBytes => 6,
        ContentCommitmentError::Mismatch => 7,
        ContentCommitmentError::Io(e) => panic!("unexpected Cursor IO: {e}"),
    }
}
fn purpose(code: u64) -> CryptoPurpose {
    match code {
        1 => CryptoPurpose::Account,
        2 => CryptoPurpose::Migration,
        3 => CryptoPurpose::Task,
        4 => CryptoPurpose::Operator,
        5 => CryptoPurpose::Peer,
        6 => CryptoPurpose::Governance,
        7 => CryptoPurpose::Release,
        8 => CryptoPurpose::Current,
        9 => CryptoPurpose::FinalUse,
        10 => CryptoPurpose::Recovery,
        _ => panic!("typed purpose"),
    }
}
fn profile(header: &[u8]) -> Result<BoundCryptoProfile, ProfileError> {
    let profile = match word(header, 8) {
        1 => CryptoProfile::LegacyMlDsa65V1,
        2 => CryptoProfile::CandidateMlDsa65V1,
        3 => CryptoProfile::CandidateMlDsa87V1,
        _ => panic!("typed profile"),
    };
    let b = &header[48..176];
    profile.bind(ProfileBinding {
        network: b[..32].try_into().unwrap(),
        parameters: b[32..64].try_into().unwrap(),
        genesis: b[64..96].try_into().unwrap(),
        protocol_version: u32::from_le_bytes(b[96..100].try_into().unwrap()),
        scope: match b[100] {
            1 => ProfileScope::NativeAccounts,
            2 => ProfileScope::NativePeer,
            3 => ProfileScope::Operator,
            4 => ProfileScope::WholeSystemCandidate,
            _ => panic!("typed scope"),
        },
        activation_height: word(b, 104),
        retirement_height: if b[101] == 1 {
            Some(word(b, 112))
        } else {
            None
        },
    })
}
#[derive(Clone)]
struct Row {
    context: Vec<u8>,
    claim: Vec<u8>,
    expected: Vec<u8>,
    wire: Vec<u8>,
    content: Vec<u8>,
}
struct Batch {
    header: Vec<u8>,
    keys: Vec<Vec<u8>>,
    rows: Vec<Row>,
}
fn decode(raw: &[u8]) -> Batch {
    assert_eq!(&raw[..8], b"PQCCH001");
    let stop = 176 + usize::try_from(word(raw, 16)).unwrap();
    let count = usize::try_from(word(raw, 176)).unwrap();
    let mut at = 184;
    let mut keys = Vec::new();
    for _ in 0..count {
        let n = usize::try_from(word(raw, at)).unwrap();
        at += 8;
        keys.push(raw[at..at + n].to_vec());
        at += n;
    }
    assert_eq!(at, stop);
    let mut rows = Vec::new();
    for _ in 0..word(raw, 24) {
        let e = usize::try_from(word(raw, at)).unwrap();
        let q = usize::try_from(word(raw, at + 8)).unwrap();
        let n = usize::try_from(word(raw, at + 16)).unwrap();
        let context = raw[at + 24..at + 165].to_vec();
        let claim = raw[at + 165..at + 378].to_vec();
        at += 378;
        let expected = raw[at..at + e].to_vec();
        at += e;
        let wire = raw[at..at + q].to_vec();
        at += q;
        let content = raw[at..at + n].to_vec();
        at += n;
        rows.push(Row {
            context,
            claim,
            expected,
            wire,
            content,
        });
    }
    assert_eq!(at, raw.len());
    Batch {
        header: raw[..176].to_vec(),
        keys,
        rows,
    }
}
fn encode(batch: &Batch) -> Vec<u8> {
    let mut keys = (batch.keys.len() as u64).to_le_bytes().to_vec();
    for key in &batch.keys {
        keys.extend_from_slice(&(key.len() as u64).to_le_bytes());
        keys.extend_from_slice(key);
    }
    let mut raw = batch.header.clone();
    put(&mut raw, 16, keys.len() as u64);
    put(&mut raw, 24, batch.rows.len() as u64);
    raw.extend(keys);
    for row in &batch.rows {
        for n in [row.expected.len(), row.wire.len(), row.content.len()] {
            raw.extend_from_slice(&(n as u64).to_le_bytes());
        }
        raw.extend_from_slice(&row.context);
        raw.extend_from_slice(&row.claim);
        raw.extend_from_slice(&row.expected);
        raw.extend_from_slice(&row.wire);
        raw.extend_from_slice(&row.content);
    }
    raw
}
fn ids(raw: &[u8]) -> Vec<[u8; 64]> {
    let count = usize::try_from(word(raw, 48)).unwrap();
    raw[64..64 + 64 * count]
        .chunks_exact(64)
        .map(|part| part.try_into().unwrap())
        .collect()
}
fn envelope<'a>(raw: &'a [u8], signers: &'a [[u8; 64]]) -> CandidateEnvelope<'a> {
    let at = 64 + 64 * signers.len();
    assert_eq!(raw.len() - at, usize::try_from(word(raw, 56)).unwrap());
    CandidateEnvelope {
        purpose: purpose(u16::from_le_bytes(raw[..2].try_into().unwrap()).into()),
        owner_generation: word(raw, 8),
        key_epoch: word(raw, 16),
        sequence: word(raw, 24),
        valid_from_height: word(raw, 32),
        valid_until_height: word(raw, 40),
        signer_ids: signers,
        payload: &raw[at..],
    }
}
fn global(kind: u64, detail: u64) -> Vec<u8> {
    let mut out = vec![0; 32];
    out[..8].copy_from_slice(b"PCRES001");
    put(&mut out, 16, kind);
    put(&mut out, 24, detail);
    out
}
fn original(batch: &Batch) -> Vec<u8> {
    let p = match profile(&batch.header) {
        Ok(p) => p,
        Err(e) => return global(2, policy(e)),
    };
    let keys: Vec<_> = batch.keys.iter().map(Vec::as_slice).collect();
    let verifier = match CandidateProfileVerifier::from_pinned_keys(p, &keys) {
        Ok(v) => v,
        Err(e) => {
            let (c, d) = authentication(e);
            return global(c, d);
        }
    };
    let mut reads = match ContentReadBudget::new(word(&batch.header, 32), word(&batch.header, 40)) {
        Ok(v) => v,
        Err(e) => return global(4, content_error(e)),
    };
    let mut budget = CandidateVerificationBudget::new();
    let mut budget_refused = false;
    let mut output = global(0, 0);
    put(&mut output, 8, batch.rows.len() as u64);
    for row in &batch.rows {
        let mut record = vec![0; 1536];
        let outcome = (|| -> Result<(), (u64, u64)> {
            let claim = ContentClaimV1::decode(&row.claim).map_err(|e| (5, content_error(e)))?;
            let mut context = row.context.clone();
            context.resize(213, 0);
            let context = ContentClaimV1::decode(&context).map_err(|e| (6, content_error(e)))?;
            let observed = observe_bytes(context.context(), &mut reads, &row.content)
                .map_err(|e| (4, content_error(e)))?;
            let signers = ids(&row.expected);
            let expected = envelope(&row.expected, &signers);
            let result = verify_candidate_content(
                &verifier,
                &mut budget,
                &row.wire,
                &expected,
                &claim,
                &observed,
            )
            .map_err(|e| match e {
                ContentAuthenticationError::Binding => (1, 0),
                ContentAuthenticationError::Signature(e) => authentication(e),
            })?;
            let signature = result.signature();
            let message = signature.message();
            assert!(message.len() <= 1536 - 357);
            put(&mut record, 64, message.len() as u64);
            put(&mut record, 72, signature.signer_count() as u64);
            record[80..144].copy_from_slice(signature.crypto_profile_id().as_bytes());
            record[144..357].copy_from_slice(&result.claim().encode());
            record[357..357 + message.len()].copy_from_slice(message);
            Ok(())
        })();
        if let Err((c, d)) = outcome {
            put(&mut record, 0, c);
            put(&mut record, 8, d);
            // Original budget has no public flag getter. This observation
            // records an actual Budget result, without copying reserve logic.
            budget_refused |= (c, d) == (2, 13);
        }
        for (at, value) in [
            (16, reads.reads_reserved()),
            (24, reads.bytes_reserved()),
            (32, u64::from(reads.exhausted())),
            (40, budget.attempts()),
            (48, budget.charged_bytes()),
            (56, u64::from(budget_refused)),
        ] {
            put(&mut record, at, value);
        }
        output.extend(record);
    }
    output
}
fn fixture_keys(tag: u64, count: usize) -> Vec<CandidateSigningKey> {
    let a = match tag {
        2 => CandidateAlgorithm::MlDsa65,
        3 => CandidateAlgorithm::MlDsa87,
        _ => panic!("candidate"),
    };
    (0..count)
        .map(|k| {
            CandidateSigningKey::from_owned_seed(a, Zeroizing::new([11 + k as u8; 32])).unwrap()
        })
        .collect()
}
fn resign(batch: &mut Batch) {
    let p = profile(&batch.header).unwrap();
    let keys = fixture_keys(word(&batch.header, 8), batch.keys.len());
    assert!(keys
        .iter()
        .all(|key| batch.keys.iter().any(|raw| raw == key.public_key())));
    let refs: Vec<_> = batch.keys.iter().map(Vec::as_slice).collect();
    let verifier = CandidateProfileVerifier::from_pinned_keys(p.clone(), &refs).unwrap();
    let ordered = verifier.pinned_keys();
    for row in &mut batch.rows {
        let signers = ids(&row.expected);
        let expected = envelope(&row.expected, &signers);
        let message = p.candidate_message(&expected).unwrap();
        let signatures: Vec<_> = ordered
            .iter()
            .map(|raw| {
                keys.iter()
                    .find(|key| key.public_key() == *raw)
                    .unwrap()
                    .sign(&message)
                    .unwrap()
            })
            .collect();
        let signature_refs: Vec<_> = signatures.iter().map(Vec::as_slice).collect();
        row.wire = p
            .candidate_wire(&expected, &ordered, &signature_refs)
            .unwrap();
    }
}
fn fixture(tag: u64, kind: u8, count: usize, content: Vec<u8>) -> Batch {
    let mut header = vec![0; 176];
    header[..8].copy_from_slice(b"PQCCH001");
    put(&mut header, 8, tag);
    put(&mut header, 32, u64::MAX);
    put(&mut header, 40, u64::MAX);
    header[48..80].fill(1);
    header[80..112].fill(2);
    header[112..144].fill(3);
    header[144..148].copy_from_slice(&1_u32.to_le_bytes());
    header[148] = 4;
    let p = profile(&header).unwrap();
    let signing = fixture_keys(tag, count);
    let keys: Vec<_> = signing
        .iter()
        .map(|key| key.public_key().to_vec())
        .collect();
    let refs: Vec<_> = keys.iter().map(Vec::as_slice).collect();
    let verifier = CandidateProfileVerifier::from_pinned_keys(p.clone(), &refs).unwrap();
    let kind = match kind {
        1 => ContentKind::StateSnapshot,
        2 => ContentKind::ReleaseArtifact,
        3 => ContentKind::ModelManifest,
        4 => ContentKind::ModelPayload,
        5 => ContentKind::MigrationCheckpoint,
        _ => panic!("kind"),
    };
    let context = ContentContextV1::new(&p, kind, [6; 64], 7).unwrap();
    let observed = observe_bytes(
        &context,
        &mut ContentReadBudget::new(1, u64::MAX).unwrap(),
        &content,
    )
    .unwrap();
    let claim = observed.claim().encode();
    let mut expected = vec![0; 64];
    let purpose: u16 = match kind {
        ContentKind::StateSnapshot => 10,
        ContentKind::MigrationCheckpoint => 2,
        _ => 7,
    };
    expected[..2].copy_from_slice(&purpose.to_le_bytes());
    for (at, value) in [
        (8, 7),
        (16, 3),
        (24, 9),
        (32, 1),
        (40, 10),
        (48, count as u64),
        (56, 213),
    ] {
        put(&mut expected, at, value);
    }
    for id in verifier.signer_ids() {
        expected.extend_from_slice(id);
    }
    expected.extend_from_slice(&claim);
    let context = claim[..141].to_vec();
    let mut batch = Batch {
        header,
        keys,
        rows: vec![Row {
            context,
            claim,
            expected,
            wire: vec![],
            content,
        }],
    };
    resign(&mut batch);
    batch
}
fn main() -> io::Result<()> {
    let args: Vec<_> = std::env::args().collect();
    let mut raw = vec![];
    io::stdin().read_to_end(&mut raw)?;
    let out = if args.get(1).map(String::as_str) == Some("--fixture") {
        encode(&fixture(
            args[2].parse().unwrap(),
            args[3].parse().unwrap(),
            args[4].parse().unwrap(),
            raw,
        ))
    } else if args.get(1).map(String::as_str) == Some("--resign") {
        let mut batch = decode(&raw);
        resign(&mut batch);
        encode(&batch)
    } else {
        original(&decode(&raw))
    };
    io::stdout().write_all(&out)
}
