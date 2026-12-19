// Fixture-only decoding at the original later replay Some(after) boundary.
thread_local! {
    static NATIVE_REPLAY_TRACE: std::cell::RefCell<Option<Vec<u8>>> =
        const { std::cell::RefCell::new(None) };
}

pub(super) fn replay_held_after(bytes: &[u8]) -> Result<Value> {
    let armed = NATIVE_REPLAY_TRACE.with_borrow(|t| t.is_some());
    if armed {
        let (mode, value) = match (bytes.len() <= 4096, bytes.first()) {
            (true, Some(b'{')) => (1, native_object_from_held_blob(bytes).map_err(Error::local_integrity)?),
            (true, Some(b'-' | b'0'..=b'9' | b'n' | b'f' | b't')) =>
                (2, native_scalar_from_held_blob(bytes).map_err(Error::local_integrity)?),
            _ => (0, None),
        };
        if let Some(value) = value {
            NATIVE_REPLAY_TRACE.with_borrow_mut(|t| t.as_mut().unwrap().push(mode));
            return Ok(value);
        }
        NATIVE_REPLAY_TRACE.with_borrow_mut(|t| t.as_mut().unwrap().push(0));
    }
    serde_json::from_slice(bytes).map_err(|error| Error::from(error).local_integrity())
}

fn scoped_native_replay<T>(armed: bool, run: impl FnOnce() -> T)
    -> (T, Option<(Vec<u8>, Vec<(bool, bool)>, Vec<u8>)>)
{
    assert!(!NATIVE_REPLAY_TRACE.with_borrow(|t| t.is_some()));
    assert!(!NATIVE_OBJECT_TRACE.with_borrow(|t| t.is_some()));
    assert!(!NATIVE_SCALAR_TRACE.with_borrow(|t| t.is_some()));
    if armed {
        NATIVE_REPLAY_TRACE.with_borrow_mut(|t| *t = Some(Vec::new()));
        NATIVE_OBJECT_TRACE.with_borrow_mut(|t| *t = Some(Vec::new()));
        NATIVE_SCALAR_TRACE.with_borrow_mut(|t| *t = Some(Vec::new()));
    }
    let result = run();
    let replay = NATIVE_REPLAY_TRACE.with_borrow_mut(|t| t.take());
    let object = NATIVE_OBJECT_TRACE.with_borrow_mut(|t| t.take());
    let scalar = NATIVE_SCALAR_TRACE.with_borrow_mut(|t| t.take());
    let trace = replay.map(|r| (r, object.unwrap(), scalar.unwrap()));
    (result, trace)
}

#[test]
fn private_native_node_historical_after_replay_matches_original() {
    let armed = std::env::var_os("TRNM_TEST_NODE_REPLAY").is_some();
    let settings = Settings::development(Some(1)).unwrap();
    for auth in [false, true] {
        let profile = if auth { "authenticated" } else {"legacy"};
        let directory = tempfile::tempdir().unwrap();
        let mut node = if auth {
            Node::open_with_authenticated_state_and_fault(directory.path(), settings.clone(), 1, None)
        } else {
            Node::open_with_fault(directory.path(), settings.clone(), 1, None)
        }.unwrap();
        let origin = node.read_active().unwrap();
        let first = make(&node, origin.0, 1, 1, vec![transfer(&node)]);
        let target = node.admit(&first, 100_000).unwrap();
        assert_ne!(target, origin.0);
        assert_eq!(node.active().unwrap(), (origin.0, origin.1));
        // This target's original full Auth snapshot is naturally evicted, not
        // altered by the test. Later blocks are ordinary empty successors
        // and never become active. Only height one is replayed.
        let mut later = target;
        let original_state = node.state_at(target).unwrap();
        assert!(original_state.iter().any(|(k, v)| k.starts_with("account:")
            && origin.2.get(k) != Some(v)));
        if auth {
            for height in 2..=65 {
                let block = make(&node, later, height, 1, Vec::new());
                later = node.admit(&block, 100_000).unwrap();
            }
        }
        let snapshot_count = |block: Hash| node.db.query_row::<u64, _, _>(
            "SELECT COUNT(*) FROM snapshots WHERE block=?",
            [block.as_slice()], |row| row.get(0)).unwrap();
        assert_eq!(snapshot_count(target), 0);
        assert_eq!(snapshot_count(origin.0), 1);
        if auth { assert_eq!(snapshot_count(later), 1); }
        assert_eq!(node.active().unwrap(), (origin.0, origin.1));
        let mut control_ticks = 0usize;
        assert_eq!(node.state_at_with_progress(target, &mut || {
            control_ticks += 1;
            Ok(())
        }).unwrap(), original_state);
        let mut native_ticks = 0usize;
        let (applied, trace) = scoped_native_replay(armed, || {
            node.state_at_with_progress(target, &mut || {
                native_ticks += 1;
                Ok(())
            })
        });
        assert_eq!(applied.unwrap(), original_state);
        assert!(control_ticks > 0 && native_ticks > 0);
        if let Some((replay, object, _)) = trace {
            if auth {
                let ((applied, moved_trace), carried) = scoped_auth_replay_carry(|| {
                    scoped_native_replay(true, || node.state_at(target))
                });
                assert_eq!(applied.unwrap(), original_state);
                assert_eq!(carried.0, carried.1, "each exact early BLOB ordinal feeds one late value");
                assert!(!carried.0.is_empty());
                let (late, objects, _) = moved_trace.unwrap();
                assert!(objects.contains(&(true, true)), "actual authenticated account decoded at acquisition");
                assert_eq!(late.len() + carried.0.len(), replay.len(),
                           "no carried after BLOB invoked the later parser");
                auth_replay_carry_original_controls();
                println!("HIA_NODE_AUTH_CARRY_CASE actual-consumed-before-late-and-five-controls");
            }
            assert!(replay.contains(&1), "expected typed object consumed by replay");
            assert!(object.contains(&(true, true)), "expected actual account object replayed");
        }
        assert_eq!(node.read_active().unwrap(), origin);
        println!("HIA_NODE_REPLAY_CASE {profile} inactive-transfer-exact");
    }

    // Same after decoder fallback, inert read-only byte inputs, not retained
    // database-row repairs. Historical Legacy parses rather than demanding
    // original canonical equality here; preserve that original distinction.
    let oversize = format!("{}0", " ".repeat(4096));
    let cases: [(&[u8], u8); 9] = [
        (br#"{"balance":10,"nonce":1}"#, 1),
        (b"-9223372036854775808", 2),
        (b"true", 2),
        (br#"{"nonce":1, "balance":10}"#, 0),
        (br#"{"a":[1,true]}"#, 0),
        (b"  0  ", 0),
        (oversize.as_bytes(), 0),
        (br#"{"a":  }"#, 0),
        (b"fal", 0),
    ];
    for (i, (bytes, expected_mode)) in cases.into_iter().enumerate() {
        let original = serde_json::from_slice::<Value>(bytes)
            .map_err(|e| Error::from(e).local_integrity());
        let (actual, trace) = scoped_native_replay(armed, || replay_held_after(bytes));
        match (actual, original) {
            (Ok(actual), Ok(original)) => assert_eq!(actual, original),
            (Err(actual), Err(original)) => {
                assert_eq!(actual.to_string(), original.to_string());
                assert_eq!(actual.requires_owner_stop(), original.requires_owner_stop());
            }
            _ => panic!("original historical decode outcome changed"),
        }
        if let Some((replay, _, _)) = trace { assert_eq!(replay, [expected_mode]); }
        println!("HIA_NODE_REPLAY_CASE typed-after-case-{i}");
    }
}
