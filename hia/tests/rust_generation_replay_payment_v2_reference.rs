// In-memory replay observation only. The original State::apply body is copied
// verbatim into this crate before this adapter; no payment is submitted.
use std::io::{self, Read, Write};

fn evaluate(r: &[u8]) -> (u32, Vec<u8>) {
    let event = Event::try_from_slice(&r[..354]).unwrap();
    let Event::Payment { observed, .. } = &event else {
        unreachable!()
    };
    let mut cfg_frame = Vec::from(&r[354..450]);
    cfg_frame.extend(16u32.to_le_bytes());
    let cfg = ConfigurationV2::try_from_slice(&cfg_frame).unwrap();
    let mut state = State {
        anchor: (r[450] != 0).then(|| NativeBudgetAnchorV1::try_from_slice(&r[451..627]).unwrap()),
        ..State::default()
    };
    let flags = r[627];
    let id: Hash = r[628..660].try_into().unwrap();
    if flags & 1 != 0 {
        let mut statement = GenerationStatementV2::try_from_slice(&[0; 569]).unwrap();
        statement.task.copy_from_slice(&r[660..692]);
        statement.provider.copy_from_slice(&r[692..724]);
        assert_eq!(id, statement.id().unwrap());
        state.records.insert(
            id,
            Record {
                statement,
                funding: NativeTaskPinV2 {
                    owner: [0; 32],
                    provider: [0; 32],
                    whole_obligation: u64::from_le_bytes(r[756..764].try_into().unwrap()),
                    deadline: 0,
                },
                intent: flags & 2 != 0,
                job: (flags & 4 != 0).then(|| ProviderJobV2::try_from_slice(&[0; 100]).unwrap()),
                verified: (flags & 8 != 0)
                    .then(|| IndependentFullVerdictV2::try_from_slice(&[0; 296]).unwrap()),
                failure: (flags & 16 != 0).then(|| FailureV2::try_from_slice(&[0; 34]).unwrap()),
                cancel: (flags & 32 != 0).then_some([0; 32]),
                settlement: (flags & 64 != 0).then(|| SettlementIntentV2 {
                    operation: r[724..756].try_into().unwrap(),
                    exact_wire: vec![],
                }),
                payment: (flags & 128 != 0).then_some(observed.clone()),
            },
        );
    }
    match state.apply(&event, &cfg) {
        Ok(()) => {
            let recorded = state.records.get(&id).unwrap().payment.as_ref().unwrap();
            assert_eq!(recorded, observed);
            assert_eq!(state.anchor, Some(observed.anchor));
            let mut body = vec![flags | 128];
            body.extend(borsh::to_vec(&state.anchor.unwrap()).unwrap());
            body.extend_from_slice(&id);
            body.extend(borsh::to_vec(recorded).unwrap());
            (0, body)
        }
        Err(e) => (
            match e {
                NativeBudgetErrorV1::Invalid("GENERATION_NATIVE_CONTEXT") => 1,
                NativeBudgetErrorV1::Invalid("GENERATION_STALE_OWNER_SNAPSHOT") => 2,
                NativeBudgetErrorV1::Invalid("GENERATION_UNKNOWN") => 3,
                NativeBudgetErrorV1::Invalid("GENERATION_PAYMENT_FENCE") => 4,
                NativeBudgetErrorV1::Invalid("GENERATION_CANONICAL_PAYMENT_BINDING") => 5,
                other => panic!("unexpected original payment result: {other:?}"),
            },
            vec![],
        ),
    }
}

fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut out = io::stdout().lock();
    assert_eq!(input.len() % 764, 0);
    for r in input.chunks_exact(764) {
        let (status, body) = evaluate(r);
        out.write_all(&status.to_le_bytes())?;
        out.write_all(&body)?;
    }
    Ok(())
}
