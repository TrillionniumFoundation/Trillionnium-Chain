//! Real classical callback over the complete unchanged original Relay verifier.
use std::cell::Cell;
use std::io::{self, Read, Write};

pub type Hash32 = trnm_types::Hash32;

#[allow(dead_code)]
mod original_relay {
    include!(env!("TRNM_RELAY_SOURCE"));

    pub fn constructor(mode: u64, skew: u128, expected: String) -> RelayAuthVerifier {
        match mode {
            0 => RelayAuthVerifier::strict(skew),
            1 => RelayAuthVerifier::for_chain(skew, expected),
            2 => RelayAuthVerifier::legacy_compatible(skew, expected),
            3 => RelayAuthVerifier::new(skew),
            _ => panic!("invalid private constructor"),
        }
    }

    pub fn counts(verifier: &RelayAuthVerifier) -> (u64, u64) {
        (
            verifier.last_seq.len() as u64,
            verifier.seen_nonce.len() as u64,
        )
    }

    // Test-only construction of real full keys, like the retained original
    // capacity unit test. This is not a restore or authentication interface.
    pub fn fill_capacity(verifier: &mut RelayAuthVerifier, chain: &str, kind: u64, count: u64) {
        assert!((1..=2).contains(&kind) && count <= 100_000);
        for index in 0..count {
            if kind == 1 {
                verifier.last_seq.insert(
                    (
                        chain.to_owned(),
                        format!("capacity-task-{index}"),
                        "capacity-session".into(),
                        "capacity-sender".into(),
                    ),
                    1,
                );
            } else {
                verifier.seen_nonce.insert((
                    chain.to_owned(),
                    "capacity-task".into(),
                    "capacity-session".into(),
                    "capacity-sender".into(),
                    format!("capacity-nonce-{index}"),
                ));
            }
        }
        assert_eq!(
            counts(verifier),
            if kind == 1 { (count, 0) } else { (0, count) }
        );
    }

    pub fn observe(verifier: &RelayAuthVerifier, env: &RelayAuthEnvelope) -> (u64, u64) {
        let key = (
            env.chain_id.clone(),
            env.task_id.clone(),
            env.session_id.clone(),
            env.from.clone(),
        );
        let last = verifier.last_seq.get(&key).copied().unwrap_or(0);
        let seen = verifier
            .seen_nonce
            .contains(&(key.0, key.1, key.2, key.3, env.nonce.clone()));
        (last, u64::from(seen))
    }
}

// Resolve the complete included module's real crate-level hash dependency.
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

fn wide(bytes: &[u8], at: usize) -> u128 {
    u128::from_le_bytes(bytes[at..at + 16].try_into().unwrap())
}

fn string(bytes: &[u8], at: &mut usize, length: u64) -> String {
    let size = usize::try_from(length).unwrap();
    let value = std::str::from_utf8(&bytes[*at..*at + size])
        .unwrap()
        .to_owned();
    *at += size;
    value
}

fn envelope(raw: &[u8]) -> (u64, original_relay::RelayAuthEnvelope, String) {
    assert_eq!(&raw[..8], b"RLPF0001");
    assert_eq!(word(raw, 136), 0);
    let mut at = 144;
    let fields: Vec<_> = (0..9)
        .map(|k| string(raw, &mut at, word(raw, 40 + 8 * k)))
        .collect();
    let length = word(raw, 112) as usize;
    let payload = raw[at..at + length].to_vec();
    at += length;
    let sig = string(raw, &mut at, word(raw, 120));
    let expected = string(raw, &mut at, word(raw, 128));
    assert_eq!(at, raw.len());
    (
        word(raw, 8),
        original_relay::RelayAuthEnvelope {
            version: fields[0].clone(),
            chain_id: fields[1].clone(),
            task_id: fields[2].clone(),
            session_id: fields[3].clone(),
            msg_type: fields[4].clone(),
            from: fields[5].clone(),
            to: fields[6].clone(),
            nonce: fields[7].clone(),
            payload_hash: fields[8].clone(),
            seq: word(raw, 16),
            timestamp_ms: wide(raw, 24),
            payload,
            sig,
        },
        expected,
    )
}

fn encode(mode: u64, env: &original_relay::RelayAuthEnvelope, expected: &str) -> Vec<u8> {
    let fields = [
        &env.version,
        &env.chain_id,
        &env.task_id,
        &env.session_id,
        &env.msg_type,
        &env.from,
        &env.to,
        &env.nonce,
        &env.payload_hash,
    ];
    let mut out = b"RLPF0001".to_vec();
    out.extend_from_slice(&mode.to_le_bytes());
    out.extend_from_slice(&env.seq.to_le_bytes());
    out.extend_from_slice(&env.timestamp_ms.to_le_bytes());
    for field in fields {
        out.extend_from_slice(&(field.len() as u64).to_le_bytes());
    }
    for length in [env.payload.len(), env.sig.len(), expected.len(), 0] {
        out.extend_from_slice(&(length as u64).to_le_bytes());
    }
    for field in fields {
        out.extend_from_slice(field.as_bytes());
    }
    out.extend_from_slice(&env.payload);
    out.extend_from_slice(env.sig.as_bytes());
    out.extend_from_slice(expected.as_bytes());
    out
}

fn code(result: Result<(), original_relay::RelayAuthError>) -> u64 {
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
            _ => panic!("unknown original missing field"),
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
            _ => panic!("unknown original oversized field"),
        },
        Err(E::TimeSkew { .. }) => 30,
        Err(E::SeqRegression { .. }) => 31,
        Err(E::SeqGap { .. }) => 32,
        Err(E::Replay { .. }) => 33,
        Err(E::ReplayStateCapacityExceeded) => 34,
        Err(E::BadSig) => 35,
        Err(E::TimeMovedBackwards { .. }) => 36,
    }
}

fn history(raw: &[u8], fill: Option<(u64, u64)>) -> Vec<u8> {
    assert_eq!(&raw[..8], b"RLVH0001");
    assert_eq!(word(raw, 80), 0);
    let mode = word(raw, 8);
    let skew = wide(raw, 16);
    let key = hex::encode(&raw[32..64]);
    let count = word(raw, 72);
    let mut at = 88;
    let expected = string(raw, &mut at, word(raw, 64));
    let mut verifier = original_relay::constructor(mode, skew, expected.clone());
    if let Some((kind, count)) = fill {
        original_relay::fill_capacity(&mut verifier, &expected, kind, count);
    }
    let mut records = Vec::new();
    for _ in 0..count {
        let size = word(raw, at) as usize;
        let now = wide(raw, at + 8);
        let after = wide(raw, at + 24);
        at += 40;
        let (frame_mode, env, frame_expected) = envelope(&raw[at..at + size]);
        at += size;
        assert_eq!(frame_mode, mode);
        assert_eq!(frame_expected, expected);
        let signatures = Cell::new(0_u64);
        let clocks = Cell::new(0_u64);
        let result = verifier.verify_with_fresh_time(
            &env,
            now,
            |value| {
                signatures.set(signatures.get() + 1);
                value.from == key
                    && trnm_crypto_primitives::verify_hex_strict(
                        &key,
                        value.signing_message().as_bytes(),
                        &value.sig,
                    )
                    .is_ok()
            },
            || {
                clocks.set(clocks.get() + 1);
                after
            },
        );
        let (sequences, nonces) = original_relay::counts(&verifier);
        let (last, present) = original_relay::observe(&verifier, &env);
        for value in [
            code(result),
            signatures.get(),
            clocks.get(),
            sequences,
            nonces,
            last,
            present,
            0,
        ] {
            records.extend_from_slice(&value.to_le_bytes());
        }
    }
    assert_eq!(at, raw.len());
    let (sequences, nonces) = original_relay::counts(&verifier);
    let mut out = b"RLVO0001".to_vec();
    for value in [count, sequences, nonces] {
        out.extend_from_slice(&value.to_le_bytes());
    }
    out.extend(records);
    out
}

fn request(operation: u8, raw: &[u8]) -> Vec<u8> {
    match operation {
        0 => {
            let key =
                trnm_crypto_primitives::signing_key_from_hex(&hex::encode(&raw[..32])).unwrap();
            let (mode, mut value, expected) = envelope(&raw[32..]);
            value.sig = trnm_crypto_primitives::sign_hex(&key, value.signing_message().as_bytes());
            encode(mode, &value, &expected)
        }
        1 => history(raw, None),
        2 => {
            assert_eq!(raw.len(), 32);
            let key = trnm_crypto_primitives::signing_key_from_hex(&hex::encode(raw)).unwrap();
            trnm_crypto_primitives::public_key_hex(&key).into_bytes()
        }
        3 => {
            assert_eq!(&raw[..8], b"RLCF0001");
            history(&raw[24..], Some((word(raw, 8), word(raw, 16))))
        }
        _ => panic!("invalid test request"),
    }
}

fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut at = 0;
    let mut output = io::stdout().lock();
    while at < input.len() {
        let operation = input[at];
        let size = word(&input, at + 1) as usize;
        at += 9;
        let answer = request(operation, &input[at..at + size]);
        at += size;
        output.write_all(&(answer.len() as u64).to_le_bytes())?;
        output.write_all(&answer)?;
    }
    Ok(())
}
