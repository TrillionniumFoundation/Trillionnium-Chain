//! Synthetic offline owner, rigidly bounded to two immutable versions.
//! The generated prelude takes its store, contexts and final retained scan
//! directly from the published passive replica observer.
include!("prelude.rs");

fn parent(
    owner: &Value,
    version: &CellVersionContentV2,
    ctx: &CellVersionLoaderContextV1<'_>,
    store: &CellStoreV1,
    dl: Instant,
) -> R<Value> {
    let mut read = CellContentReadSessionV2::new(
        CellReleaseLimitsV1 {
            deadline: dl,
            max_payload_bytes: 65656,
            max_chunks: 7,
        },
        1,
    )?;
    let observed = version.verify_cached(store, ctx, dig(&owner["parent"]["tcv2"])?, &mut read)?;
    let u = observed.usage();
    Ok(json!([
        hex::encode(observed.content().commitment()),
        u.attempted_scans,
        u.reserved_chunks,
        u.reserved_payload_bytes
    ]))
}

fn ingest(plan: &CellRetainedShardPlanV1, dl: Instant) -> R<Value> {
    use std::io::Read;
    let mut bytes = Vec::new();
    std::io::stdin().take(137317).read_to_end(&mut bytes)?;
    assert!(!bytes.is_empty() && bytes.len() <= 137316);
    let mut data = bytes.as_slice();
    let dst = store("slot.sqlite")?;
    let start = usage(&dst)?;
    let mut accepted = vec![];
    while !data.is_empty() {
        let (request, rest) = data.split_at(35);
        assert_eq!(&request[..32], &plan.commitment());
        let j = u16::from_be_bytes([request[32], request[33]]) as usize;
        let s = request[34] as usize;
        let c = &plan.chunks()[j].slots()[s];
        let m = c.manifest();
        let (piece, rest) = rest.split_at(m.size() as usize);
        assert!(dst.manifest(m.id())?.is_none());
        Provider::cache_shard(c, c.operation(), piece, &dst, dl)?;
        dst.verify_complete(m)?;
        accepted.push(json!([j, s, piece.len()]));
        data = rest;
    }
    drop(dst);
    let dst = CellStoreV1::open_read_only(Path::new("slot.sqlite"))?;
    Ok(json!([start, accepted, usage(&dst)?]))
}

fn held(plan: &CellRetainedShardPlanV1, source: &CellStoreV1, j: usize) -> R<Vec<usize>> {
    let mut selected = vec![];
    for (s, c) in plan.chunks()[j].slots().iter().enumerate() {
        let m = c.manifest();
        if let Some(actual) = source.manifest(m.id())? {
            assert_eq!(m, &actual);
            source.verify_complete(m)?;
            selected.push(s);
        }
    }
    Ok(selected)
}

fn run(owner: &Value, plan: &CellRetainedShardPlanV1, dl: Instant, action: &str) -> R<Value> {
    if action == "both" {
        return complete(owner, plan, dl);
    }
    let versions = [
        CellVersionContentV2::decode(&fs::read("parent")?)?,
        CellVersionContentV2::decode(&fs::read("packed")?)?,
    ];
    let models = versions
        .each_ref()
        .map(|v| context(v.version().model().closure(), true));
    let envs = versions
        .each_ref()
        .map(|v| context(v.version().environment(), false));
    let ids = ["parent", "child"];
    let contexts: [CellVersionLoaderContextV1<'_>; 2] =
        std::array::from_fn(|i| CellVersionLoaderContextV1 {
            commitment: dig(&owner[ids[i]]["version"]).unwrap(),
            model: &models[i],
            environment: &envs[i],
        });
    let pins = [
        versions[0].pin_for_owner(&contexts[0], dig(&owner["parent"]["tcv2"])?)?,
        versions[1].pin_for_owner(&contexts[1], dig(&owner["child"]["tcv2"])?)?,
    ];
    if action == "put" {
        return ingest(plan, dl);
    }
    if action == "read" {
        let models = CellStoreV1::open_read_only(Path::new("model.sqlite"))?;
        return Ok(json!([
            usage(&models)?,
            parent(owner, &versions[0], &contexts[0], &models, dl)?
        ]));
    }
    let member = |i: usize, j: usize| {
        versions[i]
            .version()
            .manifests()
            .iter()
            .find(|m| m.id() == plan.chunks()[j].manifest())
    };
    if matches!(action, "select" | "step" | "check") {
        let models = CellStoreV1::open_read_only(Path::new("model.sqlite"))?;
        let fallback = parent(owner, &versions[0], &contexts[0], &models, dl)?;
        let mut reuse = vec![];
        let mut absent = vec![];
        for (j, binding) in plan.chunks().iter().enumerate() {
            if let Some(m) = member(1, j) {
                pins[1].verify_manifest(m)?;
                let k = binding.chunk_index() as usize;
                let d = &m.chunks()[k];
                if let Some(bytes) = models.chunk(d.sha256)? {
                    pins[1].verify_chunk(m.id(), k, &bytes)?;
                    reuse.push(json!([j, bytes.len()]));
                } else {
                    absent.push(j);
                }
            }
        }
        assert_eq!(absent.len(), 1);
        let j = absent[0];
        let incoming = if action == "step" {
            ingest(plan, dl)?
        } else {
            Value::Null
        };
        let (available, occupied) = if action == "select" {
            assert!(!Path::new("slot.sqlite").exists());
            (vec![], json!([0, 0, 0]))
        } else {
            let src = CellStoreV1::open_read_only(Path::new("slot.sqlite"))?;
            (held(plan, &src, j)?, usage(&src)?)
        };
        return Ok(json!([
            usage(&models)?,
            fallback,
            reuse,
            j,
            incoming,
            available,
            occupied,
            available.len() >= 4
        ]));
    }
    let (attempts, wire, reconstruct, cache) = match action {
        "seed" => (7, 67928, 167548, 131312),
        "bindings" => (6, 67568, 166974, 131244),
        "one" => (1, 16708, 41446, 32768),
        "full" => (13, 135496, 334522, 262556),
        _ => return Err("unknown development stage".into()),
    };
    let source = CellStoreV1::open_read_only(Path::new("slot.sqlite"))?;
    let dst = store("model.sqlite")?;
    let before = usage(&dst)?;
    let mut budget = CellRs46RepairBudgetV1::new_with_cache(dl, attempts, wire, reconstruct, cache);
    let mut decoded = vec![];
    for (j, chunk) in plan.chunks().iter().enumerate() {
        let p = member(0, j);
        let c = member(1, j);
        let i = match action {
            "seed" if p.is_none() => continue,
            "bindings" if p.is_some() => continue,
            "one" if c.is_none() => continue,
            "one" | "bindings" => 1,
            _ => usize::from(p.is_none()),
        };
        let m = member(i, j).unwrap();
        pins[i].verify_manifest(m)?;
        dst.put_manifest(m.id(), &m.encode())?;
        if action == "one" {
            let k = chunk.chunk_index() as usize;
            if let Some(raw) = dst.chunk(m.chunks()[k].sha256)? {
                pins[i].verify_chunk(m.id(), k, &raw)?;
                continue;
            }
        }
        let slots = held(plan, &source, j)?;
        assert_eq!(slots.len(), 4);
        let mut bytes = vec![];
        for &s in &slots {
            let m = chunk.slots()[s].manifest();
            bytes.push(
                source
                    .chunk(m.chunks()[0].sha256)?
                    .ok_or("declared input")?,
            );
        }
        let inputs = bytes
            .iter()
            .zip(&slots)
            .map(|(d, &s)| CellRs46ShardInputV1 {
                index: s as u8,
                wire: d,
            })
            .collect::<Vec<_>>();
        let code = chunk.slots()[0].codeword();
        let target = CellRs46CacheTargetV1 {
            store: &dst,
            content: &pins[i],
        };
        let receipt =
            code.repair_chunk_to_cache(chunk.binding(), code.id(), &inputs, target, &mut budget)?;
        assert!(receipt.rejected_slots().is_empty() && receipt.cache_readback_observed());
        assert_eq!(
            receipt
                .verified_slots()
                .iter()
                .map(|&x| x as usize)
                .collect::<Vec<_>>(),
            slots
        );
        decoded.push(json!([
            j,
            slots,
            receipt.source().len(),
            receipt.repaired_shards().len()
        ]));
    }
    drop(dst);
    let dst = CellStoreV1::open_read_only(Path::new("model.sqlite"))?;
    let u = budget.usage();
    Ok(json!([
        before,
        usage(&source)?,
        decoded,
        [
            u.attempts_committed,
            u.input_bytes_committed,
            u.reconstruction_bytes_committed,
            u.cache_bytes_committed
        ],
        usage(&dst)?
    ]))
}

fn main() -> R<()> {
    let dl = Instant::now() + Duration::from_secs(110);
    let owner: Value = serde_json::from_slice(&fs::read("owner.json")?)?;
    let mut digest = [0; 32];
    hex::decode_to_slice(owner["plan"].as_str().ok_or("plan")?, &mut digest)?;
    let file = CellRetainedShardPlanFileV1::open(
        &std::env::current_dir()?.join("plan-7.crp1"),
        digest,
        dl,
    )?;
    let plan = file.plan();
    assert_eq!(plan.retained_commitment(), dig(&owner["retained"])?);
    assert_eq!(
        (
            plan.roots().len(),
            plan.manifests().len(),
            plan.chunks().len()
        ),
        (2, 7, 13)
    );
    let action = std::env::args().nth(1).ok_or("action")?;
    let item = run(&owner, plan, dl, &action)?;
    assert!(Instant::now() < dl);
    println!("{}", json!([hex::encode(file.commitment()), action, item]));
    Ok(())
}
