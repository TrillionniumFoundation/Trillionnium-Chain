//! Transport-only adapter into the unchanged original trnm-types library.
use std::io::{self, Read, Write};
use trnm_types::RelayAuthEnvelope;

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

fn original(request: &[u8]) -> Vec<u8> {
    assert_eq!(&request[..8], b"RLAV0001");
    let operation = word(request, 8);
    if operation == 2 {
        return RelayAuthEnvelope::payload_hash_hex(&request[16..]).into_bytes();
    }
    let mut at = 128;
    let fields: Vec<_> = (0..9)
        .map(|idx| string(request, &mut at, word(request, 40 + 8 * idx)))
        .collect();
    let payload_len = usize::try_from(word(request, 112)).unwrap();
    let payload = request[at..at + payload_len].to_vec();
    at += payload_len;
    let sig = string(request, &mut at, word(request, 120));
    assert_eq!(at, request.len());
    let value = RelayAuthEnvelope {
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
    match operation {
        0 => value.signing_message().into_bytes(),
        1 => value.signing_message_legacy_v0().into_bytes(),
        3 => vec![
            u8::from(value.is_supported_type()),
            u8::from(value.requires_routing_fields()),
        ],
        _ => panic!("unsupported test transport operation"),
    }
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
        out.write_all(&(answer.len() as u64).to_le_bytes())?;
        out.write_all(&answer)?;
    }
    assert_eq!(at, input.len());
    Ok(())
}
