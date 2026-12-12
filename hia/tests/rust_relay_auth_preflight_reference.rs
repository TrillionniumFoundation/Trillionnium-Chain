//! Calls the unchanged original private method through a read-only test accessor.
use std::io::{self, Read, Write};

pub type Hash32 = trnm_types::Hash32;

// Include the complete source: no extracted predicate, disabled check, or
// successful stand-in is used in the oracle. Unused original APIs remain real.
#[allow(dead_code)]
mod original_relay {
    include!(env!("TRNM_RELAY_SOURCE"));

    pub fn field_preflight(
        mode: u64,
        envelope: &RelayAuthEnvelope,
        expected_chain: String,
    ) -> Result<(), RelayAuthError> {
        let verifier = match mode {
            0 => RelayAuthVerifier::strict(0),
            1 => RelayAuthVerifier::for_chain(0, expected_chain),
            2 => RelayAuthVerifier::legacy_compatible(0, expected_chain),
            3 => RelayAuthVerifier::new(0),
            _ => panic!("unsupported test constructor"),
        };
        verifier.verify_envelope_fields(envelope)
    }
}

// The complete original relay module resolves this crate-level dependency.
// Convert every field and delegate to the actual locked trnm-types crate.
pub fn relay_auth_envelope_hash(value: &original_relay::RelayAuthEnvelope) -> Hash32 {
    trnm_types::relay_auth_envelope_hash(&trnm_types::RelayAuthEnvelope {
        version: value.version.clone(),
        chain_id: value.chain_id.clone(),
        task_id: value.task_id.clone(),
        session_id: value.session_id.clone(),
        seq: value.seq,
        timestamp_ms: value.timestamp_ms,
        msg_type: value.msg_type.clone(),
        from: value.from.clone(),
        to: value.to.clone(),
        nonce: value.nonce.clone(),
        payload: value.payload.clone(),
        payload_hash: value.payload_hash.clone(),
        sig: value.sig.clone(),
    })
}

fn word(bytes: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(bytes[at..at + 8].try_into().unwrap())
}

fn string(bytes: &[u8], at: &mut usize, len: u64) -> String {
    let size = usize::try_from(len).unwrap();
    let text = std::str::from_utf8(&bytes[*at..*at + size])
        .unwrap()
        .to_owned();
    *at += size;
    text
}

fn status(result: Result<(), original_relay::RelayAuthError>) -> u32 {
    use original_relay::RelayAuthError as E;
    match result {
        Ok(()) => 0,
        Err(E::BadVersion { .. }) => 1,
        Err(E::UnsupportedType { .. }) => 2,
        Err(E::ChainMismatch { .. }) => 4,
        Err(E::PayloadHashMismatch) => 5,
        Err(E::MissingRequiredField { field }) => match field {
            "chain_id" => 11,
            "session_id" => 12,
            "seq" => 13,
            "task_id" => 14,
            "msg_type" => 15,
            "from" => 16,
            "to" => 17,
            "nonce" => 18,
            "payload_hash" => 19,
            _ => panic!("unexpected original missing field: {field}"),
        },
        Err(E::OversizedField { field }) => match field {
            "task_id" => 21,
            "session_id" => 22,
            "msg_type" => 23,
            "from" => 24,
            "to" => 25,
            "nonce" => 26,
            "payload_hash" => 27,
            "payload" => 28,
            "sig" => 29,
            _ => panic!("unexpected original oversized field: {field}"),
        },
        Err(error) => panic!("non-field error from original method: {error}"),
    }
}

fn original(request: &[u8]) -> u32 {
    assert_eq!(&request[..8], b"RLPF0001");
    assert_eq!(word(request, 136), 0);
    let mut at = 144;
    let fields: Vec<_> = (0..9)
        .map(|idx| string(request, &mut at, word(request, 40 + 8 * idx)))
        .collect();
    let payload_len = usize::try_from(word(request, 112)).unwrap();
    let payload = request[at..at + payload_len].to_vec();
    at += payload_len;
    let sig = string(request, &mut at, word(request, 120));
    let expected_chain = string(request, &mut at, word(request, 128));
    assert_eq!(at, request.len());
    let envelope = original_relay::RelayAuthEnvelope {
        version: fields[0].clone(),
        chain_id: fields[1].clone(),
        task_id: fields[2].clone(),
        session_id: fields[3].clone(),
        msg_type: fields[4].clone(),
        from: fields[5].clone(),
        to: fields[6].clone(),
        nonce: fields[7].clone(),
        payload_hash: fields[8].clone(),
        seq: word(request, 16),
        timestamp_ms: u128::from_le_bytes(request[24..40].try_into().unwrap()),
        payload,
        sig,
    };
    status(original_relay::field_preflight(
        word(request, 8),
        &envelope,
        expected_chain,
    ))
}

fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut at = 0;
    let mut out = io::stdout().lock();
    while at < input.len() {
        let extent = usize::try_from(word(&input, at)).unwrap();
        at += 8;
        let answer = original(&input[at..at + extent]);
        at += extent;
        out.write_all(&answer.to_le_bytes())?;
    }
    assert_eq!(at, input.len());
    Ok(())
}
