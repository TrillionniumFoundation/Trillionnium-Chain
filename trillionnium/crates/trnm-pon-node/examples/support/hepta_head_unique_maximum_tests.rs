use super::*;
const PARENT: &[u8] =
    include_bytes!("../../tests/fixtures/hepta_unique_maximum_controls_v1/parent-artifact.json");
const CHILD: &[u8] =
    include_bytes!("../../tests/fixtures/hepta_unique_maximum_controls_v1/candidate-artifact.json");
const PAIR: &[u8] =
    include_bytes!("../../tests/fixtures/hepta_unique_maximum_controls_v1/replay-contract.json");
const WORKER: &[u8] =
    include_bytes!("../../tests/fixtures/hepta_unique_maximum_controls_v1/worker-request.json");
const LABELS: &[u8] =
    include_bytes!("../../tests/fixtures/hepta_unique_maximum_controls_v1/labels-all-exposed.json");
const EXPOSURE: &[u8] = include_bytes!(
    "../../tests/fixtures/hepta_unique_maximum_controls_v1/known-inputs-all-exposed.json"
);

fn prediction() -> PanelPrediction {
    evaluate_panel(WORKER, sha(WORKER), PAIR, PARENT, CHILD).unwrap()
}
fn refused<T: std::fmt::Debug>(result: Result<T>, reason: &str) {
    let message = result.unwrap_err().to_string();
    assert!(
        message.contains(reason),
        "{message} did not contain {reason}"
    );
}

#[test]
fn unique_maximum_3072_exact_tie_one_unit_negative_and_uncertainty_controls() {
    let p = prediction();
    assert_eq!(
        p.profile,
        "trnm-hepta-head-unique-maximum-panel-prediction-v1"
    );
    assert_eq!(p.action_rule, UNIQUE_RULE);
    let expected = [
        None,
        Some("patch:A"),
        Some("patch:B"),
        Some("patch:C"),
        Some("patch:D"),
        None,
        Some("patch:B"),
    ];
    for (index, (row, action)) in p.rows.iter().zip(expected).enumerate() {
        assert_eq!(row.candidate_action_id.as_deref(), action);
        assert_eq!(
            row.parent_action_id.as_deref(),
            if index == 5 { None } else { Some("patch:A") }
        );
    }
    // Same features under the old signed numeric family explicitly retain its
    // first-maximum contract. They are separate data requests, not permission.
    let pair = String::from_utf8(PAIR.to_vec())
        .unwrap()
        .replace(
            "trnm-hepta-cell-head-signed-dual-unique-maximum-pair-replay-v1",
            "trnm-hepta-cell-head-signed-dual-pair-replay-v1",
        )
        .into_bytes();
    let mut worker: WorkerRequest = serde_json::from_slice(WORKER).unwrap();
    worker.profile = WORKER_PROFILE.into();
    worker.pair_contract_sha256 = sha(&pair);
    let raw = serde_json::to_vec(&worker).unwrap();
    let legacy = evaluate_panel(&raw, sha(&raw), &pair, PARENT, CHILD).unwrap();
    assert_eq!(
        legacy.rows[0].candidate_action_id.as_deref(),
        Some("patch:A")
    );
    assert_eq!(p.rows[0].candidate_action_id, None);
}

#[test]
fn unique_maximum_worker_pair_and_label_contracts_cannot_cross_namespaces() {
    let mut worker: WorkerRequest = serde_json::from_slice(WORKER).unwrap();
    worker.profile = WORKER_PROFILE.into();
    let raw = serde_json::to_vec(&worker).unwrap();
    refused(
        admit_panel_identity(&raw, sha(&raw), PAIR, PARENT, CHILD),
        "DENSE_EVAL_ACTION_CONTRACT",
    );
    let p = prediction();
    let mut labels: GraderPlan = serde_json::from_slice(LABELS).unwrap();
    labels.profile = GRADER_PROFILE.into();
    let raw = serde_json::to_vec(&labels).unwrap();
    refused(
        grade_with_retained_labels(&p, &raw, sha(&raw), EXPOSURE, sha(EXPOSURE)),
        "DENSE_EVAL_GRADER_PROFILE",
    );
    labels.profile = UNIQUE_GRADER_PROFILE.into();
    labels.action_rule = RULE.into();
    let raw = serde_json::to_vec(&labels).unwrap();
    refused(
        grade_with_retained_labels(&p, &raw, sha(&raw), EXPOSURE, sha(EXPOSURE)),
        "DENSE_EVAL_FROZEN_GRADER_IDENTITY",
    );
}

#[test]
fn unique_maximum_exposure_negative_and_no_gain_are_not_discarded() {
    let p = prediction();
    refused(
        grade_with_retained_labels(&p, LABELS, sha(LABELS), EXPOSURE, sha(EXPOSURE)),
        "DENSE_EVAL_KNOWN_FUTURE_INPUT",
    );
    // Deliberately vary a descriptive test declaration to inspect raw counts.
    // The actual fixture is fully exposed; this is no future-use permission.
    let mut exposure: Exposure = serde_json::from_slice(EXPOSURE).unwrap();
    exposure.known_input_digests = p.rows[4..].iter().map(|r| r.input_digest).collect();
    exposure.known_input_digests.sort();
    let exposure = serde_json::to_vec(&exposure).unwrap();
    let mut labels: GraderPlan = serde_json::from_slice(LABELS).unwrap();
    labels.known_inputs_sha256 = sha(&exposure);
    let raw = serde_json::to_vec(&labels).unwrap();
    let grade = grade_with_retained_labels(&p, &raw, sha(&raw), &exposure, sha(&exposure)).unwrap();
    assert_eq!(
        grade.profile,
        "trnm-hepta-head-unique-maximum-declared-panel-grade-v1"
    );
    assert_eq!(grade.future.parent_only, 1);
    assert_eq!(grade.future.candidate_only, 2);
    assert_eq!(grade.future.both, 1);
    assert_eq!(grade.retention.neither, 1);
    assert_eq!(grade.retention.candidate_only, 2);
    assert!(!grade.old_parent_successes_preserved);
    assert_eq!(grade.future_success_count_delta, 1);
}

#[test]
fn unique_maximum_keeps_one_mib_total_pair_bound_at_3072_features() {
    #[derive(Serialize)]
    struct Row {
        request_id: String,
        input_q24: Vec<i64>,
    }
    let rows: Vec<_> = (0..64)
        .map(|index| {
            let mut input = vec![1 << 24; 3072];
            input[3071] += index;
            Row {
                request_id: format!("bounded-row-{index}"),
                input_q24: input,
            }
        })
        .collect();
    let original = std::str::from_utf8(PAIR).unwrap();
    let prefix = &original[..original.rfind("\"rows\":").unwrap() + 7];
    let pair = format!("{}{}{}", prefix, serde_json::to_string(&rows).unwrap(), "}").into_bytes();
    assert!(pair.len() > MAX_BYTES);
    let worker = WorkerRequest {
        profile: UNIQUE_WORKER_PROFILE.into(),
        pair_contract_sha256: sha(&pair),
        panels: vec![
            Assignment {
                panel: Panel::Future,
                request_ids: rows[..32].iter().map(|r| r.request_id.clone()).collect(),
            },
            Assignment {
                panel: Panel::Retention,
                request_ids: rows[32..].iter().map(|r| r.request_id.clone()).collect(),
            },
        ],
    };
    let raw = serde_json::to_vec(&worker).unwrap();
    refused(
        admit_panel_identity(&raw, sha(&raw), &pair, PARENT, CHILD),
        "HEAD_CONTRACT_SHA256",
    );
}

#[test]
fn unique_maximum_retains_duplicate_input_refusal_across_request_ids() {
    let original = std::str::from_utf8(PAIR).unwrap();
    #[derive(Serialize)]
    struct Row {
        request_id: &'static str,
        input_q24: Vec<i64>,
    }
    let rows = [
        Row {
            request_id: "same-one",
            input_q24: vec![0; 3072],
        },
        Row {
            request_id: "same-two",
            input_q24: vec![0; 3072],
        },
    ];
    let prefix = &original[..original.rfind("\"rows\":").unwrap() + 7];
    let pair = format!("{}{}{}", prefix, serde_json::to_string(&rows).unwrap(), "}").into_bytes();
    let worker = WorkerRequest {
        profile: UNIQUE_WORKER_PROFILE.into(),
        pair_contract_sha256: sha(&pair),
        panels: vec![
            Assignment {
                panel: Panel::Future,
                request_ids: vec!["same-one".into()],
            },
            Assignment {
                panel: Panel::Retention,
                request_ids: vec!["same-two".into()],
            },
        ],
    };
    let raw = serde_json::to_vec(&worker).unwrap();
    refused(
        admit_panel_identity(&raw, sha(&raw), &pair, PARENT, CHILD),
        "DENSE_EVAL_REPEATED_EFFECTIVE_INPUT",
    );
}
