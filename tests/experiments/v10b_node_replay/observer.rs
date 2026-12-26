//! Original development nodes with an encoded in-memory handoff and two persistent stores.
use serde_json::{json, Value};
use std::{collections::BTreeSet, path::Path, time::Instant};
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_mvcc_fee::pon_executor::{root, State};
use trnm_pon_node::{consensus, development_public, Node, Packet, Settings};
use trnm_protocol::pon_wire::{hash, Envelope, Hash};
include!("transfers.rs");

fn open(path: &str, cfg: &Settings, auth: bool, workers: usize) -> Node {
    if auth {
        Node::open_with_authenticated_state(Path::new(path), cfg.clone(), workers).unwrap()
    } else {
        Node::open(Path::new(path), cfg.clone(), workers).unwrap()
    }
}

fn ns(t: Instant) -> u64 {
    t.elapsed().as_nanos().try_into().unwrap()
}

fn digest(bytes: &[u8]) -> String {
    hex::encode(hash(b"local-v10b-replay-evidence-v1", &[bytes]))
}

fn number(bytes: &[u8]) -> u64 {
    assert_eq!(bytes.len(), 64);
    assert!(bytes[..56].iter().all(|v| *v == 0));
    u64::from_be_bytes(bytes[56..].try_into().unwrap())
}

fn counters(owner: &Node) -> [u64; 5] {
    let v = owner.native_history_arithmetic_observation();
    assert_eq!(v["stage_observation_failed"], false);
    assert_eq!(v["has_consensus_authority"], false);
    [
        "active_candidates",
        "historical_candidates",
        "checked_apply",
        "rebuilt_tree",
        "full_root",
    ]
    .map(|k| {
        v["counters"][format!("execution_parent_{k}")]
            .as_u64()
            .unwrap()
    })
}

fn ledger(state: &State, h: u64, count: u64) {
    let sent = h.min(10) * count / 4;
    for i in 0..4 {
        let account = format!("account:{}", hex::encode(development_public(i).unwrap()));
        assert_eq!(state[&account]["nonce"], sent);
        assert_eq!(state[&account]["balance"], 10_000_000 - 299 * sent);
    }
    assert_eq!(state["meta:issued"], 40_000_000 + 1000 * h);
    assert_eq!(
        state.keys().filter(|k| k.starts_with("reward:")).count(),
        h as usize
    );
}

struct Batch {
    height: u64,
    queries: Vec<(Hash, Hash)>,
    including_work: u64,
    unit: u64,
}

struct View {
    tip: Hash,
    height: u64,
    work: u64,
    generation: u64,
    now: u64,
}

fn observe(nodes: (&Node, &Node), cfg: &Settings, batch: &Batch, view: &View) -> (Value, [u64; 2]) {
    let start = Instant::now();
    let x = nodes.0.confirmations(&batch.queries, view.now).unwrap();
    let left = ns(start);
    let start = Instant::now();
    let y = nodes.1.confirmations(&batch.queries, view.now).unwrap();
    let right = ns(start);
    let encoded = serde_json::to_vec(&x).unwrap();
    assert_eq!(encoded, serde_json::to_vec(&y).unwrap());
    assert_eq!(x.ancestry_checked, view.height);
    assert_eq!(x.distinct_bodies_checked, 1);
    assert_eq!(x.observations.len(), batch.queries.len());
    let depth = view.height - batch.height;
    let delta = view.work - batch.including_work;
    let required = 6 * batch.unit;
    let confirmed = depth >= 6 && delta >= required;
    assert_eq!(confirmed, depth >= 6);
    for (o, (tx, block)) in x.observations.iter().zip(&batch.queries) {
        assert_eq!(o.transaction, hex::encode(tx));
        assert_eq!(o.included_block, hex::encode(block));
        assert_eq!(o.included_height, batch.height);
        assert_eq!(o.observed_tip, hex::encode(view.tip));
        assert_eq!(o.observed_height, view.height);
        assert_eq!(o.observed_now, view.now);
        assert_eq!(o.active_generation, view.generation);
        assert_eq!(o.policy, "installed-depth-and-required-work");
        assert_eq!(o.genesis, hex::encode(cfg.genesis()));
        assert_eq!(o.network, hex::encode(cfg.network()));
        assert_eq!(o.parameters, hex::encode(cfg.parameters()));
        assert_eq!(o.depth, Some(depth));
        assert_eq!(o.required_work_delta, format!("{required:0128x}"));
        assert_eq!(o.work_delta, Some(format!("{delta:0128x}")));
        assert_eq!(o.confirmed, confirmed);
        assert!(!o.reorged && !o.finalized && !o.execution_authority);
    }
    (
        json!([
            batch.height,
            depth,
            delta,
            required,
            confirmed,
            x.observations.len(),
            digest(&encoded)
        ]),
        [left, right],
    )
}

fn main() {
    let args: Vec<_> = std::env::args().collect();
    let size: u64 = args[1].parse().unwrap();
    let workers: usize = args[2].parse().unwrap();
    let auth = args[3] == "authenticated";
    assert!([64, 256].contains(&size) && [1, 8].contains(&workers));
    assert!(auth || args[3] == "legacy");
    let cfg = Settings::development(None).unwrap();
    let started = Instant::now();
    let mut a = open("producer", &cfg, auth, workers);
    let mut b = open("peer", &cfg, !auth, workers);
    let opened = ns(started);
    let initial = counters(if auth { &a } else { &b });
    let mut batches = Vec::<Batch>::new();
    let mut all = BTreeSet::new();
    let mut done = BTreeSet::new();
    let mut canonical = Vec::new();
    let mut rows = Vec::new();
    let mut archive = Vec::new();
    let mut tip = cfg.genesis();
    let miner = development_public(77).unwrap();
    let mut total = 0u64;
    let online = Instant::now();
    for h in 1..=16u64 {
        let now = cfg.genesis_time() + 10 * h;
        let count = if h <= 10 { size } else { 0 };
        let target = a.expected_target(tip).unwrap();
        assert_eq!(b.expected_target(tip).unwrap(), target);
        let work = number(&consensus::required_work(target).unwrap().bytes());
        assert!(work > 0);
        total += work;
        let t = Instant::now();
        let transactions = transfers(&cfg, (h - 1) * size, count);
        let sign = ns(t);
        let t = Instant::now();
        let packet = a.make(tip, transactions, miner, now, 4096).unwrap();
        let make = ns(t);
        let head = &packet.header;
        assert_eq!(
            (head.height, head.parent, head.timestamp, head.target),
            (h, tip, now, target)
        );
        assert_eq!(packet.transactions.len(), count as usize);
        let t = Instant::now();
        tip = a.admit(&packet, now).unwrap();
        let local_admit = ns(t);
        assert_eq!(tip, packet.id().unwrap());
        let t = Instant::now();
        assert_eq!(a.activate_observed(tip, now).unwrap(), tip);
        let local_activate = ns(t);
        let t = Instant::now();
        let bytes = packet.encode().unwrap();
        let peer = Packet::decode(&bytes).unwrap();
        assert_eq!(peer.encode().unwrap(), bytes);
        let codec = ns(t);
        let t = Instant::now();
        assert_eq!(b.admit(&peer, now).unwrap(), tip);
        let remote_admit = ns(t);
        let t = Instant::now();
        assert_eq!(b.activate_observed(tip, now).unwrap(), tip);
        let remote_activate = ns(t);
        let t = Instant::now();
        let x = a.read_active().unwrap();
        let y = b.read_active().unwrap();
        let read = ns(t);
        assert_eq!(x, y);
        assert_eq!(x.0, tip);
        assert_eq!(x.1, h);
        assert_eq!(root(&x.2).unwrap(), head.state);
        ledger(&x.2, h, size);
        if count > 0 {
            let queries = packet
                .transactions
                .iter()
                .map(|raw| {
                    assert_eq!(raw.len(), 199);
                    let id = hash(b"tx-id", &[raw]);
                    assert!(all.insert(id));
                    (id, tip)
                })
                .collect();
            batches.push(Batch {
                height: h,
                queries,
                including_work: total,
                unit: work,
            });
        }
        let view = View {
            height: h,
            tip,
            now,
            generation: x.1,
            work: total,
        };
        let mut observed = Vec::new();
        let mut costs = [[0u64; 2]; 2];
        for lag in [5, 6] {
            if h > lag && h - lag <= 10 {
                let entry = &batches[(h - lag - 1) as usize];
                let (value, times) = observe((&a, &b), &cfg, entry, &view);
                costs[(lag - 5) as usize] = times;
                if lag == 6 {
                    for &(id, _) in &entry.queries {
                        assert!(done.insert(id));
                    }
                }
                observed.push(value);
            }
        }
        rows.push([
            sign,
            make,
            local_admit,
            local_activate,
            codec,
            remote_admit,
            remote_activate,
            read,
            costs[0][0],
            costs[0][1],
            costs[1][0],
            costs[1][1],
            ns(online),
        ]);
        canonical.push(json!([
            h,
            hex::encode(tip),
            hex::encode(target),
            work,
            total,
            head.nonce + 1,
            bytes.len(),
            packet.proof.len(),
            digest(&bytes),
            hex::encode(head.state),
            hex::encode(head.receipts),
            x.2.len(),
            observed
        ]));
        archive.push((tip, bytes));
    }
    let online_ns = ns(online);
    assert_eq!(all, done);
    assert_eq!(done.len() as u64, size * 10);
    let end = counters(if auth { &a } else { &b });
    let expected = a.read_active().unwrap();
    assert_eq!(b.read_active().unwrap(), expected);
    let t = Instant::now();
    drop(a);
    drop(b);
    let closed = ns(t);
    let t = Instant::now();
    let a = open("producer", &cfg, auth, workers);
    let b = open("peer", &cfg, !auth, workers);
    let reopened = ns(t);
    let t = Instant::now();
    let now = cfg.genesis_time() + 160;
    for node in [&a, &b] {
        assert_eq!(node.read_active().unwrap(), expected);
        let stats = node.stats().unwrap();
        assert_eq!(stats["height"], 16);
        assert_eq!(stats["tip"], hex::encode(tip));
        assert_eq!(stats["production_activation"], false);
        assert_eq!(
            number(&hex::decode(stats["chainwork_hex"].as_str().unwrap()).unwrap()),
            total
        );
        for (block, bytes) in &archive {
            assert_eq!(node.packet(*block).unwrap().encode().unwrap(), *bytes);
        }
    }
    let restored = ns(t);
    let view = View {
        height: 16,
        tip,
        now,
        generation: expected.1,
        work: total,
    };
    let mut reread = Vec::new();
    let mut replay = [0u64; 2];
    for item in &batches {
        let (value, ns) = observe((&a, &b), &cfg, item, &view);
        replay[0] += ns[0];
        replay[1] += ns[1];
        reread.push(value);
    }
    let checked = ns(started);
    let bindings: [u64; 5] = std::array::from_fn(|i| end[i].checked_sub(initial[i]).unwrap());
    println!(
        "{}",
        json!({
            "history":{"batch":size,"genesis":hex::encode(cfg.genesis()),"network":hex::encode(cfg.network()),
              "parameters":hex::encode(cfg.parameters()),"timestamp":cfg.genesis_time(),
              "blocks":canonical,"final":reread},
            "sample":{"producer":args[3],"workers":workers,"batch":size,"rows":rows,
              "opened":opened,"online":online_ns,"closed":closed,"reopened":reopened,"restored":restored,
              "requery":replay,"checked":checked,"confirmed":done.len(),"authenticated_bindings":bindings}
        })
    );
}
