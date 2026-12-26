// Native evaluation on the controlled owner-signed route panels.
use trnm_mvcc_fee::model_task_windows_v1::PinnedTaskWindows;

fn joint_model(cfg: &Config, state: &State, plan: &Value, r: u64) -> EvolutionWitnessV3 {
    let ops = plan["ops"]
        .as_array()
        .unwrap()
        .iter()
        .map(|op| {
            let target = op["target"].as_u64().unwrap().try_into().unwrap();
            let rank = op["rank"].as_u64().unwrap().try_into().unwrap();
            let factors = op["factors"]
                .as_array()
                .unwrap()
                .iter()
                .map(|n| n.as_i64().unwrap().try_into().unwrap())
                .collect();
            EvolutionOperationV3 {
                target,
                rank,
                factors,
            }
        })
        .collect();
    let mut w = evolution::build_witness(state, cfg, public(0), r, 7, ops, [0; 32]).unwrap();
    self_root(&mut w, 0, plan["score"].as_u64().unwrap());
    assert_eq!(hex::encode(w.candidate_artifact), plan["artifact"]);
    w
}

fn main() {
    let args: Vec<_> = std::env::args().collect();
    assert_eq!(args.len(), 3);
    let auth = match args[1].as_str() {
        "legacy" => false,
        "authenticated_v1" => true,
        _ => panic!(),
    };

    let plan: Value = serde_json::from_str(include_str!("plan.json")).unwrap();
    assert!(plan["eligible"]
        .as_array()
        .unwrap()
        .iter()
        .any(|v| v.as_str() == Some(args[2].as_str())));
    let pin = Some(PinnedTaskWindows {
        raw: include_bytes!("window.json"),
        sha256: digest(&plan["sha256"]),
        owner: digest(&plan["owner"]),
    });
    let cfg = Config::installed_with_model_profiles_and_task_windows(
        evaluation::QUORUM_PROFILE,
        "legacy-task-v1",
        evolution::PROFILE,
        pin,
    )
    .unwrap();
    assert_ne!(cfg.network, config().network);
    let s = Settings::development_with_model_profiles_and_task_windows(
        None,
        evaluation::QUORUM_PROFILE,
        "legacy-task-v1",
        evolution::PROFILE,
        pin,
    )
    .unwrap();
    let dir = tempfile::tempdir().unwrap();
    let paths = [dir.path().join("a"), dir.path().join("b")];
    let mut a = open(&paths[0], &s, auth);
    let mut b = open(&paths[1], &s, !auth);
    let mut tip = s.genesis();
    let mut results = Vec::new();
    let mut packet_bytes = 0usize;
    let begin = Instant::now();
    for r in 0..2usize {
        let base = 128 * r as u64;
        let exp = &plan["models"][if r == 0 { "parent" } else { args[2].as_str() }];
        let score = exp["score"].as_u64().unwrap();
        assert!(score > 0);
        let w = joint_model(&cfg, &a.read_active().unwrap().2, exp, r as u64);
        let cid = w.contribution_id;
        let mut tx = None;
        let mut origin = None;
        let mut before = None;
        let mut evidence = None;
        let mut release_id = None;
        let mut observed = Vec::new();
        let round_tip = tip;
        for k in 1..=if r == 0 { 128 } else { 62 } {
            let h = base + k;
            let now = s.genesis_time() + 10 * h;
            let txs = match k {
                1 => vec![signed(
                    &cfg,
                    &a.read_active().unwrap().2,
                    0,
                    24,
                    w.encode().unwrap(),
                )],
                16 | 32 => {
                    let state = a.read_active().unwrap().2;
                    [1, 2]
                        .into_iter()
                        .map(|who| attest(&cfg, &state, cid, who, if k == 16 { 14 } else { 15 }))
                        .collect()
                }
                56 => {
                    let (id, t) = release(&cfg, &a.read_active().unwrap().2, &w, cid, score);
                    release_id = Some(id);
                    vec![t]
                }
                _ => vec![],
            };
            let p = a.make(tip, txs.clone(), public(3), now, 4096).unwrap();
            assert_eq!(p.header.height, h);
            assert_eq!(p.transactions, txs);
            tip = a.admit(&p, now).unwrap();
            assert_eq!(a.activate_observed(tip, now).unwrap(), tip);
            let raw = p.encode().unwrap();
            packet_bytes += raw.len();
            let received = Packet::decode(&raw).unwrap();
            assert_eq!(b.admit(&received, now).unwrap(), tip);
            assert_eq!(b.activate_observed(tip, now).unwrap(), tip);
            let state = a.read_active().unwrap();
            assert_eq!(state, b.read_active().unwrap());
            if k == 1 {
                origin = Some((hash(b"tx-id", &[&txs[0]]), tip));
                let e = evolution::evidence(&state.2, cid).unwrap();
                assert_eq!(e["tasks"], plan["roots"][r]);
                assert_eq!(e["rows"], 18);
                assert_eq!(e["candidate_correct"], exp["current"]);
                assert_eq!(e["parent_correct"], exp["previous"]);
                assert_eq!(e["strongest_correct"], exp["strongest"]);
                assert_eq!(e["score"], score);
                assert_eq!(e["task_window"]["source_class"], "controlled-source");
                assert_eq!(e["independent_accepted"], false);
                assert_eq!(e["prospective_accepted"], false);
                assert_eq!(e["public_reward_eligible"], false);
                for c in e["controls"].as_array().unwrap() {
                    let role = c["role"].as_str().unwrap();
                    assert_eq!(c["correct"], plan["controls"][role][r + 1]);
                }
                assert_eq!(e["controls"].as_array().unwrap().len(), 4);
                assert_eq!(e["fresh_dataset_activation"], false);
                evidence = Some(json!([
                    e["tasks"],
                    e["parent_correct"],
                    e["candidate_correct"],
                    e["strongest_correct"],
                    e["score"],
                    e["digest"]
                ]));
            }
            if k == 54 {
                let (id, block) = origin.unwrap();
                let v = observe(&a, cid, id, block, base, h, now, score);
                assert_eq!(v, observe(&b, cid, id, block, base, h, now, score));
                before = Some(v);
            }
            if k == 56 {
                tx = Some((hash(b"tx-id", &[&txs[0]]), tip));
            }
            if let Some((id, block)) = tx {
                assert_eq!(state.2["model:current"], hex::encode(release_id.unwrap()));
                if k == 56 || k == 61 || k == 62 {
                    let c = check_release(&a, id, block, base + 56, h, now);
                    assert_eq!(c, check_release(&b, id, block, base + 56, h, now));
                    observed.push(c);
                }
                if k == 62 {
                    drop(a);
                    drop(b);
                    a = open(&paths[0], &s, auth);
                    b = open(&paths[1], &s, !auth);
                    for node in [&a, &b] {
                        let after = node.read_active().unwrap();
                        assert_eq!(after, state);
                        assert_eq!(node.stats().unwrap()["production_activation"], false);
                        assert_eq!(
                            check_release(node, id, block, base + 56, h, now),
                            observed[2]
                        );
                        let m = evolution::current_model(&after.2, &cfg).unwrap();
                        assert_eq!(hex::encode(m.encode()), exp["model"]);
                        assert_eq!(m.id(), w.candidate_artifact);
                    }
                }
            } else {
                assert_eq!(state.2["model:current"], hex::encode(w.parent_ref));
            }
        }
        results.push(json!({
            "start_tip":hex::encode(round_tip), "end_tip":hex::encode(tip),
            "candidate":hex::encode(cid), "parent":hex::encode(w.parent_ref),
            "evidence":evidence.unwrap(), "closure":before.unwrap(),
            "release":hex::encode(release_id.unwrap()), "transaction":hex::encode(tx.unwrap().0),
            "artifact":exp["artifact"], "observations":observed
        }));
    }
    println!(
        "{}",
        json!({"producer":args[1],"strategy":args[2],"rounds":results,
        "packet_bytes":packet_bytes,"network":hex::encode(cfg.network),
        "genesis":hex::encode(s.genesis()),"elapsed_ns":begin.elapsed().as_nanos()})
    );
}
