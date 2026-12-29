//! Predict successful, serial trnm-cell fetch traffic from pinned TCM1 wires.
//! Read-only lab diagnostic. The native fetcher remains the verifier.
#![forbid(unsafe_code)]
use std::{
    collections::{BTreeMap, BTreeSet},
    env,
    error::Error,
    fs::File,
    io::Read,
    path::Path,
};
use trnm_data_availability::cell::{digest_hex, parse_digest, CellManifestV1, CellStoreV1};

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = env::args_os().skip(1).collect();
    if args.len() < 3 || args.len() > 129 || args.len() % 2 == 0 {
        return Err("usage: cell_fetch_cost STORE_OR_DASH ID WIRE [ID WIRE ...]".into());
    }
    let store = if args[0] == "-" {
        None
    } else {
        Some(CellStoreV1::open_read_only(Path::new(&args[0]))?)
    };
    let mut retained = BTreeMap::new();
    let mut manifests = BTreeSet::new();
    let mut positions = 0;
    for pair in args[1..].chunks_exact(2) {
        let id = parse_digest(pair[0].to_str().ok_or("expected manifest ID")?)?;
        let mut wire = Vec::new();
        File::open(&pair[1])?
            .take(1_048_577)
            .read_to_end(&mut wire)?;
        let manifest = CellManifestV1::decode(&wire)?;
        if manifest.id() != id || manifest.encode() != wire {
            return Err("manifest pin or wire mismatch".into());
        }
        positions += manifest.chunks().len();
        if positions > 65_536 {
            return Err("catalog exceeds position budget".into());
        }
        let exists = !manifests.insert(id)
            || match &store {
                Some(db) => db.manifest(id)?.is_some(),
                None => false,
            };
        let mut missing = BTreeMap::new();
        let mut hits = 0;
        for item in manifest.chunks() {
            let hash = item.sha256;
            let size = item.size as u64;
            if !retained.contains_key(&hash) && !missing.contains_key(&hash) {
                let present = match &store {
                    Some(db) => db.chunk(hash)?,
                    None => None,
                };
                if let Some(raw) = present {
                    if raw.len() as u64 != size {
                        return Err("cached size mismatch".into());
                    }
                    retained.insert(hash, size);
                } else {
                    missing.insert(hash, size);
                }
            }
            if retained.get(&hash).or_else(|| missing.get(&hash)) != Some(&size) {
                return Err("inconsistent declared chunk sizes".into());
            }
            hits += usize::from(retained.contains_key(&hash));
        }
        let chunks = missing.len();
        let calls = chunks as u64 + u64::from(!exists);
        let payload = missing.values().sum::<u64>();
        let bodies = payload + if exists { 0 } else { wire.len() as u64 };
        println!(
            concat!(
                "{{\"manifest\":\"{}\",\"payload_sha256\":\"{}\",\"bytes\":{},",
                "\"manifest_cached\":{},\"cached_chunks\":{},\"downloaded_chunks\":{},",
                "\"new_chunk_rows\":{},\"logical_growth\":{},\"connection_attempts\":{},",
                "\"downloaded_bytes\":{},\"received_response_bytes\":{}}}"
            ),
            digest_hex(id),
            digest_hex(manifest.payload_sha256()),
            manifest.size(),
            exists,
            hits,
            manifest.chunks().len() - hits,
            chunks,
            bodies + 32 * calls,
            calls,
            payload,
            bodies + 9 * calls
        );
        // Forecast later requests conditional on all previous requests succeeding.
        retained.extend(missing);
    }
    Ok(())
}
