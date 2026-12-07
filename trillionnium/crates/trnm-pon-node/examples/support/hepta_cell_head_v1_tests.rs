use super::*;
use serde_json::{json, Value};

const PARENT: &[u8] =
    include_bytes!("../../tests/fixtures/hepta_dense_head_v1/parent-artifact.json");
const CANDIDATE: &[u8] =
    include_bytes!("../../tests/fixtures/hepta_dense_head_v1/candidate-artifact.json");
const CONTRACT: &[u8] =
    include_bytes!("../../tests/fixtures/hepta_dense_head_v1/replay-contract.json");
const EXPECTED: &[u8] =
    include_bytes!("../../tests/fixtures/hepta_dense_head_v1/expected-predictions.json");

fn contract() -> Contract {
    serde_json::from_slice(CONTRACT).unwrap()
}
fn run(c: &Contract, p: &[u8], a: &[u8]) -> Result<ReplayReport> {
    let raw = serde_json::to_vec(c).unwrap();
    replay_pair(&raw, sha(&raw), p, a)
}
fn rejected(result: Result<ReplayReport>, reason: &str) {
    let error = result.unwrap_err().to_string();
    assert!(
        error.contains(reason),
        "{error:?} did not contain {reason:?}"
    );
}
fn repin(c: &mut Contract, p: &Head, a: &Head) -> (Vec<u8>, Vec<u8>) {
    let p_raw = serde_json::to_vec(p).unwrap();
    let a_raw = serde_json::to_vec(a).unwrap();
    c.parent_sha256 = sha(&p_raw);
    c.candidate_sha256 = sha(&a_raw);
    c.parent_binding_digest = binding(p, c.parent_sha256, c).unwrap();
    c.candidate_binding_digest = binding(a, c.candidate_sha256, c).unwrap();
    (p_raw, a_raw)
}
fn changed(change: impl FnOnce(&mut Head, &mut Head, &mut Contract), reason: &str) {
    let mut p: Head = serde_json::from_slice(PARENT).unwrap();
    let mut a: Head = serde_json::from_slice(CANDIDATE).unwrap();
    let mut c = contract();
    change(&mut p, &mut a, &mut c);
    // Adversary may regenerate every unauthenticated descriptive commitment.
    p.head_digest = head_digest(&p);
    a.head_digest = head_digest(&a);
    let (p_raw, a_raw) = repin(&mut c, &p, &a);
    rejected(run(&c, &p_raw, &a_raw), reason);
}

#[test]
fn original_producer_bytes_replay_all_six_exact_q24_predictions() {
    let report = replay_pair(CONTRACT, sha(CONTRACT), PARENT, CANDIDATE).unwrap();
    let expected: Vec<Value> = serde_json::from_slice(EXPECTED).unwrap();
    assert_eq!(report.rows.len(), expected.len());
    for (actual, expected) in report.rows.iter().zip(expected) {
        assert_eq!(actual.request_id, expected["request_id"]);
        assert_eq!(
            serde_json::to_value(&actual.candidate).unwrap(),
            json!({
                "logits_q24":expected["logits_q24"], "value_q24":expected["value_q24"],
                "uncertainty_q24":expected["uncertainty_q24"], "abstain":expected["abstain"]
            })
        );
        assert_eq!(
            actual.parent,
            NumericalOutput {
                logits_q24: vec![8_388_608, 8_388_608],
                value_q24: 0,
                uncertainty_q24: 16_777_216,
                abstain: false,
            }
        );
    }
    // Negative non-integral division must truncate toward zero, not floor.
    assert_eq!(report.rows[0].candidate.logits_q24[0], -1_008_599);
    assert_eq!(report.rows[3].candidate.logits_q24[1], -226_585);
    assert_eq!(
        hex::encode(report.candidate_sha256),
        "10b17ffaa25088dbb610bd91d4e942af6755470c6fa2b743e5e1e16e06b91f50"
    );
}

#[test]
fn independently_pinned_contract_and_artifact_replacements_are_refused() {
    rejected(
        replay_pair(CONTRACT, [0; 32], PARENT, CANDIDATE),
        "HEAD_CONTRACT_SHA256",
    );
    rejected(
        replay_pair(CONTRACT, sha(CONTRACT), CANDIDATE, PARENT),
        "HEAD_ARTIFACT_SHA256",
    );
    let mut c = contract();
    c.profile = "pon-cell-stateful-native-int257-v1".into();
    rejected(run(&c, PARENT, CANDIDATE), "HEAD_PAIR_PROFILE");
    c = contract();
    c.candidate_ids.reverse();
    rejected(run(&c, PARENT, CANDIDATE), "HEAD_ORDERED_BINDING");
    c = contract();
    c.source_profile_digest[0] ^= 1;
    rejected(run(&c, PARENT, CANDIDATE), "HEAD_IDENTITY_COORDINATES");
}

#[test]
fn original_codec_refuses_ambiguous_json_even_with_new_outer_byte_pin() {
    let raw = std::str::from_utf8(CANDIDATE).unwrap();
    let variants = [
        format!("{raw}\n"),
        raw.replacen("\"generation\":2", "\"generation\":2,\"generation\":2", 1),
        raw.replacen("\"generation\":2", "\"generation\":2.0", 1),
        raw.replacen("\"generation\":2", "\"generation\":true", 1),
        raw.replacen("[-57927,0", "[-57927,-0", 1),
        raw.replacen("[-57927,0", "[-57927.0,0", 1),
        raw.replacen("cell-head", "\\u0063ell-head", 1),
        raw.replacen("{", "{\"final_use_granted\":true,", 1),
        raw.replacen("16777216}", "16777216,\"pouw_eligible\":true}", 1),
    ];
    for raw in variants {
        let mut c = contract();
        c.candidate_sha256 = sha(raw.as_bytes());
        assert!(run(&c, PARENT, raw.as_bytes()).is_err(), "accepted {raw}");
    }
    let reordered = raw
        .replacen(
            "\"profile\":\"cell-head-affine-q24-v1\",\"cell_id\":\"cell-success\"",
            "\"cell_id\":\"cell-success\",\"profile\":\"cell-head-affine-q24-v1\"",
            1,
        )
        .into_bytes();
    assert_ne!(reordered, CANDIDATE);
    let mut c = contract();
    c.candidate_sha256 = sha(&reordered);
    rejected(run(&c, PARENT, &reordered), "HEAD_CANONICAL_BYTES");
    let raw = std::str::from_utf8(CONTRACT).unwrap().replacen(
        "\"profile\":",
        "\"operation_consumed\":true,\"profile\":",
        1,
    );
    assert!(replay_pair(raw.as_bytes(), sha(raw.as_bytes()), PARENT, CANDIDATE).is_err());
}

#[test]
fn head_bounds_and_parameter_digest_survive_rehashed_transport() {
    changed(|_, a, _| a.profile = "ILM2".into(), "HEAD_PROFILE");
    changed(|_, a, _| a.cell_id = "x".repeat(129), "HEAD_IDENTITY");
    changed(|_, a, _| a.generation = 0, "HEAD_IDENTITY");
    changed(|_, a, _| a.encoder_digest = [0; 32], "HEAD_EMPTY_DIGEST");
    changed(|_, a, _| a.input_width = usize::MAX, "HEAD_SHAPE");
    changed(|_, a, _| a.action_width = 17, "HEAD_SHAPE");
    changed(
        |_, a, _| {
            a.weights_q24.pop();
        },
        "HEAD_SHAPE",
    );
    changed(
        |_, a, _| a.weights_q24[0] = i64::MIN,
        "HEAD_PARAMETER_RANGE",
    );
    changed(
        |_, a, _| a.abstain_threshold_q24 = -1,
        "HEAD_PARAMETER_RANGE",
    );
    let mut a: Head = serde_json::from_slice(CANDIDATE).unwrap();
    a.weights_q24[0] += 1;
    let raw = serde_json::to_vec(&a).unwrap();
    let mut c = contract();
    c.candidate_sha256 = sha(&raw);
    rejected(run(&c, PARENT, &raw), "HEAD_PARAMETER_DIGEST");
    let huge = vec![b' '; MAX_BYTES + 1];
    c.candidate_sha256 = sha(&huge);
    rejected(run(&c, PARENT, &huge), "HEAD_ARTIFACT_SHA256");
}

#[test]
fn parent_generation_coordinates_and_frozen_rows_are_algebraically_checked() {
    changed(|_, a, _| a.generation = 1, "HEAD_PARENT_RELATION");
    changed(
        |p, a, _| {
            p.generation = u64::MAX;
            a.generation = 1;
        },
        "HEAD_PARENT_RELATION",
    );
    changed(
        |_, a, _| a.cell_id = "different-cell".into(),
        "HEAD_PARENT_RELATION",
    );
    changed(|_, a, _| a.encoder_digest[0] ^= 1, "HEAD_PARENT_RELATION");
    changed(
        |p, a, _| {
            p.encoder_digest = [9; 32];
            a.encoder_digest = [9; 32];
        },
        "HEAD_IDENTITY_COORDINATES",
    );
    changed(|_, a, _| a.weights_q24[28] = 1, "HEAD_FROZEN_AUXILIARY");
    changed(|_, a, _| a.bias_q24[3] = 1, "HEAD_FROZEN_AUXILIARY");
    changed(
        |_, a, _| a.abstain_threshold_q24 += 1,
        "HEAD_FROZEN_AUXILIARY",
    );
}

#[test]
fn input_admission_and_outputs_fail_without_clipping_or_error_to_zero() {
    changed(|_, _, c| c.rows.clear(), "HEAD_ROWS");
    changed(
        |_, _, c| {
            c.rows = (0..65)
                .map(|i| Row {
                    request_id: format!("row-{i}"),
                    input_q24: vec![0; 14],
                })
                .collect();
        },
        "HEAD_ROWS",
    );
    changed(
        |_, _, c| c.rows[1].request_id = c.rows[0].request_id.clone(),
        "HEAD_INPUT",
    );
    changed(|_, _, c| c.rows[0].input_q24[0] = -1, "HEAD_INPUT");
    changed(|_, _, c| c.rows[0].input_q24[0] = i64::MAX, "HEAD_INPUT");
    changed(
        |_, _, c| {
            c.rows[0].input_q24.pop();
        },
        "HEAD_INPUT",
    );
    changed(
        |_, _, c| c.candidate_ids[1] = c.candidate_ids[0].clone(),
        "HEAD_IDENTITY_COORDINATES",
    );
    changed(
        |p, a, _| {
            p.weights_q24[0] = BOUND;
            a.weights_q24[0] = BOUND;
        },
        "HEAD_OUTPUT_RANGE",
    );
    changed(
        |p, a, _| {
            p.bias_q24[3] = -1;
            a.bias_q24[3] = -1;
        },
        "HEAD_OUTPUT_RANGE",
    );
}

#[test]
fn dense_artifact_does_not_enter_existing_integer_families() {
    assert!(serde_json::from_slice::<trnm_pon_node::cell_native_v1::Model>(CANDIDATE).is_err());
    assert!(
        trnm_mvcc_fee::integer_factor_candidate_v2::IntegerModelV2::decode(CANDIDATE, [1; 32])
            .is_err()
    );
}

#[test]
fn successful_replay_accepts_zero_gain_without_creating_useful_work_evidence() {
    let p: Head = serde_json::from_slice(PARENT).unwrap();
    let mut a: Head = serde_json::from_slice(CANDIDATE).unwrap();
    a.weights_q24.clone_from(&p.weights_q24);
    a.bias_q24.clone_from(&p.bias_q24);
    a.head_digest = head_digest(&a);
    let mut c = contract();
    let (p_raw, a_raw) = repin(&mut c, &p, &a);
    let report = run(&c, &p_raw, &a_raw).unwrap();
    assert!(report.rows.iter().all(|r| r.parent == r.candidate));
}

#[test]
fn metadata_admission_does_not_claim_numerical_output_success() {
    let p: Head = serde_json::from_slice(PARENT).unwrap();
    let mut a: Head = serde_json::from_slice(CANDIDATE).unwrap();
    let mut c = contract();
    // These parameters and features are individually in the original domain,
    // but their actual dot product exceeds the permitted numerical output.
    a.weights_q24[0] = BOUND;
    a.head_digest = head_digest(&a);
    c.rows[0].input_q24[0] = BOUND;
    let (p_raw, a_raw) = repin(&mut c, &p, &a);
    let raw = serde_json::to_vec(&c).unwrap();
    let admitted = admit_pair(&raw, sha(&raw), &p_raw, &a_raw).unwrap();
    let metadata = admitted.metadata();
    assert_eq!(metadata.rows[0].input_q24[0], BOUND);
    assert_eq!(metadata.parent_generation, 1);
    assert_eq!(metadata.candidate_generation, 2);
    let observation = serde_json::to_value(metadata).unwrap();
    assert_eq!(observation["profile"], "trnm-hepta-head-pair-metadata-v1");
    for key in ["logits_q24", "prediction", "useful", "authorized", "reward"] {
        assert!(observation.get(key).is_none());
    }
    rejected(admitted.evaluate(), "HEAD_OUTPUT_RANGE");
    rejected(
        replay_pair(&raw, sha(&raw), &p_raw, &a_raw),
        "HEAD_OUTPUT_RANGE",
    );
}
