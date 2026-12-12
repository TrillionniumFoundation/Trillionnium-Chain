// Test-only executable linked to the original default-feature Node library and one
// source-checked native object. Neither observes the receiver's external pin.
use std::{
    ffi::OsStr,
    fs::File,
    io::{self, Read, Write},
};
use trnm_pon_node::release_finality::{
    verify_certificate, VerificationError, VerifiedReleaseStatementV2, INPUT_LIMIT,
};

const FACTS: usize = 402;
const SCRATCH: usize = 17_088;

unsafe extern "C" {
    fn f0(
        input: *const u8, source_len: u64,
        output: *mut u8, output_len: u64,
        scratch: *mut u8, scratch_len: u64,
    ) -> u64;
}

fn bounded(path: &OsStr, maximum: usize) -> io::Result<Vec<u8>> {
    let file = File::open(path)?;
    if !file.metadata()?.is_file() {
        return Err(io::Error::new(io::ErrorKind::InvalidData, "expected regular fixture"));
    }
    let mut raw = Vec::new();
    file.take((maximum + 1) as u64).read_to_end(&mut raw)?;
    if raw.len() > maximum {
        return Err(io::Error::new(io::ErrorKind::InvalidData, "fixture exceeds shadow scope"));
    }
    Ok(raw)
}

fn status(error: VerificationError) -> u32 {
    match error {
        VerificationError::Integer => 16,
        VerificationError::Committee => 17,
        VerificationError::Context => 18,
        VerificationError::Statement => 19,
        VerificationError::Certificate => 20,
        VerificationError::Vote => 21,
        VerificationError::Signature => 22,
        VerificationError::Size => 23,
        VerificationError::Canonical => 24,
        VerificationError::Shape => 25,
        VerificationError::Digest => 26,
    }
}

fn project(v: &VerifiedReleaseStatementV2) -> Vec<u8> {
    assert!(v.finality_certificate_valid());
    assert!(!v.model_quality_accepted() && !v.long_term_availability_accepted());
    assert!(!v.hepta_final_use() && !v.production_activation());
    let (c, s) = (v.context(), v.statement());
    let (av, com) = v.signer_counts();
    let mut out = v.value().to_vec();
    for n in [v.commit_view(), av as u64, com as u64] {
        out.extend(n.to_le_bytes());
    }
    out.push(1);
    for id in [c.genesis, c.committee, c.parent, c.parent_model] {
        out.extend(id);
    }
    out.extend(c.epoch.to_le_bytes());
    out.extend(c.height.to_le_bytes());
    out.push(u8::from(s.next_committee.is_some()));
    for id in [s.context, s.model, s.evaluation, s.availability] {
        out.extend(id);
    }
    out.extend(s.retention_height.to_le_bytes());
    out.extend(s.state_root);
    out.extend(s.next_committee.unwrap_or([0; 32]));
    assert_eq!(out.len(), FACTS);
    out
}

fn main() -> io::Result<()> {
    let args = std::env::args_os().skip(1).collect::<Vec<_>>();
    let [b, m, c, p] = args.as_slice() else {
        return Err(io::Error::new(io::ErrorKind::InvalidInput, "expected bundle committee context receiver-pin"));
    };

    // Read the separate receiver-selected policy before touching the bundle.
    // The option byte distinguishes no transition from an all-zero identity.
    let policy = bounded(p, 33)?;
    let pin: Option<[u8; 32]> = match policy.as_slice() {
        [0] => None,
        [1, digest @ ..] if digest.len() == 32 => Some(digest.try_into().unwrap()),
        _ => return Err(io::Error::new(io::ErrorKind::InvalidData, "invalid test receiver pin")),
    };

    let raw = [
        bounded(b, INPUT_LIMIT + 1)?,
        bounded(m, INPUT_LIMIT + 1)?,
        bounded(c, INPUT_LIMIT + 1)?,
    ];
    let original = verify_certificate(&raw[0], &raw[1], &raw[2]);
    let (original_status, policy_status, original_facts) = match original {
        Err(error) => (status(error), 2_u8, Vec::new()), // No valid statement to check.
        Ok(v) => (
            0,
            u8::from(v.statement().next_committee != pin), // Never use native bytes for the pin.
            project(&v),
        ),
    };

    let mut frame = b"RLFL0001".to_vec();
    for value in &raw {
        frame.extend((value.len() as u64).to_le_bytes());
    }
    for value in &raw {
        frame.extend(value);
    }
    let mut facts = [0xa7_u8; FACTS + 11];
    let mut scratch = [0xb6_u8; SCRATCH + 19];
    // SAFETY: initialized and disjoint allocations; capacities match real
    // extents, never widened or inferred from the certificate itself.
    let native_status = unsafe {
        f0(frame.as_ptr(), frame.len() as u64,
           facts.as_mut_ptr(), facts.len() as u64,
           scratch.as_mut_ptr(), scratch.len() as u64)
    };
    let parity = native_status == u64::from(original_status)
        && facts[..original_facts.len()] == original_facts
        && facts[original_facts.len()..].iter().all(|&b| b == 0xa7)
        && scratch[SCRATCH..].iter().all(|&b| b == 0xb6);

    // Diagnostic only. A mismatch exposes statuses but never emits projected
    // facts. Success publishes the retained Node's bytes, not the shadow's.
    let mut record = Vec::with_capacity(14 + FACTS);
    record.extend(original_status.to_le_bytes());
    record.extend(native_status.to_le_bytes());
    record.extend([policy_status, u8::from(parity)]);
    if parity && policy_status == 0 {
        record.extend(original_facts);
    }
    io::stdout().write_all(&record)?;
    std::process::exit(i32::from(!parity));
}
