// Compiled alongside the exact SHA-bound retained private State::apply.
use std::io::{self, Read, Write};

fn refusal(index: usize, error: NativeBudgetErrorV1) -> u32 {
    match (index, error) {
        (0, NativeBudgetErrorV1::Invalid("GENERATION_NATIVE_CONTEXT")) => 1001,
        (1, NativeBudgetErrorV1::Invalid("GENERATION_UNKNOWN")) => 2003,
        (2, NativeBudgetErrorV1::Invalid("GENERATION_PROVIDER_IDENTITY")) => 3002,
        (3, NativeBudgetErrorV1::Invalid("GENERATION_FULL_VERDICT_BINDING")) => 5007,
        (3, NativeBudgetErrorV1::Invalid("GENERATION_STALE_OWNER_SNAPSHOT")) => 5002,
        (4, NativeBudgetErrorV1::Invalid("GENERATION_SETTLEMENT_FENCE")) => 6006,
        (4, NativeBudgetErrorV1::Invalid("GENERATION_STALE_OWNER_SNAPSHOT")) => 6002,
        (5, NativeBudgetErrorV1::Invalid("GENERATION_PAYMENT_FENCE")) => 7004,
        (5, NativeBudgetErrorV1::Invalid("GENERATION_CANONICAL_PAYMENT_BINDING")) => 7005,
        pair => panic!("unexpected original full lifecycle refusal: {pair:?}"),
    }
}

fn run(raw: &[u8]) -> (u32, Vec<u8>) {
    let jb = u32::from_le_bytes(raw[0..4].try_into().unwrap()) as usize;
    let vb = u32::from_le_bytes(raw[4..8].try_into().unwrap()) as usize;
    let sb = u32::from_le_bytes(raw[8..12].try_into().unwrap()) as usize;
    if !(133..=645).contains(&jb)
        || !(545..=16384).contains(&vb)
        || !(285..=16384).contains(&sb)
        || raw.len() != 1581 + jb + vb + sb
    {
        return (101, vec![]);
    }
    let cfg = ConfigurationV2::try_from_slice(&raw[12..112]).unwrap();
    let end = [
        112,
        978,
        1227,
        1227 + jb,
        1227 + jb + vb,
        1227 + jb + vb + sb,
        raw.len(),
    ];
    let mut state = State::default();
    for i in 0..6 {
        let event = Event::try_from_slice(&raw[end[i]..end[i + 1]]).unwrap();
        if let Err(error) = state.apply(&event, &cfg) {
            return (refusal(i, error), vec![]);
        }
    }
    assert_eq!(state.records.len(), 1);
    assert_eq!(state.operations.len(), 2);
    let (id, record) = state.records.first_key_value().unwrap();
    let flags = 1
        | u8::from(record.intent) * 2
        | u8::from(record.job.is_some()) * 4
        | u8::from(record.verified.is_some()) * 8
        | u8::from(record.failure.is_some()) * 16
        | u8::from(record.cancel.is_some()) * 32
        | u8::from(record.settlement.is_some()) * 64
        | u8::from(record.payment.is_some()) * 128;
    let mut body = vec![flags];
    body.extend_from_slice(&borsh::to_vec(&state.anchor.unwrap()).unwrap());
    body.extend_from_slice(id);
    body.extend_from_slice(&record.settlement.as_ref().unwrap().operation);
    (0, body)
}

fn main() -> io::Result<()> {
    let mut data = Vec::new();
    io::stdin().read_to_end(&mut data)?;
    let mut data = data.as_slice();
    let mut out = io::stdout().lock();
    while !data.is_empty() {
        let size = u32::from_le_bytes(data[..4].try_into().unwrap()) as usize;
        let (rc, bytes) = run(&data[4..4 + size]);
        out.write_all(&rc.to_le_bytes())?;
        out.write_all(&bytes)?;
        data = &data[4 + size..];
    }
    Ok(())
}
