//! Two isolated recipients. No producer, socket or live service in the timed path.
use serde_json::{json, Value};
use std::{collections::BTreeSet, sync::mpsc::{sync_channel, SyncSender, Receiver},
          thread, time::Instant};
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_pon_node::{development_public, Node, Packet, Settings};
use trnm_protocol::pon_wire::{hash, Envelope, Hash};
include!("transfers.rs");
include!("cpu.rs");

const BATCH: usize = 256;
const ORDER: [[usize; 4]; 8] = [
    [0, 1, 3, 2], [1, 2, 0, 3], [2, 3, 1, 0], [3, 0, 2, 1],
    [1, 2, 0, 3], [3, 0, 2, 1], [0, 1, 3, 2], [2, 3, 1, 0],
];

struct Frame {
    id: Hash,
    raw: Vec<u8>,
    queries: Vec<(Hash, Hash)>,
    response: Vec<u8>,
    active: Vec<u8>,
}

fn prepare() -> Vec<Frame> {
    let dir = tempfile::tempdir().unwrap();
    let cfg = Settings::development(None).unwrap();
    let mut source = Node::open(dir.path(), cfg.clone(), 1).unwrap();
    let mut frames = Vec::new();
    let mut queries = Vec::<Vec<(Hash,Hash)>>::new();
    let mut tip = cfg.genesis();
    for i in 0..16usize {
        let now = cfg.genesis_time()+10*(i+1) as u64;
        let tx = transfers(&cfg, (i*BATCH) as u64, if i<10 {BATCH as u64} else {0});
        let packet = source.make(tip, tx, development_public(77).unwrap(), now, 4096).unwrap();
        tip = source.admit(&packet, now).unwrap();
        assert_eq!(source.activate_observed(tip, now).unwrap(), tip);
        queries.push(packet.transactions.iter().map(|raw| (hash(b"tx-id", &[raw]), tip)).collect());
        let due = if i>=6 {queries[i-6].clone()} else {Vec::new()};
        let response = if i>=6 {
            serde_json::to_vec(&source.confirmations(&due,now).unwrap()).unwrap()
        } else {Vec::new()};
        frames.push(Frame {
            id:tip, raw:packet.encode().unwrap(), queries:due, response,
            active:serde_json::to_vec(&source.read_active().unwrap()).unwrap(),
        });
    }
    frames
}

fn commits(node: &Node) -> [u64;4] {
    let data = node.native_history_arithmetic_observation();
    let sql = &data["sql_commit"];
    assert_eq!(sql["observation_failed"],false);
    let mut out = [0u64;4];
    for item in sql["sites"].as_array().unwrap() {
        let t = &item["totals"];
        let n = t["calls_started"].as_u64().unwrap();
        assert_eq!(t["calls_returned"],n);
        assert_eq!(t["calls_succeeded"],n);
        assert_eq!(item["calls_in_flight"],0);
        assert_eq!(t["wall_unknown_calls"],0);
        match item["site"].as_str().unwrap() {
            "admission_persistence" | "atomic" => {
                let j = if item["site"]=="atomic" {2} else {0};
                out[j] = n;
                out[j+1] = if n==0 {0} else {t["wall_ns"].as_u64().unwrap()};
            }
            _ => assert_eq!(n,0),
        }
    }
    out
}

fn stamp(t: Instant) -> u64 {
    t.elapsed().as_nanos().try_into().unwrap()
}

fn owner(frames: &[Frame], auth: bool, run: Receiver<Instant>, answer: SyncSender<[u64;6]>,
         checkpoint: SyncSender<[u64;4]>) {
    let dir = tempfile::tempdir().unwrap();
    let cfg = Settings::development(None).unwrap();
    let open = || if auth {
        Node::open_with_authenticated_state(dir.path(), cfg.clone(), 1).unwrap()
    } else {
        Node::open(dir.path(), cfg.clone(), 1).unwrap()
    };
    let mut node = open();
    let mut seen = BTreeSet::new();
    let mut before = if auth {commits(&node)} else {[0;4]};
    checkpoint.send([0;4]).unwrap();
    for (i,frame) in frames.iter().enumerate() {
        let h = (i+1) as u64;
        let now = cfg.genesis_time()+10*h;
        let tick = run.recv().unwrap();
        let t0 = stamp(tick);
        let packet = Packet::decode(&frame.raw).unwrap();
        let t1 = stamp(tick);
        let id = node.admit(&packet,now).unwrap();
        assert_eq!(id,frame.id);
        let t2 = stamp(tick);
        assert_eq!(node.activate_observed(id,now).unwrap(),id);
        let t3 = stamp(tick);
        if h>=7 {
            let result = node.confirmations(&frame.queries,now).unwrap();
            assert_eq!(result.ancestry_checked,h);
            assert_eq!(result.distinct_bodies_checked,1);
            assert_eq!(result.observations.len(),BATCH);
            assert_eq!(serde_json::to_vec(&result).unwrap(),frame.response);
            for (o,(tx,origin)) in result.observations.iter().zip(&frame.queries) {
                assert_eq!(o.transaction,hex::encode(tx));
                assert_eq!(o.included_block,hex::encode(origin));
                assert_eq!(o.observed_tip,hex::encode(id));
                assert_eq!(o.included_height+6,h);
                assert_eq!(o.observed_height,h);
                assert_eq!(o.observed_now,now);
                assert_eq!(o.depth,Some(6));
                assert_eq!(o.required_work_delta,format!("{:0128x}",12));
                assert_eq!(o.work_delta,Some(format!("{:0128x}",12)));
                assert!(o.confirmed && !o.finalized && !o.execution_authority && !o.reorged);
                assert!(seen.insert(*tx));
            }
        }
        let t4 = stamp(tick);
        assert_eq!(serde_json::to_vec(&node.read_active().unwrap()).unwrap(),frame.active);
        assert_eq!(seen.len(),i.saturating_sub(5)*BATCH);
        drop(packet);
        answer.send([t0,t1,t2,t3,t4,stamp(tick)]).unwrap();
        if matches!(h,7|16) {
            // No checkpoint work may overlap the second owner's timed service.
            run.recv().unwrap();
            let mut delta = [0u64;4];
            if auth {
                let after = commits(&node);
                for j in 0..4 {
                    delta[j] = after[j].checked_sub(before[j]).unwrap();
                }
                let count = if h==7 {7} else {9};
                assert_eq!((delta[0],delta[2]),(count,count));
            }
            drop(node);
            node = open();
            assert_eq!(serde_json::to_vec(&node.read_active().unwrap()).unwrap(),frame.active);
            let again = node.confirmations(&frame.queries,now).unwrap();
            assert_eq!(serde_json::to_vec(&again).unwrap(),frame.response);
            if auth {before=commits(&node);}
            checkpoint.send(delta).unwrap();
        }
    }
    assert_eq!(seen.len(),BATCH*10);
}

fn trial(frames:&[Frame], arm:usize) -> Value {
    let overlap = arm%2==1;
    let first = arm/2;
    thread::scope(|scope| {
        let mut commands = Vec::new();
        let mut answers = Vec::new();
        let mut checks = Vec::new();
        for auth in [false,true] {
            let (post,run) = sync_channel(1);
            let (answer,read) = sync_channel(1);
            let (checkpoint,barrier) = sync_channel(1);
            scope.spawn(move || owner(frames,auth,run,answer,checkpoint));
            commands.push(post);
            answers.push(read);
            checks.push(barrier);
        }
        for ch in &checks {assert_eq!(ch.recv().unwrap(),[0;4]);}
        let mut rows = Vec::new();
        let mut sql = Vec::new();
        for h in 1..=16 {
            let mut pair = [[0u64;6];2];
            let c0 = cpu();
            let clock = Instant::now();
            commands[first].send(clock).unwrap();
            if overlap {
                commands[1-first].send(clock).unwrap();
            }
            pair[first] = answers[first].recv().unwrap();
            if !overlap {
                commands[1-first].send(clock).unwrap();
            }
            pair[1-first] = answers[1-first].recv().unwrap();
            let wall = stamp(clock);
            let cpu_ns:u64 = (cpu()-c0).try_into().unwrap();
            rows.push(json!([wall,cpu_ns,pair[0],pair[1]]));
            if matches!(h,7|16) {
                for j in 0..2 {
                    commands[j].send(Instant::now()).unwrap();
                    let data = checks[j].recv().unwrap();
                    if j==1 {sql.push(data);} else {assert_eq!(data,[0;4]);}
                }
            }
        }
        json!([arm,rows,sql,BATCH*10])
    })
}

fn main() {
    let frames = prepare();
    let ids:Vec<_> = frames.iter().map(|x|hex::encode(x.id)).collect();
    let sizes:Vec<_> = frames.iter().map(|x|x.raw.len()).collect();
    for (index,pairs) in ORDER.chunks_exact(2).enumerate() {
        let mut trials = Vec::new();
        for order in pairs {
            for arm in order {trials.push(trial(&frames,*arm));}
        }
        println!("{}",json!({"part":index+1,"ids":ids,"sizes":sizes,"trials":trials}));
    }
}
