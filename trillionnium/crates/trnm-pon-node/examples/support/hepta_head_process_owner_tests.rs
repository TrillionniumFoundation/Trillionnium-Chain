//! Private transport negatives only; these fixtures do not stand in for live
//! process execution. The standalone owned-target probe supplies actual joins.
use super::super::{
    admit_panel_identity, evaluate_panel, Assignment, WorkerRequest, WORKER_PROFILE,
};
use super::*;

#[test]
fn unique_private_frame_cannot_substitute_old_profile_or_rule() {
    const P: &[u8] = include_bytes!(
        "../../tests/fixtures/hepta_unique_maximum_controls_v1/parent-artifact.json"
    );
    const C: &[u8] = include_bytes!(
        "../../tests/fixtures/hepta_unique_maximum_controls_v1/candidate-artifact.json"
    );
    const PAIR: &[u8] = include_bytes!(
        "../../tests/fixtures/hepta_unique_maximum_controls_v1/replay-contract.json"
    );
    const W: &[u8] =
        include_bytes!("../../tests/fixtures/hepta_unique_maximum_controls_v1/worker-request.json");
    let identity = || admit_panel_identity(W, sha(W), PAIR, P, C).unwrap();
    let prediction = evaluate_panel(W, sha(W), PAIR, P, C).unwrap();
    let mut output = WireOutput {
        profile: "trnm-hepta-head-process-output-v1".into(),
        process_id: 123,
        kernel_process_cpu_seconds: 1,
        process_cpu_before_input_ns: 1,
        prediction: serde_json::from_value(serde_json::to_value(prediction).unwrap()).unwrap(),
    };
    let accepted = prediction_from_live_output(identity(), &wire(&output), 1).unwrap();
    assert_eq!(accepted.rows[0].candidate_action_id, None);
    output.prediction.profile = "trnm-hepta-head-panel-prediction-v1".into();
    assert!(prediction_from_live_output(identity(), &wire(&output), 1)
        .unwrap_err()
        .to_string()
        .contains("HEAD_LIVE_NATIVE_IDENTITY"));
    output.prediction.profile = "trnm-hepta-head-unique-maximum-panel-prediction-v1".into();
    output.prediction.action_rule = "argmax-lowest-unless-abstain-v1".into();
    assert!(prediction_from_live_output(identity(), &wire(&output), 1)
        .unwrap_err()
        .to_string()
        .contains("HEAD_LIVE_NATIVE_IDENTITY"));
}
const PARENT: &[u8] =
    include_bytes!("../../tests/fixtures/hepta_dense_head_v1/parent-artifact.json");
const CANDIDATE: &[u8] =
    include_bytes!("../../tests/fixtures/hepta_dense_head_v1/candidate-artifact.json");
const PAIR: &[u8] = include_bytes!("../../tests/fixtures/hepta_dense_head_v1/replay-contract.json");
fn worker() -> Vec<u8> {
    serde_json::to_vec(&WorkerRequest {
        profile: WORKER_PROFILE.into(),
        pair_contract_sha256: sha(PAIR),
        panels: vec![
            Assignment {
                panel: Panel::Future,
                request_ids: (0..3).map(|i| format!("operator-fixture-{i}")).collect(),
            },
            Assignment {
                panel: Panel::Retention,
                request_ids: (3..6).map(|i| format!("operator-fixture-{i}")).collect(),
            },
        ],
    })
    .unwrap()
}
fn identity() -> AdmittedPanelIdentity {
    let w = worker();
    admit_panel_identity(&w, sha(&w), PAIR, PARENT, CANDIDATE).unwrap()
}
fn output() -> WireOutput {
    let w = worker();
    let p = evaluate_panel(&w, sha(&w), PAIR, PARENT, CANDIDATE).unwrap();
    WireOutput {
        profile: "trnm-hepta-head-process-output-v1".into(),
        process_id: 123,
        kernel_process_cpu_seconds: 1,
        process_cpu_before_input_ns: 1,
        prediction: serde_json::from_value(serde_json::to_value(p).unwrap()).unwrap(),
    }
}
fn wire(output: &WireOutput) -> Vec<u8> {
    let mut raw = serde_json::to_vec(output).unwrap();
    raw.push(b'\n');
    raw
}
#[test]
fn private_wire_checks_exact_panel_row_action_and_generation_without_recomputing() {
    let mut p = output();
    p.prediction.rows[0].panel = Panel::Retention;
    assert!(prediction_from_live_output(identity(), &wire(&p), 1)
        .unwrap_err()
        .to_string()
        .contains("HEAD_LIVE_NATIVE_ROW"));
    let mut p = output();
    p.prediction.rows.swap(0, 1);
    assert!(prediction_from_live_output(identity(), &wire(&p), 1).is_err());
    let mut p = output();
    p.prediction.rows[0].input_digest[0] ^= 1;
    assert!(prediction_from_live_output(identity(), &wire(&p), 1).is_err());
    let mut p = output();
    p.prediction.rows[0].candidate_action_id = Some("unknown".into());
    assert!(prediction_from_live_output(identity(), &wire(&p), 1).is_err());
    let mut p = output();
    p.prediction.pair.candidate_generation -= 1;
    assert!(prediction_from_live_output(identity(), &wire(&p), 1).is_err());
    let mut p = output();
    p.prediction.pair.candidate_ids.swap(0, 1);
    assert!(prediction_from_live_output(identity(), &wire(&p), 1).is_err());
}
#[test]
fn private_wire_rejects_duplicate_bool_float_nan_and_authority_fields() {
    let raw = String::from_utf8(wire(&output())).unwrap();
    for changed in [
        raw.replace(
            "\"process_id\":123",
            "\"process_id\":123,\"process_id\":123",
        ),
        raw.replace("\"process_id\":123", "\"process_id\":true"),
        raw.replace("\"process_id\":123", "\"process_id\":123.0"),
        raw.replace("\"process_id\":123", "\"process_id\":NaN"),
        raw.replace(
            "\"process_id\":123",
            "\"process_id\":123,\"authorized\":true",
        ),
        format!(" {}", raw),
    ] {
        assert!(prediction_from_live_output(identity(), changed.as_bytes(), 1).is_err());
    }
}
#[test]
fn private_wire_does_not_accept_a_prior_prediction_as_a_process_return() {
    let mut old = serde_json::to_vec(&output().prediction).unwrap();
    old.push(b'\n');
    assert!(prediction_from_live_output(identity(), &old, 1).is_err());
    let p = output();
    assert!(prediction_from_live_output(identity(), &wire(&p), 0).is_err());
}
#[test]
fn fixed_owner_refuses_canonical_retarget_or_rehashed_implementation_selection() {
    let temp = tempfile::tempdir().unwrap();
    let root = temp.path().join("owner");
    let id = [1; 32];
    FixedProcessOwner::create(&root, id, ProcessLimits::new(1, 1_000_000_000).unwrap()).unwrap();
    assert!(FixedProcessOwner::open(&root, [2; 32]).is_err());
    let raw = fs::read(root.join("OWNER.json")).unwrap();
    let mut config: Configuration = serde_json::from_slice(&raw).unwrap();
    config.native.sha256[0] ^= 1;
    fs::write(root.join("OWNER.json"), canonical(&config).unwrap()).unwrap();
    assert!(FixedProcessOwner::open(&root, id).is_err());
    fs::write(root.join("OWNER.json"), raw).unwrap();
    assert!(
        FixedProcessOwner::create(&root, id, ProcessLimits::new(1, 1_000_000_000).unwrap())
            .is_err()
    );
}
#[test]
fn limits_and_owner_paths_cannot_disable_or_alias_the_fixed_profile() {
    for (cpu, wall) in [
        (0, 1_000_000_000),
        (31, 1_000_000_000),
        (1, 0),
        (1, 120_000_000_001),
    ] {
        assert!(ProcessLimits::new(cpu, wall).is_err());
    }
    let temp = tempfile::tempdir().unwrap();
    let root = temp.path().join("owner");
    FixedProcessOwner::create(
        &root,
        [1; 32],
        ProcessLimits::new(1, 1_000_000_000).unwrap(),
    )
    .unwrap();
    let alias = temp.path().join("alias");
    std::os::unix::fs::symlink(&root, &alias).unwrap();
    assert!(FixedProcessOwner::open(&alias, [1; 32]).is_err());
}
