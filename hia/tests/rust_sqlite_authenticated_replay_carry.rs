// Diagnostic only; the sidecar itself is explicitly passed by value in the Rust owner.
type AuthReplayEvent = (usize, Hash);
type AuthReplayTrace = (Vec<AuthReplayEvent>, Vec<AuthReplayEvent>);
thread_local! {
    static AUTH_REPLAY_TRACE: std::cell::RefCell<Option<AuthReplayTrace>> =
        const { std::cell::RefCell::new(None) };
}

pub(super) fn auth_replay_carry_is_armed() -> bool {
    AUTH_REPLAY_TRACE.with_borrow(|trace| trace.is_some())
}

pub(super) fn native_typed_early_after(ordinal: usize, bytes: &[u8]) -> Result<Option<Value>> {
    let value = match bytes.first() {
        Some(b'{') => native_object_from_held_blob(bytes)?,
        Some(b'-' | b'0'..=b'9' | b'n' | b'f' | b't') => native_scalar_from_held_blob(bytes)?,
        _ => None,
    };
    if value.is_some() {
        let event = (ordinal, hash(b"private-auth-replay-after-trace", &[bytes]));
        AUTH_REPLAY_TRACE.with_borrow_mut(|trace| trace.as_mut().unwrap().0.push(event));
    }
    Ok(value)
}

pub(super) fn trace_auth_replay_consumed(ordinal: usize, bytes: &[u8]) {
    let event = (ordinal, hash(b"private-auth-replay-after-trace", &[bytes]));
    AUTH_REPLAY_TRACE.with_borrow_mut(|trace| trace.as_mut().unwrap().1.push(event));
}

fn scoped_auth_replay_carry<T>(run: impl FnOnce() -> T) -> (T, AuthReplayTrace) {
    AUTH_REPLAY_TRACE.with_borrow_mut(|trace| {
        assert!(trace.is_none());
        *trace = Some((Vec::new(), Vec::new()));
    });
    let result = run();
    let trace = AUTH_REPLAY_TRACE.with_borrow_mut(|trace| trace.take()).unwrap();
    (result, trace)
}

fn auth_replay_carry_original_controls() {
    // Standalone inert ordinary SQLite shape, not a retained Node DB or owner.
    let db = Connection::open_in_memory().unwrap();
    db.execute_batch(
        "CREATE TABLE deltas(block BLOB, key TEXT, before BLOB, after BLOB, PRIMARY KEY(block,key));"
    ).unwrap();
    let insert = |id: Hash, key: &str, before: Option<&[u8]>, after: &[u8]| {
        db.execute("INSERT INTO deltas VALUES(?,?,?,?)",
                   params![id.as_slice(), key, before, after]).unwrap();
    };
    let bad_before = [1; 32];
    insert(bad_before, "a", Some(b" 0"), b"1");
    let fallback = [2; 32];
    insert(fallback, "a", None, b"{\"a\":[1,true]}");
    insert(fallback, "b", Some(b"0"), b"1");
    let wide = [3; 32];
    for i in 0..5 {
        let after = format!("{{\"{}\":0}}", "x".repeat(4090));
        insert(wide, &format!("a-{i}"), None, after.as_bytes());
    }
    let row_cap = [4; 32];
    for i in 0..33 {
        insert(row_cap, &format!("a-{i:02}"), None, b"1");
    }
    let bad_later_after = [5; 32];
    insert(bad_later_after, "a", None, b"1");
    insert(bad_later_after, "b", None, b" 2");
    for (id, typed_count) in [(bad_before, 0), (fallback, 1), (wide, 4),
                               (row_cap, 32), (bad_later_after, 1)] {
        let previous = native_authenticated::deltas_with_progress(&db, id, &mut || Ok(()));
        let ((actual, _), trace) = scoped_auth_replay_carry(|| {
            scoped_native_replay(true, || {
                native_authenticated::deltas_with_replay_after(&db, id, &mut || Ok(()))
            })
        });
        if id == bad_before || id == bad_later_after {
            let old = previous.unwrap_err();
            let new = actual.unwrap_err();
            assert_eq!(old.to_string(), "NATIVE_STATE_DELTA_BYTES");
            assert_eq!(new.to_string(), old.to_string());
            assert_eq!(new.requires_owner_stop(), old.requires_owner_stop());
        } else {
            let (raw, typed) = actual.unwrap();
            assert_eq!(raw, previous.unwrap());
            assert_eq!(typed.len(), typed_count);
            for (ordinal, value) in typed {
                assert_eq!(
                    value, serde_json::from_slice::<Value>(raw[ordinal].2.as_ref().unwrap()).unwrap()
                );
            }
        }
        assert_eq!(trace.0.len(), typed_count);
        assert!(trace.1.is_empty(), "collector does not publish replay state");
    }
}
