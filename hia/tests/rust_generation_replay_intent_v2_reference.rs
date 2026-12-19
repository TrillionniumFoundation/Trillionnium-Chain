// Appended to exact source under a locked build, never to the production crate.
use std::io::{self, Read, Write};

fn status(error: NativeBudgetErrorV1) -> u32 {
    match error {
        NativeBudgetErrorV1::Invalid("GENERATION_NATIVE_CONTEXT") => 1,
        NativeBudgetErrorV1::Invalid("GENERATION_STALE_OWNER_SNAPSHOT") => 2,
        NativeBudgetErrorV1::Invalid("GENERATION_UNKNOWN") => 3,
        NativeBudgetErrorV1::Invalid("GENERATION_CLOCK_CONTINUITY_UNKNOWN") => 4,
        NativeBudgetErrorV1::Invalid("GENERATION_ORIGINAL_DEADLINE") => 5,
        NativeBudgetErrorV1::Invalid("GENERATION_DISPATCH_FENCE") => 6,
        other => panic!("unexpected original Intent result: {other:?}"),
    }
}

fn original(frame: &[u8]) -> (u32, Vec<u8>) {
    if frame.len() < 647 || frame[0] != 1 || frame[345] > 1 || frame[522] > 127 {
        return (101, vec![]);
    }
    let count = u32::from_le_bytes(frame[643..647].try_into().unwrap()) as usize;
    if count > 4096 || frame.len() != 647 + 32 * count {
        return (101, vec![]);
    }
    let Ok(event) = Event::try_from_slice(&frame[..249]) else {
        return (101, vec![]);
    };
    let Event::Intent { id, .. } = &event else {
        unreachable!()
    };
    let cfg = ConfigurationV2 {
        network: frame[249..281].try_into().unwrap(),
        parameters: frame[281..313].try_into().unwrap(),
        genesis: frame[313..345].try_into().unwrap(),
        max_records: 4096,
    };
    let mut state = State::default();
    if frame[345] == 1 {
        state.anchor = Some(NativeBudgetAnchorV1::try_from_slice(&frame[346..522]).unwrap());
    }
    let flags = frame[522];
    let record_id: Hash = frame[523..555].try_into().unwrap();
    if flags & 1 != 0 {
        let mut statement = GenerationStatementV2::try_from_slice(&[0; 569]).unwrap();
        statement.original_deadline = OriginalDeadlineV2::try_from_slice(&frame[555..603]).unwrap();
        statement.chain_deadline = u64::from_le_bytes(frame[603..611].try_into().unwrap());
        statement
            .provider_operation
            .copy_from_slice(&frame[611..643]);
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
        state.records.insert(record_id, record);
    }
    for key in frame[647..].chunks_exact(32) {
        state.operations.insert(key.try_into().unwrap(), [0; 32]);
    }
    let old_len = state.operations.len();
    match state.apply(&event, &cfg) {
        Err(e) => (status(e), vec![]),
        Ok(()) => {
            let r = state.records.get(id).unwrap();
            let flags = 1
                | u8::from(r.intent) * 2
                | u8::from(r.job.is_some()) * 4
                | u8::from(r.verified.is_some()) * 8
                | u8::from(r.failure.is_some()) * 16
                | u8::from(r.cancel.is_some()) * 32
                | u8::from(r.settlement.is_some()) * 64;
            assert_eq!(state.operations.len(), old_len + 1);
            let op = r.statement.provider_operation;
            let selected = state.operations.get(&op).unwrap();
            let mut data = vec![flags];
            data.extend_from_slice(&borsh::to_vec(&state.anchor.unwrap()).unwrap());
            data.extend_from_slice(&op);
            data.extend_from_slice(selected);
            assert_eq!(&data[209..241], id);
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
