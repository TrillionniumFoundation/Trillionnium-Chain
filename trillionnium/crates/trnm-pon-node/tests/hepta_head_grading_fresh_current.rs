// Authored current data-only controls; no original labels, owner or payment.
#[path = "../examples/support/hepta_cell_head_v1.rs"]
mod hepta_cell_head_v1;
#[path = "../examples/support/hepta_head_grading.rs"]
mod hepta_head_grading;
use hepta_head_grading::{
    admit_panel_identity, admit_panel_request, evaluate_panel, grade_with_retained_labels,
    validate_retained_labels,
};
use serde_json::Value;
use sha2::{Digest, Sha256};
struct Case {
    parent: Vec<u8>,
    candidate: Vec<u8>,
    contract: Vec<u8>,
    worker: Vec<u8>,
    plan: Vec<u8>,
    exposure: Vec<u8>,
    worker_pin: [u8; 32],
    plan_pin: [u8; 32],
    exposure_pin: [u8; 32],
    expected: Value,
}
fn sha(b: &[u8]) -> [u8; 32] {
    Sha256::digest(b).into()
}
fn case(v: &Value) -> Case {
    let bytes = |k: &str| hex::decode(v[k].as_str().unwrap()).unwrap();
    let pin = |k: &str| bytes(k).try_into().unwrap();
    let c = Case {
        parent: bytes("parent"),
        candidate: bytes("candidate"),
        contract: bytes("contract"),
        worker: bytes("worker"),
        plan: bytes("plan"),
        exposure: bytes("exposure"),
        worker_pin: pin("worker_sha256"),
        plan_pin: pin("plan_sha256"),
        exposure_pin: pin("exposure_sha256"),
        expected: v["expected"].clone(),
    };
    assert_eq!(sha(&c.worker), c.worker_pin);
    assert_eq!(sha(&c.plan), c.plan_pin);
    assert_eq!(sha(&c.exposure), c.exposure_pin);
    c
}
fn refusal<T>(r: trnm_pon_node::Result<T>, expected: &str) {
    match r {
        Ok(_) => panic!("accepted negative: {expected}"),
        Err(e) => assert!(
            e.to_string().contains(expected),
            "expected {expected}, got {e}"
        ),
    }
}
fn evaluate(c: &Case) -> trnm_pon_node::Result<hepta_head_grading::PanelPrediction> {
    evaluate_panel(
        &c.worker,
        c.worker_pin,
        &c.contract,
        &c.parent,
        &c.candidate,
    )
}
fn grade(
    c: &Case,
    p: &hepta_head_grading::PanelPrediction,
) -> trnm_pon_node::Result<hepta_head_grading::GradeObservation> {
    grade_with_retained_labels(p, &c.plan, c.plan_pin, &c.exposure, c.exposure_pin)
}
fn positive(name: &str, c: &Case) {
    let admission = admit_panel_request(&c.worker, c.worker_pin).unwrap();
    assert_eq!(
        admission.uses_unique_maximum(),
        c.expected["unique"].as_bool().unwrap()
    );
    assert_eq!(
        admission.row_count(),
        c.expected["identity_rows"].as_array().unwrap().len()
    );
    let replay =
        hepta_cell_head_v1::replay_pair(&c.contract, sha(&c.contract), &c.parent, &c.candidate)
            .unwrap();
    let replay = serde_json::to_value(replay).unwrap();
    assert_eq!(
        replay["rows"].as_array().unwrap().len(),
        c.expected["prediction_rows"].as_array().unwrap().len()
    );
    for (row, expected) in replay["rows"]
        .as_array()
        .unwrap()
        .iter()
        .zip(c.expected["prediction_rows"].as_array().unwrap())
    {
        assert_eq!(row["request_id"], expected["request_id"]);
    }
    let id = admit_panel_identity(
        &c.worker,
        c.worker_pin,
        &c.contract,
        &c.parent,
        &c.candidate,
    )
    .unwrap();
    assert_eq!(
        id.uses_unique_maximum(),
        c.expected["unique"].as_bool().unwrap()
    );
    assert_eq!(
        id.row_count(),
        c.expected["identity_rows"].as_array().unwrap().len()
    );
    let identity = serde_json::to_value(&id).unwrap();
    assert_eq!(identity["rows"], c.expected["identity_rows"]);
    assert_eq!(identity["action_rule"], c.expected["action_rule"]);
    assert!(identity.get("success").is_none() && identity.get("labels").is_none());
    validate_retained_labels(&id, &c.plan, &c.exposure).unwrap();
    let p = evaluate(c).unwrap();
    let observed = serde_json::to_value(&p).unwrap();
    assert_eq!(observed["rows"], c.expected["prediction_rows"]);
    assert_eq!(observed["action_rule"], c.expected["action_rule"]);
    let grade_observation = grade(c, &p).unwrap();
    let g = serde_json::to_value(&grade_observation).unwrap();
    let retained = serde_json::to_value(grade_observation.retained_counts()).unwrap();
    for k in [
        "future",
        "retention",
        "future_success_count_delta",
        "old_parent_successes_preserved",
    ] {
        assert_eq!(retained[k], c.expected[k], "{name} retained {k}");
    }
    assert_eq!(retained.as_object().unwrap().len(), 4);
    assert!(retained.get("action_rule").is_none());
    for k in [
        "future",
        "retention",
        "future_success_count_delta",
        "old_parent_successes_preserved",
        "action_rule",
    ] {
        assert_eq!(g[k], c.expected[k], "{name} {k}");
    }
    assert!(
        g.get("useful_work").is_none()
            && g.get("payment").is_none()
            && g.get("production_adoption").is_none()
    );
    println!("PASS {name}: opaque evaluation + metadata/label-separated grading equals independent action oracle");
}
fn negative(name: &str, v: &Value) {
    let c = case(v);
    let expected = v["error"].as_str().unwrap();
    match v["phase"].as_str().unwrap() {
        "predict" => refusal(evaluate(&c), expected),
        "grade" => {
            let p = evaluate(&c).unwrap();
            refusal(grade(&c, &p), expected);
        }
        _ => panic!("unexpected test phase"),
    }
    println!("PASS {name}: {expected}");
}

fn bundled(name: &str) -> Value {
    let v: Value = serde_json::from_slice(include_bytes!(
        "fixtures/hepta-head-grading-fresh-current-v1/fresh-grade-panels.json"
    ))
    .unwrap();
    v["cases"][name].clone()
}
#[test]
fn fresh_unsigned_gain() {
    positive("unsigned-gain", &case(&bundled("unsigned-gain")));
}
#[test]
fn fresh_signed_gain() {
    positive("signed-gain", &case(&bundled("signed-gain")));
}
#[test]
fn fresh_unique_gain() {
    positive("unique-gain", &case(&bundled("unique-gain")));
}
#[test]
fn fresh_signed_tie() {
    positive("signed-tie", &case(&bundled("signed-tie")));
}
#[test]
fn fresh_unique_tie() {
    positive("unique-tie", &case(&bundled("unique-tie")));
}
#[test]
fn fresh_uncertainty_abstain() {
    positive(
        "uncertainty-abstain",
        &case(&bundled("uncertainty-abstain")),
    );
}
#[test]
fn refuses_omitted_panel() {
    negative("omitted-panel", &bundled("omitted-panel"));
}
#[test]
fn refuses_unknown_worker_profile() {
    negative("unknown-worker-profile", &bundled("unknown-worker-profile"));
}
#[test]
fn refuses_wrong_namespace() {
    negative("wrong-namespace", &bundled("wrong-namespace"));
}
#[test]
fn refuses_worker_row_order() {
    negative("worker-row-order", &bundled("worker-row-order"));
}
#[test]
fn refuses_repeated_effective_input() {
    negative(
        "repeated-effective-input",
        &bundled("repeated-effective-input"),
    );
}
#[test]
fn refuses_unknown_worker_label_field() {
    negative(
        "unknown-worker-label-field",
        &bundled("unknown-worker-label-field"),
    );
}
#[test]
fn refuses_label_row_binding() {
    negative("label-row-binding", &bundled("label-row-binding"));
}
#[test]
fn refuses_unknown_action_label() {
    negative("unknown-action-label", &bundled("unknown-action-label"));
}
#[test]
fn refuses_wrong_grader_namespace() {
    negative("wrong-grader-namespace", &bundled("wrong-grader-namespace"));
}
#[test]
fn refuses_wrong_pair_identity() {
    negative("wrong-pair-identity", &bundled("wrong-pair-identity"));
}
#[test]
fn refuses_known_future_input() {
    negative("known-future-input", &bundled("known-future-input"));
}
#[test]
fn refuses_duplicate_exposure() {
    negative("duplicate-exposure", &bundled("duplicate-exposure"));
}
#[test]
fn refuses_wrong_exposure_context() {
    negative("wrong-exposure-context", &bundled("wrong-exposure-context"));
}

#[test]
fn refuses_wrong_worker_retained_pin() {
    let c = case(&bundled("unsigned-gain"));
    refusal(
        evaluate_panel(&c.worker, [0; 32], &c.contract, &c.parent, &c.candidate),
        "DENSE_EVAL_RETAINED_BYTES",
    );
}
#[test]
fn refuses_wrong_label_retained_pin() {
    let c = case(&bundled("unsigned-gain"));
    let p = evaluate(&c).unwrap();
    refusal(
        grade_with_retained_labels(&p, &c.plan, [0; 32], &c.exposure, c.exposure_pin),
        "DENSE_EVAL_RETAINED_BYTES",
    );
}
#[test]
fn refuses_wrong_exposure_retained_pin() {
    let c = case(&bundled("unsigned-gain"));
    let p = evaluate(&c).unwrap();
    refusal(
        grade_with_retained_labels(&p, &c.plan, c.plan_pin, &c.exposure, [0; 32]),
        "DENSE_EVAL_RETAINED_BYTES",
    );
}

// Only refusal before kernel limit installation is tested in the parent.
// Actual successful ceiling installation is covered by disposable workers.
#[test]
fn refuses_process_shape_before_budget_installation() {
    refusal(hepta_head_grading::process_entry::run(&[]), "usage:");
    let invalid = [
        "0",
        "does-not-exist",
        "invalid-pin",
        "pair",
        "parent",
        "candidate",
    ]
    .map(String::from);
    refusal(
        hepta_head_grading::process_entry::run(&invalid),
        "HEAD_PROCESS_CPU_BUDGET",
    );
}

#[cfg(target_os = "linux")]
#[test]
fn owner_envelope_bound_and_observation_wire_type() {
    use hepta_head_grading::{ProcessLimits, ProcessObservation};
    let lower = ProcessLimits::new(1, 1_000_000_000).unwrap();
    let upper = ProcessLimits::new(30, 120_000_000_000).unwrap();
    assert_eq!(
        serde_json::to_value(lower).unwrap(),
        serde_json::json!({"cpu_seconds":1,"wall_ns":1_000_000_000u64})
    );
    assert_eq!(
        serde_json::to_value(upper).unwrap(),
        serde_json::json!({"cpu_seconds":30,"wall_ns":120_000_000_000u64})
    );
    for (cpu, wall) in [
        (0, 1_000_000_000),
        (31, 1_000_000_000),
        (1, 999_999_999),
        (30, 120_000_000_001),
    ] {
        refusal(ProcessLimits::new(cpu, wall), "HEAD_LIVE_LIMITS");
    }
    assert!(serde_json::from_value::<ProcessLimits>(
        serde_json::json!({"cpu_seconds":1,"wall_ns":1_000_000_000u64,"authority":true})
    )
    .is_err());
    // The concrete fresh-owner harness serializes actual observations; here
    // preserve the public readback type's serialization contract.
    fn assert_observation_wire<T: serde::Serialize>() {}
    assert_observation_wire::<ProcessObservation>();
}
