use super::*;

// Original target transition tests, independently authored current Q24 input controls.
// No historical producer fixture or live funded state is accessed.
fn fixture_inputs(case_name: &str) -> Inputs {
    let fixture: serde_json::Value = serde_json::from_slice(include_bytes!(
        "../../tests/fixtures/hepta-head-grading-fresh-current-v1/fresh-grade-panels.json"
    ))
    .unwrap();
    let case = &fixture["cases"][case_name];
    let bytes = |key: &str| hex::decode(case[key].as_str().unwrap()).unwrap();
    Inputs {
        worker: bytes("worker"),
        pair: bytes("contract"),
        parent: bytes("parent"),
        candidate: bytes("candidate"),
    }
}
fn unique_inputs() -> Inputs {
    fixture_inputs("unique-tie")
}

#[test]
fn unique_target_configuration_cannot_retype_a_legacy_target_or_worker() {
    let temp = TempDir::new().unwrap();
    let legacy = HeadTarget::create(&temp.path().join("legacy"), configuration()).unwrap();
    let unique =
        HeadTarget::create_unique_maximum(&temp.path().join("unique"), configuration()).unwrap();
    let semantic = unique_inputs();
    let old = inputs("old-action-contract");
    error_contains(
        legacy.bind_contract(&semantic.borrowed(), &mut terms()),
        "HEAD_TARGET_ACTION_PROFILE",
    );
    error_contains(
        unique.bind_contract(&old.borrowed(), &mut terms()),
        "HEAD_TARGET_ACTION_PROFILE",
    );
    assert_eq!(legacy.checkpoint().unwrap().sequence, 0);
    assert_eq!(unique.checkpoint().unwrap().sequence, 0);
    assert_ne!(output_spec(&legacy.cfg), output_spec(&unique.cfg));
    let mut declared = terms();
    unique
        .bind_contract(&semantic.borrowed(), &mut declared)
        .unwrap();
    assert_eq!(declared.output_spec, output_spec(&unique.cfg));
    let id = unique.target_id();
    drop(unique);
    let reopened =
        HeadTarget::open_existing(&temp.path().join("unique"), configuration(), id).unwrap();
    assert_eq!(reopened.cfg.profile, UNIQUE_PROFILE);
    reopened
        .bind_contract(&semantic.borrowed(), &mut terms())
        .unwrap();
    error_contains(
        reopened.bind_contract(&old.borrowed(), &mut terms()),
        "HEAD_TARGET_ACTION_PROFILE",
    );
}

#[test]
fn unique_target_real_node_binds_output_contract_and_preserves_cold_once_fence() {
    let temp = TempDir::new().unwrap();
    let mut node = open_node(&temp.path().join("node"));
    let mut operations =
        NativeTaskOperationStoreV2::open(&temp.path().join("operation.sqlite"), configuration())
            .unwrap();
    let mut target =
        HeadTarget::create_unique_maximum(&temp.path().join("target"), configuration()).unwrap();
    let input = unique_inputs();
    let (terms, mut binding, _) = reserve_chain(
        &mut node,
        &target,
        &input,
        1,
        [32; 32],
        [31; 32],
        settings().genesis(),
    );
    binding.resource_cap = NativeBudgetResourcesV1::Evaluation {
        evaluation_cpu_ns: 1_000_000_000,
        evaluated_examples: 2,
    };
    let before = calls();
    let mut wrong = terms.clone();
    wrong.output_spec = digest(b"output", &[b"trnm-hepta-head-panel-prediction-v1"]);
    error_contains(
        target.execute(
            &mut node,
            &mut operations,
            &binding,
            &wrong,
            &input.borrowed(),
        ),
        "HEAD_TARGET_CONTRACT_INPUT",
    );
    assert_eq!(target.checkpoint().unwrap().sequence, 0);
    assert_eq!(calls(), before);
    let value = match target
        .execute(
            &mut node,
            &mut operations,
            &binding,
            &terms,
            &input.borrowed(),
        )
        .unwrap()
    {
        TargetExecution::Fresh {
            prediction,
            checkpoint,
        } => {
            assert_eq!(checkpoint.sequence, 3);
            serde_json::to_value(prediction).unwrap()
        }
        TargetExecution::Historical(_) => panic!("first unique execution was not fresh"),
    };
    assert_eq!(
        value["profile"],
        "trnm-hepta-head-unique-maximum-panel-prediction-v1"
    );
    assert_eq!(
        value["rows"][0]["candidate_action_id"],
        serde_json::Value::Null
    );
    assert_eq!(value["rows"][1]["candidate_action_id"], "fresh-grade-a");
    assert_eq!(calls(), before + 1);
    let snapshot = operations.snapshot(binding.claim).unwrap();
    assert!(
        snapshot.begun.is_some()
            && snapshot.costs.is_none()
            && snapshot.completion.is_none()
            && snapshot.delivery.is_none()
            && snapshot.payment.is_none()
    );
    assert_eq!(snapshot.reserved.remaining, 2000);
    let id = target.target_id();
    drop(target);
    let mut target =
        HeadTarget::open_existing(&temp.path().join("target"), configuration(), id).unwrap();
    assert!(matches!(
        target
            .execute(
                &mut node,
                &mut operations,
                &binding,
                &terms,
                &input.borrowed()
            )
            .unwrap(),
        TargetExecution::Historical(_)
    ));
    assert_eq!(calls(), before + 1);
}
use std::{cell::Cell, path::PathBuf, process::Command};
use tempfile::TempDir;
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_mvcc_fee::continuity_v1;
use trnm_pon_node::{development_public, Settings};
use trnm_protocol::{
    funded_service_task_v1::FundedServiceReservationV1,
    pon_wire::{hash, Envelope},
};
thread_local! {static CALLS:Cell<u64>=const {Cell::new(0)};}
pub(super) fn worker_entered() {
    CALLS.with(|c| c.set(c.get() + 1));
}
fn calls() -> u64 {
    CALLS.with(Cell::get)
}
pub(super) fn after_boundary(phase: &str) {
    if std::env::var("TRNM_HEAD_TARGET_CHILD_EXIT_PHASE")
        .ok()
        .as_deref()
        == Some(phase)
    {
        eprintln!(
            "controlled-process-exit phase={phase} actual_worker_entries={}",
            calls()
        );
        std::process::exit(77);
    }
}
struct Inputs {
    worker: Vec<u8>,
    pair: Vec<u8>,
    parent: Vec<u8>,
    candidate: Vec<u8>,
}
impl Inputs {
    fn borrowed(&self) -> TargetInput<'_> {
        TargetInput {
            worker: &self.worker,
            worker_sha256: sha(&self.worker),
            pair: &self.pair,
            parent: &self.parent,
            candidate: &self.candidate,
        }
    }
}
fn inputs(suffix: &str) -> Inputs {
    #[derive(Serialize)]
    struct Row {
        request_id: String,
        input_q24: Vec<i64>,
    }
    #[derive(Serialize)]
    struct Panel {
        panel: &'static str,
        request_ids: Vec<String>,
    }
    #[derive(Serialize)]
    struct Worker {
        profile: &'static str,
        pair_contract_sha256: Hash,
        panels: [Panel; 2],
    }
    let future = format!("future-{suffix}");
    let retention = format!("retention-{suffix}");
    let base = fixture_inputs("unsigned-gain");
    let parsed: serde_json::Value = serde_json::from_slice(&base.pair).unwrap();
    let input = |index: usize| -> Vec<i64> {
        parsed["rows"][index]["input_q24"]
            .as_array()
            .unwrap()
            .iter()
            .map(|value| value.as_i64().unwrap())
            .collect()
    };
    let rows = vec![
        Row {
            request_id: future.clone(),
            input_q24: input(0),
        },
        Row {
            request_id: retention.clone(),
            input_q24: input(1),
        },
    ];
    let pair_text = String::from_utf8(base.pair).unwrap();
    let pair = format!(
        "{}{}{}",
        &pair_text[..pair_text.rfind("\"rows\":").unwrap() + 7],
        serde_json::to_string(&rows).unwrap(),
        "}"
    )
    .into_bytes();
    let worker = canonical(&Worker {
        profile: "trnm-hepta-head-panel-input-v1",
        pair_contract_sha256: sha(&pair),
        panels: [
            Panel {
                panel: "future",
                request_ids: vec![future],
            },
            Panel {
                panel: "retention",
                request_ids: vec![retention],
            },
        ],
    })
    .unwrap();
    Inputs {
        worker,
        pair,
        parent: base.parent,
        candidate: base.candidate,
    }
}
fn settings() -> Settings {
    Settings::development_with_funded_service_contract_v1(
        Some(1),
        "native-public-evaluation-dev-v1",
        continuity_v1::PROFILE,
    )
    .unwrap()
}
fn configuration() -> NativeBudgetConfigV1 {
    let s = settings();
    NativeBudgetConfigV1 {
        network: s.network(),
        parameters: s.parameters(),
        genesis: s.genesis(),
        max_records: 32,
    }
}
fn public(i: u64) -> Hash {
    development_public(i).unwrap()
}
fn open_node(path: &Path) -> Node {
    Node::open_with_authenticated_state(path, settings(), 1).unwrap()
}
fn signed_reserve(
    terms: &FundedServiceContractV1,
    task: Hash,
    reservation_sequence: u64,
) -> Vec<u8> {
    let s = settings();
    let mut tx = Envelope {
        network: s.network(),
        sender: public(0),
        nonce: reservation_sequence,
        expiry: 2000,
        fee_limit: 1_000_000,
        tag: 2,
        payload: FundedServiceReservationV1 {
            task,
            contract: terms.clone(),
        }
        .encode()
        .unwrap(),
        signature: [0; 64],
    };
    let key =
        signing_key_from_hex(&hex::encode(hash(b"DEV-ONLY-KEY", &[&0u64.to_le_bytes()]))).unwrap();
    tx.signature = hex::decode(sign_hex(&key, &tx.signing_digest().unwrap()))
        .unwrap()
        .try_into()
        .unwrap();
    tx.encode().unwrap()
}
fn terms() -> FundedServiceContractV1 {
    FundedServiceContractV1 {
        request: [81; 32],
        provider: public(1),
        model: [82; 32],
        input: [83; 32],
        output_spec: [84; 32],
        qualified_work: [85; 32],
        evaluation_protocol: [86; 32],
        fee_schedule: [87; 32],
        dispute_policy: [88; 32],
        arbitrator: public(2),
        budget: 2000,
        delivery_deadline: 12,
        dispute_deadline: 24,
    }
}
fn reserve_chain(
    node: &mut Node,
    target: &HeadTarget,
    input: &Inputs,
    reservation_sequence: u64,
    operation: Hash,
    claim: Hash,
    parent: Hash,
) -> (FundedServiceContractV1, NativeTaskOperationBindingV2, Hash) {
    let mut terms = terms();
    target.bind_contract(&input.borrowed(), &mut terms).unwrap();
    let s = settings();
    let task = terms.task_id(s.network(), s.parameters(), public(0), reservation_sequence);
    let b = NativeTaskOperationBindingV2 {
        claim,
        task,
        contract_digest: terms.digest(s.network(), s.parameters(), public(0)),
        operation,
        beneficiary: public(1),
        target_scope: terms.evaluation_protocol,
        resource_cap: NativeBudgetResourcesV1::Evaluation {
            evaluation_cpu_ns: 1_000_000_000,
            evaluated_examples: 2,
        },
    };
    let timestamp = 1 + 10 * (node.parent_height(parent).unwrap() + 1);
    let packet = node
        .make_consensus_maintenance(
            parent,
            vec![signed_reserve(&terms, task, reservation_sequence)],
            public(3),
            timestamp,
            4096,
        )
        .unwrap();
    let block = node.admit(&packet, 100_000).unwrap();
    node.activate(block).unwrap();
    (terms, b, block)
}
struct Scenario {
    node: Node,
    operations: NativeTaskOperationStoreV2,
    target: HeadTarget,
    terms: FundedServiceContractV1,
    binding: NativeTaskOperationBindingV2,
    input: Inputs,
    block: Hash,
}
fn scenario(root: &Path) -> Scenario {
    let mut node = open_node(&root.join("node"));
    let operations =
        NativeTaskOperationStoreV2::open(&root.join("operation.sqlite"), configuration()).unwrap();
    let target = HeadTarget::create(&root.join("target"), configuration()).unwrap();
    let input = inputs("one");
    let (terms, binding, block) = reserve_chain(
        &mut node,
        &target,
        &input,
        1,
        [32; 32],
        [31; 32],
        settings().genesis(),
    );
    Scenario {
        node,
        operations,
        target,
        terms,
        binding,
        input,
        block,
    }
}
fn assert_unsettled(s: &Scenario) {
    let snap = s.operations.snapshot(s.binding.claim).unwrap();
    assert!(snap.begun.is_some());
    assert!(snap.costs.is_none());
    assert!(snap.completion.is_none());
    assert!(snap.delivery.is_none());
    assert!(snap.payment.is_none());
    assert_eq!(snap.reserved.remaining, 2000);
    assert_eq!(snap.reserved.output, None);
}
fn error_contains<T>(r: Result<T>, reason: &str) {
    match r {
        Err(e) => assert!(e.to_string().contains(reason), "{e}"),
        Ok(_) => panic!("expected {reason}"),
    }
}
fn copy_tree(from: &Path, to: &Path) {
    fs::create_dir(to).unwrap();
    for entry in fs::read_dir(from).unwrap() {
        let e = entry.unwrap();
        let t = e.file_type().unwrap();
        assert!(!t.is_symlink());
        if t.is_dir() {
            copy_tree(&e.path(), &to.join(e.file_name()));
        } else {
            fs::copy(e.path(), to.join(e.file_name())).unwrap();
        }
    }
}
fn store_bytes(root: &Path) -> Vec<u8> {
    fs::read(root.join("target/target.sqlite")).unwrap()
}

#[test]
fn real_node_dispatch_calls_native_worker_once_and_keeps_m12_unsettled() {
    let temp = TempDir::new().unwrap();
    let mut s = scenario(temp.path());
    let before = calls();
    let fresh = s
        .target
        .execute(
            &mut s.node,
            &mut s.operations,
            &s.binding,
            &s.terms,
            &s.input.borrowed(),
        )
        .unwrap();
    match fresh {
        TargetExecution::Fresh {
            prediction,
            checkpoint,
        } => {
            assert_eq!(checkpoint.sequence, 3);
            let value = serde_json::to_value(prediction).unwrap();
            assert_eq!(value["rows"][0]["parent_action_id"], "fresh-grade-b");
            assert_eq!(value["rows"][0]["candidate_action_id"], "fresh-grade-a");
            for key in ["useful", "authorized", "settlement", "reward"] {
                assert!(value.get(key).is_none());
            }
        }
        TargetExecution::Historical(_) => panic!("first dispatch was not fresh"),
    }
    assert_eq!(calls(), before + 1);
    assert_unsettled(&s);
    let checkpoint = s.target.checkpoint().unwrap();
    for _ in 0..3 {
        let replay = s
            .target
            .execute(
                &mut s.node,
                &mut s.operations,
                &s.binding,
                &s.terms,
                &s.input.borrowed(),
            )
            .unwrap();
        match replay {
            TargetExecution::Historical(h) => assert_eq!(h.phase, "complete"),
            _ => panic!("re-executed"),
        }
    }
    assert_eq!(calls(), before + 1);
    assert_eq!(s.target.checkpoint().unwrap(), checkpoint);
}
#[test]
fn cold_reopen_reconciles_opaque_bytes_without_worker_or_fresh_prediction() {
    let temp = TempDir::new().unwrap();
    let root = temp.path();
    let mut s = scenario(root);
    s.target
        .execute(
            &mut s.node,
            &mut s.operations,
            &s.binding,
            &s.terms,
            &s.input.borrowed(),
        )
        .unwrap();
    let id = s.target.target_id();
    let checkpoint = s.target.checkpoint().unwrap();
    let before = calls();
    let binding = s.binding.clone();
    let terms = s.terms.clone();
    drop(s);
    let mut node = open_node(&root.join("node"));
    let mut operations =
        NativeTaskOperationStoreV2::open(&root.join("operation.sqlite"), configuration()).unwrap();
    let mut target = HeadTarget::open_existing(&root.join("target"), configuration(), id).unwrap();
    match target
        .execute(
            &mut node,
            &mut operations,
            &binding,
            &terms,
            &inputs("one").borrowed(),
        )
        .unwrap()
    {
        TargetExecution::Historical(h) => {
            assert_eq!(h.phase, "complete");
            let bytes = h.prediction_bytes.unwrap();
            assert_eq!(h.prediction_sha256, Some(sha(&bytes)));
            assert_eq!(h.checkpoint, checkpoint);
        }
        _ => panic!("cold reopen manufactured a fresh computation"),
    }
    assert_eq!(calls(), before);
}
#[test]
fn restoring_only_node_and_m12_leaves_target_fence_intact() {
    let temp = TempDir::new().unwrap();
    let root = temp.path();
    let mut s = scenario(root);
    s.operations
        .reserve(&mut s.node, s.binding.clone())
        .unwrap();
    let binding = s.binding.clone();
    let terms = s.terms.clone();
    let id = s.target.target_id();
    drop(s);
    copy_tree(&root.join("node"), &root.join("before-node"));
    fs::copy(
        root.join("operation.sqlite"),
        root.join("before-operation.sqlite"),
    )
    .unwrap();
    let mut node = open_node(&root.join("node"));
    let mut operations =
        NativeTaskOperationStoreV2::open(&root.join("operation.sqlite"), configuration()).unwrap();
    let mut target = HeadTarget::open_existing(&root.join("target"), configuration(), id).unwrap();
    let before = calls();
    target
        .execute(
            &mut node,
            &mut operations,
            &binding,
            &terms,
            &inputs("one").borrowed(),
        )
        .unwrap();
    let checkpoint = target.checkpoint().unwrap();
    drop(target);
    drop(operations);
    drop(node);
    let preserved_target = store_bytes(root);
    fs::rename(root.join("node"), root.join("after-node")).unwrap();
    fs::rename(
        root.join("operation.sqlite"),
        root.join("after-operation.sqlite"),
    )
    .unwrap();
    for suffix in ["-wal", "-shm", "-journal"] {
        assert!(!root.join(format!("operation.sqlite{suffix}")).exists());
    }
    copy_tree(&root.join("before-node"), &root.join("node"));
    fs::copy(
        root.join("before-operation.sqlite"),
        root.join("operation.sqlite"),
    )
    .unwrap();
    assert_eq!(store_bytes(root), preserved_target);
    let mut node = open_node(&root.join("node"));
    let mut operations =
        NativeTaskOperationStoreV2::open(&root.join("operation.sqlite"), configuration()).unwrap();
    assert!(operations.snapshot(binding.claim).unwrap().begun.is_none());
    let mut target = HeadTarget::open_existing(&root.join("target"), configuration(), id).unwrap();
    match target
        .execute(
            &mut node,
            &mut operations,
            &binding,
            &terms,
            &inputs("one").borrowed(),
        )
        .unwrap()
    {
        TargetExecution::Historical(h) => assert_eq!(h.phase, "complete"),
        _ => panic!("restored journals re-dispatched target"),
    }
    assert_eq!(calls(), before + 1);
    assert_eq!(target.checkpoint().unwrap(), checkpoint);
    assert!(operations.snapshot(binding.claim).unwrap().begun.is_none());
    // The restored native journals really would report New if called directly.
    // The preserved target refused before consulting or consuming that gate.
    assert_eq!(
        operations.begin(&mut node, binding.claim).unwrap(),
        NativeBudgetReplayV1::New
    );
}
#[test]
fn task_claim_operation_and_exact_worker_reuse_refuse_before_another_dispatch() {
    let temp = TempDir::new().unwrap();
    let mut s = scenario(temp.path());
    s.target
        .execute(
            &mut s.node,
            &mut s.operations,
            &s.binding,
            &s.terms,
            &s.input.borrowed(),
        )
        .unwrap();
    let before = calls();
    let checkpoint = s.target.checkpoint().unwrap();
    let mut changed = s.binding.clone();
    changed.claim = [44; 32];
    error_contains(
        s.target.execute(
            &mut s.node,
            &mut s.operations,
            &changed,
            &s.terms,
            &s.input.borrowed(),
        ),
        "HEAD_TARGET_REPLAY_BINDING",
    );
    let mut changed = s.binding.clone();
    changed.operation = [45; 32];
    error_contains(
        s.target.execute(
            &mut s.node,
            &mut s.operations,
            &changed,
            &s.terms,
            &s.input.borrowed(),
        ),
        "HEAD_TARGET_TASK_CLAIM_OR_REQUEST_REUSE",
    );
    let (terms, binding, _) = reserve_chain(
        &mut s.node,
        &s.target,
        &s.input,
        2,
        [46; 32],
        [47; 32],
        s.block,
    );
    error_contains(
        s.target.execute(
            &mut s.node,
            &mut s.operations,
            &binding,
            &terms,
            &s.input.borrowed(),
        ),
        "HEAD_TARGET_TASK_CLAIM_OR_REQUEST_REUSE",
    );
    assert_eq!(calls(), before);
    assert_eq!(s.target.checkpoint().unwrap(), checkpoint);
}
#[test]
fn full_signed_contract_mismatch_and_missing_native_task_do_not_execute() {
    let temp = TempDir::new().unwrap();
    let mut s = scenario(temp.path());
    let before = calls();
    // This changes a field not exported in the compact native observation.
    // Full contract digest re-observation must nevertheless reject it.
    s.terms.fee_schedule = [61; 32];
    error_contains(
        s.target.execute(
            &mut s.node,
            &mut s.operations,
            &s.binding,
            &s.terms,
            &s.input.borrowed(),
        ),
        "HEAD_TARGET_CURRENT_CONTRACT",
    );
    assert_eq!(calls(), before);
    assert_eq!(
        s.target.observe(s.binding.operation, None).unwrap().phase,
        "intent_unresolved"
    );
    assert!(s
        .operations
        .snapshot(s.binding.claim)
        .unwrap()
        .begun
        .is_none());
    let temp2 = TempDir::new().unwrap();
    let mut s = scenario(temp2.path());
    s.binding.task = [62; 32];
    s.binding.contract_digest = [63; 32];
    assert!(s
        .target
        .execute(
            &mut s.node,
            &mut s.operations,
            &s.binding,
            &s.terms,
            &s.input.borrowed()
        )
        .is_err());
    assert_eq!(calls(), before);
    assert_eq!(
        s.target.observe(s.binding.operation, None).unwrap().phase,
        "intent_unresolved"
    );
}
#[test]
fn input_scope_cap_and_foreign_target_cannot_be_rebound() {
    let temp = TempDir::new().unwrap();
    let mut s = scenario(temp.path());
    let before = calls();
    let c = s.target.checkpoint().unwrap();
    let mut b = s.binding.clone();
    b.target_scope = [70; 32];
    error_contains(
        s.target.execute(
            &mut s.node,
            &mut s.operations,
            &b,
            &s.terms,
            &s.input.borrowed(),
        ),
        "HEAD_TARGET_CONTRACT_INPUT",
    );
    let mut b = s.binding.clone();
    b.resource_cap = NativeBudgetResourcesV1::Evaluation {
        evaluation_cpu_ns: 1,
        evaluated_examples: 1,
    };
    error_contains(
        s.target.execute(
            &mut s.node,
            &mut s.operations,
            &b,
            &s.terms,
            &s.input.borrowed(),
        ),
        "HEAD_TARGET_DECLARED_RESOURCE_CAP",
    );
    let mut other = HeadTarget::create(&temp.path().join("other-target"), configuration()).unwrap();
    error_contains(
        other.execute(
            &mut s.node,
            &mut s.operations,
            &s.binding,
            &s.terms,
            &s.input.borrowed(),
        ),
        "HEAD_TARGET_CONTRACT_INPUT",
    );
    let mut wrong = s.input.borrowed();
    wrong.worker_sha256 = [71; 32];
    error_contains(
        s.target
            .execute(&mut s.node, &mut s.operations, &s.binding, &s.terms, &wrong),
        "HEAD_TARGET_INPUT",
    );
    assert_eq!(calls(), before);
    assert_eq!(s.target.checkpoint().unwrap(), c);
}
#[test]
fn malformed_native_candidate_is_retained_as_refusal_and_never_retried() {
    let temp = TempDir::new().unwrap();
    let root = temp.path();
    let mut node = open_node(&root.join("node"));
    let mut operations =
        NativeTaskOperationStoreV2::open(&root.join("operation.sqlite"), configuration()).unwrap();
    let mut target = HeadTarget::create(&root.join("target"), configuration()).unwrap();
    let mut input = inputs("bad");
    input.candidate = b"{}".to_vec();
    let (terms, binding, _) = reserve_chain(
        &mut node,
        &target,
        &input,
        1,
        [80; 32],
        [81; 32],
        settings().genesis(),
    );
    let before = calls();
    assert!(target
        .execute(
            &mut node,
            &mut operations,
            &binding,
            &terms,
            &input.borrowed()
        )
        .is_err());
    let observed = target.observe(binding.operation, None).unwrap();
    assert_eq!(observed.phase, "refused");
    assert!(observed.refusal_sha256.is_some());
    assert!(observed.prediction_bytes.is_none());
    match target
        .execute(
            &mut node,
            &mut operations,
            &binding,
            &terms,
            &input.borrowed(),
        )
        .unwrap()
    {
        TargetExecution::Historical(h) => assert_eq!(h.phase, "refused"),
        _ => panic!("retried refused native input"),
    }
    assert_eq!(calls(), before + 1);
    assert!(operations.snapshot(binding.claim).unwrap().costs.is_none());
}
#[test]
fn schema_roots_configuration_and_checkpoint_corruption_are_rejected() {
    let temp = TempDir::new().unwrap();
    let root = temp.path();
    let mut s = scenario(root);
    let id = s.target.target_id();
    let empty = s.target.checkpoint().unwrap();
    s.target
        .execute(
            &mut s.node,
            &mut s.operations,
            &s.binding,
            &s.terms,
            &s.input.borrowed(),
        )
        .unwrap();
    let current = s.target.checkpoint().unwrap();
    assert!(s.target.observe(s.binding.operation, Some(&empty)).is_ok());
    let mut future = current.clone();
    future.sequence += 1;
    error_contains(
        s.target.observe(s.binding.operation, Some(&future)),
        "HEAD_TARGET_CHECKPOINT_REWIND",
    );
    let mut wrong = current;
    wrong.root[0] ^= 1;
    error_contains(
        s.target.observe(s.binding.operation, Some(&wrong)),
        "HEAD_TARGET_CHECKPOINT_REWIND",
    );
    s.target
        .db
        .execute(
            "UPDATE head_target_meta SET root=?1",
            [[99u8; 32].as_slice()],
        )
        .unwrap();
    error_contains(s.target.checkpoint(), "HEAD_TARGET_HEAD");
    drop(s);
    assert!(HeadTarget::open_existing(&root.join("target"), configuration(), id).is_err());
    let other = TempDir::new().unwrap();
    let target = HeadTarget::create(&other.path().join("target"), configuration()).unwrap();
    let id = target.target_id();
    drop(target);
    assert!(HeadTarget::create(&other.path().join("target"), configuration()).is_err());
    let mut cfg = configuration();
    cfg.genesis = [100; 32];
    assert!(HeadTarget::open_existing(&other.path().join("target"), cfg, id).is_err());
    assert!(HeadTarget::open_existing(&other.path().join("missing"), configuration(), id).is_err());
    let db = Connection::open(other.path().join("target/target.sqlite")).unwrap();
    db.execute("CREATE TABLE unexpected(x BLOB)", []).unwrap();
    drop(db);
    assert!(HeadTarget::open_existing(&other.path().join("target"), configuration(), id).is_err());
}
#[cfg(unix)]
#[test]
fn private_root_and_sidecar_aliases_are_rejected() {
    use std::os::unix::fs::{symlink, PermissionsExt};
    let temp = TempDir::new().unwrap();
    let root = temp.path();
    let target = HeadTarget::create(&root.join("target"), configuration()).unwrap();
    let id = target.target_id();
    drop(target);
    symlink(root.join("target"), root.join("alias")).unwrap();
    assert!(HeadTarget::open_existing(&root.join("alias"), configuration(), id).is_err());
    fs::write(root.join("foreign"), b"x").unwrap();
    symlink(root.join("foreign"), root.join("target/target.sqlite-wal")).unwrap();
    assert!(HeadTarget::open_existing(&root.join("target"), configuration(), id).is_err());
    fs::remove_file(root.join("target/target.sqlite-wal")).unwrap();
    fs::set_permissions(root.join("target"), fs::Permissions::from_mode(0o755)).unwrap();
    assert!(HeadTarget::open_existing(&root.join("target"), configuration(), id).is_err());
}
#[test]
fn two_open_target_handles_still_share_the_same_once_fence() {
    let temp = TempDir::new().unwrap();
    let mut s = scenario(temp.path());
    let id = s.target.target_id();
    let mut second =
        HeadTarget::open_existing(&temp.path().join("target"), configuration(), id).unwrap();
    let before = calls();
    s.target
        .execute(
            &mut s.node,
            &mut s.operations,
            &s.binding,
            &s.terms,
            &s.input.borrowed(),
        )
        .unwrap();
    match second
        .execute(
            &mut s.node,
            &mut s.operations,
            &s.binding,
            &s.terms,
            &s.input.borrowed(),
        )
        .unwrap()
    {
        TargetExecution::Historical(h) => assert_eq!(h.phase, "complete"),
        _ => panic!("second target handle re-executed"),
    }
    assert_eq!(calls(), before + 1);
    assert_eq!(s.target.checkpoint().unwrap(), second.checkpoint().unwrap());
}
#[test]
#[ignore = "child-only entry invoked in fresh processes by every_durable_boundary_survives_process_exit"]
fn child_exit_after_durable_boundary() {
    let root = PathBuf::from(
        std::env::var("TRNM_HEAD_TARGET_CHILD_ROOT").expect("parent supplies owned root"),
    );
    let mut s = scenario(&root);
    let record = serde_json::json!({"target_id":s.target.target_id(),"terms":s.terms,
        "binding_hex":hex::encode(s.binding.encode().unwrap())});
    fs::write(
        root.join("child-bindings.json"),
        serde_json::to_vec(&record).unwrap(),
    )
    .unwrap();
    s.target
        .execute(
            &mut s.node,
            &mut s.operations,
            &s.binding,
            &s.terms,
            &s.input.borrowed(),
        )
        .unwrap();
    panic!("controlled child boundary did not exit")
}
#[test]
fn every_durable_boundary_survives_process_exit() {
    for phase in ["intent", "node_begin", "running", "computed", "complete"] {
        let temp = TempDir::new().unwrap();
        let root = temp.path();
        let child = Command::new(std::env::current_exe().unwrap())
            .args([
                "--ignored",
                "--exact",
                "hepta_head_target::tests::child_exit_after_durable_boundary",
                "--nocapture",
            ])
            .env("TRNM_HEAD_TARGET_CHILD_ROOT", root)
            .env("TRNM_HEAD_TARGET_CHILD_EXIT_PHASE", phase)
            .output()
            .unwrap();
        assert_eq!(
            child.status.code(),
            Some(77),
            "phase={phase} stderr={}",
            String::from_utf8_lossy(&child.stderr)
        );
        let stderr = String::from_utf8(child.stderr).unwrap();
        eprintln!("controlled child phase={phase} exit=77 original stderr:\n{stderr}");
        let expected_calls = u64::from(matches!(phase, "computed" | "complete"));
        assert!(stderr.contains(&format!("actual_worker_entries={expected_calls}")));
        let record: serde_json::Value =
            serde_json::from_slice(&fs::read(root.join("child-bindings.json")).unwrap()).unwrap();
        let id: Hash = serde_json::from_value(record["target_id"].clone()).unwrap();
        let terms: FundedServiceContractV1 =
            serde_json::from_value(record["terms"].clone()).unwrap();
        let binding = NativeTaskOperationBindingV2::decode(
            &hex::decode(record["binding_hex"].as_str().unwrap()).unwrap(),
        )
        .unwrap();
        let mut node = open_node(&root.join("node"));
        let mut operations =
            NativeTaskOperationStoreV2::open(&root.join("operation.sqlite"), configuration())
                .unwrap();
        let mut target =
            HeadTarget::open_existing(&root.join("target"), configuration(), id).unwrap();
        let before = calls();
        let checkpoint = target.checkpoint().unwrap();
        match target
            .execute(
                &mut node,
                &mut operations,
                &binding,
                &terms,
                &inputs("one").borrowed(),
            )
            .unwrap()
        {
            TargetExecution::Historical(h) => assert_eq!(
                h.phase,
                match phase {
                    "intent" | "node_begin" => "intent_unresolved",
                    "running" | "computed" => "running_unresolved",
                    _ => "complete",
                }
            ),
            _ => panic!("process recovery re-executed phase {phase}"),
        }
        assert_eq!(calls(), before);
        assert_eq!(target.checkpoint().unwrap(), checkpoint);
        if phase != "intent" {
            assert!(operations.snapshot(binding.claim).unwrap().begun.is_some());
        }
    }
}

#[test]
fn concurrent_intents_reserve_only_one_local_attempt() {
    use std::sync::{Arc, Barrier};
    let temp = TempDir::new().unwrap();
    let s = scenario(temp.path());
    let id = s.target.target_id();
    let root = temp.path().join("target");
    let barrier = Arc::new(Barrier::new(2));
    let handles: Vec<_> = (0..2)
        .map(|_| {
            let root = root.clone();
            let barrier = barrier.clone();
            let binding = s.binding.clone();
            let terms = s.terms.clone();
            std::thread::spawn(move || {
                let mut target = HeadTarget::open_existing(&root, configuration(), id).unwrap();
                let data = inputs("one");
                let (identity, rows) = data.borrowed().identity().unwrap();
                barrier.wait();
                target.retain_intent(&binding, &terms, identity, rows)
            })
        })
        .collect();
    let values: Vec<_> = handles.into_iter().map(|h| h.join().unwrap()).collect();
    assert_eq!(values.iter().filter(|r| matches!(r, Ok(true))).count(), 1);
    assert_eq!(s.target.checkpoint().unwrap().sequence, 1);
    assert_eq!(
        s.target.observe(s.binding.operation, None).unwrap().phase,
        "intent_unresolved"
    );
    assert_eq!(calls(), 0);
}
