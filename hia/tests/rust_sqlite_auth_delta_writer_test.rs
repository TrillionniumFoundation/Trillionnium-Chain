// Append to existing test-only store::native_ancestry_tests overlay.
#[test]
fn private_native_auth_record_delta_root_drives_original_writer() {
    use super::native_authenticated::{adra_scoped, adra_tuple_scoped, AdraMode, AdraTrace, DtrLinked, AdrLinked};
    use super::native_authenticated::borrowed_auth_rows::{scoped as abr_scoped,Linked as AbrLinked};
    use sha2::{Digest,Sha256};
    let dtr = std::env::var_os("TRNM_TEST_DTR_WRITER_IMAGE").map(|p| DtrLinked::open(
        Path::new(&p), &std::env::var("TRNM_TEST_DTR_WRITER_SHA").unwrap()));
    let wrong_dtr = std::env::var_os("TRNM_TEST_DTR_WRITER_BAD").is_some();
    let abr = std::env::var_os("TRNM_TEST_DTR_WRITER_ABR_IMAGE").map(|p| AbrLinked::open(
        Path::new(&p), &std::env::var("TRNM_TEST_DTR_WRITER_ABR_SHA").unwrap()).unwrap());
    assert_eq!(dtr.is_some(),abr.is_some());
    let tuple_pin = || dtr.as_ref().map(|v| v.as_ref().cloned().map_err(|_| {
        Error::from("PRIVATE_AUTH_DTR_ARTIFACT").local_integrity()
    }));

    let linked = std::env::var_os("TRNM_TEST_LINKED_ADR1_IMAGE").map(|p| AdrLinked::open(
        Path::new(&p), &std::env::var("TRNM_TEST_LINKED_ADR1_SHA").unwrap()));
    let bad_linked = std::env::var_os("TRNM_TEST_LINKED_ADR1_BAD").is_some();
    let adr_pin = || linked.as_ref().map(|v| v.as_ref().cloned().map_err(|_| {
        Error::from("PRIVATE_AUTH_ADR1_ARTIFACT").local_integrity()
    }));
    let worker = std::env::var_os("TRNM_TEST_NODE_ADR_WRITER_IMAGE").is_some();
    let armed = worker || linked.is_some();
    if linked.is_some() {
        assert!(dtr.is_some());
        assert!(!worker && std::env::var_os("TRNM_TEST_NODE_ADR_WRITER_PYTHON").is_none()
                       && std::env::var_os("TRNM_TEST_NODE_ADR_WRITER_WORKER").is_none());
    }
    assert!(!bad_linked || linked.as_ref().unwrap().is_err());
    let bad_pin = std::env::var_os("TRNM_TEST_NODE_ADR_WRITER_BAD_PIN").is_some();
    assert!(!wrong_dtr || (armed && dtr.as_ref().unwrap().is_err()));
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
            adra_tuple_scoped(mode,tuple_pin(),adr_pin(), || {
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
        if (bad_pin || wrong_dtr || bad_linked) && checkpoint == 2 { break; }
        let (rust, rust_trace) = admit(&mut old, AdraMode::Original);
        let (candidate, trace) = admit(&mut held, candidate_mode);
        let rust_err = rust.unwrap_err().to_string();
        assert_eq!(rust_err, "PUBLIC_REQUEST_CANCELLED");
        assert_eq!(candidate.unwrap_err().to_string(), rust_err);
        assert_eq!(rust_trace.callbacks, checkpoint);
        assert_eq!(trace.callbacks, checkpoint);
        assert_eq!(trace.carrier_calls, usize::from(armed && checkpoint == 2));
        assert_eq!(trace.linked_adr_calls,usize::from(linked.is_some() && checkpoint == 2));
        assert_eq!(trace.tuple_rows.len(), if dtr.is_some() && checkpoint == 2 {trace.row_count} else {0});
        assert_eq!(tables(&old), initial);
        assert_eq!(tables(&held), initial);
        assert!(super::native_authenticated::load(&old.db, block).is_err());
        assert!(super::native_authenticated::load(&held.db, block).is_err());
    }
    drop(held);
    let mut held = open(test_path.path());
    assert_eq!(tables(&held), initial);
    assert_eq!(held.read_active().unwrap(), anchor);
    if bad_pin || wrong_dtr || bad_linked {
        let (result, trace) = adra_tuple_scoped(candidate_mode, tuple_pin(),adr_pin(), || held.admit(&packet, 100_000));
        let expected = if wrong_dtr {"PRIVATE_AUTH_DTR_ARTIFACT"} else if bad_linked {
            "PRIVATE_AUTH_ADR1_ARTIFACT"
        } else {"PRIVATE_NATIVE_AUTH_DELTA_ROOT_PROTOCOL"};
        assert_eq!(result.unwrap_err().to_string(),expected);
        assert_eq!((trace.callbacks, trace.carrier_calls), (1,usize::from(!wrong_dtr)));
        assert_eq!(trace.linked_adr_calls,0);
        if wrong_dtr { assert!(trace.tuple_rows.is_empty()); }
        if bad_linked { assert_eq!(trace.tuple_rows.len(),trace.row_count); }
        assert_eq!(tables(&held), initial);
        assert!(super::native_authenticated::load(&held.db, block).is_err());
        drop(held);
        let mut held = open(test_path.path());
        assert_eq!(tables(&held), initial);
        assert_eq!(held.admit(&packet, 100_000).unwrap(), block);
        println!("HIA_AUTH_ADR_WRITER {}",if wrong_dtr {"dtr-bad-pin-rollback-cold-original-retry"} else if bad_linked {"adr1-linked-bad-pin-rollback-cold-original-retry"} else {"bad-pin-rollback-cold-original-retry"});
        return;
    }
    let (reference, reference_trace) = adra_scoped(AdraMode::Original, || old.admit(&packet, 100_000));
    let mut candidate = || adra_tuple_scoped(candidate_mode,tuple_pin(),adr_pin(),|| held.admit(&packet,100_000));
    let ((result,candidate_trace),abr_trace) = if let Some(abr) = abr.as_ref() {
        let (value,trace) = abr_scoped(Some(abr),candidate);
        (value,Some(trace))
    } else {(candidate(),None)};
    assert_eq!(reference.unwrap(), block);
    assert_eq!(result.unwrap(), block);
    assert_eq!((reference_trace.callbacks, candidate_trace.callbacks), (2, 2));
    assert_eq!(candidate_trace.carrier_calls, usize::from(armed));
    assert_eq!(candidate_trace.linked_adr_calls,usize::from(linked.is_some()));
    let original_record = super::native_authenticated::load(&old.db, block).unwrap();
    let candidate_record = super::native_authenticated::load(&held.db, block).unwrap();
    assert_eq!(candidate_record, original_record);
    if armed {
        assert!(candidate_trace.row_count > 0);
        assert_eq!(candidate_trace.root, Some(original_record.delta_root));
    }
    assert_eq!(original_record.delta_count as usize, reference_trace.row_count);
    assert_eq!(candidate_record.delta_count as usize, candidate_trace.row_count);
    if let Some(trace) = abr_trace {
        let old_rows = super::native_authenticated::deltas(&old.db,block).unwrap();
        assert_eq!(trace.rows,old_rows);
        assert_eq!(trace.native_calls,old_rows.len()+1);
        assert_eq!(trace.done,Some(old_rows.len()));
        let old_preimage: Vec<Hash> = old_rows.iter().map(|row| {
            Sha256::digest(super::canonical(row).unwrap()).into()
        }).collect();
        assert_eq!(candidate_trace.tuple_rows,old_preimage);
    }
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
    println!("HIA_AUTH_ADR_WRITER {}",if linked.is_some() {"exact-abr-dtr-adr-linked-record-cold"} else if dtr.is_some() {"exact-abr-dtr-adr-record-cold"} else {"exact-durable-record-early-late-cancel-cold"});
}
