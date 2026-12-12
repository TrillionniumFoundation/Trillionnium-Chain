// Private exact-original cache-miss overlay; no qualification or State verdict.
thread_local! {
    static NATIVE_SCALAR_TRACE: std::cell::RefCell<Option<Vec<u8>>> =
        const { std::cell::RefCell::new(None) };
}

pub(super) fn native_scalar_from_held_blob(bytes: &[u8]) -> Result<Option<Value>> {
    use std::io::Write;
    use std::process::{Command, Stdio};
    if !NATIVE_SCALAR_TRACE.with_borrow(|trace| trace.is_some()) { return Ok(None); }
    fn protocol() -> Error { Error::from("PRIVATE_NATIVE_SQLITE_SCALAR_PROTOCOL") }
    let get = |key| std::env::var_os(key).ok_or_else(protocol);
    let mut child = Command::new(get("TRNM_TEST_NODE_SCALAR_PYTHON")?)
        .args(["-I", "-S", "-B"])
        .arg(get("TRNM_TEST_NODE_SCALAR_WORKER")?)
        .arg(get("TRNM_TEST_NODE_SCALAR_IMAGE")?)
        .arg(get("TRNM_TEST_NODE_SCALAR_SHA")?)
        .env_clear().stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
        .spawn().map_err(|_| protocol())?;
    let sent = child.stdin.take().ok_or_else(protocol)?.write_all(bytes);
    let result = child.wait_with_output().map_err(|_| protocol())?;
    if sent.is_err() || !result.status.success() || !result.stderr.is_empty() || result.stdout.len() != 9 {
        return Err(protocol());
    }
    let tag = result.stdout[0];
    let bits = u64::from_le_bytes(result.stdout[1..9].try_into().map_err(|_| protocol())?);
    let value = match (tag, bits) {
        (0, 0) => None,
        (1, 0) => Some(Value::Null),
        (2, 0) => Some(Value::Bool(false)),
        (3, 0) => Some(Value::Bool(true)),
        (4, n) => Some(Value::Number(serde_json::Number::from(n))),
        (5, n) if (n as i64) < 0 => Some(Value::Number(serde_json::Number::from(n as i64))),
        _ => return Err(protocol()),
    };
    NATIVE_SCALAR_TRACE.with_borrow_mut(|trace| trace.as_mut().unwrap().push(tag));
    Ok(value)
}

#[test]
fn private_native_node_scalar_hit_miss_matches_original_serde() {
    let settings = Settings::development(Some(1)).unwrap();
    let armed = std::env::var_os("TRNM_TEST_NODE_SCALAR_IMAGE").is_some();
    let failure_probe = std::env::var_os("TRNM_TEST_NODE_SCALAR_FAILURE").is_some();
    let scoped = |f: &mut dyn FnMut()| {
        NATIVE_SCALAR_TRACE.with_borrow_mut(|trace| {
            assert!(trace.is_none());
            if armed { *trace = Some(Vec::new()); }
        });
        f();
        NATIVE_SCALAR_TRACE.with_borrow_mut(|trace| trace.take())
    };
    for auth in [false, true] {
        let temp = tempfile::tempdir().unwrap();
        let node = if auth {
            Node::open_with_authenticated_state_and_fault(temp.path(), settings.clone(), 1, None)
        } else {
            Node::open_with_fault(temp.path(), settings.clone(), 1, None)
        }.unwrap();
        let active = node.read_active().unwrap();
        let slot = node.slot().unwrap() + 20;
        let cells = [
            "null", "null", "false", "true", "0", "9223372036854775807",
            "9223372036854775808", "18446744073709551615", "-9223372036854775808",
            "-1", "1.5", "\"plain\"", "[1,true]", "{\"k\":1}",
            "2",
        ];
        for (index, bytes) in cells.into_iter().enumerate() {
            let key = format!("cell-{index:02}");
            node.db.execute("INSERT INTO kv(slot,key,value) VALUES(?,?,?)",
                            rusqlite::params![slot, key, bytes.as_bytes()]).unwrap();
        }
        let mut old_ticks = 0usize;
        let baseline = node.slot_state_with_progress(slot, &mut || { old_ticks += 1; Ok(()) }).unwrap();
        if failure_probe {
            assert!(armed);
            let trace = scoped(&mut || {
                let error = node.slot_state_with_progress(slot, &mut || Ok(())).unwrap_err();
                assert_eq!(error.to_string(), "PRIVATE_NATIVE_SQLITE_SCALAR_PROTOCOL");
            });
            assert!(trace.unwrap().is_empty());
            println!("HIA_NODE_SCALAR_CASE {} native-protocol-refused", if auth { "authenticated" } else {"legacy"});
            continue;
        }
        let mut ticks = 0usize;
        let trace = scoped(&mut || {
            let checked = node.slot_state_with_progress(slot, &mut || { ticks += 1; Ok(()) }).unwrap();
            assert_eq!(checked, baseline);
        });
        // Original checks before querying, before lifting row zero, and at EOF.
        assert_eq!((old_ticks, ticks), (3, 3));
        if let Some(trace) = trace {
            // One cached null hit does not invoke the native decoder. Each
            // unsupported canonical value goes once through untouched serde.
            assert_eq!(trace, [1, 2, 3, 4, 4, 4, 4, 5, 5, 0, 0, 0, 0, 4]);
        } else { assert!(!armed); }
        println!("HIA_NODE_SCALAR_CASE {} original-typed-and-fallback", if auth { "authenticated" } else {"legacy"});
        // This locked Node package does not enable the DA dev-only
        // arbitrary_precision feature. Its original canonical re-encode
        // rejects these two out-of-range decimal representations.
        for (n, bytes) in [
            (1, " 1 "), (2, "-0"), (3, " [1,true]"),
            (4, "18446744073709551616"), (5, "-9223372036854775809"),
        ] {
            let refused_slot = slot + n;
            node.db.execute("INSERT INTO kv(slot,key,value) VALUES(?,?,?)",
                            rusqlite::params![refused_slot, "ordinary", bytes.as_bytes()]).unwrap();
            let baseline = node.slot_state_with_progress(refused_slot, &mut || Ok(())).unwrap_err().to_string();
            assert_eq!(baseline, "STATE_BYTES", "original bytes {bytes:?}");
            let trace = scoped(&mut || {
                let checked = node.slot_state_with_progress(refused_slot, &mut || Ok(())).unwrap_err();
                assert_eq!(checked.to_string(), baseline);
            });
            if let Some(trace) = trace { assert_eq!(trace, [0]); } else { assert!(!armed); }
            println!("HIA_NODE_SCALAR_CASE {} original-refusal-{n}", if auth { "authenticated" } else {"legacy"});
        }
        assert_eq!(node.read_active().unwrap(), active);
    }
}
