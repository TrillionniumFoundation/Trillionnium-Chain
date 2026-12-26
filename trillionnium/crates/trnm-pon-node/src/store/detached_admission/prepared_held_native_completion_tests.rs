//! Direct control for the existing single-use prepared-held continuation.
//! This small fixture exercises its CPU-token forwarding; it does not claim
//! to cross the large-State capacity threshold or qualify that path's latency.
use super::*;

#[test]
fn native_completion_priority_prepared_held_requires_complete_output() {
    for authenticated in [false, true] {
        let directory = tempfile::tempdir().unwrap();
        let settings = Settings::development(Some(1)).unwrap();
        let mut node = open(directory.path(), &settings, authenticated);
        let candidate = packet(&node, settings.genesis(), 1, 1, 1001, 0);
        let invalid = wrong_root(candidate.clone());
        let original = crate::ingress::public_v3::ServiceMutationCpuDomain::standalone();
        let mut promotions = Vec::new();
        for (index, packet) in [invalid, candidate.clone(), candidate.clone()]
            .into_iter()
            .enumerate()
        {
            let operation = original.begin().unwrap();
            operation
                .bind_history_request(Instant::now() + std::time::Duration::from_secs(2))
                .unwrap();
            // W1 and parent checks run in this same measured operation. The
            // private fixture retains the actual same owner and parent epoch.
            let prepared = held_parent_fixture(&node, &packet);
            let progress = |_| operation.checkpoint();
            let control = ExecutionControl::new(&progress, operation.worker_accounting());
            let checkpoint = operation.checkpoint_handle();
            let result = node.admit_held_prepared(prepared, 1000, &control, Some(&checkpoint));
            promotions.push(original.observe_completion_work().unwrap().live_completions);
            let receipt = operation.finish();
            assert!(!receipt.accounting_unavailable);
            assert!(receipt.total_cpu_ns.unwrap() > 0);
            assert_eq!(receipt.started_workers, receipt.finished_workers);
            assert_eq!(receipt.started_workers, receipt.known_workers);
            if index == 0 {
                assert!(
                    matches!(&result, Err(error) if error.to_string() == "ROOT"
                        && !error.requires_owner_stop()),
                    "prepared-held native output rejection changed: {result:?}"
                );
                assert!(node.packet(packet.id().unwrap()).is_err());
            } else {
                assert_eq!(result.unwrap(), candidate.id().unwrap());
            }
        }
        assert_eq!(promotions, vec![0, 1, 0]);
        let observed = original.observe_completion_work().unwrap();
        assert_eq!(
            (observed.retained_identities, observed.live_completions),
            (1, 0)
        );
        let flow = original.observe_actual_flow().unwrap().unwrap();
        assert!(flow.balance_identity_verified);
        assert_eq!(flow.booked_reservation_ns, 0);
    }
}

// The original completed-native rejection tests previously also exercised an
// experimental delayed-body provenance marker, which current code intentionally
// does not expose. Keep the actual root/receipt mismatch and error/owner
// boundaries using current held/detached admission without restoring that marker.
fn current_receipts_mismatch(mut candidate: Packet) -> Packet {
    candidate.header.receipts[0] ^= 1;
    let (a, b) = maintenance();
    let prover = pon_work::PreparedTask::new(&a, &b).unwrap();
    for nonce in 0..4096 {
        candidate.header.nonce = nonce;
        candidate.proof = prover.prove(candidate.header.challenge()).unwrap();
        if WorkCheckedPacket::verify(candidate.clone()).is_ok() {
            return candidate;
        }
    }
    panic!("bounded original real W1 search exhausted");
}

#[test]
fn current_held_and_detached_native_output_mismatches_keep_errors_and_state() {
    for authenticated in [false, true] {
        let directory = tempfile::tempdir().unwrap();
        let settings = Settings::development(Some(1)).unwrap();
        let mut node = open(directory.path(), &settings, authenticated);
        let valid = packet(&node, settings.genesis(), 1, 4, 1001, 0);
        let before = node.read_active().unwrap();
        for invalid in [
            wrong_root(valid.clone()),
            current_receipts_mismatch(valid.clone()),
        ] {
            let held = node
                .admit_work_checked(WorkCheckedPacket::verify(invalid.clone()).unwrap(), 1000)
                .err()
                .unwrap();
            assert_eq!(held.to_string(), "ROOT");
            assert!(!held.requires_owner_stop());
            let detached = prepared(&node, &invalid)
                .execute(&ExecutionControl::new(&|_| Ok(()), &()))
                .err()
                .unwrap();
            assert_eq!(detached.to_string(), "ROOT");
            assert!(!detached.requires_owner_stop());
            assert_eq!(node.read_active().unwrap(), before);
            assert!(node.packet(invalid.id().unwrap()).is_err());
        }
        let id = valid.id().unwrap();
        assert_eq!(
            node.admit_work_checked(WorkCheckedPacket::verify(valid).unwrap(), 1000)
                .unwrap(),
            id
        );
        assert_eq!(node.packet(id).unwrap().id().unwrap(), id);
    }
}

#[test]
fn current_partial_cancel_deadline_and_corrupt_parent_keep_no_result_or_commit() {
    for authenticated in [false, true] {
        let directory = tempfile::tempdir().unwrap();
        let settings = Settings::development(Some(1)).unwrap();
        let mut node = open(directory.path(), &settings, authenticated);
        let valid = packet(&node, settings.genesis(), 1, 4, 1001, 0);
        let invalid = wrong_root(valid.clone());
        let before = node.read_active().unwrap();
        for code in [
            crate::ErrorCode::PublicRequestCancelled,
            crate::ErrorCode::PublicRequestDeadline,
        ] {
            for final_boundary in [false, true] {
                let calls = AtomicUsize::new(0);
                let error = prepared(&node, &invalid)
                    .execute(&ExecutionControl::new(
                        &|point| {
                            let refuse = if final_boundary {
                                matches!(point, ExecutionProgress::BeforeOutput)
                            } else {
                                matches!(point, ExecutionProgress::BeforeApply { .. })
                            };
                            if refuse {
                                calls.fetch_add(1, Ordering::Relaxed);
                                Err(Error::new(code))
                            } else {
                                Ok(())
                            }
                        },
                        &(),
                    ))
                    .err()
                    .unwrap();
                assert!(calls.load(Ordering::Relaxed) > 0 && error.is(code));
                assert!(!error.requires_owner_stop());
                assert_eq!(node.read_active().unwrap(), before);
                assert!(node.packet(invalid.id().unwrap()).is_err());
                assert!(node.packet(valid.id().unwrap()).is_err());
                // Each failed private preparation releases the actual lease.
                drop(node.reserve_detached_execution().unwrap());
            }
        }
        let mut artifact = prepared(&node, &invalid);
        artifact.prior.insert(
            "native-root-refusal-corruption".into(),
            serde_json::json!(true),
        );
        let error = artifact
            .execute(&ExecutionControl::new(&|_| Ok(()), &()))
            .err()
            .unwrap();
        assert!(error.requires_owner_stop());
        assert_eq!(node.read_active().unwrap(), before);
        assert!(node.packet(invalid.id().unwrap()).is_err());
        assert!(node.packet(valid.id().unwrap()).is_err());
        drop(node.reserve_detached_execution().unwrap());
        let id = valid.id().unwrap();
        assert_eq!(
            node.admit_work_checked(WorkCheckedPacket::verify(valid).unwrap(), 1000)
                .unwrap(),
            id
        );
        assert_eq!(node.packet(id).unwrap().id().unwrap(), id);
    }
}
