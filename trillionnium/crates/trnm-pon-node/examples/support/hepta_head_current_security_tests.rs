//! Fresh authored fixture controls for the omitted donor grading tests.
//! No historical model bytes, labels, evidence or authority are imported.
use super::*;

pub(super) struct FreshCase {
    pub(super) parent: Vec<u8>,
    pub(super) candidate: Vec<u8>,
    pub(super) pair: Vec<u8>,
    pub(super) worker: Vec<u8>,
    pub(super) plan: Vec<u8>,
    pub(super) exposure: Vec<u8>,
}
impl FreshCase {
    pub(super) fn load(name: &str) -> Self {
        let fixture: serde_json::Value = serde_json::from_slice(include_bytes!(
            "../../tests/fixtures/hepta-head-grading-fresh-current-v1/fresh-grade-panels.json"
        ))
        .unwrap();
        let c = &fixture["cases"][name];
        let bytes = |key: &str| hex::decode(c[key].as_str().unwrap()).unwrap();
        Self {
            parent: bytes("parent"),
            candidate: bytes("candidate"),
            pair: bytes("contract"),
            worker: bytes("worker"),
            plan: bytes("plan"),
            exposure: bytes("exposure"),
        }
    }
    pub(super) fn identity(&self) -> Result<AdmittedPanelIdentity> {
        admit_panel_identity(
            &self.worker,
            sha(&self.worker),
            &self.pair,
            &self.parent,
            &self.candidate,
        )
    }
    pub(super) fn prediction(&self) -> Result<PanelPrediction> {
        evaluate_panel(
            &self.worker,
            sha(&self.worker),
            &self.pair,
            &self.parent,
            &self.candidate,
        )
    }
    fn grade(
        &self,
        prediction: &PanelPrediction,
        plan: &[u8],
        exposure: &[u8],
    ) -> Result<GradeObservation> {
        grade_with_retained_labels(prediction, plan, sha(plan), exposure, sha(exposure))
    }
}
fn refusal<T>(result: Result<T>, reason: &str) {
    match result {
        Ok(_) => panic!("accepted negative: {reason}"),
        Err(error) => assert!(error.to_string().contains(reason), "{reason}: {error}"),
    }
}

#[test]
fn grading_row_and_pair_mutation_cannot_be_rehashed_into_valid_identity() {
    let c = FreshCase::load("unsigned-gain");
    let prediction = c.prediction().unwrap();
    let identity = c.identity().unwrap();
    for (which, reason) in [
        (0, "DENSE_EVAL_GRADER_ROW_BINDING"),
        (1, "DENSE_EVAL_GRADER_ROW_BINDING"),
        (2, "DENSE_EVAL_GRADER_ROW_BINDING"),
        (3, "DENSE_EVAL_GRADER_ROWS"),
        (4, "DENSE_EVAL_FROZEN_GRADER_IDENTITY"),
        (5, "DENSE_EVAL_FROZEN_GRADER_IDENTITY"),
        (6, "DENSE_EVAL_FROZEN_GRADER_IDENTITY"),
        (7, "DENSE_EVAL_FROZEN_GRADER_IDENTITY"),
        (8, "DENSE_EVAL_FROZEN_GRADER_IDENTITY"),
        (9, "DENSE_EVAL_FROZEN_GRADER_IDENTITY"),
        (10, "DENSE_EVAL_FROZEN_GRADER_IDENTITY"),
        (11, "DENSE_EVAL_LABEL_ACTION"),
    ] {
        let mut plan: GraderPlan = serde_json::from_slice(&c.plan).unwrap();
        match which {
            0 => plan.rows[0].panel = Panel::Retention,
            1 => plan.rows.swap(0, 1),
            2 => plan.rows[0].input_digest[0] ^= 1,
            3 => {
                plan.rows.pop();
            }
            4 => plan.pair.parent_generation += 1,
            5 => plan.pair.candidate_ids.reverse(),
            6 => plan.pair.candidate_sha256[0] ^= 1,
            7 => plan.pair.candidate_binding_digest[0] ^= 1,
            8 => plan.worker_request_sha256[0] ^= 1,
            9 => plan.action_rule = "retyped-action-rule".into(),
            10 => plan.pair.candidate_generation += 1,
            11 => plan.rows[0].expected_action_id = "outside-candidates".into(),
            _ => unreachable!(),
        }
        let raw = serde_json::to_vec(&plan).unwrap();
        assert_ne!(raw, c.plan);
        refusal(c.grade(&prediction, &raw, &c.exposure), reason);
        refusal(
            validate_retained_labels(&identity, &raw, &c.exposure),
            reason,
        );
    }
    // A different *valid* action label must not pass the genuine retained
    // original digest. Regrading under a deliberately new digest is only a
    // descriptive negative observation, not a reusable permission.
    let mut label: GraderPlan = serde_json::from_slice(&c.plan).unwrap();
    assert_eq!(
        label.rows[0].expected_action_id,
        prediction.pair.candidate_ids[0]
    );
    label.rows[0].expected_action_id = prediction.pair.candidate_ids[1].clone();
    let replaced = serde_json::to_vec(&label).unwrap();
    refusal(
        grade_with_retained_labels(
            &prediction,
            &replaced,
            sha(&c.plan),
            &c.exposure,
            sha(&c.exposure),
        ),
        "DENSE_EVAL_RETAINED_BYTES",
    );
    assert_eq!(
        c.grade(&prediction, &replaced, &c.exposure)
            .unwrap()
            .future_success_count_delta,
        -1
    );
}

#[test]
fn grading_rejects_malformed_and_noncanonical_rehashed_inputs() {
    let c = FreshCase::load("unsigned-gain");
    let prediction = c.prediction().unwrap();
    let original = std::str::from_utf8(&c.plan).unwrap();
    let generation = prediction.pair.candidate_generation;
    let field = format!("\"candidate_generation\":{generation}");
    let variants = [
        original.replacen(&field, &format!("{field}.0"), 1),
        original.replacen(&field, "\"candidate_generation\":true", 1),
        original.replacen(&field, "\"candidate_generation\":NaN", 1),
        original.replacen(&field, &format!("{field},{field}"), 1),
        original.replacen("trnm-hepta", "\\u0074rnm-hepta", 1),
        format!("{original}\n"),
        format!("{{\"learning_reward_authorized\":true,{}", &original[1..]),
    ];
    for value in variants {
        assert_ne!(value, original);
        assert!(c.grade(&prediction, value.as_bytes(), &c.exposure).is_err());
    }
    let value: serde_json::Value = serde_json::from_slice(&c.plan).unwrap();
    let reordered = serde_json::to_vec(&value).unwrap();
    assert_ne!(reordered, c.plan);
    refusal(
        c.grade(&prediction, &reordered, &c.exposure),
        "DENSE_EVAL_CANONICAL_BYTES",
    );
    let worker = std::str::from_utf8(&c.worker).unwrap();
    for field in [
        "expected_action_id",
        "labels",
        "current_source_permission",
        "final_use",
        "useful",
    ] {
        let raw = format!("{{\"{field}\":true,{}", &worker[1..]);
        assert!(evaluate_panel(
            raw.as_bytes(),
            sha(raw.as_bytes()),
            &c.pair,
            &c.parent,
            &c.candidate
        )
        .is_err());
        assert!(admit_panel_identity(
            raw.as_bytes(),
            sha(raw.as_bytes()),
            &c.pair,
            &c.parent,
            &c.candidate
        )
        .is_err());
    }
}

#[test]
fn grading_metadata_and_negative_observations_carry_no_effect_authority() {
    for (name, delta, preserved) in [
        ("unsigned-gain", 1, true),
        ("signed-tie", -1, true),
        ("unique-tie", -1, true),
        ("uncertainty-abstain", 0, false),
    ] {
        let c = FreshCase::load(name);
        let identity = c.identity().unwrap();
        let prediction = c.prediction().unwrap();
        let grade = c.grade(&prediction, &c.plan, &c.exposure).unwrap();
        assert_eq!(
            identity.worker_request_sha256,
            prediction.worker_request_sha256
        );
        assert_eq!(identity.pair, prediction.pair);
        assert_eq!(grade.future_success_count_delta, delta);
        assert_eq!(grade.old_parent_successes_preserved, preserved);
        let id = serde_json::to_value(identity).unwrap();
        let pred = serde_json::to_value(prediction).unwrap();
        let grade = serde_json::to_value(grade).unwrap();
        for row in id["rows"].as_array().unwrap() {
            for forbidden in [
                "parent_action_id",
                "candidate_action_id",
                "expected_action_id",
                "correct",
            ] {
                assert!(row.get(forbidden).is_none());
            }
        }
        for row in pred["rows"].as_array().unwrap() {
            for forbidden in ["expected_action_id", "correct", "authorized"] {
                assert!(row.get(forbidden).is_none());
            }
        }
        for value in [&id, &pred, &grade] {
            for forbidden in [
                "useful",
                "authorized",
                "adopted",
                "settlement",
                "reward",
                "qualified",
                "final_use",
                "learning_reward_authorized",
            ] {
                assert!(value.get(forbidden).is_none());
            }
        }
    }
}

#[test]
fn grading_metadata_refuses_aliases_and_empty_exposure_even_without_prediction() {
    for (name, reason) in [
        ("worker-row-order", "DENSE_EVAL_ROW_ORDER"),
        (
            "repeated-effective-input",
            "DENSE_EVAL_REPEATED_EFFECTIVE_INPUT",
        ),
        ("omitted-panel", "DENSE_EVAL_PANEL_SCHEDULE"),
        ("wrong-namespace", "DENSE_EVAL_ACTION_CONTRACT"),
    ] {
        refusal(FreshCase::load(name).identity(), reason);
    }
    let c = FreshCase::load("unique-gain");
    let identity = c.identity().unwrap();
    let prediction = c.prediction().unwrap();
    let mut swapped: WorkerRequest = serde_json::from_slice(&c.worker).unwrap();
    swapped.panels.swap(0, 1);
    let swapped = serde_json::to_vec(&swapped).unwrap();
    refusal(
        admit_panel_identity(&swapped, sha(&swapped), &c.pair, &c.parent, &c.candidate),
        "DENSE_EVAL_PANEL_SCHEDULE",
    );
    refusal(
        evaluate_panel(&swapped, sha(&swapped), &c.pair, &c.parent, &c.candidate),
        "DENSE_EVAL_PANEL_SCHEDULE",
    );
    let mut exposure: Exposure = serde_json::from_slice(&c.exposure).unwrap();
    exposure.known_input_digests.clear();
    let exposure = serde_json::to_vec(&exposure).unwrap();
    let mut plan: GraderPlan = serde_json::from_slice(&c.plan).unwrap();
    plan.known_inputs_sha256 = sha(&exposure);
    let plan = serde_json::to_vec(&plan).unwrap();
    refusal(
        validate_retained_labels(&identity, &plan, &exposure),
        "DENSE_EVAL_EXPOSURE_SET",
    );
    refusal(
        c.grade(&prediction, &plan, &exposure),
        "DENSE_EVAL_EXPOSURE_SET",
    );
    // The unique-maximum profile must independently reject an already known
    // future input, even with newly rehashed, otherwise well-formed labels.
    let mut exposure: Exposure = serde_json::from_slice(&c.exposure).unwrap();
    exposure
        .known_input_digests
        .push(prediction.rows[0].input_digest);
    exposure.known_input_digests.sort();
    let exposure = serde_json::to_vec(&exposure).unwrap();
    let mut plan: GraderPlan = serde_json::from_slice(&c.plan).unwrap();
    plan.known_inputs_sha256 = sha(&exposure);
    let plan = serde_json::to_vec(&plan).unwrap();
    refusal(
        validate_retained_labels(&identity, &plan, &exposure),
        "DENSE_EVAL_KNOWN_FUTURE_INPUT",
    );
    refusal(
        c.grade(&prediction, &plan, &exposure),
        "DENSE_EVAL_KNOWN_FUTURE_INPUT",
    );
}

#[test]
fn grading_unique_and_lowest_maximum_contracts_are_not_interchangeable() {
    let c = FreshCase::load("unique-tie");
    let prediction = c.prediction().unwrap();
    let mut worker: WorkerRequest = serde_json::from_slice(&c.worker).unwrap();
    worker.profile = WORKER_PROFILE.into();
    let worker = serde_json::to_vec(&worker).unwrap();
    refusal(
        admit_panel_identity(&worker, sha(&worker), &c.pair, &c.parent, &c.candidate),
        "DENSE_EVAL_ACTION_CONTRACT",
    );
    let mut plan: GraderPlan = serde_json::from_slice(&c.plan).unwrap();
    plan.profile = GRADER_PROFILE.into();
    refusal(
        c.grade(
            &prediction,
            &serde_json::to_vec(&plan).unwrap(),
            &c.exposure,
        ),
        "DENSE_EVAL_GRADER_PROFILE",
    );
    plan.profile = UNIQUE_GRADER_PROFILE.into();
    plan.action_rule = RULE.into();
    refusal(
        c.grade(
            &prediction,
            &serde_json::to_vec(&plan).unwrap(),
            &c.exposure,
        ),
        "DENSE_EVAL_FROZEN_GRADER_IDENTITY",
    );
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
    assert_eq!(
        selected(&output, &ids, ActionContract::UniqueMaximum).unwrap(),
        None
    );
    output.logits_q24[1] = 0;
    assert_eq!(
        selected(&output, &ids, ActionContract::UniqueMaximum).unwrap(),
        Some("b".into())
    );
    output.abstain = true;
    assert_eq!(
        selected(&output, &ids, ActionContract::LowestMaximum).unwrap(),
        None
    );
    assert_eq!(
        selected(&output, &ids, ActionContract::UniqueMaximum).unwrap(),
        None
    );
    output.logits_q24.clear();
    refusal(
        selected(&output, &ids, ActionContract::UniqueMaximum),
        "DENSE_EVAL_ACTION_WIDTH",
    );
}

// The wide control is generated from the existing authored 5-coordinate
// fixture. Only the deterministic synthetic coordinates are extended; no old
// wide artifact or historical label fixture is copied into this test.
#[derive(Deserialize, Serialize)]
struct WideHead {
    profile: String,
    cell_id: String,
    generation: u64,
    encoder_digest: [u8; 32],
    head_digest: [u8; 32],
    input_width: usize,
    action_width: usize,
    weights_q24: Vec<i64>,
    bias_q24: Vec<i64>,
    abstain_threshold_q24: i64,
}
#[derive(Deserialize, Serialize)]
struct WideRow {
    request_id: String,
    input_q24: Vec<i64>,
}
#[derive(Deserialize, Serialize)]
struct WidePair {
    profile: String,
    parent_sha256: [u8; 32],
    candidate_sha256: [u8; 32],
    source_profile_digest: [u8; 32],
    parent_binding_digest: [u8; 32],
    candidate_binding_digest: [u8; 32],
    candidate_ids: Vec<String>,
    rows: Vec<WideRow>,
}
fn widen(raw: &[u8], source: [u8; 32], candidates: &[String]) -> (Vec<u8>, [u8; 32]) {
    const WIDTH: usize = 3072;
    const Q: i64 = 1 << 24;
    let mut head: WideHead = serde_json::from_slice(raw).unwrap();
    let old_width = head.input_width;
    let mut weights = vec![0; WIDTH * (head.action_width + 2)];
    for (i, row) in head.weights_q24.chunks_exact(old_width).enumerate() {
        weights[i * WIDTH..i * WIDTH + old_width].copy_from_slice(row);
    }
    // Both artifact generations receive the same immutable uncertainty row.
    weights[(head.action_width + 1) * WIDTH + 3] = Q;
    head.weights_q24 = weights;
    head.input_width = WIDTH;
    let mut encoder = b"hepta.cell-head-dual-identity.feature-space.v1\0cell-head-dual-signed-identity-q24-v1\0owner-supplied-signed-q24-identity-features-v1\0".to_vec();
    encoder.extend(source);
    encoder.extend((WIDTH as u64).to_le_bytes());
    head.encoder_digest = sha(&encoder);
    let mut body = b"hepta.neuron.cell-head.v1".to_vec();
    body.extend((head.cell_id.len() as u64).to_be_bytes());
    body.extend(head.cell_id.as_bytes());
    body.extend(head.generation.to_be_bytes());
    body.extend(head.encoder_digest);
    body.extend((WIDTH as u64).to_be_bytes());
    body.extend((head.action_width as u64).to_be_bytes());
    body.extend(head.abstain_threshold_q24.to_be_bytes());
    for values in [&head.weights_q24, &head.bias_q24] {
        body.extend((values.len() as u64).to_be_bytes());
        for value in values {
            body.extend(value.to_be_bytes());
        }
    }
    head.head_digest = sha(&body);
    let bytes = serde_json::to_vec(&head).unwrap();
    let identity = serde_json::json!([
        "cell-head-dual-owner-identity-feature-binding-v1",
        "owner-supplied-signed-q24-identity-features-v1",
        sha(&bytes),
        source,
        WIDTH,
        candidates,
        head.cell_id,
        head.generation,
        head.encoder_digest,
        head.head_digest,
        WIDTH
    ]);
    (bytes, sha(&serde_json::to_vec(&identity).unwrap()))
}
fn wide_worker(pair: &[u8], rows: &[WideRow], profile: &str) -> Vec<u8> {
    let split = rows.len() / 2;
    serde_json::to_vec(&WorkerRequest {
        profile: profile.into(),
        pair_contract_sha256: sha(pair),
        panels: vec![
            Assignment {
                panel: Panel::Future,
                request_ids: rows[..split].iter().map(|r| r.request_id.clone()).collect(),
            },
            Assignment {
                panel: Panel::Retention,
                request_ids: rows[split..].iter().map(|r| r.request_id.clone()).collect(),
            },
        ],
    })
    .unwrap()
}
#[test]
fn authored_3072_coordinates_keep_exact_ties_one_unit_negatives_and_pair_bound() {
    const Q: i64 = 1 << 24;
    let c = FreshCase::load("unique-tie");
    let mut pair: WidePair = serde_json::from_slice(&c.pair).unwrap();
    let (parent, parent_binding) =
        widen(&c.parent, pair.source_profile_digest, &pair.candidate_ids);
    let (candidate, candidate_binding) = widen(
        &c.candidate,
        pair.source_profile_digest,
        &pair.candidate_ids,
    );
    pair.parent_sha256 = sha(&parent);
    pair.candidate_sha256 = sha(&candidate);
    pair.parent_binding_digest = parent_binding;
    pair.candidate_binding_digest = candidate_binding;
    let coords = [
        [Q, 2 * Q, 0, 0],
        [Q, 2 * Q - 1, 0, 0],
        [Q, 2 * Q + 1, 0, 0],
        [-Q, -3 * Q, 0, 0],
        [Q, 0, 0, 1],
        [Q, 3 * Q / 2, 0, 0],
    ];
    pair.rows = coords
        .into_iter()
        .enumerate()
        .map(|(i, x)| {
            let mut input_q24 = vec![0; 3072];
            input_q24[..x.len()].copy_from_slice(&x);
            WideRow {
                request_id: format!("authored-wide-{i}"),
                input_q24,
            }
        })
        .collect();
    let raw = serde_json::to_vec(&pair).unwrap();
    assert!(raw.len() < MAX_BYTES);
    let worker = wide_worker(&raw, &pair.rows, UNIQUE_WORKER_PROFILE);
    let prediction = evaluate_panel(&worker, sha(&worker), &raw, &parent, &candidate).unwrap();
    let expected = [None, Some(0usize), Some(1), Some(0), None, Some(0)];
    for (row, want) in prediction.rows.iter().zip(expected) {
        assert_eq!(
            row.candidate_action_id.as_deref(),
            want.map(|i| pair.candidate_ids[i].as_str())
        );
    }
    // Declare labels independently from the authored numerical expectations.
    // One future gain and one old success regression must coexist; a positive
    // future count does not hide the retention failure or create authority.
    let mut known_inputs: Vec<_> = prediction.rows[3..]
        .iter()
        .map(|r| r.input_digest)
        .collect();
    known_inputs.sort();
    let exposure = serde_json::to_vec(&Exposure {
        profile: EXPOSURE_PROFILE.into(),
        input_context_digest: prediction.pair.input_context_digest,
        known_input_digests: known_inputs,
    })
    .unwrap();
    let labels = [0usize, 0, 1, 0, 0, 1];
    let plan = serde_json::to_vec(&GraderPlan {
        profile: UNIQUE_GRADER_PROFILE.into(),
        worker_request_sha256: sha(&worker),
        pair: prediction.pair.clone(),
        known_inputs_sha256: sha(&exposure),
        action_rule: UNIQUE_RULE.into(),
        rows: prediction
            .rows
            .iter()
            .zip(labels)
            .map(|(row, label)| LabelRow {
                panel: row.panel,
                request_id: row.request_id.clone(),
                input_digest: row.input_digest,
                expected_action_id: pair.candidate_ids[label].clone(),
            })
            .collect(),
    })
    .unwrap();
    let grade =
        grade_with_retained_labels(&prediction, &plan, sha(&plan), &exposure, sha(&exposure))
            .unwrap();
    assert_eq!(grade.future_success_count_delta, 1);
    assert_eq!(grade.retention.parent_only, 1);
    assert!(!grade.old_parent_successes_preserved);
    // The explicit legacy signed domain retains its lowest-max tie rule.
    pair.profile = "trnm-hepta-cell-head-signed-dual-pair-replay-v1".into();
    let legacy = serde_json::to_vec(&pair).unwrap();
    let worker = wide_worker(&legacy, &pair.rows, WORKER_PROFILE);
    let prediction = evaluate_panel(&worker, sha(&worker), &legacy, &parent, &candidate).unwrap();
    assert_eq!(
        prediction.rows[0].candidate_action_id.as_deref(),
        Some(pair.candidate_ids[0].as_str())
    );
    pair.profile = "trnm-hepta-cell-head-signed-dual-unique-maximum-pair-replay-v1".into();
    pair.rows[1].input_q24 = pair.rows[0].input_q24.clone();
    let duplicate = serde_json::to_vec(&pair).unwrap();
    let worker = wide_worker(&duplicate, &pair.rows, UNIQUE_WORKER_PROFILE);
    refusal(
        admit_panel_identity(&worker, sha(&worker), &duplicate, &parent, &candidate),
        "DENSE_EVAL_REPEATED_EFFECTIVE_INPUT",
    );
    pair.rows = (0..64)
        .map(|i| {
            let mut input_q24 = vec![Q; 3072];
            input_q24[3071] += i;
            WideRow {
                request_id: format!("bounded-wide-{i}"),
                input_q24,
            }
        })
        .collect();
    let oversized = serde_json::to_vec(&pair).unwrap();
    assert!(oversized.len() > MAX_BYTES);
    let worker = wide_worker(&oversized, &pair.rows, UNIQUE_WORKER_PROFILE);
    refusal(
        admit_panel_identity(&worker, sha(&worker), &oversized, &parent, &candidate),
        "HEAD_CONTRACT_SHA256",
    );
}
