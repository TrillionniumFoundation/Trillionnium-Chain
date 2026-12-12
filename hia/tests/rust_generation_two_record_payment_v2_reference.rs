// Appended to exact retained original State::apply declarations.
use std::io::{self, Read, Write};

fn run(raw: &[u8]) -> (u32, Vec<u8>) {
    let b1 = u32::from_le_bytes(raw[116..120].try_into().unwrap()) as usize;
    let b2 = u32::from_le_bytes(raw[120..124].try_into().unwrap()) as usize;
    let widths: Vec<usize> = raw[..16]
        .chunks_exact(4)
        .map(|p| u32::from_le_bytes(p.try_into().unwrap()) as usize)
        .collect();
    let mut ends = vec![124, 990, 1856, 2105, 2354, 2354 + b1, 2354 + b1 + b2];
    for width in widths {
        ends.push(*ends.last().unwrap() + width);
    }
    ends.push(ends[10] + 354);
    ends.push(ends[11] + 354);
    if raw.len() != ends[12] {
        return (101, vec![]);
    }
    let cfg = ConfigurationV2::try_from_slice(&raw[16..116]).unwrap();
    let mut state = State::default();
    let mut order = vec![];
    for i in 0..12 {
        let event = Event::try_from_slice(&raw[ends[i]..ends[i + 1]]).unwrap();
        let mut repeated = false;
        match &event {
            Event::Prepare { statement, .. } => order.push(statement.id().unwrap()),
            Event::Intent { id, .. } => repeated = state.records.get(id).is_some_and(|r| r.intent),
            Event::BindJob { id, .. } => {
                repeated = state.records.get(id).is_some_and(|r| r.job.is_some())
            }
            _ => {}
        }
        if let Err(e) = state.apply(&event, &cfg) {
            let rc = match (i, e) {
                (0..=1, NativeBudgetErrorV1::Invalid("GENERATION_NATIVE_CONTEXT")) => 1001,
                (0..=1, NativeBudgetErrorV1::Invalid("GENERATION_STALE_OWNER_SNAPSHOT")) => 1002,
                (0..=1, NativeBudgetErrorV1::Invalid("GENERATION_CLOCK_CONTINUITY_UNKNOWN")) => {
                    1004
                }
                (0..=1, NativeBudgetErrorV1::Invalid("GENERATION_ORIGINAL_DEADLINE")) => 1005,
                (0..=1, NativeBudgetErrorV1::Invalid("GENERATION_TASK_REPLAY")) => 1006,
                (0..=1, NativeBudgetErrorV1::Invalid("GENERATION_NATIVE_PIN")) => 1007,
                (2..=3, NativeBudgetErrorV1::Invalid("GENERATION_STALE_OWNER_SNAPSHOT")) => 2002,
                (2..=3, NativeBudgetErrorV1::Invalid("GENERATION_UNKNOWN")) => 2003,
                (2..=3, NativeBudgetErrorV1::Invalid("GENERATION_CLOCK_CONTINUITY_UNKNOWN")) => {
                    2004
                }
                (2..=3, NativeBudgetErrorV1::Invalid("GENERATION_ORIGINAL_DEADLINE")) => 2005,
                (2..=3, NativeBudgetErrorV1::Invalid("GENERATION_DISPATCH_FENCE")) => 2006,
                (4..=5, NativeBudgetErrorV1::Invalid("GENERATION_UNKNOWN")) => 1,
                (4..=5, NativeBudgetErrorV1::Invalid("GENERATION_PROVIDER_IDENTITY")) => 2,
                (4..=5, NativeBudgetErrorV1::Invalid("GENERATION_JOB_REPLAY")) if repeated => 4,
                (6..=7, NativeBudgetErrorV1::Invalid("GENERATION_NATIVE_CONTEXT")) => 3001,
                (6..=7, NativeBudgetErrorV1::Invalid("GENERATION_STALE_OWNER_SNAPSHOT")) => 3002,
                (6..=7, NativeBudgetErrorV1::Invalid("GENERATION_UNKNOWN")) => 3003,
                (6..=7, NativeBudgetErrorV1::Invalid("GENERATION_CLOCK_CONTINUITY_UNKNOWN")) => {
                    3004
                }
                (6..=7, NativeBudgetErrorV1::Invalid("GENERATION_ORIGINAL_DEADLINE")) => 3005,
                (6..=7, NativeBudgetErrorV1::Invalid("GENERATION_VERIFICATION_FENCE")) => 3006,
                (6..=7, NativeBudgetErrorV1::Invalid("GENERATION_FULL_VERDICT_BINDING")) => 3007,
                (8..=9, NativeBudgetErrorV1::Invalid("GENERATION_NATIVE_CONTEXT")) => 4001,
                (8..=9, NativeBudgetErrorV1::Invalid("GENERATION_STALE_OWNER_SNAPSHOT")) => 4002,
                (8..=9, NativeBudgetErrorV1::Invalid("GENERATION_UNKNOWN")) => 4003,
                (8..=9, NativeBudgetErrorV1::Invalid("GENERATION_CLOCK_CONTINUITY_UNKNOWN")) => {
                    4004
                }
                (8..=9, NativeBudgetErrorV1::Invalid("GENERATION_ORIGINAL_DEADLINE")) => 4005,
                (8..=9, NativeBudgetErrorV1::Invalid("GENERATION_SETTLEMENT_FENCE")) => 4006,
                (10..=11, NativeBudgetErrorV1::Invalid("GENERATION_NATIVE_CONTEXT")) => 5001,
                (10..=11, NativeBudgetErrorV1::Invalid("GENERATION_STALE_OWNER_SNAPSHOT")) => 5002,
                (10..=11, NativeBudgetErrorV1::Invalid("GENERATION_UNKNOWN")) => 5003,
                (10..=11, NativeBudgetErrorV1::Invalid("GENERATION_PAYMENT_FENCE")) => 5004,
                (10..=11, NativeBudgetErrorV1::Invalid("GENERATION_CANONICAL_PAYMENT_BINDING")) => {
                    5005
                }
                other => panic!("outside measured semantic envelope: {other:?}"),
            };
            return (rc, vec![]);
        }
    }
    let mut out = vec![];
    let mut operations = vec![];
    for id in order {
        let record = &state.records[&id];
        out.push(
            1 | u8::from(record.intent) * 2
                | u8::from(record.job.is_some()) * 4
                | u8::from(record.verified.is_some()) * 8
                | u8::from(record.settlement.is_some()) * 64
                | u8::from(record.payment.is_some()) * 128,
        );
        out.extend_from_slice(&id);
        operations.extend_from_slice(&record.settlement.as_ref().unwrap().operation);
    }
    assert_eq!(state.operations.len(), 4);
    out.extend_from_slice(&borsh::to_vec(&state.anchor.unwrap()).unwrap());
    out.extend_from_slice(&operations);
    (0, out)
}

fn main() -> io::Result<()> {
    let mut bytes = Vec::new();
    io::stdin().read_to_end(&mut bytes)?;
    let mut input = bytes.as_slice();
    let mut out = io::stdout().lock();
    while !input.is_empty() {
        let size = u32::from_le_bytes(input[..4].try_into().unwrap()) as usize;
        let (rc, data) = run(&input[4..4 + size]);
        out.write_all(&rc.to_le_bytes())?;
        out.write_all(&data)?;
        input = &input[4 + size..];
    }
    Ok(())
}
