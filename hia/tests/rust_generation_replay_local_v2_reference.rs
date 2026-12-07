// Appended only to a SHA-bound, byte-for-byte copy of the actual retained
// value/State::apply definitions. Fixtures operate on in-memory typed state.
use std::io::{self, Read, Write};

fn status(error: NativeBudgetErrorV1) -> u32 {
    match error {
        NativeBudgetErrorV1::Invalid("GENERATION_UNKNOWN") => 1,
        NativeBudgetErrorV1::Invalid("GENERATION_PROVIDER_IDENTITY") => 2,
        NativeBudgetErrorV1::Invalid("GENERATION_JOB_REPLAY") => 3,
        NativeBudgetErrorV1::Invalid("GENERATION_TERMINAL_REPLAY") => 4,
        NativeBudgetErrorV1::Invalid("GENERATION_UNKNOWN_FULL_RESERVATION") => 5,
        NativeBudgetErrorV1::Invalid("GENERATION_CANCEL_TOO_LATE") => 6,
        other => panic!("unexpected original reducer result: {other:?}"),
    }
}

fn original(frame: &[u8]) -> (u32, u8, Vec<u8>) {
    let tag = frame[129];
    let flags = frame[0];
    let record_id: Hash = frame[1..33].try_into().unwrap();
    let mut state = State::default();
    if flags & 1 != 0 {
        let mut statement = GenerationStatementV2::try_from_slice(&[0; 569]).unwrap();
        statement.provider_namespace.copy_from_slice(&frame[33..65]);
        statement.provider_operation.copy_from_slice(&frame[65..97]);
        statement.request_digest.copy_from_slice(&frame[97..129]);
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
    if !matches!(tag, 2 | 4 | 5) {
        return (101, 0, vec![]);
    }
    let Ok(event) = Event::try_from_slice(&frame[129..]) else {
        return (101, 0, vec![]);
    };
    let cfg = ConfigurationV2 {
        network: [0; 32],
        parameters: [0; 32],
        genesis: [0; 32],
        max_records: 1,
    };
    match state.apply(&event, &cfg) {
        Err(e) => (status(e), 0, vec![]),
        Ok(()) => {
            let r = state.records.get(&record_id).unwrap();
            let fields = 1
                | u8::from(r.intent) * 2
                | u8::from(r.job.is_some()) * 4
                | u8::from(r.verified.is_some()) * 8
                | u8::from(r.failure.is_some()) * 16
                | u8::from(r.cancel.is_some()) * 32
                | u8::from(r.settlement.is_some()) * 64;
            let updated = match tag {
                2 => borsh::to_vec(r.job.as_ref().unwrap()),
                4 => borsh::to_vec(r.failure.as_ref().unwrap()),
                5 => borsh::to_vec(r.cancel.as_ref().unwrap()),
                _ => unreachable!(),
            }
            .unwrap();
            (0, fields, updated)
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
        let (result, flags, payload) = original(&data[4..4 + len]);
        out.write_all(&result.to_le_bytes())?;
        out.write_all(&[flags])?;
        out.write_all(&(payload.len() as u32).to_le_bytes())?;
        out.write_all(&payload)?;
        data = &data[4 + len..];
    }
    Ok(())
}
