// Appended only to the existing held original store::native_ancestry_tests.
#[cfg(all(target_os="linux",target_arch="x86_64"))]
#[test]
fn private_borrowed_auth_delta_scan_keeps_original_transaction() {
    use super::native_authenticated::borrowed_auth_rows::{scoped, Linked, Trace};
    use std::sync::{Mutex, atomic::{AtomicUsize, Ordering as ScanOrdering}};
    // Strict private runner inputs. Resolve the verified mapping before a
    // Node/connection/transaction exists; wrong pin never enters SQLite.
    let path = std::env::var_os("TRNM_TEST_ABR1_LINK_IMAGE");
    let digest = std::env::var("TRNM_TEST_ABR1_LINK_SHA").ok();
    let bad = std::env::var_os("TRNM_TEST_ABR1_LINK_BAD").is_some();
    let linked = match (path,digest) {
        (None,None) if !bad => None,
        (Some(p),Some(d)) => {
            let attempted = Linked::open(Path::new(&p), &d);
            if bad {
                let error = match attempted { Ok(_) => panic!("wrong image pin loaded"), Err(error) => error };
                assert_eq!(error.to_string(),"PRIVATE_AUTH_BORROWED_SCAN_ARTIFACT");
                println!("HIA_AUTH_BORROWED_ROWS pin-refused-before-node-open");
                return;
            }
            Some(attempted.unwrap())
        }
        _ => panic!("incomplete fixed ABR1 image pin"),
    };
    let settings = Settings::development(Some(1)).unwrap();
    let open = |path: &Path|
        Node::open_with_authenticated_state_and_fault(path, settings.clone(), 1, None).unwrap();
    let old_dir = tempfile::tempdir().unwrap();
    let held_dir = tempfile::tempdir().unwrap();
    let mut old = open(old_dir.path());
    let mut held = open(held_dir.path());
    let anchor = old.read_active().unwrap();
    let tables = |node: &Node| owner_publication_tables(&node.db, true);
    let before = tables(&old);
    assert_eq!(tables(&held),before);
    let packet = make(&old, anchor.0, 1, 0, vec![transfer(&old)]);
    let block = packet.id().unwrap();
    // One foreign passive reader is a test witness only. The scan never opens
    // another connection and never receives this reference.
    let observer = Mutex::new(Connection::open_with_flags(
        held_dir.path().join("native.sqlite"), rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY,
    ).unwrap());
    let passive_count = || -> u64 {
        observer.lock().unwrap().query_row(
            "SELECT count(*) FROM deltas WHERE block=?", [block.as_slice()], |r| r.get(0),
        ).unwrap()
    };
    assert_eq!(passive_count(),0);
    let calls = AtomicUsize::new(0);
    let cancel_at = AtomicUsize::new(0);
    let (cancelled, trace) = scoped(linked.as_ref(), || held.admit_work_checked_with_progress(
        WorkCheckedPacket::verify(packet.clone()).unwrap(), 100_000, &|point| {
            if point == ExecutionProgress::BeforeDurableCommit {
                let ordinal = 1 + calls.fetch_add(1, ScanOrdering::Relaxed);
                if let Some((2,count)) = Trace::point() {
                    assert!((1..=32).contains(&count));
                    assert_eq!(passive_count(),0);
                    cancel_at.store(ordinal,ScanOrdering::Relaxed);
                    return Err("PUBLIC_REQUEST_CANCELLED".into());
                }
            }
            Ok(())
        }));
    assert_eq!(cancelled.unwrap_err().to_string(),"PUBLIC_REQUEST_CANCELLED");
    assert_eq!(trace.callbacks,2);
    assert_eq!(trace.done,None);
    assert_eq!(trace.frames,trace.rows.len());
    assert_eq!(trace.native_calls, if linked.is_some() { trace.rows.len() } else { 0 });
    assert!(!trace.rows.is_empty());
    let cut = cancel_at.load(ScanOrdering::Relaxed);
    assert!(cut>0);
    let old_progress = AtomicUsize::new(0);
    let old_cancelled = old.admit_work_checked_with_progress(
        WorkCheckedPacket::verify(packet.clone()).unwrap(),100_000,&|point| {
            if point == ExecutionProgress::BeforeDurableCommit
              && old_progress.fetch_add(1,ScanOrdering::Relaxed)+1 == cut {
                return Err("PUBLIC_REQUEST_CANCELLED".into());
            }
            Ok(())
        });
    assert_eq!(old_cancelled.unwrap_err().to_string(),"PUBLIC_REQUEST_CANCELLED");
    assert_eq!(tables(&old),before);
    assert_eq!(tables(&held),before);
    assert_eq!(passive_count(),0);
    drop(held);
    let mut held = open(held_dir.path());
    assert_eq!(tables(&held),before);
    assert_eq!(held.read_active().unwrap(),anchor);
    assert!(super::native_authenticated::load(&held.db,block).is_err());

    // Compare the exact same original progress-aware entrypoint: admit() takes
    // the no-observer path and can leave a later active/event transition pending.
    assert_eq!(old.admit_work_checked_with_progress(
        WorkCheckedPacket::verify(packet.clone()).unwrap(),100_000,&|_| Ok(()),
    ).unwrap(),block);
    let original = super::native_authenticated::deltas(&old.db,block).unwrap();
    assert_eq!(trace.rows,original);
    let (applied, trace) = scoped(linked.as_ref(), || held.admit_work_checked_with_progress(
        WorkCheckedPacket::verify(packet.clone()).unwrap(),100_000,&|point| {
            if point == ExecutionProgress::BeforeDurableCommit {
                if let Some((2,count)) = Trace::point() {
                    assert_eq!(count,original.len());
                    assert_eq!(passive_count(),0);
                }
            }
            Ok(())
        }));
    assert_eq!(applied.unwrap(),block);
    assert_eq!(trace.callbacks,2);
    assert_eq!(trace.rows,original);
    assert_eq!(trace.done,Some(original.len()));
    assert_eq!(trace.frames,original.len()+1);
    assert_eq!(trace.native_calls, if linked.is_some() { original.len()+1 } else { 0 });
    assert_eq!(passive_count(),original.len() as u64);
    assert_eq!(tables(&held),tables(&old));
    let expected = old.state_at(block).unwrap();
    assert_eq!(old.read_active().unwrap(),held.read_active().unwrap());
    drop(observer);
    drop(held);
    drop(old);
    // Original startup may legitimately advance the active tip. Reopen both.
    let old = open(old_dir.path());
    let held = open(held_dir.path());
    assert_eq!(held.read_active().unwrap(),old.read_active().unwrap());
    assert_eq!(tables(&held),tables(&old));
    assert_eq!(super::native_authenticated::deltas(&held.db,block).unwrap(),original);
    assert_eq!(held.state_at(block).unwrap(),expected);
    super::native_authenticated::verify_state(&held.db,&settings,block,&expected,&mut || Ok(())).unwrap();
    super::native_authenticated::verify_history(&held.db,&settings,block,&mut || Ok(())).unwrap();
    println!("HIA_AUTH_BORROWED_ROWS staged-visible-passive-hidden-cancel-cold {}",usize::from(linked.is_some()));
}
