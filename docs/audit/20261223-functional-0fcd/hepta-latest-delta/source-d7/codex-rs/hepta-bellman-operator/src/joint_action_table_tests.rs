use super::*;
use codex_hepta_types::FixedQ32;

use crate::WorldModelSampleV1;
use crate::fit_joint_transition_model;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}

fn model(rows: &[(&str, &str, i64)]) -> JointWorldModelV1 {
    let samples = rows
        .iter()
        .enumerate()
        .map(
            |(sample_index, (action, successor, outcome))| WorldModelSampleV1 {
                sample_id: id(&format!("sample-{sample_index}")),
                state_id: id("state"),
                action_id: id(action),
                next_state_id: id(successor),
                outcome: FixedQ32::from_raw(*outcome),
                evidence_digest: Digest32::of_bytes(format!("evidence-{sample_index}").as_bytes()),
            },
        )
        .collect();
    fit_joint_transition_model(id("model"), Digest32::of_bytes(b"dataset"), samples).unwrap()
}

fn target(entries: &[(&str, f64)]) -> FrozenJointEntropicTargetV1 {
    FrozenJointEntropicTargetV1::new(
        id("target"),
        Digest32::of_bytes(b"net-reward-contract"),
        1.0,
        entries
            .iter()
            .map(|(successor, value)| (id(successor), *value))
            .collect(),
    )
    .unwrap()
}

fn fixture() -> (
    JointWorldModelV1,
    FrozenJointEntropicTargetV1,
    Vec<StableId>,
) {
    let half = FixedQ32::ONE.raw() / 2;
    (
        model(&[
            ("first", "low", -half),
            ("first", "high", half),
            ("second", "low", half),
            ("second", "high", -half),
        ]),
        target(&[("low", -0.5), ("high", 0.5)]),
        vec![id("first"), id("second")],
    )
}

#[test]
fn complete_table_matches_individual_estimates_and_repeated_identity() {
    let (fitted_model, frozen_target, actions) = fixture();
    let state = id("state");
    let (control, _) = WorkControlV1::new(60_000, 12).unwrap();
    let expected: Vec<_> = actions
        .iter()
        .map(|action| {
            evaluate_joint_entropic_controlled_v1(
                &fitted_model,
                &state,
                action,
                &frozen_target,
                &control,
            )
            .unwrap()
        })
        .collect();
    let actual = evaluate_joint_action_table_controlled_v1(
        &fitted_model,
        &state,
        &actions,
        &frozen_target,
        &control,
    )
    .unwrap();
    assert_eq!(
        (
            actual.estimates(),
            actual.structural_work_units(),
            actual.authority()
        ),
        (expected.as_slice(), 12, AuthorityPosture::DENY_ALL)
    );
    assert_eq!(
        actual,
        evaluate_joint_action_table_controlled_v1(
            &fitted_model,
            &state,
            &actions,
            &frozen_target,
            &control,
        )
        .unwrap()
    );
}

#[test]
fn whole_table_rejects_budget_that_each_individual_action_passes() {
    let (fitted_model, frozen_target, actions) = fixture();
    let state = id("state");
    let (control, _) = WorkControlV1::new(60_000, 6).unwrap();
    for action in &actions {
        evaluate_joint_entropic_controlled_v1(
            &fitted_model,
            &state,
            action,
            &frozen_target,
            &control,
        )
        .unwrap();
    }
    assert_eq!(
        evaluate_joint_action_table_controlled_v1(
            &fitted_model,
            &state,
            &actions,
            &frozen_target,
            &control,
        ),
        Err(JointActionTableError::WorkControl(
            WorkControlError::OperationBudgetExceeded
        ))
    );
}

#[test]
fn action_bounds_reject_empty_duplicates_and_overflow_but_accept_sixty_four() {
    let names: Vec<_> = (0..65)
        .map(|action_index| format!("action-{action_index}"))
        .collect();
    let actions: Vec<_> = names.iter().map(|name| id(name)).collect();
    let rows: Vec<_> = names[..64]
        .iter()
        .map(|name| (name.as_str(), "low", 0))
        .collect();
    let fitted_model = model(&rows);
    let frozen_target = target(&[("low", 0.0)]);
    let state = id("state");
    let (control, _) = WorkControlV1::new(60_000, 192).unwrap();
    for (invalid_actions, expected_error) in [
        (Vec::new(), JointActionTableError::EmptyActions),
        (
            vec![actions[0].clone(), actions[0].clone()],
            JointActionTableError::DuplicateAction(actions[0].to_string()),
        ),
        (actions.clone(), JointActionTableError::ActionLimit),
    ] {
        assert_eq!(
            evaluate_joint_action_table_controlled_v1(
                &fitted_model,
                &state,
                &invalid_actions,
                &frozen_target,
                &control,
            ),
            Err(expected_error)
        );
    }
    let accepted = evaluate_joint_action_table_controlled_v1(
        &fitted_model,
        &state,
        &actions[..64],
        &frozen_target,
        &control,
    )
    .unwrap();
    assert_eq!(
        (accepted.estimates().len(), accepted.structural_work_units()),
        (64, 192)
    );
}

#[test]
fn unsupported_second_action_rejects_the_entire_table() {
    let (fitted_model, frozen_target, actions) = fixture();
    let requested = [actions[0].clone(), id("unsupported")];
    let (control, _) = WorkControlV1::new(60_000, 12).unwrap();
    assert_eq!(
        evaluate_joint_action_table_controlled_v1(
            &fitted_model,
            &id("state"),
            &requested,
            &frozen_target,
            &control,
        ),
        Err(JointActionTableError::WorldModel(
            WorldModelError::UnsupportedStateAction
        ))
    );
}

#[test]
fn missing_second_continuation_rejects_a_valid_first_estimate() {
    let fitted_model = model(&[("first", "known", 0), ("second", "missing", 0)]);
    let frozen_target = target(&[("known", 0.25)]);
    let actions = [id("first"), id("second")];
    let state = id("state");
    let (control, _) = WorkControlV1::new(60_000, 6).unwrap();
    evaluate_joint_entropic_controlled_v1(
        &fitted_model,
        &state,
        &actions[0],
        &frozen_target,
        &control,
    )
    .unwrap();
    assert_eq!(
        evaluate_joint_action_table_controlled_v1(
            &fitted_model,
            &state,
            &actions,
            &frozen_target,
            &control,
        ),
        Err(JointActionTableError::Entropic(
            JointEntropicError::MissingContinuation("missing".to_owned())
        ))
    );
}

#[test]
fn cancelled_control_rejects_the_whole_table() {
    let (fitted_model, frozen_target, actions) = fixture();
    let (control, cancellation) = WorkControlV1::new(60_000, 12).unwrap();
    cancellation.cancel();
    assert_eq!(
        evaluate_joint_action_table_controlled_v1(
            &fitted_model,
            &id("state"),
            &actions,
            &frozen_target,
            &control,
        ),
        Err(JointActionTableError::WorkControl(
            WorkControlError::Cancelled
        ))
    );
}

#[test]
fn input_order_is_preserved_and_changes_table_identity() {
    let (fitted_model, frozen_target, mut actions) = fixture();
    let state = id("state");
    let (control, _) = WorkControlV1::new(60_000, 12).unwrap();
    let original = evaluate_joint_action_table_controlled_v1(
        &fitted_model,
        &state,
        &actions,
        &frozen_target,
        &control,
    )
    .unwrap();
    actions.reverse();
    let reversed = evaluate_joint_action_table_controlled_v1(
        &fitted_model,
        &state,
        &actions,
        &frozen_target,
        &control,
    )
    .unwrap();
    let expected: Vec<_> = original.estimates().iter().rev().cloned().collect();
    assert_eq!(reversed.estimates(), expected.as_slice());
    assert_ne!(original.table_digest(), reversed.table_digest());
}
