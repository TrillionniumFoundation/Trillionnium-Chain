//! Replay retained Hepta learning receipts on a fresh, locally signed development ledger.
use super::*;
use serde::Deserialize;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::io::Read;
use std::path::PathBuf;
use std::process::Command;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Source {
    commit: String,
    tree: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct SourcePair {
    chain: Source,
    hepta: Source,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ReplayInputs {
    schema: String,
    materials: PathBuf,
    bindings: PathBuf,
    initial_sha256: String,
    bindings_sha256: String,
    operation_id: String,
    invocation_id: String,
    source_pair: SourcePair,
}

fn digest(value: &Value) -> Hash {
    hex::decode(value.as_str().unwrap())
        .unwrap()
        .try_into()
        .unwrap()
}

fn reader() -> Command {
    let mut command = Command::new("python3");
    command
        .current_dir(Path::new(env!("CARGO_MANIFEST_DIR")).join("../../.."))
        .arg("scripts/cell_learning_business_join.py");
    command
}

fn checked_json(command: &mut Command) -> Value {
    let output = command.output().unwrap();
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    serde_json::from_slice(&output.stdout).unwrap()
}

fn wire_digest(value: &Value) -> String {
    hex::encode(
        value
            .as_array()
            .unwrap()
            .iter()
            .map(|byte| u8::try_from(byte.as_u64().unwrap()).unwrap())
            .collect::<Vec<_>>(),
    )
}

// Project the actual reopened native export into the reader's existing
// expectation schema. Original learning bytes still independently determine
// the application terms; this projection grants no payment or use authority.
fn paid_business_review(
    materials: &Path,
    bindings_path: &Path,
    output_directory: &Path,
    paid: &Value,
    decision: &str,
) -> std::process::Output {
    let contract = &paid["original_full_contract"];
    let mut terms = contract["terms"].clone();
    for field in [
        "request",
        "provider",
        "model",
        "input",
        "output_spec",
        "qualified_work",
        "evaluation_protocol",
        "fee_schedule",
        "dispute_policy",
        "arbitrator",
    ] {
        terms[field] = json!(wire_digest(&terms[field]));
    }
    let expected = json!({
        "schema": "trnm-cell-learning-business-economics-expectations-v1",
        "ledger_profile": "funded-service-contract-dev-v1",
        "monetary_unit": "native-development-ledger-unit",
        "decision": decision,
        "context": {
            "network": wire_digest(&paid["observed_anchor"]["network"]),
            "parameters": wire_digest(&paid["observed_anchor"]["parameters"]),
            "genesis": wire_digest(&paid["observed_anchor"]["genesis"]),
        },
        "service": {
            "claim": paid["claim"], "task": paid["task"], "binding": paid["binding"],
            "operation": paid["operation"],
            "target_scope_commitment": paid["target_scope_commitment"],
            "target_receipt_commitment": paid["target_receipt_commitment"],
            "output": paid["output"], "payer": wire_digest(&contract["payer"]),
            "reservation_nonce": contract["reservation_nonce"],
            "contract_digest": wire_digest(&contract["contract_digest"]), "terms": terms,
            "original_delivery_operation": paid["original_delivery_operation"],
            "payment_operation": paid["current_payment"]["operation"],
            "cost_unit": paid["declared_costs"]["unit"],
            "cost_measurement_receipt": paid["declared_costs"]["measurement_receipt"],
        },
        "observation": {
            "declared_reconciliation_epoch": paid["declared_reconciliation_epoch"],
            "retained_reconciliation_sequence": paid["retained_reconciliation_sequence"],
            "retained_reconciliation_root": paid["retained_reconciliation_root"],
            "m12_checkpoint": paid["m12_checkpoint"],
            "observed_anchor": paid["observed_anchor"],
        },
    });
    let paid_raw = serde_json::to_vec(paid).unwrap();
    let paid_path = output_directory.join("business-paid.json");
    std::fs::write(&paid_path, &paid_raw).unwrap();
    let mut bindings: Value =
        serde_json::from_slice(&std::fs::read(bindings_path).unwrap()).unwrap();
    bindings["economics"] = json!([{
        "material": {
            "sha256": hex::encode(Sha256::digest(&paid_raw)),
            "operation_id": bindings["operation_id"],
            "source_pair": bindings["source_pair"],
        },
        "expected": expected,
    }]);
    let bindings_raw = serde_json::to_vec(&bindings).unwrap();
    let bound_path = output_directory.join("business-bindings.json");
    std::fs::write(&bound_path, &bindings_raw).unwrap();
    let mut command = reader();
    command
        .arg("--bindings")
        .arg(bound_path)
        .args([
            "--bindings-sha256",
            &hex::encode(Sha256::digest(&bindings_raw)),
        ])
        .arg("--native-task")
        .arg(paid_path);
    for (option, file) in [
        ("--selection", "selection.bin"),
        ("--completed", "completed.bin"),
        ("--readback", "readback.json"),
        ("--freeze", "freeze.json"),
        ("--expected", "expected.json"),
    ] {
        command.arg(option).arg(materials.join(file));
    }
    command.output().unwrap()
}

fn replay(label: &str, input_path: &Path) -> String {
    replay_with_contract_terms(label, input_path, None)
}

fn replay_with_contract_terms(label: &str, input_path: &Path, wrong_field: Option<&str>) -> String {
    let input_path = input_path.canonicalize().unwrap();
    let directory = input_path.parent().unwrap();
    let mut raw = Vec::new();
    std::fs::File::open(&input_path)
        .unwrap()
        .take(16_385)
        .read_to_end(&mut raw)
        .unwrap();
    assert!(
        raw.len() <= 16_384,
        "development replay input exceeds 16 KiB"
    );
    let archive: ReplayInputs = serde_json::from_slice(&raw).unwrap();
    assert_eq!(archive.schema, "trnm-isolated-learning-dev-replay-input-v1");
    let materials = directory.join(archive.materials);
    let bindings = directory.join(archive.bindings);
    let admission = checked_json(
        reader()
            .args(["prepare-request", "--contract-fields", "--initial"])
            .arg(materials.join("initial.bin"))
            .args([
                "--initial-sha256",
                &archive.initial_sha256,
                "--operation-id",
                &archive.operation_id,
                "--invocation-id",
                &archive.invocation_id,
                "--chain-commit",
                &archive.source_pair.chain.commit,
                "--chain-tree",
                &archive.source_pair.chain.tree,
                "--hepta-commit",
                &archive.source_pair.hepta.commit,
                "--hepta-tree",
                &archive.source_pair.hepta.tree,
            ]),
    );

    let directory = tempfile::tempdir().unwrap();
    let node_path = directory.path().join("node");
    let journal_path = directory.path().join("operation.sqlite");
    let mut node = open(&node_path, Backend::Authenticated).unwrap();
    let cfg = node.settings().clone();
    let mut terms = FundedServiceContractV1 {
        request: digest(&admission["request"]),
        model: digest(&admission["model"]),
        input: digest(&admission["input"]),
        evaluation_protocol: digest(&admission["evaluation_protocol"]),
        ..contract(1).0
    };
    // Genuine signed development contracts may declare unrelated application
    // terms while keeping the same request and delivered output digest.
    if let Some(field) = wrong_field {
        let unrelated = [89; 32];
        let term = match field {
            "model" => &mut terms.model,
            "input" => &mut terms.input,
            "evaluation_protocol" => &mut terms.evaluation_protocol,
            _ => panic!("unsupported learning contract control"),
        };
        assert_ne!(*term, unrelated);
        *term = unrelated;
    }
    let task = terms.task_id(cfg.network(), cfg.parameters(), public(0), 1);
    let bind = binding(
        task,
        terms.digest(cfg.network(), cfg.parameters(), public(0)),
        CLAIM,
        OPERATION,
    );
    let reserve = signed(
        &cfg,
        0,
        1,
        2,
        FundedServiceReservationV1 {
            task,
            contract: terms.clone(),
        }
        .encode()
        .unwrap(),
    );
    let original_reservation = reserve.clone();
    let reserved = mine(&mut node, cfg.genesis(), vec![reserve]);
    let mut store = NativeTaskOperationStoreV2::open(&journal_path, configuration(&cfg)).unwrap();
    store.reserve(&mut node, bind.clone()).unwrap();
    assert_eq!(store.snapshot(CLAIM).unwrap().reserved.output, None);
    assert_eq!(
        store.begin(&mut node, CLAIM).unwrap(),
        NativeBudgetReplayV1::New
    );

    // Only after reserve and begin do we read the terminal learning materials.
    let mut read = reader();
    read.arg("--bindings")
        .arg(&bindings)
        .arg("--bindings-sha256")
        .arg(&archive.bindings_sha256);
    for (option, file) in [
        ("--selection", "selection.bin"),
        ("--completed", "completed.bin"),
        ("--readback", "readback.json"),
        ("--freeze", "freeze.json"),
        ("--expected", "expected.json"),
    ] {
        read.arg(option).arg(materials.join(file));
    }
    let reviewed = checked_json(&mut read);
    let decision = reviewed["decision"].as_str().unwrap();
    assert!(matches!(decision, "Selection" | "NoUpdate"));
    assert_eq!(reviewed["funded_request_digest"], admission["request"]);
    assert_eq!(reviewed["funded_mapping_observed"], false);
    assert_eq!(reviewed["independent_consumer_verified"], false);
    let output = digest(&reviewed["funded_result_digest"]);
    let completed_head = digest(&reviewed["completion_review"]["completed_learning_head"]);
    // Deliberately controlled resource declaration, separate from historical training.
    store
        .record_costs(
            CLAIM,
            NativeResourceOutcomeV1::NoGain,
            resources(3),
            NativeTaskCostBreakdownV2 {
                training_units: 1,
                evaluation_units: 1,
                storage_units: 1,
                serving_units: 1,
                unit: [71; 32],
                measurement_receipt: [72; 32],
            },
        )
        .unwrap();
    store
        .complete(CLAIM, OPERATION, output, completed_head)
        .unwrap();
    let settlement = settle_dev_output(&mut node, &mut store, &bind, reserved, output, [74; 32]);
    drop(store);
    drop(node);

    let node = open(&node_path, Backend::Authenticated).unwrap();
    let store = NativeTaskOperationStoreV2::open(&journal_path, configuration(&cfg)).unwrap();
    let paid = node
        .observe_current_native_task_operation_v3(&store, &bind, &terms, 23)
        .unwrap();
    assert_eq!(paid["native_status"], "settled");
    assert_eq!(paid["original_full_contract"]["terms"], json!(terms));
    assert_eq!(paid["output"], reviewed["funded_result_digest"]);
    assert_eq!(
        paid["target_receipt_commitment"],
        hex::encode(completed_head)
    );
    assert_eq!(
        paid["current_payment"]["operation"],
        hex::encode(settlement.payment_operation)
    );
    assert_eq!(paid["current_payment"]["gross_escrow_debit"], AMOUNT);
    assert_eq!(paid["current_payment"]["beneficiary_credit"], AMOUNT);
    assert_eq!(paid["remaining_native_escrow"], 0);
    assert_eq!(paid["actual_consumer_use_verified"], false);
    assert_eq!(paid["learning_improvement_bonus"], false);
    assert_eq!(paid["chainwork_awarded"], 0);
    let joined = paid_business_review(&materials, &bindings, directory.path(), &paid, decision);
    if std::env::var_os("TRNM_CAPTURE_NATIVE_TASK_CURRENT_V3").as_deref()
        == Some(std::ffi::OsStr::new("1"))
    {
        eprintln!(
            "\nSIGNED_LEARNING_CONTRACT_BINDING_OBSERVATION {}",
            serde_json::to_string(&json!({
                "schema": "trnm-signed-learning-contract-binding-control-v1",
                "evidence_kind": "CONTROLLED_DEVELOPMENT_NATIVE_EXECUTION",
                "decision": decision, "changed_contract_field": wrong_field,
                "signed_reservation": hex::encode(&original_reservation),
                "signed_delivery": hex::encode(&settlement.original_receipt),
                "signed_arbitration": hex::encode(&settlement.original_payment),
                "native_reopened_report": paid,
                "business_returncode": joined.status.code(),
                "business_stderr": String::from_utf8_lossy(&joined.stderr),
                "actual_consumer_use_verified": false,
                "learning_reward_authorized": false, "consensus_credit_authorized": false,
                "production_activation": false,
            }))
            .unwrap()
        );
    }
    if wrong_field.is_some() {
        assert!(
            !joined.status.success(),
            "a different signed contract must not borrow the learning request/result relation"
        );
        assert!(
            String::from_utf8_lossy(&joined.stderr).contains("BUSINESS_FUNDED_CONTRACT_TERMS"),
            "{}",
            String::from_utf8_lossy(&joined.stderr)
        );
    } else {
        assert!(
            joined.status.success(),
            "{}",
            String::from_utf8_lossy(&joined.stderr)
        );
        let joined: Value = serde_json::from_slice(&joined.stdout).unwrap();
        assert_eq!(joined["funded_mapping_observed"], true);
        assert_eq!(joined["funded_mapping_authenticated"], false);
        assert_eq!(joined["settlement_verified"], false);
        assert_eq!(joined["hepta_final_use_accepted"], false);
        assert_eq!(joined["authority"], "DENY_ALL");
    }
    let changed = FundedServiceContractV1 {
        model: output,
        ..terms
    };
    assert!(node
        .observe_current_native_task_operation_v3(&store, &bind, &changed, 23)
        .is_err());
    capture_current_fixture(
        Backend::Authenticated,
        label,
        "reopened-archived-learning-dev-payment",
        &paid,
    );
    decision.to_owned()
}

fn retained_input(phase: &str) -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../../evidence/cell-learning-native-dev-payment-20261123")
        .join(format!("{phase}-input.json"))
}

#[test]
fn archived_selection_binds_native_development_payment_after_reopen() {
    assert_eq!(replay("adopt-v1", &retained_input("adopt-v1")), "Selection");
}

#[test]
fn archived_no_update_binds_native_development_service_fee_after_reopen() {
    assert_eq!(
        replay("no-update-v9", &retained_input("no-update-v9")),
        "NoUpdate"
    );
}

#[test]
fn signed_wrong_learning_model_cannot_borrow_request_result_binding() {
    for phase in ["adopt-v1", "no-update-v9"] {
        replay_with_contract_terms(phase, &retained_input(phase), Some("model"));
    }
}

#[test]
fn signed_wrong_learning_input_cannot_borrow_request_result_binding() {
    for phase in ["adopt-v1", "no-update-v9"] {
        replay_with_contract_terms(phase, &retained_input(phase), Some("input"));
    }
}

#[test]
fn signed_wrong_learning_evaluation_cannot_borrow_request_result_binding() {
    for phase in ["adopt-v1", "no-update-v9"] {
        replay_with_contract_terms(phase, &retained_input(phase), Some("evaluation_protocol"));
    }
}

#[test]
#[ignore = "requires a caller-supplied local development replay input"]
fn supplied_learning_contract_replays_on_isolated_dev_ledger() {
    let path = std::env::var_os("TRNM_DEV_LEARNING_INPUT")
        .expect("set TRNM_DEV_LEARNING_INPUT to the absolute input JSON path");
    let path = Path::new(&path);
    assert!(
        path.is_absolute(),
        "TRNM_DEV_LEARNING_INPUT must be absolute"
    );
    replay("caller-supplied", path);
}
