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
