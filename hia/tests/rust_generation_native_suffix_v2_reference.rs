// Appended to the original SHA-bound State::apply declarations.
use std::io::{self, Read, Write};

fn refusal(index: usize, error: NativeBudgetErrorV1) -> u32 {
    let code = match error {
        NativeBudgetErrorV1::Invalid("GENERATION_NATIVE_CONTEXT") => 1,
        NativeBudgetErrorV1::Invalid("GENERATION_STALE_OWNER_SNAPSHOT") => 2,
        NativeBudgetErrorV1::Invalid("GENERATION_UNKNOWN") => 3,
        NativeBudgetErrorV1::Invalid("GENERATION_CLOCK_CONTINUITY_UNKNOWN") => 4,
        NativeBudgetErrorV1::Invalid("GENERATION_ORIGINAL_DEADLINE") => 5,
        NativeBudgetErrorV1::Invalid("GENERATION_VERIFICATION_FENCE")
        | NativeBudgetErrorV1::Invalid("GENERATION_SETTLEMENT_FENCE") => 6,
        NativeBudgetErrorV1::Invalid("GENERATION_FULL_VERDICT_BINDING") => 7,
        NativeBudgetErrorV1::Invalid("GENERATION_PAYMENT_FENCE") => 4,
        NativeBudgetErrorV1::Invalid("GENERATION_CANONICAL_PAYMENT_BINDING") => 5,
        other => panic!("unexpected original suffix result: {other:?}"),
    };
    (index as u32 + 1) * 1000 + code
}

fn original(raw: &[u8]) -> (u32, Vec<u8>) {
    let v = u32::from_le_bytes(raw[881..885].try_into().unwrap()) as usize;
    let s = u32::from_le_bytes(raw[885..889].try_into().unwrap()) as usize;
    if !(545..=16384).contains(&v) || !(285..=16384).contains(&s) || raw.len() != 1243 + v + s {
        return (101, vec![]);
    }
    let cfg = ConfigurationV2 {
        network: raw[0..32].try_into().unwrap(),
        parameters: raw[32..64].try_into().unwrap(),
        genesis: raw[64..96].try_into().unwrap(),
        max_records: 1,
    };
    let head = NativeBudgetAnchorV1::try_from_slice(&raw[96..272]).unwrap();
    let id: Hash = raw[272..304].try_into().unwrap();
    let statement = GenerationStatementV2::try_from_slice(&raw[304..873]).unwrap();
    assert_eq!(statement.id().unwrap(), id);
    let funding = NativeTaskPinV2 {
        owner: statement.owner,
        provider: statement.provider,
        whole_obligation: u64::from_le_bytes(raw[873..881].try_into().unwrap()),
        deadline: statement.chain_deadline,
    };
    let job = ProviderJobV2 {
        provider_namespace: statement.provider_namespace,
        operation: statement.provider_operation,
        request_digest: statement.request_digest,
        job_id: "test retained bound job".into(),
    };
    let mut state = State {
        anchor: Some(head),
        ..State::default()
    };
    state.operations.insert(statement.provider_operation, id);
    state.tasks.insert(statement.task, id);
    state.records.insert(
        id,
        Record {
            statement,
            funding,
            intent: true,
            job: Some(job),
            verified: None,
            failure: None,
            cancel: None,
            settlement: None,
            payment: None,
        },
    );
    for (i, wire) in [
        &raw[889..889 + v],
        &raw[889 + v..889 + v + s],
        &raw[889 + v + s..],
    ]
    .into_iter()
    .enumerate()
    {
        let required = [3, 6, 7][i];
        let Ok(event) = Event::try_from_slice(wire) else {
            return (1101 + i as u32 * 1000, vec![]);
        };
        if wire[0] != required {
            return (1101 + i as u32 * 1000, vec![]);
        }
        if let Err(err) = state.apply(&event, &cfg) {
            return (refusal(i, err), vec![]);
        }
    }
    let record = &state.records[&id];
    let flags = 1
        | u8::from(record.intent) * 2
        | u8::from(record.job.is_some()) * 4
        | u8::from(record.verified.is_some()) * 8
        | u8::from(record.failure.is_some()) * 16
        | u8::from(record.cancel.is_some()) * 32
        | u8::from(record.settlement.is_some()) * 64
        | u8::from(record.payment.is_some()) * 128;
    let mut out = vec![flags];
    out.extend_from_slice(&borsh::to_vec(&state.anchor.unwrap()).unwrap());
    out.extend_from_slice(&id);
    out.extend_from_slice(&record.settlement.as_ref().unwrap().operation);
    (0, out)
}

fn main() -> io::Result<()> {
    let mut data = Vec::new();
    io::stdin().read_to_end(&mut data)?;
    let mut data = data.as_slice();
    let mut out = io::stdout().lock();
    while !data.is_empty() {
        let size = u32::from_le_bytes(data[..4].try_into().unwrap()) as usize;
        let (rc, bytes) = original(&data[4..4 + size]);
        out.write_all(&rc.to_le_bytes())?;
        out.write_all(&bytes)?;
        data = &data[4 + size..];
    }
    Ok(())
}
