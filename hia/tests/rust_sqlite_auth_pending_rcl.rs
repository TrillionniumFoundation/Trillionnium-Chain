// Fixture-only initial Auth intent readback; no borrowed SQL ownership.
thread_local! {
    static NATIVE_PENDING_RCL: std::cell::RefCell<Option<Vec<bool>>> =
        const { std::cell::RefCell::new(None) };
}
pub(super) fn native_pending_initial_reorg(node: &Node, expected: &Reservation)
    -> Result<Option<bool>>
{
    use std::io::Write;
    use std::process::{Command, Stdio};
    if node.state_backend != StateBackend::AuthenticatedV1
        || !NATIVE_PENDING_RCL.with_borrow(|t| t.is_some()) {
        return Ok(None);
    }
    assert!(!node.db.is_autocommit());
    let row = node.last_reorg_lifecycle()?;
    let mut frame = b"RCL1".to_vec();
    frame.extend([u8::from(expected.operation.is_some()), 0, u8::from(row.cursor.is_some()),
                  0, 0, row.reason.len() as u8, 0, 0, 0, 0, 0, 0]);
    for (operation, old, target, generation, old_slot, old_root, context, outcome, cursor, reason) in [
        (expected.operation.unwrap_or(0), expected.old, expected.target, expected.generation,
         expected.old_slot, expected.old_root, expected.owner_context, 0, None, ""),
        (row.operation, row.old, row.target, row.generation, row.old_slot, row.old_root,
         row.owner_context, row.outcome, row.cursor, row.reason.as_str()),
    ] {
        frame.extend(operation.to_le_bytes());
        frame.extend(old);
        frame.extend(target);
        frame.extend(generation.to_le_bytes());
        frame.extend(old_slot.to_le_bytes());
        frame.extend(old_root);
        frame.extend(context);
        frame.extend(outcome.to_le_bytes());
        frame.extend(cursor.unwrap_or(0).to_le_bytes());
        frame.extend(reason.as_bytes());
        frame.resize(frame.len() + 96 - reason.len(), 0);
    }
    assert_eq!(frame.len(), 544);
    NATIVE_PENDING_RCL.with_borrow_mut(|t| t.as_mut().unwrap().push(false));
    fn protocol() -> Error { Error::from("REORG_LIFECYCLE").local_integrity() }
    let get = |key| std::env::var_os(key).ok_or_else(protocol);
    let mut child = Command::new(get("TRNM_TEST_NODE_PENDING_RCL_PYTHON")?)
        .args(["-I", "-S", "-B"])
        .arg(get("TRNM_TEST_NODE_PENDING_RCL_WORKER")?)
        .arg(get("TRNM_TEST_NODE_PENDING_RCL_IMAGE")?)
        .arg(get("TRNM_TEST_NODE_PENDING_RCL_SHA")?)
        .env_clear().stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
        .spawn().map_err(|_| protocol())?;
    let sent = child.stdin.take().ok_or_else(protocol)?.write_all(&frame);
    let result = child.wait_with_output().map_err(|_| protocol())?;
    if sent.is_err() || !result.status.success() || !result.stderr.is_empty() {
        return Err(protocol());
    }
    let matched = match result.stdout.as_slice() {
        [0] => true,
        [1] => false,
        _ => return Err(protocol()),
    };
    NATIVE_PENDING_RCL.with_borrow_mut(|t| t.as_mut().unwrap().push(matched));
    Ok(Some(matched))
}

#[test]
fn private_native_auth_pending_initial_readback_owns_ordinary_fork_decision() {
    let armed = std::env::var_os("TRNM_TEST_NODE_PENDING_RCL_IMAGE").is_some();
    let wrong = std::env::var_os("TRNM_TEST_NODE_PENDING_RCL_BAD_PIN").is_some();
    let old_dir = tempfile::tempdir().unwrap();
    let held_dir = tempfile::tempdir().unwrap();
    let (mut baseline, old_candidate, _) = fixture(old_dir.path(), true);
    let (mut held, candidate, _) = fixture(held_dir.path(), true);
    let target = candidate.id().unwrap();
    assert_eq!(target, old_candidate.id().unwrap());
    let initial = old_fingerprint(&baseline.db);
    let active = baseline.read_active().unwrap();
    assert_eq!(old_fingerprint(&held.db), initial);
    assert_eq!(held.read_active().unwrap(), active);
    let settings = held.settings().clone();
    assert_eq!(baseline.activate_observed(target, 1_700_000_100).unwrap(), target);
    assert_eq!(row(&baseline), (1,1,None,String::new()));
    let final_bytes = old_fingerprint(&baseline.db);
    let final_active = baseline.read_active().unwrap();
    NATIVE_PENDING_RCL.with_borrow_mut(|t| {
        assert!(t.is_none());
        *t = armed.then(Vec::new);
    });
    let result = held.activate_observed(target, 1_700_000_100);
    let trace = NATIVE_PENDING_RCL.with_borrow_mut(|t| t.take());
    if wrong {
        let error = result.unwrap_err();
        assert!(error.is(crate::ErrorCode::ReorgLifecycle));
        assert!(error.requires_owner_stop());
        assert_eq!(trace, Some(vec![false]));
        assert!(held.db.is_autocommit());
        assert_eq!(old_fingerprint(&held.db), initial);
        assert_eq!(held.read_active().unwrap(), active);
        let path = held_dir.path().join("native.sqlite");
        drop(held);
        let passive = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
        assert_eq!(old_fingerprint(&passive), initial);
        drop(passive);
        let mut reopened = Node::open_with_authenticated_state(held_dir.path(), settings, 2).unwrap();
        assert_eq!(reopened.recover().unwrap(), target);
        assert_eq!(old_fingerprint(&reopened.db), final_bytes);
        assert_eq!(reopened.read_active().unwrap(), final_active);
        println!("HIA_AUTH_PENDING_CASE wrong-pin-first-intent-rollback-cold-retry");
        return;
    }
    assert_eq!(result.unwrap(), target);
    if let Some(trace) = trace { assert_eq!(trace, [false,true]); }
    assert_eq!(old_fingerprint(&held.db), final_bytes);
    assert_eq!(held.read_active().unwrap(), final_active);
    drop(held);
    let reopened = Node::open_with_authenticated_state(held_dir.path(), settings, 2).unwrap();
    assert_eq!(old_fingerprint(&reopened.db), final_bytes);
    assert_eq!(reopened.read_active().unwrap(), final_active);
    println!("HIA_AUTH_PENDING_CASE native-pending-first-intent-auth-fork-cold");
}

fn old_fingerprint(db: &Connection) -> (Vec<u8>, Vec<u8>, Vec<u8>, Vec<u8>) {
    let image = |query: &str| -> Vec<Vec<rusqlite::types::Value>> {
        let mut statement = db.prepare(query).unwrap();
        let count = statement.column_count();
        statement.query_map([], |row| (0..count).map(|i| row.get(i)).collect())
            .unwrap().collect::<rusqlite::Result<_>>().unwrap()
    };
    let journal = [
        "SELECT * FROM reorg ORDER BY 1",
        "SELECT * FROM steps ORDER BY 1",
        "SELECT * FROM events ORDER BY 1,2",
        "SELECT * FROM kv ORDER BY 1,2",
    ].map(image);
    // The exact typed SQLite row fingerprint is compared independently; these
    // private inert values never choose a native decision or a SQLite write.
    let rows = format!("{journal:?}").into_bytes();
    (active_sql_bytes(db), lifecycle_db_bytes(db), retained_replay(db), rows)
}
