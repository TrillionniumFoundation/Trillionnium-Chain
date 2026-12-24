// Included only in the exact temporary original adopter unit-test build.
#[cfg(test)]
fn native_consume_held_replay(
    phase: u8,
    raw: &[u8],
    observations: &BTreeSet<CellVersionCommitmentV1>,
) -> CellResultV1<()> {
    // Record the original immutable row to an independent old check before
    // handing the matching result back through the original checked caller.
    let original = native_replay_evidence(phase, raw, observations);
    assert!(raw.len() <= 1088 && observations.len() <= MAX_OBSERVATIONS);
    let mut wire = b"RAE1".to_vec();
    wire.extend((raw.len() as u16).to_le_bytes());
    wire.extend([observations.len() as u8, 0]);
    wire.extend(raw);
    wire.extend(observation_bytes(observations));
    let mut output = [0xa5; 17];
    let mut scratch = [0xc3; 23];
    let got = trnm_adoption_replay_static_bridge::check(&wire, &mut output, &mut scratch);
    assert_eq!(output, [0xa5; 17]);
    assert_eq!(scratch, [0xc3; 23]);
    let checked = match got {
        0 => Ok(()),
        10 => Err(CellErrorV1::Invalid("adoption decision evidence count")),
        11 => Err(CellErrorV1::Invalid("adoption decision evidence membership/order")),
        _ => panic!("unexpected native RAE1 fixture status {got}"),
    };
    match (&original, &checked) {
        (Ok(()), Ok(())) => (),
        (Err(CellErrorV1::Invalid(a)), Err(CellErrorV1::Invalid(b))) => assert_eq!(a,b),
        _ => panic!("native RAE1 fixture differs from the original held-row check"),
    }
    println!("HIA_ADOPTION_REPLAY_CONSUMED {phase} {got} {}", hex::encode(wire));
    checked
}

#[test]
fn native_consumed_held_replay_typed_boundaries() {
    let retained = BTreeSet::from([[1; 64], [5; 64]]);
    assert!(native_consume_held_replay(0,&[1; 64],&retained).is_ok());
    assert!(matches!(native_consume_held_replay(0,&[],&retained),
                     Err(CellErrorV1::Invalid("adoption decision evidence count"))));
    assert!(matches!(native_consume_held_replay(0,&[2; 64],&retained),
                     Err(CellErrorV1::Invalid("adoption decision evidence membership/order"))));
}
