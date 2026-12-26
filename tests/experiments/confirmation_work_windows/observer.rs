//! Native development confirmation observations on three deterministic logical clocks.
use std::{collections::BTreeSet, path::Path};
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_pon_node::{consensus, development_public, Node, Settings};
use trnm_protocol::pon_wire::{hash, Envelope, Hash};
include!("transfers.rs");

fn open(path: &Path, s: &Settings, auth: bool) -> Node {
    if auth {
        Node::open_with_authenticated_state(path, s.clone(), 1).unwrap()
    } else {
        Node::open(path, s.clone(), 1).unwrap()
    }
}

fn number(bytes: &[u8]) -> u64 {
    assert_eq!(bytes.len(), 64);
    assert!(bytes[..56].iter().all(|x| *x == 0));
    u64::from_be_bytes(bytes[56..].try_into().unwrap())
}

fn main() {
    let args: Vec<_> = std::env::args().collect();
    assert_eq!(args.len(), 3);
    let auth = match args[1].as_str() {
        "legacy" => false,
        "authenticated_v1" => true,
        _ => panic!("owner"),
    };
    let gaps: [u64; 5] = match args[2].as_str() {
        "even" => [10; 5],
        "pulse" => [5, 20, 5, 20, 10],
        "graded" => [8, 6, 15, 20, 10],
        _ => panic!("clock"),
    };
    let dir = tempfile::tempdir().unwrap();
    let s = Settings::development(None).unwrap();
    let mut node = open(dir.path(), &s, auth);
    let mut tip = s.genesis();
    let mut prior = 0u64;
    let mut time = 0u64;
    let mut unique = BTreeSet::new();
    let mut pending: Vec<(usize, Hash, Hash, u64, u64)> = Vec::new();
    let mut confirmed = 0;
    println!("[");
    for h in 1..=80usize {
        time += gaps[(h - 1) / 16];
        let now = s.genesis_time() + time;
        let count = u64::from(h <= 64);
        let tx = transfers(&s, h as u64 - 1, count);
        let packet = node
            .make(tip, tx, development_public(77).unwrap(), now, 4096)
            .unwrap();
        assert_eq!(packet.header.height, h as u64);
        assert_eq!(packet.header.timestamp, now);
        let target = node.expected_target(tip).unwrap();
        assert_eq!(packet.header.target, target);
        let work = number(&consensus::required_work(target).unwrap().bytes());
        assert!(work > 0);
        prior = prior.checked_add(work).unwrap();
        assert_eq!(packet.transactions.len() as u64, count);
        tip = node.admit(&packet, now).unwrap();
        assert_eq!(node.activate_observed(tip, now).unwrap(), tip);
        if h % 16 == 0 {
            let active = node.read_active().unwrap();
            drop(node);
            node = open(dir.path(), &s, auth);
            assert_eq!(node.read_active().unwrap(), active);
        }
        let stats = node.stats().unwrap();
        assert_eq!(stats["height"], h as u64);
        assert_eq!(stats["tip"], hex::encode(tip));
        assert_eq!(stats["production_activation"], false);
        assert_eq!(
            number(&hex::decode(stats["chainwork_hex"].as_str().unwrap()).unwrap()),
            prior
        );
        for raw in &packet.transactions {
            let id = hash(b"tx-id", &[raw]);
            assert!(unique.insert(id));
            pending.push((h, id, tip, work, prior));
        }
        let mut obs = Vec::new();
        if !pending.is_empty() {
            let query: Vec<_> = pending.iter().map(|&(_, id, b, _, _)| (id, b)).collect();
            let batch = node.confirmations(&query, now).unwrap();
            assert_eq!(batch.ancestry_checked, h as u64);
            assert_eq!(batch.distinct_bodies_checked, pending.len());
            assert_eq!(batch.observations.len(), pending.len());
            let mut keep = Vec::new();
            for (row, &item) in batch.observations.iter().zip(&pending) {
                let (j, id, block, unit, included) = item;
                let delta = number(&hex::decode(row.work_delta.as_ref().unwrap()).unwrap());
                let needed = number(&hex::decode(&row.required_work_delta).unwrap());
                assert_eq!(row.policy, "installed-depth-and-required-work");
                assert_eq!(row.included_block, hex::encode(block));
                assert_eq!(row.included_height, j as u64);
                assert_eq!(row.transaction, hex::encode(id));
                assert_eq!(row.observed_tip, hex::encode(tip));
                assert_eq!(row.observed_height, h as u64);
                assert_eq!(row.observed_now, now);
                assert_eq!(row.depth, Some((h - j) as u64));
                assert_eq!(delta, prior - included);
                assert_eq!(needed, unit * 6);
                assert_eq!(row.confirmed, h - j >= 6 && delta >= needed);
                assert!(!row.finalized && !row.execution_authority && !row.reorged);
                obs.push([j as u64, delta, needed, u64::from(row.confirmed)]);
                if row.confirmed {
                    confirmed += 1;
                } else {
                    keep.push(item);
                }
            }
            pending = keep;
        }
        println!(
            "[{h},{time},{work},{prior},\"{}\",{:?}]{}",
            hex::encode(tip),
            obs,
            if h == 80 { "" } else { "," }
        );
    }
    assert_eq!(unique.len(), 64);
    assert_eq!(confirmed, 64);
    assert!(pending.is_empty());
    println!("]");
}
