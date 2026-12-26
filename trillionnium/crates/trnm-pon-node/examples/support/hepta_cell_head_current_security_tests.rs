//! Original dense/signed numerical security controls, reconstructed only against
//! the independently authored current Q24 inputs. No historical fixture or
//! authority token is used. Positive arithmetic parity is covered separately by
//! the retained current integer-oracle integration tests.
use super::*;
use serde_json::Value;

const PARENT: &[u8] =
    include_bytes!("../../tests/fixtures/hepta-cell-head-fresh-current-v1/unsigned-parent.json");
const CANDIDATE: &[u8] =
    include_bytes!("../../tests/fixtures/hepta-cell-head-fresh-current-v1/unsigned-candidate.json");
const CONTRACT: &[u8] =
    include_bytes!("../../tests/fixtures/hepta-cell-head-fresh-current-v1/unsigned-contract.json");
const SIGNED_PARENT: &[u8] =
    include_bytes!("../../tests/fixtures/hepta-cell-head-fresh-current-v1/signed-parent.json");
const SIGNED_CANDIDATE: &[u8] =
    include_bytes!("../../tests/fixtures/hepta-cell-head-fresh-current-v1/signed-candidate.json");
const SIGNED_CONTRACT: &[u8] =
    include_bytes!("../../tests/fixtures/hepta-cell-head-fresh-current-v1/signed-contract.json");

fn original() -> (Head, Head, Contract) {
    (
        model(PARENT).unwrap(),
        model(CANDIDATE).unwrap(),
        decode(CONTRACT).unwrap(),
    )
}

fn repin(contract: &mut Contract, parent: &Head, candidate: &Head) -> (Vec<u8>, Vec<u8>) {
    let p = serde_json::to_vec(parent).unwrap();
    let c = serde_json::to_vec(candidate).unwrap();
    contract.parent_sha256 = sha(&p);
    contract.candidate_sha256 = sha(&c);
    contract.parent_binding_digest = binding(parent, contract.parent_sha256, contract).unwrap();
    contract.candidate_binding_digest =
        binding(candidate, contract.candidate_sha256, contract).unwrap();
    (p, c)
}

fn run(contract: &Contract, p: &[u8], c: &[u8]) -> Result<ReplayReport> {
    let raw = serde_json::to_vec(contract).unwrap();
    replay_pair(&raw, sha(&raw), p, c)
}

fn rejected(result: Result<ReplayReport>, reason: &str) {
    assert_eq!(result.unwrap_err().to_string(), reason);
}

fn mutation(change: impl FnOnce(&mut Head, &mut Head, &mut Contract), reason: &str) {
    let (mut p, mut c, mut contract) = original();
    change(&mut p, &mut c, &mut contract);
    // Rehash both artifacts, complete pair and descriptive bindings. Rejection
    // must be the semantic gate, not merely a stale outer digest.
    p.head_digest = head_digest(&p);
    c.head_digest = head_digest(&c);
    let (p, c) = repin(&mut contract, &p, &c);
    rejected(run(&contract, &p, &c), reason);
}

#[test]
fn repinned_artifacts_refuse_ambiguous_json_and_authority_fields() {
    let text = std::str::from_utf8(CANDIDATE).unwrap();
    let aliases = [
        format!("{text}\n"),
        text.replacen("\"generation\":12", "\"generation\":12,\"generation\":12", 1),
        text.replacen("\"generation\":12", "\"generation\":12.0", 1),
        text.replacen("\"generation\":12", "\"generation\":true", 1),
        text.replacen("1,0,0", "1,-0,0", 1),
        text.replacen("-8388609,-4194304", "-8388609.0,-4194304", 1),
        text.replacen("cell-head", "\\u0063ell-head", 1),
        text.replacen("{", "{\"final_use_granted\":true,", 1),
        text.replacen("{", "{\"pouw_eligible\":true,", 1),
        text.replacen(
            "\"profile\":\"cell-head-affine-q24-v1\",\"cell_id\":\"fresh-q24-december-development\"",
            "\"cell_id\":\"fresh-q24-december-development\",\"profile\":\"cell-head-affine-q24-v1\"",
            1,
        ),
    ];
    for bytes in aliases {
        assert_ne!(bytes.as_bytes(), CANDIDATE, "mutation did not change input");
        let mut contract: Contract = decode(CONTRACT).unwrap();
        contract.candidate_sha256 = sha(bytes.as_bytes());
        let error = run(&contract, PARENT, bytes.as_bytes())
            .unwrap_err()
            .to_string();
        assert_ne!(error, "HEAD_ARTIFACT_SHA256");
        assert_ne!(error, "HEAD_CONTRACT_SHA256");
        assert_ne!(error, "HEAD_ORDERED_BINDING");
    }
    let raw = std::str::from_utf8(CONTRACT).unwrap().replacen(
        "\"profile\":",
        "\"operation_consumed\":true,\"profile\":",
        1,
    );
    assert_ne!(raw.as_bytes(), CONTRACT);
    assert!(replay_pair(raw.as_bytes(), sha(raw.as_bytes()), PARENT, CANDIDATE).is_err());
}

#[test]
fn rehashed_head_identity_shape_parameter_and_byte_bounds_are_rejected() {
    mutation(|_, c, _| c.profile = "ILM2".into(), "HEAD_PROFILE");
    mutation(|_, c, _| c.cell_id = "x".repeat(129), "HEAD_IDENTITY");
    mutation(|_, c, _| c.generation = 0, "HEAD_IDENTITY");
    mutation(|_, c, _| c.encoder_digest = [0; 32], "HEAD_EMPTY_DIGEST");
    mutation(|_, c, _| c.input_width = usize::MAX, "HEAD_SHAPE");
    mutation(|_, c, _| c.action_width = 17, "HEAD_SHAPE");
    mutation(
        |_, c, _| {
            c.weights_q24.pop();
        },
        "HEAD_SHAPE",
    );
    mutation(
        |_, c, _| {
            c.bias_q24.pop();
        },
        "HEAD_SHAPE",
    );
    mutation(
        |_, c, _| c.weights_q24[0] = i64::MIN,
        "HEAD_PARAMETER_RANGE",
    );
    mutation(
        |_, c, _| c.abstain_threshold_q24 = -1,
        "HEAD_PARAMETER_RANGE",
    );

    let (p, mut c, mut contract) = original();
    c.weights_q24[0] += 1;
    // Deliberately preserve the old internal parameter commitment while
    // recomputing outer SHA and binding.
    let (p, c) = repin(&mut contract, &p, &c);
    rejected(run(&contract, &p, &c), "HEAD_PARAMETER_DIGEST");
    let huge = vec![b' '; MAX_BYTES + 1];
    contract.candidate_sha256 = sha(&huge);
    rejected(run(&contract, &p, &huge), "HEAD_ARTIFACT_SHA256");
}

#[test]
fn fully_rehashed_parent_generation_coordinates_and_frozen_auxiliaries_refuse() {
    mutation(
        |p, c, _| c.generation = p.generation,
        "HEAD_PARENT_RELATION",
    );
    mutation(
        |p, c, _| {
            p.generation = u64::MAX;
            c.generation = 1;
        },
        "HEAD_PARENT_RELATION",
    );
    mutation(
        |_, c, _| c.cell_id = "different-cell".into(),
        "HEAD_PARENT_RELATION",
    );
    mutation(|_, c, _| c.encoder_digest[0] ^= 1, "HEAD_PARENT_RELATION");
    mutation(
        |p, c, _| {
            p.encoder_digest = [9; 32];
            c.encoder_digest = [9; 32];
        },
        "HEAD_IDENTITY_COORDINATES",
    );
    mutation(
        |_, c, _| c.weights_q24[c.action_width * c.input_width] += 1,
        "HEAD_FROZEN_AUXILIARY",
    );
    mutation(
        |_, c, _| c.bias_q24[c.action_width + 1] += 1,
        "HEAD_FROZEN_AUXILIARY",
    );
    mutation(
        |_, c, _| c.abstain_threshold_q24 += 1,
        "HEAD_FROZEN_AUXILIARY",
    );
}

#[test]
fn input_row_scope_range_and_duplicate_identity_refuse_after_rehash() {
    mutation(|_, _, c| c.rows.clear(), "HEAD_ROWS");
    mutation(
        |p, _, c| {
            c.rows = (0..=MAX_ROWS)
                .map(|i| Row {
                    request_id: format!("row-{i}"),
                    input_q24: vec![0; p.input_width],
                })
                .collect();
        },
        "HEAD_ROWS",
    );
    mutation(
        |_, _, c| c.rows[1].request_id = c.rows[0].request_id.clone(),
        "HEAD_INPUT",
    );
    mutation(
        |_, _, c| c.rows[0].request_id = "bad input".into(),
        "HEAD_INPUT",
    );
    mutation(|_, _, c| c.rows[0].input_q24[0] = -1, "HEAD_INPUT");
    mutation(|_, _, c| c.rows[0].input_q24[0] = i64::MAX, "HEAD_INPUT");
    mutation(
        |_, _, c| {
            c.rows[0].input_q24.pop();
        },
        "HEAD_INPUT",
    );
    mutation(
        |_, _, c| c.candidate_ids[1] = c.candidate_ids[0].clone(),
        "HEAD_IDENTITY_COORDINATES",
    );
}

#[test]
fn raw_output_overflow_and_negative_uncertainty_fail_without_clipping() {
    mutation(
        |p, c, pair| {
            p.weights_q24[0] = BOUND;
            c.weights_q24[0] = BOUND;
            pair.rows[0].input_q24[0] = BOUND;
        },
        "HEAD_OUTPUT_RANGE",
    );
    mutation(
        |p, c, _| {
            p.bias_q24[p.action_width + 1] = -1;
            c.bias_q24[c.action_width + 1] = -1;
        },
        "HEAD_OUTPUT_RANGE",
    );
}

#[test]
fn explicit_signed_identity_and_eleven_field_binding_cannot_alias_unsigned_tuple() {
    let p = model(SIGNED_PARENT).unwrap();
    let c = model(SIGNED_CANDIDATE).unwrap();
    let mut contract: Contract = decode(SIGNED_CONTRACT).unwrap();
    assert_eq!(
        signed_dual::identity_encoder(contract.source_profile_digest, p.input_width),
        p.encoder_digest
    );
    assert_eq!(
        binding(&p, sha(SIGNED_PARENT), &contract).unwrap(),
        contract.parent_binding_digest
    );
    assert_eq!(
        binding(&c, sha(SIGNED_CANDIDATE), &contract).unwrap(),
        contract.candidate_binding_digest
    );
    contract.profile = PAIR_PROFILE.into();
    let (p_raw, c_raw) = repin(&mut contract, &p, &c);
    rejected(run(&contract, &p_raw, &c_raw), "HEAD_IDENTITY_COORDINATES");
    // Even after restoring the profile, the repinned old twelve-field tuple
    // cannot stand in for the signed eleven-field binding.
    contract.profile = SIGNED_DUAL_PAIR_PROFILE.into();
    rejected(run(&contract, &p_raw, &c_raw), "HEAD_ORDERED_BINDING");

    // This authored width is valid in both ABIs. Rehash all descriptive bytes,
    // and prove the encoder coordinate itself still separates the two.
    let (mut p, mut c, mut pair) = original();
    assert!((5..=256).contains(&p.input_width));
    pair.profile = SIGNED_DUAL_PAIR_PROFILE.into();
    let (p_raw, c_raw) = repin(&mut pair, &p, &c);
    rejected(run(&pair, &p_raw, &c_raw), "HEAD_IDENTITY_COORDINATES");
    p.encoder_digest = signed_dual::identity_encoder(pair.source_profile_digest, p.input_width);
    c.encoder_digest = p.encoder_digest;
    p.head_digest = head_digest(&p);
    c.head_digest = head_digest(&c);
    let (p_raw, c_raw) = repin(&mut pair, &p, &c);
    run(&pair, &p_raw, &c_raw).unwrap();
    pair.profile = PAIR_PROFILE.into();
    let (p_raw, c_raw) = repin(&mut pair, &p, &c);
    rejected(run(&pair, &p_raw, &c_raw), "HEAD_IDENTITY_COORDINATES");
}

#[test]
fn signed_coordinates_accept_exact_bounds_and_reject_beyond_either_boundary() {
    let mut contract: Contract = decode(SIGNED_CONTRACT).unwrap();
    for boundary in [-BOUND, BOUND] {
        contract.rows = vec![Row {
            request_id: "signed-domain-control".into(),
            input_q24: vec![boundary, 0],
        }];
        let report = run(&contract, SIGNED_PARENT, SIGNED_CANDIDATE).unwrap();
        assert_eq!(report.rows.len(), 1);
        assert_eq!(report.rows[0].request_id, "signed-domain-control");
    }
    for outside in [-BOUND - 1, BOUND + 1] {
        contract.rows[0].input_q24[0] = outside;
        rejected(
            run(&contract, SIGNED_PARENT, SIGNED_CANDIDATE),
            "HEAD_INPUT",
        );
    }
    contract = decode(SIGNED_CONTRACT).unwrap();
    contract.profile.push_str("-unknown");
    rejected(
        run(&contract, SIGNED_PARENT, SIGNED_CANDIDATE),
        "HEAD_PAIR_PROFILE",
    );
    contract = decode(SIGNED_CONTRACT).unwrap();
    contract.candidate_ids.reverse();
    rejected(
        run(&contract, SIGNED_PARENT, SIGNED_CANDIDATE),
        "HEAD_ORDERED_BINDING",
    );
    contract = decode(SIGNED_CONTRACT).unwrap();
    contract.source_profile_digest[0] ^= 1;
    rejected(
        run(&contract, SIGNED_PARENT, SIGNED_CANDIDATE),
        "HEAD_IDENTITY_COORDINATES",
    );
}

#[test]
fn equal_numerical_gain_and_dense_format_grant_no_authority_or_integer_model() {
    assert!(serde_json::from_slice::<trnm_pon_node::cell_native_v1::Model>(CANDIDATE).is_err());
    assert!(
        trnm_mvcc_fee::integer_factor_candidate_v2::IntegerModelV2::decode(CANDIDATE, [1; 32])
            .is_err()
    );
    let (p, mut c, mut contract) = original();
    c.weights_q24.clone_from(&p.weights_q24);
    c.bias_q24.clone_from(&p.bias_q24);
    c.head_digest = head_digest(&c);
    let (p_bytes, c_bytes) = repin(&mut contract, &p, &c);
    let report = run(&contract, &p_bytes, &c_bytes).unwrap();
    assert!(report.rows.iter().all(|row| row.parent == row.candidate));
    let report: Value = serde_json::to_value(report).unwrap();
    for key in [
        "useful",
        "authorized",
        "source_permission",
        "pouw_eligible",
        "settlement",
        "reward",
        "final_use_granted",
    ] {
        assert!(
            report.get(key).is_none(),
            "numerical report gained authority field {key}"
        );
    }
}
