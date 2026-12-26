// Explicit stops and read-only observations on isolated public development state.
use trnm_pon_node::{native_cell_shard_repair_subject_v1, NativeCellShardRepairRequestV1};
fn repair_id() -> R<Value> {
    Ok(serde_json::from_slice(&fs::read("repair.json")?)?)
}
fn state(node: &mut Node, j: &Journal, s: &Session) -> R<Value> {
    let report = j.report()?;
    let keys = [hex::encode(id(0, 3)), hex::encode(id(200, 3))];
    let mut rows = vec![];
    for r in report["budgets"].as_array().unwrap() {
        if keys.iter().any(|k| r["budget"] == *k) {
            rows.push(r.clone());
        }
    }
    let mut observations = vec![];
    if !s.tasks.is_empty() {
        let mut tasks = vec![s.tasks[0].clone()];
        if Path::new("repair.json").exists() {
            tasks.push(repair_id()?);
        }
        for tx in tasks {
            let o = node.observe_funding(funding_id(&tx)?)?;
            let balance = o.row.as_ref().and_then(|r| r["remaining"].as_u64());
            observations.push(json!([
                tx,
                o.anchor.height,
                hex::encode(o.anchor.block),
                balance
            ]));
        }
    }
    Ok(
        json!({"rows":rows,"sources":report["source_count"],"claims":report["claim_count"],
        "journal":report["journal_root"],"sequence":report["sequence"],
        "chain":observations,"balances":balances(node)?}),
    )
}
fn charge(cache: &CellStoreV1) -> R<Value> {
    let u = cache.cache_usage()?;
    Ok(json!([u.logical_bytes, u.chunk_rows, u.manifest_rows]))
}
fn inspect(p: &mut Platform, dl: Instant) -> R<Value> {
    let c = &p.file.plan().chunks()[0].slots()[0];
    let v = &mut p.providers[0];
    assert_eq!(v.descriptor(c.binding(), c.operation(), dl)?, *c);
    let result = match v.inspect_target(c.binding(), c.operation(), dl, &mut || Ok(())) {
        Ok(item) => json!([
            "verified",
            hex::encode(item.shard().id()),
            item.shard().encode().len()
        ]),
        Err(e) => json!(["unavailable", format!("{e}")]),
    };
    Ok(json!([
        hex::encode(v.store_id()),
        hex::encode(c.operation()),
        result
    ]))
}
fn repair_request(p: &Platform, task: &Value) -> R<NativeCellShardRepairRequestV1> {
    let c = &p.file.plan().chunks()[0].slots()[0];
    let bytes = c.manifest().size();
    let beneficiary = c.placement().placements[0].repair_owner;
    let budget = id(200, 3);
    let claim = id(200, 2);
    let op = id(200, 1);
    let cap = NativeBudgetResourcesV1::Repair {
        cpu_ns: 5_000_000_000,
        download_bytes: bytes,
        upload_bytes: bytes,
        attempts: 1,
    };
    let job = NativeCellShardRepairRequestV1 {
        policy: NativeBudgetPolicyV1 {
            budget,
            source: funding_id(task)?,
            monetary_cap: 400,
            deadline: 100,
            resource_cap: cap.clone(),
            max_inflight: 1,
        },
        claim: NativeBudgetClaimV1 {
            claim,
            budget,
            subject: native_cell_shard_repair_subject_v1(&p.providers[0], c, op, claim),
            beneficiary,
            monetary_reservation: 400,
            resource_reservation: cap,
        },
        binding: c.binding().clone(),
        operation: c.operation(),
        repair_operation: op,
    };
    Ok(job)
}
fn outcome(item: trnm_pon_node::NativeCellShardEffectReadbackV1) -> Value {
    let n = item.native;
    let x = n.target;
    let cpu = n
        .repair_cpu_observation
        .map(|m| json!([m.original_attempt, m.observed_ns, m.ceiling_ns]));
    json!([
        format!("{:?}", n.replay),
        hex::encode(n.effect),
        hex::encode(n.target_receipt),
        x.acknowledged,
        x.retired,
        x.initial_copy_bytes_committed,
        x.repair_bytes_committed,
        hex::encode(item.stored.shard().id()),
        cpu
    ])
}
fn main() -> R<()> {
    let a = std::env::args().nth(1).unwrap();
    let mut n = chain("six")?;
    let mut j = open_budget(&n)?;
    let mut s = Session::new()?;
    let mut out = json!({"start":state(&mut n,&j,&s)?});
    let dl = s.dl;
    if a == "prepare" {
        assert!(Path::new("seeds").is_dir());
        let mut blocks = vec![];
        for h in 1..=20 {
            blocks.push(s.advance(&mut n, h)?);
        }
        out["blocks"] = json!(blocks);
        out["tasks"] = json!(s.tasks);
        let source = store("scratch/seed.sqlite")?;
        s.f.seed(&source)?;
        let mut catalog = catalog(7, true)?;
        out["roots"] = s.roots(&mut n, &mut j, &mut catalog, &source, 7, true)?;
        let stage = store("scratch/build.sqlite")?;
        let file = s.create_plan(&mut catalog, &stage, 7)?;
        out["plan"] = json!(hex::encode(file.commitment()));
        out["inventory"] = inventory(&catalog, 7, 20, dl)?;
        out["stage"] = charge(&stage)?;
        drop(providers(7, true)?);
    } else {
        assert!(!Path::new("seeds").exists());
        let mut p = Platform::open(7, dl)?;
        let first = s.requests(7, &p.file)?.remove(0);
        let cache = store("scratch/cache.sqlite")?;
        let before = height(&mut n, &s.tasks[0])?;
        assert_eq!(charge(&cache)?, json!([0, 0, 0]));
        if !matches!(a.as_str(), "reserve" | "intent") {
            out["before"] = inspect(&mut p, dl)?;
        }
        if matches!(
            a.as_str(),
            "reserve" | "intent" | "initial" | "staged" | "repair" | "finish"
        ) {
            assert!(before < 100);
            p.file
                .plan()
                .stage_from_catalog(&mut p.catalog, &cache, before, dl)?;
        }
        out["available"] = charge(&cache)?;
        match a.as_str() {
            "reserve" | "intent" => {
                let e = n
                    .retain_native_cell_shard(&mut j, &mut p.providers[0], &cache, first, dl)
                    .expect_err("pause point");
                let tag = if a == "reserve" {
                    "PAUSE_BEFORE_INTENT"
                } else {
                    "PAUSE_AFTER_INTENT"
                };
                assert!(e.to_string().contains(tag), "{e}");
                out["pause"] = json!(tag);
            }
            "initial" | "empty" | "staged" | "after-wait" | "resolve" | "again" => {
                match n.retain_native_cell_shard(&mut j, &mut p.providers[0], &cache, first, dl) {
                    Ok(r) => out["storage"] = outcome(r),
                    Err(e) => out["storage_error"] = json!(format!("{e}")),
                }
            }
            "wait" => {
                assert_eq!(before, 20);
                mine(&mut n, vec![], 21)?;
            }
            "fund-repair" => {
                assert_eq!(before, 21);
                let who = first.contract.placement().placements[0].repair_owner;
                assert_eq!(who, public(1));
                let nonce = n.next_nonce(public(0))?;
                let (task, tx) = prepare(&n, who, 400, 125, nonce);
                out["task"] = json!([hex::encode(task), nonce, hex::encode(who), tx.len()]);
                mine(&mut n, vec![tx], 22)?;
                fs::write("repair.json", serde_json::to_vec(&hex::encode(task))?)?;
            }
            "repair" | "repair-read" => {
                let r = repair_request(&p, &repair_id()?)?;
                match n.repair_native_cell_shard(&mut j, &mut p.providers[0], &cache, r, dl) {
                    Ok(x) => out["repair"] = outcome(x),
                    Err(e) => out["repair_error"] = json!(format!("{e}")),
                }
            }
            "finish" => {
                out["plan_read"] = s.apply(&mut n, &mut j, &mut p, &cache, 1)?;
                out["consumer"] = s.serve(&mut n, &mut p, before, false)?;
            }
            "reopen" => {
                out["plan_read"] = s.apply(&mut n, &mut j, &mut p, &cache, 78)?;
                out["consumer"] = s.serve(&mut n, &mut p, before, false)?;
            }
            "expire" | "post-expiry" => {
                let end = if a == "expire" { 100 } else { 132 };
                let mut tips = vec![];
                for h in before + 1..=end {
                    mine(&mut n, vec![], h)?;
                    let o = n.observe_funding(funding_id(&s.tasks[0])?)?;
                    let remaining = o.row.as_ref().and_then(|r| r["remaining"].as_u64());
                    tips.push(json!([
                        h,
                        hex::encode(o.anchor.block),
                        remaining,
                        money(&n)?
                    ]));
                }
                out["ticks"] = json!(tips);
                out["before_close"] = state(&mut n, &j, &s)?;
                out["close"] = json!(format!("{:?}", j.close_expired(&mut n, id(0, 3))?));
                let c = &first.contract;
                match n.retire_native_cell_shard(
                    &j,
                    &mut p.providers[0],
                    c.binding(),
                    c.operation(),
                    dl,
                ) {
                    Ok(x) => out["retired"] = json!(x.retired),
                    Err(e) => out["retirement_error"] = json!(format!("{e}")),
                }
            }
            _ => return Err("unknown stage".into()),
        }
        out["cache_after"] = charge(&cache)?;
        out["target"] = inspect(&mut p, dl)?;
    }
    s.save()?;
    out["end"] = state(&mut n, &j, &s)?;
    println!("{out}");
    Ok(())
}
