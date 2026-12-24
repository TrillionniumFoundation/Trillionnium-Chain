// Private comparison at the exact held original SQLite row; never a State/root verdict.
thread_local! {
    static NATIVE_ROW_TRACE: std::cell::RefCell<Option<Vec<(char, bool)>>> =
        const { std::cell::RefCell::new(None) };
}

fn native_row_event(mode: char, original: bool, payload: impl FnOnce() -> Vec<u8>) -> bool {
    use std::io::Write;
    use std::process::{Command, Stdio};
    let armed = NATIVE_ROW_TRACE.with_borrow_mut(|trace| {
        if let Some(trace) = trace { trace.push((mode, original)); true } else { false }
    });
    if !armed { return original; }
    let frame = payload();
    let value = |key| std::env::var_os(key).expect("bound private row comparator carrier");
    let mut child = Command::new(value("TRNM_TEST_NODE_ROW_PYTHON"))
        .args(["-I", "-S", "-B"])
        .arg(value("TRNM_TEST_NODE_ROW_WORKER"))
        .arg(value("TRNM_TEST_NODE_ROW_IMAGE"))
        .arg(value("TRNM_TEST_NODE_ROW_SHA"))
        .env_clear().stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
        .spawn().unwrap();
    let sent = child.stdin.take().unwrap().write_all(&frame);
    let observed = child.wait_with_output().unwrap();
    sent.unwrap();
    assert!(observed.status.success() && observed.stderr.is_empty(), "{observed:?}");
    let native = match observed.stdout.as_slice() {
        [0] => false,
        [1] => true,
        _ => panic!("wrong native row boolean"),
    };
    assert_eq!(native, original);
    native
}

pub(super) fn native_row_dimensions(count: usize, max: usize, key_len: i64, value_len: i64) -> bool {
    let original = count < max && (0..=160).contains(&key_len) && (0..=4096).contains(&value_len);
    native_row_event('D', original, || {
        let mut frame = vec![0];
        frame.extend_from_slice(&(count as u64).to_le_bytes());
        frame.extend_from_slice(&(max as u64).to_le_bytes());
        frame.extend_from_slice(&key_len.to_le_bytes());
        frame.extend_from_slice(&value_len.to_le_bytes());
        frame
    })
}

pub(super) fn native_row_reuse(previous: Option<&[u8]>, current: &[u8]) -> bool {
    let original = previous.is_some_and(|bytes| bytes == current);
    native_row_event('R', original, || {
        let before = previous.unwrap_or_default();
        assert!(before.len() <= 4096 && current.len() <= 4096);
        let mut frame = vec![1, u8::from(previous.is_some())];
        frame.extend_from_slice(&(before.len() as u16).to_le_bytes());
        frame.extend_from_slice(&(current.len() as u16).to_le_bytes());
        frame.extend_from_slice(before);
        frame.extend_from_slice(current);
        frame
    })
}

#[test]
fn private_native_node_row_checks_keep_original_sqlite_scan() {
    let settings = Settings::development(Some(1)).unwrap();
    let armed = std::env::var_os("TRNM_TEST_NODE_ROW_IMAGE").is_some();
    assert!(settings.initial.len() <= 32);
    let scoped = |f: &mut dyn FnMut()| {
        NATIVE_ROW_TRACE.with_borrow_mut(|trace| {
            assert!(trace.is_none());
            if armed { *trace = Some(Vec::new()); }
        });
        f();
        NATIVE_ROW_TRACE.with_borrow_mut(|trace| trace.take())
    };
    for auth in [false, true] {
        let root = tempfile::tempdir().unwrap();
        let node = if auth {
            Node::open_with_authenticated_state_and_fault(root.path(), settings.clone(), 1, None)
        } else {
            Node::open_with_fault(root.path(), settings.clone(), 1, None)
        }.unwrap();
        let expected = node.read_active().unwrap();
        assert_eq!(expected.2, settings.initial);
        let mut progress = 0usize;
        let trace = scoped(&mut || {
            let active = node.read_active_with_progress(&mut || { progress += 1; Ok(()) }).unwrap();
            assert_eq!(active, expected);
        });
        assert!(progress >= 5);
        if let Some(trace) = trace {
            let canonical: Vec<_> = settings.initial.values().map(|v| serde_json::to_vec(v).unwrap()).collect();
            let want: Vec<_> = canonical.iter().enumerate().flat_map(|(n, bytes)| [
                ('D', true),
                ('R', n > 0 && canonical[n - 1] == *bytes)
            ]).collect();
            assert_eq!(trace, want);
        } else {
            assert!(!armed);
        }
        println!("HIA_NODE_ROW_CASE {} active-original", if auth { "authenticated" } else { "legacy" });

        // This unreferenced scratch slot belongs solely to a disposable test DB.
        // Its rows are ordinary typed TEXT/BLOB fixtures, not an active view or root.
        let slot = node.slot().unwrap() + 10;
        for (key, bytes) in [("a", b"true".as_slice()), ("b", b"true"), ("c", b"false"), ("d", b"true")] {
            node.db.execute("INSERT INTO kv(slot,key,value) VALUES(?,?,?)", rusqlite::params![slot, key, bytes]).unwrap();
        }
        let mut scan_progress = 0usize;
        let trace = scoped(&mut || {
            let result = node.slot_state_with_progress(slot, &mut || { scan_progress += 1; Ok(()) }).unwrap();
            assert_eq!(result.into_iter().collect::<Vec<_>>(), [
                ("a".to_owned(), Value::Bool(true)), ("b".to_owned(), Value::Bool(true)),
                ("c".to_owned(), Value::Bool(false)), ("d".to_owned(), Value::Bool(true)),
            ]);
        });
        assert_eq!(scan_progress, 3);
        if let Some(trace) = trace {
            assert_eq!(trace, [('D', true), ('R', false), ('D', true), ('R', true),
                               ('D', true), ('R', false), ('D', true), ('R', false)]);
        } else { assert!(!armed); }
        println!("HIA_NODE_ROW_CASE {} adjacent-canonical", if auth { "authenticated" } else { "legacy" });

        for (n, key, bytes) in [(1, "z".repeat(161), b"true".to_vec()),
                                (2, "ordinary".into(), format!("\"{}\"", "x".repeat(4095)).into_bytes())] {
            let isolated = slot + n;
            node.db.execute("INSERT INTO kv(slot,key,value) VALUES(?,?,?)", rusqlite::params![isolated, key, bytes]).unwrap();
            let mut progress = 0;
            let trace = scoped(&mut || {
                let err = node.slot_state_with_progress(isolated, &mut || { progress += 1; Ok(()) }).unwrap_err();
                assert_eq!(err.to_string(), "STATE_BYTES");
            });
            assert_eq!(progress, 2);
            if let Some(trace) = trace { assert_eq!(trace, [('D', false)]); }
            else { assert!(!armed); }
            println!("HIA_NODE_ROW_CASE {} dimensions-refused-{n}", if auth { "authenticated" } else { "legacy" });
        }
        assert_eq!(node.read_active().unwrap(), expected);
    }
}
