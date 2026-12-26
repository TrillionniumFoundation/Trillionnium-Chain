mod common;
mod progress;

use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_types::Digest32;
use common::*;
use std::{
    fs::{self, File},
    sync::atomic::Ordering,
    thread,
    time::{Duration, Instant},
};
#[cfg(target_os = "linux")]
use std::{net::TcpListener, sync::atomic::AtomicBool};
#[cfg(target_os = "linux")]
use trnm_data_availability::cell::*;
use trnm_hepta_selected_cell_source_v1::*;

fn fixture(cells: &Cells) -> (HeptaFixture, Published) {
    let mut hepta = HeptaFixture::new(None);
    let published = hepta.publish("selected-cell-descriptor", &cells.descriptor());
    (hepta, published)
}

#[test]
fn descriptor_is_exact_bounded_and_canonical() {
    let cells = Cells::new(false, 0);
    let descriptor = HeptaSelectedCellSourceDescriptorV1::from_plan(&cells.plan).unwrap();
    let bytes = descriptor.encode();
    assert_eq!(bytes.len(), DESCRIPTOR_BYTES_V1);
    assert_eq!(
        HeptaSelectedCellSourceDescriptorV1::decode(&bytes).unwrap(),
        descriptor
    );
    let mut cases = vec![
        bytes[..bytes.len() - 1].to_vec(),
        [bytes.clone(), vec![0]].concat(),
    ];
    let mut unknown_namespace = bytes.clone();
    unknown_namespace[0] ^= 1;
    cases.push(unknown_namespace);
    let mut unknown_digest_mapping = bytes.clone();
    unknown_digest_mapping[35] ^= 1;
    cases.push(unknown_digest_mapping);
    let mut invalid_count = bytes;
    let length = invalid_count.len();
    invalid_count[length - 2..].fill(0);
    cases.push(invalid_count);
    for invalid in cases {
        assert!(HeptaSelectedCellSourceDescriptorV1::decode(&invalid).is_err());
    }
}

#[test]
fn artifact_current_model_and_environment_generations_are_independent_but_each_bound() {
    let cells = Cells::new(false, 0);
    let mut hepta = HeptaFixture::new(None);
    hepta.publish("unrelated-generation-one", b"first unrelated artifact");
    hepta.publish("unrelated-generation-two", b"second unrelated artifact");
    let published = hepta.publish_generation(
        "selected-generation-seven",
        &cells.descriptor(),
        ArtifactKind::ExternalAdapter,
        selected_cell_source_compatibility_v1(),
        7,
    );
    assert_eq!(published.selection.artifact_generation.get(), 7);
    assert_eq!(published.head.witness.generation.get(), 3);
    assert_eq!(cells.model.selected_generation, 2);
    assert_eq!(cells.environment.selected_generation, 1);
    let mut owner = cells.owner([20; 32], 32, 1);
    hepta.admit(&mut owner, &published).unwrap();
    owner.verify_complete(&cells.store).unwrap();
    let mut altered = cells.descriptor();
    let model_generation_offset = DESCRIPTOR_BYTES_V1 - 18;
    altered[model_generation_offset..model_generation_offset + 8]
        .copy_from_slice(&3u64.to_be_bytes());
    // This new source artifact and its actual byte digest are legitimately
    // signed. Only the claimed Cell generation disagrees with its actual plan.
    let incompatible = hepta.publish_generation(
        "wrong-cell-generation",
        &altered,
        ArtifactKind::ExternalAdapter,
        selected_cell_source_compatibility_v1(),
        7,
    );
    let mut rejected = cells.owner([20; 32], 32, 1);
    assert!(matches!(
        hepta.admit(&mut rejected, &incompatible),
        Err(SelectedCellSourceErrorV1::Descriptor(
            "selected full model/environment plan mismatch"
        ))
    ));
    assert_eq!(rejected.source_usage().current_queries, 3);
    assert!(rejected.transport_usage().is_none());
}

#[test]
fn genuine_old_artifact_kind_or_profile_is_not_reinterpreted() {
    let cells = Cells::new(false, 0);
    for (kind, compatibility) in [
        (ArtifactKind::Model, selected_cell_source_compatibility_v1()),
        (
            ArtifactKind::ExternalAdapter,
            Digest32::of_bytes(b"old-profile"),
        ),
    ] {
        let mut hepta = HeptaFixture::new(None);
        let published = hepta.publish_kind("old-payload", &cells.descriptor(), kind, compatibility);
        let mut owner = cells.owner([1; 32], 32, 1);
        assert!(matches!(
            hepta.admit(&mut owner, &published),
            Err(SelectedCellSourceErrorV1::Descriptor(_))
        ));
        assert_eq!(owner.source_usage().current_queries, 0);
        assert!(owner.is_closed());
        assert!(owner.transport_usage().is_none());
    }
}

#[test]
fn raw_selected_descriptor_bytes_are_checked_by_actual_hepta_loader() {
    let cells = Cells::new(false, 0);
    let (hepta, published) = fixture(&cells);
    let mut baseline = cells.owner([2; 32], 32, 1);
    hepta.admit(&mut baseline, &published).unwrap();
    baseline.verify_complete(&cells.store).unwrap();
    let mut changed = cells.descriptor();
    changed[100] ^= 1;
    let substitute = cells.directory.path().join("substitute.descriptor");
    fs::write(&substitute, changed).unwrap();
    let mut owner = cells.owner([2; 32], 32, 1);
    let error = owner
        .admit_source(
            hepta.config(&published),
            published.selection.clone(),
            File::open(&published.snapshot).unwrap(),
            File::open(substitute).unwrap(),
        )
        .unwrap_err();
    assert!(
        matches!(
            error,
            SelectedCellSourceErrorV1::Source {
                stage: "actual selected descriptor bytes",
                ..
            }
        ),
        "{error}"
    );
    assert_eq!(owner.source_usage().current_queries, 2);
    assert!(owner.is_closed());
    assert!(owner.transport_usage().is_none());
}

fn assert_root_substitution_refused(environment: bool) {
    let cells = Cells::new(false, 0);
    let (hepta, published) = fixture(&cells);
    let mut baseline = cells.owner([3; 32], 32, 1);
    hepta.admit(&mut baseline, &published).unwrap();
    baseline.verify_complete(&cells.store).unwrap();
    let changed = altered_content_plan(&cells, environment);
    assert_ne!(
        changed.content().commitment(),
        cells.plan.content().commitment()
    );
    assert_eq!(
        changed.transport().commitment(),
        cells.plan.transport().commitment()
    );
    let mut owner = SelectedCellSourceOwnerV1::new(
        [3; 32],
        &changed,
        &cells.expected(),
        cells.limits(1),
        SelectedCellSourceLimitsV1::new(32).unwrap(),
    )
    .unwrap();
    let error = hepta.admit(&mut owner, &published).unwrap_err();
    assert!(matches!(
        error,
        SelectedCellSourceErrorV1::Descriptor("selected full model/environment plan mismatch")
    ));
    assert_eq!(owner.source_usage().current_queries, 3);
    // There was never a V3 session or a cache/peer argument at this boundary.
    assert!(owner.transport_usage().is_none());
    assert!(owner.is_closed());
}
#[test]
fn independently_changed_model_content_root_is_refused_before_v3_creation() {
    assert_root_substitution_refused(false);
}
#[test]
fn independently_changed_environment_content_root_is_refused_before_v3_creation() {
    assert_root_substitution_refused(true);
}

#[test]
fn selection_signature_failure_has_no_fresh_owner_fallback() {
    let cells = Cells::new(false, 0);
    let (hepta, mut published) = fixture(&cells);
    let mut baseline = cells.owner([4; 32], 32, 1);
    hepta.admit(&mut baseline, &published).unwrap();
    published.selection.signature[0] ^= 1;
    let mut owner = cells.owner([4; 32], 32, 1);
    let error = hepta.admit(&mut owner, &published).unwrap_err();
    assert!(error.to_string().contains("InvalidSignature"), "{error}");
    assert_eq!(owner.source_usage().current_queries, 2);
    published.selection.signature[0] ^= 1;
    assert!(matches!(
        hepta.admit(&mut owner, &published),
        Err(SelectedCellSourceErrorV1::Closed)
    ));
    assert_eq!(owner.source_usage().current_queries, 2);
}

#[test]
fn first_open_failure_is_charged_and_restoring_store_does_not_reset_admission() {
    let cells = Cells::new(false, 0);
    let (hepta, published) = fixture(&cells);
    let registries = hepta.directory.path().join("registries");
    let hidden = hepta.directory.path().join("hidden-registries");
    fs::rename(&registries, &hidden).unwrap();
    let mut owner = cells.owner([5; 32], 32, 1);
    assert!(hepta.admit(&mut owner, &published).is_err());
    assert_eq!(owner.source_usage().current_queries, 1);
    assert_eq!(owner.source_usage().failed_queries, 1);
    fs::rename(hidden, registries).unwrap();
    assert!(matches!(
        hepta.admit(&mut owner, &published),
        Err(SelectedCellSourceErrorV1::Closed)
    ));
    assert_eq!(owner.source_usage().current_queries, 1);
    assert!(owner.transport_usage().is_none());
}

#[test]
fn real_current_snapshot_failure_closes_original_consumer_even_after_repair() {
    let cells = Cells::new(false, 0);
    let (hepta, published) = fixture(&cells);
    let mut owner = cells.owner([6; 32], 32, 2);
    hepta.admit(&mut owner, &published).unwrap();
    owner.verify_complete(&cells.store).unwrap();
    let cancel = owner.cancellation_handle().unwrap();
    let registries = hepta.directory.path().join("registries");
    let hidden = hepta.directory.path().join("hidden-registries");
    fs::rename(&registries, &hidden).unwrap();
    assert!(owner.verify_complete(&cells.store).is_err());
    let charged = owner.source_usage();
    let readback = owner.readback_usage().unwrap();
    assert_eq!(charged.current_queries, 6);
    assert_eq!(charged.failed_queries, 1);
    assert_eq!(readback.attempts, 1);
    assert!(cancel.load(Ordering::Acquire));
    fs::rename(hidden, registries).unwrap();
    cancel.store(false, Ordering::Release);
    assert!(matches!(
        owner.verify_complete(&cells.store),
        Err(SelectedCellSourceErrorV1::Closed)
    ));
    assert_eq!(owner.source_usage(), charged);
    assert_eq!(owner.readback_usage().unwrap(), readback);
}

#[test]
fn legitimate_unrelated_register_head_advance_is_strictly_terminal() {
    let cells = Cells::new(false, 0);
    let (mut hepta, published) = fixture(&cells);
    let mut owner = cells.owner([7; 32], 32, 2);
    hepta.admit(&mut owner, &published).unwrap();
    owner.verify_complete(&cells.store).unwrap();
    let next = hepta.publish("unrelated-legitimate-artifact", b"unrelated bytes");
    assert_ne!(
        next.head.witness.head_digest,
        published.head.witness.head_digest
    );
    let current = hepta.owner.current_registry_view(now()).unwrap();
    assert!(
        current
            .registry()
            .is_eligible(&published.manifest.artifact_id)
    );
    let error = owner.verify_complete(&cells.store).err().unwrap();
    assert!(
        matches!(
            error,
            SelectedCellSourceErrorV1::Source {
                stage: "strict original CURRENT",
                ..
            }
        ),
        "{error}"
    );
    assert!(owner.is_closed());
    assert_eq!(owner.readback_usage().unwrap().attempts, 1);
}

#[test]
fn real_scheduled_current_signer_revocation_is_not_an_artifact_withdrawal_claim() {
    let cells = Cells::new(false, 0);
    let revoked_at = now() + 3;
    let mut hepta = HeptaFixture::new(Some(revoked_at));
    let published = hepta.publish("revocable-head-key", &cells.descriptor());
    let mut owner = cells.owner([8; 32], 32, 2);
    hepta.admit(&mut owner, &published).unwrap();
    owner.verify_complete(&cells.store).unwrap();
    assert!(
        now() < revoked_at,
        "positive run must precede actual revocation"
    );
    let wait_deadline = Instant::now() + Duration::from_secs(5);
    while now() < revoked_at {
        assert!(Instant::now() < wait_deadline);
        thread::sleep(Duration::from_millis(10));
    }
    let error = owner.verify_complete(&cells.store).err().unwrap();
    assert!(error.to_string().contains("SignerRevoked"), "{error}");
    let charged = owner.source_usage();
    let cancel = owner.cancellation_handle().unwrap();
    cancel.store(false, Ordering::Release);
    assert!(matches!(
        owner.verify_complete(&cells.store),
        Err(SelectedCellSourceErrorV1::Closed)
    ));
    assert_eq!(owner.source_usage(), charged);
}

#[test]
fn full_cache_retries_spend_one_source_ledger_and_one_v3_readback_budget() {
    let cells = Cells::new(false, 0);
    let (hepta, published) = fixture(&cells);
    let mut owner = cells.owner([9; 32], 7, 2);
    hepta.admit(&mut owner, &published).unwrap();
    owner.verify_complete(&cells.store).unwrap();
    owner.verify_complete(&cells.store).unwrap();
    let before = owner.readback_usage().unwrap();
    assert_eq!(before.attempts, 2);
    assert_eq!(
        before.reserved_bytes,
        2 * cells.plan.transport().payload_bytes()
    );
    // A broken store is deliberately present when the exhausted entry is made.
    // Budget refusal must precede another real CURRENT access.
    fs::rename(
        hepta.directory.path().join("registries"),
        hepta.directory.path().join("hidden-registries"),
    )
    .unwrap();
    assert!(matches!(
        owner.verify_complete(&cells.store),
        Err(SelectedCellSourceErrorV1::CurrentQueryBudget)
    ));
    assert_eq!(owner.source_usage().current_queries, 7);
    assert_eq!(owner.source_usage().failed_queries, 0);
    assert_eq!(owner.readback_usage().unwrap(), before);
    assert_eq!(owner.deadline(), cells.deadline);
}

#[test]
fn all_cached_member_attempts_share_original_reservations_without_network_renewal() {
    let cells = Cells::new(false, 0);
    let (hepta, published) = fixture(&cells);
    let mut limits = cells.limits(1);
    limits.max_member_attempts = 9;
    limits.max_member_scan_bytes = 20 * cells.plan.transport().payload_bytes();
    limits.max_member_scan_chunks = 20 * cells.plan.transport().chunks();
    let mut owner = SelectedCellSourceOwnerV1::new(
        [19; 32],
        &cells.plan,
        &cells.expected(),
        limits,
        SelectedCellSourceLimitsV1::new(32).unwrap(),
    )
    .unwrap();
    hepta.admit(&mut owner, &published).unwrap();
    for _ in 0..9 {
        let report = owner
            .fetch_member_parallel(&cells.store, 0, peers(&[]))
            .unwrap();
        assert_eq!(report.fetch.downloaded_chunks, 0);
        assert!(report.fetch.cached_chunks > 0);
    }
    let charged = owner.member_usage().unwrap();
    assert_eq!(charged.attempts, 9);
    assert_eq!(charged.completed, 9);
    assert_eq!(
        charged.reserved_scan_bytes,
        18 * cells.plan.transport().bindings()[0].manifest().size()
    );
    assert!(
        owner
            .fetch_member_parallel(&cells.store, 0, peers(&[]))
            .is_err()
    );
    assert_eq!(owner.member_usage().unwrap(), charged);
    assert_eq!(owner.source_usage().current_queries, 23);
    let network = owner.transport_usage().unwrap();
    assert_eq!(network.connection_attempts, 0);
    assert_eq!(network.received_bytes, 0);
    assert_eq!(network.sent_bytes, 0);
    assert!(!owner.is_closed());
    assert_eq!(owner.deadline(), cells.deadline);
}

#[test]
fn post_query_budget_refusal_withholds_an_actual_completed_full_readback() {
    let cells = Cells::new(false, 0);
    let (hepta, published) = fixture(&cells);
    let mut baseline = cells.owner([10; 32], 32, 1);
    hepta.admit(&mut baseline, &published).unwrap();
    baseline.verify_complete(&cells.store).unwrap();
    let mut owner = cells.owner([10; 32], 4, 1);
    hepta.admit(&mut owner, &published).unwrap();
    assert!(matches!(
        owner.verify_complete(&cells.store),
        Err(SelectedCellSourceErrorV1::CurrentQueryBudget)
    ));
    assert_eq!(owner.source_usage().current_queries, 4);
    assert_eq!(owner.source_usage().returned_readbacks, 0);
    let actual = owner.readback_usage().unwrap();
    assert_eq!(actual.completed, 1);
    assert_eq!(actual.attempts, 1);
    assert_eq!(
        actual.reserved_bytes,
        cells.plan.transport().payload_bytes()
    );
    assert!(owner.is_closed());
}

#[test]
fn missing_environment_retry_keeps_original_v3_charge_and_repairs_only_bytes() {
    let cells = Cells::new(false, 0);
    let (hepta, published) = fixture(&cells);
    let partial = cells.empty_cache("partial.sqlite");
    let environment = cells.plan.content().version().environment().files()[0].manifest;
    for binding in cells.plan.transport().bindings() {
        if binding.manifest_id() != environment {
            copy_member(&cells.store, &partial, binding.manifest());
        }
    }
    let mut owner = cells.owner([11; 32], 32, 2);
    hepta.admit(&mut owner, &published).unwrap();
    assert!(owner.verify_complete(&partial).is_err());
    assert_eq!(owner.readback_usage().unwrap().attempts, 1);
    let missing = cells
        .plan
        .transport()
        .bindings()
        .iter()
        .find(|b| b.manifest_id() == environment)
        .unwrap();
    copy_member(&cells.store, &partial, missing.manifest());
    owner.verify_complete(&partial).unwrap();
    let actual = owner.readback_usage().unwrap();
    assert_eq!(actual.attempts, 2);
    assert_eq!(actual.completed, 1);
    assert_eq!(
        actual.reserved_bytes,
        2 * cells.plan.transport().payload_bytes()
    );
    assert!(owner.verify_complete(&partial).is_err());
    assert_eq!(owner.readback_usage().unwrap(), actual);
    assert_eq!(owner.source_usage().current_queries, 9);
    assert!(!owner.is_closed());
}

#[test]
fn observed_original_cancellation_cannot_be_cleared_to_revive_source_owner() {
    let cells = Cells::new(false, 0);
    let (hepta, published) = fixture(&cells);
    let mut owner = cells.owner([12; 32], 32, 2);
    hepta.admit(&mut owner, &published).unwrap();
    owner.verify_complete(&cells.store).unwrap();
    let cancelled = owner.cancellation_handle().unwrap();
    cancelled.store(true, Ordering::Release);
    assert!(matches!(
        owner.verify_complete(&cells.store),
        Err(SelectedCellSourceErrorV1::Cancelled)
    ));
    let charged = owner.source_usage();
    cancelled.store(false, Ordering::Release);
    assert!(matches!(
        owner.verify_complete(&cells.store),
        Err(SelectedCellSourceErrorV1::Closed)
    ));
    assert_eq!(owner.source_usage(), charged);
    assert_eq!(owner.readback_usage().unwrap().attempts, 1);
}

#[test]
fn original_absolute_deadline_is_frozen_before_first_current_io() {
    let cells = Cells::new(false, 0);
    let (hepta, published) = fixture(&cells);
    let mut limits = cells.limits(1);
    let deadline = Instant::now() + Duration::from_millis(30);
    limits.release.deadline = deadline;
    let mut owner = SelectedCellSourceOwnerV1::new(
        [13; 32],
        &cells.plan,
        &cells.expected(),
        limits,
        SelectedCellSourceLimitsV1::new(32).unwrap(),
    )
    .unwrap();
    assert_eq!(owner.deadline(), deadline);
    assert_eq!(owner.source_usage().current_queries, 0);
    thread::sleep(Duration::from_millis(40));
    assert!(matches!(
        hepta.admit(&mut owner, &published),
        Err(SelectedCellSourceErrorV1::Deadline)
    ));
    assert_eq!(owner.deadline(), deadline);
    assert_eq!(owner.source_usage().current_queries, 0);
    assert!(owner.transport_usage().is_none());
}

#[test]
fn authenticated_floor_rejects_rollback_and_restoration_does_not_reopen_instance() {
    let cells = Cells::new(false, 0);
    let (mut hepta, _first) = fixture(&cells);
    let heads = hepta.directory.path().join("heads");
    let old = directory_files(&heads);
    let second = hepta.publish("second-selected-descriptor", &cells.descriptor());
    let new: Vec<_> = directory_files(&heads)
        .into_iter()
        .filter(|p| !old.contains(p))
        .collect();
    assert!(!new.is_empty());
    let mut owner = cells.owner([14; 32], 32, 2);
    hepta.admit(&mut owner, &second).unwrap();
    owner.verify_complete(&cells.store).unwrap();
    let saved: Vec<_> = new
        .iter()
        .map(|p| (p.clone(), fs::read(p).unwrap()))
        .collect();
    for (path, _) in &saved {
        fs::remove_file(path).unwrap();
    }
    assert!(owner.verify_complete(&cells.store).is_err());
    let charged = owner.source_usage();
    for (path, bytes) in saved {
        fs::write(path, bytes).unwrap();
    }
    owner
        .cancellation_handle()
        .unwrap()
        .store(false, Ordering::Release);
    assert!(matches!(
        owner.verify_complete(&cells.store),
        Err(SelectedCellSourceErrorV1::Closed)
    ));
    assert_eq!(owner.source_usage(), charged);
}

#[test]
#[cfg(target_os = "linux")]
fn nine_real_tcp_members_reach_complete_readback_and_exact_sealed_fds() {
    let cells = Cells::new(false, 0);
    let (hepta, published) = fixture(&cells);
    let listeners: Vec<_> = (0..9)
        .map(|_| TcpListener::bind("127.0.0.1:0").unwrap())
        .collect();
    let addresses: Vec<_> = listeners.iter().map(|l| l.local_addr().unwrap()).collect();
    let plan = cells.plan.transport().clone();
    let model = cells.model.clone();
    let environment = cells.environment.clone();
    let limits = cells.limits(2).release;
    let source_path = cells.directory.path().join("source.sqlite");
    let worker = thread::spawn(move || -> CellResultV1<CellBep52PeerUsageV1> {
        let store = CellStoreV1::open_read_only(&source_path)?;
        let expected = CellVersionLoaderContextV1 {
            commitment: plan.version().commitment(),
            model: &model,
            environment: &environment,
        };
        let pin = plan.commitment();
        let mut seed = CellBep52ReleaseSessionV2::new([200; 32], &plan, pin, &expected, limits)?;
        for (index, listener) in listeners.iter().enumerate() {
            seed.serve_member(
                &store,
                index,
                pin,
                &expected,
                accept(listener, limits.deadline)?,
                *b"-HS0001-seed-0000001",
            )?;
        }
        Ok(seed.usage().clone())
    });
    let destination = cells.empty_cache("received.sqlite");
    let mut owner = cells.owner([15; 32], 64, 2);
    hepta.admit(&mut owner, &published).unwrap();
    assert_eq!(owner.source_usage().current_queries, 3);
    let mut downloaded = 0;
    for (index, address) in addresses.iter().enumerate() {
        let report = owner
            .fetch_member_parallel(&destination, index, peers(&[*address]))
            .unwrap();
        assert_eq!(report.fetch.downloaded_chunks, 1);
        assert_eq!(report.fetch.cached_chunks, 0);
        downloaded += report.fetch.downloaded_bytes;
        assert_eq!(owner.deadline(), cells.deadline);
    }
    let server_usage = worker.join().unwrap().unwrap();
    assert_eq!(downloaded, cells.plan.transport().payload_bytes());
    assert_eq!(server_usage.connection_attempts, 9);
    let transport = owner.transport_usage().unwrap();
    assert_eq!(transport.connection_attempts, 9);
    assert_eq!(transport.received_bytes, server_usage.sent_bytes);
    assert_eq!(transport.sent_bytes, server_usage.received_bytes);
    let readback = owner.verify_complete(&destination).unwrap();
    assert_eq!(
        readback.observation().raw_descriptor_digest(),
        published.manifest.content_digest
    );
    assert_eq!(
        readback.observation().plan_commitment(),
        cells.plan.commitment()
    );
    let resident = prepare_resident(&cells, &destination);
    let sealer_limits = CellSealedLoaderLimitsV1 {
        max_snapshot_bytes: 1 << 20,
        max_files: 16,
    };
    let cancelled = AtomicBool::new(false);
    let model = resident
        .seal_declared_loader(&cells.model, sealer_limits, cells.deadline, &cancelled)
        .unwrap();
    let environment = resident
        .seal_declared_loader(
            &cells.environment,
            sealer_limits,
            cells.deadline,
            &cancelled,
        )
        .unwrap();
    let pair = owner
        .verify_sealed_version(&readback, &model, &environment)
        .unwrap();
    assert_eq!(verify_exact_fds(&pair, &cells.plan), downloaded);
    assert_eq!(owner.source_usage().current_queries, 25);
    assert_eq!(owner.source_usage().returned_members, 9);
    assert_eq!(owner.source_usage().returned_readbacks, 1);
    assert_eq!(owner.source_usage().returned_sealed, 1);
    assert!(!owner.is_closed());
}

#[test]
#[cfg(target_os = "linux")]
fn same_public_operation_id_cannot_exchange_two_individually_valid_owner_readbacks() {
    let cells = Cells::new(false, 0);
    let (hepta, published) = fixture(&cells);
    let mut first = cells.owner([16; 32], 64, 1);
    let mut second = cells.owner([16; 32], 64, 1);
    hepta.admit(&mut first, &published).unwrap();
    hepta.admit(&mut second, &published).unwrap();
    let first_readback = first.verify_complete(&cells.store).unwrap();
    let second_readback = second.verify_complete(&cells.store).unwrap();
    assert_eq!(first_readback.observation(), second_readback.observation());
    let resident = prepare_resident(&cells, &cells.store);
    let limits = CellSealedLoaderLimitsV1 {
        max_snapshot_bytes: 1 << 20,
        max_files: 16,
    };
    let cancel = AtomicBool::new(false);
    let model = resident
        .seal_declared_loader(&cells.model, limits, cells.deadline, &cancel)
        .unwrap();
    let environment = resident
        .seal_declared_loader(&cells.environment, limits, cells.deadline, &cancel)
        .unwrap();
    let expected_bytes = cells.plan.transport().payload_bytes();
    assert_eq!(
        verify_exact_fds(
            &first
                .verify_sealed_version(&first_readback, &model, &environment)
                .unwrap(),
            &cells.plan
        ),
        expected_bytes
    );
    assert_eq!(
        verify_exact_fds(
            &second
                .verify_sealed_version(&second_readback, &model, &environment)
                .unwrap(),
            &cells.plan
        ),
        expected_bytes
    );
    assert!(matches!(
        first.verify_sealed_version(&second_readback, &model, &environment),
        Err(SelectedCellSourceErrorV1::ForeignReadback)
    ));
    assert!(matches!(
        second.verify_sealed_version(&first_readback, &model, &environment),
        Err(SelectedCellSourceErrorV1::ForeignReadback)
    ));
    assert_eq!(first.source_usage().current_queries, 7);
    assert_eq!(second.source_usage().current_queries, 7);
}

#[test]
#[cfg(target_os = "linux")]
fn other_environment_sealed_object_cannot_replace_exact_selected_pair() {
    let cells = Cells::new(false, 0);
    let other = Cells::new(false, 1);
    let (hepta, published) = fixture(&cells);
    let mut owner = cells.owner([17; 32], 64, 1);
    hepta.admit(&mut owner, &published).unwrap();
    let readback = owner.verify_complete(&cells.store).unwrap();
    let resident = prepare_resident(&cells, &cells.store);
    let other_resident = prepare_resident(&other, &other.store);
    let limits = CellSealedLoaderLimitsV1 {
        max_snapshot_bytes: 1 << 20,
        max_files: 16,
    };
    let cancel = AtomicBool::new(false);
    let model = resident
        .seal_declared_loader(&cells.model, limits, cells.deadline, &cancel)
        .unwrap();
    let environment = resident
        .seal_declared_loader(&cells.environment, limits, cells.deadline, &cancel)
        .unwrap();
    let substituted = other_resident
        .seal_declared_loader(&other.environment, limits, cells.deadline, &cancel)
        .unwrap();
    assert_eq!(
        verify_exact_fds(
            &owner
                .verify_sealed_version(&readback, &model, &environment)
                .unwrap(),
            &cells.plan
        ),
        cells.plan.transport().payload_bytes()
    );
    assert!(
        owner
            .verify_sealed_version(&readback, &model, &substituted)
            .is_err()
    );
    assert_eq!(owner.source_usage().returned_sealed, 1);
    assert_eq!(owner.source_usage().current_queries, 9);
}
