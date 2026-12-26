//! Isolated original development Node. The input is already encoded at dispatch.
use serde_json::{json, Value};
use std::{collections::BTreeSet, time::Instant};
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_pon_node::{development_public, Node, Packet, Settings};
use trnm_protocol::pon_wire::{hash, Envelope, Hash};
include!("transfers.rs");
include!("cpu.rs");

const ORDER: [[usize; 4]; 8] = [
    [0, 1, 3, 2], [1, 2, 0, 3], [2, 3, 1, 0], [3, 0, 2, 1],
    [1, 2, 0, 3], [3, 0, 2, 1], [0, 1, 3, 2], [2, 3, 1, 0],
];

struct Frame {
    id: Hash,
    raw: Vec<u8>,
    queries: Vec<(Hash, Hash)>,
    oracle: Vec<u8>,
}

fn mark(start: Instant, dest: &Node) -> [u64; 4] {
    let read = dest.history_read_counters();
    [start.elapsed().as_nanos().try_into().unwrap(), cpu().try_into().unwrap(),
     read.header_link_queries, read.header_trace_bytes]
}

fn trial(node: &mut Node, cfg: &Settings, frames: &[Frame], calls: usize) -> Value {
    let mut seen = BTreeSet::new();
    let mut rows = Vec::new();
    let start = Instant::now();
    for (i, frame) in frames.iter().enumerate() {
        let h = (i+1) as u64;
        let now = cfg.genesis_time() + 10*h;
        let before = mark(start, node);
        let packet = Packet::decode(&frame.raw).unwrap();
        let decoded = mark(start, node);
        let id = node.admit(&packet, now).unwrap();
        assert_eq!(id, frame.id);
        let admitted = mark(start, node);
        assert_eq!(node.activate_observed(id, now).unwrap(), id);
        let activated = mark(start, node);
        let mut answers = Vec::with_capacity(frame.queries.len());
        let mut ancestry = 0;
        let mut bodies = 0;
        if !frame.queries.is_empty() {
            let len = frame.queries.len() / calls;
            assert_eq!(len*calls, frame.queries.len());
            for group in frame.queries.chunks_exact(len) {
                let result = node.confirmations(group, now).unwrap();
                assert_eq!(result.ancestry_checked, h);
                assert_eq!(result.distinct_bodies_checked, 1);
                assert_eq!(result.observations.len(), len);
                ancestry += result.ancestry_checked;
                bodies += result.distinct_bodies_checked;
                answers.extend(result.observations);
            }
        }
        let queried = mark(start, node);
        assert_eq!(answers.len(), frame.queries.len());
        for (o, (tx, origin)) in answers.iter().zip(&frame.queries) {
            assert_eq!(o.transaction, hex::encode(tx));
            assert_eq!(o.included_block, hex::encode(origin));
            assert_eq!(o.observed_tip, hex::encode(id));
            assert_eq!(o.included_height+6, h);
            assert_eq!(o.observed_height, h);
            assert_eq!(o.observed_now, now);
            assert_eq!(o.depth, Some(6));
            assert_eq!(o.required_work_delta, format!("{:0128x}", 12));
            assert_eq!(o.work_delta, Some(format!("{:0128x}", 12)));
            assert!(o.confirmed && !o.finalized && !o.reorged && !o.execution_authority);
            assert!(seen.insert(*tx));
        }
        let checked = mark(start, node);
        // Full field-for-field oracle comparison is separate observer overhead.
        assert_eq!(serde_json::to_vec(&answers).unwrap(), frame.oracle);
        drop(answers);
        drop(packet);
        let compared = mark(start, node);
        let times = [before, decoded, admitted, activated, queried, checked, compared];
        let mut row = Vec::new();
        for pair in times.windows(2) {
            for j in 0..2 {
                row.push(pair[1][j].checked_sub(pair[0][j]).unwrap());
            }
        }
        assert_eq!(before[2..], decoded[2..]);
        assert_eq!(queried[2..], compared[2..]);
        for pair in times[1..5].windows(2) {
            for j in 2..4 {
                row.push(pair[1][j].checked_sub(pair[0][j]).unwrap());
            }
        }
        row.extend([ancestry, bodies as u64]);
        rows.push(row);
    }
    json!({"rows":rows, "confirmed":seen.len()})
}

fn run(batch: u64) {
    let dir = tempfile::tempdir().unwrap();
    let cfg = Settings::development(None).unwrap();
    let mut source = Node::open(dir.path(), cfg.clone(), 1).unwrap();
    let mut frames = Vec::new();
    let mut entries: Vec<Vec<(Hash, Hash)>> = Vec::new();
    let mut tip = cfg.genesis();
    for i in 0..16usize {
        let h = (i+1) as u64;
        let now = cfg.genesis_time()+10*h;
        let txs = transfers(&cfg, (h-1)*batch, if i < 10 { batch } else { 0 });
        let packet = source.make(tip, txs, development_public(77).unwrap(), now, 4096).unwrap();
        tip = source.admit(&packet, now).unwrap();
        assert_eq!(source.activate_observed(tip, now).unwrap(), tip);
        entries.push(packet.transactions.iter().map(|raw| (hash(b"tx-id", &[raw]), tip)).collect());
        let queries = if i>=6 { entries[i-6].clone() } else { Vec::new() };
        let oracle = if i>=6 {
            let actual = source.confirmations(&queries, now).unwrap();
            serde_json::to_vec(&actual.observations).unwrap()
        } else {
            b"[]".to_vec()
        };
        frames.push(Frame { id:tip, raw:packet.encode().unwrap(), queries, oracle });
    }
    let expected = source.read_active().unwrap();
    drop(source);
    let ids: Vec<_> = frames.iter().map(|f| hex::encode(f.id)).collect();
    let sizes: Vec<_> = frames.iter().map(|f| f.raw.len()).collect();
    for part in 0..2 {
        let mut trials = Vec::new();
        for round in part*4..part*4+4 {
            for arm in ORDER[round] {
                let workers = 1 + arm/2;
                let calls = if arm%2 == 0 { 1 } else { 8 };
                let target = tempfile::tempdir().unwrap();
                let mut dest = Node::open(target.path(), cfg.clone(), workers).unwrap();
                let result = trial(&mut dest, &cfg, &frames, calls);
                assert_eq!(result["confirmed"], batch*10);
                drop(dest);
                let reopened = Node::open(target.path(), cfg.clone(), workers).unwrap();
                assert_eq!(reopened.read_active().unwrap(), expected);
                trials.push(json!([round+1, workers, calls, result]));
            }
        }
        println!("{}", json!({"batch":batch, "part":part+1, "ids":ids,
                              "sizes":sizes, "trials":trials}));
    }
}

fn main() {
    run(64);
    run(256);
}
