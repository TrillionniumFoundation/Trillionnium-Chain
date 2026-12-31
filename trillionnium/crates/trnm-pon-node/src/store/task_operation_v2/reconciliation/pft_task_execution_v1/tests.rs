//! Authored local owner-composition tests. No external user, physical metering,
//! independent-work claim, payment, or Cell/W1 computation proof is produced.
#[cfg(unix)]
mod result_completion;
#[cfg(unix)]
mod result_history;
#[cfg(unix)]
mod task_delivery;
use super::*;
use crate::cell_adoption_floor_v1::PftAdoptionUseV1;
use crate::pft_fresh_current_tests::external_floor::TestFloor;
use crate::pft_readout_f64_v1 as core;
use crate::{development_public, Settings};
use sha2::{Digest, Sha256};
use std::path::PathBuf;
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_data_availability::cell::{
    CellAdoptionActionV1, CellAdoptionOwnerV1, CellAdoptionPolicyV1, CellAdoptionSnapshotV1,
    CellAdoptionUseV1, CellCandidateEvidenceV1, CellExecutionBoundaryV1, CellModelUpdateBoundaryV1,
    CellVersionManifestV1,
};
use trnm_mvcc_fee::continuity_v1;
use trnm_protocol::funded_service_task_v1::FundedServiceReservationV1;

fn data(name: &str) -> Vec<u8> {
    std::fs::read(
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("tests/fixtures/pft-fresh-current-v1")
            .join(name),
    )
    .unwrap()
}
fn json_data(name: &str) -> Value {
    serde_json::from_slice(&data(name)).unwrap()
}
fn pin<const N: usize>(value: &Value) -> [u8; N] {
    hex::decode(value.as_str().unwrap())
        .unwrap()
        .try_into()
        .unwrap()
}
fn candidate() -> Vec<u8> {
    data("fresh-candidate.json")
}
fn features() -> Vec<u8> {
    data("fresh-first.json")
}
fn expectations() -> loader::PftNativeExpectationsV1 {
    let e = json_data("fresh-first-expected.json");
    let p = |key: &str| pin::<32>(&e[key]);
    loader::PftNativeExpectationsV1 {
        profile: loader::PROFILE.into(),
        model: core::PftModelDescriptorV1 {
            schema: core::MODEL_SCHEMA.into(),
            family: core::FAMILY.into(),
            numeric_profile: core::PROFILE.into(),
            candidate_sha256: p("candidate_sha256"),
            contract_sha256: p("contract_sha256"),
            head: p("head"),
            weight_sha256: p("weight_sha256"),
            feature_program_sha256: p("feature_program_sha256"),
            normalization_sha256: p("normalization_sha256"),
            time_semantics_sha256: p("time_semantics_sha256"),
            dimension: 2,
            outputs: 2,
        },
        input: core::PftInputDescriptorV1 {
            schema: core::INPUT_SCHEMA.into(),
            candidate_sha256: p("candidate_sha256"),
            weight_sha256: p("weight_sha256"),
            contract_sha256: p("contract_sha256"),
            feature_program_sha256: p("feature_program_sha256"),
            normalization_sha256: p("normalization_sha256"),
            time_semantics_sha256: p("time_semantics_sha256"),
            request_id: p("request_id"),
            source_sha256: p("source_sha256"),
            row_ids_sha256: p("row_ids_sha256"),
            feature_packet_sha256: p("feature_packet_sha256"),
            rows: 2,
            dimension: 2,
        },
        parent_model_sha256: p("parent_model_sha256"),
        objective_sha256: p("objective_sha256"),
        feature_binary_sha256: p("feature_binary_sha256"),
    }
}
fn execution() -> CellExecutionBoundaryV1 {
    CellExecutionBoundaryV1 {
        network: [121; 32],
        consensus: [122; 32],
        fees: [123; 32],
        root_authority: [124; 32],
        node_software: [125; 32],
        protocol_configuration: [126; 32],
    }
}
fn version() -> CellVersionManifestV1 {
    let value = json_data("fresh-readout-wire.json");
    let wire = hex::decode(value["wire_hex"].as_str().unwrap()).unwrap();
    let decoded = CellVersionManifestV1::decode(&wire).unwrap();
    assert_eq!(decoded.commitment(), pin::<64>(&value["commitment_sha512"]));
    decoded
}

struct Selection {
    _directory: tempfile::TempDir,
    owner: CellAdoptionOwnerV1,
    snapshot: CellAdoptionSnapshotV1,
    policy: CellAdoptionPolicyV1,
    floor: TestFloor,
    execution: CellExecutionBoundaryV1,
}
impl Selection {
    fn new() -> Self {
        let directory = tempfile::tempdir().unwrap();
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700)).unwrap();
        let version = version();
        let execution = execution();
        let boundary = CellModelUpdateBoundaryV1::new(
            &version,
            vec![CellFileRoleV1::Base],
            execution.clone(),
            1_000_000,
            64,
        )
        .unwrap();
        let policy = CellAdoptionPolicyV1::new([111; 32], [112; 32], [113; 32], boundary).unwrap();
        let mut owner =
            CellAdoptionOwnerV1::create(&directory.path().join("adoption.sqlite"), &policy)
                .unwrap();
        let floor = TestFloor::new(&policy);
        floor.binding.enroll_initial(&mut owner).unwrap();
        owner
            .observe_candidate(&version, None, CellCandidateEvidenceV1::default())
            .unwrap();
        let before = owner.snapshot().unwrap();
        let snapshot = owner
            .decide(
                [111; 32],
                &before,
                CellAdoptionActionV1::Adopt,
                version.commitment(),
                [171; 64],
            )
            .unwrap()
            .after()
            .clone();
        assert_eq!(
            floor
                .binding
                .reconcile_committed(&mut owner, [111; 32])
                .unwrap(),
            snapshot
        );
        Self {
            _directory: directory,
            owner,
            snapshot,
            policy,
            floor,
            execution,
        }
    }
    fn choice(&mut self) -> PftAdoptionUseV1<'_> {
        PftAdoptionUseV1 {
            selection: CellAdoptionUseV1 {
                owner: &mut self.owner,
                snapshot: &self.snapshot,
                execution: &self.execution,
            },
            recovery: &self.floor.binding,
        }
    }
    fn request(&self) -> NativePftTaskRequestV1 {
        NativePftTaskRequestV1::new(version().commitment(), execution(), expectations()).unwrap()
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
fn append_local_block(node: &mut Node, transactions: Vec<Vec<u8>>) -> Hash {
    let parent = node.active().unwrap().0;
    let timestamp = 1 + 10 * (node.parent_height(parent).unwrap() + 1);
    let packet = node
        .make_consensus_maintenance(
            parent,
            transactions,
            development_public(3).unwrap(),
            timestamp,
            4096,
        )
        .unwrap();
    let id = node.admit(&packet, 100_000).unwrap();
    node.activate(id).unwrap();
    id
}

struct NativeFixture {
    _directory: tempfile::TempDir,
    node_path: PathBuf,
    journal_path: PathBuf,
    settings: Settings,
    node: Node,
    journal: NativeTaskOperationStoreV2,
    bindings: Vec<NativeTaskOperationBindingV2>,
}
impl NativeFixture {
    fn new(
        requests: &[NativePftTaskRequestV1],
        reserve_count: usize,
        mut alter: impl FnMut(
            usize,
            &mut FundedServiceContractV1,
            &mut NativeBudgetResourcesV1,
            &mut Hash,
        ),
    ) -> Self {
        let directory = tempfile::tempdir().unwrap();
        let settings = Settings::development_with_funded_service_contract_v1(
            Some(1),
            "native-public-evaluation-dev-v1",
            continuity_v1::PROFILE,
        )
        .unwrap();
        let node_path = directory.path().join("node");
        let mut node = Node::open(&node_path, settings.clone(), 1).unwrap();
        let journal_path = directory.path().join("journal.sqlite");
        let mut transactions = Vec::new();
        let mut bindings = Vec::new();
        for (index, request) in requests.iter().enumerate() {
            let c = request.commitments();
            let mut terms = FundedServiceContractV1 {
                request: c.request(),
                provider: development_public(1).unwrap(),
                model: c.model(),
                input: c.input(),
                output_spec: c.output_spec(),
                qualified_work: c.qualified_work(),
                evaluation_protocol: c.evaluation_protocol(),
                fee_schedule: [86; 32],
                dispute_policy: [87; 32],
                arbitrator: development_public(2).unwrap(),
                budget: 2_000,
                delivery_deadline: 12,
                dispute_deadline: 24,
            };
            let mut cap = NativeBudgetResourcesV1::Evaluation {
                evaluation_cpu_ns: 1_000_000_000,
                evaluated_examples: 2,
            };
            let mut target = c.request();
            alter(index, &mut terms, &mut cap, &mut target);
            let nonce = index as u64 + 1;
            let payer = development_public(0).unwrap();
            let task = terms.task_id(settings.network(), settings.parameters(), payer, nonce);
            bindings.push(NativeTaskOperationBindingV2 {
                claim: [31 + index as u8; 32],
                task,
                contract_digest: terms.digest(settings.network(), settings.parameters(), payer),
                operation: [61 + index as u8; 32],
                beneficiary: terms.provider,
                target_scope: target,
                resource_cap: cap,
            });
            transactions.push(signed(
                &settings,
                nonce,
                FundedServiceReservationV1 {
                    task,
                    contract: terms,
                },
            ));
        }
        // Ordinary existing signed-ledger fixture; no Cell computation proof is produced.
        append_local_block(&mut node, transactions);
        let mut journal =
            NativeTaskOperationStoreV2::open(&journal_path, configuration(&node)).unwrap();
        for binding in bindings.iter().take(reserve_count) {
            assert_eq!(
                journal.reserve(&mut node, binding.clone()).unwrap(),
                NativeBudgetReplayV1::New
            );
        }
        for binding in bindings.iter().take(reserve_count) {
            node.reconcile_native_task_operation_v2(&journal, binding.claim, 1)
                .unwrap();
        }
        Self {
            _directory: directory,
            node_path,
            journal_path,
            settings,
            node,
            journal,
            bindings,
        }
    }
    fn one(request: &NativePftTaskRequestV1) -> Self {
        Self::new(std::slice::from_ref(request), 1, |_, _, _, _| {})
    }
    fn probe(&self) -> NativeTaskOperationStoreV2 {
        NativeTaskOperationStoreV2::open(&self.journal_path, configuration(&self.node)).unwrap()
    }
}

fn refusal(result: Result<NativePftTaskOutcomeV1>, needle: &str) {
    match result {
        Ok(_) => panic!("unexpected task-to-compute acceptance"),
        Err(error) => assert!(
            error.to_string().contains(needle),
            "{error}; expected {needle}"
        ),
    }
}
fn no_accounting(snapshot: &NativeTaskOperationSnapshotV2) {
    assert!(
        snapshot.costs.is_none()
            && snapshot.completion.is_none()
            && snapshot.delivery.is_none()
            && snapshot.payment.is_none()
    );
}

#[test]
fn actual_signed_task_begin_computes_and_cold_retry_does_not_dispatch() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let binding = f.bindings[0].clone();
    let before = f
        .node
        .native_funding_observation(NativeFundingSourceV1::Task(binding.task))
        .unwrap();
    let output = f
        .node
        .execute_selected_pft_task_v1(
            &mut f.journal,
            binding.claim,
            &request,
            selection.choice(),
            &candidate(),
            &features(),
            || true,
        )
        .unwrap();
    let NativePftTaskOutcomeV1::Computed(output) = output else {
        panic!("new begin was not computed")
    };
    assert_eq!(output.binding(), &binding);
    assert_eq!(output.readout().version_commitment(), request.version());
    let oracle: Vec<f64> = json_data("fresh-first-expected.json")["integer_oracle"]
        .as_array()
        .unwrap()
        .iter()
        .map(|v| v.as_i64().unwrap() as f64)
        .collect();
    assert_eq!(output.readout().prediction().values(), oracle.as_slice());
    assert_eq!(
        output.readout().prediction().to_le_bytes(),
        oracle
            .iter()
            .flat_map(|v| v.to_le_bytes())
            .collect::<Vec<_>>()
    );
    assert_eq!(output.payer(), development_public(0).unwrap());
    assert_eq!(
        output.contract().digest(
            output.original_begin().network,
            output.original_begin().parameters,
            output.payer(),
        ),
        output.binding().contract_digest
    );
    assert!(output
        .measurement_preimage()
        .ends_with(&output.readout().prediction().to_le_bytes()));
    assert!(output.measurement_preimage().len() <= MAX_OBSERVATION_PREIMAGE_BYTES);
    let after = f.journal.snapshot(binding.claim).unwrap();
    assert!(after.begun.as_ref().unwrap().new_execution);
    no_accounting(&after);
    assert_eq!(
        before.row,
        f.node
            .native_funding_observation(NativeFundingSourceV1::Task(binding.task))
            .unwrap()
            .row
    );
    let checkpoint = f.journal.checkpoint().unwrap();
    drop(f.node);
    f.node = Node::open(&f.node_path, f.settings.clone(), 1).unwrap();
    let replay = f
        .node
        .execute_selected_pft_task_v1(
            &mut f.journal,
            binding.claim,
            &request,
            selection.choice(),
            b"{",
            b"{",
            || panic!("a retained Begin dispatched again"),
        )
        .unwrap();
    assert!(matches!(
        replay,
        NativePftTaskOutcomeV1::NoDispatch(NativeBudgetReplayV1::Pending)
    ));
    assert_eq!(f.journal.checkpoint().unwrap(), checkpoint);
    no_accounting(&f.journal.snapshot(binding.claim).unwrap());
}

#[test]
fn every_frozen_task_scope_is_checked_before_begin() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::new(&vec![request.clone(); 7], 7, |index, terms, _, target| {
        let changed = [201; 32];
        match index {
            0 => terms.request = changed,
            1 => terms.model = changed,
            2 => terms.input = changed,
            3 => terms.output_spec = changed,
            4 => terms.qualified_work = changed,
            5 => terms.evaluation_protocol = changed,
            6 => *target = changed,
            _ => unreachable!(),
        }
    });
    let before = f.journal.checkpoint().unwrap();
    for binding in f.bindings.clone() {
        refusal(
            f.node.execute_selected_pft_task_v1(
                &mut f.journal,
                binding.claim,
                &request,
                selection.choice(),
                &candidate(),
                &features(),
                || panic!("mismatched task ran resource/consumer callback"),
            ),
            "PFT_TASK_FROZEN_INVOCATION",
        );
        assert!(f.journal.snapshot(binding.claim).unwrap().begun.is_none());
    }
    assert_eq!(f.journal.checkpoint().unwrap(), before);
}

#[test]
fn actual_bytes_and_execution_mismatch_do_not_consume_begin() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let claim = f.bindings[0].claim;
    let before = f.journal.checkpoint().unwrap();
    for (bad_candidate, bad_features) in [(b"{".to_vec(), features()), (candidate(), b"{".to_vec())]
    {
        refusal(
            f.node.execute_selected_pft_task_v1(
                &mut f.journal,
                claim,
                &request,
                selection.choice(),
                &bad_candidate,
                &bad_features,
                || true,
            ),
            "PFT_TASK_SELECTION_PREFLIGHT",
        );
        assert!(f.journal.snapshot(claim).unwrap().begun.is_none());
    }
    selection.execution.fees = [199; 32];
    refusal(
        f.node.execute_selected_pft_task_v1(
            &mut f.journal,
            claim,
            &request,
            selection.choice(),
            &candidate(),
            &features(),
            || true,
        ),
        "PFT_TASK_SELECTION_PIN",
    );
    assert_eq!(f.journal.checkpoint().unwrap(), before);
}

#[test]
fn request_version_and_input_cannot_be_relabelled_at_execution() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let claim = f.bindings[0].claim;
    let mut other_input = expectations();
    other_input.input.request_id = [208; 32];
    let variants = [
        NativePftTaskRequestV1::new([209; 64], execution(), expectations()).unwrap(),
        NativePftTaskRequestV1::new(request.version(), execution(), other_input).unwrap(),
    ];
    for changed in variants {
        assert_ne!(request.preimage(), changed.preimage());
        refusal(
            f.node.execute_selected_pft_task_v1(
                &mut f.journal,
                claim,
                &changed,
                selection.choice(),
                &candidate(),
                &features(),
                || panic!("uncommitted invocation reached computation"),
            ),
            "PFT_TASK_FROZEN_INVOCATION",
        );
    }
    assert!(f.journal.snapshot(claim).unwrap().begun.is_none());
}

#[test]
fn declared_evaluation_count_is_enforced_without_inventing_cpu_measurement() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::new(
        &[request.clone(), request.clone()],
        2,
        |index, _, cap, _| {
            *cap = if index == 0 {
                NativeBudgetResourcesV1::Evaluation {
                    evaluation_cpu_ns: 100,
                    evaluated_examples: 1,
                }
            } else {
                NativeBudgetResourcesV1::Contribution {
                    training_cpu_ns: 100,
                    parameter_bytes: 10,
                }
            };
        },
    );
    for binding in f.bindings.clone() {
        refusal(
            f.node.execute_selected_pft_task_v1(
                &mut f.journal,
                binding.claim,
                &request,
                selection.choice(),
                &candidate(),
                &features(),
                || panic!("wrong cap reached consumer"),
            ),
            "PFT_TASK_EVALUATION_CAP",
        );
        assert!(f.journal.snapshot(binding.claim).unwrap().begun.is_none());
    }
}

#[test]
fn unavailable_floor_and_initial_resource_refusal_precede_begin() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let claim = f.bindings[0].claim;
    refusal(
        f.node.execute_selected_pft_task_v1(
            &mut f.journal,
            claim,
            &request,
            selection.choice(),
            &candidate(),
            &features(),
            || false,
        ),
        "PFT_TASK_SELECTION_PREFLIGHT",
    );
    assert!(f.journal.snapshot(claim).unwrap().begun.is_none());
    selection.floor.stop();
    refusal(
        f.node.execute_selected_pft_task_v1(
            &mut f.journal,
            claim,
            &request,
            selection.choice(),
            &candidate(),
            &features(),
            || panic!("offline custody reached resource callback"),
        ),
        "PFT_TASK_RECOVERY_FLOOR",
    );
    assert!(f.journal.snapshot(claim).unwrap().begun.is_none());
}

#[test]
fn withdrawal_after_begin_keeps_pending_and_never_recomputes() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let claim = f.bindings[0].claim;
    let probe = f.probe();
    refusal(
        f.node.execute_selected_pft_task_v1(
            &mut f.journal,
            claim,
            &request,
            selection.choice(),
            &candidate(),
            &features(),
            || probe.snapshot(claim).unwrap().begun.is_none(),
        ),
        "PFT_TASK_READOUT",
    );
    assert!(f.journal.snapshot(claim).unwrap().begun.is_some());
    no_accounting(&f.journal.snapshot(claim).unwrap());
    let replay = f
        .node
        .execute_selected_pft_task_v1(
            &mut f.journal,
            claim,
            &request,
            selection.choice(),
            b"{",
            b"{",
            || panic!("failed computation was redispatched"),
        )
        .unwrap();
    assert!(matches!(
        replay,
        NativePftTaskOutcomeV1::NoDispatch(NativeBudgetReplayV1::Pending)
    ));
}

#[test]
fn another_real_node_appending_the_same_journal_withholds_the_numeric_result() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::new(&[request.clone(), request.clone()], 1, |_, _, _, _| {});
    let claim = f.bindings[0].claim;
    let next = f.bindings[1].clone();
    let mut probe = f.probe();
    // Another concrete Node has the identical actual signed native branch.
    // Its separate writer lease does not change the original Node's owner.
    let mut side = NativeFixture::new(&[request.clone(), request.clone()], 0, |_, _, _, _| {});
    assert_eq!(side.bindings[1], next);
    let original_source = f
        .node
        .native_funding_observation(NativeFundingSourceV1::Task(next.task))
        .unwrap();
    let side_source = side
        .node
        .native_funding_observation(NativeFundingSourceV1::Task(next.task))
        .unwrap();
    assert_eq!(side_source.anchor, original_source.anchor);
    assert_eq!(side_source.row, original_source.row);
    let mut appended = false;
    refusal(
        f.node.execute_selected_pft_task_v1(
            &mut f.journal,
            claim,
            &request,
            selection.choice(),
            &candidate(),
            &features(),
            || {
                if !appended && probe.snapshot(claim).unwrap().begun.is_some() {
                    assert_eq!(
                        probe.reserve(&mut side.node, next.clone()).unwrap(),
                        NativeBudgetReplayV1::New
                    );
                    appended = true;
                }
                true
            },
        ),
        "PFT_TASK_READOUT",
    );
    assert!(appended);
    assert!(f.journal.snapshot(claim).unwrap().begun.is_some());
    no_accounting(&f.journal.snapshot(claim).unwrap());
    f.node
        .reconcile_native_task_operation_v2(&f.journal, claim, 1)
        .unwrap();
    assert!(matches!(
        f.node
            .execute_selected_pft_task_v1(
                &mut f.journal,
                claim,
                &request,
                selection.choice(),
                b"{",
                b"{",
                || panic!("a journal append re-authorized the original computation"),
            )
            .unwrap(),
        NativePftTaskOutcomeV1::NoDispatch(NativeBudgetReplayV1::Pending)
    ));
}

#[test]
fn second_writer_is_refused_while_original_node_holds_its_lease() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let claim = f.bindings[0].claim;
    let probe = f.probe();
    let node_path = f.node_path.clone();
    let settings = f.settings.clone();
    let original_head = f.node.active().unwrap();
    let mut refused_writer = false;
    let output = f
        .node
        .execute_selected_pft_task_v1(
            &mut f.journal,
            claim,
            &request,
            selection.choice(),
            &candidate(),
            &features(),
            || {
                if !refused_writer && probe.snapshot(claim).unwrap().begun.is_some() {
                    match Node::open(&node_path, settings.clone(), 1) {
                        Err(error) => assert!(error.to_string().contains("WRITER_BUSY"), "{error}"),
                        Ok(_) => panic!("a concurrent Node writer bypassed the original lease"),
                    }
                    refused_writer = true;
                }
                true
            },
        )
        .unwrap();
    assert!(refused_writer);
    assert!(matches!(output, NativePftTaskOutcomeV1::Computed(_)));
    assert_eq!(f.node.active().unwrap(), original_head);
    no_accounting(&f.journal.snapshot(claim).unwrap());
    // No native head advance occurred here. This is writer exclusion evidence.
}

#[test]
fn actual_head_advance_after_lease_handoff_keeps_old_begin_pending_on_cold_reopen() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let claim = f.bindings[0].claim;
    assert!(matches!(
        f.node
            .execute_selected_pft_task_v1(
                &mut f.journal,
                claim,
                &request,
                selection.choice(),
                &candidate(),
                &features(),
                || true,
            )
            .unwrap(),
        NativePftTaskOutcomeV1::Computed(_)
    ));
    let original_head = f.node.active().unwrap();
    let checkpoint = f.journal.checkpoint().unwrap();
    drop(f.node);
    let mut writer = Node::open(&f.node_path, f.settings.clone(), 1).unwrap();
    append_local_block(&mut writer, Vec::new());
    assert_ne!(writer.active().unwrap(), original_head);
    drop(writer);
    f.node = Node::open(&f.node_path, f.settings.clone(), 1).unwrap();
    assert!(matches!(
        f.node
            .execute_selected_pft_task_v1(
                &mut f.journal,
                claim,
                &request,
                selection.choice(),
                b"{",
                b"{",
                || panic!("cold native head advance recreated an old Begin"),
            )
            .unwrap(),
        NativePftTaskOutcomeV1::NoDispatch(NativeBudgetReplayV1::Pending)
    ));
    assert_eq!(f.journal.checkpoint().unwrap(), checkpoint);
    no_accounting(&f.journal.snapshot(claim).unwrap());
    // This is a real head advance after releasing the old writer, not a claim
    // that another writer changed the head during the original computation.
}

#[test]
fn equal_outputs_under_distinct_real_tasks_keep_distinct_observation_bindings() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::new(&[request.clone(), request.clone()], 2, |_, _, _, _| {});
    let mut outputs = Vec::new();
    for binding in f.bindings.clone() {
        let output = f
            .node
            .execute_selected_pft_task_v1(
                &mut f.journal,
                binding.claim,
                &request,
                selection.choice(),
                &candidate(),
                &features(),
                || true,
            )
            .unwrap();
        let NativePftTaskOutcomeV1::Computed(output) = output else {
            panic!("no new computation")
        };
        outputs.push(output);
    }
    assert_eq!(
        outputs[0].readout().prediction().to_le_bytes(),
        outputs[1].readout().prediction().to_le_bytes()
    );
    assert_ne!(outputs[0].binding().task, outputs[1].binding().task);
    assert_ne!(
        outputs[0].binding().operation,
        outputs[1].binding().operation
    );
    assert_ne!(
        outputs[0].measurement_preimage(),
        outputs[1].measurement_preimage()
    );
    for binding in &f.bindings {
        no_accounting(&f.journal.snapshot(binding.claim).unwrap());
    }
    // Equal numerical values are not evidence of independent or useful work.
}

#[test]
fn a_second_real_journal_cannot_recreate_the_same_nodes_consumed_begin() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let binding = f.bindings[0].clone();
    assert!(matches!(
        f.node
            .execute_selected_pft_task_v1(
                &mut f.journal,
                binding.claim,
                &request,
                selection.choice(),
                &candidate(),
                &features(),
                || true,
            )
            .unwrap(),
        NativePftTaskOutcomeV1::Computed(_)
    ));
    let original = f.journal.checkpoint().unwrap();
    let other_path = f._directory.path().join("second-journal.sqlite");
    let mut other = NativeTaskOperationStoreV2::open(&other_path, configuration(&f.node)).unwrap();
    assert_eq!(
        other.reserve(&mut f.node, binding.clone()).unwrap(),
        NativeBudgetReplayV1::New
    );
    assert_eq!(
        other.begin(&mut f.node, binding.claim).unwrap(),
        NativeBudgetReplayV1::Pending
    );
    assert!(
        !other
            .snapshot(binding.claim)
            .unwrap()
            .begun
            .unwrap()
            .new_execution
    );
    assert!(f
        .node
        .execute_selected_pft_task_v1(
            &mut other,
            binding.claim,
            &request,
            selection.choice(),
            b"{",
            b"{",
            || panic!("another journal recreated a consumed begin"),
        )
        .is_err());
    assert_eq!(f.journal.checkpoint().unwrap(), original);
    no_accounting(&f.journal.snapshot(binding.claim).unwrap());
    no_accounting(&other.snapshot(binding.claim).unwrap());
}

#[test]
fn final_preflight_floor_io_cannot_consume_begin_after_resource_deadline() {
    use crate::cell_adoption_floor_v1::CellAdoptionFloorBindingV1;
    use std::{
        io::{Read, Write},
        os::unix::net::{UnixListener, UnixStream},
        thread,
        time::{Duration, Instant},
    };
    use trnm_checkpoint_store::cell_adoption_floor_v1::UnixCellAdoptionFloorStoreV1;
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let claim = f.bindings[0].claim;
    let before = f.journal.checkpoint().unwrap();
    let pins = f.node.native_task_operation_pins_v1().unwrap();
    let proxy_directory = tempfile::tempdir().unwrap();
    let proxy_path = proxy_directory.path().join("floor-forward.sock");
    let listener = UnixListener::bind(&proxy_path).unwrap();
    listener.set_nonblocking(true).unwrap();
    let actual_socket = selection.floor.client.socket_path().to_path_buf();
    let deadline = Instant::now() + Duration::from_secs(1);
    let proxy = thread::spawn(move || {
        for index in 0..3 {
            let accept_deadline = Instant::now() + Duration::from_secs(5);
            let mut incoming = loop {
                match listener.accept() {
                    Ok((stream, _)) => break stream,
                    Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                        assert!(Instant::now() < accept_deadline, "floor relay timed out");
                        thread::sleep(Duration::from_millis(10));
                    }
                    Err(error) => panic!("floor relay accept: {error}"),
                }
            };
            incoming
                .set_read_timeout(Some(Duration::from_secs(3)))
                .unwrap();
            let mut actual = UnixStream::connect(&actual_socket).unwrap();
            actual
                .set_read_timeout(Some(Duration::from_secs(3)))
                .unwrap();
            let mut request_header = [0; 4];
            incoming.read_exact(&mut request_header).unwrap();
            let request_length = u32::from_be_bytes(request_header) as usize;
            assert!((1..=4096).contains(&request_length));
            let mut request_body = vec![0; request_length];
            incoming.read_exact(&mut request_body).unwrap();
            actual.write_all(&request_header).unwrap();
            actual.write_all(&request_body).unwrap();
            let mut header = [0; 4];
            actual.read_exact(&mut header).unwrap();
            let length = u32::from_be_bytes(header) as usize;
            assert!((1..=4096).contains(&length));
            let mut body = vec![0; length];
            actual.read_exact(&mut body).unwrap();
            if index == 2 {
                // Forward the real unchanged response after the original deadline.
                thread::sleep(
                    deadline.saturating_duration_since(Instant::now()) + Duration::from_millis(1),
                );
            }
            incoming.write_all(&header).unwrap();
            incoming.write_all(&body).unwrap();
        }
        3
    });
    let recovery = CellAdoptionFloorBindingV1::new(
        selection.floor.binding.namespace(),
        UnixCellAdoptionFloorStoreV1::new(&proxy_path)
            .unwrap()
            .with_timeout(Duration::from_secs(3)),
    );
    let choice = PftAdoptionUseV1 {
        selection: CellAdoptionUseV1 {
            owner: &mut selection.owner,
            snapshot: &selection.snapshot,
            execution: &selection.execution,
        },
        recovery: &recovery,
    };
    let mut expired_check_observed = false;
    let result = f.node.execute_selected_pft_task_v1(
        &mut f.journal,
        claim,
        &request,
        choice,
        &candidate(),
        &features(),
        || {
            let current = Instant::now() < deadline;
            expired_check_observed |= !current;
            current
        },
    );
    assert_eq!(proxy.join().unwrap(), 3);
    refusal(result, "PFT_TASK_SELECTION_PREFLIGHT");
    assert!(expired_check_observed);
    assert!(f.journal.snapshot(claim).unwrap().begun.is_none());
    assert_eq!(f.journal.checkpoint().unwrap(), before);
    assert_eq!(f.node.native_task_operation_pins_v1().unwrap(), pins);
    no_accounting(&f.journal.snapshot(claim).unwrap());
    println!("actual last preflight floor response crossed original deadline; Begin not consumed");
}

#[test]
fn invocation_bytes_are_bounded_and_profiles_are_explicit() {
    let first =
        NativePftTaskRequestV1::new(version().commitment(), execution(), expectations()).unwrap();
    let same =
        NativePftTaskRequestV1::new(version().commitment(), execution(), expectations()).unwrap();
    assert_eq!(first.preimage(), same.preimage());
    assert_eq!(first.commitments(), same.commitments());
    assert!(first.preimage().len() <= MAX_REQUEST_PREIMAGE_BYTES);
    for profile in ["pon-native-cell-task-computation-v1", "future-pft-profile"] {
        let mut changed = expectations();
        changed.profile = profile.into();
        assert!(NativePftTaskRequestV1::new(version().commitment(), execution(), changed).is_err());
    }
    let mut rows = expectations();
    rows.input.rows = 257;
    assert!(NativePftTaskRequestV1::new(version().commitment(), execution(), rows).is_err());
    let mut outputs = expectations();
    outputs.model.outputs = 0;
    assert!(NativePftTaskRequestV1::new(version().commitment(), execution(), outputs).is_err());
}

#[test]
fn real_floor_advance_after_new_withholds_output_and_cold_retry_stays_pending() {
    use std::os::unix::fs::PermissionsExt;
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let claim = f.bindings[0].claim;
    let probe = f.probe();
    let copy_dir = tempfile::tempdir().unwrap();
    std::fs::set_permissions(copy_dir.path(), std::fs::Permissions::from_mode(0o700)).unwrap();
    let copy = copy_dir.path().join("adoption-copy.sqlite");
    std::fs::copy(selection._directory.path().join("adoption.sqlite"), &copy).unwrap();
    std::fs::set_permissions(&copy, std::fs::Permissions::from_mode(0o600)).unwrap();
    let before = selection.snapshot.clone();
    let mut other = CellAdoptionOwnerV1::open(&copy, &selection.policy, &before).unwrap();
    let recovery = selection.floor.binding.clone();
    let mut advanced = false;
    refusal(
        f.node.execute_selected_pft_task_v1(
            &mut f.journal,
            claim,
            &request,
            selection.choice(),
            &candidate(),
            &features(),
            || {
                if !advanced && probe.snapshot(claim).unwrap().begun.is_some() {
                    let after = other
                        .decide(
                            [202; 32],
                            &before,
                            CellAdoptionActionV1::Retain,
                            request.version(),
                            [203; 64],
                        )
                        .unwrap()
                        .after()
                        .clone();
                    assert_eq!(
                        recovery.reconcile_committed(&mut other, [202; 32]).unwrap(),
                        after
                    );
                    assert_eq!(after.revision(), before.revision() + 1);
                    assert_eq!(after.selected(), before.selected());
                    advanced = true;
                }
                true
            },
        ),
        "PFT_TASK_READOUT",
    );
    assert!(advanced);
    assert!(
        f.journal
            .snapshot(claim)
            .unwrap()
            .begun
            .as_ref()
            .unwrap()
            .new_execution
    );
    no_accounting(&f.journal.snapshot(claim).unwrap());
    drop(f.node);
    f.node = Node::open(&f.node_path, f.settings.clone(), 1).unwrap();
    let checkpoint = f.journal.checkpoint().unwrap();
    assert!(matches!(
        f.node
            .execute_selected_pft_task_v1(
                &mut f.journal,
                claim,
                &request,
                selection.choice(),
                b"{",
                b"{",
                || panic!("a changed floor caused repeat calculation"),
            )
            .unwrap(),
        NativePftTaskOutcomeV1::NoDispatch(NativeBudgetReplayV1::Pending)
    ));
    assert_eq!(f.journal.checkpoint().unwrap(), checkpoint);
    no_accounting(&f.journal.snapshot(claim).unwrap());
}

#[test]
fn actual_numeric_overflow_after_new_is_pending_not_failed_completion() {
    let mut selection = Selection::new();
    let mut values = json_data("fresh-first.json");
    values["features"][0][0] = serde_json::json!(f64::MAX);
    let feature_bytes = serde_json::to_vec(&values).unwrap();
    let mut expected = expectations();
    expected.input.feature_packet_sha256 = Sha256::digest(&feature_bytes).into();
    let numeric: Vec<u8> = values["features"]
        .as_array()
        .unwrap()
        .iter()
        .flat_map(|row| row.as_array().unwrap().iter())
        .flat_map(|value| value.as_f64().unwrap().to_le_bytes())
        .collect();
    expected.feature_binary_sha256 = Sha256::digest(&numeric).into();
    // Finite authored inputs pass the actual loader; only the product overflows.
    loader::load_pinned_pft(&candidate(), &feature_bytes, &expected).unwrap();
    let request =
        NativePftTaskRequestV1::new(version().commitment(), execution(), expected).unwrap();
    let mut f = NativeFixture::one(&request);
    let claim = f.bindings[0].claim;
    refusal(
        f.node.execute_selected_pft_task_v1(
            &mut f.journal,
            claim,
            &request,
            selection.choice(),
            &candidate(),
            &feature_bytes,
            || true,
        ),
        "ProductOverflow",
    );
    assert!(
        f.journal
            .snapshot(claim)
            .unwrap()
            .begun
            .as_ref()
            .unwrap()
            .new_execution
    );
    no_accounting(&f.journal.snapshot(claim).unwrap());
    drop(f.node);
    f.node = Node::open(&f.node_path, f.settings.clone(), 1).unwrap();
    let checkpoint = f.journal.checkpoint().unwrap();
    assert!(matches!(
        f.node
            .execute_selected_pft_task_v1(
                &mut f.journal,
                claim,
                &request,
                selection.choice(),
                b"{",
                b"{",
                || panic!("overflowing computation was redispatched"),
            )
            .unwrap(),
        NativePftTaskOutcomeV1::NoDispatch(NativeBudgetReplayV1::Pending)
    ));
    assert_eq!(f.journal.checkpoint().unwrap(), checkpoint);
    no_accounting(&f.journal.snapshot(claim).unwrap());
}

#[test]
#[ignore = "subprocess entry used by the real SIGKILL control"]
fn native_pft_begin_child() {
    use crate::cell_adoption_floor_v1::CellAdoptionFloorBindingV1;
    use std::{
        io::{Read, Write},
        os::unix::net::UnixStream,
        time::Duration,
    };
    use trnm_checkpoint_store::cell_adoption_floor_v1::{
        CellAdoptionFloorNamespaceV1, UnixCellAdoptionFloorStoreV1,
    };
    let root =
        PathBuf::from(std::env::var_os("TRNM_NATIVE_PFT_NODE_ROOT").expect("process fixture"));
    let adoption = PathBuf::from(std::env::var_os("TRNM_NATIVE_PFT_ADOPTION").unwrap());
    let socket = PathBuf::from(std::env::var_os("TRNM_NATIVE_PFT_FLOOR_SOCKET").unwrap());
    let control = PathBuf::from(std::env::var_os("TRNM_NATIVE_PFT_CONTROL").unwrap());
    let settings = Settings::development_with_funded_service_contract_v1(
        Some(1),
        "native-public-evaluation-dev-v1",
        continuity_v1::PROFILE,
    )
    .unwrap();
    let mut node = Node::open(&root.join("node"), settings, 1).unwrap();
    let mut journal =
        NativeTaskOperationStoreV2::open(&root.join("journal.sqlite"), configuration(&node))
            .unwrap();
    let probe =
        NativeTaskOperationStoreV2::open(&root.join("journal.sqlite"), configuration(&node))
            .unwrap();
    let version = version();
    let execution = execution();
    let boundary = CellModelUpdateBoundaryV1::new(
        &version,
        vec![CellFileRoleV1::Base],
        execution.clone(),
        1_000_000,
        64,
    )
    .unwrap();
    let policy = CellAdoptionPolicyV1::new([111; 32], [112; 32], [113; 32], boundary).unwrap();
    let namespace = CellAdoptionFloorNamespaceV1::new([113; 32], policy.digest()).unwrap();
    let recovery = CellAdoptionFloorBindingV1::new(
        namespace,
        UnixCellAdoptionFloorStoreV1::new(socket).unwrap(),
    );
    let snapshot = recovery.load_recovery_floor().unwrap();
    let mut owner = CellAdoptionOwnerV1::open(&adoption, &policy, &snapshot).unwrap();
    let request =
        NativePftTaskRequestV1::new(version.commitment(), execution.clone(), expectations())
            .unwrap();
    let choice = PftAdoptionUseV1 {
        selection: CellAdoptionUseV1 {
            owner: &mut owner,
            snapshot: &snapshot,
            execution: &execution,
        },
        recovery: &recovery,
    };
    let result = node.execute_selected_pft_task_v1(
        &mut journal,
        [31; 32],
        &request,
        choice,
        &candidate(),
        &features(),
        || {
            if let Some(begun) = probe.snapshot([31; 32]).unwrap().begun {
                assert!(begun.new_execution);
                let mut stream = UnixStream::connect(&control).unwrap();
                stream.write_all(b"R").unwrap();
                stream
                    .set_read_timeout(Some(Duration::from_secs(15)))
                    .unwrap();
                let mut release = [0];
                stream.read_exact(&mut release).unwrap();
                panic!("SIGKILL barrier unexpectedly released");
            }
            true
        },
    );
    panic!("child escaped the after-New barrier: {}", result.is_ok());
}

#[test]
fn sigkill_after_actual_new_recovers_original_pending_without_dispatch() {
    use std::{
        fs::OpenOptions,
        io::Read,
        os::unix::{net::UnixListener, process::ExitStatusExt},
        process::{Command, Stdio},
        thread,
        time::{Duration, Instant},
    };
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let claim = f.bindings[0].claim;
    let control = f._directory.path().join("begin-control.sock");
    let listener = UnixListener::bind(&control).unwrap();
    listener.set_nonblocking(true).unwrap();
    let log_path = f._directory.path().join("begin-child.log");
    let log = OpenOptions::new()
        .create_new(true)
        .write(true)
        .open(&log_path)
        .unwrap();
    let exact = format!(
        "{}::native_pft_begin_child",
        module_path!().split_once("::").unwrap().1
    );
    // The actual child must acquire the existing exclusive Node writer lease.
    // The parent releases it normally; no lock or guard is bypassed.
    drop(f.node);
    let mut child = Command::new(std::env::current_exe().unwrap())
        .args(["--exact", &exact, "--ignored", "--nocapture"])
        .env("TRNM_NATIVE_PFT_NODE_ROOT", f._directory.path())
        .env(
            "TRNM_NATIVE_PFT_ADOPTION",
            selection._directory.path().join("adoption.sqlite"),
        )
        .env(
            "TRNM_NATIVE_PFT_FLOOR_SOCKET",
            selection.floor.client.socket_path(),
        )
        .env("TRNM_NATIVE_PFT_CONTROL", &control)
        .stdout(Stdio::from(log.try_clone().unwrap()))
        .stderr(Stdio::from(log))
        .spawn()
        .unwrap();
    let deadline = Instant::now() + Duration::from_secs(15);
    let mut stream = loop {
        match listener.accept() {
            Ok((stream, _)) => break stream,
            Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                if let Some(status) = child.try_wait().unwrap() {
                    panic!(
                        "child exited {status}: {}",
                        std::fs::read_to_string(&log_path).unwrap()
                    );
                }
                if Instant::now() >= deadline {
                    child.kill().unwrap();
                    child.wait().unwrap();
                    panic!(
                        "after-New barrier timed out: {}",
                        std::fs::read_to_string(&log_path).unwrap()
                    );
                }
                thread::sleep(Duration::from_millis(10));
            }
            Err(error) => panic!("begin control listener: {error}"),
        }
    };
    stream
        .set_read_timeout(Some(Duration::from_secs(5)))
        .unwrap();
    let mut ready = [0];
    stream.read_exact(&mut ready).unwrap();
    assert_eq!(ready, *b"R");
    let begun = f.journal.snapshot(claim).unwrap().begun.unwrap();
    assert!(begun.new_execution);
    child.kill().unwrap();
    assert_eq!(child.wait().unwrap().signal(), Some(9));
    f.node = Node::open(&f.node_path, f.settings.clone(), 1).unwrap();
    drop(f.journal);
    f.journal = NativeTaskOperationStoreV2::open(&f.journal_path, configuration(&f.node)).unwrap();
    f.node
        .reconcile_native_task_operation_v2(&f.journal, claim, 1)
        .unwrap();
    let checkpoint = f.journal.checkpoint().unwrap();
    assert_eq!(f.journal.snapshot(claim).unwrap().begun, Some(begun));
    assert!(matches!(
        f.node
            .execute_selected_pft_task_v1(
                &mut f.journal,
                claim,
                &request,
                selection.choice(),
                b"{",
                b"{",
                || panic!("a killed process was automatically redispatched"),
            )
            .unwrap(),
        NativePftTaskOutcomeV1::NoDispatch(NativeBudgetReplayV1::Pending)
    ));
    assert_eq!(f.journal.checkpoint().unwrap(), checkpoint);
    no_accounting(&f.journal.snapshot(claim).unwrap());
    println!("actual task New -> SIGKILL=9 -> cold original owners -> same claim Pending; redispatch=0 cost=none completion=none payment=none");
}

#[test]
fn original_node_begin_without_journal_event_recovers_pending_before_pft() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let binding = f.bindings[0].clone();
    let begun = NativeTaskOperationOwnerV2::begin_task_operation_v2(&mut f.node, &binding).unwrap();
    assert!(begun.new_execution);
    assert!(f.journal.snapshot(binding.claim).unwrap().begun.is_none());
    // A real Node-only durable cut must not require fresh input or online floor.
    selection.floor.stop();
    drop(f.node);
    f.node = Node::open(&f.node_path, f.settings.clone(), 1).unwrap();
    let result = f
        .node
        .execute_selected_pft_task_v1(
            &mut f.journal,
            binding.claim,
            &request,
            selection.choice(),
            b"{",
            b"{",
            || panic!("native-only Begin was mistaken for a fresh computation"),
        )
        .unwrap();
    assert!(matches!(
        result,
        NativePftTaskOutcomeV1::NoDispatch(NativeBudgetReplayV1::Pending)
    ));
    let snapshot = f.journal.snapshot(binding.claim).unwrap();
    assert!(!snapshot.begun.as_ref().unwrap().new_execution);
    assert_eq!(snapshot.begun.as_ref().unwrap().contract, begun.contract);
    no_accounting(&snapshot);
}

#[test]
fn actual_task_requires_original_reservation_and_reconciliation_before_dispatch() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::new(std::slice::from_ref(&request), 0, |_, _, _, _| {});
    let binding = f.bindings[0].clone();
    let claim = binding.claim;
    refusal(
        f.node.execute_selected_pft_task_v1(
            &mut f.journal,
            claim,
            &request,
            selection.choice(),
            &candidate(),
            &features(),
            || panic!("funded task existence alone dispatched computation"),
        ),
        "PFT_TASK_RECONCILIATION_REQUIRED",
    );
    assert_eq!(
        f.journal.reserve(&mut f.node, binding).unwrap(),
        NativeBudgetReplayV1::New
    );
    refusal(
        f.node.execute_selected_pft_task_v1(
            &mut f.journal,
            claim,
            &request,
            selection.choice(),
            &candidate(),
            &features(),
            || panic!("unreconciled reservation dispatched computation"),
        ),
        "PFT_TASK_RECONCILIATION_REQUIRED",
    );
    assert!(f.journal.snapshot(claim).unwrap().begun.is_none());
    f.node
        .reconcile_native_task_operation_v2(&f.journal, claim, 1)
        .unwrap();
    assert!(matches!(
        f.node
            .execute_selected_pft_task_v1(
                &mut f.journal,
                claim,
                &request,
                selection.choice(),
                &candidate(),
                &features(),
                || true,
            )
            .unwrap(),
        NativePftTaskOutcomeV1::Computed(_)
    ));
    no_accounting(&f.journal.snapshot(claim).unwrap());
}
