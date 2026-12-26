//! Explicit opt-in fresh, authored-material replay on the isolated local development ledger.
//! No production payment, external authority, or historical capture qualification.
use super::*;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{env, fs, io::Write, path::PathBuf, process::Command};

fn read(path: &Path) -> Value {
    serde_json::from_slice(&fs::read(path).unwrap()).unwrap()
}
fn write(path: &Path, value: Value) {
    let mut f = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
        .unwrap();
    serde_json::to_writer(&mut f, &value).unwrap();
    f.write_all(b"\n").unwrap();
    f.sync_all().unwrap();
}
fn file_digest(path: &Path) -> Hash {
    Sha256::digest(fs::read(path).unwrap()).into()
}
fn digest(value: &Value) -> Hash {
    hex::decode(value.as_str().unwrap())
        .unwrap()
        .try_into()
        .unwrap()
}
fn var(name: &str) -> String {
    env::var(name).unwrap_or_else(|_| panic!("missing {name}"))
}
fn execute_service(mode: &str, job: &Path, materials: &Path, extra: &[String]) {
    let tool =
        Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../scripts/dev_circuit_evaluation.py");
    let s = Command::new(var("TRNM_DEV_HEPTA_PYTHON"))
        .arg("-B")
        .arg(tool)
        .arg(mode)
        .arg(job)
        .arg(materials)
        .args(extra)
        .status()
        .unwrap();
    assert!(s.success(), "paired evaluation {mode} failed");
}

// Keep the existing fixture helper and its constant evidence unchanged.
// This separately scoped helper binds the real fresh evaluation result bytes.
fn settle_fresh_dev_output(
    node: &mut Node,
    store: &mut NativeTaskOperationStoreV2,
    bind: &NativeTaskOperationBindingV2,
    reserved: Hash,
    output: Hash,
    evidence: Hash,
) -> SignedSettlement {
    let cfg = node.settings().clone();
    let task = bind.task;
    let mut receipt_payload = task.to_vec();
    receipt_payload.extend(output);
    let original_receipt = signed(&cfg, 1, 1, 4, receipt_payload);
    let receipted = mine(node, reserved, vec![original_receipt.clone()]);
    store.bind_delivery(node, bind.claim).unwrap();
    let decision = FundedServiceDecisionV1 {
        task,
        contract_digest: bind.contract_digest,
        output,
        evidence,
        verdict: FundedServiceVerdictV1::PayProvider,
    };
    let original_payment = signed(&cfg, 2, 1, 5, decision.encode().unwrap());
    let payment_operation = Envelope::decode(&original_payment).unwrap().id().unwrap();
    mine(node, receipted, vec![original_payment.clone()]);
    store
        .record_native_payment(node, bind.claim, payment_operation)
        .unwrap();
    node.reconcile_native_task_operation_v2(store, bind.claim, 23)
        .unwrap();
    SignedSettlement {
        original_receipt,
        receipted,
        decision,
        original_payment,
        payment_operation,
    }
}

fn evaluation_binding(
    cfg: &Settings,
    terms: &FundedServiceContractV1,
    admission: &Value,
) -> NativeTaskOperationBindingV2 {
    let request = terms.request;
    let task = terms.task_id(cfg.network(), cfg.parameters(), public(0), 1);
    let contract_digest = terms.digest(cfg.network(), cfg.parameters(), public(0));
    let claim = hash(b"dev-circuit-evaluation-claim", &[&task]);
    let operation = hash(b"dev-circuit-evaluation-operation", &[&task, &request]);
    let cpu_cap = admission["cpu_limit_ns"].as_u64().unwrap();
    let examples = admission["evaluated_examples"].as_u64().unwrap();
    NativeTaskOperationBindingV2 {
        claim,
        task,
        contract_digest,
        operation,
        beneficiary: public(1),
        target_scope: terms.evaluation_protocol,
        resource_cap: NativeBudgetResourcesV1::Evaluation {
            evaluation_cpu_ns: cpu_cap,
            evaluated_examples: examples,
        },
    }
}

#[test]
#[ignore = "requires pinned local Hepta materials, Linux user/network namespaces and an offline Python environment"]
fn funded_offline_circuit_evaluation_reopens_paid_native_operation() {
    let requested = PathBuf::from(var("TRNM_DEV_EVAL_JOB"));
    assert!(
        requested.is_absolute(),
        "supply a fresh absolute output path"
    );
    let parent = fs::canonicalize(requested.parent().unwrap()).unwrap();
    let repository =
        fs::canonicalize(Path::new(env!("CARGO_MANIFEST_DIR")).join("../../..")).unwrap();
    assert!(
        !parent.starts_with(&repository),
        "fresh development output must remain outside the repository"
    );
    let job = parent.join(requested.file_name().unwrap());
    fs::create_dir(&job).unwrap();
    let materials = fs::canonicalize(var("TRNM_DEV_HEPTA_MATERIALS")).unwrap();
    execute_service(
        "prepare",
        &job,
        &materials,
        &[
            var("TRNM_DEV_HEPTA_SOURCE"),
            var("TRNM_DEV_FREEZE_SHA256"),
            var("TRNM_DEV_PAIRED_REQUEST_SHA256"),
            var("TRNM_DEV_CIRCUIT_SHA256"),
        ],
    );
    let admission_path = job.join("ADMISSION.json");
    let admission = read(&admission_path);
    let request = file_digest(&admission_path);
    let cfg = settings();
    let terms = FundedServiceContractV1 {
        request,
        model: digest(&admission["pins"]["candidate"]),
        input: digest(&admission["pins"]["request"]),
        output_spec: hash(
            b"dev-circuit-evaluation-output-spec",
            &[admission["output_schema"].as_str().unwrap().as_bytes()],
        ),
        qualified_work: hash(
            b"dev-circuit-evaluation-service",
            &[b"paired offline inference"],
        ),
        evaluation_protocol: digest(&admission["source_listing_sha256"]),
        fee_schedule: hash(b"dev-circuit-evaluation-flat-fee", &[&AMOUNT.to_le_bytes()]),
        dispute_policy: hash(
            b"dev-circuit-evaluation-verdict",
            &[b"development arbitrator"],
        ),
        ..contract(1).0
    };
    let bind = evaluation_binding(&cfg, &terms, &admission);
    let task = bind.task;
    let claim = bind.claim;
    let operation = bind.operation;
    let cpu_cap = admission["cpu_limit_ns"].as_u64().unwrap();
    let examples = admission["evaluated_examples"].as_u64().unwrap();
    let node_path = job.join("node");
    let journal = job.join("operation.sqlite");
    let mut node = open(&node_path, Backend::Authenticated).unwrap();
    let mut store = NativeTaskOperationStoreV2::open(&journal, configuration(&cfg)).unwrap();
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
    let reservation_block = mine(&mut node, cfg.genesis(), vec![reserve.clone()]);
    store.reserve(&mut node, bind.clone()).unwrap();
    let reserved_state = store.snapshot(claim).unwrap().reserved;
    assert_eq!(reserved_state.output, None);
    assert_eq!(reserved_state.remaining, AMOUNT);
    assert_eq!(
        store.begin(&mut node, claim).unwrap(),
        NativeBudgetReplayV1::New
    );
    let checkpoint = store.checkpoint().unwrap();
    write(
        &job.join("RESERVATION.json"),
        json!({
        "schema":"trnm-isolated-circuit-evaluation-reservation-v1",
        "request":hex::encode(request),"task":hex::encode(task),"claim":hex::encode(claim),"operation":hex::encode(operation),
        "terms":terms,"reserved_units":reserved_state.remaining,"reservation_block":hex::encode(reservation_block),
        "signed_reservation":hex::encode(reserve),"m12_after_begin":{"sequence":checkpoint.sequence,"root":hex::encode(checkpoint.root)}}),
    );
    assert!(!job.join("evaluation").exists());
    execute_service("execute", &job, &materials, &[]);
    let delivery_path = job.join("DELIVERY.json");
    let delivered = read(&delivery_path);
    let output = file_digest(&delivery_path);
    let result = file_digest(&job.join("evaluation/RESULT.json"));
    let cost = file_digest(&job.join("COST.json"));
    assert_eq!(digest(&delivered["task"]), task);
    assert_eq!(digest(&delivered["request"]), request);
    assert_eq!(digest(&delivered["model"]), terms.model);
    assert_eq!(digest(&delivered["paired_request"]), terms.input);
    assert_eq!(digest(&delivered["result_sha256"]), result);
    assert_eq!(digest(&delivered["cost_sha256"]), cost);
    let metered = read(&job.join("COST.json"));
    let used = metered["cpu_ns"].as_u64().unwrap();
    assert!((1..=cpu_cap).contains(&used));
    assert_eq!(metered["evaluated_examples"], examples);
    store
        .record_costs(
            claim,
            NativeResourceOutcomeV1::NoGain,
            NativeBudgetResourcesV1::Evaluation {
                evaluation_cpu_ns: used,
                evaluated_examples: examples,
            },
            NativeTaskCostBreakdownV2 {
                training_units: 0,
                evaluation_units: used,
                storage_units: 0,
                serving_units: 0,
                unit: hash(b"dev-circuit-evaluation-cpu-unit", &[b"nanosecond"]),
                measurement_receipt: cost,
            },
        )
        .unwrap();
    store.complete(claim, operation, output, result).unwrap();
    let settlement = settle_fresh_dev_output(
        &mut node,
        &mut store,
        &bind,
        reservation_block,
        output,
        result,
    );
    write(
        &job.join("SIGNED_EFFECTS.json"),
        json!({"signed_delivery":hex::encode(&settlement.original_receipt),
        "signed_arbitration":hex::encode(&settlement.original_payment)}),
    );
    drop(store);
    drop(node);
    let node = open(&node_path, Backend::Authenticated).unwrap();
    let store = NativeTaskOperationStoreV2::open(&journal, configuration(&cfg)).unwrap();
    let paid = node
        .observe_current_native_task_operation_v3(&store, &bind, &terms, 23)
        .unwrap();
    assert_eq!(paid["native_status"], "settled");
    assert_eq!(paid["output"], hex::encode(output));
    assert_eq!(paid["target_receipt_commitment"], hex::encode(result));
    assert_eq!(paid["original_full_contract"]["terms"], json!(terms));
    assert_eq!(
        paid["current_payment"]["operation"],
        hex::encode(settlement.payment_operation)
    );
    assert_eq!(paid["current_payment"]["gross_escrow_debit"], AMOUNT);
    assert_eq!(paid["current_payment"]["beneficiary_credit"], AMOUNT);
    assert_eq!(paid["remaining_native_escrow"], 0);
    assert_eq!(
        paid["declared_costs"]["measurement_receipt"],
        hex::encode(cost)
    );
    assert_eq!(paid["declared_costs"]["evaluation_units"], used);
    assert_eq!(paid["actual_consumer_use_verified"], false);
    assert_eq!(paid["learning_improvement_bonus"], false);
    assert_eq!(paid["chainwork_awarded"], 0);
    write(&job.join("CURRENT.json"), paid);
}

/// Independently generated native material has a separate, pinned admission identity.
/// This optional lane does not substitute success for the mandatory historical readback.
#[test]
#[ignore = "requires separately generated local native capture and its admission SHA-256"]
fn freshly_generated_evaluation_reopens_distinct_native_payment() {
    let requested = PathBuf::from(var("TRNM_DEV_EVAL_JOB"));
    assert!(
        requested.is_absolute(),
        "supply an absolute fresh replay path"
    );
    let root = fs::canonicalize(requested).unwrap();
    let repository =
        fs::canonicalize(Path::new(env!("CARGO_MANIFEST_DIR")).join("../../..")).unwrap();
    assert!(
        root.is_absolute() && !root.starts_with(&repository),
        "fresh development readback must remain outside the repository"
    );
    let expected = hex::decode(var("TRNM_DEV_EVAL_ADMISSION_SHA256")).unwrap();
    assert_eq!(
        expected.as_slice(),
        file_digest(&root.join("ADMISSION.json")).as_slice()
    );
    verify_and_reopen_evaluation(&root);
}

fn verify_and_reopen_evaluation(root: &Path) {
    let verifier =
        Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../scripts/dev_circuit_evaluation.py");
    let status = Command::new(var("TRNM_DEV_HEPTA_PYTHON"))
        .arg("-B")
        .arg(verifier)
        .arg("verify")
        .arg(root)
        .status()
        .unwrap();
    assert!(status.success());
    let admission = read(&root.join("ADMISSION.json"));
    let reservation = read(&root.join("RESERVATION.json"));
    let terms: FundedServiceContractV1 =
        serde_json::from_value(reservation["terms"].clone()).unwrap();
    assert_eq!(terms.request, file_digest(&root.join("ADMISSION.json")));
    let cfg = settings();
    let bind = evaluation_binding(&cfg, &terms, &admission);
    let directory = tempfile::tempdir().unwrap();
    let node_path = directory.path().join("node");
    fs::create_dir(&node_path).unwrap();
    fs::copy(
        root.join("node/native.sqlite"),
        node_path.join("native.sqlite"),
    )
    .unwrap();
    let journal = directory.path().join("operation.sqlite");
    fs::copy(root.join("operation.sqlite"), &journal).unwrap();
    let node = open(&node_path, Backend::Authenticated).unwrap();
    let store = NativeTaskOperationStoreV2::open(&journal, configuration(&cfg)).unwrap();
    let current = node
        .observe_current_native_task_operation_v3(&store, &bind, &terms, 23)
        .unwrap();
    assert_eq!(current, read(&root.join("CURRENT.json")));
    let wrong = FundedServiceContractV1 {
        model: terms.input,
        ..terms
    };
    assert!(node
        .observe_current_native_task_operation_v3(&store, &bind, &wrong, 23)
        .is_err());
}

/// Real fresh owned local development Circuit evaluation and original native
/// Reserve/Begin, deliberately no costs, completion, delivery or payment.
/// The v1 paid development fixture above remains unchanged.
#[cfg(target_os = "linux")]
#[test]
#[ignore = "requires independently authored local Hepta materials, Linux namespaces, and real offline Python venv"]
fn fresh_owned_circuit_v3_reopens_unsettled_native_operation() {
    run_fresh_owned_circuit_v3(GuardPath::UnsettledLocalObservation);
}

/// The exact original independent guard requires the kernel task-children
/// discovery surface. Do not accept its bounded proc-stat fallback here.
#[cfg(target_os = "linux")]
#[test]
#[ignore = "strict original COST guard requires a real /proc task-children host and fresh local materials"]
fn fresh_owned_circuit_v3_strict_original_funded_guard() {
    run_fresh_owned_circuit_v3(GuardPath::StrictOriginalFundedGuard);
}

/// This separate negative control is only meaningful on a host without the
/// original kernel task-children discovery surface. No guard is weakened.
#[cfg(target_os = "linux")]
#[test]
#[ignore = "requires actual bounded-proc-stat-index fallback host and fresh local materials"]
fn fresh_owned_circuit_v3_fallback_discovery_refused_before_native_charge() {
    run_fresh_owned_circuit_v3(GuardPath::FallbackRefusal);
}

/// A distinct genuinely signed local reservation cannot change the admitted model.
#[cfg(target_os = "linux")]
#[test]
#[ignore = "requires independently authored local Hepta materials and real offline Python"]
fn funded_circuit_model_mismatch_refuses_before_owned_dispatch() {
    run_fresh_owned_circuit_v3(GuardPath::WrongModel);
}

/// Compare a qualified, actually executed baseline before changing only retained
/// untrusted observations. No costs or payment are ever recorded by these tests.
#[cfg(target_os = "linux")]
#[test]
#[ignore = "requires strict original task-children host and fresh local Hepta materials"]
fn funded_circuit_rehashed_cost_refuses_before_native_charge() {
    run_fresh_owned_circuit_v3(GuardPath::CostOnly);
}

#[cfg(target_os = "linux")]
#[test]
#[ignore = "requires strict original task-children host and fresh local Hepta materials"]
fn funded_circuit_coordinated_cost_refuses_raw_timeval_before_native_charge() {
    run_fresh_owned_circuit_v3(GuardPath::CoordinatedCost);
}

#[cfg(target_os = "linux")]
fn replace_current_control_json(path: &Path, value: &Value) {
    let mut raw = serde_json::to_vec(value).unwrap();
    raw.push(b'\n');
    fs::write(path, raw).unwrap();
}

/// Rewrite exactly one canonical numeric token. Do not re-serialize the
/// original raw caller_wait4 object or any other measurement statement.
#[cfg(target_os = "linux")]
fn change_only_measurement_cpu(path: &Path, original: u64, changed: u64) {
    let raw = fs::read(path).unwrap();
    let token = format!("\"cpu_ns\":{original}");
    let replacement = format!("\"cpu_ns\":{changed}");
    let positions: Vec<_> = raw
        .windows(token.len())
        .enumerate()
        .filter_map(|(index, bytes)| (bytes == token.as_bytes()).then_some(index))
        .collect();
    assert_eq!(positions.len(), 1, "measurement CPU token must be unique");
    let index = positions[0];
    let mut modified = Vec::new();
    modified.extend_from_slice(&raw[..index]);
    modified.extend_from_slice(replacement.as_bytes());
    modified.extend_from_slice(&raw[index + token.len()..]);
    let mut expected: Value = serde_json::from_slice(&raw).unwrap();
    let original_wait4 = expected["caller_wait4"].clone();
    expected["cpu_ns"] = json!(changed);
    assert_eq!(
        serde_json::from_slice::<Value>(&modified).unwrap(),
        expected
    );
    fs::write(path, &modified).unwrap();
    assert_eq!(fs::read(path).unwrap(), modified);
    assert_eq!(read(path)["caller_wait4"], original_wait4);
}

#[cfg(target_os = "linux")]
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum GuardPath {
    UnsettledLocalObservation,
    StrictOriginalFundedGuard,
    FallbackRefusal,
    WrongModel,
    CostOnly,
    CoordinatedCost,
}

#[cfg(target_os = "linux")]
fn run_fresh_owned_circuit_v3(guard_path: GuardPath) {
    use std::os::unix::fs::DirBuilderExt;
    if guard_path == GuardPath::FallbackRefusal {
        let task_children = format!("/proc/self/task/{}/children", std::process::id());
        assert!(
            !Path::new(&task_children).is_file(),
            "negative control requires actual missing task-children interface"
        );
    }

    let requested = PathBuf::from(var("TRNM_DEV_EVAL_JOB"));
    assert!(
        requested.is_absolute(),
        "supply a new absolute private output"
    );
    let parent = fs::canonicalize(requested.parent().unwrap()).unwrap();
    let repository =
        fs::canonicalize(Path::new(env!("CARGO_MANIFEST_DIR")).join("../../..")).unwrap();
    assert!(
        !parent.starts_with(&repository),
        "fresh output outside repository required"
    );
    let job = parent.join(requested.file_name().unwrap());
    fs::DirBuilder::new().mode(0o700).create(&job).unwrap();
    let materials = fs::canonicalize(var("TRNM_DEV_HEPTA_MATERIALS")).unwrap();
    execute_service(
        "prepare-owned-v3",
        &job,
        &materials,
        &[
            var("TRNM_DEV_HEPTA_SOURCE"),
            var("TRNM_DEV_FREEZE_SHA256"),
            var("TRNM_DEV_PAIRED_REQUEST_SHA256"),
            var("TRNM_DEV_CIRCUIT_SHA256"),
        ],
    );
    let admission_path = job.join("ADMISSION.json");
    let admission = read(&admission_path);
    assert_eq!(
        admission["schema"],
        "trnm-isolated-circuit-evaluation-request-v3"
    );
    assert_eq!(
        admission["output_schema"],
        "trnm-isolated-circuit-evaluation-delivery-v3"
    );
    assert_eq!(
        admission["owned_execution_policy"]["source_sha256"]
            .as_object()
            .unwrap()
            .len(),
        11
    );
    let request = file_digest(&admission_path);
    let cfg = settings();
    let mut terms = FundedServiceContractV1 {
        request,
        model: digest(&admission["pins"]["candidate"]),
        input: digest(&admission["pins"]["request"]),
        output_spec: hash(
            b"dev-circuit-owned-timeval-v1-output-spec",
            &[admission["output_schema"].as_str().unwrap().as_bytes()],
        ),
        qualified_work: hash(
            b"dev-circuit-owned-timeval-v1-service",
            &[b"paired offline inference"],
        ),
        evaluation_protocol: digest(&admission["source_listing_sha256"]),
        fee_schedule: hash(
            b"dev-circuit-owned-timeval-v1-flat-fee",
            &[&AMOUNT.to_le_bytes()],
        ),
        dispute_policy: hash(
            b"dev-circuit-owned-timeval-v1-verdict",
            &[b"local development only"],
        ),
        ..contract(1).0
    };
    if guard_path == GuardPath::WrongModel {
        terms.model = terms.input;
        assert_ne!(terms.model, digest(&admission["pins"]["candidate"]));
    }
    let task = terms.task_id(cfg.network(), cfg.parameters(), public(0), 1);
    let claim = hash(b"dev-circuit-owned-timeval-v1-claim", &[&task]);
    let operation = hash(
        b"dev-circuit-owned-timeval-v1-operation",
        &[&task, &request],
    );
    let cpu_cap = admission["cpu_limit_ns"].as_u64().unwrap();
    let examples = admission["evaluated_examples"].as_u64().unwrap();
    let bind = NativeTaskOperationBindingV2 {
        claim,
        task,
        operation,
        contract_digest: terms.digest(cfg.network(), cfg.parameters(), public(0)),
        beneficiary: public(1),
        target_scope: terms.evaluation_protocol,
        resource_cap: NativeBudgetResourcesV1::Evaluation {
            evaluation_cpu_ns: cpu_cap,
            evaluated_examples: examples,
        },
    };
    let node_path = job.join("node");
    let journal = job.join("operation.sqlite");
    let mut node = open(&node_path, Backend::Authenticated).unwrap();
    let mut store = NativeTaskOperationStoreV2::open(&journal, configuration(&cfg)).unwrap();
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
    let reservation_block = mine(&mut node, cfg.genesis(), vec![reserve.clone()]);
    store.reserve(&mut node, bind.clone()).unwrap();
    let reserved = store.snapshot(claim).unwrap().reserved;
    assert_eq!(reserved.output, None);
    assert_eq!(reserved.remaining, AMOUNT);
    assert_eq!(
        store.begin(&mut node, claim).unwrap(),
        NativeBudgetReplayV1::New
    );
    let checkpoint = store.checkpoint().unwrap();
    write(
        &job.join("RESERVATION.json"),
        json!({
            "schema":"trnm-isolated-circuit-evaluation-reservation-v3",
            "request":hex::encode(request),"task":hex::encode(task),"claim":hex::encode(claim),
            "operation":hex::encode(operation),"terms":terms,
            "reserved_units":reserved.remaining,"reservation_block":hex::encode(reservation_block),
            "signed_reservation":hex::encode(reserve),
            "m12_after_begin":{"sequence":checkpoint.sequence,"root":hex::encode(checkpoint.root)}
        }),
    );
    let tool =
        Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../scripts/dev_circuit_evaluation.py");
    // The old v1 route must not dispatch a fresh v3 admission even though the
    // original local reservation is valid.
    let crossed = Command::new(var("TRNM_DEV_HEPTA_PYTHON"))
        .arg("-B")
        .arg(&tool)
        .arg("execute")
        .arg(&job)
        .arg(&materials)
        .output()
        .unwrap();
    assert!(!crossed.status.success());
    assert!(String::from_utf8_lossy(&crossed.stderr)
        .contains("legacy Circuit execute requires v1 admission"));
    assert!(!job.join("EVALUATION_STARTED.json").exists());
    assert!(!job.join("evaluation").exists());
    if guard_path == GuardPath::WrongModel {
        let before = store.snapshot(claim).unwrap();
        let native_before = node
            .native_funding_observation(NativeFundingSourceV1::Task(task))
            .unwrap();
        let refused = Command::new(var("TRNM_DEV_HEPTA_PYTHON"))
            .arg("-B")
            .arg(&tool)
            .arg("execute-owned-v3")
            .arg(&job)
            .arg(&materials)
            .output()
            .unwrap();
        assert!(!refused.status.success());
        assert!(String::from_utf8_lossy(&refused.stderr)
            .contains("funded model, evaluation, source or request identity differs"));
        for name in [
            "EVALUATION_STARTED.json",
            "owned-evaluation",
            "evaluation",
            "COST.json",
            "DELIVERY.json",
            "SIGNED_EFFECTS.json",
            "CURRENT.json",
        ] {
            assert!(!job.join(name).exists(), "unexpected post-refusal {name}");
        }
        assert_eq!(store.snapshot(claim).unwrap(), before);
        assert_eq!(store.checkpoint().unwrap(), checkpoint);
        drop(store);
        drop(node);
        let node = open(&node_path, Backend::Authenticated).unwrap();
        let store = NativeTaskOperationStoreV2::open(&journal, configuration(&cfg)).unwrap();
        assert_eq!(store.snapshot(claim).unwrap(), before);
        assert_eq!(store.checkpoint().unwrap(), checkpoint);
        let native_after = node
            .native_funding_observation(NativeFundingSourceV1::Task(task))
            .unwrap();
        assert_eq!(native_before.anchor, native_after.anchor);
        assert_eq!(native_before.row, native_after.row);
        assert!(
            before.costs.is_none()
                && before.completion.is_none()
                && before.delivery.is_none()
                && before.payment.is_none()
        );
        assert_eq!(before.reserved.remaining, AMOUNT);
        assert!(before.reserved.output.is_none());
        eprintln!("fresh owned model mismatch refused before dispatch; original native reservation retained");
        return;
    }
    let mut evaluator = Command::new(var("TRNM_DEV_HEPTA_PYTHON"))
        .arg("-B")
        .arg(&tool)
        .arg("execute-owned-v3")
        .arg(&job)
        .arg(&materials)
        .spawn()
        .unwrap();
    let evaluator_pid = evaluator.id();
    assert!(
        evaluator.wait().unwrap().success(),
        "owned Circuit evaluator failed"
    );
    // Independent Rust guard before any cost recording. The original evaluator
    // PID comes from the actual child process handle, not the claimed receipt.
    if matches!(guard_path, GuardPath::CostOnly | GuardPath::CoordinatedCost) {
        let before = store.snapshot(claim).unwrap();
        let native_before = node
            .native_funding_observation(NativeFundingSourceV1::Task(task))
            .unwrap();
        let baseline = funded_owned_cost::validate(&job, &admission, &terms, &bind, evaluator_pid)
            .unwrap_or_else(|error| panic!("strict original unmodified COST baseline: {error}"));
        assert_eq!(baseline.receipt["production_activation"], false);
        assert_eq!(
            baseline.receipt["guard_receipt_embedded_in_native_ledger"],
            false
        );
        let cost_path = job.join("COST.json");
        let original_cost_sha = file_digest(&cost_path);
        let mut changed_cost = read(&cost_path);
        let original_cpu = changed_cost["cpu_ns"].as_u64().unwrap();
        assert_eq!(baseline.cpu_ns, original_cpu);
        let coordinated = guard_path == GuardPath::CoordinatedCost;
        let forged = original_cpu
            .checked_add(if coordinated { 1_000 } else { 1 })
            .unwrap();
        assert!((1..=cpu_cap).contains(&forged));
        changed_cost["cpu_ns"] = json!(forged);
        if coordinated {
            let measurement = job.join("owned-evaluation/MEASUREMENT_RESULT.json");
            change_only_measurement_cpu(&measurement, original_cpu, forged);
            let attempt_path = job.join("EVALUATION_ATTEMPT.json");
            let mut attempt = read(&attempt_path);
            attempt["cpu_ns"] = json!(forged);
            attempt["measurement_result_sha256"] = json!(hex::encode(file_digest(&measurement)));
            replace_current_control_json(&attempt_path, &attempt);
            changed_cost["evaluation_attempt_sha256"] =
                json!(hex::encode(file_digest(&attempt_path)));
        }
        replace_current_control_json(&cost_path, &changed_cost);
        let delivery_path = job.join("DELIVERY.json");
        let mut delivered = read(&delivery_path);
        delivered["cost_sha256"] = json!(hex::encode(file_digest(&cost_path)));
        replace_current_control_json(&delivery_path, &delivered);
        assert_ne!(file_digest(&cost_path), original_cost_sha);
        let reason =
            match funded_owned_cost::validate(&job, &admission, &terms, &bind, evaluator_pid) {
                Ok(_) => {
                    panic!("rehashing an untrusted CPU statement must not authorize native costs")
                }
                Err(reason) => reason,
            };
        assert_eq!(
            reason,
            if coordinated {
                "OWNED_COST_RAW_TIMEVAL_CPU"
            } else {
                "OWNED_COST_COUNTERS"
            }
        );
        assert_eq!(store.snapshot(claim).unwrap(), before);
        assert_eq!(store.checkpoint().unwrap(), checkpoint);
        assert!(
            before.costs.is_none()
                && before.completion.is_none()
                && before.delivery.is_none()
                && before.payment.is_none()
        );
        assert_eq!(before.reserved.remaining, AMOUNT);
        assert!(before.reserved.output.is_none());
        drop(store);
        drop(node);
        let node = open(&node_path, Backend::Authenticated).unwrap();
        let store = NativeTaskOperationStoreV2::open(&journal, configuration(&cfg)).unwrap();
        assert_eq!(store.snapshot(claim).unwrap(), before);
        assert_eq!(store.checkpoint().unwrap(), checkpoint);
        let native_after = node
            .native_funding_observation(NativeFundingSourceV1::Task(task))
            .unwrap();
        assert_eq!(native_before.anchor, native_after.anchor);
        assert_eq!(native_before.row, native_after.row);
        for name in [
            "RUST_COST_VALIDATION.json",
            "SIGNED_EFFECTS.json",
            "CURRENT.json",
        ] {
            assert!(!job.join(name).exists());
        }
        eprintln!("fresh owned actual baseline accepted; changed statement refused {reason}; native cost/payment unchanged");
        return;
    }
    let guarded = match guard_path {
        GuardPath::UnsettledLocalObservation => None,
        GuardPath::WrongModel | GuardPath::CostOnly | GuardPath::CoordinatedCost => {
            unreachable!("negative controls returned before readout")
        }
        GuardPath::StrictOriginalFundedGuard => Some(
            funded_owned_cost::validate(&job, &admission, &terms, &bind, evaluator_pid)
                .unwrap_or_else(|error| panic!("independent funded COST guard: {error}")),
        ),
        GuardPath::FallbackRefusal => {
            let collector = read(&job.join("owned-evaluation/collector/result.json"));
            let intent = read(&job.join("owned-evaluation/collector/intent.json"));
            assert_eq!(
                collector["process_discovery_mode"],
                "bounded-proc-stat-index"
            );
            assert_eq!(intent["process_discovery_mode"], "bounded-proc-stat-index");
            let reason =
                match funded_owned_cost::validate(&job, &admission, &terms, &bind, evaluator_pid) {
                    Ok(_) => panic!("strict original COST guard accepted fallback discovery"),
                    Err(reason) => reason,
                };
            assert_eq!(reason, "OWNED_COST_COLLECTOR_SCOPE");
            assert!(!job.join("RUST_COST_VALIDATION.json").exists());
            assert_eq!(store.checkpoint().unwrap(), checkpoint);
            eprintln!("strict original COST guard refused actual fallback: {reason}");
            None
        }
    };

    let delivered = read(&job.join("DELIVERY.json"));
    let cost = read(&job.join("COST.json"));
    assert_eq!(
        delivered["schema"],
        "trnm-isolated-circuit-evaluation-delivery-v3"
    );
    assert_eq!(cost["schema"], "trnm-isolated-circuit-evaluation-cost-v5");
    assert!((1..=cpu_cap).contains(&cost["cpu_ns"].as_u64().unwrap()));
    assert_eq!(cost["evaluated_examples"], examples);
    if let Some(guarded) = guarded {
        assert_eq!(guarded.cpu_ns, cost["cpu_ns"].as_u64().unwrap());
        assert_eq!(
            guarded.receipt["cpu_math_reconstructed_from_supplied_wait4_bytes"],
            true
        );
        assert_eq!(guarded.receipt["raw_wait4_provenance_authenticated"], false);
        assert_eq!(
            guarded.receipt["guard_receipt_embedded_in_native_ledger"],
            false
        );
        assert_eq!(
            guarded.receipt["payment_signatures_verified_by_this_reader"],
            false
        );
        assert_eq!(guarded.receipt["production_activation"], false);
    }

    assert_eq!(
        digest(&delivered["result_sha256"]),
        file_digest(&job.join("evaluation/RESULT.json"))
    );
    assert_eq!(
        digest(&delivered["cost_sha256"]),
        file_digest(&job.join("COST.json"))
    );
    assert_eq!(digest(&delivered["request"]), request);
    assert_eq!(digest(&delivered["task"]), task);
    let verified = Command::new(var("TRNM_DEV_HEPTA_PYTHON"))
        .arg("-B")
        .arg(&tool)
        .arg("verify-owned-v3")
        .arg(&job)
        .output()
        .unwrap();
    assert!(
        verified.status.success(),
        "{}",
        String::from_utf8_lossy(&verified.stderr)
    );
    let summary: Value = serde_json::from_slice(&verified.stdout).unwrap();
    assert_eq!(summary["status"], "CONSISTENT_OWNED_DEVELOPMENT_STATEMENTS");
    assert_eq!(
        summary["cost_scope"]["caller_wait4_integer_math_verified"],
        true
    );
    assert_eq!(summary["native_payment_verified"], false);
    assert_eq!(summary["settlement_authorized"], false);
    assert_eq!(summary["production_activation"], false);
    let snapshot = store.snapshot(claim).unwrap();
    assert!(
        snapshot.begun.is_some()
            && snapshot.costs.is_none()
            && snapshot.completion.is_none()
            && snapshot.delivery.is_none()
            && snapshot.payment.is_none()
    );
    assert_eq!(snapshot.reserved.remaining, AMOUNT);
    assert!(snapshot.reserved.output.is_none());
    assert_eq!(store.checkpoint().unwrap(), checkpoint);
    let result_pin = file_digest(&job.join("evaluation/RESULT.json"));
    let repeated = Command::new(var("TRNM_DEV_HEPTA_PYTHON"))
        .arg("-B")
        .arg(&tool)
        .arg("execute-owned-v3")
        .arg(&job)
        .arg(&materials)
        .output()
        .unwrap();
    assert!(!repeated.status.success());
    assert_eq!(file_digest(&job.join("evaluation/RESULT.json")), result_pin);
    drop(store);
    drop(node);
    let mut node = open(&node_path, Backend::Authenticated).unwrap();
    let mut store = NativeTaskOperationStoreV2::open(&journal, configuration(&cfg)).unwrap();
    assert_eq!(store.snapshot(claim).unwrap(), snapshot);
    assert_eq!(
        store.begin(&mut node, claim).unwrap(),
        NativeBudgetReplayV1::Pending
    );
    assert_eq!(store.checkpoint().unwrap(), checkpoint);
    assert!(!job.join("CURRENT.json").exists());
    assert!(!job.join("SIGNED_EFFECTS.json").exists());
    eprintln!("fresh owned native v3 {:?}: {} actual evaluated rows, CPU {}ns, wall {}ns, M12 remains UNSETTLED",
              guard_path,examples,cost["cpu_ns"],cost["wall_ns"]);
}
