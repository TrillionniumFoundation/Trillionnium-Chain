//! Offline parser and owner-admission probe in a temporary development Node.
//! Only the synthetic fixture should parse. No claim, signature, transaction or work.
use serde_json::{json, Value};
use std::io::Read;
use std::path::PathBuf;
use trnm_data_availability::cell::CellTensorModelManifestV1;
use trnm_data_availability::cell::{
    CellFileRoleV1, CellLoaderContextV1, CellReleaseClosureV1, CellVersionLoaderContextV1,
    CellVersionManifestV1,
};
use trnm_pon_node::{cell_native_v1 as cell, Node, Settings};
use trnm_research_protocol::SignedHeptaAdmissionV1;

fn loader(closure: &CellReleaseClosureV1, role: CellFileRoleV1) -> CellLoaderContextV1 {
    CellLoaderContextV1 {
        closure_id: closure.id(),
        context: closure.release().context().clone(),
        selected_generation: closure.selected_generation(),
        loader_profile: closure.loader_profile(),
        required_roles: vec![role],
        max_payload_bytes: 1_000_000,
        max_chunks: 64,
    }
}

fn main() {
    let mut bytes = Vec::new();
    std::io::stdin()
        .take(1_048_577)
        .read_to_end(&mut bytes)
        .unwrap();
    assert!(bytes.len() <= 1_048_576);
    let input: Value = serde_json::from_slice(&bytes).unwrap();
    let mut version: Vec<u8> = serde_json::from_value(input["tcv"].clone()).unwrap();
    let declared: Vec<u8> = serde_json::from_value(input["commitment"].clone()).unwrap();
    let fixture = CellVersionManifestV1::decode(&version).unwrap();
    assert!(fixture.commitment().as_slice() == declared);
    let model = loader(fixture.model().closure(), CellFileRoleV1::Base);
    let environment = loader(fixture.environment(), CellFileRoleV1::Configuration);
    let mut pins = CellVersionLoaderContextV1 {
        commitment: fixture.commitment(),
        model: &model,
        environment: &environment,
    };
    fixture.verify_for_loader(&pins).unwrap();
    pins.commitment[0] ^= 1;
    assert!(fixture.verify_for_loader(&pins).is_err());
    version[3] = b'2';
    assert!(CellVersionManifestV1::decode(&version).is_err());

    let directory = PathBuf::from(std::env::args_os().nth(1).unwrap());
    assert!(!directory.exists());
    std::fs::create_dir(&directory).unwrap();
    let node = Node::open(&directory, Settings::development(Some(150)).unwrap(), 1).unwrap();
    let admission = |entry: &Value| {
        let raw = cell::canonical(&entry["payload"]).unwrap();
        let pin: [u8; 32] = serde_json::from_value(entry["sha256"].clone()).unwrap();
        node.cell_expected_from_owner(node.settings().genesis(), &raw, pin)
    };
    let known = &input["fixture"];
    let request: cell::OwnerAdmission = serde_json::from_value(known["payload"].clone()).unwrap();
    assert!(cell::model_artifact(&request.model).unwrap() == request.before.model_artifact);
    admission(known).unwrap();
    let reason = |entry: &Value| match admission(entry) {
        Ok(_) => panic!("unexpected owner admission"),
        Err(error) => error.to_string(),
    };
    assert!(reason(&input["wrong_profile"]).contains("CELL_ADMISSION_PROFILE"));
    assert!(reason(&input["wrong_pin"]).contains("CELL_OWNER_ADMISSION_SHA256"));

    let heads = input["heads"].as_array().unwrap();
    assert!(heads.len() == 8);
    let mut range_conflicts = 0;
    for (i, raw) in heads.iter().enumerate() {
        let matrix: Vec<Vec<i64>> = serde_json::from_value(raw.clone()).unwrap();
        assert!(matrix.len() == 15 + i / 4);
        assert!(matrix.iter().all(|r| r.len() == 65));
        if matrix
            .iter()
            .flatten()
            .any(|x| !(-32767..=32767).contains(x))
        {
            range_conflicts += 1;
        }
        // Isolate the matrix constraint in a disposable copy of the test case.
        // This does not submit a candidate or change its contract.
        let mut control = request.model.clone();
        control.base = matrix;
        assert!(cell::model_artifact(&control)
            .unwrap_err()
            .to_string()
            .contains("CELL_MATRIX_SHAPE_OR_RANGE"));
    }
    let packets = input["packets"].as_array().unwrap();
    assert!(packets.len() == 16);
    for packet in packets {
        let raw = cell::canonical(&packet["payload"]).unwrap();
        assert!(serde_json::from_slice::<cell::Model>(&raw).is_err());
        assert!(reason(packet).contains("CELL_INPUT_SCHEMA"));
        assert!(CellVersionManifestV1::decode(&raw).is_err());
        assert!(CellTensorModelManifestV1::decode(&raw).is_err());
        assert!(SignedHeptaAdmissionV1::from_canonical_bytes(&raw).is_err());
    }
    for version in input["versions"].as_array().unwrap() {
        let text = version.as_str().unwrap().as_bytes();
        assert!(text.len() == 64 && CellVersionManifestV1::decode(text).is_err());
    }
    println!(
        "{}",
        json!({
            "native_profile": cell::PROFILE, "width": cell::DIM, "classes": cell::CLASSES,
            "fixture_admitted": true, "version_fixture_parsed": true,
            "wrong_profile_refused": true, "wrong_pin_refused": true,
            "wrong_version_refused": true, "wrong_loader_commitment_refused": true,
            "matrix_refusals": heads.len(), "heads_with_out_of_range_values": range_conflicts,
            "model_refusals": packets.len(), "admission_refusals": packets.len(),
            "version_refusals": packets.len(), "tensor_refusals": packets.len(),
            "handoff_refusals": packets.len(), "ascii_version_refusals": input["versions"].as_array().unwrap().len()
        })
    );
}
