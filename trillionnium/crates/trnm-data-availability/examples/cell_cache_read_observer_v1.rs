//! Bounded local cache-read observations. Synthetic bytes, no network or model.
//! Each successful read still runs the ordinary byte validation. Run identical
//! sources against baseline/candidate libraries; compare saved raw samples.

use serde_json::{json, Value};
use std::{
    error::Error,
    fs,
    hint::black_box,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::{
    digest_hex, CellCacheConfigV4, CellContextV1, CellReleaseLimitsV1, CellReleaseManifestV1,
    CellStoreV1,
};

const PAYLOAD_BYTES: usize = 16 * 1024 * 1024;
const SCANS: u32 = 8;
const MANIFEST_READS: u32 = 2048;

fn observe(chunk_bytes: u32, read_only: bool) -> Value {
    let started = Instant::now();
    let deadline = started + Duration::from_secs(60);
    let mut row = json!({
        "chunk_bytes": chunk_bytes, "read_only": read_only,
        "payload_bytes": PAYLOAD_BYTES, "status": "RUNNING",
        "completed_manifest_reads": 0, "completed_full_scans": 0,
        "manifest_read_wall_ns": null, "full_readback_wall_ns": null,
    });
    let result = (|| -> Result<(), Box<dyn Error>> {
        let dir = tempfile::tempdir()?;
        let source = dir.path().join("synthetic.bin");
        let path = dir.path().join("cache.sqlite");
        let mut payload: Vec<u8> = (0..PAYLOAD_BYTES).map(|i| (i % 251) as u8).collect();
        for (index, chunk) in payload.chunks_mut(16_384).enumerate() {
            chunk[..8].copy_from_slice(&(index as u64).to_be_bytes());
        }
        fs::write(&source, &payload)?;
        drop(payload);
        let writer = CellStoreV1::open(
            &path,
            CellCacheConfigV4 {
                max_database_bytes: 64 * 1024 * 1024,
                max_logical_bytes: 32 * 1024 * 1024,
                max_chunk_rows: 2048,
                max_manifest_rows: 8,
            },
        )?;
        let manifest = writer.pack_file(
            &source,
            CellContextV1 {
                family: "cache-read-observer-v1".into(),
                base: [1; 32],
                parent: [2; 32],
                tokenizer: [3; 32],
                layout: [4; 32],
                runtime: [5; 32],
            },
            chunk_bytes,
        )?;
        let pin = manifest.id();
        row["manifest_id"] = json!(digest_hex(pin));
        row["payload_sha256"] = json!(digest_hex(manifest.payload_sha256()));
        let usage = writer.cache_usage()?;
        if usage.chunk_rows != manifest.chunks().len() as u64 || usage.manifest_rows != 1 {
            return Err("synthetic fixture distinct-row count mismatch".into());
        }
        row["cache_chunk_rows"] = json!(usage.chunk_rows);
        row["cache_logical_bytes"] = json!(usage.logical_bytes);
        let release = CellReleaseManifestV1::new(manifest.context().clone(), vec![pin])?;
        let read_limits = CellReleaseLimitsV1 {
            max_payload_bytes: PAYLOAD_BYTES as u64,
            max_chunks: manifest.chunks().len() as u64,
            deadline,
        };
        let reader = if read_only {
            Some(CellStoreV1::open_read_only(&path)?)
        } else {
            None
        };
        let cache = reader.as_ref().unwrap_or(&writer);
        // Warm only the same original API; never retain verified payload bytes.
        if cache.manifest(pin)?.as_ref() != Some(&manifest) {
            return Err("warm manifest mismatch".into());
        }
        cache.verify_release_complete(&release, read_limits)?;
        row["chunk_references"] = json!(manifest.chunks().len());
        row["manifest_wire_bytes"] = json!(manifest.encode().len());
        row["fixture_and_warmup_wall_ns"] = json!(started.elapsed().as_nanos());
        let mut completed_manifest_reads = 0;
        let manifest_started = Instant::now();
        let manifest_result = (|| -> Result<(), Box<dyn Error>> {
            for _ in 0..MANIFEST_READS {
                if Instant::now() >= deadline {
                    return Err("observer original deadline".into());
                }
                let actual = cache.manifest(pin)?.ok_or("cached manifest absent")?;
                if actual != manifest {
                    return Err("manifest mismatch".into());
                }
                black_box(actual);
                completed_manifest_reads += 1;
            }
            Ok(())
        })();
        row["manifest_read_wall_ns"] = json!(manifest_started.elapsed().as_nanos());
        row["completed_manifest_reads"] = json!(completed_manifest_reads);
        manifest_result?;
        let mut completed_full_scans = 0;
        let scan_started = Instant::now();
        let scan_result = (|| -> Result<(), Box<dyn Error>> {
            for _ in 0..SCANS {
                cache.verify_release_complete(&release, read_limits)?;
                completed_full_scans += 1;
            }
            Ok(())
        })();
        row["full_readback_wall_ns"] = json!(scan_started.elapsed().as_nanos());
        row["completed_full_scans"] = json!(completed_full_scans);
        scan_result?;
        if Instant::now() >= deadline {
            return Err("observer original deadline".into());
        }
        Ok(())
    })();
    row["total_wall_ns"] = json!(started.elapsed().as_nanos());
    match result {
        Ok(()) => row["status"] = json!("COMPLETED_LOCAL_OBSERVATION"),
        Err(error) => {
            row["status"] = json!("FAILED_LOCAL_OBSERVATION");
            row["error"] = json!(error.to_string());
        }
    }
    row
}

fn main() -> Result<(), Box<dyn Error>> {
    let label = std::env::args()
        .nth(1)
        .ok_or("one explicit observation label required")?;
    if label.len() > 128 || std::env::args().len() != 2 {
        return Err("one label of at most 128 bytes required".into());
    }
    let mut failed = false;
    for chunk_bytes in [16_384, 4 * 1024 * 1024] {
        for read_only in [false, true] {
            let observation = observe(chunk_bytes, read_only);
            failed |= observation["status"] != "COMPLETED_LOCAL_OBSERVATION";
            println!(
                "{}",
                serde_json::to_string(&json!({
                    "schema": "trnm.cell-cache-read-observation.v1", "label": label,
                    "qualification": "HOLD_NO_GO", "production_activation": false,
                    "whole_repository_test": false, "network_experiment": false,
                    "model_loading_measurement": false, "payload": "deterministic synthetic bytes",
                    "scope": "warm local SQLite cache API; each full scan uses original TCR1 verify_release_complete on one synthetic Cell, not a complete TCV1 model",
                    "timing": "monotonic wall ns; fixture setup and warmup outside measured read phases",
                    "process_cpu_and_rss_measured_by_this_program": false,
                    "target_manifest_reads": MANIFEST_READS, "target_full_scans": SCANS,
                    "per_case_original_deadline_seconds": 60,
                    "deadline_scope": "shared read admission deadline including elapsed setup; filesystem and SQLite calls are cooperative, no hard preemption",
                    "observation": observation,
                }))?
            );
        }
    }
    if failed {
        return Err("one or more local observations failed; retain all rows".into());
    }
    Ok(())
}
