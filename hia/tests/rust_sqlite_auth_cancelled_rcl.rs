// Private Auth cancelled readback only. Original SQL and root ownership remain.
thread_local! {
    static NATIVE_CANCELLED_RCL: std::cell::RefCell<Option<Vec<u8>>> =
        const { std::cell::RefCell::new(None) };
}
pub(super) fn native_cancelled_cold_reorg(
    node: &Node, old: Hash, target: Hash, generation: u64, cursor: u64, row: &Lifecycle,
) -> Result<Option<bool>> {
    use std::io::Write;
    use std::process::{Command, Stdio};
    if !cancelled_cold_armed(node) { return Ok(None); }
    let mut frame = b"RCL1".to_vec();
    // Operation, slot, prior root and the nonempty reason are not equalities
    // in this predicate. Use identical already-lifted values in these lanes.
    frame.extend([1, 1, u8::from(row.cursor.is_some()), 0, row.reason.len() as u8,
                  row.reason.len() as u8, 0, 0, 0, 0, 0, 0]);
    for (old, target, generation, owner, outcome, cursor) in [
        (old, target, generation, node.reorg_owner_context(), 2u64, Some(cursor)),
        (row.old, row.target, row.generation, row.owner_context, row.outcome, row.cursor),
    ] {
        frame.extend(row.operation.to_le_bytes());
        frame.extend(old);
        frame.extend(target);
        frame.extend(generation.to_le_bytes());
        frame.extend(row.old_slot.to_le_bytes());
        frame.extend(row.old_root);
        frame.extend(owner);
        frame.extend(outcome.to_le_bytes());
        frame.extend(cursor.unwrap_or(0).to_le_bytes());
        frame.extend(row.reason.as_bytes());
        frame.resize(frame.len() + 96 - row.reason.len(), 0);
    }
    assert_eq!(frame.len(), 544);
    NATIVE_CANCELLED_RCL.with_borrow_mut(|t| t.as_mut().unwrap().push(255));
    fn protocol() -> Error { Error::from("REORG_LIFECYCLE").local_integrity() }
    let get = |key| std::env::var_os(key).ok_or_else(protocol);
    let mut child = Command::new(get("TRNM_TEST_NODE_CANCELLED_RCL_PYTHON")?)
        .args(["-I", "-S", "-B"])
        .arg(get("TRNM_TEST_NODE_CANCELLED_RCL_WORKER")?)
        .arg(get("TRNM_TEST_NODE_CANCELLED_RCL_IMAGE")?)
        .arg(get("TRNM_TEST_NODE_CANCELLED_RCL_SHA")?)
        .env_clear().stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
        .spawn().map_err(|_| protocol())?;
    let sent = child.stdin.take().ok_or_else(protocol)?.write_all(&frame);
    let result = child.wait_with_output().map_err(|_| protocol())?;
    if sent.is_err() || !result.status.success() || !result.stderr.is_empty() {
        return Err(protocol());
    }
    let code = match result.stdout.as_slice() { [0] => 0, [1] => 1, _ => return Err(protocol()) };
    NATIVE_CANCELLED_RCL.with_borrow_mut(|t| t.as_mut().unwrap().push(code));
    Ok(Some(code == 0))
}

pub(super) fn cancelled_cold_armed(node: &Node) -> bool {
    node.state_backend == StateBackend::AuthenticatedV1
        && NATIVE_CANCELLED_RCL.with_borrow(|t| t.is_some())
}
fn with_native_cancelled_rcl<T>(armed: bool, work: impl FnOnce() -> T) -> (T, Option<Vec<u8>>) {
    NATIVE_CANCELLED_RCL.with_borrow_mut(|t| {
        assert!(t.is_none());
        *t = armed.then(Vec::new);
    });
    let result = work();
    (result, NATIVE_CANCELLED_RCL.with_borrow_mut(|t| t.take()))
}

#[test]
fn private_native_auth_cancelled_cold_integrity_uses_held_row() {
    let armed = std::env::var_os("TRNM_TEST_NODE_CANCELLED_RCL_IMAGE").is_some();
    let wrong = std::env::var_os("TRNM_TEST_NODE_CANCELLED_RCL_BAD_PIN").is_some();
    // The unchanged engine produces and durably cancels this actual intent,
    // with one legitimate staging-step commit before original termination.
    let stage = |dir: &Path| {
        let (mut node, target, _) = fixture(dir, true);
        let initial = node.read_active().unwrap();
        let err = node.activate_with_fault_and_progress(
            target.id().unwrap(), Some(&mut |point| {
                if point == "detach:0" { Err(Error::new(crate::ErrorCode::LegacyRequestDeadline)) }
                else { Ok(()) }
            }), &mut || Ok(()), None,
        ).unwrap_err();
        assert!(err.is(crate::ErrorCode::LegacyRequestDeadline));
        assert_eq!(node.read_active().unwrap(), initial);
        assert_eq!(row(&node), (2, 2, Some(1), "REQUEST_DEADLINE".into()));
        let settings = node.settings.clone();
        let fp = cancelled_cold_fingerprint(&node.db);
        (node, settings, initial, fp)
    };
    let first = tempfile::tempdir().unwrap();
    let second = tempfile::tempdir().unwrap();
    let (baseline, settings, active, staged) = stage(first.path());
    let (held, candidate_settings, initial, check) = stage(second.path());
    assert_eq!(check, staged);
    assert_eq!(initial, active);
    if !wrong {
        let (result, trace) = with_native_cancelled_rcl(armed, || held.ready());
        result.unwrap();
        if let Some(trace) = trace { assert_eq!(trace, [255,0]); }
        assert_eq!(cancelled_cold_fingerprint(&held.db), staged);
    }
    drop(baseline);
    drop(held);
    let baseline = Node::open_with_authenticated_state(first.path(), settings, 2).unwrap();
    let final_active = baseline.read_active().unwrap();
    let final_rows = cancelled_cold_fingerprint(&baseline.db);
    let (opened, trace) = with_native_cancelled_rcl(armed, || {
        Node::open_with_authenticated_state(second.path(), candidate_settings.clone(), 2)
    });
    let reopened = if wrong {
        let error = opened.err().expect("cold original must refuse unbound native identity");
        assert!(error.is(crate::ErrorCode::ReorgLifecycle), "{error}");
        assert!(error.requires_owner_stop());
        assert_eq!(trace, Some(vec![255]));
        let readonly = Connection::open_with_flags(
            second.path().join("native.sqlite"), OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
        assert_eq!(cancelled_cold_fingerprint(&readonly), staged);
        drop(readonly);
        Node::open_with_authenticated_state(second.path(), candidate_settings, 2).unwrap()
    } else {
        if let Some(trace) = trace {
            assert!(!trace.is_empty());
            assert!(trace.chunks_exact(2).all(|row| row == [255,0]));
            assert_eq!(trace.len() % 2, 0);
        }
        opened.unwrap()
    };
    assert_eq!(reopened.read_active().unwrap(), final_active);
    assert_eq!(cancelled_cold_fingerprint(&reopened.db), final_rows);
    println!("HIA_AUTH_CANCELLED_CASE {}", if wrong {
        "wrong-pin-cold-refusal-no-publication"
    } else { "actual-cancel-ready-cold-state" });
}

fn cancelled_cold_fingerprint(db: &Connection) -> (Vec<u8>, Vec<u8>, Vec<u8>, String) {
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
    (active_sql_bytes(db), lifecycle_db_bytes(db), retained_replay(db), format!("{journal:?}"))
}
