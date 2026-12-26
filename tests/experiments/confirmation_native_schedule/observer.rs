//! Local, temporary native development owner. Every returned transaction is checked.
//! The runner supplies the exact public transfer constructor from two_node_replay.
use std::{collections::BTreeSet, path::Path, time::Instant};
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_pon_node::{consensus, development_public, Node, Settings};
use trnm_protocol::pon_wire::{hash, Envelope, Hash};
include!("transfers.rs");

const LABELS: [&str; 6] = ["early", "w0", "w1", "w2", "w3", "back2"];

fn cpu() -> u128 {
    use rustix::time::{clock_gettime_dynamic, ClockId, DynamicClockId};
    let t = clock_gettime_dynamic(DynamicClockId::Known(ClockId::ProcessCPUTime)).unwrap();
    u128::try_from(t.tv_sec).unwrap() * 1_000_000_000 + u128::try_from(t.tv_nsec).unwrap()
}

fn open(path: &Path, s: &Settings, auth: bool) -> Node {
    if auth {
        Node::open_with_authenticated_state(path, s.clone(), 1).unwrap()
    } else {
        Node::open(path, s.clone(), 1).unwrap()
    }
}

fn small(bytes: &[u8]) -> u64 {
    assert_eq!(bytes.len(), 64);
    assert!(bytes[..56].iter().all(|x| *x == 0));
    u64::from_be_bytes(bytes[56..].try_into().unwrap())
}

struct Entry {
    tx: Hash,
    block: Hash,
    at: usize,
    seen: [usize; 6],
}

// For this workload at most 15 transactions become eligible in any four-block window.
fn due(j: usize, h: usize, first: usize) -> bool {
    match j {
        0 => h == first + 5,
        1..=4 => h == first + 6 + j - 1,
        5 => (7..=70).contains(&h) && (h - 7) % 3 == 0,
        _ => panic!("unknown schedule"),
    }
}

fn main() {
    assert!(cfg!(target_os = "linux"));
    let args: Vec<_> = std::env::args().collect();
    assert_eq!(args.len(), 3);
    let auth = match args[1].as_str() {
        "legacy" => false,
        "authenticated_v1" => true,
        _ => panic!("unknown backend"),
    };
    let rotation = args[2].parse::<usize>().unwrap();
    assert!(rotation < 6);
    let dir = tempfile::tempdir().unwrap();
    let s = Settings::development(None).unwrap();
    let mut node = open(dir.path(), &s, auth);
    let mut tip = s.genesis();
    let mut unique = BTreeSet::new();
    let mut entries: Vec<Entry> = Vec::new();
    let mut cursor = [0usize; 6];
    let mut target = [255; 32];
    target[0] = 127;
    println!("p,{},{}", args[1], rotation);
    let begin = Instant::now();
    let c0 = cpu();
    for h in 1usize..=72 {
        let now = s.genesis_time() + 10 * h as u64;
        let count = if h <= 64 {
            [1, 2, 4, 8][(h - 1) % 4]
        } else {
            0
        };
        let start = begin.elapsed().as_nanos();
        let c = cpu();
        let tx = transfers(&s, entries.len() as u64, count);
        let packet = node
            .make(tip, tx, development_public(77).unwrap(), now, 4096)
            .unwrap();
        let make_cpu = cpu() - c;
        let make_wall = begin.elapsed().as_nanos() - start;
        assert_eq!(packet.header.height, h as u64);
        assert_eq!(packet.header.timestamp, now);
        assert_eq!(packet.header.target, target);
        assert_eq!(node.expected_target(tip).unwrap(), target);
        assert_eq!(small(&consensus::required_work(target).unwrap().bytes()), 2);
        assert_eq!(packet.transactions.len() as u64, count);
        let start = begin.elapsed().as_nanos();
        let c = cpu();
        tip = node.admit(&packet, now).unwrap();
        assert_eq!(node.activate_observed(tip, now).unwrap(), tip);
        let admit_cpu = cpu() - c;
        let end = begin.elapsed().as_nanos();
        let admit_wall = end - start;
        let stats = node.stats().unwrap();
        assert_eq!(stats["height"], h as u64);
        assert_eq!(stats["production_activation"], false);
        assert_eq!(
            small(&hex::decode(stats["chainwork_hex"].as_str().unwrap()).unwrap()),
            2 * h as u64
        );
        for raw in &packet.transactions {
            let tx = hash(b"tx-id", &[raw]);
            assert!(unique.insert(tx));
            entries.push(Entry {
                tx,
                block: tip,
                at: h,
                seen: [0; 6],
            });
        }
        let size = packet.encode().unwrap().len();
        println!(
            "b,{h},{count},{},{size},{make_cpu},{make_wall},{admit_cpu},{admit_wall},{end}",
            hex::encode(tip)
        );

        for offset in 0..6 {
            let j = (rotation + offset + h - 1) % 6;
            let first = cursor[j];
            if first == entries.len() || !due(j, h, entries[first].at) {
                continue;
            }
            let depth = if j == 0 { 5 } else { 6 };
            let mut stop = first;
            while stop < entries.len() && entries[stop].at + depth <= h {
                stop += 1;
            }
            assert!((1..=256).contains(&(stop - first)));
            let items = &mut entries[first..stop];
            let query: Vec<_> = items.iter().map(|e| (e.tx, e.block)).collect();
            let start = begin.elapsed().as_nanos();
            let c = cpu();
            let batch = node.confirmations(&query, now).unwrap();
            let query_cpu = cpu() - c;
            let end = begin.elapsed().as_nanos();
            let query_wall = end - start;
            assert_eq!(batch.observations.len(), items.len());
            let bodies = items.iter().map(|e| e.at).collect::<BTreeSet<_>>().len();
            assert_eq!(batch.distinct_bodies_checked, bodies);
            assert_eq!(batch.ancestry_checked, h as u64);
            let mut confirmed = 0usize;
            for (row, item) in batch.observations.iter().zip(items) {
                let delta = small(&hex::decode(row.work_delta.as_ref().unwrap()).unwrap());
                let threshold = small(&hex::decode(&row.required_work_delta).unwrap());
                assert_eq!(row.policy, "installed-depth-and-required-work");
                assert_eq!(row.transaction, hex::encode(item.tx));
                assert_eq!(row.included_block, hex::encode(item.block));
                assert_eq!(row.included_height, item.at as u64);
                assert_eq!(row.observed_height, h as u64);
                assert_eq!(row.observed_now, now);
                assert_eq!(row.observed_tip, hex::encode(tip));
                assert_eq!(row.depth, Some((h - item.at) as u64));
                assert_eq!(delta, 2 * (h - item.at) as u64);
                assert_eq!(threshold, 12);
                assert_eq!(row.confirmed, h - item.at >= 6 && delta >= threshold);
                assert_eq!(row.confirmed, j != 0);
                assert!(!row.finalized && !row.execution_authority && !row.reorged);
                assert_eq!(item.seen[j], 0);
                item.seen[j] = h;
                confirmed += usize::from(row.confirmed);
            }
            cursor[j] = stop;
            println!(
                "q,{},{h},{first},{stop},{},{},{confirmed},{query_cpu},{query_wall},{end}",
                LABELS[j], batch.ancestry_checked, batch.distinct_bodies_checked
            );
        }
        if h % 16 == 0 || h == 72 {
            let start = begin.elapsed().as_nanos();
            let c = cpu();
            let active = node.read_active().unwrap();
            drop(node);
            node = open(dir.path(), &s, auth);
            assert_eq!(node.read_active().unwrap(), active);
            assert_eq!(node.stats().unwrap()["tip"], hex::encode(tip));
            let elapsed = cpu() - c;
            let end = begin.elapsed().as_nanos();
            println!("r,{h},{elapsed},{},{end}", end - start);
        }
    }
    assert_eq!(entries.len(), 240);
    assert_eq!(unique.len(), 240);
    assert_eq!(cursor, [240; 6]);
    println!("e,{},{}", cpu() - c0, begin.elapsed().as_nanos());
    for (i, item) in entries.iter().enumerate() {
        let [early, a, b, c, d, e] = item.seen;
        println!(
            "i,{i},{},{},{early},{a},{b},{c},{d},{e}",
            item.at,
            hex::encode(item.tx)
        );
    }
}
