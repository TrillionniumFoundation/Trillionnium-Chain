// Appended to verbatim, SHA-bound native_generation_budget_v2.rs definitions.
use std::io::{self, Read, Write};

fn evaluate(frame: &[u8]) -> (u32, Vec<u8>) {
    let event = Event::try_from_slice(&frame[..866]).unwrap();
    let Event::Prepare {
        anchor,
        statement,
        funding,
        ..
    } = &event
    else {
        unreachable!();
    };
    let cfg = ConfigurationV2::try_from_slice(&frame[866..966]).unwrap();
    let mut state = State {
        anchor: (frame[966] != 0)
            .then(|| NativeBudgetAnchorV1::try_from_slice(&frame[967..1143]).unwrap()),
        ..State::default()
    };
    let count = u32::from_le_bytes(frame[1143..1147].try_into().unwrap()) as usize;
    assert_eq!(frame.len(), 1147 + count * 64);
    for row in frame[1147..].chunks_exact(64) {
        let record: Hash = row[..32].try_into().unwrap();
        let task: Hash = row[32..].try_into().unwrap();
        assert!(state.tasks.insert(task, record).is_none());
        assert!(
            state
                .records
                .insert(
                    record,
                    Record {
                        statement: (**statement).clone(),
                        funding: funding.clone(),
                        intent: false,
                        job: None,
                        verified: None,
                        failure: None,
                        cancel: None,
                        settlement: None,
                        payment: None,
                    }
                )
                .is_none()
        );
    }
    match state.apply(&event, &cfg) {
        Ok(()) => {
            let id = statement.id().unwrap();
            assert_eq!(state.anchor, Some(*anchor));
            assert_eq!(state.records.len(), count + 1);
            assert_eq!(state.tasks.get(&statement.task), Some(&id));
            let actual = state.records.get(&id).unwrap();
            assert_eq!(actual.statement, **statement);
            assert_eq!(actual.funding, *funding);
            assert!(!actual.intent);
            let mut out = Vec::from(id);
            out.extend_from_slice(&actual.statement.task);
            out.extend(borsh::to_vec(&state.anchor.unwrap()).unwrap());
            (0, out)
        }
        Err(e) => (
            match e {
                NativeBudgetErrorV1::Invalid("GENERATION_NATIVE_CONTEXT") => 1,
                NativeBudgetErrorV1::Invalid("GENERATION_STALE_OWNER_SNAPSHOT") => 2,
                NativeBudgetErrorV1::Invalid("GENERATION_STATEMENT") => 3,
                NativeBudgetErrorV1::Invalid("GENERATION_CLOCK_CONTINUITY_UNKNOWN") => 4,
                NativeBudgetErrorV1::Invalid("GENERATION_ORIGINAL_DEADLINE") => 5,
                NativeBudgetErrorV1::Invalid("GENERATION_TASK_REPLAY") => 6,
                NativeBudgetErrorV1::Invalid("GENERATION_NATIVE_PIN") => 7,
                other => panic!("unexpected original prepare result: {other:?}"),
            },
            vec![],
        ),
    }
}

fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut rest = input.as_slice();
    let mut out = io::stdout().lock();
    while !rest.is_empty() {
        let len = u32::from_le_bytes(rest[..4].try_into().unwrap()) as usize;
        let (status, body) = evaluate(&rest[4..4 + len]);
        out.write_all(&status.to_le_bytes())?;
        out.write_all(&body)?;
        rest = &rest[4 + len..];
    }
    Ok(())
}
