// Test-only witness injected into an isolated copy of the original module.
#[test]
fn current_payment_report_reference() {
    use std::io::Write;
    let path = std::env::var_os("TRNM_PAYMENT_REPORT_CAPTURE").unwrap();
    let mut out = std::fs::File::create(path).unwrap();
    out.write_all(b"PRREFV01").unwrap();
    let values = [0u64, 1, 9, 10, 99, 100, 999, 1_000, 9_999,
        10_000, u32::MAX as u64, u32::MAX as u64 + 1, 1u64 << 63,
        u64::MAX - 1, u64::MAX];
    for (i, amount) in values.iter().enumerate() {
        // Every row is a public synthetic typed observation, not an authorized
        // payment or journal insertion. Exercise the real private formatter.
        let mut block = [0u8; 32];
        let mut state_root = [0u8; 32];
        let mut operation = [0u8; 32];
        for j in 0..32 {
            block[j] = (j as u8).wrapping_mul(17).wrapping_add(i as u8);
            state_root[j] = 255u8.wrapping_sub(block[j]);
            operation[j] = (j as u8).wrapping_mul(29).wrapping_add(3);
        }
        let value = NativePaymentObservationV1 {
            anchor: NativeBudgetAnchorV1 {
                network: [1;32], parameters: [2;32], genesis: [3;32],
                block, state_root, height: *amount, generation: values[(i+4)%values.len()],
            },
            source: NativeFundingSourceV1::Task([6;32]),
            subject: [7;32], beneficiary: [8;32], operation,
            gross_escrow_debit: values[(i+8)%values.len()],
            beneficiary_credit: values[(i+12)%values.len()],
        };
        let mut frame = b"PMRPTV01".to_vec();
        frame.extend(block);
        frame.extend(state_root);
        frame.extend(operation);
        for item in [value.anchor.height, value.anchor.generation,
            value.gross_escrow_debit, value.beneficiary_credit] {
            frame.extend(item.to_le_bytes());
        }
        assert_eq!(frame.len(),136);
        let expected = serde_json::to_vec(&payment_report(&value)).unwrap();
        out.write_all(&frame).unwrap();
        out.write_all(&(expected.len() as u32).to_le_bytes()).unwrap();
        out.write_all(&expected).unwrap();
    }
    // Existing ordinary readback still owns absence and authority truth.
    let directory = tempfile::tempdir().unwrap();
    let (store, _) = fixture(&directory.path().join("budget.sqlite"));
    let claim = store.claim_evidence_v1([11;32]).unwrap();
    let report = claim.report().unwrap();
    assert_eq!(report["historical_payment"], serde_json::Value::Null);
    assert_eq!(report["execution_authority"], false);
}
