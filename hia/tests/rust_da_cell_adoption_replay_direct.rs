// Included only in the frozen temporary private selected-task fixture.
#[cfg(test)]
fn native_consume_held_replay(
    phase: u8,
    raw: &[u8],
    observations: &BTreeSet<CellVersionCommitmentV1>,
) -> CellResultV1<()> {
    use std::io::{Read, Write};
    use std::sync::atomic::{AtomicUsize, Ordering};

    static NEXT: AtomicUsize = AtomicUsize::new(0);
    // The unchanged Rust predicate remains an independently checked reference.
    let original = native_replay_evidence(phase, raw, observations);
    assert!(raw.len() <= 1088 && observations.len() <= MAX_OBSERVATIONS);
    let mut wire = b"RAE1".to_vec();
    wire.extend((raw.len() as u16).to_le_bytes());
    wire.extend([observations.len() as u8, 0]);
    wire.extend(raw);
    wire.extend(observation_bytes(observations));
    assert!(wire.len() <= 2120);
    let seq = NEXT.fetch_add(1, Ordering::SeqCst);
    assert!(seq < 64);
    println!("HIA_RAE_DIRECT_REQUEST {seq} {}", hex::encode(&wire));
    std::io::stdout().flush().expect("private RAE1 request");
    let mut response = [0u8; 8];
    std::io::stdin().lock().read_exact(&mut response).expect("private RAE1 response");
    assert_eq!(u32::from_le_bytes(response[..4].try_into().unwrap()) as usize, seq);
    let got = u32::from_le_bytes(response[4..].try_into().unwrap());
    let checked = match got {
        0 => Ok(()),
        10 => Err(CellErrorV1::Invalid("adoption decision evidence count")),
        11 => Err(CellErrorV1::Invalid("adoption decision evidence membership/order")),
        _ => panic!("unexpected Direct RAE1 fixture status"),
    };
    match (&original, &checked) {
        (Ok(()), Ok(())) => (),
        (Err(CellErrorV1::Invalid(a)), Err(CellErrorV1::Invalid(b))) => assert_eq!(a,b),
        _ => panic!("Direct RAE1 fixture differs from original held-row check"),
    }
    println!("HIA_ADOPTION_REPLAY_CONSUMED {phase} {got} {}", hex::encode(wire));
    checked
}
