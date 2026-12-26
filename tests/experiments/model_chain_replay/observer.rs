//! Native development V5 releases over complete PNW1 histories.
//! The fixture file contains unchanged helper functions from the pinned M06 test.
use serde_json::{json, Value};
use std::{path::Path, time::Instant};
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_mvcc_fee::{
    model_evolution_v5 as evolution,
    pon_executor::{Config, State},
    public_evaluation as evaluation,
};
use trnm_pon_node::{Node, Packet, Settings};
use trnm_protocol::{
    integer_evolution_v3::{EvolutionOperationV3, EvolutionWitnessV3},
    pon_wire::{hash, Envelope, Hash},
};
include!("fixture.rs");

const KEYS: [&str; 3] = ["first", "second", "neutral"];

fn make_candidate(r: usize, state: &State, cfg: &Config, vector: &Value) -> EvolutionWitnessV3 {
    let ops = match r {
        0 => initial_operations(),
        1 => {
            let first = trained(1);
            let second = trained(2);
            let delta: Vec<Vec<i16>> = second
                .iter()
                .zip(first)
                .map(|(a, b)| a.iter().zip(b).map(|(&x, y)| x - y).collect())
                .collect();
            vec![rank_two(0, &delta)]
        }
        2 => vec![],
        _ => unreachable!(),
    };
    let mut w =
        evolution::build_witness(state, cfg, public(0), r as u64, [7, 2, 3][r], ops, [0; 32])
            .unwrap();
    assert_eq!(
        evolution::current_model(state, cfg).unwrap().id(),
        w.parent_artifact
    );
    self_root(&mut w, 0, [200000, 40000, 0][r]);
    compare_witness(&w, &vector[KEYS[r]]);
    w
}

fn open(path: &Path, settings: &Settings, auth: bool) -> Node {
    if auth {
        Node::open_with_authenticated_state(path, settings.clone(), 1).unwrap()
    } else {
        Node::open(path, settings.clone(), 1).unwrap()
    }
}

fn check_release(node: &Node, tx: Hash, block: Hash, at: u64, h: u64, now: u64) -> Value {
    let batch = node.confirmations(&[(tx, block)], now).unwrap();
    assert_eq!(batch.ancestry_checked, h);
    assert_eq!(batch.distinct_bodies_checked, 1);
    assert_eq!(batch.observations.len(), 1);
    let row = &batch.observations[0];
    assert_eq!(row.policy, "installed-depth-and-required-work");
    assert_eq!(row.transaction, hex::encode(tx));
    assert_eq!(row.included_block, hex::encode(block));
    assert_eq!(row.included_height, at);
    assert_eq!(row.observed_height, h);
    assert_eq!(row.observed_now, now);
    let (tip, generation) = node.active().unwrap();
    assert_eq!(row.observed_tip, hex::encode(tip));
    assert_eq!(row.active_generation, generation);
    assert_eq!(row.depth, Some(h - at));
    assert_eq!(row.required_work_delta, format!("{:0128x}", 12));
    assert_eq!(row.work_delta, Some(format!("{:0128x}", 2 * (h - at))));
    assert_eq!(row.confirmed, h - at >= 6);
    assert!(!row.finalized && !row.reorged && !row.execution_authority);
    json!([
        h,
        row.observed_tip,
        row.active_generation,
        h - at,
        2 * (h - at),
        12,
        row.confirmed
    ])
}

fn observe(
    node: &Node,
    cid: Hash,
    tx: Hash,
    block: Hash,
    base: u64,
    h: u64,
    now: u64,
    score: u64,
) -> Value {
    let v = serde_json::to_value(node.evaluation_observation(cid, now, 512).unwrap()).unwrap();
    let a = &v["candidate_anchor"];
    assert_eq!(a["transaction_membership_verified"], true);
    assert_eq!(a["transaction"], hex::encode(tx));
    assert_eq!(a["block"], hex::encode(block));
    assert_eq!(a["height"], base + 1);
    assert_eq!(a["confirmed"], true);
    assert_eq!(v["candidate"], hex::encode(cid));
    let (tip, generation) = node.active().unwrap();
    assert_eq!(v["observed_tip"], hex::encode(tip));
    assert_eq!(v["active_generation"], generation);
    assert_eq!(v["observed_height"], h);
    assert_eq!(v["confirmed_prefix_height"], h - 6);
    assert_eq!(v["closure_anchor"]["height"], base + 48);
    assert_eq!(v["closure_anchor"]["confirmed"], h >= base + 54);
    assert_eq!(v["closed_result"]["score"], score);
    for key in [
        "public_ready",
        "objective_model_quality",
        "finalized",
        "execution_authority",
        "adoption_authority",
        "reward_authority",
        "independent_governance_accepted",
    ] {
        assert_eq!(v[key], false);
    }
    json!([
        h,
        v["observed_tip"],
        v["confirmed_prefix_height"],
        v["closed_result_digest"],
        v["closure_anchor"]["block"],
        v["closure_anchor"]["confirmed"],
        score
    ])
}

fn main() {
    let args: Vec<_> = std::env::args().collect();
    assert_eq!(args.len(), 2);
    let auth = match args[1].as_str() {
        "legacy" => false,
        "authenticated_v1" => true,
        _ => unreachable!(),
    };
    let dir = tempfile::tempdir().unwrap();
    let paths = [dir.path().join("a"), dir.path().join("b")];
    let cfg = config();
    let s = Settings::development_with_model_profiles(
        None,
        evaluation::QUORUM_PROFILE,
        "legacy-task-v1",
        evolution::PROFILE,
    )
    .unwrap();
    let vector: Value = serde_json::from_str(include_str!("oracle.json")).unwrap();
    assert_eq!(cfg.params, vector["context"]["params"]);
    assert_eq!(hex::encode(cfg.network), vector["context"]["network"]);
    let mut a = open(&paths[0], &s, auth);
    let mut b = open(&paths[1], &s, !auth);
    let mut tip = s.genesis();
    let mut states = a.read_active().unwrap();
    assert_eq!(states, b.read_active().unwrap());
    let mut wire = 0usize;
    let mut count = 0usize;
    let mut blocks = Vec::new();
    let mut rounds = Vec::new();
    let mut times = Vec::new();
    let mut samples = Vec::new();
    let begin = Instant::now();
    for r in 0usize..3 {
        let base = 128 * r as u64;
        let exp = &vector[KEYS[r]];
        let score = [200000, 40000, 0][r];
        let w = make_candidate(r, &states.2, &cfg, &vector);
        let cid = w.contribution_id;
        let mut accepted = None;
        let mut intake = None;
        let mut closure = Vec::new();
        let mut confirmations = Vec::new();
        let mut refusal = Value::Null;
        let mut events = Vec::new();
        let mut evidence = Value::Null;
        for k in 1u64..=if r < 2 { 128 } else { 62 } {
            let h = base + k;
            let now = s.genesis_time() + 10 * h;
            let txs = match k {
                1 => vec![signed(&cfg, &states.2, 0, 24, w.encode().unwrap())],
                16 | 32 => [1, 2]
                    .into_iter()
                    .map(|who| attest(&cfg, &states.2, cid, who, if k == 16 { 14 } else { 15 }))
                    .collect(),
                56 => {
                    let (rid, tx) = release(&cfg, &states.2, &w, cid, score);
                    assert_eq!(hex::encode(rid), exp["release"]);
                    if r == 2 {
                        let err = a
                            .make(tip, vec![tx], public(3), now, 4096)
                            .err()
                            .unwrap()
                            .to_string();
                        assert_eq!(err, "PUBLIC_EVAL_ADOPTION");
                        assert_eq!(a.read_active().unwrap(), states);
                        refusal = json!(err);
                        vec![]
                    } else {
                        vec![tx]
                    }
                }
                _ => vec![],
            };

            let start = begin.elapsed().as_nanos();
            let packet = a.make(tip, txs.clone(), public(3), now, 4096).unwrap();
            assert_eq!(packet.header.height, h);
            assert_eq!(packet.header.timestamp, now);
            assert_eq!(packet.transactions, txs);
            let made = begin.elapsed().as_nanos();
            tip = a.admit(&packet, now).unwrap();
            assert_eq!(a.activate_observed(tip, now).unwrap(), tip);
            let admitted = begin.elapsed().as_nanos();
            let raw = packet.encode().unwrap();
            let peer = Packet::decode(&raw).unwrap();
            assert_eq!(peer.encode().unwrap(), raw);
            let decoded = begin.elapsed().as_nanos();
            assert_eq!(b.admit(&peer, now).unwrap(), tip);
            assert_eq!(b.activate_observed(tip, now).unwrap(), tip);
            let synced = begin.elapsed().as_nanos();
            wire += raw.len();
            count += txs.len();
            blocks.push(json!([hex::encode(tip), raw.len()]));
            let ids: Vec<_> = txs.iter().map(|tx| hash(b"tx-id", &[tx])).collect();
            if !ids.is_empty() {
                events.push(json!([
                    h,
                    ids.iter().map(hex::encode).collect::<Vec<_>>(),
                    txs.iter().map(Vec::len).collect::<Vec<_>>()
                ]));
            }
            states = a.read_active().unwrap();
            assert_eq!(states, b.read_active().unwrap());
            assert_eq!(states.0, tip);
            let model = evolution::current_model(&states.2, &cfg).unwrap();
            if k >= 56 && r < 2 {
                assert_eq!(states.2["model:current"], exp["release"]);
                assert_eq!(model.id(), w.candidate_artifact);
                assert_eq!(hex::encode(model.encode()), exp["model"]);
            } else {
                assert_eq!(states.2["model:current"], hex::encode(w.parent_ref));
                assert_eq!(model.id(), w.parent_artifact);
            }
            if k == 1 {
                intake = Some((ids[0], tip));
                let e = evolution::evidence(&states.2, cid).unwrap();
                assert_eq!(e["candidate_correct"], [24, 25, 25][r]);
                assert_eq!(e["parent_correct"], [3, 24, 25][r]);
                assert_eq!(e["score"], score);
                assert_eq!(e["fresh_dataset_activation"], false);
                assert_eq!(e["independent_accepted"], false);
                evidence = json!([
                    e["parent_correct"],
                    e["candidate_correct"],
                    e["score"],
                    e["digest"]
                ]);
            }
            if k == 48 || k == 54 || k == 62 {
                let (tx, block) = intake.unwrap();
                let anchor = observe(&a, cid, tx, block, base, h, now, score);
                assert_eq!(anchor, observe(&b, cid, tx, block, base, h, now, score));
                closure.push(anchor);
            }
            if k == 56 && r < 2 {
                accepted = Some((ids[0], tip));
            }
            if let Some((tx, block)) = accepted {
                if k == 56 || k == 61 || k == 62 {
                    let c = check_release(&a, tx, block, base + 56, h, now);
                    assert_eq!(c, check_release(&b, tx, block, base + 56, h, now));
                    confirmations.push(c);
                }
            }

            if k == 62 {
                drop(a);
                drop(b);
                a = open(&paths[0], &s, auth);
                b = open(&paths[1], &s, !auth);
                for node in [&a, &b] {
                    assert_eq!(node.read_active().unwrap(), states);
                    assert_eq!(node.stats().unwrap()["production_activation"], false);
                    let (tx, block) = intake.unwrap();
                    assert_eq!(
                        observe(node, cid, tx, block, base, h, now, score),
                        closure[2]
                    );
                    if let Some((tx, block)) = accepted {
                        assert_eq!(
                            check_release(node, tx, block, base + 56, h, now),
                            confirmations[2]
                        );
                    }
                    let active =
                        evolution::current_model(&node.read_active().unwrap().2, &cfg).unwrap();
                    assert_eq!(
                        hex::encode(active.encode()),
                        vector[KEYS[r.min(1)]]["model"]
                    );
                }
                samples.push(json!([h, begin.elapsed().as_nanos()]));
            }
            times.push(json!([
                made - start,
                admitted - made,
                decoded - admitted,
                synced - decoded,
                begin.elapsed().as_nanos() - synced
            ]));
        }
        rounds.push(
            json!({"contribution":hex::encode(cid),"parent":hex::encode(w.parent_ref),
 "events":events,"closure":closure,"evidence":evidence,"release_observations":confirmations,
 "refusal":refusal,"current":states.2["model:current"]}),
        );
    }
    assert_eq!(count, 17);
    println!(
        "{}",
        json!({"wire_bytes":wire,"transactions":count,"blocks":blocks,"rounds":rounds,
 "profile":evolution::PROFILE,"genesis":hex::encode(s.genesis()),"network":hex::encode(cfg.network),
 "tip":hex::encode(tip),"elapsed_ns":begin.elapsed().as_nanos(),"samples_ns":samples,
 "timings_ns":times,"producer":args[1]})
    );
}
