// Disposable observation only. The original calculation and SQLite owner
// remain in the original method; this helper neither queries nor updates SQL.
fn reference_binding(
    row: &Lifecycle,
    expected: &Reservation,
    outcome: u64,
    cursor: Option<u64>,
    reason: &str,
) -> bool {
    __PINNED_ORIGINAL_PREDICATE__
}

fn binding_frame(
    row: &Lifecycle,
    expected: &Reservation,
    outcome: u64,
    cursor: Option<u64>,
    reason: &str,
) -> Vec<u8> {
    fn numbers(buf: &mut Vec<u8>, a: u64, b: u64) {
        buf.extend(a.to_le_bytes());
        buf.extend(b.to_le_bytes());
    }
    fn string(buf: &mut Vec<u8>, field: &str, pad: u8) {
        assert!(field.len() <= 96);
        buf.extend(field.as_bytes());
        buf.resize(buf.len() + (96 - field.len()), pad);
    }
    let mut frame = b"RCL1".to_vec();
    frame.extend([
        u8::from(expected.operation.is_some()),
        u8::from(cursor.is_some()),
        u8::from(row.cursor.is_some()),
        0,
        u8::try_from(reason.len()).unwrap(),
        u8::try_from(row.reason.len()).unwrap(),
        0, 0, 0, 0, 0, 0,
    ]);
    frame.extend(expected.operation.unwrap_or(-17).to_le_bytes());
    frame.extend(expected.old);
    frame.extend(expected.target);
    numbers(&mut frame, expected.generation, expected.old_slot);
    frame.extend(expected.old_root);
    frame.extend(expected.owner_context);
    numbers(&mut frame, outcome, cursor.unwrap_or(0xfedc_ba98_7654_3210));
    string(&mut frame, reason, 0x45);
    frame.extend(row.operation.to_le_bytes());
    frame.extend(row.old);
    frame.extend(row.target);
    numbers(&mut frame, row.generation, row.old_slot);
    frame.extend(row.old_root);
    frame.extend(row.owner_context);
    numbers(&mut frame, row.outcome, row.cursor.unwrap_or(0x789a_bcde_f012_3456));
    string(&mut frame, &row.reason, 0x58);
    assert_eq!(frame.len(), 544);
    frame
}

fn report_binding(
    row: &Lifecycle,
    expected: &Reservation,
    outcome: u64,
    cursor: Option<u64>,
    reason: &str,
    fixture: u8,
) {
    let frame = binding_frame(row, expected, outcome, cursor, reason);
    let verdict = if reference_binding(row, expected, outcome, cursor, reason) { 0 } else { 1 };
    let line: String = frame.iter().map(|b| format!("{b:02x}")).collect();
    println!("HIA_RCL1 {fixture} {verdict} {line}");
}

fn observe_lifecycle_binding(
    row: &Lifecycle, expected: &Reservation, outcome: u64, cursor: Option<u64>, reason: &str,
) {
    report_binding(row, expected, outcome, cursor, reason, 0);
    // Synthetic typed negative controls start from a real SQLite readback
    // after the original decoder. They never reach SQL or alter the original.
    for fixture in 1..=10 {
        let mut alter = Lifecycle {
            operation: row.operation,
            old: row.old,
            target: row.target,
            generation: row.generation,
            old_slot: row.old_slot,
            old_root: row.old_root,
            owner_context: row.owner_context,
            outcome: row.outcome,
            cursor: row.cursor,
            reason: row.reason.clone(),
        };
        match fixture {
            1 => alter.operation ^= 128,
            2 => alter.old[0] ^= 1,
            3 => alter.target[31] ^= 1,
            4 => alter.generation ^= 1 << 32,
            5 => alter.old_slot ^= 1,
            6 => alter.old_root[0] ^= 1,
            7 => alter.owner_context[31] ^= 1,
            8 => alter.outcome ^= 1 << 63,
            9 => alter.cursor = row.cursor.map_or(Some(0), |_| None),
            10 => {
                alter.reason = if row.reason.is_empty() {
                    "LOCAL_CANCELLED".into()
                } else {
                    "X".repeat(row.reason.len())
                };
            }
            _ => unreachable!(),
        }
        report_binding(&alter, expected, outcome, cursor, reason, fixture);
    }
    // Independently distinguish cursor field equality from presence and
    // unchanged UTF-8 byte slices from equal capacities.
    if let Some(current) = row.cursor {
        report_binding(row, expected, outcome, Some(current ^ 1), reason, 11);
    }
}
