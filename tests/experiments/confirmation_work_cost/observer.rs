//! Four local observation policies at identical verified active tips.
use std::{
    cmp::Reverse,
    collections::{BTreeSet, BinaryHeap},
    path::Path,
    time::Instant,
};
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_pon_node::{consensus, development_public, Node, Settings};
use trnm_protocol::pon_wire::{hash, Envelope, Hash};
include!("transfers.rs");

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

fn number(bytes: &[u8]) -> u64 {
    assert_eq!(bytes.len(), 64);
    assert!(bytes[..56].iter().all(|x| *x == 0));
    u64::from_be_bytes(bytes[56..].try_into().unwrap())
}

struct Row {
    tx: Hash,
    block: Hash,
    unit: u64,
    cumulative: u64,
}

#[derive(Default)]
struct Client {
    total: u64,
    credits: Vec<u64>,
    eligible: BinaryHeap<Reverse<(u64, usize)>>,
    fifo: usize,
    polls: Vec<usize>,
    first: Vec<usize>,
    calls: u64,
    rows: u64,
    links: u64,
    headers: u64,
    elapsed_cpu: u128,
    elapsed_wall: u128,
}

impl Client {
    fn step(&mut self, mode: usize, node: &Node, h: usize, now: u64, r: &[Row]) {
        let top = &r[h - 1];
        if self.first.len() == 64 && self.first.iter().all(|&a| a != 0) {
            return;
        }
        if h <= 64 {
            self.first.push(0);
        }
        if mode != 0 {
            if mode == 3 {
                let reply = node.stats().unwrap();
                assert_eq!(reply["height"], h as u64);
                assert_eq!(reply["tip"], hex::encode(top.block));
                self.total =
                    number(&hex::decode(reply["chainwork_hex"].as_str().unwrap()).unwrap());
                self.headers += 1;
            } else {
                self.total += top.unit;
            }
            assert_eq!(self.total, top.cumulative);
            if h <= 64 {
                let last = if h == 1 { 0 } else { r[h - 2].cumulative };
                assert_eq!(self.total - last, top.unit);
                self.credits.push(self.total + 6 * (self.total - last));
            }
        }
        let mut ask = Vec::new();
        if mode == 0 {
            if (7..=70).contains(&h) {
                self.polls.push(h - 6);
            }
            ask = std::mem::take(&mut self.polls);
        } else if mode == 2 {
            while self.fifo < 64 && self.fifo + 7 <= h && self.credits[self.fifo] <= self.total {
                self.fifo += 1;
                ask.push(self.fifo);
            }
        } else {
            if (7..=70).contains(&h) {
                self.eligible.push(Reverse((self.credits[h - 7], h - 6)));
            }
            while let Some(&Reverse((need, j))) = self.eligible.peek() {
                if need > self.total {
                    break;
                }
                self.eligible.pop();
                ask.push(j);
            }
            ask.sort_unstable();
        }
        if ask.is_empty() {
            return;
        }
        let query: Vec<_> = ask.iter().map(|&j| (r[j - 1].tx, r[j - 1].block)).collect();
        let batch = node.confirmations(&query, now).unwrap();
        assert_eq!(batch.ancestry_checked, h as u64);
        assert_eq!(batch.distinct_bodies_checked, ask.len());
        assert_eq!(batch.observations.len(), ask.len());
        self.calls += 1;
        self.links += batch.ancestry_checked;
        self.rows += batch.distinct_bodies_checked as u64;
        for (row, j) in batch.observations.iter().zip(ask) {
            let at = &r[j - 1];
            assert_eq!(row.observed_tip, hex::encode(top.block));
            assert_eq!(row.observed_height, h as u64);
            assert_eq!(row.observed_now, now);
            assert_eq!(row.included_height, j as u64);
            assert_eq!(row.included_block, hex::encode(at.block));
            assert_eq!(row.transaction, hex::encode(at.tx));
            assert_eq!(row.depth, Some((h - j) as u64));
            assert_eq!(row.policy, "installed-depth-and-required-work");
            let need = number(&hex::decode(&row.required_work_delta).unwrap());
            let delta = number(&hex::decode(row.work_delta.as_ref().unwrap()).unwrap());
            assert_eq!(need, at.unit * 6);
            assert_eq!(delta, top.cumulative - at.cumulative);
            assert_eq!(row.confirmed, h - j >= 6 && delta >= need);
            assert!(!row.finalized && !row.reorged && !row.execution_authority);
            assert_eq!(self.first[j - 1], 0);
            if row.confirmed {
                self.first[j - 1] = h;
            } else {
                assert_eq!(mode, 0);
                self.polls.push(j);
            }
        }
    }
}

fn main() {
    let a: Vec<_> = std::env::args().collect();
    assert_eq!(a.len(), 4);
    let auth = match a[1].as_str() {
        "legacy" => false,
        "authenticated_v1" => true,
        _ => panic!("owner"),
    };
    let gaps: [u64; 5] = match a[2].as_str() {
        "even" => [10; 5],
        "pulse" => [5, 20, 5, 20, 10],
        "graded" => [8, 6, 15, 20, 10],
        _ => panic!("clock"),
    };
    let rotation = a[3].parse::<usize>().unwrap();
    assert!(rotation < 8);
    let dir = tempfile::tempdir().unwrap();
    let s = Settings::development(None).unwrap();
    let mut node = open(dir.path(), &s, auth);
    let mut tip = s.genesis();
    let mut time = s.genesis_time();
    let mut total = 0;
    let mut r = Vec::new();
    let mut unique = BTreeSet::new();
    let mut clients: [Client; 4] = std::array::from_fn(|_| Client::default());
    let mut ids = Vec::new();
    for h in 1usize..=80 {
        time += gaps[(h - 1) / 16];
        let count = u64::from(h <= 64);
        let tx = transfers(&s, h as u64 - 1, count);
        let pkt = node
            .make(tip, tx, development_public(77).unwrap(), time, 4096)
            .unwrap();
        assert_eq!(pkt.header.height, h as u64);
        assert_eq!(pkt.header.timestamp, time);
        assert_eq!(pkt.header.target, node.expected_target(tip).unwrap());
        assert_eq!(pkt.transactions.len() as u64, count);
        let work = number(&consensus::required_work(pkt.header.target).unwrap().bytes());
        assert!(work > 0);
        total += work;
        tip = node.admit(&pkt, time).unwrap();
        assert_eq!(node.activate_observed(tip, time).unwrap(), tip);
        ids.push(hex::encode(tip));
        if h % 16 == 0 {
            let active = node.read_active().unwrap();
            drop(node);
            node = open(dir.path(), &s, auth);
            assert_eq!(node.read_active().unwrap(), active);
        }
        let tx = if h <= 64 {
            let id = hash(b"tx-id", &[&pkt.transactions[0]]);
            assert!(unique.insert(id));
            id
        } else {
            [0; 32]
        };
        r.push(Row {
            tx,
            block: tip,
            unit: work,
            cumulative: total,
        });
        for k in [0, 1, 3, 2] {
            let i = (rotation + k + h - 1) % 4;
            let cli = &mut clients[i];
            let start = Instant::now();
            let c = cpu();
            cli.step(i, &node, h, time, &r);
            cli.elapsed_cpu += cpu() - c;
            cli.elapsed_wall += start.elapsed().as_nanos();
        }
    }
    assert_eq!(clients[0].first, clients[1].first);
    assert_eq!(clients[1].first, clients[3].first);
    assert_eq!(unique.len(), 64);
    println!("[{:?}", ids);
    for cli in clients {
        assert_eq!(cli.first.len(), 64);
        assert!(cli.first.iter().all(|h| *h > 0));
        println!(
            ",[{},{},{},{},{},{},{:?}]",
            cli.calls,
            cli.rows,
            cli.links,
            cli.headers,
            cli.elapsed_cpu,
            cli.elapsed_wall,
            cli.first
        );
    }
    println!("]");
}
