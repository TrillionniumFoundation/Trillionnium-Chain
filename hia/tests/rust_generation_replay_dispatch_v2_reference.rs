// Appended to the SHA-bound, verbatim original State::apply and value types.
// This adapter constructs original typed state; it implements no transition.
use std::io::{self, Read, Write};

fn count(r: &[u8], at: usize) -> usize {
    u32::from_le_bytes(r[at..at + 4].try_into().unwrap()) as usize
}

fn flags(r: &Record) -> u8 {
    1 | u8::from(r.intent) * 2
        | u8::from(r.job.is_some()) * 4
        | u8::from(r.verified.is_some()) * 8
        | u8::from(r.failure.is_some()) * 16
        | u8::from(r.cancel.is_some()) * 32
        | u8::from(r.settlement.is_some()) * 64
        | u8::from(r.payment.is_some()) * 128
}

fn status(error: NativeBudgetErrorV1, tag: u8) -> u32 {
    match error {
        NativeBudgetErrorV1::Invalid("GENERATION_NATIVE_CONTEXT") => 1,
        NativeBudgetErrorV1::Invalid("GENERATION_STALE_OWNER_SNAPSHOT") => 2,
        NativeBudgetErrorV1::Invalid("GENERATION_UNKNOWN") => {
            if matches!(tag, 2 | 4 | 5) {
                1
            } else {
                3
            }
        }
        NativeBudgetErrorV1::Invalid("GENERATION_CLOCK_CONTINUITY_UNKNOWN") => 4,
        NativeBudgetErrorV1::Invalid("GENERATION_ORIGINAL_DEADLINE") => 5,
        NativeBudgetErrorV1::Invalid("GENERATION_STATEMENT") => 3,
        NativeBudgetErrorV1::Invalid("GENERATION_TASK_REPLAY") => 6,
        NativeBudgetErrorV1::Invalid("GENERATION_NATIVE_PIN") => 7,
        NativeBudgetErrorV1::Invalid("GENERATION_PROVIDER_IDENTITY") => 2,
        NativeBudgetErrorV1::Invalid("GENERATION_JOB_REPLAY") => 3,
        NativeBudgetErrorV1::Invalid("GENERATION_TERMINAL_REPLAY") => 4,
        NativeBudgetErrorV1::Invalid("GENERATION_UNKNOWN_FULL_RESERVATION") => 5,
        NativeBudgetErrorV1::Invalid("GENERATION_CANCEL_TOO_LATE") => 6,
        NativeBudgetErrorV1::Invalid("GENERATION_DISPATCH_FENCE")
        | NativeBudgetErrorV1::Invalid("GENERATION_VERIFICATION_FENCE")
        | NativeBudgetErrorV1::Invalid("GENERATION_SETTLEMENT_FENCE") => 6,
        NativeBudgetErrorV1::Invalid("GENERATION_FULL_VERDICT_BINDING") => 7,
        NativeBudgetErrorV1::Invalid("GENERATION_PAYMENT_FENCE") => 4,
        NativeBudgetErrorV1::Invalid("GENERATION_CANONICAL_PAYMENT_BINDING") => 5,
        other => panic!("unexpected original generation result: {other:?}"),
    }
}

fn record(statement: GenerationStatementV2, r: &[u8], selected: u8) -> Record {
    Record {
        funding: NativeTaskPinV2 {
            owner: statement.owner,
            provider: statement.provider,
            whole_obligation: u64::from_le_bytes(r[927..935].try_into().unwrap()),
            deadline: statement.chain_deadline,
        },
        statement,
        intent: selected & 2 != 0,
        job: (selected & 4 != 0).then(|| ProviderJobV2::try_from_slice(&[0; 100]).unwrap()),
        verified: (selected & 8 != 0)
            .then(|| IndependentFullVerdictV2::try_from_slice(&[0; 296]).unwrap()),
        failure: (selected & 16 != 0).then(|| FailureV2::try_from_slice(&[0; 34]).unwrap()),
        cancel: (selected & 32 != 0).then_some([0; 32]),
        settlement: (selected & 64 != 0).then(|| SettlementIntentV2 {
            operation: r[895..927].try_into().unwrap(),
            exact_wire: vec![],
        }),
        payment: (selected & 128 != 0)
            .then(|| NativePaymentObservationV1::try_from_slice(&[0; 321]).unwrap()),
    }
}

fn original(r: &[u8], history: Option<&mut State>) -> (u32, Vec<u8>) {
    if r.len() < 936 || &r[..4] != b"GRD2" || r[116] > 1 || r[326] != 0 {
        return (101, vec![]);
    }
    let length = count(r, 4);
    let roster_count = count(r, 8);
    let operation_count = count(r, 12);
    if length == 0
        || length > 16384
        || roster_count > 4096
        || operation_count > 4096
        || r.len() != 935 + length + roster_count * 64 + operation_count * 32
    {
        return (101, vec![]);
    }
    let raw = &r[935..935 + length];
    let Ok(event) = Event::try_from_slice(raw) else {
        return (101, vec![]);
    };
    let statement = GenerationStatementV2::try_from_slice(&r[326..895]).unwrap();
    let key: Hash = r[294..326].try_into().unwrap();
    if raw[0] == 7 && r[293] & 1 != 0 && statement.id().unwrap() != key {
        return (105, vec![]);
    }
    let cfg = ConfigurationV2 {
        network: r[20..52].try_into().unwrap(),
        parameters: r[52..84].try_into().unwrap(),
        genesis: r[84..116].try_into().unwrap(),
        max_records: count(r, 16) as u32,
    };
    let mut fresh = State {
        anchor: (r[116] == 1).then(|| NativeBudgetAnchorV1::try_from_slice(&r[117..293]).unwrap()),
        ..State::default()
    };
    if let Event::Prepare {
        statement, funding, ..
    } = &event
    {
        for row in r[935 + length..935 + length + roster_count * 64].chunks_exact(64) {
            let id: Hash = row[..32].try_into().unwrap();
            let task: Hash = row[32..].try_into().unwrap();
            let mut value = record((**statement).clone(), r, 0);
            value.funding = funding.clone();
            assert!(fresh.records.insert(id, value).is_none());
            assert!(fresh.tasks.insert(task, id).is_none());
        }
    } else if r[293] & 1 != 0 {
        fresh.records.insert(key, record(statement, r, r[293]));
    }
    for operation in r[935 + length + roster_count * 64..].chunks_exact(32) {
        let op: Hash = operation.try_into().unwrap();
        assert!(fresh.operations.insert(op, key).is_none());
    }
    let state = history.unwrap_or(&mut fresh);
    let tag = raw[0];
    if let Err(e) = state.apply(&event, &cfg) {
        return (status(e, tag), vec![]);
    }
    let id = match &event {
        Event::Prepare { statement, .. } => statement.id().unwrap(),
        Event::Intent { id, .. }
        | Event::BindJob { id, .. }
        | Event::Verified { id, .. }
        | Event::Failure { id, .. }
        | Event::Cancel { id, .. }
        | Event::Settlement { id, .. }
        | Event::Payment { id, .. } => *id,
    };
    let retained = state.records.get(&id).unwrap();
    let mut body = Vec::new();
    match &event {
        Event::Prepare { .. } => {
            body.extend_from_slice(&id);
            body.extend_from_slice(&retained.statement.task);
            body.extend(borsh::to_vec(&state.anchor.unwrap()).unwrap());
        }
        Event::Intent { .. } => {
            body.push(flags(retained));
            body.extend(borsh::to_vec(&state.anchor.unwrap()).unwrap());
            body.extend_from_slice(&retained.statement.provider_operation);
            body.extend_from_slice(&id);
        }
        Event::BindJob { .. } | Event::Failure { .. } | Event::Cancel { .. } => {
            let payload = match &event {
                Event::BindJob { .. } => borsh::to_vec(retained.job.as_ref().unwrap()),
                Event::Failure { .. } => borsh::to_vec(retained.failure.as_ref().unwrap()),
                Event::Cancel { .. } => borsh::to_vec(retained.cancel.as_ref().unwrap()),
                _ => unreachable!(),
            }
            .unwrap();
            assert_eq!(&raw[33..], payload);
            body.push(flags(retained));
            body.extend(968u32.to_le_bytes());
            body.extend((payload.len() as u32).to_le_bytes());
        }
        Event::Verified { .. } => {
            let payload = borsh::to_vec(retained.verified.as_ref().unwrap()).unwrap();
            assert_eq!(&raw[249..], payload);
            body.push(flags(retained));
            body.extend(borsh::to_vec(&state.anchor.unwrap()).unwrap());
            body.extend_from_slice(&id);
            body.extend(1184u32.to_le_bytes());
            body.extend((payload.len() as u32).to_le_bytes());
        }
        Event::Settlement { .. } => {
            let intent = retained.settlement.as_ref().unwrap();
            assert_eq!(&raw[285..], intent.exact_wire);
            body.push(flags(retained));
            body.extend(borsh::to_vec(&state.anchor.unwrap()).unwrap());
            body.extend_from_slice(&intent.operation);
            body.extend_from_slice(&id);
            body.extend(1220u32.to_le_bytes());
            body.extend((intent.exact_wire.len() as u32).to_le_bytes());
        }
        Event::Payment { .. } => {
            let payload = borsh::to_vec(retained.payment.as_ref().unwrap()).unwrap();
            assert_eq!(&raw[33..], payload);
            body.push(flags(retained));
            body.extend(borsh::to_vec(&state.anchor.unwrap()).unwrap());
            body.extend_from_slice(&id);
            body.extend(968u32.to_le_bytes());
            body.extend((payload.len() as u32).to_le_bytes());
        }
    }
    let mut output = Vec::from(*b"GRC2");
    output.extend([tag, 0, 0, 0]);
    output.extend((body.len() as u32).to_le_bytes());
    output.extend_from_slice(&id);
    output.extend(body);
    (0, output)
}

fn main() -> io::Result<()> {
    let history_mode = std::env::args().nth(1).as_deref() == Some("--history");
    let mut history = State::default();
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut input = input.as_slice();
    let mut out = io::stdout().lock();
    while !input.is_empty() {
        let size = count(input, 0);
        let (code, body) = original(&input[4..4 + size], history_mode.then_some(&mut history));
        out.write_all(&code.to_le_bytes())?;
        out.write_all(&(body.len() as u32).to_le_bytes())?;
        out.write_all(&body)?;
        input = &input[4 + size..];
    }
    Ok(())
}
