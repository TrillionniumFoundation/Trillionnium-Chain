//! Existing observation APIs on public development fixtures. No host clock changes.
use serde_json::{json, Value};
use std::path::Path;
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_pon_node::{development_public, Error, ErrorCode, ErrorKind, Node, Settings};
use trnm_protocol::pon_wire::{hash, Envelope, Hash};
include!("transfers.rs");

fn open(path: &Path, cfg: &Settings, which: &str) -> Node {
    match which {
        "legacy" => Node::open(path, cfg.clone(), 1),
        "authenticated" => Node::open_with_authenticated_state(path, cfg.clone(), 1),
        "growth" => Node::open_with_permanent_account_growth_v2(path, cfg.clone()),
        _ => panic!("backend"),
    }
    .unwrap()
}

fn deferred<T>(result: Result<T, Error>) {
    let e = result.err().expect("expected a deferred observation");
    assert!(e.is(ErrorCode::TimeDeferred), "{e:?}");
    assert_eq!(e.kind(), ErrorKind::StaleContext);
    assert!(!e.requires_owner_stop());
}

fn sample(owner: &Node, query: (Hash, Hash), tip: Hash, height: u64, start: u64) -> Value {
    let active = owner.active().unwrap();
    assert_eq!(active.0, tip);
    let mut repeat = None;
    for t in [start - 1, start, start + 1, start - 1, start] {
        if t < start {
            deferred(owner.check_observed_history(tip, t));
            deferred(owner.confirmations(&[query], t));
        } else {
            owner.check_observed_history(tip, t).unwrap();
            let batch = owner.confirmations(&[query], t).unwrap();
            assert_eq!(batch.ancestry_checked, height);
            assert_eq!(batch.observations.len(), 1);
            let o = &batch.observations[0];
            assert_eq!(o.observed_now, t);
            assert_eq!(o.observed_height, height);
            assert_eq!(o.active_generation, active.1);
            assert_eq!(o.depth, Some(height - 1));
            assert_eq!(o.confirmed, height >= 7);
            assert!(!o.finalized && !o.execution_authority && !o.reorged);
            if t == start {
                let r = json!([
                    o.active_generation,
                    o.depth,
                    o.confirmed,
                    o.finalized,
                    o.execution_authority,
                    o.work_delta,
                    o.required_work_delta
                ]);
                if let Some(previous) = repeat.replace(r.clone()) {
                    assert_eq!(r, previous);
                }
            }
        }
        assert_eq!(active, owner.active().unwrap());
    }
    repeat.unwrap()
}

fn run(which: &str, offsets: [u64; 8], tag: &str) -> Value {
    let cfg = if which == "growth" {
        Settings::development_with_profiles(
            None,
            "native-public-evaluation-dev-v1",
            trnm_mvcc_fee::continuity_v1::PROFILE,
        )
        .unwrap()
        .with_permanent_account_growth_v2("clock-sample-dev-v1")
        .unwrap()
    } else {
        Settings::development(None).unwrap()
    };
    let path = format!("{which}-{tag}");
    let p = Path::new(&path);
    let mut node = open(p, &cfg, which);
    let miner = development_public(77).unwrap();
    let mut tip = cfg.genesis();
    let mut query = None;
    let mut high = 0;
    let mut rows = Vec::new();
    for (idx, offset) in offsets.into_iter().enumerate() {
        let h = idx as u64 + 1;
        let t = cfg.genesis_time() + offset;
        let tx = transfers(&cfg, 0, u64::from(h == 1));
        high = high.max(t);
        let eligible = high - 120;
        let old = node.active().unwrap();
        assert_eq!(old.0, tip);
        if h == 1 {
            query = Some((hash(b"tx-id", &[&tx[0]]), tip));
        }
        if which == "growth" {
            let packet = node
                .make_growth_consensus_maintenance(tip, tx, miner, t, 4096)
                .unwrap();
            assert_eq!(
                (packet.header.ledger.timestamp, packet.header.ledger.height),
                (t, h)
            );
            deferred(node.admit_growth(&packet, t - 121));
            assert_eq!(old, node.active().unwrap());
            tip = node.admit_growth(&packet, eligible).unwrap();
            assert_eq!(tip, packet.id().unwrap());
        } else {
            let packet = node.make(tip, tx, miner, t, 4096).unwrap();
            assert_eq!((packet.header.timestamp, packet.header.height), (t, h));
            deferred(node.admit(&packet, t - 121));
            assert_eq!(old, node.active().unwrap());
            tip = node.admit(&packet, eligible).unwrap();
            assert_eq!(tip, packet.id().unwrap());
        }
        if h == 1 {
            query.as_mut().unwrap().1 = tip;
        }
        deferred(node.check_observed_history(tip, eligible - 1));
        deferred(node.activate_observed(tip, eligible - 1));
        assert_eq!(old, node.active().unwrap());
        assert_eq!(node.activate_observed(tip, eligible).unwrap(), tip);
        let first = sample(&node, query.unwrap(), tip, h, eligible);
        drop(node);
        node = open(p, &cfg, which);
        assert_eq!(node.recover().unwrap(), tip);
        let reopened = sample(&node, query.unwrap(), tip, h, eligible);
        assert_eq!(first, reopened);
        rows.push(json!([
            h,
            offset,
            eligible - cfg.genesis_time(),
            hex::encode(tip),
            first
        ]));
    }
    json!({"backend":which,"schedule":tag,"rows":rows})
}
fn main() {
    let which = std::env::args().nth(1).unwrap();
    for (tag, offsets) in [
        ("rising", [130, 140, 150, 160, 170, 180, 190, 200]),
        ("peak", [130, 140, 190, 150, 160, 170, 180, 200]),
    ] {
        println!("{}", run(&which, offsets, tag));
    }
}
