//! Isolated, completed ledgers. No sockets, runtime peers or public admission.
use serde_json::{json, Value};
use std::{collections::BTreeSet, path::Path, sync::mpsc::sync_channel, thread, time::Instant};
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_pon_node::{development_public, Node, Packet, Settings};
use trnm_protocol::pon_wire::{hash, Envelope, Hash};
include!("transfers.rs");

const N: usize = 16;
const STOP: usize = 7;
const ORDERS: [[usize; 3]; 6] = [
    [1, 2, 4], [4, 2, 1], [2, 4, 1], [1, 4, 2], [4, 1, 2], [2, 1, 4],
];

struct Archive<'a> {
    path: &'a Path,
    cfg: &'a Settings,
    batch: u64,
    ids: Vec<Hash>,
    sizes: Vec<usize>,
}

#[derive(Default)]
struct Tracked {
    batches: Vec<Vec<(Hash, Hash)>>,
    confirmed: BTreeSet<Hash>,
}

fn elapsed(start: Instant) -> u64 {
    start.elapsed().as_nanos().try_into().unwrap()
}

fn segment(a: &Archive, dest: &mut Node, track: &mut Tracked, from: usize, to: usize, w: usize) -> Value {
    assert!(from < to && to <= N && w >= 1);
    let end = N.min(to+w-1);
    let (post, permit) = sync_channel::<()>(w);
    let (write, read) = sync_channel::<(Vec<u8>, [u64; 3])>(w);
    let (ready, connected) = sync_channel::<()>(0);
    let (begin, start) = sync_channel::<Instant>(0);
    for _ in 0..w.min(end-from) {
        post.send(()).unwrap();
    }
    let mut rows = Vec::new();
    let mut unused = Vec::new();
    thread::scope(|scope| {
        let reader = scope.spawn(move || {
            let source = Node::open(a.path, a.cfg.clone(), 1).unwrap();
            assert_eq!(source.active().unwrap().0, a.ids[N-1]);
            ready.send(()).unwrap();
            let clock = start.recv().unwrap();
            for i in from..end {
                permit.recv().unwrap();
                let t0 = elapsed(clock);
                let packet = source.packet(a.ids[i]).unwrap();
                let t1 = elapsed(clock);
                let raw = packet.encode().unwrap();
                let t2 = elapsed(clock);
                assert_eq!(a.sizes[i], raw.len());
                write.send((raw, [t0, t1, t2])).unwrap();
            }
        });
        connected.recv().unwrap();
        let clock = Instant::now();
        begin.send(clock).unwrap();
        for i in from..to {
            let (raw, [t0, t1, t2]) = read.recv().unwrap();
            let t3 = elapsed(clock);
            let packet = Packet::decode(&raw).unwrap();
            drop(raw);
            let t4 = elapsed(clock);
            let h = (i+1) as u64;
            let now = a.cfg.genesis_time() + 10*h;
            let id = dest.admit(&packet, now).unwrap();
            assert_eq!(id, a.ids[i]);
            let t5 = elapsed(clock);
            assert_eq!(dest.activate_observed(id, now).unwrap(), id);
            let t6 = elapsed(clock);
            if i < 10 {
                assert_eq!(packet.transactions.len(), a.batch as usize);
                track.batches.push(packet.transactions.iter().map(|raw| {
                    (hash(b"tx-id", &[raw]), id)
                }).collect());
            } else {
                assert!(packet.transactions.is_empty());
            }
            if i >= 6 {
                let queries = &track.batches[i-6];
                let batch = dest.confirmations(queries, now).unwrap();
                assert_eq!(batch.ancestry_checked, h);
                assert_eq!(batch.distinct_bodies_checked, 1);
                assert_eq!(batch.observations.len(), a.batch as usize);
                for (o, (tx, block)) in batch.observations.iter().zip(queries) {
                    assert_eq!(o.transaction, hex::encode(tx));
                    assert_eq!(o.included_block, hex::encode(block));
                    assert_eq!(o.observed_tip, hex::encode(id));
                    assert_eq!(o.depth, Some(6));
                    assert_eq!(o.required_work_delta, format!("{:0128x}", 12));
                    assert_eq!(o.work_delta, Some(format!("{:0128x}", 12)));
                    assert!(o.confirmed && !o.finalized && !o.reorged && !o.execution_authority);
                    assert!(track.confirmed.insert(*tx));
                }
            }
            drop(packet);
            let t7 = elapsed(clock);
            rows.push([t0,t1,t2,t3,t4,t5,t6,t7]);
            if i+w < end {
                post.send(()).unwrap();
            }
        }
        // Stop issuing permits after the cutoff. Already issued permits finish.
        for i in to..end {
            let (raw, marks) = read.recv().unwrap();
            assert_eq!(raw.len(), a.sizes[i]);
            unused.push(marks);
        }
        reader.join().unwrap();
    });
    assert_eq!(track.confirmed.len(), to.saturating_sub(6)*a.batch as usize);
    json!({"rows": rows, "discard": unused})
}

fn exercise(batch: u64) -> Value {
    let store = tempfile::tempdir().unwrap();
    let path = store.path().join("archive");
    let cfg = Settings::development(None).unwrap();
    let mut source = Node::open(&path, cfg.clone(), 1).unwrap();
    let mut a = Archive { path: &path, cfg: &cfg, batch, ids: vec![], sizes: vec![] };
    let mut checkpoint = None;
    let mut tip = cfg.genesis();
    for i in 0..N {
        let clock = cfg.genesis_time()+10*(i as u64+1);
        let count = if i < 10 { batch } else { 0 };
        let tx = transfers(&cfg, i as u64*batch, count);
        let packet = source.make(tip, tx, development_public(77).unwrap(), clock, 4096).unwrap();
        tip = source.admit(&packet, clock).unwrap();
        assert_eq!(source.activate_observed(tip, clock).unwrap(), tip);
        a.ids.push(tip);
        a.sizes.push(packet.encode().unwrap().len());
        if i+1 == STOP {
            checkpoint = Some(source.read_active().unwrap());
        }
    }
    let expected = source.read_active().unwrap();
    drop(source);
    let mut runs = Vec::new();
    for (round, windows) in ORDERS.iter().enumerate() {
        for &w in windows {
            let dir = tempfile::tempdir().unwrap();
            let mut dest = Node::open(dir.path(), cfg.clone(), 1).unwrap();
            let mut track = Tracked::default();
            let trace = segment(&a, &mut dest, &mut track, 0, N, w);
            drop(dest);
            let again = Node::open(dir.path(), cfg.clone(), 1).unwrap();
            assert_eq!(again.read_active().unwrap(), expected);
            runs.push(json!([round+1, w, trace, track.confirmed.len()]));
        }
    }
    let mut pauses = Vec::new();
    for w in [1, 2, 4] {
        let dir = tempfile::tempdir().unwrap();
        let mut dest = Node::open(dir.path(), cfg.clone(), 1).unwrap();
        let mut track = Tracked::default();
        let first = segment(&a, &mut dest, &mut track, 0, STOP, w);
        drop(dest);
        let mut dest = Node::open(dir.path(), cfg.clone(), 1).unwrap();
        assert_eq!(&dest.read_active().unwrap(), checkpoint.as_ref().unwrap());
        let second = segment(&a, &mut dest, &mut track, STOP, N, w);
        drop(dest);
        let again = Node::open(dir.path(), cfg.clone(), 1).unwrap();
        assert_eq!(again.read_active().unwrap(), expected);
        pauses.push(json!([w, first, second, track.confirmed.len()]));
    }
    let ids: Vec<_> = a.ids.iter().map(hex::encode).collect();
    json!({"batch": batch, "ids": ids, "sizes": a.sizes, "trials": runs, "pauses": pauses})
}

fn main() {
    for batch in [64, 256] {
        println!("{}", exercise(batch));
    }
}
