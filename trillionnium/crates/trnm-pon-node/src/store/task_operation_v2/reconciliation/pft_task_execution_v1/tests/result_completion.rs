//! Actual PFT/Node/journal binding controls. Cost/target declarations remain the
//! original explicit NoGain fixtures; none establishes physical or Hepta use.
use super::super::completion_readback::with_after_paid_hook;
use super::*;
use crate::pft_native_loader_v1::task_completion_binding::{
    native_pft_task_output_commitment_v1, NativePftTaskCompletionObservationV1, PROFILE,
};
use crate::pft_native_loader_v1::task_history::{
    NativePftRecordedTaskOutcomeV1, NativePftTaskHistoricalResultV1,
};
use trnm_protocol::funded_service_task_v1::{FundedServiceDecisionV1, FundedServiceVerdictV1};
use trnm_service_settlement::native_budget::task_operation_v2::NativeTaskCostBreakdownV2;
use trnm_service_settlement::native_budget::NativeResourceOutcomeV1;

fn recorded(
    f: &mut NativeFixture,
    selection: &mut Selection,
    request: &NativePftTaskRequestV1,
    index: usize,
) -> Box<NativePftTaskHistoricalResultV1> {
    match f
        .node
        .execute_selected_pft_task_recorded_v1(
            &mut f.journal,
            f.bindings[index].claim,
            request,
            selection.choice(),
            &candidate(),
            &features(),
            || true,
        )
        .unwrap()
    {
        NativePftRecordedTaskOutcomeV1::Stored(value) => value,
        other => panic!("expected actual computation and retention: {other:?}"),
    }
}

fn declared_costs() -> NativeTaskCostBreakdownV2 {
    NativeTaskCostBreakdownV2 {
        training_units: 0,
        evaluation_units: 3,
        storage_units: 0,
        serving_units: 0,
        unit: [50; 32],
        measurement_receipt: [51; 32],
    }
}

fn lifecycle_transaction(settings: &Settings, signer: u64, tag: u8, payload: Vec<u8>) -> Vec<u8> {
    let mut tx = Envelope {
        network: settings.network(),
        sender: development_public(signer).unwrap(),
        nonce: 1,
        expiry: 2_000,
        fee_limit: 1_000_000,
        tag,
        payload,
        signature: [0; 64],
    };
    let key = signing_key_from_hex(&hex::encode(hash(
        b"DEV-ONLY-KEY",
        &[&signer.to_le_bytes()],
    )))
    .unwrap();
    tx.signature = hex::decode(sign_hex(&key, &tx.signing_digest().unwrap()))
        .unwrap()
        .try_into()
        .unwrap();
    tx.encode().unwrap()
}

fn pay_fixture(
    f: &mut NativeFixture,
    binding: &NativeTaskOperationBindingV2,
    output: Hash,
    consumer_epoch: u64,
) {
    // Declared NoGain fixture costs and target receipt, never authenticated use.
    f.journal
        .record_costs(
            binding.claim,
            NativeResourceOutcomeV1::NoGain,
            NativeBudgetResourcesV1::Evaluation {
                evaluation_cpu_ns: 3,
                evaluated_examples: 2,
            },
            declared_costs(),
        )
        .unwrap();
    f.journal
        .complete(binding.claim, binding.operation, output, [52; 32])
        .unwrap();
    let mut payload = binding.task.to_vec();
    payload.extend(output);
    let receipt = lifecycle_transaction(&f.settings, 1, 4, payload);
    append_local_block(&mut f.node, vec![receipt]);
    f.journal.bind_delivery(&mut f.node, binding.claim).unwrap();
    let accept = lifecycle_transaction(
        &f.settings,
        2,
        5,
        FundedServiceDecisionV1 {
            task: binding.task,
            contract_digest: binding.contract_digest,
            output,
            evidence: [55; 32],
            verdict: FundedServiceVerdictV1::PayProvider,
        }
        .encode()
        .unwrap(),
    );
    let payment = Envelope::decode(&accept).unwrap().id().unwrap();
    append_local_block(&mut f.node, vec![accept]);
    f.journal
        .record_native_payment(&mut f.node, binding.claim, payment)
        .unwrap();
    f.node
        .reconcile_native_task_operation_v2(&f.journal, binding.claim, consumer_epoch)
        .unwrap();
}

fn observe(
    f: &NativeFixture,
    history: &NativePftTaskHistoricalResultV1,
    epoch: u64,
) -> Result<NativePftTaskCompletionObservationV1> {
    f.node.observe_current_native_pft_task_completion_v1(
        &f.journal,
        history.binding(),
        history.contract(),
        history.request(),
        epoch,
    )
}

fn rejected<T>(result: Result<T>, needle: &str) {
    match result {
        Ok(_) => panic!("unexpected completion binding; expected {needle}"),
        Err(error) => assert!(
            error.to_string().contains(needle),
            "{error}; expected {needle}"
        ),
    }
}

#[test]
fn actual_result_matches_paid_task_and_cold_readback_without_authority_promotion() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let history = recorded(&mut f, &mut selection, &request, 0);
    let output = native_pft_task_output_commitment_v1(&history);
    pay_fixture(&mut f, history.binding(), output, 2);
    let checkpoint = f.journal.checkpoint().unwrap();
    let snapshot = f.journal.snapshot(history.binding().claim).unwrap();
    let pins = f.node.native_task_operation_pins_v1().unwrap();
    selection.floor.stop();
    let observed = observe(&f, &history, 2).unwrap();
    assert_eq!(observed.output_commitment(), output);
    assert_eq!(
        observed.result().measurement_preimage(),
        history.measurement_preimage()
    );
    assert_eq!(observed.journal_checkpoint(), &checkpoint);
    assert_eq!(observed.observed_native_head(), f.node.active().unwrap().0);
    assert_eq!(
        observed.observed_native_generation(),
        f.node.active().unwrap().1
    );
    assert_eq!(observed.current_paid_task()["output"], hex::encode(output));
    let report = observed.report();
    assert_eq!(report["schema"], PROFILE);
    assert_eq!(
        report["retained_pft_output_bound_to_current_completion"],
        true
    );
    for field in [
        "legacy_complete_requires_this_profile",
        "hepta_run_start_authenticated",
        "authenticated_target_receipt",
        "physical_costs_verified",
        "actual_consumer_use_verified",
        "atomic_external_final_use",
        "learning_improvement_bonus",
        "execution_authority",
        "authorizes_native_payment",
        "consensus_weight_eligible",
        "production_activation",
    ] {
        assert_eq!(report[field], false, "promoted {field}");
    }
    assert_eq!(
        f.journal.snapshot(history.binding().claim).unwrap(),
        snapshot
    );
    assert_eq!(f.journal.checkpoint().unwrap(), checkpoint);
    assert_eq!(f.node.native_task_operation_pins_v1().unwrap(), pins);
    drop(f.journal);
    drop(f.node);
    f.node = Node::open(&f.node_path, f.settings.clone(), 1).unwrap();
    f.journal = NativeTaskOperationStoreV2::open(&f.journal_path, configuration(&f.node)).unwrap();
    assert_eq!(observe(&f, &history, 2).unwrap().report(), report);
    assert_eq!(
        f.journal.snapshot(history.binding().claim).unwrap(),
        snapshot
    );
    assert_eq!(f.journal.checkpoint().unwrap(), checkpoint);
}

#[test]
fn legacy_paid_output_stays_valid_but_cannot_claim_the_new_result_binding() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let history = recorded(&mut f, &mut selection, &request, 0);
    let legacy = hash(
        b"actual-post-begin-fixture-output-v2",
        &[history.output_le_bytes()],
    );
    assert_ne!(legacy, native_pft_task_output_commitment_v1(&history));
    pay_fixture(&mut f, history.binding(), legacy, 2);
    let before = f.journal.snapshot(history.binding().claim).unwrap();
    let checkpoint = f.journal.checkpoint().unwrap();
    assert_eq!(
        f.node
            .observe_current_native_task_operation_v3(
                &f.journal,
                history.binding(),
                history.contract(),
                2,
            )
            .unwrap()["output"],
        hex::encode(legacy)
    );
    rejected(observe(&f, &history, 2), "PFT_COMPLETION_OUTPUT_MISMATCH");
    assert_eq!(f.journal.snapshot(history.binding().claim).unwrap(), before);
    assert_eq!(f.journal.checkpoint().unwrap(), checkpoint);
}

#[test]
fn same_numeric_vector_from_another_actual_task_cannot_bind_the_first_payment() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::new(&[request.clone(), request.clone()], 2, |_, _, _, _| {});
    let first = recorded(&mut f, &mut selection, &request, 0);
    let second = recorded(&mut f, &mut selection, &request, 1);
    assert_eq!(first.shape(), second.shape());
    assert_eq!(first.output_le_bytes(), second.output_le_bytes());
    let other_output = native_pft_task_output_commitment_v1(&second);
    assert_ne!(native_pft_task_output_commitment_v1(&first), other_output);
    pay_fixture(&mut f, first.binding(), other_output, 2);
    rejected(observe(&f, &first, 2), "PFT_COMPLETION_OUTPUT_MISMATCH");
    assert!(f
        .node
        .observe_current_native_task_operation_v3(&f.journal, first.binding(), first.contract(), 2,)
        .is_ok());
}

#[test]
fn result_without_original_completion_delivery_and_payment_has_no_bound_observation() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let history = recorded(&mut f, &mut selection, &request, 0);
    let before = f.journal.checkpoint().unwrap();
    rejected(
        observe(&f, &history, 1),
        "TASK_OPERATION_CURRENT_NOT_PAID_V3",
    );
    no_accounting(&f.journal.snapshot(history.binding().claim).unwrap());
    assert_eq!(f.journal.checkpoint().unwrap(), before);
}

#[test]
fn complete_owner_expectations_request_and_consumer_epoch_cannot_be_substituted() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let history = recorded(&mut f, &mut selection, &request, 0);
    pay_fixture(
        &mut f,
        history.binding(),
        native_pft_task_output_commitment_v1(&history),
        2,
    );
    let before = f.journal.checkpoint().unwrap();
    for field in [
        "claim",
        "task",
        "contract",
        "operation",
        "beneficiary",
        "target",
        "resource",
    ] {
        let mut binding = history.binding().clone();
        match field {
            "claim" => binding.claim = [201; 32],
            "task" => binding.task = [202; 32],
            "contract" => binding.contract_digest = [203; 32],
            "operation" => binding.operation = [204; 32],
            "beneficiary" => binding.beneficiary = [205; 32],
            "target" => binding.target_scope = [206; 32],
            "resource" => {
                binding.resource_cap = NativeBudgetResourcesV1::Evaluation {
                    evaluation_cpu_ns: 999,
                    evaluated_examples: 2,
                }
            }
            _ => unreachable!(),
        }
        assert!(
            f.node
                .observe_current_native_pft_task_completion_v1(
                    &f.journal,
                    &binding,
                    history.contract(),
                    &request,
                    2,
                )
                .is_err(),
            "substituted {field}"
        );
    }
    for field in ["request", "model", "input", "output", "budget", "deadline"] {
        let mut contract = history.contract().clone();
        match field {
            "request" => contract.request = [211; 32],
            "model" => contract.model = [212; 32],
            "input" => contract.input = [213; 32],
            "output" => contract.output_spec = [214; 32],
            "budget" => contract.budget += 1,
            "deadline" => contract.delivery_deadline += 1,
            _ => unreachable!(),
        }
        rejected(
            f.node.observe_current_native_pft_task_completion_v1(
                &f.journal,
                history.binding(),
                &contract,
                &request,
                2,
            ),
            "PFT_COMPLETION_EXPECTATION_MISMATCH",
        );
    }
    let mut alternate = Vec::new();
    alternate.push(NativePftTaskRequestV1::new([209; 64], execution(), expectations()).unwrap());
    let mut e = execution();
    e.root_authority = [207; 32];
    alternate.push(NativePftTaskRequestV1::new(request.version(), e, expectations()).unwrap());
    for field in [
        "objective",
        "model_head",
        "source",
        "row_ids",
        "feature_packet",
    ] {
        let mut expected = expectations();
        match field {
            "objective" => expected.objective_sha256 = [211; 32],
            "model_head" => expected.model.head = [212; 32],
            "source" => expected.input.source_sha256 = [213; 32],
            "row_ids" => expected.input.row_ids_sha256 = [214; 32],
            "feature_packet" => expected.input.feature_packet_sha256 = [215; 32],
            _ => unreachable!(),
        }
        alternate
            .push(NativePftTaskRequestV1::new(request.version(), execution(), expected).unwrap());
    }
    for other in alternate {
        rejected(
            f.node.observe_current_native_pft_task_completion_v1(
                &f.journal,
                history.binding(),
                history.contract(),
                &other,
                2,
            ),
            "PFT_COMPLETION_EXPECTATION_MISMATCH",
        );
    }
    rejected(observe(&f, &history, 1), "TASK_OPERATION_CURRENT_EPOCH_V3");
    rejected(observe(&f, &history, 3), "TASK_OPERATION_CURRENT_EPOCH_V3");
    assert_eq!(f.journal.checkpoint().unwrap(), before);
    assert!(observe(&f, &history, 2).is_ok());
}

#[test]
fn missing_or_damaged_history_never_becomes_a_paid_result_or_redispatch() {
    for partial in [false, true] {
        let mut selection = Selection::new();
        let request = selection.request();
        let mut f = NativeFixture::one(&request);
        let history = recorded(&mut f, &mut selection, &request, 0);
        pay_fixture(
            &mut f,
            history.binding(),
            native_pft_task_output_commitment_v1(&history),
            2,
        );
        let checkpoint = f.journal.checkpoint().unwrap();
        let before = f.journal.snapshot(history.binding().claim).unwrap();
        if partial {
            f.node
                .db
                .execute(
                    "DELETE FROM metadata WHERE key='pon-native-pft-task-result-history-v1:head'",
                    [],
                )
                .unwrap();
            rejected(observe(&f, &history, 2), "PFT_RESULT_HEAD");
        } else {
            f.node
                .db
                .execute(
                    "DELETE FROM metadata WHERE key GLOB 'pon-native-pft-task-result-history-v1:*'",
                    [],
                )
                .unwrap();
            rejected(observe(&f, &history, 2), "PFT_COMPLETION_RESULT_REQUIRED");
        }
        assert_eq!(f.journal.snapshot(history.binding().claim).unwrap(), before);
        assert_eq!(f.journal.checkpoint().unwrap(), checkpoint);
        assert!(before.begun.is_some());
        assert!(before.payment.is_some());
    }
}

#[test]
fn a_real_journal_append_after_paid_read_refuses_the_mixed_observation() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::new(&[request.clone(), request.clone()], 2, |_, _, _, _| {});
    let first = recorded(&mut f, &mut selection, &request, 0);
    let second = recorded(&mut f, &mut selection, &request, 1);
    pay_fixture(
        &mut f,
        first.binding(),
        native_pft_task_output_commitment_v1(&first),
        2,
    );
    let path = f.journal_path.clone();
    let cfg = configuration(&f.node);
    let second_claim = second.binding().claim;
    let before = f.journal.snapshot(first.binding().claim).unwrap();
    let result = with_after_paid_hook(
        move || {
            let mut other = NativeTaskOperationStoreV2::open(&path, cfg).unwrap();
            other
                .record_costs(
                    second_claim,
                    NativeResourceOutcomeV1::NoGain,
                    NativeBudgetResourcesV1::Evaluation {
                        evaluation_cpu_ns: 3,
                        evaluated_examples: 2,
                    },
                    declared_costs(),
                )
                .unwrap();
        },
        || observe(&f, &first, 2),
    );
    rejected(result, "PFT_COMPLETION_JOURNAL_CHANGED");
    assert!(f.journal.snapshot(second_claim).unwrap().costs.is_some());
    assert_eq!(f.journal.snapshot(first.binding().claim).unwrap(), before);
}

#[test]
fn a_foreign_node_wal_commit_after_paid_read_refuses_the_mixed_observation() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let history = recorded(&mut f, &mut selection, &request, 0);
    pay_fixture(
        &mut f,
        history.binding(),
        native_pft_task_output_commitment_v1(&history),
        2,
    );
    let path = f.node_path.join("native.sqlite");
    let checkpoint = f.journal.checkpoint().unwrap();
    let result = with_after_paid_hook(
        move || {
            let other = rusqlite::Connection::open(path).unwrap();
            other.execute("INSERT INTO metadata(key,value) VALUES('c25-completion-concurrent-probe',x'01')", []).unwrap();
        },
        || observe(&f, &history, 2),
    );
    rejected(result, "NATIVE_MONEY_OBSERVATION_EPOCH_CHANGED");
    assert_eq!(f.journal.checkpoint().unwrap(), checkpoint);
}

#[test]
fn paid_history_does_not_resurrect_a_task_after_original_cleanup() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::new(std::slice::from_ref(&request), 1, |_, contract, _, _| {
        contract.delivery_deadline = 4;
        contract.dispute_deadline = 6;
    });
    let history = recorded(&mut f, &mut selection, &request, 0);
    pay_fixture(
        &mut f,
        history.binding(),
        native_pft_task_output_commitment_v1(&history),
        2,
    );
    assert!(observe(&f, &history, 2).is_ok());
    while f.node.parent_height(f.node.active().unwrap().0).unwrap() <= 6 {
        append_local_block(&mut f.node, vec![]);
    }
    rejected(
        observe(&f, &history, 2),
        "TASK_OPERATION_CURRENT_SOURCE_ABSENT_V3",
    );
    assert!(f
        .node
        .query_native_pft_task_result_v1(&f.journal, history.binding().claim)
        .unwrap()
        .result()
        .is_some());
}
