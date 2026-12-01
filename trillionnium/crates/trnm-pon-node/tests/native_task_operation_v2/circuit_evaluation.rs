//! Run a new offline Hepta evaluation after a funded local development reservation.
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
#[derive(Clone, Copy)]
struct EvaluationCase {
    test_script: &'static str,
    prepare_mode: &'static str,
    input_environment: &'static str,
    model_environment: &'static str,
    namespace: &'static str,
    work: &'static [u8],
    delivered_input: &'static str,
}
const CIRCUIT: EvaluationCase = EvaluationCase {
    test_script: "dev_circuit_evaluation.py",
    prepare_mode: "prepare",
    input_environment: "TRNM_DEV_PAIRED_REQUEST_SHA256",
    model_environment: "TRNM_DEV_CIRCUIT_SHA256",
    namespace: "dev-circuit-owned-timeval-v1",
    work: b"paired offline inference",
    delivered_input: "paired_request",
};
const HISTORY: EvaluationCase = EvaluationCase {
    test_script: "dev_historical_evaluation.py",
    prepare_mode: "prepare",
    input_environment: "TRNM_DEV_PUBLIC_PARQUET_SHA256",
    model_environment: "TRNM_DEV_HISTORICAL_MODEL_SHA256",
    namespace: "dev-historical-evaluation",
    work: b"retrospective historical A and authored retention",
    delivered_input: "retrospective_request",
};
const PAIRED: EvaluationCase = EvaluationCase {
    test_script: "dev_intake_evaluation.py",
    prepare_mode: "prepare",
    input_environment: "TRNM_DEV_PAIRED_REQUEST_SHA256",
    model_environment: "TRNM_DEV_PAIRED_MODEL_SHA256",
    namespace: "dev-plain-paired-owned-timeval-v1",
    work: b"one released plain-model request and frozen retention",
    delivered_input: "paired_request",
};
const BOUND_PAIRED: EvaluationCase = EvaluationCase {
    prepare_mode: "prepare-bound",
    namespace: "dev-bound-paired-owned-timeval-v1",
    work: b"one identity-bound released plain-model request and frozen retention",
    ..PAIRED
};
impl EvaluationCase {
    fn commitment(&self, suffix: &str, parts: &[&[u8]]) -> Hash {
        hash(format!("{}-{suffix}", self.namespace).as_bytes(), parts)
    }
}

fn bound_evaluation_schemas(identity: &Value) -> Option<(&'static str, &'static str)> {
    match identity["schema"].as_str() {
        Some("hepta.paired-learning.loop-identity.v1") => Some((
            "trnm-isolated-bound-paired-evaluation-request-v6",
            "trnm-isolated-bound-paired-evaluation-delivery-v6",
        )),
        Some("hepta.paired-learning.loop-identity.v2") => Some((
            "trnm-isolated-bound-paired-evaluation-request-v7",
            "trnm-isolated-bound-paired-evaluation-delivery-v7",
        )),
        _ => None,
    }
}

#[test]
fn bound_identity_versions_select_exact_request_and_delivery_namespaces() {
    for (version, request_version) in [("v1", "v6"), ("v2", "v7")] {
        let identity = json!({"schema": format!("hepta.paired-learning.loop-identity.{version}")});
        let (request, delivery) = bound_evaluation_schemas(&identity).unwrap();
        assert_eq!(
            request,
            format!("trnm-isolated-bound-paired-evaluation-request-{request_version}")
        );
        assert_eq!(
            delivery,
            format!("trnm-isolated-bound-paired-evaluation-delivery-{request_version}")
        );
    }
    for identity in [
        json!({}),
        json!({"schema": true}),
        json!({"schema": "hepta.paired-learning.loop-identity.v3"}),
    ] {
        assert!(bound_evaluation_schemas(&identity).is_none());
    }
}

fn service_command(
    case: &EvaluationCase,
    mode: &str,
    job: &Path,
    materials: &Path,
    extra: &[String],
) -> Command {
    let tool = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../../scripts")
        .join(case.test_script);
    let mut command = Command::new(var("TRNM_DEV_HEPTA_PYTHON"));
    command
        .arg("-B")
        .arg(tool)
        .arg(mode)
        .arg(job)
        .arg(materials)
        .args(extra);
    command
}

fn execute_service(
    case: &EvaluationCase,
    mode: &str,
    job: &Path,
    materials: &Path,
    extra: &[String],
) -> u32 {
    let mut child = service_command(case, mode, job, materials, extra)
        .spawn()
        .unwrap();
    let pid = child.id();
    let status = child.wait().unwrap();
    assert!(status.success(), "paired evaluation {mode} failed");
    pid
}

fn evaluation_binding(
    case: &EvaluationCase,
    cfg: &Settings,
    terms: &FundedServiceContractV1,
    admission: &Value,
) -> NativeTaskOperationBindingV2 {
    let request = terms.request;
    let task = terms.task_id(cfg.network(), cfg.parameters(), public(0), 1);
    let contract_digest = terms.digest(cfg.network(), cfg.parameters(), public(0));
    let claim = case.commitment("claim", &[&task]);
    let operation = case.commitment("operation", &[&task, &request]);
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
    funded_evaluation(&CIRCUIT);
}

#[test]
#[ignore = "requires pinned public historical materials and an offline Python environment"]
fn funded_historical_a_replay_reopens_paid_native_operation() {
    funded_evaluation(&HISTORY);
}

#[test]
#[ignore = "requires a released paired request, local frozen weights and an offline Linux Python environment"]
fn funded_plain_paired_intake_reopens_paid_native_operation() {
    funded_evaluation(&PAIRED);
}

#[test]
#[ignore = "requires an independently pinned loop identity, original released pair and offline Linux Python environment"]
fn funded_bound_paired_loop_reopens_paid_native_operation() {
    funded_evaluation(&BOUND_PAIRED);
}

#[test]
#[ignore = "requires the original pinned Circuit material and Python environment; creates a signed local development reservation"]
fn funded_circuit_model_mismatch_refuses_before_owned_dispatch() {
    funded_evaluation_with_model_control(&CIRCUIT, true);
}

fn funded_evaluation(case: &EvaluationCase) {
    funded_evaluation_with_model_control(case, false);
}

fn funded_evaluation_with_model_control(case: &EvaluationCase, reject_model_mismatch: bool) {
    funded_evaluation_controls(case, reject_model_mismatch, CostTamper::None);
}

#[test]
#[ignore = "requires the original pinned Circuit and offline Python; performs evaluation then forges only the untrusted COST and delivery hash"]
fn funded_circuit_rehashed_cost_refuses_before_native_charge() {
    funded_evaluation_controls(&CIRCUIT, false, CostTamper::CostOnly);
}

#[test]
#[ignore = "requires the original pinned Circuit and offline Python; actually runs then rehashes all counters while preserving original raw timeval bytes"]
fn funded_circuit_coordinated_cost_refuses_raw_timeval_before_native_charge() {
    funded_evaluation_controls(&CIRCUIT, false, CostTamper::Coordinated);
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum CostTamper {
    None,
    CostOnly,
    Coordinated,
}

fn replace_control_json(path: &Path, value: &Value) {
    let mut raw = serde_json::to_vec(value).unwrap();
    raw.push(b'\n');
    fs::write(path, raw).unwrap();
}

fn funded_evaluation_controls(
    case: &EvaluationCase,
    reject_model_mismatch: bool,
    cost_tamper: CostTamper,
) {
    let tamper_cost_after_execution = cost_tamper != CostTamper::None;
    let coordinated = cost_tamper == CostTamper::Coordinated;
    assert!(!(reject_model_mismatch && tamper_cost_after_execution));
    let job = PathBuf::from(var("TRNM_DEV_EVAL_JOB"));
    assert!(job.is_absolute(), "supply a fresh absolute output path");
    #[cfg(unix)]
    {
        use std::os::unix::fs::DirBuilderExt;
        fs::DirBuilder::new().mode(0o700).create(&job).unwrap();
    }
    #[cfg(not(unix))]
    {
        assert_ne!(
            case.test_script, PAIRED.test_script,
            "private paired evaluation requires Linux"
        );
        fs::create_dir(&job).unwrap();
    }
    let materials = fs::canonicalize(var("TRNM_DEV_HEPTA_MATERIALS")).unwrap();
    execute_service(
        case,
        case.prepare_mode,
        &job,
        &materials,
        &[
            var("TRNM_DEV_HEPTA_SOURCE"),
            var("TRNM_DEV_FREEZE_SHA256"),
            var(case.input_environment),
            var(case.model_environment),
        ],
    );
    let admission_path = job.join("ADMISSION.json");
    let admission = read(&admission_path);
    if case.prepare_mode == "prepare-bound" {
        let original_identity = read(Path::new(&var("TRNM_DEV_LOOP_IDENTITY_FILE")));
        let (request_schema, delivery_schema) = bound_evaluation_schemas(&original_identity)
            .expect("unsupported bound loop identity schema");
        assert_eq!(admission["loop_identity"], original_identity);
        assert_eq!(admission["schema"], request_schema);
        assert_eq!(admission["output_schema"], delivery_schema);
        assert_eq!(
            admission["loop_identity_sha256"],
            var("TRNM_DEV_LOOP_IDENTITY_SHA256")
        );
    }
    let request = file_digest(&admission_path);
    let cfg = settings();
    let mut terms = FundedServiceContractV1 {
        request,
        model: digest(&admission["pins"]["candidate"]),
        input: digest(&admission["pins"]["request"]),
        output_spec: case.commitment(
            "output-spec",
            &[admission["output_schema"].as_str().unwrap().as_bytes()],
        ),
        qualified_work: case.commitment("service", &[case.work]),
        evaluation_protocol: digest(&admission["source_listing_sha256"]),
        fee_schedule: case.commitment("flat-fee", &[&AMOUNT.to_le_bytes()]),
        dispute_policy: case.commitment("verdict", &[b"development arbitrator"]),
        ..contract(1).0
    };
    if reject_model_mismatch {
        // A genuinely signed development reservation may still describe a
        // different model. The evaluator must refuse it before any dispatch.
        assert_eq!(case.test_script, CIRCUIT.test_script);
        terms.model = terms.input;
        assert_ne!(terms.model, digest(&admission["pins"]["candidate"]));
    }
    let bind = evaluation_binding(case, &cfg, &terms, &admission);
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
    if reject_model_mismatch {
        let refused = service_command(case, "execute", &job, &materials, &[])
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
        drop(store);
        drop(node);
        let reopened = open(&node_path, Backend::Authenticated).unwrap();
        let retained = NativeTaskOperationStoreV2::open(&journal, configuration(&cfg)).unwrap();
        let snapshot = retained.snapshot(claim).unwrap();
        let after = retained.checkpoint().unwrap();
        assert_eq!(snapshot.reserved.output, None);
        assert_eq!(snapshot.reserved.remaining, AMOUNT);
        assert_eq!(after.sequence, checkpoint.sequence);
        assert_eq!(after.root, checkpoint.root);
        write(
            &job.join("REFUSAL.json"),
            json!({
                "schema": "trnm-owned-funded-native-model-refusal-v1",
                "task": hex::encode(task), "claim": hex::encode(claim),
                "request": hex::encode(request),
                "admitted_model": admission["pins"]["candidate"],
                "reserved_model": hex::encode(terms.model),
                "returncode": refused.status.code(),
                "stdout": String::from_utf8_lossy(&refused.stdout),
                "stderr": String::from_utf8_lossy(&refused.stderr),
                "journal_sequence": after.sequence, "journal_root": hex::encode(after.root),
                "reserved_units": snapshot.reserved.remaining,
                "owned_payload_dispatched": false, "native_fee_paid": false,
                "learning_reward_authorized": false, "consensus_credit_authorized": false,
                "production_activation": false
            }),
        );
        drop(reopened);
        return;
    }
    let evaluator_pid = execute_service(case, "execute", &job, &materials, &[]);
    let original_cost_hash = file_digest(&job.join("COST.json"));
    let original_cpu = read(&job.join("COST.json"))["cpu_ns"].as_u64().unwrap();
    if tamper_cost_after_execution {
        // Python completed the genuine original evaluation. These mutations
        // affect only its retained untrusted statements after actual execution.
        assert_eq!(case.test_script, CIRCUIT.test_script);
        let forged = original_cpu
            .checked_add(if coordinated { 1_000 } else { 1 })
            .unwrap();
        let mut changed = read(&job.join("COST.json"));
        changed["cpu_ns"] = json!(forged);
        if coordinated {
            let measurement_path = job.join("owned-evaluation/MEASUREMENT_RESULT.json");
            let mut measurement = read(&measurement_path);
            let original_wait4 = measurement["caller_wait4"].clone();
            measurement["cpu_ns"] = json!(forged);
            replace_control_json(&measurement_path, &measurement);
            assert_eq!(read(&measurement_path)["caller_wait4"], original_wait4);
            let attempt_path = job.join("EVALUATION_ATTEMPT.json");
            let mut attempt = read(&attempt_path);
            attempt["cpu_ns"] = json!(forged);
            attempt["measurement_result_sha256"] =
                json!(hex::encode(file_digest(&measurement_path)));
            replace_control_json(&attempt_path, &attempt);
            changed["evaluation_attempt_sha256"] = json!(hex::encode(file_digest(&attempt_path)));
        }
        replace_control_json(&job.join("COST.json"), &changed);
        let mut delivered = read(&job.join("DELIVERY.json"));
        delivered["cost_sha256"] = json!(hex::encode(file_digest(&job.join("COST.json"))));
        replace_control_json(&job.join("DELIVERY.json"), &delivered);
    }
    let delivery_path = job.join("DELIVERY.json");
    let delivered = read(&delivery_path);
    assert_eq!(delivered["schema"], admission["output_schema"]);
    let output = file_digest(&delivery_path);
    let result = file_digest(&job.join("evaluation/RESULT.json"));
    let cost = file_digest(&job.join("COST.json"));
    assert_eq!(digest(&delivered["task"]), task);
    assert_eq!(digest(&delivered["request"]), request);
    assert_eq!(digest(&delivered["model"]), terms.model);
    assert_eq!(digest(&delivered[case.delivered_input]), terms.input);
    assert_eq!(digest(&delivered["result_sha256"]), result);
    assert_eq!(digest(&delivered["cost_sha256"]), cost);
    let metered = read(&job.join("COST.json"));
    let reported = metered["cpu_ns"].as_u64().unwrap();
    assert!((1..=cpu_cap).contains(&reported));
    assert_eq!(metered["evaluated_examples"], examples);
    let used = if case.test_script == HISTORY.test_script {
        // The separate historical-A family retains its original explicit path.
        // It cannot enter or acquire the new paired COST v5 validation scope.
        assert!(!tamper_cost_after_execution);
        reported
    } else {
        let checked =
            super::funded_owned_cost::validate(&job, &admission, &terms, &bind, evaluator_pid);
        if tamper_cost_after_execution {
            let reason = match checked {
                Ok(_) => panic!("rehashing an untrusted CPU claim must not authorize native costs"),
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
            let unchanged = store.snapshot(claim).unwrap();
            assert!(unchanged.costs.is_none());
            assert!(unchanged.completion.is_none());
            assert!(unchanged.delivery.is_none());
            assert!(unchanged.payment.is_none());
            assert_eq!(store.checkpoint().unwrap(), checkpoint);
            let native_before = node
                .native_funding_observation(NativeFundingSourceV1::Task(task))
                .unwrap();
            drop(store);
            drop(node);
            let reopened = open(&node_path, Backend::Authenticated).unwrap();
            let retained = NativeTaskOperationStoreV2::open(&journal, configuration(&cfg)).unwrap();
            let after = retained.snapshot(claim).unwrap();
            let native_after = reopened
                .native_funding_observation(NativeFundingSourceV1::Task(task))
                .unwrap();
            assert_eq!(native_before.anchor, native_after.anchor);
            assert_eq!(native_before.row, native_after.row);
            assert!(after.costs.is_none());
            assert!(after.completion.is_none());
            assert_eq!(after.reserved.output, None);
            assert_eq!(after.reserved.remaining, AMOUNT);
            assert_eq!(retained.checkpoint().unwrap(), checkpoint);
            for name in [
                "RUST_COST_VALIDATION.json",
                "SIGNED_EFFECTS.json",
                "CURRENT.json",
            ] {
                assert!(!job.join(name).exists());
            }
            write(
                &job.join("NATIVE_COST_REFUSAL.json"),
                json!({
                    "schema":if coordinated { "trnm-native-owned-raw-timeval-refusal-v1" }
                             else { "trnm-native-owned-cost-counter-refusal-v1" },
                    "all_high_level_counters_rehashed":coordinated,
                    "original_caller_wait4_bytes_preserved":coordinated,
                    "request":hex::encode(request),"task":hex::encode(task),"claim":hex::encode(claim),
                    "operation":hex::encode(operation),"candidate":hex::encode(terms.model),
                    "reason":reason,"original_cost_sha256":hex::encode(original_cost_hash),
                    "tampered_cost_sha256":hex::encode(cost),"original_cpu_ns":original_cpu,
                    "tampered_cpu_ns":reported,"untrusted_delivery_rehashed":true,
                    "python_execute_succeeded":true,"costs_recorded":false,
                    "native_fee_paid":false,"reserved_units":after.reserved.remaining,
                    "journal_sequence":checkpoint.sequence,"journal_root":hex::encode(checkpoint.root),
                    "refund_issued":false,"actual_consumer_use_verified":false,
                    "learning_reward_authorized":false,"consensus_credit_authorized":false,
                    "production_activation":false
                }),
            );
            return;
        }
        let checked = checked.expect("native owned COST binding refused");
        write(&job.join("RUST_COST_VALIDATION.json"), checked.receipt);
        checked.cpu_ns
    };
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
                unit: case.commitment("cpu-unit", &[b"nanosecond"]),
                measurement_receipt: cost,
            },
        )
        .unwrap();
    store.complete(claim, operation, output, result).unwrap();
    let settlement = settle_dev_output(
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

#[test]
fn retained_evaluation_reopens_the_same_native_payment_from_copied_stores() {
    reobserve(&CIRCUIT, "cell-circuit-funded-evaluation-20261123");
}

#[test]
fn retained_historical_a_reopens_the_same_native_payment_from_copied_stores() {
    reobserve(&HISTORY, "cell-historical-funded-evaluation-20261123");
}

#[test]
fn retained_plain_paired_intake_reopens_the_same_payment_from_copied_stores() {
    reobserve(&PAIRED, "cell-released-pair-funded-evaluation-20261123");
}

fn reobserve(case: &EvaluationCase, directory_name: &str) {
    let root = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../../evidence")
        .join(directory_name);
    let verifier =
        Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../scripts/dev_circuit_evaluation.py");
    let status = Command::new("python3")
        .arg("-B")
        .arg(verifier)
        .arg("verify")
        .arg(&root)
        .status()
        .unwrap();
    assert!(status.success());
    let admission = read(&root.join("ADMISSION.json"));
    let reservation = read(&root.join("RESERVATION.json"));
    let terms: FundedServiceContractV1 =
        serde_json::from_value(reservation["terms"].clone()).unwrap();
    assert_eq!(terms.request, file_digest(&root.join("ADMISSION.json")));
    let cfg = settings();
    // These fixed archives are read-only observations of their original signed
    // domains. Fresh raw-timeval calls keep their distinct live namespaces.
    let mut retained_case = *case;
    retained_case.namespace = match (case.test_script, admission["schema"].as_str()) {
        ("dev_circuit_evaluation.py", Some("trnm-isolated-circuit-evaluation-request-v1")) => {
            "dev-circuit-evaluation"
        }
        (
            "dev_historical_evaluation.py",
            Some("trnm-isolated-historical-evaluation-request-v1"),
        ) => "dev-historical-evaluation",
        ("dev_intake_evaluation.py", Some("trnm-isolated-plain-paired-evaluation-request-v1")) => {
            "dev-plain-paired-intake-evaluation"
        }
        _ => panic!("unsupported read-only retained native evaluation namespace"),
    };
    let bind = evaluation_binding(&retained_case, &cfg, &terms, &admission);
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
