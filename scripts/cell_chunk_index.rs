//! Add single-chunk transport manifests for complete, explicitly pinned local TCM1 data.
//! Reuses the existing bytes. This only indexes content in an offline experimental cache.
//! It does not select, authorize, activate, execute, or change any source release.
#![forbid(unsafe_code)]

use std::{collections::BTreeMap, env, error::Error, path::Path};
use trnm_data_availability::cell::{
    digest_hex, parse_digest, CellCacheConfigV4, CellChunkV1, CellManifestV1, CellStoreV1,
};

type Result<T> = std::result::Result<T, Box<dyn Error>>;

fn single(parent: &CellManifestV1, prefix: &[u8], chunk: &CellChunkV1) -> Result<CellManifestV1> {
    // CellManifestV1::new is private. Retain the entire canonical TCM1 context.
    let mut body = prefix.to_vec();
    body.extend_from_slice(&u64::from(chunk.size).to_be_bytes());
    body.extend_from_slice(&chunk.sha256);
    body.extend_from_slice(&parent.chunk_bytes().to_be_bytes());
    body.extend_from_slice(&1u32.to_be_bytes());
    body.extend_from_slice(&chunk.size.to_be_bytes());
    body.extend_from_slice(&chunk.sha256);
    let child = CellManifestV1::decode(&body)?;
    if child.encode() != body
        || child.context() != parent.context()
        || child.size() != u64::from(chunk.size)
        || child.payload_sha256() != chunk.sha256
        || child.chunk_bytes() != parent.chunk_bytes()
        || child.chunks() != std::slice::from_ref(chunk)
    {
        return Err("single-chunk identity".into());
    }
    Ok(child)
}

fn main() -> Result<()> {
    let args: Vec<_> = env::args().collect();
    if !(7..=70).contains(&args.len()) {
        return Err("usage: cell_chunk_index DB MAX_LOGICAL MAX_CHUNKS MAX_MANIFESTS MAX_DB PARENT_ID [PARENT_ID ...]".into());
    }
    let path = Path::new(&args[1]);
    if !path.is_file() {
        return Err("existing cache required".into());
    }
    let limits = CellCacheConfigV4 {
        max_logical_bytes: args[2].parse()?,
        max_chunk_rows: args[3].parse()?,
        max_manifest_rows: args[4].parse()?,
        max_database_bytes: args[5].parse()?,
    };
    let store = CellStoreV1::open(path, limits)?;
    let before = store.cache_usage()?;
    let mut fresh = BTreeMap::new();
    let mut rows = Vec::new();
    for name in &args[6..] {
        let id = parse_digest(name)?;
        let parent = store.manifest(id)?.ok_or("expected pinned parent")?;
        if rows.len() + parent.chunks().len() > 4096 {
            return Err("maximum 4096 positions per batch".into());
        }
        store.verify_complete(&parent)?;
        let encoded = parent.encode();
        let prefix = encoded
            .get(..5 + parent.context().family.len() + 5 * 32)
            .ok_or("TCM1 prefix")?;
        for (i, chunk) in parent.chunks().iter().enumerate() {
            let child = single(&parent, prefix, chunk)?;
            let cid = child.id();
            if let Some(old) = store.manifest(cid)? {
                if old != child {
                    return Err("stored child identity".into());
                }
            } else {
                fresh.entry(cid).or_insert_with(|| child.encode());
            }
            rows.push((id, i, cid));
        }
    }
    let delta = fresh.values().map(|v| v.len() as u64 + 32).sum::<u64>();
    let manifests = before.manifest_rows + fresh.len() as u64;
    if before.logical_bytes + delta > limits.max_logical_bytes
        || manifests > limits.max_manifest_rows
    {
        return Err("insufficient logical cache capacity".into());
    }
    // Each put is its own transaction. Interrupted batches can be rerun.
    for (id, wire) in &fresh {
        let manifest = store.put_manifest(*id, wire)?;
        store.verify_complete(&manifest)?;
    }
    let after = store.cache_usage()?;
    if after.chunk_rows != before.chunk_rows
        || after.logical_bytes != before.logical_bytes + delta
        || after.manifest_rows != manifests
    {
        return Err("cache usage changed unexpectedly".into());
    }
    println!(
        concat!(
            "{{\"positions\":{},\"new_manifests\":{},\"logical_delta\":{},",
            "\"chunk_rows\":{},\"manifest_rows\":{},\"logical_bytes\":{}}}"
        ),
        rows.len(),
        fresh.len(),
        delta,
        after.chunk_rows,
        after.manifest_rows,
        after.logical_bytes
    );
    for (id, position, alias) in rows {
        println!("{} {} {}", digest_hex(id), position, digest_hex(alias));
    }
    Ok(())
}
