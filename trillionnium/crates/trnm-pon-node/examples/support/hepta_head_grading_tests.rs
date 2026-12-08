use super::*;
use serde_json::Value;
const PARENT: &[u8] =
    include_bytes!("../../tests/fixtures/hepta_dense_head_v1/parent-artifact.json");
const CANDIDATE: &[u8] =
    include_bytes!("../../tests/fixtures/hepta_dense_head_v1/candidate-artifact.json");
const ORIGINAL: &str =
    include_str!("../../tests/fixtures/hepta_dense_head_v1/replay-contract.json");

#[derive(Serialize)]
struct FeatureRow {
    request_id: &'static str,
    input_q24: Vec<i64>,
}
fn prepared(future: Vec<i64>, retention: Vec<i64>) -> (Vec<u8>, Vec<u8>) {
    // Preserve every original pair identity/binding byte; replace only the last
    // rows field with explicitly synthetic inputs for interface regression.
    let rows = vec![
        FeatureRow {
            request_id: "future-one",
            input_q24: future,
        },
        FeatureRow {
            request_id: "retention-one",
            input_q24: retention,
        },
    ];
    let prefix = &ORIGINAL[..ORIGINAL.rfind("\"rows\":").unwrap() + 7];
    let pair = format!("{}{}{}", prefix, serde_json::to_string(&rows).unwrap(), "}").into_bytes();
    let request = WorkerRequest {
        profile: WORKER_PROFILE.into(),
        pair_contract_sha256: sha(&pair),
        panels: vec![
            Assignment {
                panel: Panel::Future,
                request_ids: vec!["future-one".into()],
            },
            Assignment {
                panel: Panel::Retention,
                request_ids: vec!["retention-one".into()],
            },
        ],
    };
    (pair, serde_json::to_vec(&request).unwrap())
}
fn ordinary() -> (Vec<u8>, Vec<u8>) {
    let mut retention = vec![0; 14];
    retention[4] = 1 << 24;
    prepared(vec![0; 14], retention)
}
fn predict(pair: &[u8], request: &[u8]) -> PanelPrediction {
    evaluate_panel(request, sha(request), pair, PARENT, CANDIDATE).unwrap()
}
fn inputs(prediction: &PanelPrediction) -> (GraderPlan, Exposure) {
    let exposure = Exposure {
        profile: EXPOSURE_PROFILE.into(),
        input_context_digest: prediction.pair.input_context_digest,
        known_input_digests: vec![prediction.rows[1].input_digest],
    };
    let plan = GraderPlan {
        profile: GRADER_PROFILE.into(),
        worker_request_sha256: prediction.worker_request_sha256,
        pair: prediction.pair.clone(),
        known_inputs_sha256: sha(&serde_json::to_vec(&exposure).unwrap()),
        action_rule: RULE.into(),
        rows: prediction
            .rows
            .iter()
            .enumerate()
            .map(|(i, r)| LabelRow {
                panel: r.panel,
                request_id: r.request_id.clone(),
                input_digest: r.input_digest,
                expected_action_id: prediction.pair.candidate_ids[usize::from(i == 0)].clone(),
            })
            .collect(),
    };
    (plan, exposure)
}
fn grade(
    prediction: &PanelPrediction,
    plan: &GraderPlan,
    exposure: &Exposure,
) -> Result<GradeObservation> {
    let plan = serde_json::to_vec(plan).unwrap();
    let exposure = serde_json::to_vec(exposure).unwrap();
    grade_with_retained_labels(prediction, &plan, sha(&plan), &exposure, sha(&exposure))
}
fn bad<T: std::fmt::Debug>(result: Result<T>, reason: &str) {
    let error = result.unwrap_err().to_string();
    assert!(
        error.contains(reason),
        "{error:?} did not contain {reason:?}"
    );
}
fn mutate_plan(change: impl FnOnce(&mut GraderPlan), reason: &str) {
    let (pair, request) = ordinary();
    let prediction = predict(&pair, &request);
    let (mut plan, exposure) = inputs(&prediction);
    change(&mut plan);
    bad(grade(&prediction, &plan, &exposure), reason);
}

#[test]
fn label_separation_and_exact_native_action_counts() {
    let (pair, request) = ordinary();
    let prediction = predict(&pair, &request);
    let (plan, exposure) = inputs(&prediction);
    let observed = grade(&prediction, &plan, &exposure).unwrap();
    assert_eq!(
        observed.future,
        Counts {
            candidate_only: 1,
            ..Counts::default()
        }
    );
    assert_eq!(
        observed.retention,
        Counts {
            both: 1,
            ..Counts::default()
        }
    );
    assert_eq!(observed.future_success_count_delta, 1);
    assert!(observed.old_parent_successes_preserved);
    let worker = serde_json::to_value(&prediction).unwrap();
    assert!(worker.get("rows").is_some());
    for row in worker["rows"].as_array().unwrap() {
        assert!(row.get("expected_action_id").is_none());
        assert!(row.get("correct").is_none());
    }
    let raw = serde_json::to_string(&observed).unwrap();
    for forbidden in [
        "useful",
        "authorized",
        "adopted",
        "settlement",
        "reward",
        "qualified",
    ] {
        assert!(!raw.contains(forbidden));
    }
}

#[test]
fn retained_label_pin_prevents_candidate_side_label_replacement() {
    let (pair, request) = ordinary();
    let prediction = predict(&pair, &request);
    let (mut plan, exposure) = inputs(&prediction);
    let frozen = serde_json::to_vec(&plan).unwrap();
    plan.rows[0].expected_action_id = prediction.pair.candidate_ids[0].clone();
    let replaced = serde_json::to_vec(&plan).unwrap();
    let exposure = serde_json::to_vec(&exposure).unwrap();
    bad(
        grade_with_retained_labels(
            &prediction,
            &replaced,
            sha(&frozen),
            &exposure,
            sha(&exposure),
        ),
        "DENSE_EVAL_RETAINED_BYTES",
    );
}

#[test]
fn grader_cannot_reassign_panels_rows_or_input_identities_even_if_rehashed() {
    mutate_plan(
        |p| p.rows[0].panel = Panel::Retention,
        "DENSE_EVAL_GRADER_ROW_BINDING",
    );
    mutate_plan(|p| p.rows.swap(0, 1), "DENSE_EVAL_GRADER_ROW_BINDING");
    mutate_plan(
        |p| p.rows[0].request_id = "other".into(),
        "DENSE_EVAL_GRADER_ROW_BINDING",
    );
    mutate_plan(
        |p| p.rows[0].input_digest[0] ^= 1,
        "DENSE_EVAL_GRADER_ROW_BINDING",
    );
    mutate_plan(
        |p| {
            p.rows.pop();
        },
        "DENSE_EVAL_GRADER_ROWS",
    );
}

#[test]
fn frozen_pair_generation_action_order_and_rule_cannot_be_retyped() {
    mutate_plan(
        |p| p.pair.candidate_generation = 3,
        "DENSE_EVAL_FROZEN_GRADER_IDENTITY",
    );
    mutate_plan(
        |p| p.pair.parent_generation = 9,
        "DENSE_EVAL_FROZEN_GRADER_IDENTITY",
    );
    mutate_plan(
        |p| p.pair.candidate_ids.reverse(),
        "DENSE_EVAL_FROZEN_GRADER_IDENTITY",
    );
    mutate_plan(
        |p| p.pair.candidate_sha256[0] ^= 1,
        "DENSE_EVAL_FROZEN_GRADER_IDENTITY",
    );
    mutate_plan(
        |p| p.pair.candidate_binding_digest[0] ^= 1,
        "DENSE_EVAL_FROZEN_GRADER_IDENTITY",
    );
    mutate_plan(
        |p| p.worker_request_sha256[0] ^= 1,
        "DENSE_EVAL_FROZEN_GRADER_IDENTITY",
    );
    mutate_plan(
        |p| p.action_rule = "highest-label-wins".into(),
        "DENSE_EVAL_FROZEN_GRADER_IDENTITY",
    );
    mutate_plan(
        |p| p.rows[0].expected_action_id = "unlisted-action".into(),
        "DENSE_EVAL_LABEL_ACTION",
    );
}

#[test]
fn known_exposure_cannot_be_presented_as_new_future_input() {
    let (pair, request) = ordinary();
    let prediction = predict(&pair, &request);
    let (mut plan, mut exposure) = inputs(&prediction);
    exposure
        .known_input_digests
        .push(prediction.rows[0].input_digest);
    exposure.known_input_digests.sort();
    plan.known_inputs_sha256 = sha(&serde_json::to_vec(&exposure).unwrap());
    bad(
        grade(&prediction, &plan, &exposure),
        "DENSE_EVAL_KNOWN_FUTURE_INPUT",
    );
    for kind in 0..3 {
        let (mut plan, mut exposure) = inputs(&prediction);
        match kind {
            0 => exposure.known_input_digests.clear(),
            1 => exposure
                .known_input_digests
                .push(exposure.known_input_digests[0]),
            _ => exposure.input_context_digest[0] ^= 1,
        }
        plan.known_inputs_sha256 = sha(&serde_json::to_vec(&exposure).unwrap());
        bad(
            grade(&prediction, &plan, &exposure),
            if kind == 2 {
                "DENSE_EVAL_FROZEN_GRADER_IDENTITY"
            } else {
                "DENSE_EVAL_EXPOSURE_SET"
            },
        );
    }
}

#[test]
fn worker_checks_exact_panel_schedule_and_repeated_effective_inputs() {
    let (pair, request) = ordinary();
    let mut wrong: WorkerRequest = serde_json::from_slice(&request).unwrap();
    wrong.panels.swap(0, 1);
    let raw = serde_json::to_vec(&wrong).unwrap();
    bad(
        evaluate_panel(&raw, sha(&raw), &pair, PARENT, CANDIDATE),
        "DENSE_EVAL_PANEL_SCHEDULE",
    );
    let mut wrong: WorkerRequest = serde_json::from_slice(&request).unwrap();
    wrong.panels[0].request_ids[0] = "retention-one".into();
    wrong.panels[1].request_ids[0] = "future-one".into();
    let raw = serde_json::to_vec(&wrong).unwrap();
    bad(
        evaluate_panel(&raw, sha(&raw), &pair, PARENT, CANDIDATE),
        "DENSE_EVAL_ROW_ORDER",
    );
    let (pair, request) = prepared(vec![0; 14], vec![0; 14]);
    bad(
        evaluate_panel(&request, sha(&request), &pair, PARENT, CANDIDATE),
        "DENSE_EVAL_REPEATED_EFFECTIVE_INPUT",
    );
}

#[test]
fn labels_and_permission_flags_are_not_worker_or_grader_wire_fields() {
    let (pair, request) = ordinary();
    for field in [
        "expected_action_id",
        "labels",
        "current_source_permission",
        "final_use",
        "useful",
    ] {
        let raw = format!(
            "{{\"{field}\":true,{}",
            &std::str::from_utf8(&request).unwrap()[1..]
        );
        assert!(evaluate_panel(
            raw.as_bytes(),
            sha(raw.as_bytes()),
            &pair,
            PARENT,
            CANDIDATE
        )
        .is_err());
    }
    let prediction = predict(&pair, &request);
    let (plan, exposure) = inputs(&prediction);
    let raw = serde_json::to_string(&plan).unwrap();
    let forged = format!("{{\"learning_reward_authorized\":true,{}", &raw[1..]);
    let exposure = serde_json::to_vec(&exposure).unwrap();
    assert!(grade_with_retained_labels(
        &prediction,
        forged.as_bytes(),
        sha(forged.as_bytes()),
        &exposure,
        sha(&exposure)
    )
    .is_err());
}

#[test]
fn grader_rejects_nan_float_bool_duplicate_and_noncanonical_identity() {
    let (pair, request) = ordinary();
    let prediction = predict(&pair, &request);
    let (plan, exposure) = inputs(&prediction);
    let raw = serde_json::to_string(&plan).unwrap();
    let exposure = serde_json::to_vec(&exposure).unwrap();
    let variants = [
        raw.replacen(
            "\"candidate_generation\":2",
            "\"candidate_generation\":2.0",
            1,
        ),
        raw.replacen(
            "\"candidate_generation\":2",
            "\"candidate_generation\":true",
            1,
        ),
        raw.replacen(
            "\"candidate_generation\":2",
            "\"candidate_generation\":NaN",
            1,
        ),
        raw.replacen(
            "\"candidate_generation\":2",
            "\"candidate_generation\":2,\"candidate_generation\":2",
            1,
        ),
        raw.replacen("trnm-hepta", "\\u0074rnm-hepta", 1),
        format!("{raw}\n"),
    ];
    for changed in variants {
        assert_ne!(changed, raw);
        assert!(grade_with_retained_labels(
            &prediction,
            changed.as_bytes(),
            sha(changed.as_bytes()),
            &exposure,
            sha(&exposure)
        )
        .is_err());
    }
    let value: Value = serde_json::from_str(&raw).unwrap();
    let reordered = serde_json::to_vec(&value).unwrap();
    assert_ne!(reordered, raw.as_bytes());
    bad(
        grade_with_retained_labels(
            &prediction,
            &reordered,
            sha(&reordered),
            &exposure,
            sha(&exposure),
        ),
        "DENSE_EVAL_CANONICAL_BYTES",
    );
}

#[test]
fn zero_negative_and_retention_regression_remain_plain_observations() {
    let (pair, request) = ordinary();
    let prediction = predict(&pair, &request);
    let (mut plan, exposure) = inputs(&prediction);
    plan.rows[0].expected_action_id = prediction.pair.candidate_ids[0].clone();
    let negative = grade(&prediction, &plan, &exposure).unwrap();
    assert_eq!(negative.future_success_count_delta, -1);
    let mut future = vec![0; 14];
    future[4] = 1 << 24;
    future[1] = 1;
    let mut retention = vec![0; 14];
    retention[4] = 1 << 24;
    let (pair, request) = prepared(future, retention);
    let prediction = predict(&pair, &request);
    let (mut plan, exposure) = inputs(&prediction);
    plan.rows[0].expected_action_id = prediction.pair.candidate_ids[0].clone();
    let zero = grade(&prediction, &plan, &exposure).unwrap();
    assert_eq!(zero.future_success_count_delta, 0);
    let mut retention = vec![0; 14];
    retention[9] = 1 << 24;
    let (pair, request) = prepared(vec![0; 14], retention);
    let prediction = predict(&pair, &request);
    let (plan, exposure) = inputs(&prediction);
    let regression = grade(&prediction, &plan, &exposure).unwrap();
    assert_eq!(regression.future_success_count_delta, 1);
    assert_eq!(regression.retention.parent_only, 1);
    assert!(!regression.old_parent_successes_preserved);
    for observation in [negative, zero, regression] {
        let value = serde_json::to_value(observation).unwrap();
        for key in [
            "useful",
            "pouw_eligible",
            "settlement",
            "learning_reward_authorized",
        ] {
            assert!(value.get(key).is_none());
        }
    }
}

#[test]
fn declared_action_rule_has_stable_ties_and_explicit_abstention() {
    let ids = vec!["a".into(), "b".into()];
    let mut output = Numerical {
        logits_q24: vec![-1, -1],
        value_q24: 0,
        uncertainty_q24: 0,
        abstain: false,
    };
    assert_eq!(
        selected(&output, &ids, ActionContract::LowestMaximum).unwrap(),
        Some("a".into())
    );
    output.abstain = true;
    assert_eq!(
        selected(&output, &ids, ActionContract::LowestMaximum).unwrap(),
        None
    );
    output.logits_q24.clear();
    assert!(selected(&output, &ids, ActionContract::LowestMaximum).is_err());
}

#[test]
fn metadata_panel_identity_matches_original_prediction_without_outcome_fields() {
    let (pair, request) = ordinary();
    let identity = admit_panel_identity(&request, sha(&request), &pair, PARENT, CANDIDATE).unwrap();
    assert_eq!(identity.row_count(), 2);
    let prediction = predict(&pair, &request);
    assert_eq!(
        identity.worker_request_sha256,
        prediction.worker_request_sha256
    );
    assert_eq!(identity.pair, prediction.pair);
    for (expected, computed) in identity.rows.iter().zip(&prediction.rows) {
        assert_eq!(expected.panel, computed.panel);
        assert_eq!(expected.request_id, computed.request_id);
        assert_eq!(expected.input_digest, computed.input_digest);
    }
    let observation = serde_json::to_value(identity).unwrap();
    assert_eq!(observation["profile"], "trnm-hepta-head-panel-identity-v1");
    for row in observation["rows"].as_array().unwrap() {
        for key in [
            "parent_action_id",
            "candidate_action_id",
            "expected_action_id",
            "correct",
        ] {
            assert!(row.get(key).is_none());
        }
    }
    for key in [
        "prediction",
        "future_success_count_delta",
        "useful",
        "authorized",
        "settlement",
    ] {
        assert!(observation.get(key).is_none());
    }
}

#[test]
fn metadata_admission_still_rejects_panel_identity_aliases_and_duplicate_inputs() {
    let (pair, request) = ordinary();
    let mut value: WorkerRequest = serde_json::from_slice(&request).unwrap();
    value.panels[0].request_ids[0] = "foreign-row".into();
    let replaced = serde_json::to_vec(&value).unwrap();
    bad(
        admit_panel_identity(&replaced, sha(&replaced), &pair, PARENT, CANDIDATE),
        "DENSE_EVAL_ROW_ORDER",
    );
    let (duplicated_pair, duplicated_request) = prepared(vec![0; 14], vec![0; 14]);
    bad(
        admit_panel_identity(
            &duplicated_request,
            sha(&duplicated_request),
            &duplicated_pair,
            PARENT,
            CANDIDATE,
        ),
        "DENSE_EVAL_REPEATED_EFFECTIVE_INPUT",
    );
    let mut swapped: WorkerRequest = serde_json::from_slice(&request).unwrap();
    swapped.panels.swap(0, 1);
    let swapped = serde_json::to_vec(&swapped).unwrap();
    bad(
        admit_panel_identity(&swapped, sha(&swapped), &pair, PARENT, CANDIDATE),
        "DENSE_EVAL_PANEL_SCHEDULE",
    );
}
