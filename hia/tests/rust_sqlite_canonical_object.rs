// Fixture-only materialization of the native typed object; the input BLOB is held by SQLite.
thread_local! {
    static NATIVE_OBJECT_TRACE: std::cell::RefCell<Option<Vec<(bool, bool)>>> =
        const { std::cell::RefCell::new(None) };
}

pub(super) fn native_object_from_held_blob(bytes: &[u8]) -> Result<Option<Value>> {
    use std::io::Write;
    use std::process::{Command, Stdio};
    if bytes.first() != Some(&b'{') || !NATIVE_OBJECT_TRACE.with_borrow(|trace| trace.is_some()) {
        return Ok(None);
    }
    fn protocol() -> Error { Error::from("PRIVATE_NATIVE_SQLITE_OBJECT_PROTOCOL") }
    let get = |key| std::env::var_os(key).ok_or_else(protocol);
    let mut child = Command::new(get("TRNM_TEST_NODE_OBJECT_PYTHON")?)
        .args(["-I", "-S", "-B"])
        .arg(get("TRNM_TEST_NODE_OBJECT_WORKER")?)
        .arg(get("TRNM_TEST_NODE_OBJECT_IMAGE")?)
        .arg(get("TRNM_TEST_NODE_OBJECT_SHA")?)
        .env_clear().stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
        .spawn().map_err(|_| protocol())?;
    let sent = child.stdin.take().ok_or_else(protocol)?.write_all(bytes);
    let response = child.wait_with_output().map_err(|_| protocol())?;
    if sent.is_err() || !response.status.success() || !response.stderr.is_empty() {
        return Err(protocol());
    }
    if response.stdout == [255] {
        NATIVE_OBJECT_TRACE.with_borrow_mut(|t| t.as_mut().unwrap().push((false, false)));
        return Ok(None);
    }
    let count = usize::from(*response.stdout.first().ok_or_else(protocol)?);
    if count > 32 || response.stdout.len() != 1 + count * 13 {
        return Err(protocol());
    }
    let mut map = serde_json::Map::new();
    let mut previous: Option<&str> = None;
    for record in response.stdout[1..].chunks_exact(13) {
        let start = usize::from(u16::from_le_bytes([record[0], record[1]]));
        let width = usize::from(u16::from_le_bytes([record[2], record[3]]));
        let key = std::str::from_utf8(bytes.get(start..start + width).ok_or_else(protocol)?)
            .map_err(|_| protocol())?;
        if previous.is_some_and(|old| old >= key) { return Err(protocol()); }
        previous = Some(key);
        let value = match (record[4], u64::from_le_bytes(record[5..13].try_into().map_err(|_| protocol())?)) {
            (1, 0) => Value::Null,
            (2, 0) => Value::Bool(false),
            (3, 0) => Value::Bool(true),
            (4, n) => Value::Number(serde_json::Number::from(n)),
            (5, n) if (n as i64) < 0 => Value::Number(serde_json::Number::from(n as i64)),
            _ => return Err(protocol()),
        };
        if map.insert(key.to_owned(), value).is_some() { return Err(protocol()); }
    }
    let account = map.len() == 2 && map.get("balance").is_some_and(Value::is_u64)
        && map.get("nonce").is_some_and(Value::is_u64);
    NATIVE_OBJECT_TRACE.with_borrow_mut(|t| t.as_mut().unwrap().push((true, account)));
    Ok(Some(Value::Object(map)))
}

#[test]
fn private_native_node_object_real_active_and_flat_matches_original() {
    let settings = Settings::development(Some(1)).unwrap();
    let armed = std::env::var_os("TRNM_TEST_NODE_OBJECT_IMAGE").is_some();
    let bad_pin = std::env::var_os("TRNM_TEST_NODE_OBJECT_FAILURE").is_some();
    let scoped = |test: &mut dyn FnMut()| {
        NATIVE_OBJECT_TRACE.with_borrow_mut(|trace| {
            assert!(trace.is_none());
            if armed { *trace = Some(Vec::new()); }
        });
        test();
        NATIVE_OBJECT_TRACE.with_borrow_mut(|trace| trace.take())
    };
    for auth in [false, true] {
        let profile = if auth { "authenticated" } else { "legacy" };
        let temp = tempfile::tempdir().unwrap();
        let node = if auth {
            Node::open_with_authenticated_state_and_fault(temp.path(), settings.clone(), 1, None)
        } else {
            Node::open_with_fault(temp.path(), settings.clone(), 1, None)
        }.unwrap();
        let baseline = node.read_active().unwrap();
        assert!(baseline.2.iter().any(|(key, value)| key.starts_with("account:")
            && value.get("balance").is_some_and(Value::is_u64)
            && value.get("nonce").is_some_and(Value::is_u64)));
        let active_trace = scoped(&mut || {
            if bad_pin {
                assert_eq!(node.read_active().unwrap_err().to_string(), "PRIVATE_NATIVE_SQLITE_OBJECT_PROTOCOL");
            } else {
                assert_eq!(node.read_active().unwrap(), baseline);
            }
        });
        if bad_pin {
            assert_eq!(active_trace, Some(Vec::new()));
            println!("HIA_NODE_OBJECT_CASE {profile} native-protocol-refused");
            continue;
        }
        if let Some(trace) = active_trace { assert!(trace.contains(&(true, true))); }
        println!("HIA_NODE_OBJECT_CASE {profile} active-account-exact");
        let slot = node.slot().unwrap() + 20;
        let cells = [
            r#"{}"#, r#"{}"#, r#"{"":0,"a":null,"aa":false,"é":true,"雪":-9223372036854775808,"🙂":18446744073709551615}"#,
            r#"{"a":9223372036854775807,"b":9223372036854775808}"#,
            r#"{"a":[1,true]}"#, r#"{"a":{"b":1}}"#, r#"{"a":1.5}"#, r#"{"a":"plain"}"#,
            r#"{"a\n":"escape"}"#,
        ];
        for (index, bytes) in cells.into_iter().enumerate() {
            node.db.execute("INSERT INTO kv(slot,key,value) VALUES(?,?,?)",
                            rusqlite::params![slot, format!("object-{index:02}"), bytes.as_bytes()]).unwrap();
        }
        let mut old_ticks = 0usize;
        let expected = node.slot_state_with_progress(slot, &mut || { old_ticks += 1; Ok(()) }).unwrap();
        let mut new_ticks = 0usize;
        let trace = scoped(&mut || {
            let actual = node.slot_state_with_progress(slot, &mut || { new_ticks += 1; Ok(()) }).unwrap();
            assert_eq!(actual, expected);
        });
        assert_eq!(old_ticks, new_ticks);
        if let Some(trace) = trace {
            assert_eq!(trace, [(true, false), (true, false), (true, false),
                               (false, false), (false, false), (false, false), (false, false), (false, false)]);
        }
        println!("HIA_NODE_OBJECT_CASE {profile} typed-fallback-cache-exact");
        for (i, bytes) in [
            r#"{"b":1,"a":2}"#, r#"{"a":1,"a":2}"#, r#"{ "a":1}"#, r#"{"a":-0}"#,
            r#"{"a":18446744073709551616}"#, r#"{"a":-9223372036854775809}"#,
        ].into_iter().enumerate() {
            let refused = slot + i as u64 + 1;
            node.db.execute("INSERT INTO kv(slot,key,value) VALUES(?,?,?)",
                            rusqlite::params![refused, "object", bytes.as_bytes()]).unwrap();
            let old_error = node.slot_state_with_progress(refused, &mut || Ok(())).unwrap_err().to_string();
            assert_eq!(old_error, "STATE_BYTES");
            let trace = scoped(&mut || {
                assert_eq!(node.slot_state_with_progress(refused, &mut || Ok(())).unwrap_err().to_string(), old_error);
            });
            if let Some(trace) = trace { assert_eq!(trace, [(false, false)]); }
            println!("HIA_NODE_OBJECT_CASE {profile} serde-refused-{i}");
        }
    }
}
