// Test-only Auth publication selector; original SQL and authority are unchanged.
type TerminalNativeTrace = (usize, Vec<u8>);
thread_local! {
    static NATIVE_TERMINAL_RCL: std::cell::RefCell<Option<TerminalNativeTrace>> =
        const { std::cell::RefCell::new(None) };
}

fn terminal_frame(old: Hash, target: Hash, generation: u64, before: &Lifecycle, after: &Lifecycle)
    -> Vec<u8>
{
    fn number(out: &mut Vec<u8>, n: u64) { out.extend(n.to_le_bytes()); }
    fn side(out: &mut Vec<u8>, op: i64, old: Hash, target: Hash, generation: u64, slot: u64,
            root: Hash, context: Hash, outcome: u64, cursor: Option<u64>, reason: &str) {
        out.extend(op.to_le_bytes());
        out.extend(old);
        out.extend(target);
        number(out, generation);
        number(out, slot);
        out.extend(root);
        out.extend(context);
        number(out, outcome);
        number(out, cursor.unwrap_or(0));
        out.extend(reason.as_bytes());
        out.resize(out.len() + (96 - reason.len()), 0);
    }
    let mut out = b"RCL1".to_vec();
    out.extend([1, 0, u8::from(after.cursor.is_some()), 0, 0, after.reason.len() as u8, 0, 0, 0, 0, 0, 0]);
    side(&mut out, before.operation, old, target, generation, before.old_slot, before.old_root,
         before.owner_context, 1, None, "");
    side(&mut out, after.operation, after.old, after.target, after.generation, after.old_slot,
         after.old_root, after.owner_context, after.outcome, after.cursor, &after.reason);
    assert_eq!(out.len(), 544);
    out
}

pub(super) fn native_terminal_readback(
    node: &Node, old: Hash, target: Hash, generation: u64, before: &Lifecycle, after: &Lifecycle,
) -> Result<Option<bool>> {
    use std::io::Write;
    use std::process::{Command, Stdio};
    if node.state_backend != StateBackend::AuthenticatedV1
        || !NATIVE_TERMINAL_RCL.with_borrow(|t| t.is_some()) {
        return Ok(None);
    }
    assert!(!node.db.is_autocommit());
    let frame = terminal_frame(old, target, generation, before, after);
    // Only actual original after-UPDATE row reaches this trace and carrier.
    NATIVE_TERMINAL_RCL.with_borrow_mut(|t| t.as_mut().unwrap().0 += 1);
    fn protocol() -> Error { Error::from("REORG_LIFECYCLE").local_integrity() }
    let get = |key| std::env::var_os(key).ok_or_else(protocol);
    let mut child = Command::new(get("TRNM_TEST_NODE_TERMINAL_RCL_PYTHON")?)
        .args(["-I", "-S", "-B"])
        .arg(get("TRNM_TEST_NODE_TERMINAL_RCL_WORKER")?)
        .arg(get("TRNM_TEST_NODE_TERMINAL_RCL_IMAGE")?)
        .arg(get("TRNM_TEST_NODE_TERMINAL_RCL_SHA")?)
        .env_clear().stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
        .spawn().map_err(|_| protocol())?;
    let sent = child.stdin.take().ok_or_else(protocol)?.write_all(&frame);
    let result = child.wait_with_output().map_err(|_| protocol())?;
    if sent.is_err() || !result.status.success() || !result.stderr.is_empty() {
        return Err(protocol());
    }
    let code = match result.stdout.as_slice() {
        [n @ (0 | 1)] => *n,
        _ => return Err(protocol()),
    };
    NATIVE_TERMINAL_RCL.with_borrow_mut(|t| t.as_mut().unwrap().1.push(code));
    Ok(Some(code == 0))
}

fn with_native_terminal<T>(armed: bool, work: impl FnOnce() -> T)
    -> (T, Option<TerminalNativeTrace>)
{
    NATIVE_TERMINAL_RCL.with_borrow_mut(|t| {
        assert!(t.is_none());
        *t = armed.then(|| (0, Vec::new()));
    });
    let result = work();
    (result, NATIVE_TERMINAL_RCL.with_borrow_mut(|t| t.take()))
}

#[test]
fn private_native_auth_terminal_competing_fork_uses_original_transaction() {
    let armed = std::env::var_os("TRNM_TEST_NODE_TERMINAL_RCL_IMAGE").is_some();
    let wrong = std::env::var_os("TRNM_TEST_NODE_TERMINAL_RCL_BAD_PIN").is_some();
    let old_dir = tempfile::tempdir().unwrap();
    let held_dir = tempfile::tempdir().unwrap();
    let (mut baseline, old_candidate, _) = fixture(old_dir.path(), true);
    let (mut held, candidate, _) = fixture(held_dir.path(), true);
    let target = candidate.id().unwrap();
    assert_eq!(target, old_candidate.id().unwrap());
    let initial = baseline.read_active().unwrap();
    let prior_active_sql = active_sql_bytes(&baseline.db);
    let prior_replay = retained_replay(&baseline.db);
    assert_eq!(held.read_active().unwrap(), initial);
    assert_eq!(active_sql_bytes(&held.db), prior_active_sql);
    assert_eq!(retained_replay(&held.db), prior_replay);
    assert_eq!(baseline.activate_observed(target, 1_700_000_100).unwrap(), target);
    assert_eq!(row(&baseline), (1,1,None,String::new()));
    let final_active = baseline.read_active().unwrap();
    let final_sql = active_sql_bytes(&baseline.db);
    let final_lifecycle = lifecycle_bytes(&baseline);
    let final_replay = retained_replay(&baseline.db);
    let final_target = baseline.state_at(target).unwrap();
    let final_old = baseline.state_at(initial.0).unwrap();
    let (res, actual_trace) = with_native_terminal(armed, || held.activate_observed(target, 1_700_000_100));
    let settings = held.settings().clone();
    if wrong {
        let error = res.unwrap_err();
        assert!(error.is(crate::ErrorCode::ReorgLifecycle));
        assert!(error.requires_owner_stop());
        assert_eq!(actual_trace, Some((1, Vec::new())));
        assert!(held.db.is_autocommit());
        assert_eq!(held.read_active().unwrap(), initial);
        assert_eq!(active_sql_bytes(&held.db), prior_active_sql);
        assert_eq!(retained_replay(&held.db), prior_replay);
        let pending = held.db.query_row(
            "SELECT cursor,done FROM reorg WHERE singleton=1",
            [], |r| Ok((r.get::<_,u64>(0)?,r.get::<_,u64>(1)?))
        ).unwrap();
        assert_eq!(pending, (3,0)); // earlier legitimate detach + two attach step commits remain
        assert_eq!(row(&held), (0,0,None,String::new()));
        let prior_lifecycle = lifecycle_bytes(&held);
        let database = held_dir.path().join("native.sqlite");
        drop(held);
        let read = Connection::open_with_flags(database, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
        assert_eq!(active_sql_bytes(&read), prior_active_sql);
        assert_eq!(retained_replay(&read), prior_replay);
        assert_eq!(lifecycle_db_bytes(&read), prior_lifecycle);
        drop(read);
        let mut reopened = Node::open_with_authenticated_state(held_dir.path(), settings, 2).unwrap();
        assert_eq!(reopened.recover().unwrap(), target); // original unarmed recovery may also run in open
        assert_eq!(reopened.read_active().unwrap(), final_active);
        assert_eq!(active_sql_bytes(&reopened.db), final_sql);
        assert_eq!(lifecycle_bytes(&reopened), final_lifecycle);
        assert_eq!(retained_replay(&reopened.db), final_replay);
        println!("HIA_AUTH_TERMINAL_CASE wrong-pin-terminal-rollback-original-recover");
        return;
    }
    assert_eq!(res.unwrap(), target);
    if let Some(trace) = actual_trace { assert_eq!(trace, (1, vec![0])); }
    assert_eq!(row(&held), (1,1,None,String::new()));
    assert_eq!(held.read_active().unwrap(), final_active);
    assert_eq!(active_sql_bytes(&held.db), final_sql);
    assert_eq!(lifecycle_bytes(&held), final_lifecycle);
    assert_eq!(retained_replay(&held.db), final_replay);
    drop(held);
    let reopened = Node::open_with_authenticated_state(held_dir.path(), settings, 2).unwrap();
    assert_eq!(row(&reopened), (1,1,None,String::new()));
    assert_eq!(reopened.read_active().unwrap(), final_active);
    assert_eq!(active_sql_bytes(&reopened.db), final_sql);
    assert_eq!(lifecycle_bytes(&reopened), final_lifecycle);
    assert_eq!(retained_replay(&reopened.db), final_replay);
    assert_eq!(reopened.state_at(target).unwrap(), final_target);
    assert_eq!(reopened.state_at(initial.0).unwrap(), final_old);
    println!("HIA_AUTH_TERMINAL_CASE authenticated-fork-terminal-native-cold");
}
