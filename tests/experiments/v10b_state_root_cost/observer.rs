//! Existing V10b block execution and commitment paths on matched development transfers.
use serde_json::{json, Value};
use std::{collections::BTreeSet, hint::black_box, time::Instant};
use trnm_crypto_primitives::{public_key_hex, sign_hex, signing_key_from_hex};
use trnm_mvcc_fee::pon_commitment::{
    checked_snapshot, CacheLimits, CheckedExecutionParent, CommitmentMethod, ExecutionRequest,
    FullRootArithmetic, FullRootReason,
};
use trnm_mvcc_fee::pon_executor::{execute, root_for_config, Config, Output, State};
use trnm_protocol::pon_state::Change;
use trnm_protocol::pon_wire::{hash, Envelope, Hash};
include!("helpers.rs");

const ORDERS: [[usize; 4]; 4] = [[0, 1, 3, 2], [1, 2, 0, 3], [2, 3, 1, 0], [3, 0, 2, 1]];
const MINER: Hash = [249; 32];
const PARENT: Hash = [248; 32];
const N: usize = 256;
const WORKERS: usize = 8;

fn destination(i: usize) -> Hash {
    let mut to = [251; 32];
    to[0] = i as u8;
    to
}

fn workload(k: usize) -> (State, Config, Vec<Vec<u8>>) {
    let (mut state, cfg, all) = fixture(N);
    let arm = k % 4;
    let count = if k < 4 { 512 } else { 2048 };
    for i in 0..count - N {
        let id = if i < N {
            destination(i)
        } else {
            let mut bytes = [242; 32];
            bytes[..8].copy_from_slice(&(i as u64).to_le_bytes());
            bytes
        };
        let name = format!("account:{}", hex::encode(id));
        assert!(state
            .insert(name, json!({"balance":1_000_000_000u64,"nonce":0}))
            .is_none());
    }
    state.insert("meta:issued".into(), json!(count as u64 * 1_000_000_000));
    let txs = match arm {
        0 => fixture(2).2,
        1 => fixture(64).2,
        2 => all,
        _ => (0..N)
            .map(|i| transfer(&cfg, (i + 1) as u8, 1, destination(i), 1))
            .collect(),
    };
    assert_eq!(state.len(), count + 2);
    (state, cfg, txs)
}

// Independent bookkeeping for this fixture only, outside the timed calls.
fn ledger(k: usize, parent: &State, cfg: &Config, raw: &[Vec<u8>], output: &Output) {
    let payers = [2, 64, N, N][k % 4];
    assert_eq!(raw.len(), N);
    assert_eq!(output.receipts.len(), N);
    assert_eq!(cfg.fees[1], 100);
    assert_eq!(cfg.params["byte_fee_units"], 1);
    assert_eq!(cfg.params["reward_maturity_blocks"], 20);
    assert_eq!(cfg.params["block_subsidy_units"], 1000);
    let mut state = parent.clone();
    let mut ids = BTreeSet::new();
    let mut senders = BTreeSet::new();
    let mut recipients = BTreeSet::new();
    for (i, bytes) in raw.iter().enumerate() {
        let tx = Envelope::decode(bytes).unwrap();
        let to = destination(if k % 4 == 3 { i } else { 251 });
        assert_eq!(bytes.len(), 199);
        assert_eq!(tx.network, cfg.network);
        assert_eq!(tx.tag, 1);
        assert_eq!(&tx.payload[..32], to.as_slice());
        assert_eq!(&tx.payload[32..], &1u64.to_le_bytes());
        assert_eq!(tx.nonce, (i / payers + 1) as u64);
        assert!(ids.insert(tx.id().unwrap()));
        let receipt: Value = serde_json::from_slice(&output.receipts[i]).unwrap();
        assert_eq!(
            receipt,
            json!({"status":"applied","fee":299,"tx":hex::encode(tx.id().unwrap())})
        );
        senders.insert(tx.sender);
        recipients.insert(to);
        let from = format!("account:{}", hex::encode(tx.sender));
        let recipient = format!("account:{}", hex::encode(to));
        let sender = state.get_mut(&from).unwrap();
        assert_eq!(sender["nonce"].as_u64().unwrap() + 1, tx.nonce);
        sender["balance"] = json!(sender["balance"].as_u64().unwrap() - 300);
        sender["nonce"] = json!(tx.nonce);
        let receiver = state
            .entry(recipient)
            .or_insert(json!({"balance":0,"nonce":0}));
        receiver["balance"] = json!(receiver["balance"].as_u64().unwrap() + 1);
    }
    assert_eq!(senders.len(), payers);
    assert_eq!(recipients.len(), if k % 4 == 3 { N } else { 1 });
    assert!(senders.is_disjoint(&recipients));
    let reward = hash(b"reward", &[&PARENT, &1u64.to_le_bytes(), &MINER]);
    let record = json!({"owner":hex::encode(MINER),"amount":77_544,"maturity":21});
    state.insert(format!("reward:{}", hex::encode(reward)), record);
    state.insert(
        "meta:issued".into(),
        json!(parent["meta:issued"].as_u64().unwrap() + 1_000),
    );
    assert_eq!(state, output.state);
    assert_eq!(root_for_config(&state, cfg).unwrap(), output.root);
}

fn fingerprint(rows: &[Vec<u8>]) -> String {
    let parts: Vec<&[u8]> = rows.iter().map(Vec::as_slice).collect();
    hex::encode(hash(b"local-m06-ordered-observation-v1", &parts))
}

fn payload(state: &State) -> usize {
    state
        .iter()
        .map(|(k, v)| k.len() + serde_json::to_vec(v).unwrap().len())
        .sum()
}

// The transfer fixture updates existing balances and adds only one new reward.
fn delta(before: &State, after: &State) -> Vec<Change> {
    assert!(before.keys().all(|key| after.contains_key(key)));
    after
        .iter()
        .filter_map(|(key, value)| {
            let old = before.get(key);
            if old == Some(value) {
                return None;
            }
            Some(Change {
                key: key.as_bytes().to_vec(),
                before: old.map(|item| serde_json::to_vec(item).unwrap()),
                after: Some(serde_json::to_vec(value).unwrap()),
            })
        })
        .collect()
}

fn run(process: usize, k: usize) {
    use CommitmentMethod::{CheckedApply, FullRoot, RebuiltTree};
    let (parent, cfg, raw) = workload(k);
    let saved = parent.clone();
    let before = root_for_config(&parent, &cfg).unwrap();
    let reference = execute(&parent, &raw, 1, MINER, PARENT, 1, &cfg).unwrap();
    assert_eq!(parent, saved);
    ledger(k, &saved, &cfg, &raw, &reference);
    let expected = delta(&saved, &reference.state);
    let size = [payload(&saved), payload(&reference.state)];
    let changed_bytes: usize = expected
        .iter()
        .map(|c| {
            c.key.len() + c.before.as_ref().map_or(0, Vec::len) + c.after.as_ref().unwrap().len()
        })
        .sum();
    let limits = CacheLimits::default();
    let full = CacheLimits {
        max_keys: 0,
        ..limits
    };
    let fallback = FullRoot(FullRootReason::KeyBudget);
    let arithmetic = FullRootArithmetic::default();
    // Preparation is charged once here and timed on every cold call below.
    let seed_start = Instant::now();
    let seed = checked_snapshot(&parent, before, None, limits).unwrap();
    let seed_ns = seed_start.elapsed().as_nanos();
    assert_eq!(seed.observation.method, RebuiltTree);
    let prior = seed.snapshot.as_ref().unwrap();
    assert_eq!(prior.payload_bytes(), size[0]);
    let mut samples = Vec::new();
    for round in 0..5 {
        for arm in ORDERS[(process + k + round) % 4] {
            let request = ExecutionRequest {
                timestamp: None,
                transactions: &raw,
                height: 1,
                miner: MINER,
                parent_id: PARENT,
                workers: WORKERS,
            };
            let start = Instant::now();
            let (actual, staged, bind_ns) = if arm == 0 {
                let output =
                    execute(black_box(&parent), &raw, 1, MINER, PARENT, WORKERS, &cfg).unwrap();
                (output, None, 0)
            } else {
                let (bound, obs) = if arm == 1 {
                    CheckedExecutionParent::check_and_bind(black_box(&parent), before, None, full)
                } else {
                    CheckedExecutionParent::check_and_bind_with_arithmetic(
                        black_box(&parent),
                        before,
                        if arm == 3 { Some(prior) } else { None },
                        limits,
                        &arithmetic,
                    )
                }
                .unwrap();
                let binding = start.elapsed().as_nanos();
                let value = bound.execute(request, &cfg).unwrap();
                drop(bound);
                (value.output, Some((obs, value.commitment)), binding)
            };
            let elapsed = start.elapsed().as_nanos();
            assert_eq!(parent, saved);
            assert_eq!(actual.state, reference.state);
            assert_eq!(actual.receipts, reference.receipts);
            assert_eq!(actual.root, reference.root);
            assert_eq!(prior.root(), before);
            let m = actual.metrics;
            assert_eq!(m.workers, WORKERS);
            assert_eq!(m.workers_spawned, WORKERS);
            assert_eq!(m.signature_verifications, N);
            assert_eq!(m.committed_without_replay, N);
            assert_eq!(m.reexecuted, 0);
            assert_eq!(m.speculative, if k % 4 == 3 { N } else { 1 });
            assert_eq!(m.peak_inflight, WORKERS);
            assert_eq!(m.serial_conflict_batches, usize::from(k % 4 != 3));
            assert!(bind_ns + m.state_root_ns + m.state_transition_ns <= elapsed);
            let observation = staged.map(|(b, c)| {
                let detail = &c.observation;
                assert_eq!(c.root, reference.root);
                assert_eq!(
                    b.method,
                    [fallback, fallback, RebuiltTree, CheckedApply][arm]
                );
                assert_eq!(
                    detail.method,
                    if arm == 1 { fallback } else { CheckedApply }
                );
                assert_eq!(
                    [b.actual_keys, detail.actual_keys],
                    [parent.len(), reference.state.len()]
                );
                assert_eq!([b.actual_payload_bytes, detail.actual_payload_bytes], size);
                assert_eq!((b.changed_keys, b.changed_payload_bytes), (0, 0));
                assert_eq!(
                    (detail.changed_keys, detail.changed_payload_bytes),
                    (expected.len(), changed_bytes)
                );
                assert_eq!(expected.len(), c.changes.len());
                for (a, v) in expected.iter().zip(&c.changes) {
                    assert_eq!(a.key, v.key);
                    assert_eq!(a.before, v.before);
                    assert_eq!(a.after, v.after);
                }
                assert_eq!(c.snapshot.is_some(), arm != 1);
                let retained = c.snapshot.as_ref().map(|v| {
                    assert_eq!(v.root(), reference.root);
                    assert_eq!(v.keys(), reference.state.len());
                    assert_eq!(v.payload_bytes(), size[1]);
                    v.retained_charge_bytes()
                });
                json!([
                    format!("{:?}", b.method),
                    format!("{:?}", detail.method),
                    b.workspace_charge_bytes,
                    detail.workspace_charge_bytes,
                    retained,
                    detail.changed_keys,
                    detail.changed_payload_bytes
                ])
            });
            samples.push(json!([
                round,
                arm,
                elapsed,
                bind_ns,
                m.state_transition_ns,
                m.state_root_ns,
                m.signature_verifications,
                m.speculative,
                m.committed_without_replay,
                m.reexecuted,
                observation
            ]));
        }
    }
    println!(
        "{}",
        json!({
            "process":process,"case":k,"state_keys":[parent.len(),reference.state.len()],
            "payload_bytes":size,"changed":[expected.len(),changed_bytes],
            "seed_ns":seed_ns,"seed_charge":prior.retained_charge_bytes(),
            "parent":hex::encode(before),"input":fingerprint(&raw),
            "root":hex::encode(reference.root),"receipts":fingerprint(&reference.receipts),
            "fees":76544,"samples":samples
        })
    );
}

fn main() {
    let process: usize = std::env::args().nth(1).unwrap().parse().unwrap();
    assert!(process < 4);
    for i in 0..8 {
        run(process, (2 * process + i) % 8);
    }
}
