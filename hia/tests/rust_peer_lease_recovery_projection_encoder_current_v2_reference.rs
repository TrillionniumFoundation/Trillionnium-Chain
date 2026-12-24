fn projection_encoder_frame(pr: PayloadReplayRecoveryStatusProjectionV1) -> Vec<u8> {
    fn word(out: &mut Vec<u8>, w: u64) {
        out.extend_from_slice(&w.to_le_bytes());
    }
    let t = pr.target();
    let mut out = b"PLENC001".to_vec();
    out.extend_from_slice(&pr.namespace_digest());
    word(&mut out, t.record_index);
    out.extend_from_slice(&t.record_hash);
    out.extend_from_slice(&t.remote_id);
    word(&mut out, t.direction as u64);
    out.extend_from_slice(&t.session_id);
    word(&mut out, t.generation);
    word(&mut out, t.sequence);
    word(&mut out, t.frame_kind.into());
    word(&mut out, t.payload_len.into());
    out.extend_from_slice(&t.frame_fingerprint);
    match pr.status() {
        PayloadReplayRecoveryStatusV1::RecoverableHeadLag {
            payload_record_count,
            payload_head_count,
            retained_temporary_count,
        } => {
            word(&mut out, 1);
            word(&mut out, payload_record_count);
            word(&mut out, payload_head_count);
            word(&mut out, retained_temporary_count.into());
        }
        PayloadReplayRecoveryStatusV1::RecoverableResidualTemporaries {
            payload_record_count,
            retained_temporary_count,
        } => {
            word(&mut out, 2);
            word(&mut out, payload_record_count);
            word(&mut out, retained_temporary_count.into());
        }
        PayloadReplayRecoveryStatusV1::AdmittedUnacknowledged {
            payload_record_count,
            payload_head_hash,
        } => {
            word(&mut out, 3);
            word(&mut out, payload_record_count);
            out.extend_from_slice(&payload_head_hash);
        }
        PayloadReplayRecoveryStatusV1::CoreAcknowledged {
            payload_record_count,
            payload_head_hash,
            core_safety_revision,
            core_ack_digest,
            acknowledgement_hash,
        } => {
            word(&mut out, 4);
            word(&mut out, payload_record_count);
            out.extend_from_slice(&payload_head_hash);
            word(&mut out, core_safety_revision);
            out.extend_from_slice(&core_ack_digest);
            out.extend_from_slice(&acknowledgement_hash);
        }
    }
    out
}
#[test]
fn projection_encoder_current_reference() {
    let mut capture = b"PLENCREF1".to_vec();
    let mut record = |projection: PayloadReplayRecoveryStatusProjectionV1| {
        assert!(projection.candidate_only());
        assert!(!projection.production_activation());
        assert!(!projection.atomic_with_core());
        let encoded = projection.canonical_bytes();
        assert_eq!(
            PayloadReplayRecoveryStatusProjectionV1::from_canonical_bytes(&encoded).unwrap(),
            projection
        );
        let frame = projection_encoder_frame(projection);
        capture.extend_from_slice(&(frame.len() as u32).to_le_bytes());
        capture.extend_from_slice(&frame);
        capture.extend_from_slice(&(encoded.len() as u32).to_le_bytes());
        capture.extend_from_slice(&encoded);
    };
    for high in [false, true] {
        let t = if high {
            PayloadReplayRecoveryTargetV1::new(
                u64::MAX,
                [255; 32],
                [254; 32],
                PayloadReplayDirectionV1::Outbound,
                [253; 32],
                u64::MAX,
                u64::MAX,
                u8::MAX,
                8388608,
                [252; 32],
            )
            .unwrap()
        } else {
            target(9)
        };
        let n = if high { u64::MAX } else { 2 };
        let tmp = if high { u32::MAX } else { 0 };
        let statuses = [
            PayloadReplayRecoveryStatusV1::RecoverableHeadLag {
                payload_record_count: n,
                payload_head_count: n - 1,
                retained_temporary_count: tmp,
            },
            PayloadReplayRecoveryStatusV1::RecoverableResidualTemporaries {
                payload_record_count: n,
                retained_temporary_count: tmp,
            },
            PayloadReplayRecoveryStatusV1::AdmittedUnacknowledged {
                payload_record_count: n,
                payload_head_hash: [10; 32],
            },
            PayloadReplayRecoveryStatusV1::CoreAcknowledged {
                payload_record_count: n,
                payload_head_hash: [10; 32],
                core_safety_revision: n,
                core_ack_digest: [11; 32],
                acknowledgement_hash: [12; 32],
            },
        ];
        for status in statuses {
            record(PayloadReplayRecoveryStatusProjectionV1::from_parts(
                [7; 32], t, status,
            ));
        }
    }
    let (_root, owner) = seeded_owner();
    let observed = owner.status_projection().unwrap();
    assert_eq!(observed.status(), owner.status().unwrap());
    assert_eq!(observed, owner.status_projection().unwrap());
    record(observed);
    fs::write(
        std::env::var_os("TRNM_PROJECTION_ENCODER_CAPTURE").unwrap(),
        capture,
    )
    .unwrap();
}
