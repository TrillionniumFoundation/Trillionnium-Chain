use super::*;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("test id")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn sample(name: &str, next: &str, outcome: i64) -> WorldModelSampleV1 {
    WorldModelSampleV1 {
        sample_id: id(name),
        state_id: id("state"),
        action_id: id("action"),
        next_state_id: id(next),
        outcome: FixedQ32::from_raw(outcome),
        evidence_digest: digest(name),
    }
}

#[test]
fn pairing_survives_when_mean_and_next_state_marginals_are_identical() {
    let half = FixedQ32::ONE.raw() / 2;
    let rows = vec![sample("s1", "next-a", half), sample("s2", "next-b", -half)];
    let mut crossed = rows.clone();
    crossed[0].outcome = FixedQ32::from_raw(-half);
    crossed[1].outcome = FixedQ32::from_raw(half);
    let old = |rows| crate::fit_transition_model(id("model"), digest("dataset"), rows).unwrap();
    let (old_a, old_b) = (old(rows.clone()), old(crossed.clone()));
    assert_eq!(
        (
            &old_a.estimates[0].mean_outcome,
            &old_a.estimates[0].branches
        ),
        (
            &old_b.estimates[0].mean_outcome,
            &old_b.estimates[0].branches
        )
    );
    let joint = |rows| {
        let model = fit_joint_transition_model(id("model"), digest("dataset"), rows).unwrap();
        predict_joint_transition(&model, &id("state"), &id("action")).unwrap()
    };
    let (original_joint, crossed_joint) = (joint(rows), joint(crossed));
    let terminal_law = |row: &JointWorldModelPredictionV1| {
        row.atoms
            .iter()
            .map(|atom| {
                let continuation = if atom.next_state_id == id("next-a") {
                    half
                } else {
                    -half
                };
                (
                    atom.outcome.raw() + continuation,
                    atom.count,
                    atom.probability.raw(),
                )
            })
            .collect::<Vec<_>>()
    };
    let mass = ProbabilityQ32::ONE.raw() / 2;
    assert_eq!(
        terminal_law(&original_joint),
        vec![(2 * half, 1, mass), (-2 * half, 1, mass)]
    );
    assert_eq!(
        terminal_law(&crossed_joint),
        vec![(0, 1, mass), (0, 1, mass)]
    );
    assert_ne!(original_joint.model_digest, crossed_joint.model_digest);
}

#[test]
fn exact_duplicates_merge_with_sources_and_canonical_remainder_ties() {
    let rows = vec![
        sample("s6", "next-b", 0),
        sample("s2", "next-a", -1),
        sample("s4", "next-a", 1),
        sample("s1", "next-a", -1),
        sample("s5", "next-b", 0),
        sample("s3", "next-a", 1),
    ];
    let fit_rows = |rows| fit_joint_transition_model(id("model"), digest("dataset"), rows).unwrap();
    let model = fit_rows(rows.clone());
    let mut reversed = rows.clone();
    reversed.reverse();
    let (control, _) = WorkControlV1::new(60_000, 7).unwrap();
    let controlled = fit_joint_transition_model_controlled_v1(
        id("model"),
        digest("dataset"),
        reversed,
        &control,
    )
    .unwrap();
    assert_eq!(model, controlled);
    let row = predict_joint_transition(&model, &id("state"), &id("action")).unwrap();
    let atom = |next: &str, outcome, names: [&str; 2], probability| JointTransitionAtomV1 {
        next_state_id: id(next),
        outcome: FixedQ32::from_raw(outcome),
        count: 2,
        probability: ProbabilityQ32::from_raw(probability).unwrap(),
        sources: names
            .into_iter()
            .map(|name| JointSampleSourceV1 {
                sample_id: id(name),
                evidence_digest: digest(name),
            })
            .collect(),
    };
    assert_eq!(
        row.atoms,
        vec![
            atom("next-a", -1, ["s1", "s2"], 1_431_655_766),
            atom("next-a", 1, ["s3", "s4"], 1_431_655_765),
            atom("next-b", 0, ["s5", "s6"], 1_431_655_765),
        ]
    );
    assert_eq!(row.sample_count, 6);
    assert!(row.synthetic);
    assert_eq!(row.authority, AuthorityPosture::DENY_ALL);
    let mut relabelled = rows;
    relabelled[0].evidence_digest = digest("new-evidence");
    let changed =
        predict_joint_transition(&fit_rows(relabelled), &id("state"), &id("action")).unwrap();
    assert_ne!(row.estimate_digest, changed.estimate_digest);
    assert_ne!(row.model_digest, changed.model_digest);
}

#[test]
fn known_state_action_pairs_do_not_share_atoms_or_dataset_identity() {
    let first = sample("s1", "next-a", 0);
    let mut second = sample("s2", "next-b", 1);
    second.action_id = id("other-action");
    let mut third = sample("s3", "next-c", -1);
    third.state_id = id("other-state");
    let rows = vec![first, second, third];
    let model = fit_joint_transition_model(id("model"), digest("dataset"), rows.clone()).unwrap();
    for (state, action, next, outcome) in [
        ("state", "action", "next-a", 0),
        ("state", "other-action", "next-b", 1),
        ("other-state", "action", "next-c", -1),
    ] {
        let row = predict_joint_transition(&model, &id(state), &id(action)).unwrap();
        let law = row
            .atoms
            .iter()
            .map(|atom| {
                (
                    atom.next_state_id.clone(),
                    atom.outcome.raw(),
                    atom.count,
                    atom.probability,
                )
            })
            .collect::<Vec<_>>();
        assert_eq!(
            (row.sample_count, law),
            (1, vec![(id(next), outcome, 1, ProbabilityQ32::ONE)])
        );
    }
    let changed = fit_joint_transition_model(id("model"), digest("another-dataset"), rows).unwrap();
    let before = predict_joint_transition(&model, &id("state"), &id("action")).unwrap();
    let after = predict_joint_transition(&changed, &id("state"), &id("action")).unwrap();
    assert_eq!(before.atoms, after.atoms);
    assert_ne!(before.dataset_digest, after.dataset_digest);
    assert_ne!(before.model_digest, after.model_digest);
}

#[test]
fn unsupported_pairs_and_reused_evidence_are_not_new_observations() {
    let first = sample("s1", "next-a", 0);
    let fit_rows = |rows| fit_joint_transition_model(id("model"), digest("dataset"), rows);
    let mut second = sample("s2", "next-a", 0);
    second.action_id = id("another-action");
    second.evidence_digest = first.evidence_digest;
    assert_eq!(
        fit_rows(vec![first.clone(), second]),
        Err(WorldModelError::DuplicateEvidence)
    );
    assert_eq!(
        fit_rows(vec![first.clone(), first.clone()]),
        Err(WorldModelError::DuplicateSample("s1".into()))
    );
    let model = fit_rows(vec![first]).unwrap();
    for (state, action) in [("unknown", "action"), ("state", "unknown")] {
        assert_eq!(
            predict_joint_transition(&model, &id(state), &id(action)),
            Err(WorldModelError::UnsupportedStateAction)
        );
    }
    let invalid = sample("invalid", "next-a", FixedQ32::ONE.raw() + 1);
    assert_eq!(
        fit_rows(vec![invalid]),
        Err(WorldModelError::InvalidOutcome)
    );
}

#[test]
fn joint_support_cap_rejects_instead_of_coarsening_same_next_state() {
    let rows = (0..=MAX_JOINT_ATOMS)
        .map(|index| {
            sample(
                &format!("s{index}"),
                "next-a",
                i64::try_from(index).unwrap(),
            )
        })
        .collect();
    assert_eq!(
        fit_joint_transition_model(id("model"), digest("dataset"), rows),
        Err(WorldModelError::BranchLimit)
    );
}

#[test]
fn controlled_fit_honors_cancellation_and_final_group_budget() {
    let (control, cancel) = WorkControlV1::new(60_000, 1).unwrap();
    let rows = vec![sample("s1", "next-a", 0)];
    assert_eq!(
        fit_joint_transition_model_controlled_v1(
            id("model"),
            digest("dataset"),
            rows.clone(),
            &control,
        ),
        Err(WorldModelError::WorkControl(
            crate::WorkControlError::OperationBudgetExceeded
        ))
    );
    cancel.cancel();
    assert_eq!(
        fit_joint_transition_model_controlled_v1(id("model"), digest("dataset"), rows, &control),
        Err(WorldModelError::WorkControl(
            crate::WorkControlError::Cancelled
        ))
    );
}
