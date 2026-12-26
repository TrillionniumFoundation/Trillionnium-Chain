//! Standalone caller. Common routines come from the pinned business_liveness fixture.
include!("common.rs");

use std::time::Duration;
use trnm_pon_node::mining::{MiningConfig, MiningMaterial};

fn run(auth: bool, label: &str) -> Value {
    let dir = tempfile::tempdir().unwrap();
    let paths = [dir.path().join("a"), dir.path().join("b")];
    let s = Settings::development(None).unwrap();
    let mut a = open(&paths[0], &s, auth);
    let mut b = open(&paths[1], &s, !auth);
    let miner = development_public(77).unwrap();
    a.enable_local_mempool(PoolLimits {
        max_records: 32, max_bytes: 65536, max_group_members: 8, critical_reserve: 0,
        max_removals: 32, preview_miner: miner,
    }).unwrap();
    let records = transfers(&s, 0, 8);
    assert!(records.iter().all(|raw| raw.len() == 199));
    let sizes = [2usize, 3, 1, 2];
    let mut pos = 0;
    let mut groups = Vec::new();
    let mut tip = s.genesis();
    let mut rows = Vec::new();
    let mut included = Vec::new();
    let mut done = 0;
    let mut last = 0usize;
    let mut available = 0usize;
    let mut first = [0u64; 8];
    for h in 1..=10u64 {
        let now = s.genesis_time() + 10 * h;
        // All signatures already exist. Send each complete bundle separately.
        let mut sent = 0;
        let mut requests = 0;
        while groups.len() < sizes.len() {
            let size = sizes[groups.len()];
            if label == "one" && requests == 1 {
                break;
            }
            if label == "fill" && (requests == 2 || sent + size > 3) {
                break;
            }
            let receipt = a.pool_submit_bundle(records[pos..pos+size].to_vec()).unwrap();
            assert!(!receipt.duplicate && receipt.state == PoolState::Queued);
            groups.push(receipt.group);
            requests += 1;
            sent += size;
            pos += size;
        }
        let allocation = if h % 2 == 1 { 796 } else { 398 };
        available += allocation;
        let bytes = match label {
            "hard" => allocation,
            "carry" => 796.min(available).min(1194-last),
            "flat" | "one" | "fill" => 597,
            _ => unreachable!(),
        };
        let config = MiningConfig {
            miner, material: MiningMaterial::LegacyDevelopment, max_transactions: 4,
            max_transaction_bytes: bytes, search_attempts: 4096, pace: Duration::from_secs(10),
            runtime: Duration::from_secs(100), max_blocks: 10,
        };
        config.validate().unwrap();
        let (parent, generation) = a.active().unwrap();
        assert_eq!(tip, parent);
        let batch = a.pool_mining_batch(parent, generation, config.max_transactions, bytes).unwrap();
        a.pool_validate_batch(&batch).unwrap();
        for (i, id) in batch.groups.iter().enumerate() {
            assert_eq!(hex::encode(id), groups[done+i]);
        }
        done += batch.groups.len();
        let end = sizes[..done].iter().sum::<usize>();
        assert_eq!(batch.transactions, records[included.len()..end]);
        let used = batch.transactions.iter().map(Vec::len).sum::<usize>();
        assert!(used <= available && used <= bytes && used + last <= 1194);
        available -= used;
        last = used;
        let packet = a.make(parent, batch.transactions.clone(), miner, now, config.search_attempts).unwrap();
        assert_eq!(packet.transactions, records[included.len()..end]);
        a.pool_validate_batch(&batch).unwrap();
        tip = a.admit(&packet, now).unwrap();
        assert_eq!(a.activate_observed(tip, now).unwrap(), tip);
        let wire = packet.encode().unwrap();
        let decoded = Packet::decode(&wire).unwrap();
        assert_eq!(b.admit(&decoded, now).unwrap(), tip);
        assert_eq!(b.activate_observed(tip, now).unwrap(), tip);
        let state = a.read_active().unwrap();
        assert_eq!(state, b.read_active().unwrap());
        let book: Vec<_> = (0..4).map(|i| {
            let key = format!("account:{}", hex::encode(development_public(i).unwrap()));
            let entry = &state.2[&key];
            [entry["balance"].as_u64().unwrap(), entry["nonce"].as_u64().unwrap()]
        }).collect();
        let key = hash(b"reward", &[&parent, &h.to_le_bytes(), &miner]);
        let payout = &state.2[&format!("reward:{}", hex::encode(key))];
        assert_eq!(payout["owner"], hex::encode(miner));
        let amount = payout["amount"].as_u64().unwrap();
        let maturity = payout["maturity"].as_u64().unwrap();
        for tx in decoded.transactions.iter() {
            included.push((hash(b"tx-id", &[tx]), tip));
        }
        let obs = observe(&b, &included, tip, h, now);
        assert_eq!(obs, observe(&a, &included, tip, h, now));
        let mut confirmed = 0;
        for (i, o) in obs.iter().enumerate() {
            assert_eq!(o[1], h - o[0]);
            assert_eq!(o[2], o[1]*2);
            assert_eq!(o[3], 12);
            assert_eq!(o[4], u64::from(o[1] >= 6 && o[2] >= o[3]));
            if o[4] == 1 {
                confirmed += 1;
                if first[i] == 0 {
                    first[i] = h;
                }
            }
        }
        rows.push(json!([requests, sent, bytes, done, used, confirmed, wire.len(), book,
                         amount, maturity, hex::encode(tip)]));
    }
    assert_eq!(included.len(), 8);
    assert!(first.iter().all(|&h| h > 0));
    let active = a.read_active().unwrap();
    let now = s.genesis_time() + 100;
    let obs = observe(&b, &included, tip, 10, now);
    drop(a);
    drop(b);
    for (path, backend) in [(&paths[0], auth), (&paths[1], !auth)] {
        let store = open(path, &s, backend);
        assert_eq!(active, store.read_active().unwrap());
        assert_eq!(obs, observe(&store, &included, tip, 10, now));
    }
    let tx: Vec<_> = included.iter().map(|(id, _)| hex::encode(id)).collect();
    json!({"auth":auth, "case":label, "groups":groups, "tx":tx, "first":first,
           "rows":rows, "reopened":true})
}

fn main() {
    let mut results = Vec::new();
    for auth in [false, true] {
        for label in ["hard", "flat", "carry", "one", "fill"] {
            results.push(run(auth, label));
        }
    }
    println!("{}", json!(results));
}
