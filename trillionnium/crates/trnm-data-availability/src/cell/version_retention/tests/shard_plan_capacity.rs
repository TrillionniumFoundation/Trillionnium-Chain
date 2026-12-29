//! Initial CRP1 capacity profile, tested through real complete TCA3 closures.
//! These use many bounded 16 KiB chunks, not fabricated manifest summaries.

use super::*;
use crate::cell::{
    MAX_CELL_RETAINED_SHARD_CHUNKS_V1, MAX_CELL_RETAINED_SHARD_PLAN_BYTES_V1,
    MAX_CELL_RETAINED_SHARD_ROOTS_V1,
};

#[path = "shard_plan_paged.rs"]
mod paged;

fn capacity_cache(path: &Path) -> CellStoreV1 {
    // Explicit fixture admission within the unchanged ordinary cache limits:
    // 128 original chunks plus 768 independent original CRS1 wires/manifests.
    CellStoreV1::open(
        path,
        CellCacheConfigV4 {
            max_database_bytes: 64 << 20,
            max_logical_bytes: 32 << 20,
            max_chunk_rows: 1024,
            max_manifest_rows: 1024,
        },
    )
    .unwrap()
}

#[derive(Clone, Copy, Debug)]
enum CapacitySource {
    PerChunk,
    RetainedBatches,
}

fn complete_contract(source: &CellStoreV1, model_chunks: usize) -> CellVersionRetentionContractV3 {
    complete_contract_with(source, model_chunks, CapacitySource::PerChunk)
}

fn complete_contract_with(
    source: &CellStoreV1,
    model_chunks: usize,
    mode: CapacitySource,
) -> CellVersionRetentionContractV3 {
    let seed = 33;
    let mut original = make_contract(source, seed);
    let environment = original.version.environment().clone();
    let environment_id = environment.files()[0].manifest;
    let environment_manifest = original
        .version
        .manifests()
        .iter()
        .find(|manifest| manifest.id() == environment_id)
        .unwrap()
        .clone();
    let mut bytes = vec![0x53; model_chunks * 16_384];
    for (index, chunk) in bytes.chunks_mut(16_384).enumerate() {
        chunk[..8].copy_from_slice(&(index as u64).to_be_bytes());
    }
    let chunks: Vec<_> = bytes
        .chunks(16_384)
        .map(|chunk| CellChunkV1 {
            size: chunk.len() as u32,
            sha256: Sha256::digest(chunk).into(),
        })
        .collect();
    let manifest = CellManifestV1::new(
        original.model.context.clone(),
        bytes.len() as u64,
        Sha256::digest(&bytes).into(),
        16_384,
        chunks,
    )
    .unwrap();
    match mode {
        CapacitySource::PerChunk => {
            source
                .put_manifest(manifest.id(), &manifest.encode())
                .unwrap();
            for (expected, payload) in manifest.chunks().iter().zip(bytes.chunks(16_384)) {
                source.put_chunk(expected, payload).unwrap();
            }
        }
        CapacitySource::RetainedBatches => write_capacity_batches(source, &manifest, &bytes)
            .unwrap_or_else(|(error, detail)| panic!("{detail} error={error:?}")),
    }
    let model = CellReleaseClosureV1::new(
        manifest.context().clone(),
        original.model.selected_generation,
        original.model.loader_profile,
        vec![0],
        vec![CellClosureFileV1 {
            path: "base.bin".into(),
            role: CellFileRoleV1::Base,
            manifest: manifest.id(),
            payload_sha256: manifest.payload_sha256(),
            payload_bytes: manifest.size(),
            dependencies: vec![],
        }],
    )
    .unwrap();
    original.model.closure_id = model.id();
    original.model.max_payload_bytes = manifest.size();
    original.model.max_chunks = model_chunks as u64;
    let mut manifests = vec![manifest, environment_manifest];
    manifests.sort_by_key(CellManifestV1::id);
    original.version = CellVersionManifestV1::new(
        CellModelReleaseRootV1::new(model, vec![]).unwrap(),
        environment,
        manifests,
    )
    .unwrap();
    original.objects = original
        .version
        .manifests()
        .iter()
        .enumerate()
        .map(|(index, manifest)| CellRetentionContractV1 {
            operation: identity(10 + index as u8, seed),
            funding_operation: identity(20 + index as u8, seed),
            manifest: manifest.clone(),
            retain_from_height: 10,
            retain_until_height: 120,
            maximum_repair_bytes: 4 * manifest.size(),
            successor: None,
        })
        .collect();
    original
}

fn capacity_request(
    catalog: &CellVersionRetentionStoreV3,
    chunks: usize,
) -> CellRetainedShardPlanRequestV1 {
    let mut prepared = request(catalog, chunks);
    for provider in &mut prepared.providers {
        // Each 16 KiB source shard wire occupies two unchanged 4 KiB arena
        // units; this new fixture explicitly admits its full finite duty set.
        provider.capacity_bytes = 128 * 8192;
        provider.maximum_obligations = 128;
    }
    prepared
}

#[test]
fn retained_shard_plan_initial_128_profile_accepts_complete_65_and_128_chunk_catalogs() {
    check_complete_catalogs(CapacitySource::PerChunk);
}

#[test]
fn retained_shard_plan_batched_source_matches_direct_65_and_128_chunk_plans() {
    check_complete_catalogs(CapacitySource::RetainedBatches);
}

fn check_complete_catalogs(mode: CapacitySource) {
    assert_eq!(MAX_CELL_RETAINED_SHARD_CHUNKS_V1, 128);
    assert_eq!(MAX_CELL_RETAINED_SHARD_ROOTS_V1, 64);
    assert_eq!(MAX_CELL_RETAINED_SHARD_PLAN_BYTES_V1, 2 * 1024 * 1024);
    for complete_chunks in [65_usize, 128] {
        let dir = tempfile::tempdir().unwrap();
        let source_path = dir.path().join("source.sqlite");
        let source = capacity_cache(&source_path);
        let contract = complete_contract_with(&source, complete_chunks - 1, mode);
        let catalog_path = dir.path().join("catalog");
        let config = config(1024);
        let mut catalog =
            CellVersionRetentionStoreV3::create(&catalog_path, config.clone()).unwrap();
        acknowledge(&mut catalog, &contract, &source);
        assert_eq!(
            contract
                .version
                .manifests()
                .iter()
                .map(|manifest| manifest.chunks().len())
                .sum::<usize>(),
            complete_chunks
        );
        let anchor = catalog.anchor(deadline()).unwrap();
        drop(source);
        drop(catalog);
        fs::remove_file(source_path).unwrap();
        let mut catalog = CellVersionRetentionStoreV3::open(&catalog_path, config, anchor).unwrap();
        let empty = capacity_cache(&dir.path().join("empty.sqlite"));
        assert_eq!(empty.cache_usage().unwrap().chunk_rows, 0);
        let prepared = capacity_request(&catalog, complete_chunks);
        let output = dir.path().join("complete.crp1");
        // File preparation repopulates from the actual retained arena after
        // source deletion, then derives every canonical six-slot descriptor.
        let end = deadline();
        let started = Instant::now();
        let file =
            CellRetainedShardPlanFileV1::create(&output, &mut catalog, &empty, prepared, end)
                .unwrap_or_else(|error| {
                    let detail = capacity_failure(
                        "plan_create",
                        complete_chunks,
                        0..complete_chunks,
                        started,
                        end,
                    );
                    panic!("{detail} source={mode:?} error={error:?}");
                });
        assert_eq!(file.plan().chunks().len(), complete_chunks);
        assert_eq!(file.plan().manifests().len(), 2);
        assert_eq!(file.plan().roots().len(), 1);
        assert_eq!(
            file.plan().roots()[0].version(),
            contract.version.commitment()
        );
        assert!(file.plan().encode().len() <= MAX_CELL_RETAINED_SHARD_PLAN_BYTES_V1);
        for manifest in contract.version.manifests() {
            empty.verify_complete(manifest).unwrap();
        }
        for chunk in file.plan().chunks() {
            for slot in chunk.slots() {
                empty.verify_complete(slot.manifest()).unwrap();
            }
        }
        let pin = file.commitment();
        drop(file);
        let reopened = CellRetainedShardPlanFileV1::open(&output, pin, deadline()).unwrap();
        assert_eq!(
            reopened
                .read_current(&catalog, 11, deadline())
                .unwrap()
                .chunks()
                .len(),
            complete_chunks
        );
        assert_eq!(catalog.anchor(deadline()).unwrap(), anchor);
        if let CapacitySource::RetainedBatches = mode {
            let (size, expected) = direct_capacity_pin(complete_chunks);
            let wire = fs::read(&output).unwrap();
            assert_eq!(wire.len(), size);
            assert_eq!(pin, expected);
            assert_eq!(plan_digest(&wire), expected);
            assert_eq!(reopened.plan().encode(), wire);
        }
    }
}

#[test]
fn retained_shard_plan_initial_128_profile_refuses_129_complete_chunks_before_staging() {
    let dir = tempfile::tempdir().unwrap();
    let source = capacity_cache(&dir.path().join("source.sqlite"));
    let contract = complete_contract(&source, 128);
    let mut catalog =
        CellVersionRetentionStoreV3::create(&dir.path().join("catalog"), config(1024)).unwrap();
    acknowledge(&mut catalog, &contract, &source);
    assert_eq!(
        contract
            .version
            .manifests()
            .iter()
            .map(|manifest| manifest.chunks().len())
            .sum::<usize>(),
        129
    );
    let anchor = catalog.anchor(deadline()).unwrap();
    let empty = capacity_cache(&dir.path().join("empty.sqlite"));
    let before = empty.cache_usage().unwrap();
    let prepared = capacity_request(&catalog, 129);
    let output = dir.path().join("refused.crp1");
    assert_invalid(
        CellRetainedShardPlanFileV1::create(&output, &mut catalog, &empty, prepared, deadline()),
        "retained shard plan complete chunk capacity",
    );
    assert!(!output.exists());
    assert_eq!(catalog.anchor(deadline()).unwrap(), anchor);
    assert_eq!(empty.cache_usage().unwrap(), before);
}

#[test]
fn retained_shard_plan_initial_128_profile_keeps_original_two_mib_wire_and_file_ceiling() {
    let dir = tempfile::tempdir().unwrap();
    let source = cache(&dir.path().join("source.sqlite"));
    let contract = make_contract(&source, 1);
    let mut catalog =
        CellVersionRetentionStoreV3::create(&dir.path().join("catalog"), config(16)).unwrap();
    acknowledge(&mut catalog, &contract, &source);
    let prepared = request(&catalog, 2);
    let file = CellRetainedShardPlanFileV1::create(
        &dir.path().join("valid.crp1"),
        &mut catalog,
        &source,
        prepared,
        deadline(),
    )
    .unwrap();
    let mut wire = file.plan().encode();
    wire.resize(MAX_CELL_RETAINED_SHARD_PLAN_BYTES_V1 + 1, 0);
    let pin = plan_digest(&wire);
    assert_invalid(
        CellRetainedShardPlanV1::decode_pinned(&wire, pin, deadline()),
        "retained shard plan independent pin/size",
    );
    let output = dir.path().join("oversized.crp1");
    fs::write(&output, wire).unwrap();
    assert_invalid(
        CellRetainedShardPlanFileV1::open(&output, pin, deadline()),
        "retained shard plan file size",
    );
}

#[test]
fn retained_shard_plan_reuses_only_local_immutable_encodings() {
    let dir = tempfile::tempdir().unwrap();
    let source = capacity_cache(&dir.path().join("original.sqlite"));
    let contract = complete_contract(&source, 9);
    let mut catalog =
        CellVersionRetentionStoreV3::create(&dir.path().join("catalog"), config(1024)).unwrap();
    acknowledge(&mut catalog, &contract, &source);
    drop(source);
    let output = dir.path().join("bound.crp1");
    let cold = capacity_cache(&dir.path().join("cold.sqlite"));
    let prepared = capacity_request(&catalog, 10);
    let file =
        CellRetainedShardPlanFileV1::create(&output, &mut catalog, &cold, prepared, deadline())
            .unwrap();
    let wire = fs::read(&output).unwrap();
    let pin = plan_digest(&wire);
    assert_eq!(file.commitment(), pin);
    assert_eq!(file.plan().commitment(), pin);
    assert_eq!(file.plan().encode(), wire);
    let decoded = CellRetainedShardPlanV1::decode_pinned(&wire, pin, deadline()).unwrap();
    assert_eq!(&decoded, file.plan());
    assert_eq!(decoded.chunks().len(), 10);
    for chunk in decoded.chunks() {
        let original = contract
            .version
            .manifests()
            .iter()
            .find(|m| m.id() == chunk.manifest())
            .unwrap();
        let direct = crate::cell::CellRs46ChunkBindingV1::from_pinned_manifest(
            original,
            original.id(),
            original.context(),
            chunk.chunk_index(),
        )
        .unwrap();
        assert_eq!(chunk.binding(), &direct);
        for slot in chunk.slots() {
            let checked = crate::cell::CellRs46ShardContractV1::decode_pinned(
                &slot.encode(),
                &direct,
                slot.operation(),
            )
            .unwrap();
            assert_eq!(&checked, slot);
            cold.verify_complete(slot.manifest()).unwrap();
        }
    }
    drop(file);
    let reopened = CellRetainedShardPlanFileV1::open(&output, pin, deadline()).unwrap();
    assert_eq!(
        reopened.read_current(&catalog, 11, deadline()).unwrap(),
        decoded
    );
}

// Capture the operation window only on error. The source profile contains
// these model chunks plus the fixture's single environment chunk.
fn capacity_failure(
    stage: &str,
    complete_chunks: usize,
    range: std::ops::Range<usize>,
    started: Instant,
    end: Instant,
) -> String {
    let now = Instant::now();
    let elapsed = now.duration_since(started).as_nanos();
    let remaining = end.saturating_duration_since(now).as_nanos();
    format!(
        "stage={stage} complete_chunks={complete_chunks} model_chunks={} range={range:?} elapsed_ns={elapsed} remaining_ns={remaining}",
        complete_chunks - 1
    )
}

// Opt in only for this fully constructed, fixed-width test source. Each
// successful group is durable independently. The first includes the manifest.
fn write_capacity_batches(
    source: &CellStoreV1,
    manifest: &CellManifestV1,
    bytes: &[u8],
) -> Result<(), (CellErrorV1, String)> {
    use crate::cell::store::MAX_CHUNK_COMMIT_BATCH;

    let width = manifest.chunk_bytes() as usize;
    assert_eq!(width, 16_384);
    assert_eq!(bytes.len(), manifest.chunks().len() * width);
    let members: Vec<_> = manifest
        .chunks()
        .iter()
        .zip(bytes.chunks_exact(width))
        .collect();
    let mut batches = members.chunks(MAX_CHUNK_COMMIT_BATCH);
    let end = deadline();
    let started = Instant::now();
    let failure = |error, stage: &str, range| {
        let detail = capacity_failure(stage, members.len() + 1, range, started, end);
        (error, detail)
    };
    let first = batches.next().unwrap();
    source
        .put_retained_prefix_with_deadline(manifest, first, end)
        .map_err(|e| failure(e, "source_prefix", 0..first.len()))?;
    for (index, batch) in batches.enumerate() {
        source
            .put_chunk_batch_with_deadline(batch, Some(end))
            .map_err(|e| {
                let offset = (index + 1) * MAX_CHUNK_COMMIT_BATCH;
                failure(e, "source_batch", offset..offset + batch.len())
            })?;
    }
    let stored = source
        .manifest_with_deadline(manifest.id(), Some(end))
        .map_err(|e| failure(e, "source_manifest", 0..members.len()))?
        .unwrap();
    assert_eq!(&stored, manifest);
    source
        .verify_complete_until(&stored, end)
        .map_err(|e| failure(e, "source_verify", 0..members.len()))
}

#[test]
fn capacity_batch_failure_reports_actual_quota_stage_and_durable_range() {
    let dir = tempfile::tempdir().unwrap();
    let seed = capacity_cache(&dir.path().join("seed.sqlite"));
    let context = make_contract(&seed, 33).model.context;
    let mut bytes = vec![0x53; 64 * 16_384];
    for (index, chunk) in bytes.chunks_mut(16_384).enumerate() {
        chunk[..8].copy_from_slice(&(index as u64).to_be_bytes());
    }
    let chunks = bytes
        .chunks_exact(16_384)
        .map(|chunk| CellChunkV1 {
            size: chunk.len() as u32,
            sha256: Sha256::digest(chunk).into(),
        })
        .collect();
    let manifest = CellManifestV1::new(
        context,
        bytes.len() as u64,
        Sha256::digest(&bytes).into(),
        16_384,
        chunks,
    )
    .unwrap();
    for (limit, stage, range, kept) in [
        (7, "source_prefix", "0..8", 0_usize),
        (15, "source_batch", "8..16", 8),
    ] {
        let path = dir.path().join(format!("{stage}.sqlite"));
        let writer = CellStoreV1::open(
            &path,
            CellCacheConfigV4 {
                max_database_bytes: 64 << 20,
                max_logical_bytes: 32 << 20,
                max_chunk_rows: limit,
                max_manifest_rows: 1024,
            },
        )
        .unwrap();
        let (error, detail) = write_capacity_batches(&writer, &manifest, &bytes).unwrap_err();
        assert!(
            matches!(error, CellErrorV1::CacheQuotaExceeded),
            "{error:?}"
        );
        assert!(detail.starts_with(&format!(
            "stage={stage} complete_chunks=65 model_chunks=64 range={range} elapsed_ns="
        )));
        let (_, times) = detail.split_once(" elapsed_ns=").unwrap();
        let (elapsed, remaining) = times.split_once(" remaining_ns=").unwrap();
        assert!(elapsed.parse::<u128>().is_ok());
        assert!(remaining.parse::<u128>().is_ok());
        drop(writer);

        let reader = CellStoreV1::open_read_only(&path).unwrap();
        let usage = reader.cache_usage().unwrap();
        assert_eq!(usage.manifest_rows, u64::from(kept != 0));
        assert_eq!(usage.chunk_rows, kept as u64);
        assert_eq!(
            reader.manifest(manifest.id()).unwrap().as_ref(),
            (kept != 0).then_some(&manifest)
        );
        for (index, chunk) in manifest.chunks().iter().enumerate() {
            let payload = reader.chunk(chunk.sha256).unwrap();
            let start = index * 16_384;
            assert_eq!(
                payload.as_deref(),
                (index < kept).then_some(&bytes[start..start + 16_384])
            );
        }
    }
}

// CRP1 lengths and plan commitments from the original per-chunk test after
// successful source deletion, catalog reopen and current-plan readback.
fn direct_capacity_pin(complete_chunks: usize) -> (usize, CellDigestV1) {
    match complete_chunks {
        65 => (
            732_052,
            [
                0x3d, 0x44, 0xeb, 0x4a, 0x00, 0x31, 0x4d, 0xc0, 0x0f, 0xfa, 0x2a, 0xce, 0xd6, 0x55,
                0xdc, 0xa9, 0xdb, 0x7e, 0x32, 0x64, 0x86, 0xdf, 0xa9, 0x92, 0x09, 0xbe, 0x13, 0x17,
                0x7a, 0xee, 0xa1, 0x6b,
            ],
        ),
        128 => (
            1_440_802,
            [
                0xce, 0x5c, 0x0f, 0xd5, 0x3f, 0xf1, 0x22, 0xfa, 0x7f, 0xad, 0x6a, 0x68, 0x40, 0x12,
                0xee, 0x3c, 0x02, 0x4e, 0x85, 0xb4, 0xd0, 0x0b, 0xf5, 0x39, 0x3e, 0x2a, 0x9b, 0xc4,
                0x4d, 0x3f, 0xdd, 0xe0,
            ],
        ),
        _ => unreachable!("only the two complete capacity fixtures have reference pins"),
    }
}

#[test]
fn retained_shard_plan_resume_preserves_gaps_gate_and_funding_after_reopen() {
    let dir = tempfile::tempdir().unwrap();
    let reference = capacity_cache(&dir.path().join("ordinary.sqlite"));
    let contract = complete_contract(&reference, 2);
    let owner = dir.path().join("catalog");
    let settings = config(1024);
    let mut catalog = CellVersionRetentionStoreV3::create(&owner, settings.clone()).unwrap();
    acknowledge(&mut catalog, &contract, &reference);
    let original = capacity_request(&catalog, 3);
    let anchor = original.expected_catalog;
    let expected = CellRetainedShardPlanFileV1::create(
        &dir.path().join("reference.crp1"),
        &mut catalog,
        &reference,
        original.clone(),
        deadline(),
    )
    .unwrap();
    let pin = expected.commitment();
    let plan = expected.read_current(&catalog, 11, deadline()).unwrap();
    let path = dir.path().join("partial.sqlite");
    let output = dir.path().join("resumed.crp1");
    let writer = capacity_cache(&path);
    catalog
        .populate_cache(contract.operation, &writer, deadline())
        .unwrap();
    // A later complete group must not be confused with a simple prefix.
    for (group, n) in plan.chunks().iter().zip([6, 5, 6]) {
        let values: Vec<_> = group.slots()[..n]
            .iter()
            .map(|slot| {
                let m = slot.manifest();
                let wire = reference.chunk(m.chunks()[0].sha256).unwrap().unwrap();
                (m.id(), m.encode(), wire)
            })
            .collect();
        let refs: Vec<_> = values
            .iter()
            .map(|(id, m, bytes)| (*id, m.as_slice(), bytes.as_slice()))
            .collect();
        writer
            .put_single_chunk_manifests_with_deadline(&refs, deadline())
            .unwrap();
    }
    let before = writer.cache_usage().unwrap();
    assert_eq!((before.manifest_rows, before.chunk_rows), (19, 20));
    let reader = CellStoreV1::open_read_only(&path).unwrap();
    let view = reader.codeword_snapshot(deadline()).unwrap();
    assert!(reader.manifest(plan.manifests()[0].id()).unwrap().is_some());
    // A real held read view prevents the required WAL truncation. No sleep
    // or altered time budget is used. This is not a measured late checkpoint.
    let changes = writer.resume_test_changes().unwrap();
    assert!(matches!(
        CellRetainedShardPlanFileV1::create(
            &output,
            &mut catalog,
            &writer,
            original.clone(),
            deadline(),
        ),
        Err(CellErrorV1::CacheWriterBusy)
    ));
    assert!(matches!(
        CellRetainedShardPlanFileV1::resume_from_cached_sources(
            &output,
            &mut catalog,
            &writer,
            original.clone(),
            deadline(),
        ),
        Err(CellErrorV1::CacheWriterBusy)
    ));
    assert_eq!(writer.resume_test_changes().unwrap(), changes);
    assert_eq!(writer.cache_usage().unwrap(), before);
    assert!(!output.exists());
    view.commit().unwrap();
    drop(reader);
    drop(writer);
    drop(catalog);
    drop(expected);
    drop(reference);

    let mut catalog = CellVersionRetentionStoreV3::open(&owner, settings, anchor).unwrap();
    let writer = capacity_cache(&path);
    let changes = writer.resume_test_changes().unwrap();
    assert!(matches!(
        CellRetainedShardPlanFileV1::resume_from_cached_sources(
            &output,
            &mut catalog,
            &writer,
            original.clone(),
            Instant::now(),
        ),
        Err(CellErrorV1::Invalid("retained shard plan deadline"))
    ));
    assert!(!output.exists());
    let (file, reused) = CellRetainedShardPlanFileV1::resume_from_cached_sources(
        &output,
        &mut catalog,
        &writer,
        original.clone(),
        deadline(),
    )
    .unwrap();
    assert_eq!(reused, 2);
    assert_eq!(writer.resume_test_changes().unwrap() - changes, 24);
    let full = writer.cache_usage().unwrap();
    assert_eq!((full.manifest_rows, full.chunk_rows), (20, 21));
    assert_eq!(file.commitment(), pin);
    assert_eq!(file.read_current(&catalog, 11, deadline()).unwrap(), plan);
    assert_eq!(fs::read(&output).unwrap(), plan.encode());
    assert_eq!(
        fs::metadata(crate::cell::cache_wal::sidecar(&path, "-wal"))
            .unwrap()
            .len(),
        0
    );
    drop(file);
    drop(writer);
    let writer = capacity_cache(&path);
    let changes = writer.resume_test_changes().unwrap();
    let (again, all) = CellRetainedShardPlanFileV1::resume_from_cached_sources(
        &dir.path().join("complete.crp1"),
        &mut catalog,
        &writer,
        original.clone(),
        deadline(),
    )
    .unwrap();
    assert_eq!(all, 3);
    assert_eq!(again.commitment(), pin);
    assert_eq!(writer.cache_usage().unwrap(), full);
    assert_eq!(writer.resume_test_changes().unwrap(), changes);
    assert!(matches!(
        CellRetainedShardPlanFileV1::resume_from_cached_sources(
            &output,
            &mut catalog,
            &writer,
            original.clone(),
            deadline(),
        ),
        Err(CellErrorV1::Invalid("retained shard plan already exists"))
    ));
    drop(writer);
    let reader = CellStoreV1::open_read_only(&path).unwrap();
    assert_eq!(
        CellRetainedShardPlanV1::cached_codeword_prefix(
            &mut catalog,
            &reader,
            original,
            deadline(),
        )
        .unwrap(),
        3
    );
    let opened = CellRetainedShardPlanFileV1::open(&output, pin, deadline()).unwrap();
    assert_eq!(opened.read_current(&catalog, 11, deadline()).unwrap(), plan);
    assert_eq!(catalog.anchor(deadline()).unwrap(), anchor);
}

#[test]
fn retained_shard_plan_resume_requires_originals_and_preserves_quota() {
    let dir = tempfile::tempdir().unwrap();
    let source = cache(&dir.path().join("source.sqlite"));
    let contract = make_contract(&source, 1);
    let mut catalog =
        CellVersionRetentionStoreV3::create(&dir.path().join("catalog"), config(16)).unwrap();
    acknowledge(&mut catalog, &contract, &source);
    let original = request(&catalog, 2);
    let path = dir.path().join("small.sqlite");
    let output = dir.path().join("absent.crp1");
    let writer = CellStoreV1::open(
        &path,
        CellCacheConfigV4 {
            max_database_bytes: 64 << 20,
            max_logical_bytes: 32 << 20,
            max_chunk_rows: 8,
            max_manifest_rows: 8,
        },
    )
    .unwrap();
    assert!(matches!(
        CellRetainedShardPlanFileV1::resume_from_cached_sources(
            &output,
            &mut catalog,
            &writer,
            original.clone(),
            deadline(),
        ),
        Err(CellErrorV1::Unavailable)
    ));
    assert_eq!(writer.cache_usage().unwrap().chunk_rows, 0);
    catalog
        .populate_cache(contract.operation, &writer, deadline())
        .unwrap();
    assert!(matches!(
        CellRetainedShardPlanFileV1::resume_from_cached_sources(
            &output,
            &mut catalog,
            &writer,
            original.clone(),
            deadline(),
        ),
        Err(CellErrorV1::CacheQuotaExceeded)
    ));
    let usage = writer.cache_usage().unwrap();
    assert_eq!((usage.manifest_rows, usage.chunk_rows), (8, 8));
    assert!(!output.exists());
    drop(writer);
    let reader = CellStoreV1::open_read_only(&path).unwrap();
    assert_eq!(
        CellRetainedShardPlanV1::cached_codeword_prefix(
            &mut catalog,
            &reader,
            original,
            deadline(),
        )
        .unwrap(),
        1
    );
    assert_eq!(reader.cache_usage().unwrap(), usage);
}

#[test]
fn retained_shard_plan_current_read_matches_two_fresh_reads_across_owners() {
    // Two different canonical plans of equal length. Neither the expected
    // size nor a prior read_current call is a reusable descriptor identity.
    let dir = tempfile::tempdir().unwrap();
    let mut cases = Vec::new();
    for seed in [1_u8, 2] {
        let path = dir.path().join(format!("catalog-{seed}"));
        let output = dir.path().join(format!("plan-{seed}.crp1"));
        let source = cache(&dir.path().join(format!("source-{seed}.sqlite")));
        let settings = config(32);
        let mut catalog = CellVersionRetentionStoreV3::create(&path, settings.clone()).unwrap();
        let contract = make_contract(&source, seed);
        acknowledge(&mut catalog, &contract, &source);
        let prepared = request(&catalog, 2);
        let owner = CellRetainedShardPlanFileV1::create(
            &output,
            &mut catalog,
            &source,
            prepared,
            deadline(),
        )
        .unwrap();
        let anchor = catalog.anchor(deadline()).unwrap();
        let wire = fs::read(&output).unwrap();
        let pin = plan_digest(&wire);
        assert_eq!(owner.commitment(), pin);
        drop(owner);
        drop(source);
        drop(catalog);
        let catalog = CellVersionRetentionStoreV3::open(&path, settings, anchor).unwrap();
        let file = CellRetainedShardPlanFileV1::open(&output, pin, deadline()).unwrap();
        cases.push((catalog, file, wire));
    }
    assert_eq!(cases[0].2.len(), cases[1].2.len());
    assert_ne!(cases[0].2, cases[1].2);
    for (index, height) in [(0, 10), (1, 11), (1, 89), (0, 89)] {
        let (catalog, file, wire) = &cases[index];
        let end = deadline();
        let direct = file.read(end).unwrap();
        direct.verify_current_catalog(catalog, height, end).unwrap();
        assert_eq!(file.read(end).unwrap(), direct);
        let observed = file.read_current(catalog, height, deadline()).unwrap();
        assert_eq!(observed, direct);
        assert_eq!(observed.encode().as_slice(), wire.as_slice());
        assert_eq!(observed.commitment(), file.commitment());
    }
}

#[test]
fn retained_shard_plan_open_from_cached_request_rechecks_original_after_reopen() {
    let dir = tempfile::tempdir().unwrap();
    let db = dir.path().join("source.sqlite");
    let path = dir.path().join("catalog");
    let output = dir.path().join("plan.crp1");
    let source = capacity_cache(&db);
    let settings = config(32);
    let mut catalog = CellVersionRetentionStoreV3::create(&path, settings.clone()).unwrap();
    let contract = make_contract(&source, 1);
    let earlier = catalog.anchor(deadline()).unwrap();
    acknowledge(&mut catalog, &contract, &source);
    let original = request(&catalog, 2);
    let anchor = original.expected_catalog;
    // Model a lost result after a real successful sync. Keep neither owner
    // nor file-derived pin. This does not force or reclassify a create timeout.
    drop(
        CellRetainedShardPlanFileV1::create(
            &output,
            &mut catalog,
            &source,
            original.clone(),
            deadline(),
        )
        .unwrap(),
    );
    assert!(matches!(
        CellRetainedShardPlanFileV1::resume_from_cached_sources(
            &output,
            &mut catalog,
            &source,
            original.clone(),
            deadline(),
        ),
        Err(CellErrorV1::Invalid("retained shard plan already exists"))
    ));
    let before = source.cache_usage().unwrap();
    drop(source);
    drop(catalog);

    let mut catalog = CellVersionRetentionStoreV3::open(&path, settings, anchor).unwrap();
    let reader = CellStoreV1::open_read_only(&db).unwrap();
    let changes = reader.resume_test_changes().unwrap();
    let mut recover = |request, height, end| {
        CellRetainedShardPlanFileV1::open_from_cached_request(
            &output,
            &mut catalog,
            &reader,
            request,
            height,
            end,
        )
    };
    assert!(matches!(
        recover(original.clone(), 11, Instant::now()),
        Err(CellErrorV1::Invalid("retained shard plan deadline"))
    ));
    for height in [9, 90] {
        assert!(matches!(
            recover(original.clone(), height, deadline()),
            Err(CellErrorV1::Invalid(
                "retained shard plan current owner/window"
            ))
        ));
    }
    let mut previous = original.clone();
    previous.expected_catalog = earlier;
    assert!(matches!(
        recover(previous, 11, deadline()),
        Err(CellErrorV1::Invalid("retained shard plan catalog anchor"))
    ));
    let mut other = original.clone();
    other.funding_operations[0].swap(0, 1);
    assert!(matches!(
        recover(other, 11, deadline()),
        Err(CellErrorV1::Invalid(
            "retained shard plan independent pin/size"
        ))
    ));

    let recovered = recover(original.clone(), 11, deadline()).unwrap();
    let plan = recovered.read_current(&catalog, 89, deadline()).unwrap();
    let pin = recovered.commitment();
    assert_eq!(plan.commitment(), pin);
    assert_eq!(plan.chunks().len(), 2);
    for (chunk, funding) in plan.chunks().iter().zip(&original.funding_operations) {
        for (slot, operation) in chunk.slots().iter().zip(funding) {
            assert_eq!(slot.owner().original_operation, original.operation);
            assert_eq!(slot.owner().funding_operation, *operation);
        }
    }
    assert_eq!(reader.resume_test_changes().unwrap(), changes);
    assert_eq!(reader.cache_usage().unwrap(), before);
    assert_eq!(catalog.anchor(deadline()).unwrap(), anchor);
    drop(recovered);
    let pinned = CellRetainedShardPlanFileV1::open(&output, pin, deadline()).unwrap();
    assert_eq!(pinned.read_current(&catalog, 89, deadline()).unwrap(), plan);
    assert_eq!(fs::read(&output).unwrap(), plan.encode());
}

#[test]
fn retained_shard_plan_open_from_cached_request_requires_all_slots_without_writing() {
    let dir = tempfile::tempdir().unwrap();
    let reference = capacity_cache(&dir.path().join("source.sqlite"));
    let mut catalog =
        CellVersionRetentionStoreV3::create(&dir.path().join("catalog"), config(32)).unwrap();
    let contract = make_contract(&reference, 1);
    acknowledge(&mut catalog, &contract, &reference);
    let original = request(&catalog, 2);
    let output = dir.path().join("plan.crp1");
    let known = CellRetainedShardPlanFileV1::create(
        &output,
        &mut catalog,
        &reference,
        original.clone(),
        deadline(),
    )
    .unwrap();
    let plan = known.read_current(&catalog, 10, deadline()).unwrap();
    drop(known);
    let path = dir.path().join("partial.sqlite");
    let writer = capacity_cache(&path);
    catalog
        .populate_cache(contract.operation, &writer, deadline())
        .unwrap();
    let copy = |index: usize, target: &CellStoreV1| {
        let slot = &plan.chunks()[index / 6].slots()[index % 6];
        let id = slot.manifest().chunks()[0].sha256;
        let wire = reference.chunk(id).unwrap().unwrap();
        CellRs46ShardProviderV1::cache_shard(slot, slot.operation(), &wire, target, deadline())
            .unwrap();
    };
    for index in 0..11 {
        copy(index, &writer);
    }
    let before = writer.cache_usage().unwrap();
    drop(writer);
    let reader = CellStoreV1::open_read_only(&path).unwrap();
    let changes = reader.resume_test_changes().unwrap();
    assert!(matches!(
        CellRetainedShardPlanFileV1::open_from_cached_request(
            &output,
            &mut catalog,
            &reader,
            original.clone(),
            11,
            deadline(),
        ),
        Err(CellErrorV1::Invalid(
            "retained shard plan recovery incomplete codewords"
        ))
    ));
    assert_eq!(reader.cache_usage().unwrap(), before);
    assert_eq!(reader.resume_test_changes().unwrap(), changes);
    assert_eq!(fs::read(&output).unwrap(), plan.encode());
    drop(reader);

    // Only an explicit, separate cache writer can supply the final slot.
    let writer = capacity_cache(&path);
    copy(11, &writer);
    drop(writer);
    let reader = CellStoreV1::open_read_only(&path).unwrap();
    let restored = CellRetainedShardPlanFileV1::open_from_cached_request(
        &output,
        &mut catalog,
        &reader,
        original,
        11,
        deadline(),
    )
    .unwrap();
    assert_eq!(
        restored.read_current(&catalog, 11, deadline()).unwrap(),
        plan
    );
    assert_eq!(restored.commitment(), plan.commitment());
    assert_eq!(reader.resume_test_changes().unwrap(), 0);
}

#[cfg(target_os = "linux")]
#[test]
#[ignore = "explicit Linux cold-import experiment with a writable /dev/shm"]
fn crp1_cold28_import_065() {
    cold28_fixture(65);
}

#[cfg(target_os = "linux")]
#[test]
#[ignore = "explicit Linux cold-import experiment with a writable /dev/shm"]
fn crp1_cold28_import_128() {
    cold28_fixture(128);
}

#[cfg(target_os = "linux")]
fn cold28_fixture(n: usize) {
    use crate::cell::store::Import28;
    use std::os::unix::fs::MetadataExt;
    let setup = Instant::now();
    let dir = tempfile::tempdir().unwrap();
    let stage = Path::new("/dev/shm");
    let medium = fs::metadata(dir.path()).unwrap().dev();
    let scratch = fs::metadata(stage).unwrap().dev();
    eprintln!("IMPORT28_START n={n} target={medium} staging={scratch}");
    let source_path = dir.path().join("source.sqlite");
    let source = capacity_cache(&source_path);
    let contract = complete_contract(&source, n - 1);
    let owner = dir.path().join("catalog");
    let settings = config(1024);
    let mut catalog = CellVersionRetentionStoreV3::create(&owner, settings.clone()).unwrap();
    acknowledge(&mut catalog, &contract, &source);
    let anchor = catalog.anchor(deadline()).unwrap();
    drop(source);
    drop(catalog);
    fs::remove_file(source_path).unwrap();
    let mut catalog = CellVersionRetentionStoreV3::open(&owner, settings.clone(), anchor).unwrap();
    let path = dir.path().join("empty.sqlite");
    let target = capacity_cache(&path);
    let request = capacity_request(&catalog, n);
    let output = dir.path().join("complete.crp1");
    let changes = target.resume_test_changes().unwrap();
    let original = request.clone();
    let setup_ns = setup.elapsed().as_nanos();
    let end = deadline();
    let start = Instant::now();
    let mut log = Import28 {
        start,
        end,
        marks: Vec::with_capacity(12),
        counts: [0; 18],
    };
    let result = CellRetainedShardPlanFileV1::create_cold28(
        &output,
        &mut catalog,
        &target,
        original,
        stage,
        &mut log,
    );
    let elapsed_ns = start.elapsed().as_nanos();
    let delta = target.resume_test_changes().unwrap() - changes;
    let usage = target.cache_usage().unwrap();
    eprintln!("IMPORT28_RESULT n={n} setup={setup_ns} budget={} elapsed={elapsed_ns} changes={delta} manifests={} chunks={} logical={} file={} marks={:?} counts={:?} error={:?}",
        end.duration_since(start).as_nanos(),usage.manifest_rows,usage.chunk_rows,usage.logical_bytes,
        output.exists(),log.marks,log.counts,result.as_ref().err());
    drop(target);
    drop(catalog);
    let reader = CellStoreV1::open_read_only(&path).unwrap();
    let cold = reader.cache_usage().unwrap();
    eprintln!(
        "IMPORT28_REOPEN n={n} manifests={} chunks={} logical={} file={}",
        cold.manifest_rows,
        cold.chunk_rows,
        cold.logical_bytes,
        output.exists()
    );
    assert_eq!(cold, usage);
    let file = result.unwrap();
    let (size, pin) = direct_capacity_pin(n);
    assert_eq!(log.marks.len(), 12);
    assert_eq!(log.counts[0], scratch);
    assert_eq!(log.counts[4], medium);
    assert_eq!(log.counts[16], 0);
    assert_eq!(log.counts[10], usage.logical_bytes);
    assert_eq!(
        log.counts[13..16],
        [usage.manifest_rows, usage.chunk_rows, usage.logical_bytes]
    );
    assert_eq!(usage.manifest_rows, (2 + 6 * n) as u64);
    assert_eq!(usage.chunk_rows, (7 * n) as u64);
    assert_eq!(delta, 2 * (usage.manifest_rows + usage.chunk_rows) as i64);
    assert_eq!(file.commitment(), pin);
    drop(file);
    let mut catalog = CellVersionRetentionStoreV3::open(&owner, settings, anchor).unwrap();
    let recovered = CellRetainedShardPlanFileV1::open(&output, pin, deadline()).unwrap();
    let plan = recovered.read_current(&catalog, 11, deadline()).unwrap();
    assert_eq!(plan.chunks().len(), n);
    assert_eq!(plan.manifests().len(), 2);
    assert_eq!(plan.roots().len(), 1);
    assert_eq!(plan.roots()[0].version(), contract.version.commitment());
    let wire = fs::read(&output).unwrap();
    assert_eq!(wire.len(), size);
    assert_eq!(plan.encode(), wire);
    assert_eq!(plan_digest(&wire), pin);
    for manifest in contract.version.manifests() {
        reader.verify_complete(manifest).unwrap();
    }
    for (group, claims) in plan.chunks().iter().zip(&request.funding_operations) {
        for (slot, claim) in group.slots().iter().zip(claims) {
            reader.verify_complete(slot.manifest()).unwrap();
            assert_eq!(slot.owner().funding_operation, *claim);
            assert_eq!(slot.owner().original_operation, request.operation);
        }
    }
    assert_eq!(
        CellRetainedShardPlanV1::cached_codeword_prefix(
            &mut catalog,
            &reader,
            request.clone(),
            deadline()
        )
        .unwrap(),
        n
    );
    assert_eq!(catalog.anchor(deadline()).unwrap(), anchor);
    drop(reader);
    let reopened = capacity_cache(&path);
    let changes = reopened.resume_test_changes().unwrap();
    let other = dir.path().join("other.crp1");
    let mut repeat = Import28 {
        start: Instant::now(),
        end: deadline(),
        marks: Vec::new(),
        counts: [0; 18],
    };
    assert!(matches!(
        CellRetainedShardPlanFileV1::create_cold28(
            &other,
            &mut catalog,
            &reopened,
            request,
            stage,
            &mut repeat,
        ),
        Err(CellErrorV1::Invalid("cold28 target not empty"))
    ));
    assert!(!other.exists());
    assert!(repeat.marks.is_empty());
    assert_eq!(reopened.resume_test_changes().unwrap(), changes);
    assert_eq!(reopened.cache_usage().unwrap(), usage);
    eprintln!("IMPORT28_DONE n={n} size={size} pin={pin:02x?} prefix={n} nonempty_refused=true");
}

#[cfg(target_os = "linux")]
#[test]
#[ignore = "explicit Linux cold-import experiment with a writable /dev/shm"]
fn crp1_cold28_boundaries_rollback_and_separately_readmit_a_complete_union() {
    use crate::cell::store::Import28;
    use std::os::unix::fs::MetadataExt;
    let dir = tempfile::tempdir().unwrap();
    let stage = tempfile::tempdir_in("/dev/shm").unwrap();
    let root = dir.path().join("catalog");
    let source = capacity_cache(&stage.path().join("source.sqlite"));
    let duty = complete_contract(&source, 2);
    let settings = config(1024);
    let mut catalog = CellVersionRetentionStoreV3::create(&root, settings.clone()).unwrap();
    acknowledge(&mut catalog, &duty, &source);
    let original = capacity_request(&catalog, 3);
    let anchor = original.expected_catalog;
    let temp = stage.path().join("staging.sqlite");
    let scratch = capacity_cache(&temp);
    let reference = CellRetainedShardPlanFileV1::create(
        &stage.path().join("reference.crp1"),
        &mut catalog,
        &scratch,
        original.clone(),
        deadline(),
    )
    .unwrap();
    let digest = reference.commitment();
    let plan = reference.read_current(&catalog, 11, deadline()).unwrap();
    drop(reference);
    drop(source);
    drop(scratch);
    let reader = CellStoreV1::open_read_only(&temp).unwrap();
    let usage = reader.cache_usage().unwrap();
    let manifests: Vec<_> = plan
        .manifests()
        .iter()
        .chain(
            plan.chunks()
                .iter()
                .flat_map(|group| group.slots().iter().map(|slot| slot.manifest())),
        )
        .collect();
    assert_eq!((usage.manifest_rows, usage.chunk_rows), (20, 21));
    let new_log = || {
        let end = deadline();
        Import28 {
            start: Instant::now(),
            end,
            marks: Vec::with_capacity(5),
            counts: [0; 18],
        }
    };
    let final_path = dir.path().join("retained.crp1");
    let medium = fs::metadata(dir.path()).unwrap().dev();
    // Only the very last distinct chunk exceeds this valid immutable quota.
    // A failed SQLite transaction can still advance total_changes().
    let small_path = dir.path().join("limited.sqlite");
    let limited = CellStoreV1::open(
        &small_path,
        CellCacheConfigV4 {
            max_chunk_rows: 20,
            ..reader.config
        },
    )
    .unwrap();
    let mut failed = new_log();
    let prior = limited.resume_test_changes().unwrap();
    let result = limited.import_cold28(&reader, &manifests, &mut failed);
    let attempted = limited.resume_test_changes().unwrap() - prior;
    eprintln!(
        "EDGE28_LIMIT target={medium} error={:?} marks={:?} attempted={attempted}",
        result.as_ref().err(),
        failed.marks
    );
    assert!(matches!(result, Err(CellErrorV1::CacheQuotaExceeded)));
    assert_eq!(failed.marks.len(), 3);
    drop(limited);
    let cold = CellStoreV1::open_read_only(&small_path).unwrap();
    let empty = cold.cache_usage().unwrap();
    assert_eq!(
        (empty.logical_bytes, empty.manifest_rows, empty.chunk_rows),
        (0, 0, 0)
    );
    drop(cold);
    assert!(!final_path.exists());

    // A different fresh target admits the complete batch. Stop explicitly
    // at this API boundary. No plan is published by the import operation.
    let target_path = dir.path().join("fresh.sqlite");
    let target = capacity_cache(&target_path);
    let mut log = new_log();
    let prior = target.resume_test_changes().unwrap();
    target.import_cold28(&reader, &manifests, &mut log).unwrap();
    let committed = target.resume_test_changes().unwrap() - prior;
    assert_eq!(committed, 82);
    assert_eq!(log.marks.len(), 5);
    assert_eq!(target.cache_usage().unwrap(), usage);
    assert!(!final_path.exists());
    let mut repeat = new_log();
    assert!(matches!(
        target.import_cold28(&reader, &manifests, &mut repeat),
        Err(CellErrorV1::Invalid("cold28 target not empty"))
    ));
    assert_eq!(repeat.marks.len(), 3);
    assert_eq!(target.resume_test_changes().unwrap() - prior, committed);
    drop(reader);
    drop(catalog);
    drop(target);
    stage.close().unwrap();
    let mut catalog = CellVersionRetentionStoreV3::open(&root, settings, anchor).unwrap();
    let cold = CellStoreV1::open_read_only(&target_path).unwrap();
    assert_eq!(cold.cache_usage().unwrap(), usage);
    let prefix = CellRetainedShardPlanV1::cached_codeword_prefix(
        &mut catalog,
        &cold,
        original.clone(),
        deadline(),
    )
    .unwrap();
    assert_eq!(prefix, 3);
    drop(cold);
    eprintln!("EDGE28_IMPORT empty=0,0,0 changes={committed} marks={:?} prefix={prefix} no_file={} nonempty_refused=true",
        log.marks,!final_path.exists());
    let writer = capacity_cache(&target_path);
    let prior = writer.resume_test_changes().unwrap();
    let end = deadline();
    let start = Instant::now();
    let (file, reused) = CellRetainedShardPlanFileV1::resume_from_cached_sources(
        &final_path,
        &mut catalog,
        &writer,
        original,
        end,
    )
    .unwrap();
    let elapsed = start.elapsed().as_nanos();
    let delta = writer.resume_test_changes().unwrap() - prior;
    assert_eq!((reused, delta), (3, 0));
    assert_eq!(file.commitment(), digest);
    assert_eq!(file.read_current(&catalog, 11, deadline()).unwrap(), plan);
    assert_eq!(fs::read(&final_path).unwrap(), plan.encode());
    assert_eq!(writer.cache_usage().unwrap(), usage);
    assert_eq!(catalog.anchor(deadline()).unwrap(), anchor);
    eprintln!("EDGE28_RESUME budget={} elapsed={elapsed} reused={reused} changed={delta} pin={digest:02x?}",
        end.duration_since(start).as_nanos());
}

#[cfg(target_os = "linux")]
#[test]
#[ignore = "explicit private-memory cold-import experiment"]
fn crp1_private30_003() {
    private30_fixture(3);
}

#[cfg(target_os = "linux")]
#[test]
#[ignore = "explicit private-memory cold-import experiment"]
fn crp1_private30_065() {
    private30_fixture(65);
}

#[cfg(target_os = "linux")]
#[test]
#[ignore = "explicit private-memory cold-import experiment"]
fn crp1_private30_128() {
    private30_fixture(128);
}

#[cfg(target_os = "linux")]
fn private30_fixture(n: usize) {
    use crate::cell::store::Import28;
    use std::os::unix::fs::MetadataExt;
    let setup = Instant::now();
    let dir = tempfile::tempdir().unwrap();
    let medium = fs::metadata(dir.path()).unwrap().dev();
    eprintln!("PRIVATE30_START n={n} target={medium} staging=memory");
    let source_path = dir.path().join("source.sqlite");
    let source = capacity_cache(&source_path);
    let contract = complete_contract(&source, n - 1);
    let owner = dir.path().join("catalog");
    let settings = config(1024);
    let mut catalog = CellVersionRetentionStoreV3::create(&owner, settings.clone()).unwrap();
    acknowledge(&mut catalog, &contract, &source);
    let anchor = catalog.anchor(deadline()).unwrap();
    drop(source);
    drop(catalog);
    fs::remove_file(source_path).unwrap();
    let mut catalog = CellVersionRetentionStoreV3::open(&owner, settings.clone(), anchor).unwrap();
    let path = dir.path().join("empty.sqlite");
    let target = capacity_cache(&path);
    let request = capacity_request(&catalog, n);
    let output = dir.path().join("complete.crp1");
    let changes = target.resume_test_changes().unwrap();
    let original = request.clone();
    let setup_ns = setup.elapsed().as_nanos();
    let end = deadline();
    let start = Instant::now();
    let mut log = Import28 {
        start,
        end,
        marks: Vec::with_capacity(12),
        counts: [0; 18],
    };
    let result = CellRetainedShardPlanFileV1::create_private30(
        &output,
        &mut catalog,
        &target,
        original,
        &mut log,
    );
    let elapsed_ns = start.elapsed().as_nanos();
    let delta = target.resume_test_changes().unwrap() - changes;
    let usage = target.cache_usage().unwrap();
    eprintln!("PRIVATE30_RESULT n={n} setup={setup_ns} budget={} elapsed={elapsed_ns} changes={delta} manifests={} chunks={} logical={} file={} marks={:?} counts={:?} error={:?}",
        end.duration_since(start).as_nanos(),usage.manifest_rows,usage.chunk_rows,usage.logical_bytes,
        output.exists(),log.marks,log.counts,result.as_ref().err());
    drop(target);
    drop(catalog);
    let reader = CellStoreV1::open_read_only(&path).unwrap();
    let cold = reader.cache_usage().unwrap();
    eprintln!(
        "PRIVATE30_REOPEN n={n} manifests={} chunks={} logical={} file={}",
        cold.manifest_rows,
        cold.chunk_rows,
        cold.logical_bytes,
        output.exists()
    );
    assert_eq!(cold, usage);
    let file = result.unwrap();
    let (size, pin) = if n == 3 {
        // Small reference from the independent V4 request in s28edge.
        (
            34_552,
            [
                0xb8, 0x6c, 0xc7, 0x4e, 0xad, 0xd9, 0x48, 0x36, 0xc1, 0x17, 0x32, 0xfe, 0x79, 0xf5,
                0x11, 0x09, 0xf3, 0xfa, 0xda, 0x18, 0xb1, 0xcc, 0x4b, 0xea, 0x13, 0x25, 0x5f, 0xa0,
                0xff, 0x6f, 0x36, 0xd8,
            ],
        )
    } else {
        direct_capacity_pin(n)
    };
    assert_eq!(log.marks.len(), 12);
    assert!((1..=2048).contains(&log.counts[0]));
    assert_eq!(log.counts[1], 2048);
    assert!(log.counts[2] <= 8 << 20);
    assert_eq!(log.counts[3], delta as u64);
    assert!(log.counts[12] <= log.counts[2]);
    assert_eq!(log.counts[4], medium);
    assert_eq!(log.counts[16], 0);
    assert_eq!(log.counts[10], usage.logical_bytes);
    assert_eq!(
        log.counts[13..16],
        [usage.manifest_rows, usage.chunk_rows, usage.logical_bytes]
    );
    assert_eq!(usage.manifest_rows, (2 + 6 * n) as u64);
    assert_eq!(usage.chunk_rows, (7 * n) as u64);
    assert_eq!(delta, 2 * (usage.manifest_rows + usage.chunk_rows) as i64);
    assert_eq!(file.commitment(), pin);
    drop(file);
    let mut catalog = CellVersionRetentionStoreV3::open(&owner, settings, anchor).unwrap();
    let recovered = CellRetainedShardPlanFileV1::open(&output, pin, deadline()).unwrap();
    let plan = recovered.read_current(&catalog, 11, deadline()).unwrap();
    assert_eq!(plan.chunks().len(), n);
    assert_eq!(plan.manifests().len(), 2);
    assert_eq!(plan.roots().len(), 1);
    assert_eq!(plan.roots()[0].version(), contract.version.commitment());
    let wire = fs::read(&output).unwrap();
    assert_eq!(wire.len(), size);
    assert_eq!(plan.encode(), wire);
    assert_eq!(plan_digest(&wire), pin);
    for manifest in contract.version.manifests() {
        reader.verify_complete(manifest).unwrap();
    }
    for (group, claims) in plan.chunks().iter().zip(&request.funding_operations) {
        for (slot, claim) in group.slots().iter().zip(claims) {
            reader.verify_complete(slot.manifest()).unwrap();
            assert_eq!(slot.owner().funding_operation, *claim);
            assert_eq!(slot.owner().original_operation, request.operation);
        }
    }
    assert_eq!(
        CellRetainedShardPlanV1::cached_codeword_prefix(
            &mut catalog,
            &reader,
            request.clone(),
            deadline()
        )
        .unwrap(),
        n
    );
    assert_eq!(catalog.anchor(deadline()).unwrap(), anchor);
    drop(reader);
    let reopened = capacity_cache(&path);
    let changes = reopened.resume_test_changes().unwrap();
    let other = dir.path().join("other.crp1");
    let mut repeat = Import28 {
        start: Instant::now(),
        end: deadline(),
        marks: Vec::new(),
        counts: [0; 18],
    };
    assert!(matches!(
        CellRetainedShardPlanFileV1::create_private30(
            &other,
            &mut catalog,
            &reopened,
            request,
            &mut repeat,
        ),
        Err(CellErrorV1::Invalid("cold28 target not empty"))
    ));
    assert!(!other.exists());
    assert!(repeat.marks.is_empty());
    assert_eq!(reopened.resume_test_changes().unwrap(), changes);
    assert_eq!(reopened.cache_usage().unwrap(), usage);
    eprintln!("PRIVATE30_DONE n={n} size={size} pin={pin:02x?} prefix={n} nonempty_refused=true");
}

// Rebuild a fresh, deliberate prefix using only original bytes. No earlier
// timeout is retried, converted into a success, or used as a recovery token.
fn cache_first_111_complete_groups(store: &CellStoreV1, duty: &CellVersionRetentionContractV3) {
    let mut manifests: Vec<_> = duty.version.manifests().iter().collect();
    manifests.sort_by_key(|m| m.id());
    let mut staged = 0;
    for m in manifests {
        for (index, chunk) in m.chunks().iter().enumerate() {
            if staged == 111 {
                return;
            }
            let binding = crate::cell::CellRs46ChunkBindingV1::from_pinned_manifest(
                m,
                m.id(),
                m.context(),
                index as u32,
            )
            .unwrap();
            let bytes = store.chunk(chunk.sha256).unwrap().unwrap();
            let cells = binding.encode_chunk(&bytes).unwrap().map(|shard| {
                // Same single-chunk representation as erasure/provider/contract.rs.
                // These are disposable bytes, never a provider acknowledgement.
                let wire = shard.encode();
                let digest: CellDigestV1 = Sha256::digest(&wire).into();
                let manifest = CellManifestV1::new(
                    m.context().clone(),
                    wire.len() as u64,
                    digest,
                    crate::cell::MAX_CHUNK_BYTES,
                    vec![CellChunkV1 {
                        size: wire.len() as u32,
                        sha256: digest,
                    }],
                )
                .unwrap();
                (manifest.id(), manifest.encode(), wire)
            });
            let refs = cells
                .each_ref()
                .map(|(id, manifest, wire)| (*id, manifest.as_slice(), wire.as_slice()));
            store
                .put_single_chunk_manifests_with_deadline(&refs, deadline())
                .unwrap();
            staged += 1;
        }
    }
    assert_eq!(staged, 111);
}

#[test]
#[ignore = "explicit cold reopen of an independently constructed 111-of-128 prefix"]
fn retained_shard_plan_resume_111_of_128_after_cold_reopen() {
    let dir = tempfile::tempdir().unwrap();
    let source_path = dir.path().join("source.sqlite");
    let root = dir.path().join("catalog");
    let cache_path = dir.path().join("partial.sqlite");
    let output = dir.path().join("resumed.crp1");
    let settings = config(1024);
    let source = capacity_cache(&source_path);
    let duty = complete_contract(&source, 127);
    let mut catalog = CellVersionRetentionStoreV3::create(&root, settings.clone()).unwrap();
    acknowledge(&mut catalog, &duty, &source);
    let original = capacity_request(&catalog, 128);
    let anchor = original.expected_catalog;
    drop(catalog);
    drop(source);
    fs::remove_file(&source_path).unwrap();

    let mut catalog = CellVersionRetentionStoreV3::open(&root, settings.clone(), anchor).unwrap();
    let writer = capacity_cache(&cache_path);
    catalog
        .populate_cache(duty.operation, &writer, deadline())
        .unwrap();
    let start_changes = writer.resume_test_changes().unwrap();
    cache_first_111_complete_groups(&writer, &duty);
    assert_eq!(
        writer.resume_test_changes().unwrap() - start_changes,
        111 * 24
    );
    let partial = writer.cache_usage().unwrap();
    assert_eq!(
        (
            partial.manifest_rows,
            partial.chunk_rows,
            partial.logical_bytes
        ),
        (668, 794, 5_094_347)
    );
    assert!(!output.exists());
    drop(writer);
    drop(catalog);
    drop(duty);

    let mut catalog = CellVersionRetentionStoreV3::open(&root, settings.clone(), anchor).unwrap();
    let reader = CellStoreV1::open_read_only(&cache_path).unwrap();
    assert_eq!(reader.cache_usage().unwrap(), partial);
    let prefix = CellRetainedShardPlanV1::cached_codeword_prefix(
        &mut catalog,
        &reader,
        original.clone(),
        deadline(),
    )
    .unwrap();
    assert_eq!(prefix, 111);
    assert_eq!(reader.cache_usage().unwrap(), partial);
    assert_eq!(catalog.anchor(deadline()).unwrap(), anchor);
    drop(reader);
    assert!(!output.exists());
    eprintln!(
        "RESUME111_PREFIX groups={prefix} manifests=668 chunks=794 logical=5094347 published=false"
    );

    // One independently admitted resume. No prefix value enters this call.
    let writer = capacity_cache(&cache_path);
    let before = writer.resume_test_changes().unwrap();
    let start = Instant::now();
    let result = CellRetainedShardPlanFileV1::resume_from_cached_sources(
        &output,
        &mut catalog,
        &writer,
        original.clone(),
        deadline(),
    );
    let ns = start.elapsed().as_nanos();
    eprintln!("RESUME111_CALL ok={} elapsed_ns={ns}", result.is_ok());
    let (file, reused) = result.unwrap();
    let changes = writer.resume_test_changes().unwrap() - before;
    assert_eq!((reused, changes), (111, 17 * 24));
    let complete = writer.cache_usage().unwrap();
    assert_eq!((complete.manifest_rows, complete.chunk_rows), (770, 896));
    let (size, pin) = direct_capacity_pin(128);
    assert_eq!(file.commitment(), pin);
    let wire = fs::read(&output).unwrap();
    assert_eq!(wire.len(), size);
    assert_eq!(plan_digest(&wire), pin);
    assert_eq!(file.plan().encode(), wire);
    drop(file);
    drop(writer);
    drop(catalog);

    let mut catalog = CellVersionRetentionStoreV3::open(&root, settings, anchor).unwrap();
    let reader = CellStoreV1::open_read_only(&cache_path).unwrap();
    let reopened = CellRetainedShardPlanFileV1::open_from_cached_request(
        &output,
        &mut catalog,
        &reader,
        original,
        11,
        deadline(),
    )
    .unwrap();
    assert_eq!(reopened.commitment(), pin);
    let plan = reopened.read_current(&catalog, 11, deadline()).unwrap();
    assert_eq!(plan.encode(), wire);
    assert_eq!(plan.chunks().len(), 128);
    assert_eq!(reader.cache_usage().unwrap(), complete);
    assert_eq!(catalog.anchor(deadline()).unwrap(), anchor);
    assert!(!source_path.exists());
    eprintln!("RESUME111_DONE reused={reused} changes={changes} manifests=770 chunks=896 bytes={size} pin={pin:02x?}");
}

// A single cold attempt, a separate admission and a third readback. The client
// retains the original fixture input outside the cache before calling create.
#[cfg(unix)]
mod process41 {
    use super::*;
    use serde_json::{json, Value};
    use std::os::unix::fs::DirBuilderExt;
    use std::process::id;

    const N: usize = 128;

    fn location() -> std::path::PathBuf {
        let dir = std::path::PathBuf::from(std::env::var_os("TRNM_RETENTION41_DIR").unwrap());
        assert!(dir.is_absolute());
        dir
    }

    // Same executable and deterministic test fixture only. This fingerprint
    // includes every funding identity. It has no meaning on the wire.
    fn fingerprint(request: &CellRetainedShardPlanRequestV1) -> Vec<u8> {
        Sha256::digest(format!("{request:?}").as_bytes()).to_vec()
    }

    fn reopen(
        dir: &Path,
    ) -> (
        CellVersionRetentionStoreV3,
        CellRetainedShardPlanRequestV1,
        Value,
    ) {
        let input: Value =
            serde_json::from_str(&std::env::var("TRNM_RETENTION41_INPUT").unwrap()).unwrap();
        assert_ne!(input["pid"], json!(id()));
        let bytes: Vec<u8> = serde_json::from_value(input["anchor"].clone()).unwrap();
        let anchor = CellVersionCatalogAnchorV3::decode(&bytes).unwrap();
        assert_eq!(anchor.encode(), bytes);
        assert!(!dir.join("source.sqlite").try_exists().unwrap());
        let catalog =
            CellVersionRetentionStoreV3::open(&dir.join("catalog"), config(1024), anchor).unwrap();
        let original = capacity_request(&catalog, N);
        assert_eq!(original.expected_catalog, anchor);
        assert_eq!(json!(fingerprint(&original)), input["request"]);
        (catalog, original, input)
    }

    #[test]
    #[ignore = "standalone persistent fixture, requires a new directory"]
    fn cold() {
        let dir = location();
        fs::DirBuilder::new().mode(0o700).create(&dir).unwrap();
        let path = dir.join("source.sqlite");
        let source = capacity_cache(&path);
        let contract = complete_contract(&source, N - 1);
        let root = dir.join("catalog");
        let mut catalog = CellVersionRetentionStoreV3::create(&root, config(1024)).unwrap();
        acknowledge(&mut catalog, &contract, &source);
        let anchor = catalog.anchor(deadline()).unwrap();
        drop(source);
        drop(catalog);
        fs::remove_file(path).unwrap();
        let mut catalog = CellVersionRetentionStoreV3::open(&root, config(1024), anchor).unwrap();
        let empty = capacity_cache(&dir.join("empty.sqlite"));
        let usage = empty.cache_usage().unwrap();
        assert_eq!(
            (usage.manifest_rows, usage.chunk_rows, usage.logical_bytes),
            (0, 0, 0)
        );
        let original = capacity_request(&catalog, N);
        assert_eq!(original.expected_catalog, anchor);
        let output = dir.join("complete.crp1");
        assert!(!output.try_exists().unwrap());
        eprintln!(
            "R41_INPUT {}",
            json!({
                "pid": id(), "anchor": anchor.encode(), "request": fingerprint(&original),
                "version": contract.version.commitment().to_vec()
            })
        );
        let until = deadline();
        let result =
            CellRetainedShardPlanFileV1::create(&output, &mut catalog, &empty, original, until);
        let stop = Instant::now();
        let elapsed = stop
            .duration_since(until - Duration::from_secs(10))
            .as_nanos();
        eprintln!(
            "R41_COLD {}",
            json!({
                "pid": id(), "ok": result.is_ok(), "elapsed_ns": elapsed, "expired": stop >= until,
                "error": result.as_ref().err().map(|e| format!("{e:?}")),
                "output": output.try_exists().unwrap()
            })
        );
        // Retain the exact failure in this process, even if another admission succeeds.
        let file = result.unwrap();
        assert_eq!(file.commitment(), direct_capacity_pin(N).1);
        assert_eq!(
            file.plan().roots()[0].version(),
            contract.version.commitment()
        );
        assert_eq!(catalog.anchor(deadline()).unwrap(), anchor);
    }

    #[test]
    #[ignore = "inspect the actual unpublished cold cache and optionally admit one request"]
    fn resume() {
        let dir = location();
        let (mut catalog, original, _) = reopen(&dir);
        let anchor = original.expected_catalog;
        let cache = dir.join("empty.sqlite");
        let output = dir.join("complete.crp1");
        assert!(!output.try_exists().unwrap());
        let reader = CellStoreV1::open_read_only(&cache).unwrap();
        let usage = reader.cache_usage().unwrap();
        let start = Instant::now();
        let observed = CellRetainedShardPlanV1::cached_codeword_prefix(
            &mut catalog,
            &reader,
            original.clone(),
            deadline(),
        );
        let elapsed = start.elapsed().as_nanos();
        eprintln!(
            "R41_PREFIX {}",
            json!({
                "pid": id(), "groups": observed.as_ref().ok(), "elapsed_ns": elapsed,
                "error": observed.as_ref().err().map(|e| format!("{e:?}")),
                "manifests": usage.manifest_rows, "chunks": usage.chunk_rows, "logical": usage.logical_bytes
            })
        );
        assert_eq!(usage, reader.cache_usage().unwrap());
        assert_eq!(catalog.anchor(deadline()).unwrap(), anchor);
        assert!(!output.try_exists().unwrap());
        drop(reader);
        let prefix = match observed {
            Err(CellErrorV1::Unavailable) => {
                // The source set can be incomplete. It has no measurable prefix.
                assert!(usage.manifest_rows <= 2 && usage.chunk_rows <= N as u64);
                assert!(usage.manifest_rows < 2 || usage.chunk_rows < N as u64);
                return;
            }
            result => result.unwrap(),
        };
        assert!(prefix <= N);
        let shards = (prefix * 6) as u64;
        assert_eq!(
            (usage.manifest_rows, usage.chunk_rows),
            (2 + shards, N as u64 + shards)
        );
        if prefix == 0 || std::env::var("TRNM_RETENTION41_ADMIT").as_deref() != Ok("once") {
            return;
        }
        // The prefix never enters the API. Recheck every source and group in
        // this new request with the unmodified deadline and funding matrix.
        let writer = capacity_cache(&cache);
        assert_eq!(writer.cache_usage().unwrap(), usage);
        let before = writer.resume_test_changes().unwrap();
        let until = deadline();
        let result = CellRetainedShardPlanFileV1::resume_from_cached_sources(
            &output,
            &mut catalog,
            &writer,
            original,
            until,
        );
        let stop = Instant::now();
        let elapsed = stop
            .duration_since(until - Duration::from_secs(10))
            .as_nanos();
        eprintln!(
            "R41_RESUME {}",
            json!({
                "pid": id(), "ok": result.is_ok(), "elapsed_ns": elapsed, "expired": stop >= until,
                "error": result.as_ref().err().map(|e| format!("{e:?}")),
                "output": output.try_exists().unwrap()
            })
        );
        let (file, reused) = result.unwrap();
        let changes = writer.resume_test_changes().unwrap() - before;
        assert_eq!((reused, changes), (prefix, ((N - prefix) * 24) as i64));
        let complete = writer.cache_usage().unwrap();
        assert_eq!((complete.manifest_rows, complete.chunk_rows), (770, 896));
        assert_eq!(file.commitment(), direct_capacity_pin(N).1);
        assert_eq!(catalog.anchor(deadline()).unwrap(), anchor);
        eprintln!(
            "R41_DONE {}",
            json!({"pid": id(), "reused": reused, "changes": changes,
            "logical": complete.logical_bytes})
        );
    }

    #[test]
    #[ignore = "independent original-request readback of an existing file"]
    fn readback() {
        let dir = location();
        let (mut catalog, original, input) = reopen(&dir);
        let reader = CellStoreV1::open_read_only(&dir.join("empty.sqlite")).unwrap();
        let usage = reader.cache_usage().unwrap();
        assert_eq!((usage.manifest_rows, usage.chunk_rows), (770, 896));
        let output = dir.join("complete.crp1");
        let file = CellRetainedShardPlanFileV1::open_from_cached_request(
            &output,
            &mut catalog,
            &reader,
            original.clone(),
            11,
            deadline(),
        )
        .unwrap();
        let plan = file.read_current(&catalog, 11, deadline()).unwrap();
        let (size, pin) = direct_capacity_pin(N);
        let wire = fs::read(output).unwrap();
        assert_eq!(size, wire.len());
        assert!(size <= MAX_CELL_RETAINED_SHARD_PLAN_BYTES_V1);
        assert_eq!(plan_digest(&wire), pin);
        assert_eq!(file.commitment(), pin);
        assert_eq!(file.plan().encode(), wire);
        assert_eq!(plan.encode(), wire);
        assert_eq!(plan.catalog_anchor(), original.expected_catalog);
        assert_eq!(plan.operation(), original.operation);
        assert_eq!(plan.roots().len(), 1);
        assert_eq!(json!(plan.roots()[0].version().to_vec()), input["version"]);
        assert_eq!(plan.manifests().len(), 2);
        assert_eq!(plan.chunks().len(), N);
        for manifest in plan.manifests() {
            reader.verify_complete(manifest).unwrap();
        }
        for (index, chunk) in plan.chunks().iter().enumerate() {
            assert_eq!(chunk.slots().len(), 6);
            for (slot, contract) in chunk.slots().iter().enumerate() {
                assert_eq!(
                    contract.owner().funding_operation,
                    original.funding_operations[index][slot]
                );
                reader.verify_complete(contract.manifest()).unwrap();
            }
        }
        assert_eq!(
            catalog.anchor(deadline()).unwrap(),
            original.expected_catalog
        );
        assert_eq!(reader.cache_usage().unwrap(), usage);
        eprintln!(
            "R41_READBACK {}",
            json!({"pid": id(), "bytes": size, "pin": pin,
            "funding": N * 6, "logical": usage.logical_bytes})
        );
    }
}

#[test]
fn retained_shard_plan_preserves_whole_words_at_window_quota_after_reopen() {
    let dir = tempfile::tempdir().unwrap();
    let source = capacity_cache(&dir.path().join("source.sqlite"));
    let contract = complete_contract_with(&source, 9, CapacitySource::RetainedBatches);
    let root = dir.path().join("catalog");
    let settings = config(1024);
    let mut catalog = CellVersionRetentionStoreV3::create(&root, settings.clone()).unwrap();
    acknowledge(&mut catalog, &contract, &source);
    drop(source);
    let request = capacity_request(&catalog, 10);
    let anchor = request.expected_catalog;
    let output = dir.path().join("unpublished.crp1");
    // After an eight-word commit, eleven remaining slots hold one more
    // complete word. Keep that prefix even though the final pair is refused.
    let path = dir.path().join("partial.sqlite");
    let limits = CellCacheConfigV4 {
        max_database_bytes: 64 << 20,
        max_logical_bytes: 32 << 20,
        max_chunk_rows: 10 + 48 + 11,
        max_manifest_rows: 1024,
    };
    let writer = CellStoreV1::open(&path, limits).unwrap();
    for _ in 0..2 {
        assert!(matches!(
            CellRetainedShardPlanFileV1::create(
                &output,
                &mut catalog,
                &writer,
                request.clone(),
                deadline()
            ),
            Err(CellErrorV1::CacheQuotaExceeded)
        ));
        assert!(!output.exists());
        let usage = writer.cache_usage().unwrap();
        assert_eq!((usage.manifest_rows, usage.chunk_rows), (56, 64));
        assert_eq!(catalog.anchor(deadline()).unwrap(), anchor);
    }
    drop(writer);
    drop(catalog);
    let mut catalog = CellVersionRetentionStoreV3::open(&root, settings, anchor).unwrap();
    let reader = CellStoreV1::open_read_only(&path).unwrap();
    let before = reader.cache_usage().unwrap();
    assert_eq!(
        CellRetainedShardPlanV1::cached_codeword_prefix(&mut catalog, &reader, request, deadline())
            .unwrap(),
        9
    );
    assert_eq!(reader.cache_usage().unwrap(), before);
    assert_eq!(catalog.anchor(deadline()).unwrap(), anchor);
    assert!(!output.exists());
}

#[test]
fn retained_shard_plan_last_original_window_stays_atomic_after_reopen() {
    let dir = tempfile::tempdir().unwrap();
    let source = capacity_cache(&dir.path().join("source.sqlite"));
    let contract = complete_contract_with(&source, 127, CapacitySource::RetainedBatches);
    let model = contract
        .version
        .manifests()
        .iter()
        .find(|m| m.chunks().len() == 127)
        .unwrap();
    let root = dir.path().join("catalog");
    let settings = config(1024);
    let mut catalog = CellVersionRetentionStoreV3::create(&root, settings.clone()).unwrap();
    acknowledge(&mut catalog, &contract, &source);
    drop(source);
    let request = capacity_request(&catalog, 128);
    let anchor = request.expected_catalog;
    let output = dir.path().join("unpublished.crp1");
    let path = dir.path().join("limited.sqlite");
    // 120 original model chunks fit. The final seven cannot fit, in
    // either ordering of the model and the one-chunk environment.
    let limits = CellCacheConfigV4 {
        max_database_bytes: 64 << 20,
        max_logical_bytes: 32 << 20,
        max_chunk_rows: 126,
        max_manifest_rows: 1024,
    };
    let writer = CellStoreV1::open(&path, limits).unwrap();
    assert!(matches!(
        CellRetainedShardPlanFileV1::create(&output, &mut catalog, &writer, request, deadline()),
        Err(CellErrorV1::CacheQuotaExceeded)
    ));
    assert!(!output.exists());
    drop(writer);
    drop(catalog);
    let catalog = CellVersionRetentionStoreV3::open(&root, settings, anchor).unwrap();
    let reader = CellStoreV1::open_read_only(&path).unwrap();
    let before = reader.cache_usage().unwrap();
    assert_eq!(reader.manifest(model.id()).unwrap().as_ref(), Some(model));
    assert!(matches!(
        (before.manifest_rows, before.chunk_rows),
        (1, 120) | (2, 121)
    ));
    for (index, chunk) in model.chunks().iter().enumerate() {
        let bytes = reader.chunk(chunk.sha256).unwrap();
        if index < 120 {
            let payload = bytes.unwrap();
            assert_eq!(payload.len(), 16_384);
            assert_eq!(&payload[..8], &(index as u64).to_be_bytes());
            assert!(payload[8..].iter().all(|&value| value == 0x53));
        } else {
            assert!(bytes.is_none());
        }
    }
    assert_eq!(catalog.anchor(deadline()).unwrap(), anchor);
    assert_eq!(reader.cache_usage().unwrap(), before);
    assert!(!output.exists());
}

// Exercise the original model writes at two observed group boundaries.
// This is a separate recovery test. It does not extend the complete-catalog
// test's deadline or count a partial source as a complete plan.
#[test]
#[ignore = "waits for the original ten-second write budget on a persistent store"]
fn capacity_expired_fifth_batch_reopens_and_resumes_verified_eight_chunk_groups() {
    check_expired_capacity_group(64, 32);
}

#[test]
#[ignore = "waits for the original ten-second write budget on a persistent store"]
fn capacity_expired_ninth_batch_reopens_and_resumes_partial_final_group() {
    check_expired_capacity_group(127, 64);
}

fn check_expired_capacity_group(total: usize, boundary: usize) {
    use crate::cell::store::MAX_CHUNK_COMMIT_BATCH;

    assert_eq!(MAX_CHUNK_COMMIT_BATCH, 8);
    let dir = tempfile::tempdir().unwrap();
    let seed = capacity_cache(&dir.path().join("seed.sqlite"));
    let context = make_contract(&seed, 33).model.context;
    drop(seed);
    assert!(boundary < total && boundary.is_multiple_of(MAX_CHUNK_COMMIT_BATCH));
    let mut bytes = vec![0x53; total * 16_384];
    for (index, chunk) in bytes.chunks_mut(16_384).enumerate() {
        chunk[..8].copy_from_slice(&(index as u64).to_be_bytes());
    }
    let chunks = bytes
        .chunks_exact(16_384)
        .map(|chunk| CellChunkV1 {
            size: chunk.len() as u32,
            sha256: Sha256::digest(chunk).into(),
        })
        .collect();
    let manifest = CellManifestV1::new(
        context,
        bytes.len() as u64,
        Sha256::digest(&bytes).into(),
        16_384,
        chunks,
    )
    .unwrap();
    let members: Vec<_> = manifest
        .chunks()
        .iter()
        .zip(bytes.chunks_exact(16_384))
        .collect();
    let prefix = |store: &CellStoreV1, until: Instant| {
        let actual = store
            .manifest_with_deadline(manifest.id(), Some(until))
            .unwrap()
            .unwrap();
        assert_eq!(actual, manifest);
        let mut count = 0_usize;
        for (index, &(chunk, expected)) in members.iter().enumerate() {
            if let Some(payload) = store
                .chunk_with_deadline(chunk.sha256, Some(until))
                .unwrap()
            {
                assert_eq!(index, count, "non-contiguous source");
                assert_eq!(payload.as_slice(), expected);
                count += 1;
            }
        }
        let usage = store.cache_usage().unwrap();
        assert_eq!((usage.manifest_rows, usage.chunk_rows), (1, count as u64));
        // The final group can be short. Only an unfinished prefix must
        // end at an eight-chunk boundary.
        assert!(count == total || count == boundary);
        if count != total {
            assert!(count.is_multiple_of(MAX_CHUNK_COMMIT_BATCH));
        }
        assert!(Instant::now() < until);
        count
    };

    let path = dir.path().join("model.sqlite");
    let writer = capacity_cache(&path);
    let mut groups = members.chunks(MAX_CHUNK_COMMIT_BATCH);
    let original = deadline();
    writer
        .put_retained_prefix_with_deadline(&manifest, groups.next().unwrap(), original)
        .unwrap();
    for _ in 1..boundary / MAX_CHUNK_COMMIT_BATCH {
        writer
            .put_chunk_batch_with_deadline(groups.next().unwrap(), Some(original))
            .unwrap();
    }
    let pending = groups.next().unwrap();
    assert_eq!(
        pending,
        &members[boundary..boundary + MAX_CHUNK_COMMIT_BATCH]
    );
    // Let the real, shared budget expire without holding the writer lock.
    // Do not renew it, including after the writer is reopened.
    if let Some(left) = original.checked_duration_since(Instant::now()) {
        std::thread::sleep(left);
    }
    let refused = |store: &CellStoreV1| match store
        .put_chunk_batch_with_deadline(pending, Some(original))
        .unwrap_err()
    {
        CellErrorV1::Io(error) => {
            assert_eq!(error.kind(), std::io::ErrorKind::TimedOut);
            assert_eq!(error.to_string(), "cell absolute deadline");
        }
        error => panic!("pending batch should retain its expired deadline: {error:?}"),
    };
    refused(&writer);
    drop(writer);
    let cold = CellStoreV1::open_read_only(&path).unwrap();
    assert_eq!(prefix(&cold, deadline()), boundary);
    let retained = cold.cache_usage().unwrap();
    drop(cold);

    let resumed = capacity_cache(&path);
    refused(&resumed);
    assert_eq!(resumed.cache_usage().unwrap(), retained);
    // A new admission has its own single deadline, including all prefix reads.
    let next = deadline();
    let start = prefix(&resumed, next);
    assert_eq!(start, boundary);
    let mut committed = 0;
    for group in members[start..].chunks(MAX_CHUNK_COMMIT_BATCH) {
        let remaining = total - start - committed * MAX_CHUNK_COMMIT_BATCH;
        assert_eq!(group.len(), remaining.min(MAX_CHUNK_COMMIT_BATCH));
        resumed
            .put_chunk_batch_with_deadline(group, Some(next))
            .unwrap();
        committed += 1;
    }
    assert_eq!(
        committed,
        (total - boundary).div_ceil(MAX_CHUNK_COMMIT_BATCH)
    );
    resumed.verify_complete_until(&manifest, next).unwrap();
    drop(resumed);

    let final_reader = CellStoreV1::open_read_only(&path).unwrap();
    let check = deadline();
    assert_eq!(prefix(&final_reader, check), members.len());
    final_reader
        .verify_complete_until(&manifest, check)
        .unwrap();
}

// A live reader of the eighth committed WAL generation prevents TRUNCATE.
// This exercises a pre-write refusal with time left, not a deadline expiry.
#[test]
fn capacity_reader_blocks_ninth_batch_then_reopens_and_resumes_partial_final_group() {
    use crate::cell::{cache_wal, store::MAX_CHUNK_COMMIT_BATCH};
    use rusqlite::{Connection, OpenFlags};

    assert_eq!(MAX_CHUNK_COMMIT_BATCH, 8);
    let dir = tempfile::tempdir().unwrap();
    let seed = capacity_cache(&dir.path().join("seed.sqlite"));
    let context = make_contract(&seed, 33).model.context;
    drop(seed);
    let mut bytes = vec![0x53; 127 * 16_384];
    for (index, chunk) in bytes.chunks_mut(16_384).enumerate() {
        chunk[..8].copy_from_slice(&(index as u64).to_be_bytes());
    }
    let chunks = bytes
        .chunks_exact(16_384)
        .map(|chunk| CellChunkV1 {
            size: chunk.len() as u32,
            sha256: Sha256::digest(chunk).into(),
        })
        .collect();
    let manifest = CellManifestV1::new(
        context,
        bytes.len() as u64,
        Sha256::digest(&bytes).into(),
        16_384,
        chunks,
    )
    .unwrap();
    let members: Vec<_> = manifest
        .chunks()
        .iter()
        .zip(bytes.chunks_exact(16_384))
        .collect();
    let path = dir.path().join("model.sqlite");
    let writer = capacity_cache(&path);
    let mut groups = members.chunks(MAX_CHUNK_COMMIT_BATCH);
    let end = deadline();
    writer
        .put_retained_prefix_with_deadline(&manifest, groups.next().unwrap(), end)
        .unwrap();
    for _ in 1..8 {
        writer
            .put_chunk_batch_with_deadline(groups.next().unwrap(), Some(end))
            .unwrap();
    }
    let ninth = groups.next().unwrap();
    assert_eq!(ninth, &members[64..72]);
    let wal = cache_wal::sidecar(&path, "-wal");
    let committed = fs::read(&wal).unwrap();
    assert!(!committed.is_empty());
    let snapshot = Connection::open_with_flags(&path, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
    cache_wal::prevent_close_checkpoint(&snapshot).unwrap();
    snapshot.execute_batch("BEGIN").unwrap();
    let count = || {
        snapshot
            .query_row("SELECT count(*) FROM cell_chunks_v1", [], |row| {
                row.get::<_, u64>(0)
            })
            .unwrap()
    };
    assert_eq!(count(), 64);
    let started = Instant::now();
    let error = writer
        .put_chunk_batch_with_deadline(ninth, Some(end))
        .unwrap_err();
    let refused = Instant::now();
    assert!(matches!(error, CellErrorV1::CacheWriterBusy), "{error:?}");
    assert!(refused < end);
    assert!(refused.duration_since(started) < cache_wal::WRITER_BUDGET);
    assert_eq!(count(), 64);
    assert_eq!(fs::read(&wal).unwrap(), committed);
    snapshot.execute_batch("ROLLBACK").unwrap();
    drop(snapshot);
    drop(writer);
    assert_eq!(fs::read(&wal).unwrap(), committed);

    // Recheck the entire prefix and all absent suffix positions before retrying.
    // Keep one source deadline through both attempts and final verification.
    let verify = |store: &CellStoreV1, retained: usize| {
        let stored = store
            .manifest_with_deadline(manifest.id(), Some(end))
            .unwrap();
        assert_eq!(stored.as_ref(), Some(&manifest));
        let usage = store.cache_usage().unwrap();
        assert_eq!(
            (usage.manifest_rows, usage.chunk_rows),
            (1, retained as u64)
        );
        for (index, &(chunk, expected)) in members.iter().enumerate() {
            let actual = store.chunk_with_deadline(chunk.sha256, Some(end)).unwrap();
            assert_eq!(actual.as_deref(), (index < retained).then_some(expected));
        }
        assert!(Instant::now() < end);
    };
    let cold = CellStoreV1::open_read_only(&path).unwrap();
    verify(&cold, 64);
    drop(cold);
    let resumed = capacity_cache(&path);
    verify(&resumed, 64);
    let mut widths = Vec::new();
    for batch in members[64..].chunks(MAX_CHUNK_COMMIT_BATCH) {
        resumed
            .put_chunk_batch_with_deadline(batch, Some(end))
            .unwrap();
        widths.push(batch.len());
    }
    assert_eq!(widths, [8, 8, 8, 8, 8, 8, 8, 7]);
    resumed.verify_complete_until(&manifest, end).unwrap();
    drop(resumed);
    let final_reader = CellStoreV1::open_read_only(&path).unwrap();
    verify(&final_reader, 127);
    final_reader.verify_complete_until(&manifest, end).unwrap();
    assert!(Instant::now() < end);
}
