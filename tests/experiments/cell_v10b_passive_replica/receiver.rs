//! Passive copy of immutable public slots, with no financial or mutable owner state.
use serde_json::{json, Value};
use std::{
    fs,
    path::Path,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::*;
type R<T> = Result<T, Box<dyn std::error::Error>>;
type Provider = CellRs46ShardProviderV1;

fn dig(v: &Value) -> R<[u8; 64]> {
    let mut out = [0; 64];
    hex::decode_to_slice(v.as_str().ok_or("pin")?, &mut out)?;
    Ok(out)
}
fn context(c: &CellReleaseClosureV1, model: bool) -> CellLoaderContextV1 {
    use CellFileRoleV1::*;
    CellLoaderContextV1 {
        closure_id: c.id(),
        context: c.release().context().clone(),
        selected_generation: c.selected_generation(),
        loader_profile: c.loader_profile(),
        required_roles: if model {
            vec![Base, Tokenizer, Configuration]
        } else {
            vec![Configuration]
        },
        max_payload_bytes: 65656,
        max_chunks: 7,
    }
}
fn store(p: &str) -> R<CellStoreV1> {
    Ok(CellStoreV1::open(
        Path::new(p),
        CellCacheConfigV4 {
            max_database_bytes: 64 << 20,
            max_logical_bytes: 48 << 20,
            max_chunk_rows: 128,
            max_manifest_rows: 128,
        },
    )?)
}

fn usage(s: &CellStoreV1) -> R<Value> {
    let u = s.cache_usage()?;
    Ok(json!([u.logical_bytes, u.chunk_rows, u.manifest_rows]))
}
fn ingest(plan: &CellRetainedShardPlanV1, selected: &[usize], dl: Instant) -> R<Value> {
    let dst = store("cache.sqlite")?;
    let before = usage(&dst)?;
    let mut rows = vec![];
    for &s in selected {
        let input = fs::read(format!("s{s}"))?;
        let mut offset = 0;
        for chunk in plan.chunks() {
            let c = &chunk.slots()[s];
            let n = c.manifest().size() as usize;
            let data = &input[offset..offset + n];
            Provider::cache_shard(c, c.operation(), data, &dst, dl)?;
            dst.verify_complete(c.manifest())?;
            offset += n;
        }
        assert_eq!(offset, input.len());
        rows.push(json!([s, offset]));
    }
    drop(dst);
    let dst = CellStoreV1::open_read_only(Path::new("cache.sqlite"))?;
    Ok(json!({"before":before,"after":usage(&dst)?,"incoming":rows}))
}
fn restore(
    owner: &Value,
    plan: &CellRetainedShardPlanV1,
    selected: &[usize],
    dl: Instant,
) -> R<Value> {
    let source = CellStoreV1::open_read_only(Path::new("cache.sqlite"))?;
    let mut all = vec![];
    for s in 0..6 {
        let mut available = 0;
        for chunk in plan.chunks() {
            let m = chunk.slots()[s].manifest();
            if let Some(actual) = source.manifest(m.id())? {
                assert_eq!(m, &actual);
                source.verify_complete(m)?;
                available += 1;
            }
        }
        all.push(available);
    }
    let mut report =
        json!({"available":all,"held":usage(&source)?,"chosen":selected,"lineage":null});
    if selected.len() < 4 {
        return Ok(report);
    }
    let mut versions = [
        CellVersionContentV2::decode(&fs::read("parent")?)?,
        CellVersionContentV2::decode(&fs::read("packed")?)?,
    ];
    let models = versions
        .each_ref()
        .map(|v| context(v.version().model().closure(), true));
    let envs = versions
        .each_ref()
        .map(|v| context(v.version().environment(), false));
    let keys = ["parent", "child"];
    let contexts: [CellVersionLoaderContextV1<'_>; 2] =
        std::array::from_fn(|i| CellVersionLoaderContextV1 {
            commitment: dig(&owner[keys[i]]["version"]).unwrap(),
            model: &models[i],
            environment: &envs[i],
        });
    let mut order = [0usize, 1];
    order.sort_by_key(|&i| contexts[i].commitment);
    let path = Path::new("receiver.sqlite");
    assert!(!path.exists());
    let dst = store("receiver.sqlite")?;
    let mut budget = CellRs46RepairBudgetV1::new_with_cache(
        dl,
        13,
        33874 * selected.len() as u64,
        334522,
        262556,
    );
    let mut recovered = 0;
    let mut raw = 0;
    for c in plan.manifests() {
        dst.put_manifest(c.id(), &c.encode())?;
    }
    for chunk in plan.chunks() {
        let mut pieces = vec![];
        for &s in selected {
            let m = chunk.slots()[s].manifest();
            let data = source.chunk(m.chunks()[0].sha256)?.ok_or("required slot")?;
            assert_eq!(data.len() as u64, m.size());
            pieces.push(data);
        }
        let inputs: Vec<_> = pieces
            .iter()
            .zip(selected)
            .map(|(x, &s)| CellRs46ShardInputV1 {
                index: s as u8,
                wire: x,
            })
            .collect();
        let i = usize::from(
            !versions[0]
                .version()
                .manifests()
                .iter()
                .any(|m| m.id() == chunk.manifest()),
        );
        let pin = versions[i].pin_for_owner(&contexts[i], dig(&owner[keys[i]]["tcv2"])?)?;
        let code = chunk.slots()[0].codeword();
        let target = CellRs46CacheTargetV1 {
            store: &dst,
            content: &pin,
        };
        let receipt =
            code.repair_chunk_to_cache(chunk.binding(), code.id(), &inputs, target, &mut budget)?;
        assert!(receipt.rejected_slots().is_empty() && receipt.cache_readback_observed());
        assert_eq!(
            receipt
                .verified_slots()
                .iter()
                .map(|&s| s as usize)
                .collect::<Vec<_>>(),
            selected
        );
        recovered += receipt.repaired_shards().len();
        raw += receipt.source().len();
    }
    drop(dst);
    let dst = CellStoreV1::open_read_only(path)?;
    let views = order.map(|i| CellVersionLoaderContextV1 {
        commitment: contexts[i].commitment,
        model: &models[i],
        environment: &envs[i],
    });
    let entries = order.map(|i| CellRetainedVersionEntryV1 {
        version: versions[i].version().clone(),
        retain_from_height: 20,
        retain_until_height: 100,
    });
    let roster = CellRetainedVersionSetV1::new(4, entries.into())?;
    let current = CellRetainedSetOwnerV1 {
        commitment: dig(&owner["retained"])?,
        epoch: 4,
        current_height: 20,
        required_until_height: 100,
        versions: &views,
    };
    assert_eq!(roster.commitment(), plan.retained_commitment());
    versions.sort_by_key(CellVersionContentV2::commitment);
    let graph = CellVersionContentClosureV3::new(
        vec![owner["root"].as_u64().unwrap() as u16],
        versions.into(),
    )?;
    let roots = [dig(&owner["child"]["tcv2"])?];
    let lineage = CellContentLineagePinV3 {
        commitment: dig(&owner["lineage"])?,
        roots: &roots,
    };
    let mut session = CellContentReadSessionV2::new(
        CellReleaseLimitsV1 {
            deadline: dl,
            max_payload_bytes: 131312,
            max_chunks: 14,
        },
        2,
    )?;
    let verified =
        roster.verify_content_lineage_cached(&graph, &dst, &current, &lineage, &mut session)?;
    let u = verified.usage();
    report["lineage"] = json!([
        verified.epoch(),
        verified.current_height(),
        hex::encode(verified.retained_commitment()),
        hex::encode(verified.content().commitment()),
        u.attempted_scans,
        u.reserved_chunks,
        u.reserved_payload_bytes
    ]);
    let u = budget.usage();
    report["codec"] = json!([
        raw,
        recovered,
        u.attempts_committed,
        u.input_bytes_committed,
        u.reconstruction_bytes_committed,
        u.cache_bytes_committed
    ]);
    report["receiver"] = usage(&dst)?;
    Ok(report)
}
fn main() -> R<()> {
    let dl = Instant::now() + Duration::from_secs(110);
    let owner: Value = serde_json::from_slice(&fs::read("owner.json")?)?;
    let mut expected = [0; 32];
    hex::decode_to_slice(owner["plan"].as_str().ok_or("plan")?, &mut expected)?;
    let file = CellRetainedShardPlanFileV1::open(
        &std::env::current_dir()?.join("plan-7.crp1"),
        expected,
        dl,
    )?;
    let plan = file.plan();
    assert_eq!(
        (
            plan.roots().len(),
            plan.manifests().len(),
            plan.chunks().len()
        ),
        (2, 7, 13)
    );
    let args: Vec<_> = std::env::args().collect();
    let selected: Vec<usize> = args[2].bytes().map(|x| (x - b'0') as usize).collect();
    assert!(selected.windows(2).all(|x| x[0] < x[1]) && selected.iter().all(|&s| s < 6));
    let row = match args[1].as_str() {
        "ingest" => ingest(plan, &selected, dl)?,
        "restore" => restore(&owner, plan, &selected, dl)?,
        _ => return Err("stage".into()),
    };
    println!(
        "{}",
        json!({"plan":hex::encode(file.commitment()),"record":row})
    );
    Ok(())
}
