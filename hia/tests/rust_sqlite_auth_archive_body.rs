// Fixture-only AuthV1 archive body carry. Direct Affine SQLite ownership is unchanged.
type ArchiveBodyEvent = (String, Hash);
thread_local! {
    static AUTH_ARCHIVE_BODY: std::cell::RefCell<Option<Vec<ArchiveBodyEvent>>> =
        const { std::cell::RefCell::new(None) };
    static AUTH_ARCHIVE_IN_APPLY: std::cell::Cell<bool> = const { std::cell::Cell::new(false) };
    static AUTH_ARCHIVE_SAVED: std::cell::Cell<bool> = const { std::cell::Cell::new(false) };
}

fn archive_body_digest(bytes: &[u8]) -> Hash { hash(b"private-auth-archive-account-body", &[bytes]) }

pub(super) fn auth_archive_original_apply<T>(work: impl FnOnce() -> T) -> T {
    // Select only the private exact original Auth publication call; other
    // account() callers and growth never enter it.
    let armed = AUTH_ARCHIVE_BODY.with_borrow(|trace| trace.is_some());
    if !armed { return work(); }
    assert!(!AUTH_ARCHIVE_IN_APPLY.replace(true));
    NATIVE_OBJECT_TRACE.with_borrow_mut(|trace| {
        assert!(trace.is_none());
        *trace = Some(Vec::new());
    });
    let result = work();
    NATIVE_OBJECT_TRACE.with_borrow_mut(|trace| { let _ = trace.take(); });
    assert!(AUTH_ARCHIVE_IN_APPLY.replace(false));
    result
}

pub(super) fn auth_archive_record_saved() { AUTH_ARCHIVE_SAVED.set(true); }

pub(super) fn native_auth_archive_body(key: &str, bytes: &[u8]) -> Result<Option<Value>> {
    if !AUTH_ARCHIVE_IN_APPLY.get() || bytes.len() > 4096 { return Ok(None); }
    let value = native_object_from_held_blob(bytes).map_err(Error::local_integrity)?;
    if value.is_some() {
        AUTH_ARCHIVE_BODY.with_borrow_mut(|t| t.as_mut().unwrap().push(
            (key.to_owned(), archive_body_digest(bytes))));
    }
    Ok(value)
}

fn scoped_auth_archive<T>(armed: bool, work: impl FnOnce() -> T)
    -> (T, Option<Vec<ArchiveBodyEvent>>)
{
    AUTH_ARCHIVE_BODY.with_borrow_mut(|trace| {
        assert!(trace.is_none());
        *trace = armed.then(Vec::new);
    });
    // The projection owner is opened only inside auth_archive_original_apply,
    // never here: the rest of original admission must not observe the pin.
    assert!(NATIVE_OBJECT_TRACE.with_borrow(|trace| trace.is_none()));
    let result = work();
    assert!(NATIVE_OBJECT_TRACE.with_borrow(|trace| trace.is_none()));
    (result, AUTH_ARCHIVE_BODY.with_borrow_mut(|trace| trace.take()))
}

#[test]
fn private_native_auth_archive_account_bodies_drive_original_transaction() {
    let armed = std::env::var_os("TRNM_TEST_NODE_OBJECT_IMAGE").is_some();
    let bad_pin = std::env::var_os("TRNM_TEST_NODE_AUTH_ARCHIVE_BAD_PIN").is_some();
    let settings = Settings::development(Some(1)).unwrap();
    let open = |path: &Path| Node::open_with_authenticated_state_and_fault(path, settings.clone(), 1, None);
    let baseline = tempfile::tempdir().unwrap();
    let candidate = tempfile::tempdir().unwrap();
    let mut old = open(baseline.path()).unwrap();
    let mut held = open(candidate.path()).unwrap();
    let initial = old.read_active().unwrap();
    assert_eq!(held.read_active().unwrap(), initial);
    let tables = |node: &Node| owner_publication_tables(&node.db, true);
    let before = tables(&old);
    assert_eq!(before, tables(&held));
    let packet = make(&old, initial.0, 1, 0, vec![transfer(&old)]);
    let id = packet.id().unwrap();
    if bad_pin {
        let (result, trace) = scoped_auth_archive(armed, || held.admit(&packet, 100_000));
        assert_eq!(result.unwrap_err().to_string(), "PRIVATE_NATIVE_SQLITE_OBJECT_PROTOCOL");
        assert_eq!(trace, Some(Vec::new()));
        assert_eq!(tables(&held), before);
        assert!(held.record(id).is_err());
        assert_eq!(held.read_active().unwrap(), initial);
        drop(held);
        let held = open(candidate.path()).unwrap();
        assert_eq!(tables(&held), before);
        assert!(held.record(id).is_err());
        println!("HIA_AUTH_ARCHIVE_CASE pin-refused-no-durable-node");
        return;
    }
    let witness = |node: &Node, id: Hash| -> Vec<ArchiveBodyEvent> {
        node.delta_rows(id).unwrap().into_iter().filter(|(key, _, _)| key.starts_with("account:"))
            .flat_map(|(key, before, after)| {
                [after,before].into_iter().flatten()
                    .map(move |bytes| (key.clone(), archive_body_digest(&bytes)))
            }).collect()
    };
    for (node, use_native) in [(&mut old, false), (&mut held, armed)] {
        AUTH_ARCHIVE_SAVED.set(false);
        let checked = WorkCheckedPacket::verify(packet.clone()).unwrap();
        let (result, trace) = scoped_auth_archive(use_native, || {
            node.admit_work_checked_with_progress(checked, 100_000, &|p| {
                if p == ExecutionProgress::BeforeDurableCommit && AUTH_ARCHIVE_SAVED.get() {
                    Err("PUBLIC_REQUEST_CANCELLED".into())
                } else { Ok(()) }
            })
        });
        assert_eq!(result.unwrap_err().to_string(), "PUBLIC_REQUEST_CANCELLED");
        assert!(AUTH_ARCHIVE_SAVED.get(), "original archive commitment was actually saved before cancellation");
        if let Some(trace) = trace { assert!(!trace.is_empty()); }
        assert_eq!(tables(node), before);
        assert!(node.record(id).is_err());
        assert_eq!(node.read_active().unwrap(), initial);
    }
    drop(old);
    drop(held);
    let mut old = open(baseline.path()).unwrap();
    let mut held = open(candidate.path()).unwrap();
    assert_eq!(tables(&old), before);
    assert_eq!(tables(&held), before);
    println!("HIA_AUTH_ARCHIVE_CASE post-archive-write-cancel-cold");
    assert_eq!(old.admit(&packet, 100_000).unwrap(), id);
    let (actual, trace) = scoped_auth_archive(armed, || held.admit(&packet, 100_000));
    assert_eq!(actual.unwrap(), id);
    let wrote = tables(&old);
    assert_eq!(tables(&held), wrote);
    assert!(wrote["archive_nodes"].0 > before["archive_nodes"].0);
    assert_eq!(wrote["native_state_commitments"].0, before["native_state_commitments"].0 + 1);
    let expected = witness(&old, id);
    assert!(expected.len() >= 2);
    if let Some(trace) = trace { assert_eq!(trace, expected); }
    assert_eq!(held.state_at(id).unwrap(), old.state_at(id).unwrap());
    assert_eq!(held.read_active().unwrap(), initial);
    let block = old.packet(id).unwrap().encode_for_settings(&settings).unwrap();
    assert_eq!(held.packet(id).unwrap().encode_for_settings(&settings).unwrap(), block);
    assert_eq!(old.activate_observed(id, 100_000).unwrap(), id);
    assert_eq!(held.activate_observed(id, 100_000).unwrap(), id);
    let fork1 = make(&old, initial.0, 1, 1, Vec::new());
    let one = old.admit(&fork1, 100_000).unwrap();
    let (actual, trace) = scoped_auth_archive(armed, || held.admit(&fork1, 100_000));
    assert_eq!(actual.unwrap(), one);
    if let Some(trace) = trace { assert_eq!(trace, witness(&old, one)); }
    let fork2 = make(&old, one, 2, 1, Vec::new());
    let two = old.admit(&fork2, 100_000).unwrap();
    let (actual, trace) = scoped_auth_archive(armed, || held.admit(&fork2, 100_000));
    assert_eq!(actual.unwrap(), two);
    if let Some(trace) = trace { assert_eq!(trace, witness(&old, two)); }
    assert_eq!(old.activate_observed(two, 100_000).unwrap(), two);
    assert_eq!(held.activate_observed(two, 100_000).unwrap(), two);
    let final_tables = tables(&old);
    let final_state = old.read_active().unwrap();
    assert_eq!(tables(&held), final_tables);
    assert_eq!(held.read_active().unwrap(), final_state);
    drop(old);
    drop(held);
    let old = open(baseline.path()).unwrap();
    let held = open(candidate.path()).unwrap();
    assert_eq!(tables(&old), final_tables);
    assert_eq!(tables(&held), final_tables);
    assert_eq!(old.read_active().unwrap(), final_state);
    assert_eq!(held.read_active().unwrap(), final_state);
    assert_eq!(held.state_at(id).unwrap(), old.state_at(id).unwrap());
    println!("HIA_AUTH_ARCHIVE_CASE exact-archive-growth-and-competing-fork-cold");

    // Existing account decoder, on an inert canonical nested body outside
    // SCO1. No retained rows or storage are touched for this fallback control.
    let inert = br#"{"nested":[1,true]}"#;
    let key = "account:".to_owned() + &"0".repeat(64);
    let original = crate::account_archive_prototype::native_store::test_auth_archive_account_row(&key, inert)
        .unwrap_err();
    let (actual, trace) = scoped_auth_archive(armed, || auth_archive_original_apply(|| {
        crate::account_archive_prototype::native_store::test_auth_archive_account_row(&key, inert)
    }));
    let after = actual.unwrap_err();
    assert_eq!(after.to_string(), original.to_string());
    assert_eq!(after.requires_owner_stop(), original.requires_owner_stop());
    if let Some(trace) = trace { assert!(trace.is_empty()); }
    println!("HIA_AUTH_ARCHIVE_CASE original-nested-fallback");
}
