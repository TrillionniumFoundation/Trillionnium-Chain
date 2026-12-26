//! Development-only physical shard placement, CAS materialization and typed readback.
#![allow(dead_code, unused_imports)]
include!("baseline.rs");
type Provider = CellRs46ShardProviderV1;
type Binding = CellRs46ChunkBindingV1;
type Codeword = CellRs46CodewordV1;

fn slot(i: usize) -> CellRs46ShardPlacementV1 {
    let j = i as u8;
    CellRs46ShardPlacementV1 {
        provider_id: [10 + j; 32],
        responsible_owner: [20 + j; 32],
        administrator: [30 + j; 32],
        failure_domain: [40 + j; 32],
        domain_evidence: [50 + j; 32],
        repair_owner: [60 + j; 32],
    }
}
fn provider_config(i: usize) -> CellRs46ShardProviderConfigV1 {
    CellRs46ShardProviderConfigV1 {
        placement: slot(i),
        owner_generation: 7,
        capacity_bytes: 4096 * std::env::args().nth(3).unwrap().parse::<u64>().unwrap(),
        maximum_obligations: 8,
    }
}
fn directory(i: usize) -> std::path::PathBuf {
    Path::new("stores").join(format!("s{i}"))
}
fn bind(f: &fixture::Fixture, job: usize) -> R<(usize, u32, Binding)> {
    let (i, j) = if job < 4 {
        (f.member_index, job as u32)
    } else if job == 7 {
        (f.member_index, 0)
    } else {
        (layout(f)?[job - 2].0, 0)
    };
    let m = f.plan.bindings()[i].manifest();
    Ok((
        i,
        j,
        Binding::from_pinned_manifest(m, m.id(), m.context(), j)?,
    ))
}

// Synthetic identifiers for eight parent/child chunk obligations and 48 distinct slot terms.
fn publish(
    job: usize,
    b: &Binding,
    cw: &Codeword,
    ctx: &CellContextV1,
    shard: &CellRs46ShardV1,
    code: &Value,
    entry: &mut Value,
    staging: &CellStoreV1,
    dl: Instant,
) -> R<Value> {
    let i = usize::from(shard.index());
    let wire = shard.encode();
    assert_eq!(hex::encode(cw.id()), code[0]);
    assert_eq!(hex::encode(shard.id()), code[1][i]);
    assert_eq!(wire.len() as u64, code[2].as_u64().unwrap());
    assert_eq!(entry["ops"].as_array().unwrap().len(), i);
    let cfg = provider_config(i);
    let policy = CellRs46PlacementPolicyV1 {
        codeword: cw.id(),
        placements: std::array::from_fn(slot),
    };
    let owner = CellRs46ShardOwnerV1 {
        original_operation: [80 + job as u8; 32],
        provider_store: cfg.store_id()?,
        owner_generation: cfg.owner_generation,
        funding_operation: [100 + (6 * job + i) as u8; 32],
        codeword: cw.id(),
        placement: policy.id()?,
        slot: i as u8,
        context: ctx.clone(),
        retain_from_height: 20,
        retain_until_height: 100,
        maximum_repair_bytes: 2 * wire.len() as u64,
    };
    let contract = CellRs46ShardContractV1::from_verified_shard(owner, b, cw, &policy, &wire)?;
    let op = contract.operation();
    Provider::cache_shard(&contract, op, &wire, staging, dl)?;
    let mut provider = Provider::open(&directory(i), cfg.clone())?;
    let (ack, copy) = provider.publish(&contract, op, staging, dl)?;
    assert_eq!(copy.shard().encode(), wire);
    assert!(ack.acknowledged && !ack.retired);
    assert_eq!(ack.store_id, contract.owner().provider_store);
    assert_eq!(ack.operation, op);
    assert_eq!(ack.funding_operation, contract.owner().funding_operation);
    drop(provider);
    let mut next = Provider::open(&directory(i), cfg)?;
    let actual = next.read(b, op, dl, &mut || Ok(()))?;
    assert_eq!(actual.shard().encode(), wire);
    assert_eq!(actual.provider_store(), contract.owner().provider_store);
    entry["ops"]
        .as_array_mut()
        .unwrap()
        .push(json!(hex::encode(op)));
    Ok(json!([
        job,
        i,
        wire.len(),
        contract.encode().len(),
        hex::encode(actual.operation()),
        hex::encode(actual.provider_store()),
        hex::encode(actual.shard().id()),
        ack.payload_bytes,
        ack.reserved_bytes,
        ack.physical_arena_bytes,
        ack.initial_copy_bytes_committed,
        ack.repair_bytes_committed
    ]))
}

fn seed(args: &Value, rows: &mut Vec<Value>, older: bool) -> R<Value> {
    let (tag, kind, jobs) = if older {
        ("parent", "parent", 7..8)
    } else {
        ("child", "packed", 0..7)
    };
    let parent = if older {
        None
    } else {
        Some(decode(&args["parent"]["model"])?)
    };
    let f = fixture::create(SIZE, kind, parent)?;
    let src = CellStoreV1::open_read_only(&f.source_path)?;
    let dl = Instant::now() + Duration::from_secs(60);
    let mut stages = Vec::new();
    let mut published = Vec::new();
    for job in jobs {
        let work = tempfile::tempdir()?;
        let staging = CellStoreV1::open(&work.path().join("stage.sqlite"), config())?;
        assert_eq!(job, rows.len());
        let (i, j, b) = bind(&f, job)?;
        let mapping = &f.plan.bindings()[i];
        assert_eq!(
            hex::encode(mapping.manifest_id()),
            args[tag]["members"][i][0]
        );
        let m = mapping.manifest();
        let raw = src
            .chunk(m.chunks()[j as usize].sha256)?
            .ok_or("original source")?;
        mapping.verify_storage_chunk(j, &raw)?;
        let cw = Codeword::from_verified_chunk(&b, &raw)?;
        let mut row = json!({"crc":hex::encode(cw.encode()),"ops":[]});
        for piece in b.encode_chunk(&raw)?.iter().take(if older { 4 } else { 6 }) {
            published.push(publish(
                job,
                &b,
                &cw,
                m.context(),
                piece,
                &args["codes"][job],
                &mut row,
                &staging,
                dl,
            )?);
        }
        stages.push(cache(&staging)?);
        rows.push(row);
    }
    Ok(json!({"published":published,"stage":stages}))
}

fn accounting(budget: &CellRs46RepairBudgetV1) -> Value {
    let u = budget.usage();
    json!([
        u.attempts_committed,
        u.input_bytes_committed,
        u.reconstruction_bytes_committed,
        u.cache_bytes_committed
    ])
}
fn recover(args: &Value, rows: &mut [Value], mask: u8, fill: bool, path: &Path) -> R<Value> {
    let dl = Instant::now() + Duration::from_secs(60);
    let mut budget = CellRs46RepairBudgetV1::new_with_cache(dl, 8, 84636, 208994, 164080);
    let dst = CellStoreV1::open(path, config())?;
    assert_eq!(cache(&dst)?, json!([0, 0, 0]));
    let mut records = vec![];
    let mut add = Value::Null;
    for (tag, kind, jobs) in [("child", "packed", 0..7), ("parent", "parent", 7..8)] {
        if fill && tag == "child" {
            continue;
        }
        let (f, plan, _) = restore(&Path::new("meta").join(kind), &args[tag])?;
        let pinned = plan
            .content()
            .pin_for_owner(&context(&f), decode(&args[tag]["tcv2"])?)?;
        for m in f.plan.version().manifests() {
            dst.put_manifest(m.id(), &m.encode())?;
        }
        for job in jobs {
            let Some(entry) = rows.get_mut(job) else {
                records.push(json!([job, [], 0]));
                continue;
            };
            let (i, j, b) = bind(&f, job)?;
            let code = &args["codes"][job];
            let cw = Codeword::decode_pinned(
                &hex::decode(entry["crc"].as_str().unwrap())?,
                &b,
                decode(&code[0])?,
            )?;
            let ops = entry["ops"].as_array().unwrap();
            let selected: Vec<_> = (0..ops.len())
                .filter(|i| mask & (1 << i) != 0)
                .take(4)
                .collect();
            if selected.len() < 4 {
                records.push(json!([job, [], 0]));
                continue;
            }
            let mut wires = Vec::new();
            for &s in &selected {
                let mut provider = Provider::open(&directory(s), provider_config(s))?;
                let op = decode(&ops[s])?;
                let stored = provider.read(&b, op, dl, &mut || Ok(()))?;
                assert_eq!(stored.operation(), op);
                assert_eq!(stored.codeword(), cw.id());
                assert_eq!(hex::encode(stored.shard().id()), code[1][s]);
                wires.push(stored.shard().encode());
            }
            let inputs: Vec<_> = selected
                .iter()
                .zip(&wires)
                .map(|(&i, w)| CellRs46ShardInputV1 {
                    index: i as u8,
                    wire: w,
                })
                .collect();
            let target = CellRs46CacheTargetV1 {
                store: &dst,
                content: &pinned,
            };
            let r = cw.repair_chunk_to_cache(&b, cw.id(), &inputs, target, &mut budget)?;
            assert!(r.cache_readback_observed());
            assert!(r.rejected_slots().is_empty());
            assert_eq!(r.repaired_shards().len(), 2);
            let mapping = &f.plan.bindings()[i];
            mapping.verify_storage_chunk(j, r.source())?;
            records.push(json!([
                job,
                r.verified_slots(),
                wires.iter().map(Vec::len).sum::<usize>()
            ]));
            if fill {
                let index = ops.len();
                let piece = r
                    .repaired_shards()
                    .iter()
                    .find(|s| s.index() as usize == index)
                    .ok_or("new slot")?;
                let temp = tempfile::tempdir()?;
                let staging = CellStoreV1::open(&temp.path().join("fill.sqlite"), config())?;
                let published = publish(
                    job,
                    &b,
                    &cw,
                    mapping.manifest().context(),
                    piece,
                    code,
                    entry,
                    &staging,
                    dl,
                )?;
                add = json!({"published":[published],"stage":[cache(&staging)?]});
            }
        }
    }
    bound(dl)?;
    Ok(json!({"components":records,"budget":accounting(&budget),"cas":cache(&dst)?,"added":add}))
}

fn verify(path: &Path, args: &Value, tag: &str, kind: &str, op: u8) -> R<Value> {
    let dl = Instant::now() + Duration::from_secs(60);
    let (f, plan, snap) = restore(&Path::new("meta").join(kind), &args[tag])?;
    let dst = CellStoreV1::open_read_only(path)?;
    let expected = context(&f);
    let pin = plan.commitment();
    let mut session =
        CellBep52ReleaseContentSessionV3::new([op; 32], &plan, pin, &expected, allowance(&f, dl))?;
    let typed = match session.verify_complete(&dst, pin, &expected) {
        Ok(done) => {
            assert_eq!(done.operation_id(), [op; 32]);
            assert_eq!(done.plan_commitment(), pin);
            assert!(done.verified_content().content() == plan.content());
            comparison::compute(
                &f,
                &snap,
                &dst,
                [179; 32],
                dl,
                &session.cancellation_handle(),
                kind,
            )?
        }
        Err(e) => json!(e.to_string()),
    };
    let inventory = inventory(&dst, &f)?;
    bound(dl)?;
    Ok(json!({"typed":typed,"inventory":inventory,"ledger":ledger(&session)}))
}

fn main() -> R<()> {
    let argv: Vec<String> = std::env::args().collect();
    let args: Value = serde_json::from_slice(&fs::read("args.json")?)?;
    let mask: u8 = argv[2].parse()?;
    let path = Path::new("receiver/db.sqlite");
    let catalog = Path::new("catalog.json");
    let result = match argv[1].as_str() {
        "start" => {
            let mut rows = Vec::new();
            for j in 0..6 {
                Provider::create(&directory(j), provider_config(j))?;
            }
            let p = init(
                Path::new("meta/parent"),
                "parent",
                &args["parent"],
                &args["parent"],
            )?;
            let q = init(
                Path::new("meta/packed"),
                "packed",
                &args["child"],
                &args["parent"],
            )?;
            let a = seed(&args, &mut rows, false)?;
            fs::write(catalog, serde_json::to_vec(&rows)?)?;
            json!({"parent":p,"child":q,"added":a})
        }
        "retain" => {
            let mut rows = serde_json::from_slice(&fs::read(catalog)?)?;
            let a = seed(&args, &mut rows, true)?;
            fs::write(catalog, serde_json::to_vec(&rows)?)?;
            json!({"added":a})
        }
        "fill" | "load" => {
            let mut rows: Vec<Value> = serde_json::from_slice(&fs::read(catalog)?)?;
            let fill = argv[1] == "fill";
            let report = recover(&args, &mut rows, mask, fill, path)?;
            if fill {
                fs::write(catalog, serde_json::to_vec(&rows)?)?;
            }
            report
        }
        "open" => json!({"child":verify(path,&args,"child","packed",195)?,
                       "parent":verify(path,&args,"parent","parent",196)?,"both":lineage(path,"packed",&args)?}),
        _ => return Err("command".into()),
    };
    println!("{result}");
    Ok(())
}
