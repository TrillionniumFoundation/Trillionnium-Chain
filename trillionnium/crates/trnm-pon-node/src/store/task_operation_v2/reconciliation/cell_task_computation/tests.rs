//! Authored offline correctness controls. No remote worker, useful-work reward,
//! pressure workload or previously consumed scientific evaluation is involved.
use super::*;
use crate::cell_native_v1::{self as cell, OwnerAdmission};
use crate::{development_public, Settings};
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_mvcc_fee::continuity_v1;
use trnm_protocol::funded_service_task_v1::FundedServiceReservationV1;
use trnm_service_settlement::native_budget::task_operation_v2::NativeTaskCostBreakdownV2;
use trnm_service_settlement::native_budget::{
    NativeBudgetReplayV1, NativeBudgetResourcesV1, NativeResourceOutcomeV1,
};

fn authored_owner() -> OwnerAdmission {
    let fixture: Value = serde_json::from_slice(include_bytes!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/tests/data/cell_native_v1_oracle.json"
    )))
    .unwrap();
    serde_json::from_value(
        fixture["cases"]
            .as_array()
            .unwrap()
            .iter()
            .find(|case| case["name"] == "tool_proposal")
            .unwrap()["admission"]
            .clone(),
    )
    .unwrap()
}

fn live_owner() -> OwnerAdmission {
    let mut owner = authored_owner();
    owner.issued_at_unix_seconds = 0;
    owner.deadline_unix_seconds = u64::MAX;
    owner
}

fn resources() -> NativeBudgetResourcesV1 {
    NativeBudgetResourcesV1::Contribution {
        training_cpu_ns: 10,
        parameter_bytes: 10,
    }
}

fn configuration(node: &Node) -> NativeBudgetConfigV1 {
    NativeBudgetConfigV1 {
        network: node.settings().network(),
        parameters: node.settings().parameters(),
        genesis: node.settings().genesis(),
        max_records: 32,
    }
}

fn signed(settings: &Settings, nonce: u64, reservation: FundedServiceReservationV1) -> Vec<u8> {
    let mut tx = Envelope {
        network: settings.network(),
        sender: development_public(0).unwrap(),
        nonce,
        expiry: 2_000,
        fee_limit: 1_000_000,
        tag: 2,
        payload: reservation.encode().unwrap(),
        signature: [0; 64],
    };
    let key =
        signing_key_from_hex(&hex::encode(hash(b"DEV-ONLY-KEY", &[&0_u64.to_le_bytes()]))).unwrap();
    tx.signature = hex::decode(sign_hex(&key, &tx.signing_digest().unwrap()))
        .unwrap()
        .try_into()
        .unwrap();
    tx.encode().unwrap()
}

fn mine_at(node: &mut Node, parent: Hash, transactions: Vec<Vec<u8>>, beneficiary: Hash) -> Hash {
    let timestamp = 1 + 10 * (node.parent_height(parent).unwrap() + 1);
    let packet = node
        .make_consensus_maintenance(parent, transactions, beneficiary, timestamp, 4096)
        .unwrap();
    let id = node.admit(&packet, 100_000).unwrap();
    node.activate(id).unwrap();
    id
}

fn mine(node: &mut Node, transactions: Vec<Vec<u8>>) -> Hash {
    let parent = node.active().unwrap().0;
    mine_at(node, parent, transactions, development_public(3).unwrap())
}

struct Fixture {
    directory: tempfile::TempDir,
    node: Node,
    journal: NativeTaskOperationStoreV2,
    bindings: Vec<NativeTaskOperationBindingV2>,
    owners: Vec<Vec<u8>>,
}

impl Fixture {
    fn new(
        authenticated: bool,
        owners: Vec<OwnerAdmission>,
        reconcile: bool,
        mut alter_terms: impl FnMut(usize, &mut FundedServiceContractV1),
    ) -> Self {
        let directory = tempfile::tempdir().unwrap();
        let settings = Settings::development_with_funded_service_contract_v1(
            Some(1),
            "native-public-evaluation-dev-v1",
            continuity_v1::PROFILE,
        )
        .unwrap();
        let node_path = directory.path().join("node");
        let mut node = if authenticated {
            Node::open_with_authenticated_state(&node_path, settings.clone(), 1)
        } else {
            Node::open(&node_path, settings.clone(), 1)
        }
        .unwrap();
        let mut transactions = Vec::new();
        let mut bindings = Vec::new();
        let mut raw_owners = Vec::new();
        for (index, owner) in owners.iter().enumerate() {
            let raw = cell::canonical(owner).unwrap();
            let frozen = task_binding_dev_v1::owner_commitments(&raw).unwrap();
            let mut terms = FundedServiceContractV1 {
                request: frozen.request(),
                provider: development_public(1).unwrap(),
                model: frozen.model(),
                input: frozen.input(),
                output_spec: frozen.output_spec(),
                qualified_work: frozen.qualified_work(),
                evaluation_protocol: frozen.evaluation_protocol(),
                fee_schedule: [86; 32],
                dispute_policy: [87; 32],
                arbitrator: development_public(2).unwrap(),
                budget: 2_000,
                delivery_deadline: 12,
                dispute_deadline: 24,
            };
            alter_terms(index, &mut terms);
            let nonce = index as u64 + 1;
            let task = terms.task_id(
                settings.network(),
                settings.parameters(),
                development_public(0).unwrap(),
                nonce,
            );
            bindings.push(NativeTaskOperationBindingV2 {
                claim: [31 + index as u8; 32],
                task,
                contract_digest: terms.digest(
                    settings.network(),
                    settings.parameters(),
                    development_public(0).unwrap(),
                ),
                operation: [61 + index as u8; 32],
                beneficiary: terms.provider,
                target_scope: frozen.evaluation_protocol(),
                resource_cap: resources(),
            });
            transactions.push(signed(
                &settings,
                nonce,
                FundedServiceReservationV1 {
                    task,
                    contract: terms,
                },
            ));
            raw_owners.push(raw);
        }
        mine(&mut node, transactions);
        let mut journal = NativeTaskOperationStoreV2::open(
            &directory.path().join("journal.sqlite"),
            configuration(&node),
        )
        .unwrap();
        for binding in &bindings {
            assert_eq!(
                journal.reserve(&mut node, binding.clone()).unwrap(),
                NativeBudgetReplayV1::New
            );
            assert_eq!(
                journal.begin(&mut node, binding.claim).unwrap(),
                NativeBudgetReplayV1::New
            );
        }
        if reconcile {
            for binding in &bindings {
                node.reconcile_native_task_operation_v2(&journal, binding.claim, 1)
                    .unwrap();
            }
        }
        Self {
            directory,
            node,
            journal,
            bindings,
            owners: raw_owners,
        }
    }

    fn expected(&self, index: usize) -> ExpectedCellTask {
        self.node
            .native_cell_task_expected_dev_v1(
                &self.journal,
                &self.bindings[index],
                &self.owners[index],
            )
            .unwrap()
    }
    fn observe(
        &self,
        index: usize,
        claim: &[u8],
    ) -> Result<NativeCellTaskComputationObservationV1> {
        self.node.observe_native_cell_task_computation_dev_v1(
            &self.journal,
            &self.bindings[index],
            &self.owners[index],
            claim,
        )
    }
}

#[track_caller]
fn refusal<T>(result: Result<T>, expected: &str) {
    match result {
        Ok(_) => panic!("unexpected acceptance; expected {expected}"),
        Err(error) => assert!(
            error.to_string().contains(expected),
            "expected {expected}, got {error}"
        ),
    }
}

#[test]
fn prior_commitments_and_native_context_match_independent_golden_vectors() {
    let golden: Value = serde_json::from_slice(include_bytes!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/tests/data/native_cell_task_computation_dev_v1.json"
    )))
    .unwrap();
    let raw = cell::canonical(&authored_owner()).unwrap();
    let commitments = task_binding_dev_v1::owner_commitments(&raw).unwrap();
    for (key, bytes) in [
        ("request", commitments.request()),
        ("model", commitments.model()),
        ("input", commitments.input()),
        ("output_spec", commitments.output_spec()),
        ("qualified_work", commitments.qualified_work()),
        ("evaluation_protocol", commitments.evaluation_protocol()),
    ] {
        assert_eq!(hex::encode(bytes), golden["commitments"][key]);
    }
    let binding = NativeTaskOperationBindingV2::decode(
        &hex::decode(golden["context"]["binding_hex"].as_str().unwrap()).unwrap(),
    )
    .unwrap();
    let pin = Pin {
        schema: super::super::super::SCHEMA.into(),
        task: binding.task,
        contract_digest: binding.contract_digest,
        payer: [12; 32],
        provider: binding.beneficiary,
        amount: 2_000,
        source: serde_json::from_value(golden["context"]["original_reservation"].clone()).unwrap(),
        version: 2,
        binding: Some(binding.encode().unwrap()),
        started_at: Some(
            serde_json::from_value(golden["context"]["original_begin"].clone()).unwrap(),
        ),
        delivery: None,
    };
    assert_eq!(
        hex::encode(context_digest(&binding, &pin).unwrap()),
        golden["native_context"]
    );
    // These vectors are encoding tests, not producer-selectable Node contexts.
    let mut other_network = pin.clone();
    other_network.source.network[0] ^= 1;
    assert_ne!(
        context_digest(&binding, &other_network).unwrap(),
        context_digest(&binding, &pin).unwrap()
    );
}

#[test]
fn computed_task_observation_is_read_only_on_both_backends() {
    for authenticated in [false, true] {
        let fixture = Fixture::new(authenticated, vec![live_owner()], true, |_, _| {});
        let before_state = fixture
            .node
            .state_at(fixture.node.active().unwrap().0)
            .unwrap();
        let before_writes = fixture.node.db.total_changes();
        let before_pins = fixture.node.native_task_operation_pins_v1().unwrap();
        let before_checkpoint = fixture.journal.checkpoint().unwrap();
        let before_snapshot = fixture.journal.snapshot(fixture.bindings[0].claim).unwrap();
        let expected = fixture.expected(0);
        let claim = cell::prove_reference(&expected, 1).unwrap();
        for _ in 0..2 {
            let observed = fixture.observe(0, &claim).unwrap();
            let report = observed.observation();
            assert_eq!(report["computed"]["computed_live"], true);
            assert_eq!(report["computed"]["full_w1_proofs_verified"], 5);
            assert_eq!(report["cell_contract"], hex::encode(expected.contract_id()));
            assert_eq!(observed.computed().output(), &report["computed"]["output"]);
            for key in [
                "actual_worker_execution_verified",
                "independent_work_verified",
                "source_provenance_verified",
                "runtime_attestation_verified",
                "physical_costs_verified",
                "independent_evaluation_verified",
                "current_key_revocation_verified",
                "current_consumer_authorization_verified",
                "operation_consumed_by_this_observation",
                "cost_recorded",
                "completion_recorded",
                "authorizes_native_payment",
                "final_use_granted",
                "atomic_external_final_use",
                "actual_consumer_use_verified",
                "learning_improvement_bonus",
                "consensus_weight_eligible",
                "production_activation",
            ] {
                assert_eq!(report[key], false, "{key}");
            }
            assert_eq!(report["chainwork_awarded"], 0);
        }
        assert_eq!(fixture.node.db.total_changes(), before_writes);
        assert_eq!(
            fixture.node.native_task_operation_pins_v1().unwrap(),
            before_pins
        );
        assert_eq!(fixture.journal.checkpoint().unwrap(), before_checkpoint);
        assert_eq!(
            fixture.journal.snapshot(fixture.bindings[0].claim).unwrap(),
            before_snapshot
        );
        assert_eq!(
            fixture
                .node
                .state_at(fixture.node.active().unwrap().0)
                .unwrap(),
            before_state
        );
    }
}

#[test]
fn same_input_other_task_and_unbound_claim_do_not_cross_namespaces() {
    let fixture = Fixture::new(false, vec![live_owner(), live_owner()], true, |_, _| {});
    let first = fixture.expected(0);
    let second = fixture.expected(1);
    assert_ne!(first.contract_id(), second.contract_id());
    let a = cell::prove_reference(&first, 1).unwrap();
    refusal(fixture.observe(1, &a), "CELL_EXPECTED_CONTRACT");
    let b = cell::prove_reference(&second, 1).unwrap();
    assert_ne!(a, b);
    let output_a = fixture.observe(0, &a).unwrap();
    let output_b = fixture.observe(1, &b).unwrap();
    // Equal arithmetic results do not become independent work or useful gain.
    assert_eq!(output_a.computed().output(), output_b.computed().output());
    assert_eq!(
        output_a.computed().after_model(),
        output_b.computed().after_model()
    );
    let unbound = fixture
        .node
        .cell_expected_from_owner(
            fixture.node.active().unwrap().0,
            &fixture.owners[0],
            first.owner_admission_sha256(),
        )
        .unwrap();
    let original = cell::prove_reference(&unbound, 1).unwrap();
    assert_eq!(
        serde_json::from_slice::<Value>(&original).unwrap()["schema"],
        cell::CLAIM_SCHEMA
    );
    cell::verify_historical(&unbound, &original).unwrap();
    refusal(fixture.observe(0, &original), "CELL_CLAIM_PROFILE");
    refusal(cell::verify_historical(&unbound, &a), "CELL_CLAIM_PROFILE");
}

#[test]
fn every_frozen_commitment_and_foreign_owner_are_checked_before_computation() {
    let fixture = Fixture::new(false, vec![live_owner(); 6], true, |index, terms| {
        let field = match index {
            0 => &mut terms.request,
            1 => &mut terms.model,
            2 => &mut terms.input,
            3 => &mut terms.output_spec,
            4 => &mut terms.qualified_work,
            _ => &mut terms.evaluation_protocol,
        };
        *field = [211; 32];
    });
    for index in 0..6 {
        refusal(
            fixture.node.native_cell_task_expected_dev_v1(
                &fixture.journal,
                &fixture.bindings[index],
                &fixture.owners[index],
            ),
            if index == 0 {
                "CELL_OWNER_ADMISSION_SHA256"
            } else {
                "CELL_TASK_FROZEN_COMMITMENTS"
            },
        );
    }
    let fixture = Fixture::new(false, vec![live_owner()], true, |_, _| {});
    let mut foreign = live_owner();
    foreign.inputs[0].label = (foreign.inputs[0].label + 1) % 3;
    refusal(
        fixture.node.native_cell_task_expected_dev_v1(
            &fixture.journal,
            &fixture.bindings[0],
            &cell::canonical(&foreign).unwrap(),
        ),
        "CELL_OWNER_ADMISSION_SHA256",
    );
    let mut other = fixture.bindings[0].clone();
    other.target_scope = [212; 32];
    refusal(
        fixture
            .node
            .native_cell_task_expected_dev_v1(&fixture.journal, &other, &fixture.owners[0]),
        "CELL_TASK_RECONCILIATION_REQUIRED",
    );
}

#[test]
fn canonical_inputs_and_actual_cell_relation_cannot_be_replaced_by_flags() {
    let fixture = Fixture::new(false, vec![live_owner()], true, |_, _| {});
    let expected = fixture.expected(0);
    let raw = cell::prove_reference(&expected, 1).unwrap();
    let observed = fixture.observe(0, &raw).unwrap();
    refusal(
        fixture.observe(0, &cell::canonical(observed.observation()).unwrap()),
        "CELL_INPUT_SCHEMA",
    );
    let mut wrong: Value = serde_json::from_slice(&raw).unwrap();
    wrong["after_state"]["sequence"] = json!(999);
    refusal(
        fixture.observe(0, &cell::canonical(&wrong).unwrap()),
        "CELL_AFTER_STATE_RELATION",
    );
    let mut noncanonical = fixture.owners[0].clone();
    noncanonical.push(b'\n');
    refusal(
        task_binding_dev_v1::owner_commitments(&noncanonical),
        "CELL_CANONICAL_BYTES",
    );
    let mut unknown: Value = serde_json::from_slice(&fixture.owners[0]).unwrap();
    unknown["parent"] = json!(hex::encode(fixture.node.active().unwrap().0));
    refusal(
        task_binding_dev_v1::owner_commitments(&cell::canonical(&unknown).unwrap()),
        "CELL_INPUT_SCHEMA",
    );
}

#[test]
fn expired_live_window_does_not_rewrite_historical_computation() {
    let mut expired = authored_owner();
    expired.issued_at_unix_seconds = 0;
    let fixture = Fixture::new(false, vec![expired], true, |_, _| {});
    let expected = fixture.expected(0);
    let raw = cell::prove_reference(&expected, 1).unwrap();
    cell::verify_historical(&expected, &raw).unwrap();
    refusal(fixture.observe(0, &raw), "CELL_LIVE_START_WINDOW");
}

#[test]
fn changed_parent_or_generation_never_rebinds_original_begin() {
    for authenticated in [false, true] {
        let mut fixture = Fixture::new(authenticated, vec![live_owner()], true, |_, _| {});
        let expected = fixture.expected(0);
        let original = fixture.node.active().unwrap();
        let original_pins = fixture.node.task_operation_pins_v1().unwrap();
        let original_begin = original_pins[&fixture.bindings[0].task]
            .started_at
            .clone()
            .unwrap();
        assert_eq!((original_begin.block, original_begin.generation), original);
        let raw = cell::prove_reference(&expected, 1).unwrap();
        let later = mine(&mut fixture.node, vec![]);
        let advanced = fixture.node.active().unwrap();
        assert_eq!(advanced.0, later);
        assert!(advanced.1 > original.1);
        cell::verify_historical(&expected, &raw).unwrap();
        refusal(
            fixture.observe(0, &raw),
            "CELL_TASK_ORIGINAL_BEGIN_NOT_CURRENT",
        );
        // Activation only selects strictly greater cumulative work. Requesting
        // the lighter original tip cannot roll back the real owner generation.
        assert_eq!(fixture.node.activate(original.0).unwrap(), later);
        assert_eq!(fixture.node.active().unwrap(), advanced);
        let equal_work = mine_at(
            &mut fixture.node,
            original.0,
            vec![],
            development_public(2).unwrap(),
        );
        assert_ne!(equal_work, later);
        assert_eq!(
            fixture.node.record(equal_work).unwrap().work,
            fixture.node.record(later).unwrap().work,
        );
        assert_eq!(fixture.node.active().unwrap(), advanced);
        let heavier = mine_at(
            &mut fixture.node,
            equal_work,
            vec![],
            development_public(2).unwrap(),
        );
        assert!(
            fixture.node.record(heavier).unwrap().work > fixture.node.record(later).unwrap().work
        );
        let reorganized = fixture.node.active().unwrap();
        assert_eq!(reorganized.0, heavier);
        assert!(reorganized.1 > advanced.1);
        assert_eq!(
            fixture.node.task_operation_pins_v1().unwrap(),
            original_pins
        );
        cell::verify_historical(&expected, &raw).unwrap();
        refusal(
            fixture.observe(0, &raw),
            "CELL_TASK_ORIGINAL_BEGIN_NOT_CURRENT",
        );
    }
}

#[test]
fn recovered_pending_cannot_supply_a_later_parent() {
    let mut fixture = Fixture::new(false, vec![live_owner()], false, |_, _| {});
    refusal(
        fixture.node.native_cell_task_expected_dev_v1(
            &fixture.journal,
            &fixture.bindings[0],
            &fixture.owners[0],
        ),
        "CELL_TASK_RECONCILIATION_REQUIRED",
    );
    let original = fixture.node.active().unwrap().0;
    let later = mine(&mut fixture.node, vec![]);
    let mut recovered = NativeTaskOperationStoreV2::open(
        &fixture.directory.path().join("recovered.sqlite"),
        configuration(&fixture.node),
    )
    .unwrap();
    let binding = &fixture.bindings[0];
    recovered
        .reserve(&mut fixture.node, binding.clone())
        .unwrap();
    assert_eq!(
        recovered.begin(&mut fixture.node, binding.claim).unwrap(),
        NativeBudgetReplayV1::Pending
    );
    let snapshot = recovered.snapshot(binding.claim).unwrap();
    assert_eq!(snapshot.begun.unwrap().contract.anchor.block, later);
    assert_eq!(
        fixture.node.task_operation_pins_v1().unwrap()[&binding.task]
            .started_at
            .as_ref()
            .unwrap()
            .block,
        original
    );
    fixture
        .node
        .reconcile_native_task_operation_v2(&recovered, binding.claim, 1)
        .unwrap();
    refusal(
        fixture
            .node
            .native_cell_task_expected_dev_v1(&recovered, binding, &fixture.owners[0]),
        "CELL_TASK_ORIGINAL_BEGIN_NOT_CURRENT",
    );
}

#[test]
fn foreign_m12_append_after_full_replay_refuses_the_exact_postcheck() {
    let mut fixture = Fixture::new(false, vec![live_owner()], true, |_, _| {});
    let prepared = fixture
        .node
        .prepare_cell_task_computation_dev_v1(
            &fixture.journal,
            &fixture.bindings[0],
            &fixture.owners[0],
        )
        .unwrap();
    let raw = cell::prove_reference(&prepared.expected, 1).unwrap();
    fixture
        .node
        .verify_cell_live(&prepared.expected, &raw, crate::ingress::now)
        .unwrap();
    fixture
        .node
        .check_cell_task_fence_dev_v1(&fixture.journal, &prepared.fence)
        .unwrap();
    let mut foreign = NativeTaskOperationStoreV2::open(
        &fixture.directory.path().join("journal.sqlite"),
        configuration(&fixture.node),
    )
    .unwrap();
    assert_eq!(
        foreign
            .record_costs(
                fixture.bindings[0].claim,
                NativeResourceOutcomeV1::NoGain,
                resources(),
                NativeTaskCostBreakdownV2 {
                    training_units: 1,
                    evaluation_units: 1,
                    storage_units: 1,
                    serving_units: 1,
                    unit: [71; 32],
                    measurement_receipt: [72; 32]
                }
            )
            .unwrap(),
        NativeBudgetReplayV1::New
    );
    refusal(
        fixture
            .node
            .check_cell_task_fence_dev_v1(&fixture.journal, &prepared.fence),
        "CELL_TASK_JOURNAL_CHANGED",
    );
    refusal(fixture.observe(0, &raw), "CELL_TASK_UNRECONCILED_HEAD");
    fixture
        .node
        .reconcile_native_task_operation_v2(&fixture.journal, fixture.bindings[0].claim, 1)
        .unwrap();
    refusal(fixture.observe(0, &raw), "CELL_TASK_NOT_PRE_COST");
    // This test records an explicitly declared synthetic cost to change the
    // real journal. The bridge never creates or authenticates that cost.
}

#[test]
fn native_epoch_change_after_full_replay_refuses_the_exact_postcheck() {
    let mut fixture = Fixture::new(true, vec![live_owner()], true, |_, _| {});
    let prepared = fixture
        .node
        .prepare_cell_task_computation_dev_v1(
            &fixture.journal,
            &fixture.bindings[0],
            &fixture.owners[0],
        )
        .unwrap();
    let raw = cell::prove_reference(&prepared.expected, 1).unwrap();
    fixture
        .node
        .verify_cell_live(&prepared.expected, &raw, crate::ingress::now)
        .unwrap();
    mine(&mut fixture.node, vec![]);
    refusal(
        fixture
            .node
            .check_cell_task_fence_dev_v1(&fixture.journal, &prepared.fence),
        "NATIVE_MONEY_OBSERVATION_EPOCH_CHANGED",
    );
    cell::verify_historical(&prepared.expected, &raw).unwrap();
}
