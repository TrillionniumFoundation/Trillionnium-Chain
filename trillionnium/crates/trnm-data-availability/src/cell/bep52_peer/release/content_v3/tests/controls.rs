use super::*;

#[test]
fn complete_strong_fresh_root_and_complete_membership_are_admission_requirements() {
    let (_directory, source, snapshot) = fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&source, &snapshot, deadline);
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let pin = plan.commitment();
    let reservation = limits(&plan, deadline, 1);
    let mut independent = Sha512::new();
    independent.update(b"TRNM/Cell/Bep52CompleteReleaseContent/v3\0");
    independent.update(plan.transport.commitment());
    independent.update(plan.content.commitment());
    assert_eq!(pin, <[u8; 64]>::from(independent.finalize()));
    assert_ne!(pin, plan.transport.commitment());
    assert_ne!(pin, plan.content.commitment());
    let mut good = CellBep52ReleaseContentSessionV3::new(
        [210; 32],
        &plan,
        pin,
        &expected.version,
        reservation,
    )
    .unwrap();
    good.verify_complete(&source, pin, &expected.version)
        .unwrap();
    for bad in [
        [0; 64],
        plan.transport.commitment(),
        plan.content.commitment(),
    ] {
        assert!(CellBep52ReleaseContentSessionV3::new(
            [210; 32],
            &plan,
            bad,
            &expected.version,
            reservation,
        )
        .is_err());
    }
    let environment = plan.transport.bindings[environment_index(&plan)].manifest_id();
    let changed = CellBep52ReleaseContentPlanV3::new(
        changed_content(&plan.content, environment, None),
        &expected.version,
        plan.transport.bindings.clone(),
    )
    .unwrap();
    assert_eq!(changed.transport, plan.transport);
    assert_ne!(changed.commitment(), pin);
    assert!(CellBep52ReleaseContentSessionV3::new(
        [210; 32],
        &changed,
        pin,
        &expected.version,
        reservation,
    )
    .is_err());
    let mut missing = plan.transport.bindings.clone();
    missing.remove(environment_index(&plan));
    assert!(
        CellBep52ReleaseContentPlanV3::new(plan.content.clone(), &expected.version, missing)
            .is_err()
    );
    let mut duplicate = plan.transport.bindings.clone();
    duplicate[1] = duplicate[0].clone();
    assert!(
        CellBep52ReleaseContentPlanV3::new(plan.content.clone(), &expected.version, duplicate)
            .is_err()
    );
}

#[test]
fn complete_strong_current_context_rejections_precede_cache_and_member_charges() {
    let (directory, source, snapshot) = fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&source, &snapshot, deadline);
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let pin = plan.commitment();
    let mut owner = CellBep52ReleaseContentSessionV3::new(
        [211; 32],
        &plan,
        pin,
        &expected.version,
        limits(&plan, deadline, 1),
    )
    .unwrap();
    let empty =
        CellStoreV1::open(&directory.path().join("current-guard.sqlite"), config()).unwrap();
    assert!(owner
        .fetch_member_parallel(&empty, 0, [0; 64], &expected.version, cached_peers())
        .is_err());
    assert!(owner
        .fetch_member_parallel(&empty, usize::MAX, pin, &expected.version, cached_peers())
        .is_err());
    for condition in 0..3 {
        let mut changed = model.clone();
        match condition {
            0 => changed.selected_generation += 1,
            1 => changed.loader_profile[0] ^= 1,
            _ => changed.max_payload_bytes = 1,
        }
        let stale = CellVersionLoaderContextV1 {
            commitment: expected.version.commitment,
            model: &changed,
            environment: &environment,
        };
        assert!(owner
            .fetch_member_parallel(&empty, 0, pin, &stale, cached_peers())
            .is_err());
        assert!(owner.verify_complete(&empty, pin, &stale).is_err());
    }
    assert_eq!(
        owner.member_usage(),
        CellBep52ReleaseContentMemberUsageV3::default()
    );
    assert_eq!(
        owner.readback_usage(),
        CellBep52ReleaseReadUsageV2::default()
    );
    assert_eq!(owner.usage(), &CellBep52PeerUsageV1::default());
    assert_eq!(empty.cache_usage().unwrap().manifest_rows, 0);
    owner
        .fetch_member_parallel(&source, 0, pin, &expected.version, cached_peers())
        .unwrap();
    assert_eq!(owner.member_usage().completed, 1);
}

#[test]
fn complete_strong_environment_chunk_and_payload_reject_after_valid_metadata_admission() {
    let (_directory, source, snapshot) = fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&source, &snapshot, deadline);
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let index = environment_index(&plan);
    let manifest = plan.transport.bindings[index].manifest();
    let mut good = CellBep52ReleaseContentSessionV3::new(
        [212; 32],
        &plan,
        plan.commitment(),
        &expected.version,
        limits(&plan, deadline, 1),
    )
    .unwrap();
    good.fetch_member_parallel(
        &source,
        index,
        plan.commitment(),
        &expected.version,
        cached_peers(),
    )
    .unwrap();
    good.verify_complete(&source, plan.commitment(), &expected.version)
        .unwrap();
    for chunk in [Some(0), None] {
        let altered = changed_content(&plan.content, manifest.id(), chunk);
        assert_eq!(altered.version(), plan.content.version());
        let bad = CellBep52ReleaseContentPlanV3::new(
            altered,
            &expected.version,
            plan.transport.bindings.clone(),
        )
        .unwrap();
        let mut owner = CellBep52ReleaseContentSessionV3::new(
            [212; 32],
            &bad,
            bad.commitment(),
            &expected.version,
            limits(&bad, deadline, 1),
        )
        .unwrap();
        let error = owner
            .fetch_member_parallel(
                &source,
                index,
                bad.commitment(),
                &expected.version,
                cached_peers(),
            )
            .err()
            .unwrap();
        let reason = if chunk.is_some() {
            "content SHA512 chunk"
        } else {
            "complete strong payload digest"
        };
        assert!(error.to_string().contains(reason), "{error}");
        assert_eq!(owner.member_usage().attempts, 1);
        assert_eq!(owner.member_usage().completed, 0);
        assert_eq!(
            owner.member_usage().reserved_scan_bytes,
            2 * manifest.size()
        );
        assert_eq!(owner.usage().completed_fetches, 0);
        assert_eq!(owner.usage().connection_attempts, 0);
        let error = owner
            .verify_complete(&source, bad.commitment(), &expected.version)
            .err()
            .unwrap();
        assert!(
            error
                .to_string()
                .contains("content actual byte commitments"),
            "{error}"
        );
        assert_eq!(owner.readback_usage().attempts, 1);
        assert_eq!(
            owner.readback_usage().reserved_bytes,
            plan.transport.payload_bytes
        );
        assert_eq!(owner.readback_usage().completed, 0);
    }
}

#[test]
fn complete_strong_final_scan_retains_bep52_mapping_check_on_the_same_actual_bytes() {
    let (_directory, source, snapshot) = fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&source, &snapshot, deadline);
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let mut good = CellBep52ReleaseContentSessionV3::new(
        [213; 32],
        &plan,
        plan.commitment(),
        &expected.version,
        limits(&plan, deadline, 1),
    )
    .unwrap();
    good.verify_complete(&source, plan.commitment(), &expected.version)
        .unwrap();
    let index = environment_index(&plan);
    let original = &plan.transport.bindings[index];
    let mut mapping = original.mapping_bytes();
    mapping[52] ^= 1;
    let mut digest = Sha256::new();
    digest.update(b"trnm.cell-bep52-storage-mapping.v2\0");
    digest.update(&mapping);
    let mut bindings = plan.transport.bindings.clone();
    bindings[index] = CellBep52StorageBindingV2::from_pinned_mapping(
        original.manifest(),
        original.manifest_id(),
        original.manifest().context(),
        digest.finalize().into(),
        &mapping,
    )
    .unwrap();
    let bad = CellBep52ReleaseContentPlanV3::new(plan.content.clone(), &expected.version, bindings)
        .unwrap();
    assert_eq!(bad.content, plan.content);
    assert_ne!(bad.commitment(), plan.commitment());
    let mut owner = CellBep52ReleaseContentSessionV3::new(
        [213; 32],
        &bad,
        bad.commitment(),
        &expected.version,
        limits(&bad, deadline, 1),
    )
    .unwrap();
    let error = owner
        .verify_complete(&source, bad.commitment(), &expected.version)
        .err()
        .unwrap();
    assert!(
        error.to_string().contains("BEP52 storage chunk subtree"),
        "{error}"
    );
    assert_eq!(owner.readback_usage().attempts, 1);
    assert_eq!(
        owner.readback_usage().reserved_bytes,
        plan.transport.payload_bytes
    );
    assert_eq!(owner.readback_usage().completed, 0);
}

#[test]
fn complete_strong_missing_environment_failed_retry_keeps_full_charge_then_refuses_before_io() {
    let (directory, source, snapshot) = fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&source, &snapshot, deadline);
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let pin = plan.commitment();
    let mut owner = CellBep52ReleaseContentSessionV3::new(
        [214; 32],
        &plan,
        pin,
        &expected.version,
        limits(&plan, deadline, 2),
    )
    .unwrap();
    let partial = CellStoreV1::open(
        &directory.path().join("missing-environment.sqlite"),
        config(),
    )
    .unwrap();
    let env_index = environment_index(&plan);
    for (index, binding) in plan.transport.bindings.iter().enumerate() {
        if index != env_index {
            copy_member(&source, &partial, binding.manifest());
        }
    }
    assert!(owner
        .verify_complete(&partial, pin, &expected.version)
        .is_err());
    assert_eq!(
        owner.readback_usage(),
        CellBep52ReleaseReadUsageV2 {
            attempts: 1,
            completed: 0,
            reserved_bytes: plan.transport.payload_bytes,
            reserved_chunks: plan.transport.chunks,
        }
    );
    copy_member(
        &source,
        &partial,
        plan.transport.bindings[env_index].manifest(),
    );
    owner
        .verify_complete(&partial, pin, &expected.version)
        .unwrap();
    let before = owner.readback_usage();
    let mut actual_callbacks = 0;
    let error = owner
        .verify_complete_observed(&source, pin, &expected.version, &mut |_, _, _| {
            actual_callbacks += 1;
            Ok(())
        })
        .err()
        .unwrap();
    assert!(error.to_string().contains("remaining full readback budget"));
    assert_eq!(actual_callbacks, 0);
    assert_eq!(owner.readback_usage(), before);
    assert_eq!(before.attempts, 2);
    assert_eq!(before.completed, 1);
    assert_eq!(before.reserved_bytes, 2 * plan.transport.payload_bytes);
    assert_eq!(owner.deadline(), deadline);
}

#[test]
fn complete_strong_readback_byte_refusal_preserves_pre_io_attempt_semantics() {
    let (_directory, source, snapshot) = fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&source, &snapshot, deadline);
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let pin = plan.commitment();
    let mut reservation = limits(&plan, deadline, 2);
    reservation.release.max_readback_bytes = plan.transport.payload_bytes;
    let mut owner = CellBep52ReleaseContentSessionV3::new(
        [215; 32],
        &plan,
        pin,
        &expected.version,
        reservation,
    )
    .unwrap();
    owner
        .verify_complete(&source, pin, &expected.version)
        .unwrap();
    let before = owner.readback_usage();
    assert!(owner
        .verify_complete(&source, pin, &expected.version)
        .is_err());
    assert_eq!(owner.readback_usage(), before);
    assert_eq!(before.attempts, 1);
}

#[test]
fn complete_strong_all_cached_members_still_exhaust_finite_attempts_without_network() {
    let (_directory, source, snapshot) = fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&source, &snapshot, deadline);
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let pin = plan.commitment();
    let mut reservation = limits(&plan, deadline, 1);
    reservation.max_member_attempts = plan.transport.bindings.len() as u64;
    reservation.max_member_scan_bytes = 16 * plan.transport.payload_bytes;
    reservation.max_member_scan_chunks = 16 * plan.transport.chunks;
    let mut owner = CellBep52ReleaseContentSessionV3::new(
        [216; 32],
        &plan,
        pin,
        &expected.version,
        reservation,
    )
    .unwrap();
    let first = plan.transport.bindings[0].manifest();
    for _ in 0..reservation.max_member_attempts {
        let report = owner
            .fetch_member_parallel(&source, 0, pin, &expected.version, cached_peers())
            .unwrap();
        assert_eq!(report.fetch.downloaded_bytes, 0);
    }
    let before = owner.member_usage();
    let error = owner
        .fetch_member_parallel(&source, 0, pin, &expected.version, cached_peers())
        .err()
        .unwrap();
    assert!(error.to_string().contains("remaining member-work budget"));
    assert_eq!(owner.member_usage(), before);
    assert_eq!(
        before.reserved_scan_bytes,
        2 * first.size() * before.attempts
    );
    assert_eq!(
        before.reserved_scan_chunks,
        2 * first.chunks().len() as u64 * before.attempts
    );
    assert_eq!(owner.usage().connection_attempts, 0);
    assert_eq!(owner.usage().received_bytes, 0);
    assert_eq!(owner.deadline(), deadline);
    // A member-work limit is not another allowance for final full readback.
    owner
        .verify_complete(&source, pin, &expected.version)
        .unwrap();
}

#[test]
fn complete_strong_cached_byte_allowance_is_shared_across_members_and_failures() {
    let (directory, source, snapshot) = fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&source, &snapshot, deadline);
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let pin = plan.commitment();
    let mut reservation = limits(&plan, deadline, 1);
    reservation.max_member_attempts = 8 * plan.transport.bindings.len() as u64;
    reservation.max_member_scan_bytes = 2 * plan.transport.payload_bytes;
    reservation.max_member_scan_chunks = 2 * plan.transport.chunks;
    let mut owner = CellBep52ReleaseContentSessionV3::new(
        [217; 32],
        &plan,
        pin,
        &expected.version,
        reservation,
    )
    .unwrap();
    let empty = CellStoreV1::open(
        &directory.path().join("charged-member-failures.sqlite"),
        config(),
    )
    .unwrap();
    for index in 0..plan.transport.bindings.len() {
        assert!(owner
            .fetch_member_parallel(&empty, index, pin, &expected.version, cached_peers())
            .is_err());
    }
    let before = owner.member_usage();
    assert_eq!(before.attempts, plan.transport.bindings.len() as u64);
    assert_eq!(
        before.reserved_scan_bytes,
        reservation.max_member_scan_bytes
    );
    assert_eq!(
        before.reserved_scan_chunks,
        reservation.max_member_scan_chunks
    );
    assert_eq!(before.completed, 0);
    let error = owner
        .fetch_member_parallel(&source, 0, pin, &expected.version, cached_peers())
        .err()
        .unwrap();
    assert!(error.to_string().contains("remaining member-work budget"));
    assert_eq!(owner.member_usage(), before);
    assert_eq!(owner.usage(), &CellBep52PeerUsageV1::default());
}

#[test]
fn complete_strong_cancellation_after_actual_checked_bytes_is_latched_across_retry() {
    let (_directory, source, snapshot) = fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&source, &snapshot, deadline);
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let pin = plan.commitment();
    let mut owner = CellBep52ReleaseContentSessionV3::new(
        [218; 32],
        &plan,
        pin,
        &expected.version,
        limits(&plan, deadline, 2),
    )
    .unwrap();
    owner
        .fetch_member_parallel(&source, 0, pin, &expected.version, cached_peers())
        .unwrap();
    let cancel = owner.cancellation_handle();
    let mut seen = 0;
    let error = owner
        .verify_complete_observed(
            &source,
            pin,
            &expected.version,
            &mut |manifest, index, bytes| {
                assert_eq!(
                    source.chunk(manifest.chunks()[index].sha256)?.unwrap(),
                    bytes
                );
                seen += 1;
                cancel.store(true, Ordering::Relaxed);
                Ok(())
            },
        )
        .err()
        .unwrap();
    assert!(error.to_string().contains("cancelled"), "{error}");
    assert_eq!(seen, 1);
    let charged = owner.readback_usage();
    assert_eq!(charged.attempts, 1);
    assert_eq!(charged.reserved_bytes, plan.transport.payload_bytes);
    assert_eq!(charged.completed, 0);
    cancel.store(false, Ordering::Relaxed);
    assert!(owner
        .verify_complete(&source, pin, &expected.version)
        .is_err());
    let before = owner.member_usage();
    assert!(owner
        .fetch_member_parallel(&source, 1, pin, &expected.version, cached_peers())
        .is_err());
    assert_eq!(owner.member_usage(), before);
    assert_eq!(owner.readback_usage(), charged);
    assert_eq!(owner.deadline(), deadline);
}

#[test]
fn complete_strong_original_deadline_expires_after_actual_progress_without_renewal() {
    let (_directory, source, snapshot) = fixture();
    let capture_deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&source, &snapshot, capture_deadline);
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let pin = plan.commitment();
    let deadline = Instant::now() + Duration::from_secs(2);
    let mut owner = CellBep52ReleaseContentSessionV3::new(
        [219; 32],
        &plan,
        pin,
        &expected.version,
        limits(&plan, deadline, 2),
    )
    .unwrap();
    let mut actual = 0;
    assert!(owner
        .verify_complete_observed(
            &source,
            pin,
            &expected.version,
            &mut |manifest, index, bytes| {
                assert_eq!(bytes.len(), manifest.chunks()[index].size as usize);
                actual += 1;
                let remaining = deadline.saturating_duration_since(Instant::now());
                assert!(remaining <= Duration::from_secs(2));
                thread::sleep(remaining + Duration::from_millis(2));
                Ok(())
            }
        )
        .is_err());
    assert_eq!(actual, 1);
    let charged = owner.readback_usage();
    assert_eq!(charged.attempts, 1);
    assert_eq!(charged.completed, 0);
    assert!(owner
        .verify_complete(&source, pin, &expected.version)
        .is_err());
    assert!(owner
        .fetch_member_parallel(&source, 0, pin, &expected.version, cached_peers())
        .is_err());
    assert_eq!(owner.readback_usage(), charged);
    assert_eq!(
        owner.member_usage(),
        CellBep52ReleaseContentMemberUsageV3::default()
    );
    assert_eq!(owner.deadline(), deadline);
}

#[test]
fn complete_strong_real_refused_peer_remains_refused_for_another_member() {
    let (directory, source, snapshot) = fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&source, &snapshot, deadline);
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let pin = plan.commitment();
    let mut reservation = limits(&plan, deadline, 1);
    reservation.max_member_scan_bytes = 16 * plan.transport.payload_bytes;
    reservation.max_member_scan_chunks = 16 * plan.transport.chunks;
    let mut owner = CellBep52ReleaseContentSessionV3::new(
        [220; 32],
        &plan,
        pin,
        &expected.version,
        reservation,
    )
    .unwrap();
    owner
        .fetch_member_parallel(&source, 0, pin, &expected.version, cached_peers())
        .unwrap();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    listener.set_nonblocking(true).unwrap();
    let address = listener.local_addr().unwrap();
    let worker = thread::spawn(move || -> CellResultV1<()> {
        let mut stream = accept_until(&listener, deadline)?;
        stream.set_read_timeout(Some(Duration::from_secs(5)))?;
        stream.set_write_timeout(Some(Duration::from_secs(5)))?;
        let mut handshake = [0; 68];
        stream.read_exact(&mut handshake)?;
        assert_eq!(handshake[0], 19);
        stream.write_all(&[0; 68])?;
        stream.shutdown(Shutdown::Write)?;
        // Drain this bounded client's already-sent setup bytes. Closing with
        // unread input could reset the connection before the refusal arrives.
        let mut tail = [0; 1024];
        let mut drained = 0;
        loop {
            let read = stream.read(&mut tail)?;
            if read == 0 {
                break;
            }
            drained += read;
            require(drained <= 4096, "V3 test bounded refused-peer setup")?;
        }
        Ok(())
    });
    let empty = CellStoreV1::open(
        &directory.path().join("refused-across-members.sqlite"),
        config(),
    )
    .unwrap();
    let result = owner.fetch_member_parallel(&empty, 0, pin, &expected.version, peers(&[address]));
    worker.join().unwrap().unwrap();
    assert!(result.is_err());
    assert_eq!(owner.usage().connection_attempts, 1);
    assert_eq!(owner.usage().refused_connections, 1);
    assert_eq!(owner.refusals()[0].0, address);
    assert!(owner.usage().received_bytes >= 68);
    let before = owner.usage().clone();
    assert!(owner
        .fetch_member_parallel(&empty, 1, pin, &expected.version, peers(&[address]))
        .is_err());
    assert_eq!(owner.usage(), &before);
    assert_eq!(owner.member_usage().attempts, 3);
    assert_eq!(owner.member_usage().completed, 1);
}

#[cfg(target_os = "linux")]
#[test]
fn complete_strong_late_sealed_checkpoints_refuse_pair_and_keep_original_cancel_latched() {
    use crate::cell::{CellResidencyConfigV1, CellResidencyV1, CellSealedLoaderLimitsV1};

    let (_directory, source, snapshot) = fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&source, &snapshot, deadline);
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let pin = plan.commitment();
    // Existing resident/sealer ownership prepares both real immutable objects;
    // V3 does not create snapshots or acquire a new preparation allowance.
    let preparation_cancel = AtomicBool::new(false);
    let mut pool = CellResidencyV1::new(CellResidencyConfigV1 {
        max_resident_bytes: 1 << 20,
        max_resident_closures: 2,
        max_chunk_references: 32,
    })
    .unwrap();
    pool.prepare_cached(
        &source,
        plan.content.version().model().closure(),
        &model,
        deadline,
        &preparation_cancel,
    )
    .unwrap();
    pool.prepare_cached(
        &source,
        plan.content.version().environment(),
        &environment,
        deadline,
        &preparation_cancel,
    )
    .unwrap();
    let sealed_limits = CellSealedLoaderLimitsV1 {
        max_snapshot_bytes: 1 << 20,
        max_files: 16,
    };
    let model_bundle = pool
        .seal_declared_loader(&model, sealed_limits, deadline, &preparation_cancel)
        .unwrap();
    let environment_bundle = pool
        .seal_declared_loader(&environment, sealed_limits, deadline, &preparation_cancel)
        .unwrap();

    // Two independent fault cases: the boundary after the environment's last
    // checked file, and the final checkpoint before returning the typed pair.
    // Establish each case's unchanged positive execution first.
    for final_pair_boundary in [false, true] {
        let mut owner = CellBep52ReleaseContentSessionV3::new(
            [221 + u8::from(final_pair_boundary); 32],
            &plan,
            pin,
            &expected.version,
            limits(&plan, deadline, 1),
        )
        .unwrap();
        let readback = owner
            .verify_complete(&source, pin, &expected.version)
            .unwrap();
        owner
            .verify_sealed_version(
                &readback,
                &model_bundle,
                &environment_bundle,
                pin,
                &expected.version,
            )
            .unwrap();
        let mut positive_checkpoints = 0;
        plan.content
            .verify_sealed_version_controlled(
                &model_bundle,
                &environment_bundle,
                &expected.version,
                plan.content.commitment(),
                deadline,
                &mut || {
                    positive_checkpoints += 1;
                    owner.transport.session.check(deadline)
                },
            )
            .unwrap();
        let target = if final_pair_boundary {
            positive_checkpoints
        } else {
            positive_checkpoints - 1
        };
        assert!(target > model_bundle.file_count() + environment_bundle.file_count());
        let cancelled = owner.cancellation_handle();
        let mut checkpoints = 0;
        let mut actual_bytes_before_signal = 0u64;
        let error = plan
            .content
            .verify_sealed_version_controlled(
                &model_bundle,
                &environment_bundle,
                &expected.version,
                plan.content.commitment(),
                deadline,
                &mut || {
                    checkpoints += 1;
                    if checkpoints == target {
                        // This witness reads the exact two immutable objects,
                        // after their real per-file checks on this path. It is
                        // not an empty callback count or a sleep-based signal.
                        for bundle in [&model_bundle, &environment_bundle] {
                            for declared in bundle.closure().files() {
                                let mut reader = bundle.file(&declared.path, declared.role)?;
                                let mut actual = Vec::new();
                                reader.read_to_end(&mut actual)?;
                                let mut independent = Sha512::new();
                                independent.update(b"TRNM/Cell/PayloadContent/v2\0");
                                independent.update((actual.len() as u64).to_be_bytes());
                                independent.update(&actual);
                                assert_eq!(
                                    <[u8; 64]>::from(independent.finalize()),
                                    plan.content.file(declared.manifest)?.payload_sha512()
                                );
                                actual_bytes_before_signal += actual.len() as u64;
                            }
                        }
                        cancelled.store(true, Ordering::Relaxed);
                    }
                    // This is the production V3 guard adapter, retaining its
                    // original engine and irreversible cancellation latch.
                    owner.transport.session.check(deadline)
                },
            )
            .err()
            .unwrap();
        assert!(error.to_string().contains("cancelled"), "{error}");
        assert_eq!(checkpoints, target);
        assert_eq!(actual_bytes_before_signal, plan.transport.payload_bytes);
        let charged = owner.readback_usage();
        cancelled.store(false, Ordering::Relaxed);
        let continued = owner
            .verify_sealed_version(
                &readback,
                &model_bundle,
                &environment_bundle,
                pin,
                &expected.version,
            )
            .err()
            .unwrap();
        assert!(continued.to_string().contains("cancelled"), "{continued}");
        assert_eq!(owner.readback_usage(), charged);
        assert_eq!(
            owner.member_usage(),
            CellBep52ReleaseContentMemberUsageV3::default()
        );
        assert_eq!(owner.deadline(), deadline);
    }
}
