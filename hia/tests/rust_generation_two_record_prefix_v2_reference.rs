// Appended to exact retained original State::apply declarations.
use std::io::{self, Read, Write};

fn run(raw: &[u8]) -> (u32, Vec<u8>) {
    let a = u32::from_le_bytes(raw[100..104].try_into().unwrap()) as usize;
    let b = u32::from_le_bytes(raw[104..108].try_into().unwrap()) as usize;
    let ends = [108, 974, 1840, 2089, 2338, 2338 + a, 2338 + a + b];
    if raw.len() != ends[6] {
        return (101, vec![]);
    }
    let cfg = ConfigurationV2::try_from_slice(&raw[..100]).unwrap();
    let mut state = State::default();
    let mut order = vec![];
    for i in 0..6 {
        let event = Event::try_from_slice(&raw[ends[i]..ends[i + 1]]).unwrap();
        let mut repeated = false;
        match &event {
            Event::Prepare { statement, .. } => order.push(statement.id().unwrap()),
            Event::Intent { id, .. } => repeated = state.records.get(id).is_some_and(|r| r.intent),
            Event::BindJob { id, .. } => {
                repeated = state.records.get(id).is_some_and(|r| r.job.is_some())
            }
            _ => unreachable!(),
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
                other => panic!("outside measured semantic envelope: {other:?}"),
            };
            return (rc, vec![]);
        }
    }
    let mut out = vec![];
    for id in order {
        let record = &state.records[&id];
        out.push(1 | u8::from(record.intent) * 2 | u8::from(record.job.is_some()) * 4);
        out.extend_from_slice(&id);
    }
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
