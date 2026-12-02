// Append to existing test-only store::native_ancestry_tests overlay.
#[test]
fn private_native_auth_record_delta_root_drives_original_writer() {
    use super::native_authenticated::{adra_scoped, AdraMode, AdraTrace};
    let armed = std::env::var_os("TRNM_TEST_NODE_ADR_WRITER_IMAGE").is_some();
    let bad_pin = std::env::var_os("TRNM_TEST_NODE_ADR_WRITER_BAD_PIN").is_some();
    let settings = Settings::development(Some(1)).unwrap();
    let open = |path: &Path|
        Node::open_with_authenticated_state_and_fault(path, settings.clone(), 1, None).unwrap();
    let old_path = tempfile::tempdir().unwrap();
    let test_path = tempfile::tempdir().unwrap();
    let mut old = open(old_path.path());
    let mut held = open(test_path.path());
    let anchor = old.read_active().unwrap();
    let tables = |node: &Node| owner_publication_tables(&node.db, true);
    let initial = tables(&old);
    assert_eq!(tables(&held), initial);
    let packet = make(&old, anchor.0, 1, 0, vec![transfer(&old)]);
    let block = packet.id().unwrap();
    let candidate_mode = if armed { AdraMode::Native } else { AdraMode::Original };
    for checkpoint in [1, 2] {
        let admit = |node: &mut Node, mode| {
            adra_scoped(mode, || {
                node.admit_work_checked_with_progress(
                    WorkCheckedPacket::verify(packet.clone()).unwrap(), 100_000,
                    &|point| {
                        if point == ExecutionProgress::BeforeDurableCommit
                            && AdraTrace::at_stage(checkpoint) {
                            return Err("PUBLIC_REQUEST_CANCELLED".into());
                        }
                        Ok(())
                    },
                )
            })
        };
        // A bad pin cannot reach final progress, so test that separately below.
        if bad_pin && checkpoint == 2 { break; }
        let (rust, rust_trace) = admit(&mut old, AdraMode::Original);
        let (candidate, trace) = admit(&mut held, candidate_mode);
        let rust_err = rust.unwrap_err().to_string();
        assert_eq!(rust_err, "PUBLIC_REQUEST_CANCELLED");
        assert_eq!(candidate.unwrap_err().to_string(), rust_err);
        assert_eq!(rust_trace.callbacks, checkpoint);
        assert_eq!(trace.callbacks, checkpoint);
        assert_eq!(trace.carrier_calls, usize::from(armed && checkpoint == 2));
        assert_eq!(tables(&old), initial);
        assert_eq!(tables(&held), initial);
        assert!(super::native_authenticated::load(&old.db, block).is_err());
        assert!(super::native_authenticated::load(&held.db, block).is_err());
    }
    drop(held);
    let mut held = open(test_path.path());
    assert_eq!(tables(&held), initial);
    assert_eq!(held.read_active().unwrap(), anchor);
    if bad_pin {
        let (result, trace) = adra_scoped(candidate_mode, || held.admit(&packet, 100_000));
        assert_eq!(result.unwrap_err().to_string(), "PRIVATE_NATIVE_AUTH_DELTA_ROOT_PROTOCOL");
        assert_eq!((trace.callbacks, trace.carrier_calls), (1, 1));
        assert_eq!(tables(&held), initial);
        assert!(super::native_authenticated::load(&held.db, block).is_err());
        drop(held);
        let mut held = open(test_path.path());
        assert_eq!(tables(&held), initial);
        assert_eq!(held.admit(&packet, 100_000).unwrap(), block);
        println!("HIA_AUTH_ADR_WRITER bad-pin-rollback-cold-original-retry");
        return;
    }
    let (reference, reference_trace) = adra_scoped(AdraMode::Original, || old.admit(&packet, 100_000));
    let (result, candidate_trace) = adra_scoped(candidate_mode, || held.admit(&packet, 100_000));
    assert_eq!(reference.unwrap(), block);
    assert_eq!(result.unwrap(), block);
    assert_eq!((reference_trace.callbacks, candidate_trace.callbacks), (2, 2));
    assert_eq!(candidate_trace.carrier_calls, usize::from(armed));
    let original_record = super::native_authenticated::load(&old.db, block).unwrap();
    let candidate_record = super::native_authenticated::load(&held.db, block).unwrap();
    assert_eq!(candidate_record, original_record);
    if armed {
        assert!(candidate_trace.row_count > 0);
        assert_eq!(candidate_trace.root, Some(original_record.delta_root));
    }
    assert_eq!(original_record.delta_count as usize, reference_trace.row_count);
    assert_eq!(candidate_record.delta_count as usize, candidate_trace.row_count);
    let wanted = old.state_at(block).unwrap();
    assert_eq!(held.state_at(block).unwrap(), wanted);
    assert_eq!(tables(&old), tables(&held));
    drop(old);
    drop(held);
    let old = open(old_path.path());
    let held = open(test_path.path());
    assert_eq!(tables(&old), tables(&held));
    assert_eq!(old.read_active().unwrap(), held.read_active().unwrap());
    assert_eq!(held.state_at(block).unwrap(), wanted);
    super::native_authenticated::verify_state(&held.db, &settings, block, &wanted, &mut || Ok(())).unwrap();
    super::native_authenticated::verify_history(&held.db, &settings, block, &mut || Ok(())).unwrap();
    println!("HIA_AUTH_ADR_WRITER exact-durable-record-early-late-cancel-cold");
}
