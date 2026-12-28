// Independent authored numeric replay controls; no historical fixture access.
#[path = "../examples/support/hepta_cell_head_v1.rs"]
mod hepta_cell_head_v1;
use hepta_cell_head_v1::{admit_pair, replay_pair};
use serde_json::Value;
use sha2::{Digest, Sha256};

struct Case {
    contract: Vec<u8>,
    parent: Vec<u8>,
    candidate: Vec<u8>,
    expected: Value,
}
macro_rules! embedded_case {
    ($name:literal) => {{
        Case {
            contract: include_bytes!(concat!(
                "fixtures/hepta-cell-head-fresh-current-v1/",
                $name,
                "-contract.json"
            ))
            .to_vec(),
            parent: include_bytes!(concat!(
                "fixtures/hepta-cell-head-fresh-current-v1/",
                $name,
                "-parent.json"
            ))
            .to_vec(),
            candidate: include_bytes!(concat!(
                "fixtures/hepta-cell-head-fresh-current-v1/",
                $name,
                "-candidate.json"
            ))
            .to_vec(),
            expected: serde_json::from_slice(include_bytes!(concat!(
                "fixtures/hepta-cell-head-fresh-current-v1/",
                $name,
                "-expected.json"
            )))
            .unwrap(),
        }
    }};
}
fn case(name: &str) -> Case {
    match name {
        "unsigned" => embedded_case!("unsigned"),
        "signed" => embedded_case!("signed"),
        "unique" => embedded_case!("unique"),
        "unsigned-negative" => embedded_case!("unsigned-negative"),
        "duplicate-row" => embedded_case!("duplicate-row"),
        "binding-drift" => embedded_case!("binding-drift"),
        "generation-gap" => embedded_case!("generation-gap"),
        "auxiliary-drift" => embedded_case!("auxiliary-drift"),
        "output-overflow" => embedded_case!("output-overflow"),
        _ => panic!("unknown authored current Q24 fixture"),
    }
}

fn sha(raw: &[u8]) -> [u8; 32] {
    Sha256::digest(raw).into()
}
fn check_pin(c: &Case) -> [u8; 32] {
    let p = sha(&c.contract);
    assert_eq!(
        hex::encode(p),
        c.expected["contract_sha256"].as_str().unwrap()
    );
    assert_eq!(
        hex::encode(sha(&c.parent)),
        c.expected["parent_sha256"].as_str().unwrap()
    );
    assert_eq!(
        hex::encode(sha(&c.candidate)),
        c.expected["candidate_sha256"].as_str().unwrap()
    );
    p
}
fn error<T>(result: trnm_pon_node::Result<T>, expected: &str) {
    match result {
        Ok(_) => panic!("negative control accepted: {expected}"),
        Err(e) => assert_eq!(e.to_string(), expected),
    }
}
fn positive(name: &str) {
    let c = case(name);
    let pin = check_pin(&c);
    let admitted = admit_pair(&c.contract, pin, &c.parent, &c.candidate).unwrap();
    let meta = admitted.metadata();
    assert_eq!(meta.uses_unique_maximum(), name == "unique");
    let m = serde_json::to_value(meta).unwrap();
    assert_eq!(m["parent_generation"], 11);
    assert_eq!(m["candidate_generation"], 12);
    assert_eq!(
        m["candidate_ids"],
        serde_json::json!(["fresh-q24-action-a", "fresh-q24-action-b"])
    );
    assert!(m
        .get("rows")
        .unwrap()
        .as_array()
        .unwrap()
        .iter()
        .all(|x| x.get("parent").is_none() && x.get("candidate").is_none()));
    let actual = serde_json::to_value(admitted.evaluate().unwrap()).unwrap();
    let direct =
        serde_json::to_value(replay_pair(&c.contract, pin, &c.parent, &c.candidate).unwrap())
            .unwrap();
    assert_eq!(actual, direct);
    assert_eq!(actual["profile"], c.expected["result_profile"]);
    assert_eq!(actual["rows"], c.expected["rows"]);
    assert!(actual["rows"]
        .as_array()
        .unwrap()
        .iter()
        .all(|x| x["parent"]["abstain"] == false && x["candidate"]["abstain"] == false));
    if name == "unique" {
        // This is the raw numerical replay ABI, not an owner/action-projection check.
        let row = &actual["rows"][2];
        assert_eq!(row["parent"]["logits_q24"], serde_json::json!([0, 0]));
        assert_eq!(row["candidate"]["logits_q24"], serde_json::json!([0, 0]));
    }
    println!("PASS {name} integer oracle / canonical metadata / direct replay");
}

fn negative(name: &str) {
    let c = case(name);
    let p = check_pin(&c);
    error(
        admit_pair(&c.contract, p, &c.parent, &c.candidate),
        c.expected["expected_error"].as_str().unwrap(),
    );
}
#[test]
fn unsigned_replay_matches_independent_integer_oracle() {
    positive("unsigned");
}
#[test]
fn signed_replay_matches_independent_toward_zero_oracle() {
    positive("signed");
}
#[test]
fn unique_profile_is_raw_numeric_not_action_projection() {
    positive("unique");
}
#[test]
fn unsigned_admission_refuses_negative_coordinates() {
    negative("unsigned-negative");
}
#[test]
fn duplicate_row_id_refused() {
    negative("duplicate-row");
}
#[test]
fn reordered_action_binding_refused() {
    negative("binding-drift");
}
#[test]
fn generation_gap_refused() {
    negative("generation-gap");
}
#[test]
fn changed_auxiliary_parameters_refused() {
    negative("auxiliary-drift");
}
#[test]
fn metadata_admission_does_not_certify_numeric_range() {
    let c = case("output-overflow");
    let admitted = admit_pair(&c.contract, check_pin(&c), &c.parent, &c.candidate).unwrap();
    error(admitted.evaluate(), "HEAD_OUTPUT_RANGE");
}
#[test]
fn incorrect_retained_contract_pin_refused() {
    let c = case("unsigned");
    error(
        admit_pair(&c.contract, [0; 32], &c.parent, &c.candidate),
        "HEAD_CONTRACT_SHA256",
    );
}
#[test]
fn changed_artifact_bytes_refused() {
    let c = case("unsigned");
    let mut changed = c.parent.clone();
    changed.push(b' ');
    error(
        admit_pair(&c.contract, check_pin(&c), &changed, &c.candidate),
        "HEAD_ARTIFACT_SHA256",
    );
}
#[test]
fn repinned_noncanonical_contract_refused() {
    let c = case("unsigned");
    let mut noncanonical = c.contract.clone();
    noncanonical.push(b' ');
    error(
        admit_pair(&noncanonical, sha(&noncanonical), &c.parent, &c.candidate),
        "HEAD_CANONICAL_BYTES",
    );
}
