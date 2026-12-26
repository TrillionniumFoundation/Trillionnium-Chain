use super::*;
use trnm_mvcc_fee::pon_executor::{ExecutionControl, ExecutionProgress};

#[test]
fn actual_admission_observation_keeps_callback_sequence_and_cancellation_rollback() {
    let (_source_directory, settings, _source, packet, clock) = fixture();
    let id = packet.id().unwrap();
    for cancel_at in [
        None,
        Some(ExecutionProgress::PersistenceDelta { index: 0 }),
        Some(ExecutionProgress::BeforeDurableCommit),
    ] {
        let mut original_sequence = None;
        for observed in [false, true] {
            let directory = tempfile::tempdir().unwrap();
            let mut node = Node::open(directory.path(), settings.clone(), 2).unwrap();
            let original_active = node.read_active().unwrap();
            let record = NativeAttribution::new(Instant::now());
            let domain = public_v3::ServiceMutationCpuDomain::standalone();
            let operation = domain.begin().unwrap();
            operation
                .bind_history_request(Instant::now() + Duration::from_secs(10))
                .unwrap();
            if observed {
                operation.bind_history_attribution(&record);
            }
            let checkpoint = operation.checkpoint_handle();
            let sequence = Mutex::new(Vec::new());
            let resource_calls = AtomicUsize::new(0);
            let progress = |point| {
                sequence.lock().unwrap().push(point);
                if cancel_at == Some(point) {
                    return Err("PUBLIC_REQUEST_CANCELLED".into());
                }
                checkpoint.history_checkpoint(false, &|| {
                    resource_calls.fetch_add(1, Ordering::SeqCst);
                    Ok(())
                })
            };
            let control = ExecutionControl::new(&progress, operation.worker_accounting());
            let checked = WorkCheckedPacket::verify(packet.clone()).unwrap();
            let result = node.admit_work_checked_with_completion(
                checked,
                clock,
                &control,
                Some(&checkpoint),
            );
            let outcome = result.as_ref().copied().map_err(ToString::to_string);
            if cancel_at.is_some() {
                assert!(result
                    .unwrap_err()
                    .is(crate::ErrorCode::PublicRequestCancelled));
                assert!(node.packet(id).is_err());
                assert_eq!(node.read_active().unwrap(), original_active);
            } else {
                assert_eq!(result.unwrap(), id);
                assert_eq!(node.packet(id).unwrap().id().unwrap(), id);
            }
            let calls = sequence.into_inner().unwrap();
            let calls_and_outcome = (calls, resource_calls.load(Ordering::SeqCst), outcome);
            if let Some(expected) = &original_sequence {
                assert_eq!(&calls_and_outcome, expected, "{cancel_at:?}");
            } else {
                original_sequence = Some(calls_and_outcome);
            }
            let (snapshot, failures) = record.snapshot();
            assert_eq!(failures, 0);
            if observed {
                let rows = snapshot.unwrap().admission_persistence.unwrap().substeps;
                assert_eq!(rows.len(), if cancel_at.is_some() { 2 } else { 4 });
                assert_eq!(rows[0].span.accepted, Some(true));
                assert_eq!(rows[1].span.accepted, Some(cancel_at.is_none()));
                if cancel_at.is_some() {
                    assert_eq!(rows[1].span.error_code, Some("PUBLIC_REQUEST_CANCELLED"));
                    assert_eq!(rows[1].error_source, Some("native"));
                }
                for row in &rows {
                    assert!(row.entered && row.returned && !row.span.unwound);
                }
            } else {
                assert!(snapshot.is_none());
            }
            let receipt = operation.finish();
            assert!(!receipt.accounting_unavailable);
            assert_eq!(domain.observe().unwrap().in_flight, 0);
            assert!(
                domain
                    .observe_actual_flow()
                    .unwrap()
                    .unwrap()
                    .balance_identity_verified
            );
            drop(node);
            let reopened = Node::open(directory.path(), settings.clone(), 2).unwrap();
            assert_eq!(reopened.packet(id).is_ok(), cancel_at.is_none());
            if cancel_at.is_some() {
                assert_eq!(reopened.read_active().unwrap(), original_active);
            } else {
                // The original opener recovers the best durably admitted block.
                assert_eq!(reopened.read_active().unwrap().0, id);
            }
        }
    }
}

#[test]
fn actual_admission_unwind_remains_rollback_and_never_reports_commit_success() {
    let (_source_directory, _settings, mut node, packet, clock) = fixture();
    let id = packet.id().unwrap();
    let original_active = node.read_active().unwrap();
    let record = NativeAttribution::new(Instant::now());
    let domain = public_v3::ServiceMutationCpuDomain::standalone();
    let operation = domain.begin().unwrap();
    operation
        .bind_history_request(Instant::now() + Duration::from_secs(10))
        .unwrap();
    operation.bind_history_attribution(&record);
    let checkpoint = operation.checkpoint_handle();
    let progress = |point| {
        assert!(
            !matches!(point, ExecutionProgress::PersistenceDelta { index: 0 }),
            "original control unwound"
        );
        checkpoint.checkpoint()
    };
    let control = ExecutionControl::new(&progress, operation.worker_accounting());
    let checked = WorkCheckedPacket::verify(packet).unwrap();
    let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        node.admit_work_checked_with_completion(checked, clock, &control, Some(&checkpoint))
    }));
    assert!(result.is_err());
    assert!(node.packet(id).is_err());
    assert_eq!(node.read_active().unwrap(), original_active);
    let (snapshot, failures) = record.snapshot();
    assert_eq!(failures, 0);
    let rows = snapshot.unwrap().admission_persistence.unwrap().substeps;
    assert_eq!(rows.len(), 2);
    assert_eq!(rows[0].span.accepted, Some(true));
    assert!(!rows[1].returned && rows[1].span.unwound);
    assert_eq!(rows[1].span.accepted, None);
    assert!(!operation.finish().accounting_unavailable);
}
