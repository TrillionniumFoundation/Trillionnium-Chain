use super::*;
use crate::WorldModelSampleV1;
use crate::fit_joint_transition_model;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn model(rows: &[(&str, i64)]) -> JointWorldModelV1 {
    let samples = rows
        .iter()
        .enumerate()
        .map(|(sample_index, (next_state, outcome))| WorldModelSampleV1 {
            sample_id: id(&format!("sample-{sample_index}")),
            state_id: id("state"),
            action_id: id("action"),
            next_state_id: id(next_state),
            outcome: FixedQ32::from_raw(*outcome),
            evidence_digest: digest(&format!("evidence-{sample_index}")),
        })
        .collect();
    fit_joint_transition_model(id("model"), digest("dataset"), samples).unwrap()
}

fn target(eta: f64, rows: &[(&str, f64)]) -> FrozenJointEntropicTargetV1 {
    FrozenJointEntropicTargetV1::new(
        id("target"),
        digest("net-reward-contract"),
        eta,
        rows.iter()
            .map(|(state_name, continuation_value)| (id(state_name), *continuation_value))
            .collect(),
    )
    .unwrap()
}

fn call(
    fitted_model: &JointWorldModelV1,
    frozen_target: &FrozenJointEntropicTargetV1,
) -> Result<JointEntropicEstimateV1, JointEntropicError> {
    evaluate_joint_entropic(fitted_model, &id("state"), &id("action"), frozen_target)
}

fn close(actual: f64, expected: f64) {
    assert!(
        (actual - expected).abs() <= 2e-13 * expected.abs().max(1.0),
        "{actual} != {expected}"
    );
}

#[test]
fn pairing_changes_risk_and_public_prediction_cannot_mutate_model() {
    let half = FixedQ32::ONE.raw() / 2;
    let aligned_model = model(&[("a", half), ("b", -half)]);
    let opposed_model = model(&[("a", -half), ("b", half)]);
    let frozen_target = target(1.0, &[("a", 0.5), ("b", -0.5)]);
    let (aligned_estimate, opposed_estimate) = (
        call(&aligned_model, &frozen_target).unwrap(),
        call(&opposed_model, &frozen_target).unwrap(),
    );
    close(aligned_estimate.value_f64, -1.0_f64.cosh().ln());
    close(opposed_estimate.value_f64, 0.0);
    close(
        aligned_estimate.tilted_weights_f64[0],
        1.0 / (1.0 + 2.0_f64.exp()),
    );
    assert_ne!(
        aligned_estimate.source.model_digest,
        opposed_estimate.source.model_digest
    );
    let mut inspection =
        predict_joint_transition(&aligned_model, &id("state"), &id("action")).unwrap();
    inspection.atoms[0].count = 99;
    inspection.atoms[0].outcome = FixedQ32::ZERO;
    assert_eq!(
        aligned_estimate,
        call(&aligned_model, &frozen_target).unwrap()
    );
}

#[test]
fn constant_translation_small_eta_and_identity_binding() {
    let single_atom_model = model(&[("a", FixedQ32::ONE.raw() / 4)]);
    let constant = call(&single_atom_model, &target(0.7, &[("a", 2.0)])).unwrap();
    close(constant.value_f64, 2.25);
    assert_eq!(
        (constant.source.sample_count, constant.tilted_weights_f64),
        (1, vec![1.0])
    );
    let two_atom_model = model(&[("a", 0), ("b", 0)]);
    let frozen_target = target(0.7, &[("a", 1.0), ("b", 3.0)]);
    assert_eq!(frozen_target, target(0.7, &[("b", 3.0), ("a", 1.0)]));
    let original = call(&two_atom_model, &frozen_target).unwrap();
    let shifted = call(&two_atom_model, &target(0.7, &[("a", 3.0), ("b", 5.0)])).unwrap();
    close(shifted.value_f64 - original.value_f64, 2.0);
    assert_ne!(shifted.target_digest, original.target_digest);
    let tiny = call(&two_atom_model, &target(1e-8, &[("a", 1.0), ("b", 3.0)])).unwrap();
    close(tiny.value_f64, 2.0 - 0.5e-8);
    let other = FrozenJointEntropicTargetV1::new(
        id("target"),
        digest("other-contract"),
        0.7,
        vec![(id("a"), 1.0), (id("b"), 3.0)],
    )
    .unwrap();
    let other = call(&two_atom_model, &other).unwrap();
    assert_eq!(original.value_f64, other.value_f64);
    assert_ne!(original.output_digest, other.output_digest);
    assert_eq!(
        (
            original.source.synthetic,
            original.authority,
            original.numerical_error_bound,
            original.population_error_bound
        ),
        (true, AuthorityPosture::DENY_ALL, None, None)
    );
}

#[test]
fn three_samples_use_exact_counts_not_q32_projection() {
    let half = FixedQ32::ONE.raw() / 2;
    let fitted_model = model(&[("a", 0), ("b", half), ("b", half)]);
    let eta = 2.0 * std::f64::consts::LN_2;
    let result = call(&fitted_model, &target(eta, &[("a", 0.0), ("b", 0.0)])).unwrap();
    close(result.value_f64, -(2.0_f64 / 3.0).ln() / eta);
    assert_eq!(result.source.sample_count, 3);
    for tilted_weight in &result.tilted_weights_f64 {
        close(*tilted_weight, 0.5);
    }
    let row = predict_joint_transition(&fitted_model, &id("state"), &id("action")).unwrap();
    let scale = 4_294_967_296.0;
    let projected_partition = row.atoms[0].probability.raw() as f64 / scale
        + 0.5 * row.atoms[1].probability.raw() as f64 / scale;
    assert!(-projected_partition.ln() / eta - result.value_f64 > 1e-11);
}

#[test]
fn target_domain_and_missing_continuation_are_rejected() {
    let new = |eta, entries| {
        FrozenJointEntropicTargetV1::new(id("target"), digest("contract"), eta, entries)
    };
    assert_eq!(new(1.0, vec![]), Err(JointEntropicError::ContinuationLimit));
    assert_eq!(
        new(1.0, vec![(id("a"), 0.0), (id("a"), 1.0)]),
        Err(JointEntropicError::DuplicateContinuation("a".into()))
    );
    for value in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
        assert_eq!(
            new(1.0, vec![(id("a"), value)]),
            Err(JointEntropicError::NonfiniteContinuation)
        );
    }
    assert_eq!(
        new(1.0, vec![(id("a"), 0.0); MAX_COMPATIBILITY_SAMPLES + 1]),
        Err(JointEntropicError::ContinuationLimit)
    );
    for eta in [0.0, -1.0, f64::NAN, f64::INFINITY] {
        assert_eq!(
            new(eta, vec![(id("a"), 0.0)]),
            Err(JointEntropicError::InvalidEta)
        );
    }
    assert_eq!(
        FrozenJointEntropicTargetV1::new(id("t"), Digest32::ZERO, 1.0, vec![(id("a"), 0.0)]),
        Err(JointEntropicError::EmptyContractDigest)
    );
    let fitted_model = model(&[("a", 0), ("b", 0)]);
    let frozen_target = target(1.0, &[("a", 0.0)]);
    assert_eq!(
        call(&fitted_model, &frozen_target),
        Err(JointEntropicError::MissingContinuation("b".into()))
    );
    assert_eq!(
        evaluate_joint_entropic(&fitted_model, &id("missing"), &id("action"), &frozen_target),
        Err(JointEntropicError::WorldModel(
            WorldModelError::UnsupportedStateAction
        ))
    );
}

#[test]
fn numerical_domain_rejects_lost_positive_mass_and_overflow() {
    let fitted_model = model(&[("a", 0), ("b", 0)]);
    for (values, eta, reason) in [
        ([0.0, 1000.0], 1.0, "positive weight underflow"),
        ([-f64::MAX, f64::MAX], 1.0, "centered outcome"),
        ([0.0, 2.0], f64::MAX, "entropic exponent"),
        ([0.0, 0.25], f64::from_bits(1), "exponent underflow"),
        (
            [0.0, 1.0],
            f64::from_bits(1),
            "partition perturbation underflow",
        ),
    ] {
        let frozen_target = target(eta, &[("a", values[0]), ("b", values[1])]);
        assert_eq!(
            call(&fitted_model, &frozen_target),
            Err(JointEntropicError::NumericalFailure(reason))
        );
    }
}

#[test]
fn controlled_evaluation_has_the_same_target_and_bounded_work() {
    let fitted_model = model(&[("a", 0), ("b", 0)]);
    let frozen_target = target(0.7, &[("a", 1.0), ("b", 3.0)]);
    let (control, _) = WorkControlV1::new(60_000, 6).unwrap();
    let expected = call(&fitted_model, &frozen_target).unwrap();
    assert_eq!(
        evaluate_joint_entropic_controlled_v1(
            &fitted_model,
            &id("state"),
            &id("action"),
            &frozen_target,
            &control
        )
        .unwrap(),
        expected
    );
    let (limited, cancel) = WorkControlV1::new(60_000, 5).unwrap();
    let attempt = || {
        evaluate_joint_entropic_controlled_v1(
            &fitted_model,
            &id("state"),
            &id("action"),
            &frozen_target,
            &limited,
        )
    };
    assert_eq!(
        attempt(),
        Err(JointEntropicError::WorkControl(
            WorkControlError::OperationBudgetExceeded
        ))
    );
    cancel.cancel();
    assert_eq!(
        attempt(),
        Err(JointEntropicError::WorkControl(WorkControlError::Cancelled))
    );
}

#[test]
fn tilted_weights_match_frozen_continuation_derivatives_with_shared_successors() {
    let quarter = FixedQ32::ONE.raw() / 4;
    let fitted_model = model(&[
        ("shared", -2 * quarter),
        ("shared", -2 * quarter),
        ("shared", quarter),
        ("other", 2 * quarter),
        ("other", 2 * quarter),
        ("other", 2 * quarter),
    ]);
    let continuations = [("shared", 0.3), ("other", -0.4)];
    let risk_aversion = 0.7;
    let frozen_target = target(risk_aversion, &continuations);
    let baseline = call(&fitted_model, &frozen_target).unwrap();
    let shared_state = id("shared");
    assert_eq!(
        baseline
            .source
            .atoms
            .iter()
            .filter(|atom| atom.next_state_id == shared_state)
            .count(),
        2
    );
    let finite_difference_step = 1e-5;
    for (state_name, _) in continuations {
        let successor_state = id(state_name);
        let aggregated_weight: f64 = baseline
            .source
            .atoms
            .iter()
            .zip(&baseline.tilted_weights_f64)
            .filter(|(atom, _)| atom.next_state_id == successor_state)
            .map(|(_, weight)| *weight)
            .sum();
        let perturbed_target = |offset: f64| {
            let entries: Vec<_> = continuations
                .iter()
                .map(|(name, value)| {
                    (
                        *name,
                        *value + if *name == state_name { offset } else { 0.0 },
                    )
                })
                .collect();
            target(risk_aversion, &entries)
        };
        let increased = call(&fitted_model, &perturbed_target(finite_difference_step)).unwrap();
        let decreased = call(&fitted_model, &perturbed_target(-finite_difference_step)).unwrap();
        assert_eq!(baseline.source, increased.source);
        assert_eq!(baseline.source, decreased.source);
        let derivative =
            (increased.value_f64 - decreased.value_f64) / (2.0 * finite_difference_step);
        assert!(derivative > 0.0);
        assert!(
            (derivative - aggregated_weight).abs() <= 1e-9,
            "{state_name}: derivative {derivative} != aggregated weight {aggregated_weight}"
        );
    }
}

#[test]
fn synthetic_equal_marginals_with_different_pairings_flip_portfolio_choice_against_stop() {
    let half = FixedQ32::ONE.raw() / 2;
    let aligned_model = model(&[("positive", half), ("negative", -half)]);
    let opposed_model = model(&[("positive", -half), ("negative", half)]);
    let frozen_target = target(1.0, &[("positive", 0.5), ("negative", -0.5)]);
    let aligned = call(&aligned_model, &frozen_target).unwrap();
    let opposed = call(&opposed_model, &frozen_target).unwrap();
    let marginals = |prediction: &JointWorldModelPredictionV1| {
        let mut reward_counts = BTreeMap::new();
        let mut successor_counts = BTreeMap::new();
        for atom in &prediction.atoms {
            *reward_counts.entry(atom.outcome.raw()).or_insert(0_u32) += atom.count;
            *successor_counts
                .entry(atom.next_state_id.clone())
                .or_insert(0_u32) += atom.count;
        }
        (reward_counts, successor_counts)
    };
    assert_eq!(marginals(&aligned.source), marginals(&opposed.source));
    let stop_value = -0.2;
    let choose = |estimate: &JointEntropicEstimateV1| {
        if estimate.value_f64 > stop_value {
            "portfolio"
        } else {
            "stop"
        }
    };
    assert_eq!((choose(&aligned), choose(&opposed)), ("stop", "portfolio"));
}
