//! Two development ledgers and an in-memory packet handoff, no peers or RPC.
use serde_json::{json, Value};
use std::path::Path;
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_pon_node::{development_public, Node, Packet, PoolLimits, PoolState, Settings};
use trnm_protocol::pon_wire::{hash, Envelope, Hash};

include!("transfers.rs");

fn open(path: &Path, settings: &Settings, auth: bool) -> Node {
    if auth {
        Node::open_with_authenticated_state(path, settings.clone(), 1).unwrap()
    } else {
        Node::open(path, settings.clone(), 1).unwrap()
    }
}

fn observe(node: &Node, pairs: &[(Hash, Hash)], tip: Hash, h: u64, now: u64) -> Vec<[u64; 5]> {
    let result = node.confirmations(pairs, now).unwrap();
    assert_eq!(result.ancestry_checked, h);
    assert_eq!(result.observations.len(), pairs.len());
    result.observations.iter().zip(pairs).map(|(o, (id, included))| {
        assert_eq!(o.transaction, hex::encode(id));
        assert_eq!(o.included_block, hex::encode(included));
        assert_eq!(o.observed_tip, hex::encode(tip));
        assert_eq!(o.observed_height, h);
        assert!(!o.reorged && !o.finalized && !o.execution_authority);
        assert_eq!(o.policy, "installed-depth-and-required-work");
        let work = u64::from_str_radix(o.work_delta.as_ref().unwrap(), 16).unwrap();
        let needed = u64::from_str_radix(&o.required_work_delta, 16).unwrap();
        [o.included_height, o.depth.unwrap(), work, needed, u64::from(o.confirmed)]
    }).collect()
}

fn trial(auth: bool, label: &str, sizes: &[usize], pattern: &[[usize; 2]]) -> Value {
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
    assert_eq!(sizes.iter().sum::<usize>(), records.len());
    let mut pos = 0;
    let mut groups = Vec::new();
    let mut demands = Vec::new();
    for &size in sizes {
        let raws = &records[pos..pos + size];
        let receipt = a.pool_submit_bundle(raws.to_vec()).unwrap();
        assert!(!receipt.duplicate && receipt.state == PoolState::Queued);
        groups.push(receipt.group);
        demands.push([size, raws.iter().map(Vec::len).sum()]);
        pos += size;
    }
    assert_eq!(a.pool_status().unwrap().groups.len(), groups.len());
    let mut tip = s.genesis();
    let mut rows = Vec::new();
    let mut included = Vec::new();
    let mut done = 0;
    for h in 1..=24u64 {
        let now = s.genesis_time() + 10 * h;
        let [count, bytes] = pattern[(h as usize - 1) % pattern.len()];
        let (parent, generation) = a.active().unwrap();
        assert_eq!(tip, parent);
        let batch = a.pool_mining_batch(parent, generation, count, bytes).unwrap();
        a.pool_validate_batch(&batch).unwrap();
        let n = batch.groups.len();
        for (i, g) in batch.groups.iter().enumerate() {
            assert_eq!(hex::encode(g), groups[done+i]);
        }
        done += n;
        let end = sizes[..done].iter().sum::<usize>();
        assert_eq!(batch.transactions, records[included.len()..end]);
        let packet = a.make(parent, batch.transactions, miner, now, 4096).unwrap();
        assert_eq!(packet.transactions, records[included.len()..end]);
        tip = a.admit(&packet, now).unwrap();
        assert_eq!(a.activate_observed(tip, now).unwrap(), tip);
        let wire = packet.encode().unwrap();
        let decoded = Packet::decode(&wire).unwrap();
        assert_eq!(b.admit(&decoded, now).unwrap(), tip);
        assert_eq!(b.activate_observed(tip, now).unwrap(), tip);
        assert_eq!(a.read_active().unwrap(), b.read_active().unwrap());
        for tx in decoded.transactions.iter() {
            included.push((hash(b"tx-id", &[tx]), tip));
        }
        let obs = observe(&b, &included, tip, h, now);
        assert_eq!(obs, observe(&a, &included, tip, h, now));
        rows.push(json!({"h": h, "cap": [count, bytes], "groups": n, "obs": obs,
                         "wire": wire.len(), "tip": hex::encode(tip)}));
        if included.len() == records.len() && obs.iter().all(|o| o[4] == 1) {
            drop(a);
            drop(b);
            let a = open(&paths[0], &s, auth);
            let b = open(&paths[1], &s, !auth);
            assert_eq!(a.read_active().unwrap(), b.read_active().unwrap());
            assert_eq!(obs, observe(&a, &included, tip, h, now));
            assert_eq!(obs, observe(&b, &included, tip, h, now));
            let ids: Vec<_> = included.iter().map(|(id, _)| hex::encode(id)).collect();
            return json!({"auth":auth,"case":label,"demand":demands,"tx":ids,
                          "groups":groups,"rows":rows,"reopened":true});
        }
    }
    panic!("fixture horizon exceeded")
}

fn main() {
    let mut results = Vec::new();
    for auth in [false, true] {
        let groups = [2,3,1,2];
        results.push(trial(auth, "single", &[1;8], &[[4,4096]]));
        results.push(trial(auth, "count", &groups, &[[4,4096]]));
        results.push(trial(auth, "bytes", &groups, &[[8,597]]));
        results.push(trial(auth, "vary", &groups, &[[4,4096],[4,398]]));
    }
    println!("{}", json!(results));
}
