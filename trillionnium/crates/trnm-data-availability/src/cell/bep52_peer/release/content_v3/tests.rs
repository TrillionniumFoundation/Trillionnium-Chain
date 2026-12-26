use super::*;
use crate::cell::{
    release_snapshot::tests::{expected as owner_expected, fixture, owners},
    CellBep52StorageParallelismV1, CellBep52StorageRequestWindowV1, CellCacheConfigV4, CellChunkV1,
    CellClosureFileV1, CellFileRoleV1, CellModelReleaseRootV1, CellReleaseClosureV1,
    CellReleaseSnapshotV1, CellTensorContractV1, CellTensorModelManifestV1,
};
use std::{net::TcpListener, thread};

mod controls;

fn config() -> CellCacheConfigV4 {
    CellCacheConfigV4 {
        max_database_bytes: 64 << 20,
        max_logical_bytes: 32 << 20,
        max_chunk_rows: 128,
        max_manifest_rows: 64,
    }
}

fn plan(
    store: &CellStoreV1,
    snapshot: &CellReleaseSnapshotV1,
    deadline: Instant,
) -> CellBep52ReleaseContentPlanV3 {
    let (model, environment) = owners(snapshot);
    let expected = owner_expected(snapshot, &model, &environment);
    let version = snapshot.version();
    let mut capture = CellContentReadSessionV2::new(
        CellReleaseLimitsV1 {
            max_payload_bytes: 32 << 20,
            max_chunks: 128,
            deadline,
        },
        1,
    )
    .unwrap();
    // Publisher captures and freezes this root before the receiver is created.
    let content =
        CellVersionContentV2::capture_cached(version, store, &expected.version, &mut capture)
            .unwrap();
    let bindings = version
        .manifests()
        .iter()
        .map(|manifest| {
            CellBep52StorageBindingV2::from_pinned_store(
                manifest,
                manifest.id(),
                manifest.context(),
                store,
                CellReleaseLimitsV1 {
                    max_payload_bytes: manifest.size(),
                    max_chunks: manifest.chunks().len() as u64,
                    deadline,
                },
            )
            .unwrap()
        })
        .collect();
    CellBep52ReleaseContentPlanV3::new(content, &expected.version, bindings).unwrap()
}

fn limits(
    plan: &CellBep52ReleaseContentPlanV3,
    deadline: Instant,
    readbacks: u64,
) -> CellBep52ReleaseContentLimitsV3 {
    CellBep52ReleaseContentLimitsV3 {
        release: CellBep52ReleaseLimitsV2 {
            deadline,
            request_timeout: Duration::from_secs(5),
            max_connections: plan.transport.bindings.len() as u64,
            max_received_bytes: 1 << 20,
            max_sent_bytes: 1 << 20,
            max_messages: 4000,
            max_readback_bytes: readbacks * plan.transport.payload_bytes,
            max_readback_chunks: readbacks * plan.transport.chunks,
            max_readback_attempts: readbacks,
        },
        max_member_attempts: 2 * plan.transport.bindings.len() as u64,
        max_member_scan_bytes: 4 * plan.transport.payload_bytes,
        max_member_scan_chunks: 4 * plan.transport.chunks,
    }
}

fn peers(endpoints: &[SocketAddr]) -> CellBep52ReleaseParallelPeersV1<'_> {
    CellBep52ReleaseParallelPeersV1 {
        endpoints,
        local_peer_id: *b"-CV3001-read-peer001",
        policy: CellBep52StorageParallelismV1::new(
            1,
            CellBep52StorageRequestWindowV1::new(8).unwrap(),
        )
        .unwrap(),
    }
}

fn cached_peers() -> CellBep52ReleaseParallelPeersV1<'static> {
    peers(&[])
}

fn copy_member(source: &CellStoreV1, destination: &CellStoreV1, manifest: &CellManifestV1) {
    destination
        .put_manifest(manifest.id(), &manifest.encode())
        .unwrap();
    for chunk in manifest.chunks() {
        destination
            .put_chunk(chunk, &source.chunk(chunk.sha256).unwrap().unwrap())
            .unwrap();
    }
}

fn environment_index(plan: &CellBep52ReleaseContentPlanV3) -> usize {
    let environment = plan.content.version().environment().files()[0].manifest;
    plan.transport
        .bindings
        .iter()
        .position(|binding| binding.manifest_id() == environment)
        .unwrap()
}

fn changed_content(
    content: &CellVersionContentV2,
    manifest: CellDigestV1,
    chunk: Option<usize>,
) -> CellVersionContentV2 {
    let mut wire = content.encode();
    let metadata = u32::from_be_bytes(wire[4..8].try_into().unwrap()) as usize;
    let mut offset = 8 + metadata + 2;
    for file in content.contents() {
        if file.manifest() == manifest {
            let at = offset + 32 + chunk.map_or(0, |index| 64 + 4 + index * 64);
            wire[at] ^= 1;
            return CellVersionContentV2::decode(&wire).unwrap();
        }
        offset += 32 + 64 + 4 + file.chunks_sha512().len() * 64;
    }
    panic!("declared fixture member absent");
}

/// Preserve the typed model, tensor contract, tokenizer and environment while
/// adding five reachable declared settings. All nine members contain real bytes.
fn nine_member_fixture() -> (tempfile::TempDir, CellStoreV1, CellReleaseSnapshotV1) {
    let (directory, store, snapshot) = fixture();
    let original = snapshot.version().model().closure();
    let mut files = original.files().to_vec();
    let mut manifests = snapshot.version().manifests().to_vec();
    for i in 0..5 {
        let bytes = format!("aux-setting-{i}").into_bytes();
        let chunk = CellChunkV1 {
            size: bytes.len() as u32,
            sha256: Sha256::digest(&bytes).into(),
        };
        let manifest = CellManifestV1::new(
            original.release().context().clone(),
            bytes.len() as u64,
            chunk.sha256,
            16384,
            vec![chunk.clone()],
        )
        .unwrap();
        store.put_chunk(&chunk, &bytes).unwrap();
        store
            .put_manifest(manifest.id(), &manifest.encode())
            .unwrap();
        let index = files.len() as u16;
        files[0].dependencies.push(index);
        files.push(CellClosureFileV1 {
            path: format!("z-aux-{i}.cfg"),
            role: CellFileRoleV1::Configuration,
            manifest: manifest.id(),
            payload_sha256: manifest.payload_sha256(),
            payload_bytes: manifest.size(),
            dependencies: vec![],
        });
        manifests.push(manifest);
    }
    let closure = CellReleaseClosureV1::new(
        original.release().context().clone(),
        original.selected_generation(),
        original.loader_profile(),
        original.roots().to_vec(),
        files,
    )
    .unwrap();
    let root = CellModelReleaseRootV1::new(closure, snapshot.version().model().lineage().to_vec())
        .unwrap();
    let contract =
        CellTensorContractV1::new(root.id(), snapshot.tensors().contract().files().to_vec())
            .unwrap();
    let tensors = CellTensorModelManifestV1::new(root.clone(), contract).unwrap();
    manifests.sort_by_key(CellManifestV1::id);
    let version =
        CellVersionManifestV1::new(root, snapshot.version().environment().clone(), manifests)
            .unwrap();
    let extended = CellReleaseSnapshotV1::new(
        version,
        tensors,
        snapshot.composition_file(),
        snapshot.composition_profile(),
    )
    .unwrap();
    assert_eq!(extended.version().manifests().len(), 9);
    (directory, store, extended)
}

fn accept_until(listener: &TcpListener, deadline: Instant) -> CellResultV1<TcpStream> {
    loop {
        match listener.accept() {
            Ok((stream, _)) => return Ok(stream),
            Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                require(
                    Instant::now() < deadline,
                    "V3 test original accept deadline",
                )?;
                thread::sleep(Duration::from_millis(1));
            }
            Err(error) => return Err(error.into()),
        }
    }
}

#[test]
fn complete_strong_nine_real_tcp_members_keep_one_owner_and_full_readback() {
    let (directory, source, snapshot) = nine_member_fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&source, &snapshot, deadline);
    let pin = plan.commitment();
    let reservation = limits(&plan, deadline, 3);
    let listeners: Vec<_> = (0..9)
        .map(|_| {
            let listener = TcpListener::bind("127.0.0.1:0").unwrap();
            listener.set_nonblocking(true).unwrap();
            listener
        })
        .collect();
    let addresses: Vec<_> = listeners
        .iter()
        .map(|listener| listener.local_addr().unwrap())
        .collect();
    let server_plan = plan.transport.clone();
    let server_snapshot = snapshot.clone();
    let source_path = directory.path().join("cache.sqlite");
    let worker = thread::spawn(move || -> CellResultV1<CellBep52PeerUsageV1> {
        let store = CellStoreV1::open_read_only(&source_path)?;
        let (model, environment) = owners(&server_snapshot);
        let expected = owner_expected(&server_snapshot, &model, &environment);
        let transport_pin = server_plan.commitment();
        let mut source = CellBep52ReleaseSessionV2::new(
            [201; 32],
            &server_plan,
            transport_pin,
            &expected.version,
            reservation.release,
        )?;
        for (index, listener) in listeners.iter().enumerate() {
            source.serve_member(
                &store,
                index,
                transport_pin,
                &expected.version,
                accept_until(listener, deadline)?,
                *b"-CV3001-seed-peer001",
            )?;
        }
        Ok(source.usage().clone())
    });
    let destination_path = directory.path().join("strong-complete.sqlite");
    let destination = CellStoreV1::open(&destination_path, config()).unwrap();
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let mut owner = CellBep52ReleaseContentSessionV3::new(
        [202; 32],
        &plan,
        pin,
        &expected.version,
        reservation,
    )
    .unwrap();
    let acquired = (|| -> CellResultV1<u64> {
        let mut total = 0;
        for (index, address) in addresses.iter().enumerate() {
            let report = owner.fetch_member_parallel(
                &destination,
                index,
                pin,
                &expected.version,
                peers(&[*address]),
            )?;
            assert_eq!(
                report.fetch.manifest_id,
                plan.transport.bindings[index].manifest_id()
            );
            assert_eq!(report.fetch.cached_chunks, 0);
            assert_eq!(report.fetch.downloaded_chunks, 1);
            assert_eq!(owner.deadline(), deadline);
            assert_eq!(owner.operation_id(), [202; 32]);
            assert_eq!(owner.usage().connection_attempts, index as u64 + 1);
            total += report.fetch.downloaded_bytes;
        }
        Ok(total)
    })();
    let source_usage = worker.join().unwrap().unwrap();
    assert_eq!(acquired.unwrap(), plan.transport.payload_bytes);
    assert_eq!(source_usage.connection_attempts, 9);
    assert_eq!(source_usage.refused_connections, 0);
    assert_eq!(owner.usage().received_bytes, source_usage.sent_bytes);
    assert_eq!(owner.usage().sent_bytes, source_usage.received_bytes);
    assert_eq!(owner.usage().completed_fetches, 9);
    assert_eq!(
        owner.member_usage(),
        CellBep52ReleaseContentMemberUsageV3 {
            attempts: 9,
            reserved_scan_bytes: 2 * plan.transport.payload_bytes,
            reserved_scan_chunks: 2 * plan.transport.chunks,
            completed: 9,
        }
    );
    let readback = owner
        .verify_complete(&destination, pin, &expected.version)
        .unwrap();
    assert_eq!(readback.verified_content().content(), &plan.content);
    assert_eq!(readback.plan_commitment(), pin);
    assert_eq!(readback.operation_id(), [202; 32]);
    assert_eq!(
        owner.readback_usage(),
        CellBep52ReleaseReadUsageV2 {
            attempts: 1,
            reserved_bytes: plan.transport.payload_bytes,
            reserved_chunks: plan.transport.chunks,
            completed: 1,
        }
    );

    #[cfg(target_os = "linux")]
    {
        use crate::cell::{CellResidencyConfigV1, CellResidencyV1, CellSealedLoaderLimitsV1};
        let cancelled = owner.cancellation_handle();
        let mut pool = CellResidencyV1::new(CellResidencyConfigV1 {
            max_resident_bytes: 1 << 20,
            max_resident_closures: 2,
            max_chunk_references: 32,
        })
        .unwrap();
        pool.prepare_cached(
            &destination,
            plan.content.version().model().closure(),
            &model,
            deadline,
            &cancelled,
        )
        .unwrap();
        pool.prepare_cached(
            &destination,
            plan.content.version().environment(),
            &environment,
            deadline,
            &cancelled,
        )
        .unwrap();
        let sealed_limits = CellSealedLoaderLimitsV1 {
            max_snapshot_bytes: 1 << 20,
            max_files: 16,
        };
        let model_bundle = pool
            .seal_declared_loader(&model, sealed_limits, deadline, &cancelled)
            .unwrap();
        let environment_bundle = pool
            .seal_declared_loader(&environment, sealed_limits, deadline, &cancelled)
            .unwrap();
        let pair = owner
            .verify_sealed_version(
                &readback,
                &model_bundle,
                &environment_bundle,
                pin,
                &expected.version,
            )
            .unwrap();
        assert_eq!(pair.plan_commitment(), pin);
        assert_eq!(pair.operation_id(), [202; 32]);
        let check_actual_files = || {
            let mut count = 0;
            for scope in [
                pair.sealed_version().model(),
                pair.sealed_version().environment(),
            ] {
                for declared in scope.bundle().closure().files() {
                    let mut reader = scope.bundle().file(&declared.path, declared.role).unwrap();
                    let mut actual = Vec::new();
                    reader.read_to_end(&mut actual).unwrap();
                    let manifest = plan
                        .content
                        .version()
                        .manifests()
                        .iter()
                        .find(|manifest| manifest.id() == declared.manifest)
                        .unwrap();
                    let original: Vec<u8> = manifest
                        .chunks()
                        .iter()
                        .flat_map(|chunk| source.chunk(chunk.sha256).unwrap().unwrap())
                        .collect();
                    assert_eq!(actual, original);
                    let mut independent = Sha512::new();
                    independent.update(b"TRNM/Cell/PayloadContent/v2\0");
                    independent.update((actual.len() as u64).to_be_bytes());
                    independent.update(&actual);
                    assert_eq!(
                        <[u8; 64]>::from(independent.finalize()),
                        plan.content
                            .file(declared.manifest)
                            .unwrap()
                            .payload_sha512()
                    );
                    count += 1;
                }
            }
            assert_eq!(count, 9);
        };
        check_actual_files();
        assert!(owner
            .verify_sealed_version(
                &readback,
                &environment_bundle,
                &model_bundle,
                pin,
                &expected.version,
            )
            .is_err());
        assert!(owner
            .verify_sealed_version(
                &readback,
                &model_bundle,
                &model_bundle,
                pin,
                &expected.version,
            )
            .is_err());
        let mut other_owner = CellBep52ReleaseContentSessionV3::new(
            [202; 32],
            &plan,
            pin,
            &expected.version,
            reservation,
        )
        .unwrap();
        let other_readback = other_owner
            .verify_complete(&destination, pin, &expected.version)
            .unwrap();
        other_owner
            .verify_sealed_version(
                &other_readback,
                &model_bundle,
                &environment_bundle,
                pin,
                &expected.version,
            )
            .unwrap();
        let other_usage = other_owner.readback_usage();
        let rejected = other_owner
            .verify_sealed_version(
                &readback,
                &model_bundle,
                &environment_bundle,
                pin,
                &expected.version,
            )
            .err()
            .unwrap();
        assert!(rejected.to_string().contains("readback owner instance"));
        assert_eq!(other_owner.readback_usage(), other_usage);
        assert_eq!(other_usage.completed, 1);
        assert!(owner
            .verify_sealed_version(
                &other_readback,
                &model_bundle,
                &environment_bundle,
                pin,
                &expected.version,
            )
            .err()
            .unwrap()
            .to_string()
            .contains("readback owner instance"));

        // A later mutable-cache loss cannot change these exact immutable FDs.
        // It must nevertheless make a new complete cache readback fail.
        let manifest = plan.transport.bindings[environment_index(&plan)].manifest();
        let removed = &manifest.chunks()[0];
        rusqlite::Connection::open(&destination_path)
            .unwrap()
            .execute(
                "DELETE FROM cell_chunks_v1 WHERE hash=?1",
                [removed.sha256.as_slice()],
            )
            .unwrap();
        assert!(owner
            .verify_complete(&destination, pin, &expected.version)
            .is_err());
        assert_eq!(owner.readback_usage().attempts, 2);
        assert_eq!(owner.readback_usage().completed, 1);
        check_actual_files();
        copy_member(&source, &destination, manifest);
        owner
            .verify_complete(&destination, pin, &expected.version)
            .unwrap();
        assert_eq!(owner.readback_usage().attempts, 3);
        assert_eq!(owner.readback_usage().completed, 2);
    }

    // The tenth cold member attempt cannot renew the nine-connection ledger.
    let empty = CellStoreV1::open(&directory.path().join("strong-tenth.sqlite"), config()).unwrap();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let before = owner.usage().clone();
    assert!(owner
        .fetch_member_parallel(
            &empty,
            0,
            pin,
            &expected.version,
            peers(&[listener.local_addr().unwrap()]),
        )
        .is_err());
    assert_eq!(owner.usage(), &before);
    assert_eq!(empty.cache_usage().unwrap().chunk_rows, 0);
    assert_eq!(owner.member_usage().attempts, 10);
    assert_eq!(owner.deadline(), deadline);
}
