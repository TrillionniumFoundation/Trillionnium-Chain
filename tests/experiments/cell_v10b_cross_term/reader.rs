// Independent development-view selection and native typed consumption.
use std::sync::atomic::AtomicBool;

fn allowed(o: &Value, p: &CellRetainedShardPlanV1, h: u64) -> R<Result<(), String>> {
    let v = [
        CellVersionContentV2::decode(&fs::read("parent")?)?,
        CellVersionContentV2::decode(&fs::read("packed")?)?,
    ];
    let models = v
        .each_ref()
        .map(|x| context(x.version().model().closure(), true));
    let env = v
        .each_ref()
        .map(|x| context(x.version().environment(), false));
    let names = ["parent", "child"];
    let mut order = [0usize, 1];
    order.sort_by_key(|i| v[*i].version().commitment());
    let views = order.map(|i| CellVersionLoaderContextV1 {
        commitment: dig(&o[names[i]]["version"]).unwrap(),
        model: &models[i],
        environment: &env[i],
    });
    let entries = order.map(|i| CellRetainedVersionEntryV1 {
        version: v[i].version().clone(),
        retain_from_height: p.retain_from_height(),
        retain_until_height: p.retain_until_height(),
    });
    let roster = CellRetainedVersionSetV1::new(4, entries.into())?;
    let pin = dig(&o["retained"])?;
    assert_eq!(p.retained_commitment(), pin);
    assert_eq!(roster.commitment(), pin);
    let current = CellRetainedSetOwnerV1 {
        commitment: pin,
        epoch: 4,
        current_height: h,
        required_until_height: h + 1,
        versions: &views,
    };
    Ok(roster.verify_for_owner(&current).map_err(|e| e.to_string()))
}

fn use_tensor(dl: Instant, index: usize, owner: &Value) -> R<Value> {
    let file = if index == 0 { "parent" } else { "packed" };
    let k = if index == 0 { "parent" } else { "child" };
    let data = CellVersionContentV2::decode(&fs::read(file)?)?;
    assert_eq!(data.commitment(), dig(&owner[k]["tcv2"])?);
    let v = data.version();
    assert_eq!(v.commitment(), dig(&owner[k]["version"])?);
    let dst = CellStoreV1::open_read_only(Path::new("receiver.sqlite"))?;
    let model = context(v.model().closure(), true);
    let env = context(v.environment(), false);
    let mut pool = CellResidencyV1::new(CellResidencyConfigV1 {
        max_resident_bytes: 65656,
        max_resident_closures: 2,
        max_chunk_references: 7,
    })?;
    let flag = AtomicBool::new(false);
    pool.prepare_cached(&dst, v.model().closure(), &model, dl, &flag)?;
    pool.prepare_cached(&dst, v.environment(), &env, dl, &flag)?;
    let runtime = pool.with_local(&env, dl, |ctx| {
        ctx.files()[0]
            .chunks()
            .flatten()
            .copied()
            .collect::<Vec<u8>>()
    })?;
    assert_eq!(&runtime, b"explicit-loopback-observer-runtime");
    let contract = CellTensorContractV1::new(
        v.model().id(),
        vec![CellTensorFileV1 {
            file_index: 0,
            tensors: vec![CellTensorSpecV1 {
                name: "weight".to_string(),
                dtype: CellTensorDTypeV1::F32,
                shape: vec![15358],
            }],
        }],
    )?;
    let manifest = CellTensorModelManifestV1::new(v.model().clone(), contract)?;
    let mut pinned = [0; 32];
    hex::decode_to_slice(owner["typed"][index].as_str().unwrap(), &mut pinned)?;
    let live = pool.admit_local_tensor_model(&manifest, pinned, &model, dl, &flag)?;
    let t = live.tensor(0, "weight").ok_or("weight")?;
    assert_eq!(t.dtype(), CellTensorDTypeV1::F32);
    assert_eq!(t.shape(), &[15358]);
    let mut input = vec![];
    let mut output = vec![];
    for i in 0..15358 {
        let value = t.read_f32(i)?;
        assert!(value.is_finite());
        input.extend(value.to_le_bytes());
        output.extend((value * 2.0 + 1.0).to_le_bytes());
    }
    assert!(Instant::now() < dl);
    fs::write(format!("{file}.input"), input)?;
    fs::write(format!("{file}.output"), output)?;
    let used = pool.usage();
    Ok(json!([
        file,
        hex::encode(v.commitment()),
        hex::encode(live.manifest_id()),
        hex::encode(live.contract_id()),
        hex::encode(live.model_root()),
        runtime.len(),
        used.unique_payload_bytes,
        used.unique_chunks,
        used.resident_closures,
        used.chunk_references
    ]))
}

fn main() -> R<()> {
    let dl = Instant::now() + Duration::from_secs(110);
    let args: Vec<_> = std::env::args().collect();
    let stage = args[1].as_str();
    let g = args[2].parse::<u64>()?;
    let h = args[3].parse::<u64>()?;
    assert!([7, 8].contains(&g));
    let owner: Value = serde_json::from_slice(&fs::read(format!("owner{g}.json"))?)?;
    let mut expected = [0; 32];
    hex::decode_to_slice(owner["plan"].as_str().unwrap(), &mut expected)?;
    let file = CellRetainedShardPlanFileV1::open(
        &std::env::current_dir()?.join(format!("plan-{g}.crp1")),
        expected,
        dl,
    )?;
    let p = file.plan();
    let c = &p.chunks()[0].slots()[0];
    let mut row = json!({"stage":stage,"generation":g,"height":h,"plan":hex::encode(file.commitment()),
        "retained":hex::encode(p.retained_commitment()),"slot":hex::encode(c.operation()),
        "window":[p.retain_from_height(),p.retain_until_height()]});
    match allowed(&owner, p, h)? {
        Err(e) => {
            row["decision"] = json!(e);
        }
        Ok(()) => {
            row["decision"] = json!("current");
            match stage {
                "partial" | "one" => {
                    let sel: &[usize] = if stage == "partial" {
                        &[0, 1, 4, 5]
                    } else {
                        &[0]
                    };
                    row["ingest"] = ingest(p, sel, dl, false)?;
                }
                "inspect" => {
                    row["inventory"] = inspect(p)?;
                }
                "load" | "reopen" => {
                    let doc = restore(&owner, p, &[0, 1, 4, 5], dl, stage == "reopen", h)?;
                    assert_eq!(doc["lineage"][1], h);
                    row["consumer"] = doc;
                    row["typed"] = json!([use_tensor(dl, 0, &owner)?, use_tensor(dl, 1, &owner)?]);
                }
                _ => return Err("unknown phase".into()),
            }
        }
    }
    println!("{row}");
    Ok(())
}
