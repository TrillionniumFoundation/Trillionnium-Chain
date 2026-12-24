// Only the exact synthetic original fixture is used here; no live payment,
// production settings or authority-bearing operation is invoked.
#[test]
fn development_payment_report_native_bridge_reference() {
    let (_directory, mut store, mut owner, policy, claim) = setup(NativeBudgetLaneV1::Serving);
    store.reserve(&mut owner, claim.clone()).unwrap();
    let absent = store.claim_evidence_v1(claim.claim).unwrap();
    assert_eq!(
        absent
            .report_development_payment_projection_v1(|_| panic!("absent callback"))
            .unwrap(),
        absent.report().unwrap()
    );
    store
        .record_resources(
            claim.claim,
            NativeResourceOutcomeV1::Positive,
            Some(resources(NativeBudgetLaneV1::Serving, 2)),
        )
        .unwrap();
    owner.payment = Some(NativePaymentObservationV1 {
        anchor: owner.anchor,
        source: policy.source,
        subject: claim.subject,
        beneficiary: claim.beneficiary,
        operation: [90; 32],
        gross_escrow_debit: 20,
        beneficiary_credit: 18,
    });
    store
        .record_native_payment(&mut owner, claim.claim, [90; 32])
        .unwrap();
    let evidence = store.claim_evidence_v1(claim.claim).unwrap();
    let original = evidence.report().unwrap();
    let full = serde_json::to_vec(&original).unwrap();
    let expected = serde_json::to_vec(&original["historical_payment"]).unwrap();
    let checkpoint = store.evidence_checkpoint_v1().unwrap();
    let prior = store.report().unwrap();
    let frame = |p: &NativePaymentObservationV1| {
        let mut data = b"PMRPTV01".to_vec();
        data.extend(p.anchor.block);
        data.extend(p.anchor.state_root);
        data.extend(p.operation);
        for v in [
            p.anchor.height,
            p.anchor.generation,
            p.gross_escrow_debit,
            p.beneficiary_credit,
        ] {
            data.extend(v.to_le_bytes());
        }
        data
    };
    let typed = frame(evidence.historical_payment().unwrap());
    assert_eq!(typed.len(), 136);
    let target = std::env::var_os("TRNM_M12_DEVELOPMENT_CAPTURE").unwrap();
    if let Some(path) = std::env::var_os("TRNM_M12_DEVELOPMENT_NATIVE_BYTES") {
        let native = std::fs::read(path).unwrap();
        assert_eq!(native, expected);
        let selected = evidence
            .report_development_payment_projection_v1(|p| {
                assert_eq!(frame(p), typed);
                Ok(native)
            })
            .unwrap();
        assert_eq!(selected, original);
        assert_eq!(serde_json::to_vec(&selected).unwrap(), full);
    }
    assert_eq!(evidence.report().unwrap(), original);
    assert_eq!(store.evidence_checkpoint_v1().unwrap(), checkpoint);
    assert_eq!(store.report().unwrap(), prior);
    assert_eq!(original["execution_authority"], false);
    let mut result = b"M12DEV01".to_vec();
    result.extend(typed);
    result.extend((expected.len() as u32).to_le_bytes());
    result.extend(expected);
    result.extend((full.len() as u32).to_le_bytes());
    result.extend(full);
    std::fs::write(target, result).unwrap();
}
