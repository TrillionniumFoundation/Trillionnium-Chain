//! Real signed native funding with a separately durable M12 resource/effect
//! journal. Branch changes never restore local physical budgets or dispatch rights.
use super::*;
use crate::{consensus, development_public};
use serde_json::json;
use std::path::Path;
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_mvcc_fee::continuity_v1;
use trnm_protocol::pon_wire::{hash, Envelope, Hash};
use trnm_service_settlement::native_budget::*;

fn public(who: u64) -> Hash {
    development_public(who).unwrap()
}
fn settings(backend: StateBackend) -> crate::Settings {
    let base = crate::Settings::development_with_profiles(
        Some(1),
        "native-public-evaluation-dev-v1",
        continuity_v1::PROFILE,
    )
    .unwrap();
    if backend == StateBackend::PermanentAccountGrowthV2 {
        base.with_permanent_account_growth_v2("native-budget-bridge-v2")
            .unwrap()
    } else {
        base
    }
}
fn open(path: &Path, backend: StateBackend) -> Node {
    match backend {
        StateBackend::PqNetworkV2 | StateBackend::PqContinuousV3 | StateBackend::PqWitnessV4 => {
            panic!("use the independently pinned PQ network fixture")
        }
        StateBackend::Legacy => Node::open(path, settings(backend), 1).unwrap(),
        StateBackend::AuthenticatedV1 => {
            Node::open_with_authenticated_state(path, settings(backend), 1).unwrap()
        }
        StateBackend::PermanentAccountGrowthV2 => {
            Node::open_with_permanent_account_growth_v2(path, settings(backend)).unwrap()
        }
    }
}
fn signed(
    settings: &crate::Settings,
    sender: u64,
    nonce: u64,
    tag: u8,
    payload: Vec<u8>,
) -> Vec<u8> {
    let mut tx = Envelope {
        network: settings.network(),
        sender: public(sender),
        nonce,
        expiry: 2000,
        fee_limit: 1_000_000,
        tag,
        payload,
        signature: [0; 64],
    };
    let key = signing_key_from_hex(&hex::encode(hash(
        b"DEV-ONLY-KEY",
        &[&sender.to_le_bytes()],
    )))
    .unwrap();
    tx.signature = hex::decode(sign_hex(&key, &tx.signing_digest().unwrap()))
        .unwrap()
        .try_into()
        .unwrap();
    tx.encode().unwrap()
}
fn mine(node: &mut Node, parent: Hash, transactions: Vec<Vec<u8>>) -> Hash {
    let height = node.record(parent).unwrap().height + 1;
    let id = if node.state_backend == StateBackend::PermanentAccountGrowthV2 {
        let packet = node
            .make_growth_consensus_maintenance(
                parent,
                transactions,
                public(3),
                1 + height * 10,
                4096,
            )
            .unwrap();
        node.admit_growth(&packet, 100_000).unwrap()
    } else {
        let packet = node
            .make_consensus_maintenance(parent, transactions, public(3), 1 + height * 10, 4096)
            .unwrap();
        node.admit(&packet, 100_000).unwrap()
    };
    node.activate(id).unwrap();
    id
}
fn reserve_task(
    settings: &crate::Settings,
    nonce: u64,
    amount: u64,
    deadline: u64,
) -> (Hash, Vec<u8>) {
    let task = hash(
        b"task-instance-v3",
        &[
            &settings.network(),
            &settings.parameters(),
            &public(0),
            &nonce.to_le_bytes(),
            &public(1),
            &amount.to_le_bytes(),
            &deadline.to_le_bytes(),
        ],
    );
    let mut payload = task.to_vec();
    payload.extend(public(1));
    payload.extend(amount.to_le_bytes());
    payload.extend(deadline.to_le_bytes());
    (task, signed(settings, 0, nonce, 2, payload))
}
fn configuration(node: &Node) -> NativeBudgetConfigV1 {
    NativeBudgetConfigV1 {
        network: node.settings.network(),
        parameters: node.settings.parameters(),
        genesis: node.settings.genesis(),
        max_records: 32,
    }
}
fn balance(node: &Node, owner: Hash) -> u64 {
    if node.state_backend == StateBackend::PermanentAccountGrowthV2 {
        node.growth_account(node.active().unwrap().0, owner)
            .unwrap()
            .unwrap()
            .balance
    } else {
        node.read_active().unwrap().2[&format!("account:{}", hex::encode(owner))]["balance"]
            .as_u64()
            .unwrap()
    }
}

#[test]
fn native_budget_bridge_signed_escrow_anchor_reorg_and_unknown_effect_replay() {
    for backend in [
        StateBackend::Legacy,
        StateBackend::AuthenticatedV1,
        StateBackend::PermanentAccountGrowthV2,
    ] {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("node");
        let journal = dir.path().join("budgets.sqlite");
        let mut node = open(&path, backend);
        let settings = node.settings.clone();
        let genesis = settings.genesis();
        let original_balance = balance(&node, public(0));
        let (task, tx) = reserve_task(&settings, 1, 1_000, 20);
        let tip = mine(&mut node, genesis, vec![tx]);
        assert!(balance(&node, public(0)) < original_balance - 1_000);
        let source = NativeFundingSourceV1::Task(task);
        let observed = node.observe_funding(source).unwrap();
        assert_eq!(observed.anchor.block, tip);
        assert_eq!(observed.anchor.height, 1);
        assert_eq!(observed.anchor.state_root, node.record(tip).unwrap().root);
        assert_eq!(observed.row.as_ref().unwrap()["remaining"], 1_000);
        assert!(node
            .observe_funding(NativeFundingSourceV1::Task([255; 32]))
            .unwrap()
            .row
            .is_none());
        let mut budgets = NativeBudgetStoreV1::open(&journal, configuration(&node)).unwrap();
        let policy = NativeBudgetPolicyV1 {
            budget: [50; 32],
            source,
            monetary_cap: 1_000,
            deadline: 19,
            resource_cap: NativeBudgetResourcesV1::Storage {
                retained_bytes: 100,
                retained_byte_blocks: 1_000,
            },
            max_inflight: 1,
        };
        budgets.open_budget(&mut node, policy.clone()).unwrap();
        let claim = NativeBudgetClaimV1 {
            claim: [51; 32],
            budget: policy.budget,
            subject: [52; 32],
            beneficiary: public(1),
            monetary_reservation: 1_000,
            resource_reservation: NativeBudgetResourcesV1::Storage {
                retained_bytes: 40,
                retained_byte_blocks: 400,
            },
        };
        budgets.reserve(&mut node, claim.clone()).unwrap();
        assert_eq!(
            budgets
                .begin_effect(&mut node, claim.claim, [53; 32], [54; 32])
                .unwrap(),
            NativeBudgetReplayV1::New
        );
        budgets
            .record_resources(claim.claim, NativeResourceOutcomeV1::Unknown, None)
            .unwrap();
        let local = budgets.report().unwrap();
        assert_eq!(
            local["budgets"][0]["resource_charge"],
            json!([40, 400, 0, 0])
        );
        let first = mine(&mut node, genesis, vec![]);
        let fork = mine(&mut node, first, vec![]);
        assert_eq!(node.active().unwrap().0, fork);
        assert!(node.observe_funding(source).unwrap().row.is_none());
        assert_eq!(balance(&node, public(0)), original_balance);
        let config = configuration(&node);
        drop(budgets);
        drop(node);
        let mut node = open(&path, backend);
        let mut budgets = NativeBudgetStoreV1::open(&journal, config).unwrap();
        assert_eq!(budgets.report().unwrap(), local);
        assert_eq!(
            budgets
                .begin_effect(&mut node, claim.claim, [53; 32], [54; 32])
                .unwrap(),
            NativeBudgetReplayV1::Pending
        );
        assert!(budgets
            .begin_effect(&mut node, claim.claim, [53; 32], [99; 32])
            .is_err());
        let mut second = claim.clone();
        second.claim = [61; 32];
        second.subject = [62; 32];
        assert!(budgets.reserve(&mut node, second).is_err());
        assert_eq!(budgets.report().unwrap(), local);
        assert_eq!(
            node.record(fork).unwrap().work,
            consensus::required_work(node.settings.target("initial_target_hex").unwrap())
                .unwrap()
                .checked_add(
                    consensus::required_work(node.settings.target("initial_target_hex").unwrap())
                        .unwrap()
                )
                .unwrap()
        );
    }
}

fn transaction_id(raw: &[u8]) -> Hash {
    Envelope::decode(raw).unwrap().id().unwrap()
}
fn transfer(
    settings: &crate::Settings,
    sender: u64,
    nonce: u64,
    recipient: u64,
    amount: u64,
) -> Vec<u8> {
    let mut payload = public(recipient).to_vec();
    payload.extend(amount.to_le_bytes());
    signed(settings, sender, nonce, 1, payload)
}
fn exact_fee(settings: &crate::Settings, raw: &[u8]) -> u64 {
    let tag = Envelope::decode(raw).unwrap().tag;
    settings.app.fees[tag as usize] + (raw.len() as u64) * settings.limit("byte_fee_units").unwrap()
}
fn working(node: &Node) -> trnm_mvcc_fee::pon_executor::State {
    if node.state_backend == StateBackend::PermanentAccountGrowthV2 {
        node.growth_current_working().unwrap().working
    } else {
        node.read_active().unwrap().2
    }
}

/// The foreign writer commits only when the reader has completed all replay
/// work and is about to release its SQLite snapshot. No production test hook,
/// timing sleep or replacement verifier is used.
fn late_money_observation(backend: StateBackend, payment: bool, context_change: bool) {
    use rusqlite::hooks::{AuthAction, AuthContext, Authorization, TransactionOperation};
    use std::sync::{
        atomic::{AtomicUsize, Ordering},
        Arc,
    };

    let dir = tempfile::tempdir().unwrap();
    let node_path = dir.path().join("node");
    let mut node = open(&node_path, backend);
    let settings = node.settings.clone();
    let (task, reserve) = reserve_task(&settings, 1, 2_000, 20);
    let first = mine(&mut node, settings.genesis(), vec![reserve]);
    let source = NativeFundingSourceV1::Task(task);
    let output = [231; 32];
    let mut payload = task.to_vec();
    payload.extend(output);
    let receipt = signed(&settings, 1, 1, 4, payload.clone());
    let settle = signed(&settings, 0, 2, 5, payload);
    let operation = transaction_id(&settle);
    let settled = mine(&mut node, first, vec![receipt, settle]);
    let query = NativePaymentQueryV1 {
        source,
        subject: output,
        beneficiary: public(1),
        operation,
        maximum_gross_units: 2_000,
    };
    // This is an actual accepted signed native payment, not a caller claim.
    assert_eq!(
        node.native_payment_observation(&query)
            .unwrap()
            .anchor
            .block,
        settled
    );
    assert_eq!(
        node.native_funding_observation(source)
            .unwrap()
            .row
            .unwrap()["remaining"],
        0
    );
    let original_generation = node.active().unwrap().1;
    let reader_writes = node.db.total_changes();
    let foreign = rusqlite::Connection::open(node_path.join("native.sqlite")).unwrap();
    let committed = Arc::new(AtomicUsize::new(0));
    let witness = Arc::clone(&committed);
    node.db
        .authorizer(Some(move |context: AuthContext<'_>| {
            if matches!(
                context.action,
                AuthAction::Transaction {
                    operation: TransactionOperation::Rollback
                }
            ) && witness.load(Ordering::SeqCst) == 0
            {
                let sql = if context_change {
                    "UPDATE metadata SET value=X'01' WHERE key='parameters'"
                } else {
                    "UPDATE active SET generation=generation+1 WHERE singleton=1"
                };
                let changed = foreign.execute(sql, []).unwrap();
                assert_eq!(changed, 1);
                assert!(foreign.is_autocommit());
                witness.store(1, Ordering::SeqCst);
            }
            Authorization::Allow
        }))
        .unwrap();
    let result = if payment {
        node.native_payment_observation(&query).map(|_| ())
    } else {
        node.native_funding_observation(source).map(|_| ())
    };
    node.db
        .authorizer(None::<fn(AuthContext<'_>) -> Authorization>)
        .unwrap();
    assert_eq!(
        committed.load(Ordering::SeqCst),
        1,
        "the late WAL commit actually ran"
    );
    assert_eq!(
        node.db.total_changes(),
        reader_writes,
        "observation must issue no writes"
    );
    let expected = if context_change {
        "STORAGE_CONTEXT"
    } else {
        "NATIVE_MONEY_OBSERVATION_EPOCH_CHANGED"
    };
    assert_eq!(
        result
            .expect_err("a result from the old snapshot escaped after a foreign commit")
            .to_string(),
        expected
    );
    // Repair only the deliberate fixture corruption and make a fresh read.
    // The observer itself neither rewinds anything nor creates a replacement.
    let repair = rusqlite::Connection::open(node_path.join("native.sqlite")).unwrap();
    if context_change {
        repair
            .execute(
                "UPDATE metadata SET value=?1 WHERE key='parameters'",
                [settings.parameters().as_slice()],
            )
            .unwrap();
    } else {
        repair
            .execute(
                "UPDATE active SET generation=?1 WHERE singleton=1",
                [original_generation],
            )
            .unwrap();
    }
    let current = node.native_payment_observation(&query).unwrap();
    assert_eq!(current.operation, operation);
    assert_eq!(current.gross_escrow_debit, 2_000);
    assert_eq!(current.beneficiary_credit, 2_000);
    assert_eq!(
        node.native_funding_observation(source)
            .unwrap()
            .row
            .unwrap()["remaining"],
        0
    );
}

#[test]
fn native_funding_legacy_rejects_late_generation_commit() {
    late_money_observation(StateBackend::Legacy, false, false);
}
#[test]
fn native_funding_authenticated_rejects_late_generation_commit() {
    late_money_observation(StateBackend::AuthenticatedV1, false, false);
}
#[test]
fn native_payment_legacy_rejects_late_generation_commit() {
    late_money_observation(StateBackend::Legacy, true, false);
}
#[test]
fn native_payment_authenticated_rejects_late_generation_commit() {
    late_money_observation(StateBackend::AuthenticatedV1, true, false);
}
#[test]
fn native_funding_rejects_late_context_replacement() {
    late_money_observation(StateBackend::Legacy, false, true);
}
#[test]
fn native_payment_rejects_late_context_replacement() {
    late_money_observation(StateBackend::Legacy, true, true);
}

#[test]
fn native_payment_bridge_task_exact_signed_transition_net_balance_and_reorg() {
    for backend in [
        StateBackend::Legacy,
        StateBackend::AuthenticatedV1,
        StateBackend::PermanentAccountGrowthV2,
    ] {
        let dir = tempfile::tempdir().unwrap();
        let node_path = dir.path().join("node");
        let journal = dir.path().join("budgets.sqlite");
        let mut node = open(&node_path, backend);
        let settings = node.settings.clone();
        let (task, reserve) = reserve_task(&settings, 1, 2_000, 20);
        let genesis = settings.genesis();
        let first = mine(&mut node, genesis, vec![reserve]);
        let source = NativeFundingSourceV1::Task(task);
        let output = [71; 32];
        let mut payload = task.to_vec();
        payload.extend(output);
        let receipt = signed(&settings, 1, 1, 4, payload.clone());
        let settle = signed(&settings, 0, 2, 5, payload);
        let operation = transaction_id(&settle);
        let spend = transfer(&settings, 1, 2, 2, 300);
        let provider_before = balance(&node, public(1));
        let mut budgets = NativeBudgetStoreV1::open(&journal, configuration(&node)).unwrap();
        let policy = NativeBudgetPolicyV1 {
            budget: [72; 32],
            source,
            monetary_cap: 2_000,
            deadline: 19,
            resource_cap: NativeBudgetResourcesV1::Storage {
                retained_bytes: 100,
                retained_byte_blocks: 1_000,
            },
            max_inflight: 1,
        };
        budgets.open_budget(&mut node, policy.clone()).unwrap();
        let claim = NativeBudgetClaimV1 {
            claim: [73; 32],
            budget: policy.budget,
            subject: output,
            beneficiary: public(1),
            monetary_reservation: 2_000,
            resource_reservation: NativeBudgetResourcesV1::Storage {
                retained_bytes: 40,
                retained_byte_blocks: 400,
            },
        };
        budgets.reserve(&mut node, claim.clone()).unwrap();
        assert_eq!(
            budgets
                .begin_effect(&mut node, claim.claim, [74; 32], [75; 32])
                .unwrap(),
            NativeBudgetReplayV1::New
        );
        budgets
            .complete_effect(claim.claim, [74; 32], [76; 32])
            .unwrap();
        budgets
            .record_resources(
                claim.claim,
                NativeResourceOutcomeV1::Positive,
                Some(claim.resource_reservation.clone()),
            )
            .unwrap();
        let query = NativePaymentQueryV1 {
            source,
            subject: output,
            beneficiary: public(1),
            operation,
            maximum_gross_units: 2_000,
        };
        assert!(
            node.observe_payment(&query).is_err(),
            "a signed but unconfirmed transaction is not payment"
        );
        assert!(budgets
            .record_native_payment(&mut node, claim.claim, operation)
            .is_err());
        let actual_fees = exact_fee(&settings, &receipt) + exact_fee(&settings, &spend);
        let settled = mine(&mut node, first, vec![receipt, settle, spend]);
        assert_eq!(
            balance(&node, public(1)),
            provider_before + 2_000 - 300 - actual_fees
        );
        let observed = node.observe_payment(&query).unwrap();
        assert_eq!(observed.anchor.block, settled);
        assert_eq!(observed.gross_escrow_debit, 2_000);
        assert_eq!(
            observed.beneficiary_credit, 2_000,
            "the exact credit differs from the account net change"
        );
        let mut wrong = query.clone();
        wrong.subject = [77; 32];
        assert!(node.observe_payment(&wrong).is_err());
        wrong = query.clone();
        wrong.beneficiary = public(2);
        assert!(node.observe_payment(&wrong).is_err());
        wrong = query.clone();
        wrong.maximum_gross_units = 1_999;
        assert!(node.observe_payment(&wrong).is_err());
        wrong = query.clone();
        wrong.operation = [78; 32];
        assert!(node.observe_payment(&wrong).is_err());
        assert_eq!(
            budgets
                .record_native_payment(&mut node, claim.claim, operation)
                .unwrap(),
            NativeBudgetReplayV1::New
        );
        assert_eq!(
            budgets
                .record_native_payment(&mut node, claim.claim, operation)
                .unwrap(),
            NativeBudgetReplayV1::Done
        );
        let report = budgets.report().unwrap();
        assert_eq!(
            report["budgets"][0]["historically_observed_native_gross_debit"],
            2_000
        );
        let readback = budgets
            .reobserve_native_payment(&mut node, claim.claim)
            .unwrap();
        assert_eq!(readback.historical, observed);
        assert_eq!(readback.observed, observed);
        assert_eq!(budgets.report().unwrap(), report);
        let fork_a = mine(&mut node, first, vec![]);
        let fork = mine(&mut node, fork_a, vec![]);
        assert_eq!(node.active().unwrap().0, fork);
        assert!(node.observe_payment(&query).is_err());
        assert!(budgets
            .reobserve_native_payment(&mut node, claim.claim)
            .is_err());
        assert_eq!(budgets.report().unwrap(), report);
        assert_eq!(
            node.observe_funding(source).unwrap().row.unwrap()["remaining"],
            2_000
        );
        assert_eq!(balance(&node, public(1)), provider_before);
        let config = configuration(&node);
        drop(budgets);
        drop(node);
        let mut node = open(&node_path, backend);
        let mut budgets = NativeBudgetStoreV1::open(&journal, config).unwrap();
        assert!(node.observe_payment(&query).is_err());
        assert!(budgets
            .reobserve_native_payment(&mut node, claim.claim)
            .is_err());
        assert_eq!(budgets.report().unwrap(), report);
        assert_eq!(
            budgets
                .begin_effect(&mut node, claim.claim, [74; 32], [75; 32])
                .unwrap(),
            NativeBudgetReplayV1::Done
        );
        assert_eq!(
            budgets
                .record_native_payment(&mut node, claim.claim, operation)
                .unwrap(),
            NativeBudgetReplayV1::Done
        );
        assert_eq!(
            balance(&node, public(1)),
            provider_before,
            "historical replay issues no replacement payment"
        );
        // The same signed payment may reappear on a heavier branch. This
        // reobservation updates only the returned anchor: no new claim, credit,
        // physical effect or historical journal event is created.
        let restored_a = mine(&mut node, settled, vec![]);
        let restored = mine(&mut node, restored_a, vec![]);
        assert_eq!(node.active().unwrap().0, restored);
        let readback = budgets
            .reobserve_native_payment(&mut node, claim.claim)
            .unwrap();
        assert_eq!(readback.historical, observed);
        assert_eq!(readback.observed.anchor.block, restored);
        assert!(readback.observed.anchor.generation > observed.anchor.generation);
        assert_eq!(readback.observed.operation, operation);
        assert_eq!(readback.observed.gross_escrow_debit, 2_000);
        assert_eq!(readback.observed.beneficiary_credit, 2_000);
        assert_eq!(budgets.report().unwrap(), report);
        assert_eq!(
            balance(&node, public(1)),
            provider_before + 2_000 - 300 - actual_fees
        );
        let mut duplicate = claim;
        duplicate.claim = [79; 32];
        assert!(budgets.reserve(&mut node, duplicate).is_err());
    }
}

fn reserve_quota(settings: &crate::Settings, units: u64, deadline: u64) -> (Hash, Vec<u8>) {
    let quota = hash(
        b"quota-instance-v3",
        &[
            &settings.network(),
            &settings.parameters(),
            &public(0),
            &1u64.to_le_bytes(),
            &public(2),
            &public(1),
            &units.to_le_bytes(),
            &deadline.to_le_bytes(),
        ],
    );
    let mut payload = quota.to_vec();
    payload.extend(public(2));
    payload.extend(public(1));
    payload.extend(units.to_le_bytes());
    payload.extend(deadline.to_le_bytes());
    (quota, signed(settings, 0, 1, 10, payload))
}
fn use_quota(
    settings: &crate::Settings,
    quota: Hash,
    nonce: u64,
    units: u64,
    result: Hash,
) -> Vec<u8> {
    let digest = hash(
        b"use",
        &[
            &settings.network(),
            &settings.parameters(),
            &quota,
            &public(1),
            &nonce.to_le_bytes(),
            &units.to_le_bytes(),
            &result,
        ],
    );
    let key =
        signing_key_from_hex(&hex::encode(hash(b"DEV-ONLY-KEY", &[&2u64.to_le_bytes()]))).unwrap();
    let mut payload = quota.to_vec();
    payload.extend(units.to_le_bytes());
    payload.extend(result);
    payload.extend(hex::decode(sign_hex(&key, &digest)).unwrap());
    signed(settings, 1, nonce, 11, payload)
}
#[test]
fn native_payment_bridge_quota_exact_consumer_authorized_operations_and_native_fees() {
    for backend in [
        StateBackend::Legacy,
        StateBackend::AuthenticatedV1,
        StateBackend::PermanentAccountGrowthV2,
    ] {
        let dir = tempfile::tempdir().unwrap();
        let mut node = open(&dir.path().join("node"), backend);
        let settings = node.settings.clone();
        let (quota, reservation) = reserve_quota(&settings, 3, 20);
        let genesis = settings.genesis();
        let first = mine(&mut node, genesis, vec![reservation]);
        let source = NativeFundingSourceV1::Quota(quota);
        let unit_price = settings.limit("quota_unit_price").unwrap();
        let a = use_quota(&settings, quota, 1, 1, [81; 32]);
        let b = use_quota(&settings, quota, 2, 1, [82; 32]);
        let operation = transaction_id(&a);
        let operation_b = transaction_id(&b);
        let fee_a = exact_fee(&settings, &a);
        let fee_b = exact_fee(&settings, &b);
        let before = balance(&node, public(1));
        let spend = transfer(&settings, 1, 3, 0, 100);
        let spend_fee = exact_fee(&settings, &spend);
        let mut budgets =
            NativeBudgetStoreV1::open(&dir.path().join("budgets.sqlite"), configuration(&node))
                .unwrap();
        let policy = NativeBudgetPolicyV1 {
            budget: [83; 32],
            source,
            monetary_cap: 3 * unit_price,
            deadline: 19,
            resource_cap: NativeBudgetResourcesV1::Serving {
                inference_cpu_ns: 1_000,
                output_tokens: 100,
            },
            max_inflight: 1,
        };
        budgets.open_budget(&mut node, policy.clone()).unwrap();
        let claim = NativeBudgetClaimV1 {
            claim: [84; 32],
            budget: policy.budget,
            subject: [81; 32],
            beneficiary: public(1),
            monetary_reservation: unit_price,
            resource_reservation: NativeBudgetResourcesV1::Serving {
                inference_cpu_ns: 100,
                output_tokens: 10,
            },
        };
        budgets.reserve(&mut node, claim.clone()).unwrap();
        budgets
            .begin_effect(&mut node, claim.claim, [85; 32], [86; 32])
            .unwrap();
        budgets
            .complete_effect(claim.claim, [85; 32], [87; 32])
            .unwrap();
        budgets
            .record_resources(
                claim.claim,
                NativeResourceOutcomeV1::Positive,
                Some(claim.resource_reservation.clone()),
            )
            .unwrap();
        let query = NativePaymentQueryV1 {
            source,
            subject: [81; 32],
            beneficiary: public(1),
            operation,
            maximum_gross_units: unit_price,
        };
        assert!(node.observe_payment(&query).is_err());
        mine(&mut node, first, vec![a, b, spend]);
        assert_eq!(
            balance(&node, public(1)),
            before + 2 * unit_price - fee_a - fee_b - 100 - spend_fee
        );
        let payment = node.observe_payment(&query).unwrap();
        assert_eq!(payment.gross_escrow_debit, unit_price);
        assert_eq!(payment.beneficiary_credit, unit_price - fee_a);
        let mut second = query.clone();
        second.subject = [82; 32];
        second.operation = operation_b;
        let payment_b = node.observe_payment(&second).unwrap();
        assert_eq!(payment_b.beneficiary_credit, unit_price - fee_b);
        second.subject = query.subject;
        assert!(
            node.observe_payment(&second).is_err(),
            "a second real use cannot prove the first result"
        );
        let mut wrong = query.clone();
        wrong.beneficiary = public(2);
        assert!(node.observe_payment(&wrong).is_err());
        wrong = query.clone();
        wrong.maximum_gross_units = unit_price - 1;
        assert!(node.observe_payment(&wrong).is_err());
        assert_eq!(
            budgets
                .record_native_payment(&mut node, claim.claim, operation)
                .unwrap(),
            NativeBudgetReplayV1::New
        );
        assert_eq!(
            budgets.report().unwrap()["budgets"][0]["historically_observed_beneficiary_credit"],
            unit_price - fee_a
        );
    }
}

#[test]
fn native_payment_bridge_evaluated_release_claim_and_individual_reward_maturity() {
    exercise_evaluated_release(false, None);
}

#[test]
#[ignore = "explicit first release claim after reopening a mature development ledger"]
fn first_release_claim_after_mature_reopen_reconciles_balance_and_reward() {
    exercise_evaluated_release(true, None);
}

// Every child creates a fresh Node handle. The parent waits for successful
// process exit before starting the next reader or writer in that directory.
#[test]
#[ignore = "isolated development ledger, four distinct processes per backend"]
fn first_release_claim_replays_across_distinct_processes() {
    use std::process::{Command, Stdio};
    const SELECTOR: &str =
        "store::funding::tests::first_release_claim_replays_across_distinct_processes";
    const PHASE: &str = "TRNM_TEST_RELEASE_PROCESS_PHASE";
    const BACKEND: &str = "TRNM_TEST_RELEASE_PROCESS_BACKEND";
    let backends = [
        StateBackend::Legacy,
        StateBackend::AuthenticatedV1,
        StateBackend::PermanentAccountGrowthV2,
    ];
    if let Ok(phase) = std::env::var(PHASE) {
        let name = std::env::var(BACKEND).unwrap();
        let backend = backends
            .into_iter()
            .find(|b| format!("{b:?}") == name)
            .unwrap();
        assert!(matches!(
            phase.as_str(),
            "prepare" | "read" | "claim" | "verify"
        ));
        exercise_evaluated_release(true, Some((backend, phase.as_str())));
        return;
    }
    let launcher = std::process::id();
    for backend in backends {
        let dir = tempfile::tempdir().unwrap();
        let mut pids = std::collections::BTreeSet::from([launcher]);
        let mut steps: Vec<serde_json::Value> = Vec::new();
        for phase in ["prepare", "read", "claim", "verify"] {
            let mut run = Command::new(std::env::current_exe().unwrap());
            run.current_dir(dir.path())
                .args([
                    "--exact",
                    SELECTOR,
                    "--ignored",
                    "--nocapture",
                    "--test-threads=1",
                ])
                .env(PHASE, phase)
                .env(BACKEND, format!("{backend:?}"))
                .stdout(Stdio::piped());
            if phase == "verify" {
                // Only a historical lookup identifier, never a balance or claim result.
                run.env(
                    REWARD_LOOKUP,
                    steps[0]["binding"]["reward"].as_str().unwrap(),
                );
            }
            let child = run.spawn().unwrap();
            let pid = child.id();
            assert!(pids.insert(pid));
            let output = child.wait_with_output().unwrap();
            let log = String::from_utf8(output.stdout).unwrap();
            assert!(
                output.status.success() && log.contains("test result: ok. 1 passed;"),
                "{log}"
            );
            let mut lines = log
                .lines()
                .filter_map(|s| s.split_once("B11_RELEASE_STEP ").map(|p| p.1));
            let step: serde_json::Value = serde_json::from_str(lines.next().unwrap()).unwrap();
            assert!(lines.next().is_none());
            assert_eq!(step["pid"], pid);
            assert_eq!(step["phase"], phase);
            assert_eq!(step["binding"]["backend"], format!("{backend:?}"));
            if let Some(previous) = steps.last() {
                assert_eq!(previous["binding"], step["binding"]);
                assert_eq!(previous["after"], step["before"]);
            }
            steps.push(step);
        }
        assert_eq!(steps[2]["payment"], steps[3]["payment"]);
        println!(
            "B11_RELEASE_PROCESSES_V1 {}",
            json!({"launcher":launcher,"steps":steps})
        );
    }
}

const REWARD_LOOKUP: &str = "TRNM_TEST_RELEASE_REWARD_LOOKUP";

fn exercise_evaluated_release(
    reopen_before_first_claim: bool,
    process: Option<(StateBackend, &str)>,
) {
    use trnm_mvcc_fee::public_evaluation as evaluation;
    // The public evaluation policy here is explicitly attested development data.
    // This tests native payment authority, not empirical model improvement.
    'backends: for backend in [
        StateBackend::Legacy,
        StateBackend::AuthenticatedV1,
        StateBackend::PermanentAccountGrowthV2,
    ] {
        if process.is_some_and(|(chosen, _)| chosen != backend) {
            continue;
        }
        let dir = process.is_none().then(|| tempfile::tempdir().unwrap());
        let path = dir
            .as_ref()
            .map_or_else(|| std::env::current_dir().unwrap(), |d| d.path().to_owned())
            .join("node");
        if let Some((_, phase)) = process {
            assert_eq!(path.exists(), phase != "prepare");
        }
        let mut node = open(&path, backend);
        let settings = node.settings.clone();
        let genesis = settings.genesis();
        let contribution = |nonce: u64, artifact: Hash, components: Hash| {
            let cid = hash(
                b"contribution-v3",
                &[
                    &public(3),
                    &settings.app.family,
                    &[0; 32],
                    &artifact,
                    &components,
                    &0u64.to_le_bytes(),
                ],
            );
            let mut payload = Vec::new();
            for value in [cid, settings.app.family, [0; 32], artifact] {
                payload.extend(value);
            }
            payload.extend(1024u64.to_le_bytes());
            payload.extend(components);
            payload.extend(0u64.to_le_bytes());
            (cid, signed(&settings, 3, nonce, 6, payload))
        };
        let (cid, component) = contribution(1, [7; 32], [8; 32]);
        let allocation = hash(
            b"allocation-leaf",
            &[&cid, &public(3), &10u64.to_le_bytes()],
        );
        let (bundle, bundle_tx) = contribution(2, [10; 32], allocation);
        let amount = 10_000u64;
        let release = hash(
            b"release",
            &[
                &[0; 32],
                &bundle,
                &amount.to_le_bytes(),
                &allocation,
                &10u64.to_le_bytes(),
            ],
        );
        let source = NativeFundingSourceV1::Release(release);
        let mut claim_payload = release.to_vec();
        claim_payload.extend(cid);
        claim_payload.extend(10u64.to_le_bytes());
        claim_payload.push(0);
        let claim = signed(&settings, 3, 4, 9, claim_payload);
        let query = NativePaymentQueryV1 {
            source,
            subject: cid,
            beneficiary: public(3),
            operation: transaction_id(&claim),
            maximum_gross_units: amount,
        };
        if let Some((_, phase @ ("read" | "claim" | "verify"))) = process {
            release_process_step(&mut node, &query, &claim, phase);
            continue;
        }
        let reward = hash(b"reward", &[&genesis, &1u64.to_le_bytes(), &public(3)]);
        let mut reward_query = NativePaymentQueryV1 {
            source: NativeFundingSourceV1::Reward(reward),
            subject: reward,
            beneficiary: public(3),
            operation: reward,
            maximum_gross_units: 0,
        };
        let mut tip = genesis;
        for height in 1..=77 {
            let before = working(&node);
            let transactions = match height {
                1 => vec![component.clone(), bundle_tx.clone()],
                16 | 32 => {
                    let mut transactions = Vec::new();
                    for who in 0u64..3 {
                        for (index, candidate) in [cid, bundle].into_iter().enumerate() {
                            let object =
                                &before[&format!("contribution:{}", hex::encode(candidate))];
                            let round = evaluation::round(&object["public_evaluation"]).unwrap();
                            let mut payload = candidate.to_vec();
                            payload.extend(round);
                            let nonce = index as u64 + if height == 16 { 1 } else { 3 };
                            let tag = if height == 16 {
                                payload.extend(evaluation::reveal_commitment(
                                    round,
                                    candidate,
                                    public(who),
                                    settings.app.plan,
                                    [9; 32],
                                    10,
                                    [who as u8 + 1; 32],
                                ));
                                14
                            } else {
                                payload.extend(settings.app.plan);
                                payload.extend([9; 32]);
                                payload.extend(10u64.to_le_bytes());
                                payload.extend([who as u8 + 1; 32]);
                                15
                            };
                            transactions.push(signed(&settings, who, nonce, tag, payload));
                        }
                    }
                    transactions
                }
                56 => {
                    let mut payload = Vec::new();
                    for value in [release, [0; 32], bundle] {
                        payload.extend(value);
                    }
                    payload.extend(amount.to_le_bytes());
                    payload.extend(allocation);
                    payload.extend(10u64.to_le_bytes());
                    payload.push(1);
                    payload.extend(cid);
                    payload.extend(10u64.to_le_bytes());
                    vec![signed(&settings, 3, 3, 8, payload)]
                }
                76 if process.is_some() => {
                    mine(&mut node, tip, vec![]);
                    release_process_step(&mut node, &query, &claim, "prepare");
                    continue 'backends;
                }
                76 if reopen_before_first_claim => {
                    claim_on_reopened_release(node, &path, tip, &query, &claim);
                    continue 'backends;
                }
                76 => vec![claim.clone()],
                _ => vec![],
            };
            tip = mine(&mut node, tip, transactions);
            if reopen_before_first_claim {
                continue;
            }
            if height == 1 {
                let observed = node.observe_funding(reward_query.source).unwrap();
                let row = observed.row.unwrap();
                reward_query.maximum_gross_units = row["amount"].as_u64().unwrap();
                assert_eq!(row["maturity"], 21);
                assert!(
                    node.observe_payment(&reward_query).is_err(),
                    "an immature real reward is not a credited payment"
                );
            }
            if height == 20 {
                assert!(node.observe_payment(&reward_query).is_err());
            }
            if height == 21 {
                let paid = node.observe_payment(&reward_query).unwrap();
                assert_eq!(paid.gross_escrow_debit, reward_query.maximum_gross_units);
                assert_eq!(paid.beneficiary_credit, paid.gross_escrow_debit);
                let mut wrong = reward_query.clone();
                wrong.operation = [90; 32];
                assert!(node.observe_payment(&wrong).is_err());
                wrong = reward_query.clone();
                wrong.beneficiary = public(1);
                assert!(node.observe_payment(&wrong).is_err());
            }
            if height == 56 {
                let observed = node.observe_funding(source).unwrap();
                let row = observed.row.unwrap();
                assert_eq!(row["remaining"], amount);
                assert_eq!(row["maturity"], 76);
                assert!(
                    node.observe_payment(&query).is_err(),
                    "an existing funded release is not a claimed allocation"
                );
            }
            if height == 75 {
                assert!(node.observe_payment(&query).is_err());
            }
            if height == 76 {
                let paid = node.observe_payment(&query).unwrap();
                assert_eq!(paid.gross_escrow_debit, amount);
                assert_eq!(paid.beneficiary_credit, amount);
                let row = node.observe_funding(source).unwrap().row.unwrap();
                assert_eq!(row["claims"][hex::encode(cid)], amount);
                assert_eq!(row["remaining"], 0);
                let mut wrong = query.clone();
                wrong.subject = bundle;
                assert!(node.observe_payment(&wrong).is_err());
                wrong = query.clone();
                wrong.beneficiary = public(0);
                assert!(node.observe_payment(&wrong).is_err());
                wrong = query.clone();
                wrong.maximum_gross_units = amount - 1;
                assert!(node.observe_payment(&wrong).is_err());
            }
        }
        // Fresh owners reproduce both historical facts from stored native blocks,
        // despite later rewards to the same beneficiary and evaluation cleanup.
        drop(node);
        let mut node = open(&path, backend);
        assert_eq!(
            node.observe_payment(&query).unwrap().gross_escrow_debit,
            amount
        );
        assert_eq!(
            node.observe_payment(&reward_query)
                .unwrap()
                .beneficiary_credit,
            reward_query.maximum_gross_units
        );
    }
}

// The allocation beneficiary also receives the block reward. Read both effects
// at the same active tip so neither can be mistaken for the net account change.
fn claim_on_reopened_release(
    mut node: Node,
    path: &Path,
    tip: Hash,
    query: &NativePaymentQueryV1,
    claim: &[u8],
) {
    let backend = node.state_backend;
    let owner = query.beneficiary;
    let NativeFundingSourceV1::Release(release) = query.source else {
        unreachable!()
    };
    let snapshot = |node: &Node| release_snapshot(node, query);
    let at_maturity = mine(&mut node, tip, vec![]);
    let before = snapshot(&node);
    assert_eq!(before.0.block, at_maturity);
    assert_eq!(before.0.height, 76);
    assert_eq!(before.1["maturity"], before.0.height);
    assert_eq!(before.1["remaining"], query.maximum_gross_units);
    assert_eq!(before.1["claims"], json!({}));
    drop(node);
    let mut node = open(path, backend);
    let reopened = snapshot(&node);
    assert_eq!(reopened, before);

    let height = reopened.0.height + 1;
    let reward_query = due_release_reward(&node, owner, height);
    let reward = reward_query.operation;
    let fee = exact_fee(&node.settings, claim);
    assert_eq!(transaction_id(claim), query.operation);
    let block = mine(&mut node, at_maturity, vec![claim.to_vec()]);
    let after = snapshot(&node);
    assert_eq!(after.0.block, block);
    assert_eq!(after.0.height, height);
    assert_eq!(after.0.generation, reopened.0.generation + 1);
    assert_eq!(after.1["remaining"], 0);
    assert_eq!(after.1["claims"].as_object().unwrap().len(), 1);
    assert_eq!(
        after.1["claims"][hex::encode(query.subject)],
        query.maximum_gross_units
    );
    assert_eq!(after.3, reopened.3 + 1);
    let read_payments = |node: &Node| {
        (
            exact_release_credit(node, query, after.0),
            exact_release_credit(node, &reward_query, after.0),
        )
    };
    let payments = read_payments(&node);
    assert_eq!(
        after.2 + fee,
        reopened.2 + payments.0.beneficiary_credit + payments.1.beneficiary_credit
    );
    drop(node);
    let node = open(path, backend);
    let cold = snapshot(&node);
    assert_eq!(cold, after);
    assert_eq!(read_payments(&node), payments);
    assert_eq!(snapshot(&node), cold);
    let view = release_view;
    let observation = json!({
        "backend":format!("{backend:?}"), "network":hex::encode(after.0.network),
        "parameters":hex::encode(after.0.parameters), "genesis":hex::encode(after.0.genesis),
        "release":hex::encode(release), "subject":hex::encode(query.subject),
        "owner":hex::encode(owner), "operation":hex::encode(query.operation),
        "reward":hex::encode(reward), "maturity":before.1["maturity"], "fee":fee,
        "gross":payments.0.gross_escrow_debit, "credit":payments.0.beneficiary_credit,
        "reward_credit":payments.1.beneficiary_credit,
        "before":view(&before), "reopened":view(&reopened), "after":view(&after), "cold":view(&cold)
    });
    println!("B11_RELEASE_REOPEN_V1 {observation}");
}

type ReleaseSnapshot = (NativeBudgetAnchorV1, serde_json::Value, u64, u64);
fn release_snapshot(node: &Node, query: &NativePaymentQueryV1) -> ReleaseSnapshot {
    let owner = query.beneficiary;
    let backend = node.state_backend;
    let observed = node.native_funding_observation(query.source).unwrap();
    let anchor = observed.anchor;
    assert_eq!(observed.source, query.source);
    assert_eq!(node.active().unwrap(), (anchor.block, anchor.generation));
    let nonce = if backend == StateBackend::PermanentAccountGrowthV2 {
        node.growth_account(anchor.block, owner)
            .unwrap()
            .unwrap()
            .nonce
    } else {
        working(node)[&format!("account:{}", hex::encode(owner))]["nonce"]
            .as_u64()
            .unwrap()
    };
    (anchor, observed.row.unwrap(), balance(node, owner), nonce)
}
fn due_release_reward(node: &Node, owner: Hash, height: u64) -> NativePaymentQueryV1 {
    let state = working(node);
    let due: Vec<_> = state
        .iter()
        .filter(|(key, row)| key.starts_with("reward:") && row["maturity"] == height)
        .collect();
    assert_eq!(due.len(), 1);
    let (key, row) = due[0];
    assert_eq!(row["owner"], hex::encode(owner));
    let reward: Hash = hex::decode(key.strip_prefix("reward:").unwrap())
        .unwrap()
        .try_into()
        .unwrap();
    NativePaymentQueryV1 {
        source: NativeFundingSourceV1::Reward(reward),
        subject: reward,
        operation: reward,
        beneficiary: owner,
        maximum_gross_units: row["amount"].as_u64().unwrap(),
    }
}
fn exact_release_credit(
    node: &Node,
    q: &NativePaymentQueryV1,
    anchor: NativeBudgetAnchorV1,
) -> NativePaymentObservationV1 {
    let p = node.native_payment_observation(q).unwrap();
    assert_eq!(p.anchor, anchor);
    assert_eq!(p.source, q.source);
    assert_eq!(p.subject, q.subject);
    assert_eq!(p.operation, q.operation);
    assert_eq!(p.beneficiary, q.beneficiary);
    assert_eq!(p.gross_escrow_debit, q.maximum_gross_units);
    assert_eq!(p.beneficiary_credit, p.gross_escrow_debit);
    p
}
fn release_view((anchor, row, amount, nonce): &ReleaseSnapshot) -> serde_json::Value {
    json!({
        "height":anchor.height, "generation":anchor.generation,
        "tip":hex::encode(anchor.block), "root":hex::encode(anchor.state_root),
        "balance":amount, "nonce":nonce, "remaining":row["remaining"], "claims":row["claims"]
    })
}

fn release_process_step(node: &mut Node, query: &NativePaymentQueryV1, claim: &[u8], phase: &str) {
    let NativeFundingSourceV1::Release(release) = query.source else {
        unreachable!()
    };
    let writes = node.db.total_changes();
    let before = release_snapshot(node, query);
    let owner = query.beneficiary;
    let fee = exact_fee(&node.settings, claim);
    assert_eq!(query.operation, transaction_id(claim));
    assert_eq!(before.1["maturity"], 76);
    let reward_query = if phase == "verify" {
        let id: Hash = hex::decode(std::env::var(REWARD_LOOKUP).unwrap())
            .unwrap()
            .try_into()
            .unwrap();
        NativePaymentQueryV1 {
            source: NativeFundingSourceV1::Reward(id),
            subject: id,
            operation: id,
            beneficiary: owner,
            maximum_gross_units: node.settings.limit("block_subsidy_units").unwrap(),
        }
    } else {
        assert_eq!(before.0.height, 76);
        assert_eq!(before.1["remaining"], query.maximum_gross_units);
        assert_eq!(before.1["claims"], json!({}));
        due_release_reward(node, owner, 77)
    };
    if phase == "claim" {
        mine(node, before.0.block, vec![claim.to_vec()]);
    }
    let after = release_snapshot(node, query);
    let payment = if matches!(phase, "claim" | "verify") {
        assert_eq!(after.0.height, 77);
        assert_eq!(after.1["remaining"], 0);
        assert_eq!(after.1["claims"].as_object().unwrap().len(), 1);
        assert_eq!(
            after.1["claims"][hex::encode(query.subject)],
            query.maximum_gross_units
        );
        let paid = exact_release_credit(node, query, after.0);
        let reward = exact_release_credit(node, &reward_query, after.0);
        if phase == "claim" {
            assert_eq!(after.0.generation, before.0.generation + 1);
            assert_eq!(after.3, before.3 + 1);
            assert_eq!(
                after.2 + fee,
                before.2 + paid.beneficiary_credit + reward.beneficiary_credit
            );
        }
        Some(
            json!({"gross":paid.gross_escrow_debit,"credit":paid.beneficiary_credit,
             "reward_credit":reward.beneficiary_credit,"fee":fee}),
        )
    } else {
        None
    };
    if phase != "claim" {
        assert_eq!(before, after);
        assert_eq!(node.db.total_changes(), writes);
    }
    assert_eq!(release_snapshot(node, query), after);
    let binding = json!({"backend":format!("{:?}",node.state_backend),"network":hex::encode(after.0.network),
        "genesis":hex::encode(after.0.genesis),"parameters":hex::encode(after.0.parameters),
        "release":hex::encode(release),"subject":hex::encode(query.subject),"owner":hex::encode(owner),
        "operation":hex::encode(query.operation),"reward":hex::encode(reward_query.operation),
        "maturity":before.1["maturity"]});
    println!(
        "B11_RELEASE_STEP {}",
        json!({"phase":phase,"pid":std::process::id(),
        "binding":binding,"before":release_view(&before),"after":release_view(&after),"payment":payment})
    );
}

#[test]
fn native_payment_bridge_reference_task_requires_confirmed_gsc2_transition() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("reference-node");
    let settings = crate::Settings::development_with_profiles(
        Some(1),
        "native-public-evaluation-dev-v1",
        trnm_mvcc_fee::growth_profile_v2::PROFILE,
    )
    .unwrap();
    let mut node = Node::open(&path, settings.clone(), 1).unwrap();
    let initial = node.read_active().unwrap().2;
    assert_ne!(
        settings.state_root(&initial).unwrap(),
        trnm_mvcc_fee::pon_executor::root(&initial).unwrap()
    );
    let (task, reserve) = reserve_task(&settings, 1, 2_000, 20);
    let first = mine(&mut node, settings.genesis(), vec![reserve]);
    let source = NativeFundingSourceV1::Task(task);
    let observed = node.observe_funding(source).unwrap();
    assert_eq!(observed.anchor.state_root, node.record(first).unwrap().root);
    assert_eq!(observed.row.unwrap()["remaining"], 2_000);

    let output = [161; 32];
    let mut payload = task.to_vec();
    payload.extend(output);
    let receipt = signed(&settings, 1, 1, 4, payload.clone());
    let settle = signed(&settings, 0, 2, 5, payload);
    let query = NativePaymentQueryV1 {
        source,
        subject: output,
        beneficiary: public(1),
        operation: transaction_id(&settle),
        maximum_gross_units: 2_000,
    };
    // This separate reference journal records declared local observations. Even
    // its completed receipt is not a confirmed M06 payment or an M12 Positive.
    let reference = crate::NativeBudgetRequestV1 {
        operation: [162; 32],
        subject: output,
        beneficiary: public(1),
        lane: crate::NativeBudgetLaneV1::Storage,
        source: task,
        amount: 2_000,
        source_cap: 2_000,
        resource_cap: [100, 1_000],
        resource_reservation: [40, 400],
        contribution: None,
    };
    node.reserve_native_budget_v1(reference.clone()).unwrap();
    node.settle_native_budget_resources_v1(reference.operation, [40, 400])
        .unwrap();
    node.prepare_native_budget_effect_v1(reference.operation, [163; 32])
        .unwrap();
    let local = node
        .finish_native_budget_effect_v1(reference.operation, [163; 32], [164; 32])
        .unwrap();
    assert!(local.effect_completed);
    assert!(!local.chain_funds_locked && !local.payment_executed && !local.execution_authority);
    assert!(node.observe_payment(&query).is_err());

    let provider_before = balance(&node, public(1));
    let provider_fee = exact_fee(&settings, &receipt);
    let settled = mine(&mut node, first, vec![receipt, settle]);
    let paid = node.observe_payment(&query).unwrap();
    assert_eq!(paid.anchor.block, settled);
    assert_eq!(paid.anchor.state_root, node.record(settled).unwrap().root);
    assert_eq!(
        (paid.gross_escrow_debit, paid.beneficiary_credit),
        (2_000, 2_000)
    );
    assert_eq!(
        balance(&node, public(1)),
        provider_before + 2_000 - provider_fee
    );
    let mut wrong = query.clone();
    wrong.subject = [165; 32];
    assert!(node.observe_payment(&wrong).is_err());
    drop(node);
    let mut node = Node::open(&path, settings.clone(), 1).unwrap();
    assert_eq!(node.observe_payment(&query).unwrap(), paid);
    let mut fork = settings.genesis();
    for _ in 0..3 {
        fork = mine(&mut node, fork, vec![]);
    }
    assert_eq!(node.active().unwrap().0, fork);
    assert!(node.observe_payment(&query).is_err());
    let retained = node.reserve_native_budget_v1(reference).unwrap();
    assert!(retained.effect_completed && !retained.funding_current);
    assert!(!retained.payment_executed && !retained.execution_authority);
}

#[test]
fn native_no_gain_research_fee_preserves_escrow_source_and_chainwork() {
    for backend in [
        StateBackend::Legacy,
        StateBackend::AuthenticatedV1,
        StateBackend::PermanentAccountGrowthV2,
    ] {
        for resources in [
            NativeBudgetResourcesV1::Contribution {
                training_cpu_ns: 100,
                parameter_bytes: 20,
            },
            NativeBudgetResourcesV1::Evaluation {
                evaluation_cpu_ns: 100,
                evaluated_examples: 20,
            },
        ] {
            let dir = tempfile::tempdir().unwrap();
            let path = dir.path().join("node");
            let journal = dir.path().join("budget.sqlite");
            let mut node = open(&path, backend);
            let settings = node.settings.clone();
            let genesis = settings.genesis();
            let sponsor_before = balance(&node, public(0));
            let provider_before = balance(&node, public(1));
            let (task, reservation) = reserve_task(&settings, 1, 2_000, 20);
            let reserve_fee = exact_fee(&settings, &reservation);
            let first = mine(&mut node, genesis, vec![reservation]);
            assert_eq!(
                balance(&node, public(0)),
                sponsor_before - 2_000 - reserve_fee
            );
            // This is a completed controlled output, not evidence of a trained
            // model's improvement or an independent research result.
            let output = [171; 32];
            let source = NativeFundingSourceV1::Task(task);
            for alias in [
                NativeFundingSourceV1::Release(task),
                NativeFundingSourceV1::Reward(task),
                NativeFundingSourceV1::Quota(task),
            ] {
                assert!(node.observe_funding(alias).unwrap().row.is_none());
            }
            let config = configuration(&node);
            let mut budgets = NativeBudgetStoreV1::open(&journal, config.clone()).unwrap();
            let policy = NativeBudgetPolicyV1 {
                budget: [172; 32],
                source,
                monetary_cap: 2_000,
                deadline: 19,
                resource_cap: resources.clone(),
                max_inflight: 1,
            };
            budgets.open_budget(&mut node, policy.clone()).unwrap();
            let claim = NativeBudgetClaimV1 {
                claim: [173; 32],
                budget: policy.budget,
                subject: output,
                beneficiary: public(1),
                monetary_reservation: 2_000,
                resource_reservation: resources.clone(),
            };
            budgets.reserve(&mut node, claim.clone()).unwrap();
            let mut duplicate_budget = policy;
            duplicate_budget.budget = [179; 32];
            assert!(budgets.open_budget(&mut node, duplicate_budget).is_err());
            budgets
                .begin_effect(&mut node, claim.claim, [174; 32], output)
                .unwrap();
            budgets
                .complete_effect(claim.claim, [174; 32], [175; 32])
                .unwrap();
            budgets
                .record_resources(
                    claim.claim,
                    NativeResourceOutcomeV1::NoGain,
                    Some(resources),
                )
                .unwrap();
            let payload = [task.as_slice(), output.as_slice()].concat();
            let receipt = signed(&settings, 1, 1, 4, payload.clone());
            let settle = signed(&settings, 0, 2, 5, payload);
            let receipt_fee = exact_fee(&settings, &receipt);
            let settle_fee = exact_fee(&settings, &settle);
            let operation = transaction_id(&settle);
            assert!(
                budgets
                    .record_native_payment(&mut node, claim.claim, operation)
                    .is_err(),
                "an unexecuted signed transaction cannot pay the research fee"
            );
            let settled = mine(&mut node, first, vec![receipt, settle]);
            let paid_state = working(&node);
            let paid_work = node.record(settled).unwrap().work;
            assert_eq!(
                balance(&node, public(0)),
                sponsor_before - 2_000 - reserve_fee - settle_fee
            );
            assert_eq!(
                balance(&node, public(1)),
                provider_before + 2_000 - receipt_fee
            );
            assert_eq!(paid_state[&source.key()]["remaining"], 0);
            assert_eq!(paid_state[&source.key()]["status"], "settled");
            assert!(!paid_state.keys().any(|key| key.starts_with("release:")));
            assert_eq!(
                budgets
                    .record_native_payment(&mut node, claim.claim, operation)
                    .unwrap(),
                NativeBudgetReplayV1::New
            );
            assert_eq!(working(&node), paid_state);
            assert_eq!(node.record(settled).unwrap().work, paid_work);
            let report = budgets.report().unwrap();
            assert_eq!(
                report["budgets"][0]["historically_observed_native_gross_debit"],
                2_000
            );
            assert_eq!(report["authorizes_native_payment"], false);
            assert_eq!(
                budgets
                    .record_native_payment(&mut node, claim.claim, operation)
                    .unwrap(),
                NativeBudgetReplayV1::Done
            );
            assert_eq!(budgets.report().unwrap(), report);
            // A same-height block with no paid research earns exactly the same
            // target-derived work. Payment volume never multiplies chainwork.
            let sibling = mine(&mut node, first, vec![]);
            assert_eq!(node.record(sibling).unwrap().work, paid_work);
            let fork = mine(&mut node, sibling, vec![]);
            assert!(budgets
                .reobserve_native_payment(&mut node, claim.claim)
                .is_err());
            assert_eq!(budgets.report().unwrap(), report);
            let fork_state = working(&node);
            let fork_work = node.record(fork).unwrap().work;
            drop(node);
            drop(budgets);
            let mut node = open(&path, backend);
            let mut budgets = NativeBudgetStoreV1::open(&journal, config).unwrap();
            assert_eq!(budgets.report().unwrap(), report);
            assert_eq!(
                budgets
                    .record_native_payment(&mut node, claim.claim, operation)
                    .unwrap(),
                NativeBudgetReplayV1::Done
            );
            assert_eq!(working(&node), fork_state);
            assert_eq!(node.record(fork).unwrap().work, fork_work);
            assert!(budgets
                .reobserve_native_payment(&mut node, claim.claim)
                .is_err());
            let mut duplicate_claim = claim;
            duplicate_claim.claim = [176; 32];
            assert!(budgets.reserve(&mut node, duplicate_claim).is_err());
        }
    }
}
