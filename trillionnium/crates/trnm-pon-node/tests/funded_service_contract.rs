//! Real signed native contracts on durable Node instances, including branch
//! changes. Public development keys and output hashes are controlled fixtures;
//! these tests do not attest independent actors or actual model improvement.
use serde_json::Value;
use std::path::Path;
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_mvcc_fee::continuity_v1;
use trnm_mvcc_fee::pon_executor::funded_service_v1::{
    ServiceContractRecordV1, ServiceResolutionKindV1, RECORD_FIELD,
};
use trnm_pon_node::{development_public, Node, Settings};
use trnm_protocol::funded_service_task_v1::{
    FundedServiceContractV1, FundedServiceDecisionV1, FundedServiceReservationV1,
    FundedServiceVerdictV1,
};
use trnm_protocol::pon_wire::{hash, Envelope, Hash};
use trnm_service_settlement::native_budget::{NativeFundingSourceV1, NativePaymentQueryV1};

const BUDGET: u64 = 2_000;
const CLOCK: u64 = 100_000;

#[derive(Clone, Copy, Debug)]
enum Backend {
    Legacy,
    Authenticated,
}

fn public(who: u64) -> Hash {
    development_public(who).unwrap()
}

fn settings() -> Settings {
    Settings::development_with_funded_service_contract_v1(
        Some(1),
        "native-public-evaluation-dev-v1",
        continuity_v1::PROFILE,
    )
    .unwrap()
}

fn open(path: &Path, backend: Backend) -> Node {
    match backend {
        Backend::Legacy => Node::open(path, settings(), 1),
        Backend::Authenticated => Node::open_with_authenticated_state(path, settings(), 1),
    }
    .unwrap()
}

fn signed(settings: &Settings, who: u64, nonce: u64, tag: u8, payload: Vec<u8>) -> Vec<u8> {
    let mut tx = Envelope {
        network: settings.network(),
        sender: public(who),
        nonce,
        expiry: 100,
        fee_limit: 1_000_000,
        tag,
        payload,
        signature: [0; 64],
    };
    let key =
        signing_key_from_hex(&hex::encode(hash(b"DEV-ONLY-KEY", &[&who.to_le_bytes()]))).unwrap();
    tx.signature = hex::decode(sign_hex(&key, &tx.signing_digest().unwrap()))
        .unwrap()
        .try_into()
        .unwrap();
    tx.encode().unwrap()
}

fn mine(node: &mut Node, parent: Hash, txs: Vec<Vec<u8>>) -> Hash {
    let timestamp = 1 + 10 * (node.parent_height(parent).unwrap() + 1);
    let packet = node
        .make_consensus_maintenance(parent, txs, public(3), timestamp, 4096)
        .unwrap();
    let id = node.admit(&packet, CLOCK).unwrap();
    node.activate(id).unwrap();
    id
}

fn refused(node: &mut Node, parent: Hash, tx: Vec<u8>) {
    let active = node.active().unwrap();
    let timestamp = 1 + 10 * (node.parent_height(parent).unwrap() + 1);
    assert!(node
        .make_consensus_maintenance(parent, vec![tx], public(3), timestamp, 4096)
        .is_err());
    assert_eq!(node.active().unwrap(), active);
}

fn balance(node: &Node, who: u64) -> u64 {
    node.read_active().unwrap().2[&format!("account:{}", hex::encode(public(who)))]["balance"]
        .as_u64()
        .unwrap()
}

fn row(node: &Node, task: Hash) -> Value {
    node.native_funding_observation(NativeFundingSourceV1::Task(task))
        .unwrap()
        .row
        .unwrap()
}

fn record(node: &Node, task: Hash) -> ServiceContractRecordV1 {
    serde_json::from_value(row(node, task)[RECORD_FIELD].clone()).unwrap()
}

fn contract() -> FundedServiceContractV1 {
    FundedServiceContractV1 {
        request: hash(
            b"service-contract-fixture-request",
            &[b"commissioned evaluation"],
        ),
        provider: public(1),
        model: [3; 32],
        input: [4; 32],
        output_spec: [5; 32],
        qualified_work: [6; 32],
        evaluation_protocol: [7; 32],
        fee_schedule: [8; 32],
        dispute_policy: [9; 32],
        arbitrator: public(2),
        budget: BUDGET,
        delivery_deadline: 3,
        dispute_deadline: 6,
    }
}

fn reserve(node: &mut Node, terms: &FundedServiceContractV1) -> (Hash, Hash) {
    let settings = node.settings().clone();
    let task = terms.task_id(settings.network(), settings.parameters(), public(0), 1);
    let payload = FundedServiceReservationV1 {
        task,
        contract: terms.clone(),
    }
    .encode()
    .unwrap();
    let tx = signed(&settings, 0, 1, 2, payload);
    let block = mine(node, settings.genesis(), vec![tx]);
    (task, block)
}

fn verdict(
    settings: &Settings,
    terms: &FundedServiceContractV1,
    task: Hash,
    output: Hash,
    verdict: FundedServiceVerdictV1,
    nonce: u64,
) -> Vec<u8> {
    signed(
        settings,
        2,
        nonce,
        5,
        FundedServiceDecisionV1 {
            task,
            contract_digest: terms.digest(settings.network(), settings.parameters(), public(0)),
            output,
            evidence: [44; 32],
            verdict,
        }
        .encode()
        .unwrap(),
    )
}

fn query(task: Hash, output: Hash, tx: &[u8]) -> NativePaymentQueryV1 {
    NativePaymentQueryV1 {
        source: NativeFundingSourceV1::Task(task),
        subject: output,
        beneficiary: public(1),
        operation: Envelope::decode(tx).unwrap().id().unwrap(),
        maximum_gross_units: BUDGET,
    }
}

#[test]
fn permanent_account_growth_refuses_the_unmigrated_contract_profile_explicitly() {
    let error = settings()
        .with_permanent_account_growth_v2("unsupported-funded-service-combination")
        .err()
        .unwrap();
    assert_eq!(error.to_string(), "GROWTH_SERVICE_CONTRACT_UNSUPPORTED");
}

#[test]
fn actual_arbitrator_payment_reopens_and_reorg_refund_cannot_claim_service_payment() {
    for backend in [Backend::Legacy, Backend::Authenticated] {
        let directory = tempfile::tempdir().unwrap();
        let mut node = open(directory.path(), backend);
        let settings = node.settings().clone();
        let terms = contract();
        let (task, reserved) = reserve(&mut node, &terms);
        let original = record(&node, task);
        assert_eq!(original.terms, terms);
        assert_eq!(original.delivered_output, None);
        assert_eq!(original.receipt_height, None);
        let reserved_payer_balance = balance(&node, 0);
        let cancel = signed(&settings, 0, 2, 3, task.to_vec());
        refused(&mut node, reserved, cancel);
        let output = [40; 32];
        let receipt = signed(
            &settings,
            1,
            1,
            4,
            [task.as_slice(), output.as_slice()].concat(),
        );
        let delivered = mine(&mut node, reserved, vec![receipt]);
        let provider_before = balance(&node, 1);
        let pay = verdict(
            &settings,
            &terms,
            task,
            output,
            FundedServiceVerdictV1::PayProvider,
            1,
        );
        let payment_query = query(task, output, &pay);
        assert!(node.native_payment_observation(&payment_query).is_err());
        let paid = mine(&mut node, delivered, vec![pay]);
        assert_eq!(balance(&node, 1), provider_before + BUDGET);
        assert_eq!(balance(&node, 0), reserved_payer_balance);
        let payment = node.native_payment_observation(&payment_query).unwrap();
        assert_eq!(payment.anchor.block, paid);
        assert_eq!(payment.gross_escrow_debit, BUDGET);
        assert_eq!(payment.beneficiary_credit, BUDGET);
        assert_eq!(
            record(&node, task).resolution.unwrap().kind,
            ServiceResolutionKindV1::ArbitratorPaid
        );
        refused(
            &mut node,
            paid,
            verdict(
                &settings,
                &terms,
                task,
                output,
                FundedServiceVerdictV1::PayProvider,
                2,
            ),
        );
        drop(node);

        let mut node = open(directory.path(), backend);
        assert_eq!(
            node.native_payment_observation(&payment_query).unwrap(),
            payment
        );
        assert_eq!(balance(&node, 1), provider_before + BUDGET);
        assert_eq!(
            record(&node, task).contract_digest,
            original.contract_digest
        );
        let sibling = mine(&mut node, delivered, vec![]);
        // Equal-work siblings remain retained without displacing the old tip.
        // A real extra block makes this branch the canonical successor.
        let fork = mine(&mut node, sibling, vec![]);
        assert_eq!(node.active().unwrap().0, fork);
        assert!(node.native_payment_observation(&payment_query).is_err());
        assert_eq!(balance(&node, 1), provider_before);
        assert_eq!(row(&node, task)["status"], "receipt");
        let refund = verdict(
            &settings,
            &terms,
            task,
            output,
            FundedServiceVerdictV1::RefundPayer,
            1,
        );
        let refund_query = query(task, output, &refund);
        let refunded = mine(&mut node, fork, vec![refund]);
        assert_eq!(balance(&node, 0), reserved_payer_balance + BUDGET);
        assert_eq!(balance(&node, 1), provider_before);
        assert_eq!(row(&node, task)["status"], "refunded");
        assert_eq!(row(&node, task)["remaining"], 0);
        assert_eq!(
            record(&node, task).resolution.unwrap().kind,
            ServiceResolutionKindV1::ArbitratorRefunded
        );
        assert!(node.native_payment_observation(&refund_query).is_err());
        let mut refund_to_payer = refund_query.clone();
        refund_to_payer.beneficiary = public(0);
        assert!(node.native_payment_observation(&refund_to_payer).is_err());
        assert!(node.native_payment_observation(&payment_query).is_err());
        refused(
            &mut node,
            refunded,
            verdict(
                &settings,
                &terms,
                task,
                output,
                FundedServiceVerdictV1::PayProvider,
                2,
            ),
        );
        drop(node);

        let node = open(directory.path(), backend);
        assert_eq!(node.active().unwrap().0, refunded);
        assert_eq!(row(&node, task)["status"], "refunded");
        assert_eq!(
            record(&node, task).contract_digest,
            original.contract_digest
        );
        assert_eq!(balance(&node, 0), reserved_payer_balance + BUDGET);
        assert_eq!(balance(&node, 1), provider_before);
        assert!(node.native_payment_observation(&payment_query).is_err());
        eprintln!(
            "native contract arbitration: backend={backend:?}, exact_pay_and_refund={BUDGET}, reopens=2, reorg=true"
        );
    }
}

#[test]
fn ordinary_customer_acceptance_uses_the_frozen_contract_and_same_payment_owner() {
    for backend in [Backend::Legacy, Backend::Authenticated] {
        let directory = tempfile::tempdir().unwrap();
        let mut node = open(directory.path(), backend);
        let settings = node.settings().clone();
        let terms = contract();
        let (task, reserved) = reserve(&mut node, &terms);
        let output = [40; 32];
        let result_payload = [task.as_slice(), output.as_slice()].concat();
        let receipt = signed(&settings, 1, 1, 4, result_payload.clone());
        let delivered = mine(&mut node, reserved, vec![receipt]);
        let before = balance(&node, 1);
        let acceptance = signed(&settings, 0, 2, 5, result_payload);
        let payment_query = query(task, output, &acceptance);
        let accepted = mine(&mut node, delivered, vec![acceptance]);
        assert_eq!(balance(&node, 1), before + BUDGET);
        assert_eq!(
            record(&node, task).resolution.unwrap().kind,
            ServiceResolutionKindV1::CustomerAccepted
        );
        assert_eq!(
            node.native_payment_observation(&payment_query)
                .unwrap()
                .beneficiary_credit,
            BUDGET
        );
        refused(
            &mut node,
            accepted,
            verdict(
                &settings,
                &terms,
                task,
                output,
                FundedServiceVerdictV1::RefundPayer,
                1,
            ),
        );
    }
}

#[test]
fn unresolved_native_contract_expiry_refunds_payer_and_is_not_a_service_payment() {
    for backend in [Backend::Legacy, Backend::Authenticated] {
        let directory = tempfile::tempdir().unwrap();
        let mut node = open(directory.path(), backend);
        let settings = node.settings().clone();
        let terms = contract();
        let (task, reserved) = reserve(&mut node, &terms);
        let payer = balance(&node, 0);
        let output = [40; 32];
        let receipt = signed(
            &settings,
            1,
            1,
            4,
            [task.as_slice(), output.as_slice()].concat(),
        );
        let mut current = mine(&mut node, reserved, vec![receipt]);
        let provider = balance(&node, 1);
        while node.parent_height(current).unwrap() < terms.dispute_deadline {
            current = mine(&mut node, current, vec![]);
        }
        assert_eq!(row(&node, task)["status"], "expired");
        assert_eq!(row(&node, task)["remaining"], 0);
        assert_eq!(balance(&node, 0), payer + BUDGET);
        assert_eq!(balance(&node, 1), provider);
        assert_eq!(record(&node, task).delivered_output, Some(output));
        assert!(record(&node, task).resolution.is_none());
        let pay = verdict(
            &settings,
            &terms,
            task,
            output,
            FundedServiceVerdictV1::PayProvider,
            1,
        );
        assert!(node
            .native_payment_observation(&query(task, output, &pay))
            .is_err());
        drop(node);
        let node = open(directory.path(), backend);
        assert_eq!(row(&node, task)["status"], "expired");
        assert_eq!(balance(&node, 0), payer + BUDGET);
        assert_eq!(balance(&node, 1), provider);
    }
}

// One isolated task per directory. These balances are relative to genesis,
// including every sender fee. Review budgets are outside this native fixture.
fn service_snapshot(node: &Node) -> ([i128; 4], u64, u64) {
    let state = node.read_active().unwrap().2;
    let delta = [0, 1, 2, 3].map(|who| {
        let key = format!("account:{}", hex::encode(public(who)));
        i128::from(state[&key]["balance"].as_u64().unwrap()) - 10_000_000
    });
    let pending = state
        .iter()
        .filter(|(key, _)| key.starts_with("reward:"))
        .map(|(_, value)| value["amount"].as_u64().unwrap())
        .sum();
    let issued = state["meta:issued"].as_u64().unwrap() - 40_000_000;
    (delta, pending, issued)
}

// One read-only snapshot per reached height, plus the existing terminal reopen.
fn service_path_observation(
    node: &Node,
    expected: Hash,
    task: Hash,
    backend: Backend,
    case: usize,
    phase: &str,
) {
    use serde_json::json;

    let (tip, generation, state) = node.read_active().unwrap();
    let height = node.parent_height(tip).unwrap();
    assert_eq!(tip, expected);
    assert_eq!(node.state_at(tip).unwrap(), state);
    let owners = [0, 1, 2, 3].map(public);
    let accounts = owners.map(|who| &state[&format!("account:{}", hex::encode(who))]);
    let balances = accounts.map(|row| row["balance"].as_u64().unwrap());
    let nonces = accounts.map(|row| row["nonce"].as_u64().unwrap());
    let task_row = state
        .get(&format!("task:{}", hex::encode(task)))
        .map(|row| {
            let stored: ServiceContractRecordV1 =
                serde_json::from_value(row[RECORD_FIELD].clone()).unwrap();
            let resolution = stored.resolution.map(|r| {
                let actor = owners.iter().position(|owner| owner == &r.actor).unwrap();
                json!([r.kind, actor, r.nonce, r.height])
            });
            json!([
                row["status"],
                row["remaining"],
                stored.receipt_height,
                resolution
            ])
        });
    let miner = hex::encode(owners[3]);
    let mut rewards = Vec::new();
    for (key, row) in &state {
        if key.starts_with("reward:") {
            assert_eq!(row["owner"], miner);
            let maturity = row["maturity"].as_u64().unwrap();
            assert!(maturity > height);
            rewards.push((maturity, row["amount"].as_u64().unwrap()));
        }
    }
    rewards.sort_unstable();
    let sum = |prefix: &str, field: &str| {
        state
            .iter()
            .filter(|(key, _)| key.starts_with(prefix))
            .map(|(_, row)| row[field].as_u64().unwrap())
            .sum::<u64>()
    };
    let liquid = sum("account:", "balance");
    let escrow = sum("task:", "remaining");
    let other = sum("quota:", "remaining") + sum("release:", "remaining");
    let pending = sum("reward:", "amount");
    let issued = state["meta:issued"].as_u64().unwrap();
    assert_eq!(liquid, balances.iter().sum::<u64>());
    assert_eq!(other, 0);
    assert_eq!(liquid + escrow + other + pending, issued);
    assert_eq!(node.active().unwrap(), (tip, generation));
    let observation = json!({
        "backend": format!("{backend:?}"), "case": case, "phase": phase,
        "height": height, "tip": hex::encode(tip), "generation": generation,
        "balances": balances, "nonces": nonces, "task": task_row, "rewards": rewards,
        "liquid": liquid, "escrow": escrow, "other": other, "pending": pending, "issued": issued
    });
    if matches!(phase, "tail" | "tail_reopen") {
        let mut keys: Vec<_> = state
            .iter()
            .filter(|(key, _)| key.starts_with("reward:"))
            .map(|(key, row)| (row["maturity"].as_u64().unwrap(), key))
            .collect();
        keys.sort_unstable();
        let mut observation = observation;
        observation["reward_keys"] = json!(keys);
        println!("B11_MATURITY_V1 {observation}");
    } else {
        println!("B11_SEVEN_V1 {observation}");
    }
}

#[test]
fn funded_accounting_seven_paths_and_reward_maturity() {
    run_funded_paths(false);
}

#[test]
#[ignore = "extends six settlement histories by twenty blocks on each backend"]
fn remaining_six_funded_reward_queues_mature_and_reopen() {
    run_funded_paths(true);
}

fn run_funded_paths(extend: bool) {
    use ServiceResolutionKindV1::{
        ArbitratorPaid, ArbitratorRefunded, CustomerAccepted, NonDeliveryRefund,
    };

    let cases = [
        (Some(CustomerAccepted), true, 3, [-3062, 1657, 0, 0], 1405),
        (Some(ArbitratorPaid), true, 3, [-2719, 1657, -412, 0], 1474),
        (
            Some(ArbitratorRefunded),
            true,
            5,
            [-719, -343, -412, 0],
            1474,
        ),
        (None, true, 6, [-719, -343, 0, 0], 1062),
        (Some(NonDeliveryRefund), false, 6, [-1010, 0, 0, 0], 1010),
        (Some(ArbitratorRefunded), false, 6, [-719, 0, -412, 0], 1131),
        (None, false, 10, [-719, 0, 0, 0], 719),
    ];
    for backend in [Backend::Legacy, Backend::Authenticated] {
        for (case, (kind, delivered, end, expected, fees)) in cases.into_iter().enumerate() {
            if extend && kind == Some(CustomerAccepted) {
                continue;
            }
            let directory = tempfile::tempdir().unwrap();
            let mut node = open(directory.path(), backend);
            let cfg = node.settings().clone();
            let mut terms = contract();
            if !delivered {
                terms.delivery_deadline = 5;
                terms.dispute_deadline = 10;
            }
            let output = if delivered { [40; 32] } else { [0; 32] };
            let expected_task = terms.task_id(cfg.network(), cfg.parameters(), public(0), 1);
            let observe = |node: &Node, tip, phase: &str| {
                if !extend || matches!(phase, "tail" | "tail_reopen") {
                    service_path_observation(node, tip, expected_task, backend, case, phase);
                }
            };
            observe(&node, cfg.genesis(), "active");
            let (task, mut tip) = reserve(&mut node, &terms);
            assert_eq!(task, expected_task);
            observe(&node, tip, "active");
            let payload = [task.as_slice(), output.as_slice()].concat();
            assert_eq!(service_snapshot(&node), ([-2719, 0, 0, 0], 1719, 1000));
            assert_eq!(row(&node, task)["remaining"], BUDGET);
            if delivered {
                let tx = signed(&cfg, 1, 1, 4, payload.clone());
                tip = mine(&mut node, tip, vec![tx]);
                observe(&node, tip, "active");
                assert_eq!(service_snapshot(&node), ([-2719, -343, 0, 0], 3062, 2000));
                assert_eq!(row(&node, task)["remaining"], BUDGET);
            }
            while node.parent_height(tip).unwrap() + 1 < end {
                tip = mine(&mut node, tip, vec![]);
                observe(&node, tip, "active");
            }
            let txs = match kind {
                Some(CustomerAccepted) => vec![signed(&cfg, 0, 2, 5, payload)],
                Some(NonDeliveryRefund) => vec![signed(&cfg, 0, 2, 3, task.to_vec())],
                Some(ArbitratorPaid | ArbitratorRefunded) => {
                    let decision = if kind == Some(ArbitratorPaid) {
                        FundedServiceVerdictV1::PayProvider
                    } else {
                        FundedServiceVerdictV1::RefundPayer
                    };
                    vec![verdict(&cfg, &terms, task, output, decision, 1)]
                }
                None => vec![],
            };
            tip = mine(&mut node, tip, txs);
            observe(&node, tip, "active");
            assert_eq!(node.parent_height(tip).unwrap(), end);
            let stored = record(&node, task);
            assert_eq!(stored.resolution.map(|r| r.kind), kind);
            assert_eq!(stored.delivered_output, delivered.then_some(output));
            assert_eq!(row(&node, task)["remaining"], 0);
            let issued = end * 1000;
            let terminal = (expected, issued + fees, issued);
            assert_eq!(service_snapshot(&node), terminal);
            drop(node);
            let mut node = open(directory.path(), backend);
            observe(&node, tip, "reopen");
            assert_eq!(service_snapshot(&node), terminal);
            if extend {
                // Original liabilities must leave exactly once. New empty blocks
                // issue fresh rewards, so the queue as a whole never drains.
                let original: Vec<_> = node
                    .read_active()
                    .unwrap()
                    .2
                    .into_iter()
                    .filter(|(key, _)| key.starts_with("reward:"))
                    .collect();
                assert_eq!(original.len() as u64, end);
                let last = end + 20;
                for height in end..=last {
                    if height != end {
                        tip = mine(&mut node, tip, vec![]);
                    }
                    let snapshot = node.read_active().unwrap();
                    let mut matured = 0;
                    for (key, reward) in &original {
                        let current = snapshot.2.get(key);
                        if reward["maturity"].as_u64().unwrap() <= height {
                            assert!(current.is_none());
                            matured += reward["amount"].as_u64().unwrap();
                        } else {
                            assert_eq!(current, Some(reward));
                        }
                    }
                    let mut projected = expected;
                    projected[3] += i128::from(matured);
                    let supply_delta = height * 1000;
                    assert_eq!(
                        service_snapshot(&node),
                        (projected, supply_delta + fees - matured, supply_delta)
                    );
                    observe(&node, tip, "tail");
                    if height == last {
                        assert_eq!(matured, issued + fees);
                    }
                    if matches!(height, 20 | 21) || height == last {
                        drop(node);
                        node = open(directory.path(), backend);
                        assert_eq!(node.read_active().unwrap(), snapshot);
                        observe(&node, tip, "tail_reopen");
                    }
                }
            }
            if kind == Some(CustomerAccepted) {
                // The first three miner rewards mature at heights 21, 22, 23.
                for height in 4..=26 {
                    tip = mine(&mut node, tip, vec![]);
                    observe(&node, tip, "active");
                    let matured = match height {
                        4..=20 => 0,
                        21 => 1719,
                        22 => 3062,
                        _ => (height - 20) * 1000 + fees,
                    };
                    let (mut balances, pending, issued) = service_snapshot(&node);
                    assert_eq!(issued, height * 1000);
                    assert_eq!(pending, issued + fees - matured);
                    assert_eq!(balances[3], i128::from(matured));
                    balances[3] = 0;
                    assert_eq!(balances, expected);
                }
            }
        }
    }
}

// Same payer and deadlines, different principals and refund paths. Every
// observation reads the actual active ledger. The caller is the only writer.
fn paired_refund_observation(
    node: &Node,
    tasks: [Hash; 2],
    height: u64,
    backend: Backend,
    phase: &str,
) -> (Hash, u64, trnm_mvcc_fee::pon_executor::State) {
    use serde_json::json;

    let (tip, generation, state) = node.read_active().unwrap();
    assert_eq!(node.parent_height(tip).unwrap(), height);
    assert_eq!(node.state_at(tip).unwrap(), state);
    let owners = [0, 1, 2, 3].map(public);
    let accounts = owners.map(|who| &state[&format!("account:{}", hex::encode(who))]);
    let balances = accounts.map(|row| row["balance"].as_u64().unwrap());
    let nonces = accounts.map(|row| row["nonce"].as_u64().unwrap());
    let next = node.next_nonces(&owners).unwrap();
    assert_eq!(next, nonces.map(|n| n + 1));
    let rows = tasks.map(|task| {
        let obs = node
            .native_funding_observation(NativeFundingSourceV1::Task(task))
            .unwrap();
        assert_eq!(obs.anchor.block, tip);
        assert_eq!(obs.anchor.generation, generation);
        assert_eq!(obs.anchor.height, height);
        let key = format!("task:{}", hex::encode(task));
        assert_eq!(state.get(&key), obs.row.as_ref());
        obs.row.map(|r| json!([r["status"], r["remaining"]]))
    });
    assert_eq!(node.active().unwrap(), (tip, generation));

    let sum = |prefix: &str, field: &str| {
        state
            .iter()
            .filter(|(key, _)| key.starts_with(prefix))
            .map(|(_, row)| row[field].as_u64().unwrap())
            .sum::<u64>()
    };
    let liquid = sum("account:", "balance");
    let escrow = sum("task:", "remaining");
    let other = sum("quota:", "remaining") + sum("release:", "remaining");
    let pending = sum("reward:", "amount");
    let issued = state["meta:issued"].as_u64().unwrap();
    assert_eq!(liquid, balances.iter().sum::<u64>());
    assert_eq!(other, 0);
    assert_eq!(liquid + escrow + other + pending, issued);
    assert_eq!(issued, 40_000_000 + 1000 * height);
    let i = height as usize;
    let fees = [0, 719, 1438, 1781, 2072, 2072, 2072, 2072][i];
    let payer = [0, 2719, 6438, 6438, 3729, 3729, 1729, 1729][i];
    assert_eq!(pending, 1000 * height + fees);
    assert_eq!(escrow, [0, 2000, 5000, 5000, 2000, 2000, 0, 0][i]);
    assert_eq!(balances[0], 10_000_000 - payer);
    assert_eq!(balances[1], 10_000_000 - 343 * u64::from(height >= 3));
    assert_eq!(balances[2..], [10_000_000; 2]);
    let first = match height {
        1 | 2 => Some(json!(["reserved", 2000])),
        3..=5 => Some(json!(["receipt", 2000])),
        6 => Some(json!(["expired", 0])),
        _ => None,
    };
    let second = match height {
        2 | 3 => Some(json!(["reserved", 3000])),
        4..=6 => Some(json!(["refunded", 0])),
        _ => None,
    };
    assert_eq!(rows, [first, second]);
    let observation = json!({
        "backend": format!("{backend:?}"), "phase": phase, "height": height,
        "generation": generation, "balances": balances, "next": next, "tasks": rows,
        "liquid": liquid, "escrow": escrow, "other": other, "pending": pending,
        "issued": issued
    });
    println!("B11_PAIR_V1 {observation}");
    (tip, generation, state)
}

#[test]
fn paired_refunds_reopen_and_replay_after_cleanup() {
    for backend in [Backend::Legacy, Backend::Authenticated] {
        let directory = tempfile::tempdir().unwrap();
        let mut node = open(directory.path(), backend);
        let cfg = node.settings().clone();
        let first = contract();
        let mut second = first.clone();
        second.budget = 3000;
        let a = first.task_id(cfg.network(), cfg.parameters(), public(0), 1);
        let b = second.task_id(cfg.network(), cfg.parameters(), public(0), 2);
        let reserve_tx = |nonce, task, contract| {
            let payload = FundedServiceReservationV1 { task, contract }
                .encode()
                .unwrap();
            signed(&cfg, 0, nonce, 2, payload)
        };
        let receipt = [a.as_slice(), &[40; 32]].concat();
        let blocks = [
            vec![],
            vec![reserve_tx(1, a, first)],
            vec![reserve_tx(2, b, second)],
            vec![signed(&cfg, 1, 1, 4, receipt)],
            vec![signed(&cfg, 0, 3, 3, b.to_vec())],
            vec![],
            vec![],
            vec![],
        ];
        let mut tip = cfg.genesis();
        let mut history = Vec::new();
        for (height, txs) in (0_u64..).zip(blocks) {
            if height > 0 {
                tip = mine(&mut node, tip, txs);
            }
            let read =
                |n: &Node, phase| paired_refund_observation(n, [a, b], height, backend, phase);
            let snapshot = read(&node, "active");
            assert_eq!(snapshot.0, tip);
            if (3..=6).contains(&height) {
                let delivered = record(&node, a);
                assert_eq!(delivered.receipt_height, Some(3));
                assert_eq!(delivered.delivered_output, Some([40; 32]));
                assert!(delivered.resolution.is_none());
            }
            if (4..=6).contains(&height) {
                let resolution = record(&node, b).resolution.unwrap();
                assert_eq!(resolution.kind, ServiceResolutionKindV1::NonDeliveryRefund);
                assert_eq!((resolution.actor, resolution.nonce), (public(0), 3));
                assert_eq!(resolution.height, 4);
            }
            if matches!(height, 4 | 6 | 7) {
                drop(node);
                node = open(directory.path(), backend);
                assert_eq!(read(&node, "reopen"), snapshot);
            }
            history.push(snapshot);
        }
        // The active rows are now absent. Compare all eight saved full states.
        for (block, _, state) in history {
            assert_eq!(node.state_at(block).unwrap(), state);
        }
    }
}

// One development payment, read on the active branch before and after task cleanup.
#[test]
#[ignore = "isolated observation across the payment, cleanup and confirmation cuts"]
fn closed_task_payment_and_confirmation_share_one_active_prefix() {
    use serde_json::json;

    for backend in [Backend::Legacy, Backend::Authenticated] {
        let directory = tempfile::tempdir().unwrap();
        let mut node = open(directory.path(), backend);
        let cfg = node.settings().clone();
        let terms = contract();
        let (task, reserved) = reserve(&mut node, &terms);
        let output = [40; 32];
        let payload = [task.as_slice(), output.as_slice()].concat();
        let receipt = signed(&cfg, 1, 1, 4, payload.clone());
        let delivered = mine(&mut node, reserved, vec![receipt]);
        let acceptance = signed(&cfg, 0, 2, 5, payload);
        let request = query(task, output, &acceptance);
        let paid = mine(&mut node, delivered, vec![acceptance]);
        let key = format!("task:{}", hex::encode(task));
        let saved = row(&node, task);
        assert_eq!(saved["status"], "settled");
        let observe = |n: &Node, tip: Hash, height: u64, phase: &str| {
            let anchor = n.active().unwrap();
            assert_eq!(anchor.0, tip);
            let live = n.native_funding_observation(request.source).unwrap();
            let payment = n.native_payment_observation(&request).unwrap();
            let seen = n.confirmation(request.operation, paid, CLOCK).unwrap();
            assert_eq!(n.state_at(paid).unwrap()[&key], saved);
            assert_eq!(live.anchor, payment.anchor);
            assert_eq!((payment.anchor.block, payment.anchor.generation), anchor);
            assert_eq!(payment.anchor.height, height);
            assert_eq!(payment.operation, request.operation);
            assert_eq!(payment.beneficiary_credit, BUDGET);
            assert_eq!(payment.gross_escrow_debit, BUDGET);
            assert_eq!(live.row.as_ref(), (height <= 6).then_some(&saved));
            assert_eq!(seen.included_block, hex::encode(paid));
            assert_eq!(seen.transaction, hex::encode(payment.operation));
            assert_eq!(seen.observed_tip, hex::encode(tip));
            assert_eq!(seen.observed_height, height);
            assert_eq!(seen.active_generation, anchor.1);
            assert_eq!(seen.depth, Some(height - 3));
            assert_eq!(seen.confirmed, height >= 9);
            assert!(!seen.reorged && !seen.finalized && !seen.execution_authority);
            assert_eq!(n.active().unwrap(), anchor);
            let result = json!({
                "backend": format!("{backend:?}"), "row_present": live.row.is_some(),
                "debit": payment.gross_escrow_debit, "credit": payment.beneficiary_credit,
                "observation": seen
            });
            println!("B03_SERVICE_V1 {phase} {result}");
            result
        };
        let mut tip = paid;
        for height in 3..=23 {
            if height > 3 {
                tip = mine(&mut node, tip, vec![]);
            }
            if matches!(height, 3 | 6..=9 | 22 | 23) {
                let before = observe(&node, tip, height, "active");
                if matches!(height, 7 | 9 | 23) {
                    drop(node);
                    node = open(directory.path(), backend);
                    assert_eq!(observe(&node, tip, height, "reopen"), before);
                }
            }
        }
    }
}

// Historical readback on the isolated development owner. The caller supplies
// only the task id and one logical observation time, never a payment or row.
fn confirmed_service_history(
    node: &Node,
    task: Hash,
    now: u64,
) -> Result<Value, Box<dyn std::error::Error>> {
    use serde_json::json;
    use trnm_protocol::funded_service_task_v1::{DECISION_BYTES, RESERVATION_BYTES};

    let source = NativeFundingSourceV1::Task(task);
    let current = node.native_funding_observation(source)?;
    let anchor = current.anchor;
    if !(1..=32).contains(&anchor.height) {
        return Err("outside the bounded development history".into());
    }
    let mut cursor = anchor.genesis;
    let mut height = 0;
    let mut pages = 0;
    let mut events = Vec::new();
    while cursor != anchor.block {
        let page = node.history(anchor.block, cursor, 16)?;
        if page.is_empty() {
            return Err("no contiguous history".into());
        }
        pages += 1;
        for packet in page {
            height += 1;
            if packet.header.parent != cursor
                || packet.header.height != height
                || height > anchor.height
            {
                return Err("history cursor mismatch".into());
            }
            cursor = packet.id()?;
            for raw in packet.transactions {
                let tx = Envelope::decode(&raw).map_err(|e| format!("{e:?}"))?;
                let relevant = match (tx.tag, tx.payload.len()) {
                    (2, RESERVATION_BYTES) => {
                        FundedServiceReservationV1::decode(&tx.payload)
                            .map_err(|e| format!("{e:?}"))?
                            .task
                            == task
                    }
                    (5, DECISION_BYTES) => {
                        FundedServiceDecisionV1::decode(&tx.payload)
                            .map_err(|e| format!("{e:?}"))?
                            .task
                            == task
                    }
                    (3..=5, _) => tx.payload.starts_with(&task),
                    _ => false,
                };
                if relevant {
                    events.push((cursor, height, tx));
                }
            }
        }
    }
    let [(_, reserved, reserve_tx), (_, received, receipt_tx), (_, settled, final_tx)] =
        events.as_slice()
    else {
        return Err("expected one reservation, receipt and payment".into());
    };
    if height != anchor.height
        || !(reserved < received && received < settled)
        || [reserve_tx.tag, receipt_tx.tag, final_tx.tag] != [2, 4, 5]
    {
        return Err("unsupported service lifecycle".into());
    }
    let key = format!("task:{}", hex::encode(task));
    let mut queries = Vec::new();
    let mut snapshots = Vec::new();
    let mut records = Vec::new();
    for (block, h, tx) in &events {
        queries.push((tx.id().map_err(|e| format!("{e:?}"))?, *block));
        let state = node.state_at(*block)?;
        let row = state.get(&key).ok_or("missing historical task")?;
        let record: ServiceContractRecordV1 = serde_json::from_value(row[RECORD_FIELD].clone())?;
        snapshots.push(json!([h, row["status"], row["remaining"]]));
        records.push(record);
    }
    let contract = &records[0];
    let terms = &contract.terms;
    let output = records[1].delivered_output.ok_or("missing delivery")?;
    let resolution = records[2].resolution.as_ref().ok_or("missing resolution")?;
    let reservation =
        FundedServiceReservationV1::decode(&reserve_tx.payload).map_err(|e| format!("{e:?}"))?;
    let payload = [task.as_slice(), output.as_slice()].concat();
    let decision_matches = match resolution.kind {
        ServiceResolutionKindV1::CustomerAccepted => {
            final_tx.sender == contract.payer && final_tx.payload == payload
        }
        ServiceResolutionKindV1::ArbitratorPaid => {
            let decision =
                FundedServiceDecisionV1::decode(&final_tx.payload).map_err(|e| format!("{e:?}"))?;
            final_tx.sender == terms.arbitrator
                && decision.task == task
                && decision.contract_digest == contract.contract_digest
                && decision.output == output
                && decision.verdict == FundedServiceVerdictV1::PayProvider
                && resolution.evidence == Some(decision.evidence)
        }
        _ => false,
    };
    if !decision_matches
        || reservation.contract != *terms
        || receipt_tx.payload != payload
        || contract.contract_digest
            != terms.digest(anchor.network, anchor.parameters, reserve_tx.sender)
        || terms.task_id(
            anchor.network,
            anchor.parameters,
            reserve_tx.sender,
            reserve_tx.nonce,
        ) != task
        || records.iter().any(|record| {
            record.contract_digest != contract.contract_digest
                || record.network != anchor.network
                || record.parameters != anchor.parameters
                || record.payer != reserve_tx.sender
                || record.reservation_nonce != reserve_tx.nonce
                || record.reserved_at != *reserved
                || record.terms != *terms
        })
        || receipt_tx.sender != terms.provider
        || records[1].receipt_height != Some(*received)
        || records[2].receipt_height != Some(*received)
        || records[2].delivered_output != Some(output)
        || resolution.actor != final_tx.sender
        || resolution.nonce != final_tx.nonce
        || resolution.height != *settled
        || records[0].receipt_height.is_some()
        || records[0].resolution.is_some()
        || records[1].resolution.is_some()
        || snapshots
            != [
                json!([reserved, "reserved", terms.budget]),
                json!([received, "receipt", terms.budget]),
                json!([settled, "settled", 0]),
            ]
    {
        return Err("task lifecycle or identity mismatch".into());
    }
    let payment = node.native_payment_observation(&NativePaymentQueryV1 {
        source,
        subject: output,
        beneficiary: terms.provider,
        operation: queries[2].0,
        maximum_gross_units: terms.budget,
    })?;
    let batch = node.confirmations(&queries, now)?;
    let after = node.native_funding_observation(source)?;
    if payment.anchor != anchor
        || payment.source != source
        || payment.subject != output
        || payment.operation != queries[2].0
        || payment.beneficiary != terms.provider
        || payment.gross_escrow_debit != terms.budget
        || payment.beneficiary_credit != terms.budget
        || after.anchor != anchor
        || after.row != current.row
        || batch.observations.len() != events.len()
    {
        return Err("inconsistent payment or active view".into());
    }
    for ((seen, (tx, block)), (_, h, _)) in batch.observations.iter().zip(&queries).zip(&events) {
        if seen.observed_tip != hex::encode(anchor.block)
            || seen.active_generation != anchor.generation
            || seen.observed_height != anchor.height
            || seen.network != hex::encode(anchor.network)
            || seen.genesis != hex::encode(anchor.genesis)
            || seen.parameters != hex::encode(anchor.parameters)
            || seen.observed_now != now
            || seen.transaction != hex::encode(tx)
            || seen.included_block != hex::encode(block)
            || seen.included_height != *h
            || !seen.confirmed
            || seen.reorged
            || seen.finalized
            || seen.execution_authority
        {
            return Err("requested confirmed history not established".into());
        }
    }
    Ok(json!({
        "historical_only": true, "current_task_present": current.row.is_some(),
        "task": hex::encode(task), "terms": hex::encode(contract.contract_digest),
        "subject": hex::encode(output), "beneficiary": hex::encode(payment.beneficiary),
        "resolution": resolution.kind, "payment_operation": hex::encode(payment.operation),
        "gross": payment.gross_escrow_debit, "credit": payment.beneficiary_credit,
        "pages": pages, "states": snapshots, "observations": batch.observations,
        "ancestor_count": batch.ancestry_checked, "body_count": batch.distinct_bodies_checked
    }))
}

fn paid_service_prefix(node: &mut Node, arbitration: bool) -> (Hash, Hash) {
    let cfg = node.settings().clone();
    let terms = contract();
    let (task, reserved) = reserve(node, &terms);
    let output = [40; 32];
    let payload = [task.as_slice(), output.as_slice()].concat();
    let receipt = signed(&cfg, 1, 1, 4, payload.clone());
    let delivered = mine(node, reserved, vec![receipt]);
    let decision = if arbitration {
        verdict(
            &cfg,
            &terms,
            task,
            output,
            FundedServiceVerdictV1::PayProvider,
            1,
        )
    } else {
        signed(&cfg, 0, 2, 5, payload)
    };
    let tip = mine(node, delivered, vec![decision]);
    (task, tip)
}

#[test]
#[ignore = "isolated paid history readback after active task cleanup"]
fn confirmed_paid_history_follows_the_active_prefix_across_pages_and_reopen() {
    use serde_json::json;

    for backend in [Backend::Legacy, Backend::Authenticated] {
        for arbitration in [false, true] {
            let directory = tempfile::tempdir().unwrap();
            let mut node = open(directory.path(), backend);
            let (task, mut tip) = paid_service_prefix(&mut node, arbitration);
            for height in 4..=23 {
                tip = mine(&mut node, tip, vec![]);
                if matches!(height, 9 | 17 | 23) {
                    let before = node.read_active().unwrap();
                    let read = |n: &Node, phase: &str| {
                        let result = confirmed_service_history(n, task, CLOCK).unwrap();
                        assert_eq!(n.read_active().unwrap(), before);
                        assert_eq!(result["current_task_present"], false);
                        assert_eq!(result["pages"], if height == 9 { 1 } else { 2 });
                        assert_eq!(result["ancestor_count"], height);
                        assert_eq!(result["body_count"], 3);
                        assert_eq!(
                            result["states"],
                            json!([
                                [1, "reserved", BUDGET],
                                [2, "receipt", BUDGET],
                                [3, "settled", 0]
                            ])
                        );
                        println!("B03_HISTORY_V1 {backend:?} {phase} {result}");
                        result
                    };
                    let prior = read(&node, "active");
                    drop(node);
                    node = open(directory.path(), backend);
                    assert_eq!(read(&node, "reopen"), prior);
                }
            }
        }
    }
}

#[test]
#[ignore = "measure the first observed confirmations without treating escrow release as finality"]
fn paid_prefix_confirmation_transitions_and_accounting_are_distinct() {
    use serde_json::json;

    for backend in [Backend::Legacy, Backend::Authenticated] {
        for arbitration in [false, true] {
            let directory = tempfile::tempdir().unwrap();
            let mut node = open(directory.path(), backend);
            let (task, mut tip) = paid_service_prefix(&mut node, arbitration);
            let packets = node.history(tip, node.settings().genesis(), 3).unwrap();
            assert_eq!(packets.len(), 3);
            let queries: Vec<_> = packets
                .iter()
                .map(|packet| {
                    assert_eq!(packet.transactions.len(), 1);
                    let tx = Envelope::decode(&packet.transactions[0]).unwrap();
                    (tx.id().unwrap(), packet.id().unwrap())
                })
                .collect();
            let (paid, original, _) = service_snapshot(&node);
            for height in 4..=9 {
                tip = mine(&mut node, tip, vec![]);
                if height < 6 {
                    continue;
                }
                let before = node.read_active().unwrap();
                let read = |n: &Node, phase: &str| {
                    let batch = n.confirmations(&queries, CLOCK).unwrap();
                    let current = n
                        .native_funding_observation(NativeFundingSourceV1::Task(task))
                        .unwrap();
                    let (balances, pending, issued) = service_snapshot(n);
                    assert_eq!(n.read_active().unwrap(), before);
                    assert_eq!(
                        (current.anchor.block, current.anchor.generation),
                        (tip, before.1)
                    );
                    assert_eq!(current.row.is_some(), height == 6);
                    assert_eq!(balances, paid);
                    assert_eq!(issued, 1000 * height);
                    assert_eq!(pending, original + 1000 * (height - 3));
                    assert_eq!(batch.ancestry_checked, height);
                    assert_eq!(batch.distinct_bodies_checked, 3);
                    assert_eq!(batch.observations.len(), queries.len());
                    for (row, (tx, block)) in batch.observations.iter().zip(&queries) {
                        assert_eq!(row.transaction, hex::encode(tx));
                        assert_eq!(row.included_block, hex::encode(block));
                        assert_eq!(row.observed_tip, hex::encode(tip));
                        assert_eq!(row.observed_height, height);
                        assert_eq!(row.active_generation, before.1);
                        assert_eq!(row.observed_now, CLOCK);
                        assert_eq!(row.confirmed, height >= row.included_height + 6);
                        assert!(!row.reorged && !row.finalized && !row.execution_authority);
                    }
                    let result = json!({
                        "arbitration": arbitration, "height": height, "payment_balance_deltas": balances,
                        "issued_delta": issued, "pending": pending, "row_present": current.row.is_some(),
                        "observations": batch.observations
                    });
                    println!("B03_CUTS_V1 {backend:?} {phase} {result}");
                    result
                };
                let observed = read(&node, "active");
                drop(node);
                node = open(directory.path(), backend);
                assert_eq!(read(&node, "reopen"), observed);
            }
        }
    }
}
