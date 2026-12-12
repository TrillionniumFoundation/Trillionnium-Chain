// Included only in the disposable, exact original Rust adoption owner.
fn native_adoption_observe(
    source: u8,
    decision: &Decision,
    catalog: &Catalog,
    history: &BTreeSet<CellVersionCommitmentV1>,
) -> CellResultV1<Option<CellVersionCommitmentV1>> {
    let result = transition(decision, catalog, history);
    let retained = catalog.get(&decision.candidate);
    let selected = decision.before.selected;
    let parent = retained.and_then(|candidate| candidate.parent);
    let mut frame = b"CAD1".to_vec();
    frame.extend([
        decision.action as u8,
        u8::from(retained.is_some()),
        u8::from(selected.is_some()),
        u8::from(parent.is_some()),
        u8::from(history.contains(&decision.candidate)),
    ]);
    frame.extend(decision.candidate);
    frame.extend(selected.unwrap_or([0; 64]));
    frame.extend(parent.unwrap_or([0; 64]));
    let code = match &result {
        Ok(None) => 0,
        Ok(v) if *v == selected => 1,
        Ok(v) if *v == Some(decision.candidate) => 2,
        Err(CellErrorV1::Invalid("adoption candidate missing")) => 10,
        Err(CellErrorV1::Invalid("adoption requires a different selected candidate")) => 11,
        Err(CellErrorV1::Invalid("adoption current parent required")) => 12,
        Err(CellErrorV1::Invalid("adoption defer selected candidate")) => 13,
        Err(CellErrorV1::Invalid("adoption retain current required")) => 14,
        Err(CellErrorV1::Invalid("adoption rollback retained selection required")) => 15,
        _ => panic!("unrecognized original adoption transition result: {result:?}"),
    };
    let raw: String = frame.iter().map(|b| format!("{b:02x}")).collect();
    println!("HIA_ADOPTION_TRANSITION {source} {code} {raw}");
    result
}

#[test]
fn native_adoption_transition_original_relations() {
    native_receipt_original_boundaries();
    native_replay_evidence_original_boundaries();
    use crate::cell::version::tests::fixture;
    let (_dir, _store, version) = fixture();
    let key = [17; 64];
    let mut other = key;
    other[63] = 19;
    let third = [29; 64];
    for action in [
        CellAdoptionActionV1::Adopt, CellAdoptionActionV1::Defer,
        CellAdoptionActionV1::Retain, CellAdoptionActionV1::Rollback,
    ] {
        for selected in [None, Some(key), Some(other), Some(third)] {
            for parent in [None, Some(key), Some(other), Some(third)] {
                for present in [false, true] {
                    for historical in [false, true] {
                        let catalog = if present {
                            BTreeMap::from([(key, Candidate {
                                parent, version: version.clone(), observations: BTreeSet::new(),
                            })])
                        } else {
                            Catalog::new()
                        };
                        let history = if historical { BTreeSet::from([key]) } else { BTreeSet::new() };
                        let d = Decision {
                            request: [1; 32],
                            before: CellAdoptionSnapshotV1 {
                                policy: [2; 64], revision: 1, selected, history: [3; 64],
                            },
                            action, candidate: key, review: [4; 64],
                        };
                        let _ = native_adoption_observe(0, &d, &catalog, &history);
                    }
                }
            }
        }
    }
}

fn native_receipt_observe(
    phase: u8,
    decision: Decision,
    selected: Option<CellVersionCommitmentV1>,
    evidence: &[u8],
    evidence_digest: CellVersionCommitmentV1,
) -> CellResultV1<CellAdoptionReceiptV1> {
    let encoded = decision.encode();
    let receipt = CellAdoptionReceiptV1::new(decision, selected, evidence_digest)?;
    assert!(!evidence.is_empty() && evidence.len() <= 1024 && evidence.len() % 64 == 0);
    let mut frame = b"CAR1".to_vec();
    frame.extend((encoded.len() as u16).to_be_bytes());
    frame.extend([(evidence.len() / 64) as u8, u8::from(selected.is_some())]);
    frame.extend(encoded);
    frame.extend(evidence);
    if let Some(selected) = selected {
        frame.extend(selected);
    }
    let mut output = receipt.evidence_set_commitment().to_vec();
    output.extend(receipt.after().encode());
    let hex = |raw: Vec<u8>| -> String { raw.iter().map(|b| format!("{b:02x}")).collect() };
    println!("HIA_ADOPTION_RECEIPT {phase} {} {}", hex(frame), hex(output));
    Ok(receipt)
}

fn native_receipt_original_boundaries() {
    for before in [None, Some([3; 64])] {
        for selected in [None, Some([4; 64])] {
            for count in [1, 16u8] {
                let evidence = (1..=count).flat_map(|i| [i; 64]).collect::<Vec<_>>();
                let decision = Decision {
                    request: [1; 32],
                    before: CellAdoptionSnapshotV1 {
                        policy: [2; 64], revision: 255, selected: before, history: [5; 64],
                    },
                    action: CellAdoptionActionV1::Adopt,
                    candidate: [6; 64],
                    review: [7; 64],
                };
                let digest = evidence_set(decision.candidate, &evidence);
                let mut overflowing = decision.clone();
                overflowing.before.revision = u64::MAX;
                assert!(matches!(CellAdoptionReceiptV1::new(overflowing, selected, digest),
                                  Err(CellErrorV1::Invalid("adoption revision overflow"))));
                native_receipt_observe(0, decision, selected, &evidence, digest).unwrap();
            }
        }
    }
}


fn native_replay_evidence(
    phase: u8,
    raw: &[u8],
    held: &BTreeSet<CellVersionCommitmentV1>,
) -> CellResultV1<()> {
    let result = check_evidence(raw, held);
    let code = match &result {
        Ok(()) => 0,
        Err(CellErrorV1::Invalid("adoption decision evidence count")) => 10,
        Err(CellErrorV1::Invalid("adoption decision evidence membership/order")) => 11,
        _ => panic!("Unexpected frozen evidence retval: {result:?}"),
    };
    assert!(held.len() <= MAX_OBSERVATIONS && raw.len() <= 1088);
    let mut frame = b"RAE1".to_vec();
    frame.extend((raw.len() as u16).to_le_bytes());
    frame.extend([held.len() as u8, 0]);
    frame.extend(raw);
    frame.extend(observation_bytes(held));
    println!("HIA_ADOPTION_REPLAY_EVIDENCE {phase} {code} {}", hex::encode(frame));
    result
}

fn native_replay_evidence_original_boundaries() {
    let key = |last| { let mut id = [0x41; 64]; id[63] = last; id };
    let held = (1..=16).map(key).collect::<BTreeSet<_>>();
    let flat = |ids: &[u8]| ids.iter().flat_map(|&v| key(v)).collect::<Vec<_>>();
    let empty = BTreeSet::new();
    let cases = [
        (vec![], &held), (vec![0; 63], &held), (vec![0; 65], &held),
        (vec![0; 1088], &held), (flat(&[1]), &held),
        (flat(&[1,8,16]), &held), (observation_bytes(&held), &held),
        (flat(&[1,1]), &held), (flat(&[16,1]), &held),
        (flat(&[1,17]), &held), (flat(&[1]), &empty),
    ];
    for (bytes, typed_members) in cases {
        let _ = native_replay_evidence(0, &bytes, typed_members);
    }
}
