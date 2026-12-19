// Appended to exact source under a locked build, never to the production crate.
use std::io::{self, Read, Write};

fn status(error: NativeBudgetErrorV1) -> u32 {
    match error {
        NativeBudgetErrorV1::Invalid("GENERATION_NATIVE_CONTEXT") => 1,
        NativeBudgetErrorV1::Invalid("GENERATION_STALE_OWNER_SNAPSHOT") => 2,
        NativeBudgetErrorV1::Invalid("GENERATION_UNKNOWN") => 3,
        NativeBudgetErrorV1::Invalid("GENERATION_CLOCK_CONTINUITY_UNKNOWN") => 4,
        NativeBudgetErrorV1::Invalid("GENERATION_ORIGINAL_DEADLINE") => 5,
        NativeBudgetErrorV1::Invalid("GENERATION_SETTLEMENT_FENCE") => 6,
        other => panic!("unexpected original Settlement result: {other:?}"),
    }
}

fn original(frame: &[u8]) -> (u32, Vec<u8>) {
    if frame.len() < 1164
        || frame.len() > 148335
        || frame[875] != 6
        || frame[96] > 1
        || frame[273] > 127
    {
        return (101, vec![]);
    }
    let wire_len = u32::from_le_bytes(frame[1156..1160].try_into().unwrap()) as usize;
    if wire_len > 16099 || frame.len() < 1164 + wire_len {
        return (101, vec![]);
    }
    let event_end = 1160 + wire_len;
    let ops_start = event_end + 4;
    let count = u32::from_le_bytes(frame[event_end..ops_start].try_into().unwrap()) as usize;
    if count > 4096 || frame.len() != ops_start + 32 * count {
        return (101, vec![]);
    }
    let Ok(event) = Event::try_from_slice(&frame[875..event_end]) else {
        return (101, vec![]);
    };
    let Ok(statement) = GenerationStatementV2::try_from_slice(&frame[306..875]) else {
        return (101, vec![]);
    };
    let Event::Settlement { id, .. } = &event else {
        unreachable!()
    };
    let cfg = ConfigurationV2 {
        network: frame[0..32].try_into().unwrap(),
        parameters: frame[32..64].try_into().unwrap(),
        genesis: frame[64..96].try_into().unwrap(),
        max_records: 4096,
    };
    let mut state = State::default();
    if frame[96] == 1 {
        state.anchor = Some(NativeBudgetAnchorV1::try_from_slice(&frame[97..273]).unwrap());
    }
    let flags = frame[273];
    if flags & 1 != 0 {
        let record = Record {
            statement,
            funding: NativeTaskPinV2 {
                owner: [0; 32],
                provider: [0; 32],
                whole_obligation: 0,
                deadline: 0,
            },
            intent: flags & 2 != 0,
            job: (flags & 4 != 0).then(|| ProviderJobV2::try_from_slice(&[0; 100]).unwrap()),
            verified: (flags & 8 != 0)
                .then(|| IndependentFullVerdictV2::try_from_slice(&[0; 296]).unwrap()),
            failure: (flags & 16 != 0).then(|| FailureV2::try_from_slice(&[0; 34]).unwrap()),
            cancel: (flags & 32 != 0).then_some([0; 32]),
            settlement: (flags & 64 != 0).then_some(SettlementIntentV2 {
                operation: [0; 32],
                exact_wire: vec![],
            }),
            payment: None,
        };
        state
            .records
            .insert(frame[274..306].try_into().unwrap(), record);
    }
    for operation in frame[ops_start..].chunks_exact(32) {
        state
            .operations
            .insert(operation.try_into().unwrap(), [0; 32]);
    }
    let old_len = state.operations.len();
    match state.apply(&event, &cfg) {
        Err(e) => (status(e), vec![]),
        Ok(()) => {
            let r = state.records.get(id).unwrap();
            let updated = 1
                | u8::from(r.intent) * 2
                | u8::from(r.job.is_some()) * 4
                | u8::from(r.verified.is_some()) * 8
                | u8::from(r.failure.is_some()) * 16
                | u8::from(r.cancel.is_some()) * 32
                | u8::from(r.settlement.is_some()) * 64;
            let intent = r.settlement.as_ref().unwrap();
            assert_eq!(state.operations.len(), old_len + 1);
            let selected = state.operations.get(&intent.operation).unwrap();
            assert_eq!(selected, id);
            let span = event_end - intent.exact_wire.len();
            assert_eq!(&frame[span..event_end], intent.exact_wire.as_slice());
            let mut data = vec![updated];
            data.extend_from_slice(&borsh::to_vec(&state.anchor.unwrap()).unwrap());
            data.extend_from_slice(&intent.operation);
            data.extend_from_slice(selected);
            data.extend_from_slice(&(span as u32).to_le_bytes());
            data.extend_from_slice(&(intent.exact_wire.len() as u32).to_le_bytes());
            (0, data)
        }
    }
}

fn main() -> io::Result<()> {
    let mut data = Vec::new();
    io::stdin().read_to_end(&mut data)?;
    let mut data = data.as_slice();
    let mut out = io::stdout().lock();
    while !data.is_empty() {
        let len = u32::from_le_bytes(data[..4].try_into().unwrap()) as usize;
        let (result, bytes) = original(&data[4..4 + len]);
        out.write_all(&result.to_le_bytes())?;
        out.write_all(&bytes)?;
        data = &data[4 + len..];
    }
    Ok(())
}
