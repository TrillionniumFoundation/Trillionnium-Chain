//! Public M06 execution on ordinary synthetic transfers. The native crate is unmodified.
use serde_json::{json, Value};
use std::{collections::BTreeSet, hint::black_box, time::Instant};
use trnm_crypto_primitives::{public_key_hex, sign_hex, signing_key_from_hex};
use trnm_mvcc_fee::pon_executor::{execute, root_for_config, Config, Output, State};
use trnm_protocol::pon_wire::{hash, Envelope, Hash};
include!("helpers.rs");

const ORDERS: [[usize; 4]; 4] = [[1, 2, 8, 4], [2, 4, 1, 8], [4, 8, 2, 1], [8, 1, 4, 2]];
const MINER: Hash = [249; 32];
const PARENT: Hash = [248; 32];
const N: usize = 256;

#[cfg(with_clock)]
fn cpu_ns() -> Option<u64> {
    use rustix::time::{clock_gettime, ClockId};
    let v = clock_gettime(ClockId::ProcessCPUTime);
    assert!(v.tv_sec >= 0 && v.tv_nsec >= 0);
    Some(v.tv_sec as u64 * 1_000_000_000 + v.tv_nsec as u64)
}

#[cfg(not(with_clock))]
fn cpu_ns() -> Option<u64> {
    None
}

fn destination(i: usize) -> Hash {
    let mut to = [251; 32];
    to[0] = i as u8;
    to
}

fn workload(k: usize) -> (State, Config, Vec<Vec<u8>>) {
    let (mut state, cfg, mut txs) = fixture([2, 64, N, N, N][k]);
    if k >= 3 {
        // Both matched cohorts have every destination already funded.
        for i in 0..N {
            let name = format!("account:{}", hex::encode(destination(i)));
            assert!(state
                .insert(name, json!({"balance":1_000_000_000u64,"nonce":0}))
                .is_none());
        }
        state.insert("meta:issued".into(), json!(512_000_000_000u64));
        if k == 4 {
            txs = (0..N)
                .map(|i| transfer(&cfg, (i + 1) as u8, 1, destination(i), 1))
                .collect();
        }
    }
    (state, cfg, txs)
}

// Independent bookkeeping for this fixture only, outside the timed calls.
fn ledger(k: usize, parent: &State, cfg: &Config, raw: &[Vec<u8>], output: &Output) {
    let payers = [2, 64, N, N, N][k];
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
        let to = destination(if k == 4 { i } else { 251 });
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
    assert_eq!(recipients.len(), if k == 4 { N } else { 1 });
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

fn run(process: usize, k: usize) {
    let (parent, cfg, raw) = workload(k);
    let saved = parent.clone();
    let baseline = execute(&parent, &raw, 1, MINER, PARENT, 1, &cfg).unwrap();
    assert_eq!(parent, saved);
    assert_eq!(baseline.metrics.signature_verifications, N);
    ledger(k, &saved, &cfg, &raw, &baseline);
    let mut samples = Vec::new();
    for round in 0..9 {
        for workers in ORDERS[(process + k + round) % 4] {
            let cpu = cpu_ns();
            let start = Instant::now();
            let result = execute(
                black_box(&parent),
                black_box(&raw),
                1,
                MINER,
                PARENT,
                workers,
                &cfg,
            );
            let wall = start.elapsed().as_nanos();
            let used = cpu_ns().zip(cpu).map(|(end, begin)| end - begin);
            let actual = result.unwrap();
            assert_eq!(parent, saved);
            assert_eq!(actual.state, baseline.state);
            assert_eq!(actual.receipts, baseline.receipts);
            assert_eq!(actual.root, baseline.root);
            let m = actual.metrics;
            assert_eq!(m.workers, workers);
            assert_eq!(m.workers_spawned, if workers == 1 { 0 } else { workers });
            assert_eq!(m.signature_verifications, N);
            assert_eq!(m.committed_without_replay, N);
            assert_eq!(
                m.speculative,
                if workers == 1 {
                    0
                } else if k == 4 {
                    N
                } else {
                    1
                }
            );
            assert_eq!(m.reexecuted, 0);
            assert_eq!(m.peak_inflight, workers);
            assert_eq!(
                m.serial_conflict_batches,
                usize::from(workers > 1 && k != 4)
            );
            assert!(m.state_transition_ns + m.state_root_ns <= wall);
            samples.push(json!([
                round,
                workers,
                wall,
                m.state_transition_ns,
                m.state_root_ns,
                used,
                m.signature_verifications,
                m.speculative,
                m.reexecuted,
                m.committed_without_replay,
                m.peak_inflight,
                m.serial_conflict_batches,
                m.workers_spawned
            ]));
        }
    }
    println!(
        "{}",
        json!({
            "process":process,"case":k,"state_keys":[parent.len(),baseline.state.len()],
            "parent":hex::encode(root_for_config(&parent,&cfg).unwrap()),
            "input":fingerprint(&raw),"root":hex::encode(baseline.root),
            "receipts":fingerprint(&baseline.receipts),"fees":76_544,"samples":samples
        })
    );
}

fn main() {
    let process: usize = std::env::args().nth(1).unwrap().parse().unwrap();
    assert!(process < 5);
    for i in 0..5 {
        run(process, (process + i) % 5);
    }
}
