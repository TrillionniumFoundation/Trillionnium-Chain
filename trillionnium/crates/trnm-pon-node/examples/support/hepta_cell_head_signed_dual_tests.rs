use super::*;
use serde_json::Value;

const PARENT: &[u8] =
    include_bytes!("../../tests/fixtures/hepta_signed_dual_head_v1/parent-artifact.json");
const CANDIDATE: &[u8] =
    include_bytes!("../../tests/fixtures/hepta_signed_dual_head_v1/candidate-artifact.json");
const CONTRACT: &[u8] =
    include_bytes!("../../tests/fixtures/hepta_signed_dual_head_v1/replay-contract.json");
const DOMAIN: &[u8] =
    include_bytes!("../../tests/fixtures/hepta_signed_dual_head_v1/all-exposed-domain.json");

fn run(contract: &Contract, parent: &[u8], candidate: &[u8]) -> Result<ReplayReport> {
    let raw = serde_json::to_vec(contract).unwrap();
    replay_pair(&raw, sha(&raw), parent, candidate)
}

fn rejected(result: Result<ReplayReport>, reason: &str) {
    let error = result.unwrap_err().to_string();
    assert!(
        error.contains(reason),
        "{error:?} did not contain {reason:?}"
    );
}

#[test]
fn signed_dual_original_successor_preserves_all_fifteen_native_logit_rows() {
    assert_eq!(
        hex::encode(sha(PARENT)),
        "2f9994d995a81079a885af40dc1e315b50b62d537ea0e5c0be1c5ee9254c8742"
    );
    assert_eq!(
        hex::encode(sha(CANDIDATE)),
        "df4073304bc15d456997e6305aa9eb300cc5a9ab4dee357259323b04a70d4765"
    );
    let pair = admit_pair(CONTRACT, sha(CONTRACT), PARENT, CANDIDATE).unwrap();
    assert_eq!(
        pair.metadata().profile,
        "trnm-hepta-signed-dual-head-pair-metadata-v1"
    );
    let report = pair.evaluate().unwrap();
    assert_eq!(
        report.profile,
        "trnm-hepta-cell-head-signed-dual-pair-replay-v1/result"
    );
    let expected: Value = serde_json::from_slice(DOMAIN).unwrap();
    assert_eq!(expected["independent_future_holdout"], false);
    let rows = expected["rows"].as_array().unwrap();
    assert_eq!(report.rows.len(), 15);
    assert_eq!(rows.len(), 15);
    for (actual, expected) in report.rows.iter().zip(rows) {
        assert_eq!(actual.request_id, expected["request_id"]);
        assert_eq!(
            serde_json::to_value(&actual.parent.logits_q24).unwrap(),
            expected["parent_logits_q24"]
        );
        assert_eq!(
            serde_json::to_value(&actual.candidate.logits_q24).unwrap(),
            expected["candidate_logits_q24"]
        );
        assert_eq!(actual.parent.value_q24, 0);
        assert_eq!(actual.candidate.value_q24, 0);
        assert_eq!(actual.parent.uncertainty_q24, 8_388_608);
        assert_eq!(actual.candidate.uncertainty_q24, 8_388_608);
        assert!(!actual.parent.abstain && !actual.candidate.abstain);
        assert_eq!(expected["exposed"], true);
    }
    // All 15 inputs were used upstream. Exact parity is not a future panel.
    assert_eq!(
        rows.iter().filter(|r| r["parent_correct"] == true).count(),
        10
    );
    let observation = serde_json::to_value(report).unwrap();
    for key in [
        "authorized",
        "source_permission",
        "useful",
        "settlement",
        "reward",
    ] {
        assert!(observation.get(key).is_none());
    }
}

#[test]
fn signed_dual_exact_eleven_field_binding_cannot_alias_old_sparse_action_tuple() {
    let mut contract: Contract = serde_json::from_slice(CONTRACT).unwrap();
    let parent = model(PARENT).unwrap();
    let candidate = model(CANDIDATE).unwrap();
    assert_eq!(
        hex::encode(signed_dual::identity_encoder(
            contract.source_profile_digest,
            10
        )),
        "0b83009175f959aea768ed9debe2246a6d6b644275b745ec6889d39e02ce40fb"
    );
    assert_eq!(
        hex::encode(binding(&parent, sha(PARENT), &contract).unwrap()),
        "e85a489907ec72b9aba404ba0f978687c7f7073b354c267af89111eb792cf6c5"
    );
    assert_eq!(
        hex::encode(binding(&candidate, sha(CANDIDATE), &contract).unwrap()),
        "fa02f800ae566bb6e46dce0eadf8d02030dd7b36a80272f2552696cc737697c3"
    );
    contract.profile = PAIR_PROFILE.into();
    contract.parent_binding_digest = binding(&parent, sha(PARENT), &contract).unwrap();
    contract.candidate_binding_digest = binding(&candidate, sha(CANDIDATE), &contract).unwrap();
    rejected(
        run(&contract, PARENT, CANDIDATE),
        "HEAD_IDENTITY_COORDINATES",
    );
    contract.profile = SIGNED_DUAL_PAIR_PROFILE.into();
    rejected(run(&contract, PARENT, CANDIDATE), "HEAD_ORDERED_BINDING");
}

#[test]
fn unsigned_original_artifacts_cannot_be_relabelled_as_signed_dual() {
    const OLD_PARENT: &[u8] =
        include_bytes!("../../tests/fixtures/hepta_dense_head_v1/parent-artifact.json");
    const OLD_CANDIDATE: &[u8] =
        include_bytes!("../../tests/fixtures/hepta_dense_head_v1/candidate-artifact.json");
    const OLD_CONTRACT: &[u8] =
        include_bytes!("../../tests/fixtures/hepta_dense_head_v1/replay-contract.json");
    let mut contract: Contract = serde_json::from_slice(OLD_CONTRACT).unwrap();
    contract.profile = SIGNED_DUAL_PAIR_PROFILE.into();
    contract.parent_binding_digest =
        binding(&model(OLD_PARENT).unwrap(), sha(OLD_PARENT), &contract).unwrap();
    contract.candidate_binding_digest = binding(
        &model(OLD_CANDIDATE).unwrap(),
        sha(OLD_CANDIDATE),
        &contract,
    )
    .unwrap();
    rejected(
        run(&contract, OLD_PARENT, OLD_CANDIDATE),
        "HEAD_IDENTITY_COORDINATES",
    );
}

#[test]
fn signed_dual_negative_feature_is_explicit_bounded_arithmetic_only() {
    let mut contract: Contract = serde_json::from_slice(CONTRACT).unwrap();
    contract.rows = vec![Row {
        request_id: "signed-domain-control".into(),
        input_q24: vec![-16_777_216, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    }];
    let report = run(&contract, PARENT, CANDIDATE).unwrap();
    assert_eq!(
        report.rows[0].parent.logits_q24,
        vec![3_061_059, 1_275_335, 414_017, -7_463_339, 1_478_632, 6_710_761]
    );
    assert_eq!(
        report.rows[0].candidate.logits_q24,
        vec![
            3_061_059,
            1_275_335,
            414_017,
            -24_426_901,
            1_478_632,
            6_710_761
        ]
    );
    // This constructed negative coordinate is a codec control, not a new task.
    for outside in [-BOUND - 1, BOUND + 1] {
        contract.rows[0].input_q24[0] = outside;
        rejected(run(&contract, PARENT, CANDIDATE), "HEAD_INPUT");
    }
}

#[test]
fn signed_dual_profile_action_order_and_source_are_exact() {
    let mut contract: Contract = serde_json::from_slice(CONTRACT).unwrap();
    contract.profile.push_str("-unknown");
    rejected(run(&contract, PARENT, CANDIDATE), "HEAD_PAIR_PROFILE");
    let mut contract: Contract = serde_json::from_slice(CONTRACT).unwrap();
    contract.candidate_ids.reverse();
    rejected(run(&contract, PARENT, CANDIDATE), "HEAD_ORDERED_BINDING");
    let mut contract: Contract = serde_json::from_slice(CONTRACT).unwrap();
    contract.source_profile_digest[0] ^= 1;
    rejected(
        run(&contract, PARENT, CANDIDATE),
        "HEAD_IDENTITY_COORDINATES",
    );
}
