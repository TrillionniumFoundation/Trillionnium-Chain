// Private armed actual Node admission serializer. No database/owner in the native carrier.
type DeltaEncodeEvent = (String, bool, Hash);
thread_local! {
    static NATIVE_DELTA_ENCODE: std::cell::RefCell<Option<Vec<DeltaEncodeEvent>>> =
        const { std::cell::RefCell::new(None) };
}

const DELTA_JVT_LIMIT: usize = 680;
const DELTA_JVT_DEPTH: usize = 8;

fn append_delta_tape(out: &mut Vec<u8>, bytes: &[u8]) -> Option<()> {
    if bytes.len() > DELTA_JVT_LIMIT - out.len() { return None; }
    out.extend_from_slice(bytes);
    Some(())
}
fn delta_typed_node(value: &Value, out: &mut Vec<u8>, depth: usize) -> Option<()> {
    if depth > DELTA_JVT_DEPTH { return None; }
    let tag = match value {
        Value::Null => 0, Value::Bool(false) => 1, Value::Bool(true) => 2,
        Value::Number(n) if n.is_u64() => 3,
        Value::Number(n) if n.is_i64() => 4,
        Value::Number(_) => return None,
        Value::String(_) => 6, Value::Array(_) => 7, Value::Object(_) => 8,
    };
    append_delta_tape(out, &[tag, 0, 0, 0, 0])?;
    let start = out.len();
    match value {
        Value::Null | Value::Bool(_) => {},
        Value::Number(n) => {
            let bytes = if tag == 3 { n.as_u64()?.to_le_bytes() } else { n.as_i64()?.to_le_bytes() };
            append_delta_tape(out, &bytes)?;
        }
        Value::String(s) => {
            if s.len() > DELTA_JVT_LIMIT - out.len() || !s.is_ascii() { return None; }
            append_delta_tape(out, s.as_bytes())?;
        }
        Value::Array(a) => {
            append_delta_tape(out, &u32::try_from(a.len()).ok()?.to_le_bytes())?;
            for child in a { delta_typed_node(child, out, depth + 1)?; }
        }
        Value::Object(o) => {
            append_delta_tape(out, &u32::try_from(o.len()).ok()?.to_le_bytes())?;
            for (key, child) in o {
                if key.len() > DELTA_JVT_LIMIT - out.len() || !key.is_ascii() { return None; }
                append_delta_tape(out, &u32::try_from(key.len()).ok()?.to_le_bytes())?;
                append_delta_tape(out, key.as_bytes())?;
                delta_typed_node(child, out, depth + 1)?;
            }
        }
    }
    let length = u32::try_from(out.len() - start).ok()?;
    out[start - 4..start].copy_from_slice(&length.to_le_bytes());
    Some(())
}

fn digest_delta_blob(bytes: &[u8]) -> Hash { hash(b"private-node-delta-encoded", &[bytes]) }

pub(super) fn native_admission_canonical(value: &Value, key: &str, after: bool) -> Result<Vec<u8>> {
    use std::io::Write;
    use std::process::{Command, Stdio};
    if !NATIVE_DELTA_ENCODE.with_borrow(|t| t.is_some()) { return canonical(value); }
    let mut frame = b"JVT1".to_vec();
    if delta_typed_node(value, &mut frame, 0).is_none() { return canonical(value); }
    fn protocol() -> Error { Error::from("PRIVATE_NATIVE_ADMISSION_DELTA_PROTOCOL").local_integrity() }
    let get = |key| std::env::var_os(key).ok_or_else(protocol);
    let mut child = Command::new(get("TRNM_TEST_NODE_DELTA_ENCODE_PYTHON")?)
        .args(["-I", "-S", "-B"])
        .arg(get("TRNM_TEST_NODE_DELTA_ENCODE_WORKER")?)
        .arg(get("TRNM_TEST_NODE_DELTA_ENCODE_IMAGE")?)
        .arg(get("TRNM_TEST_NODE_DELTA_ENCODE_SHA")?)
        .env_clear().stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
        .spawn().map_err(|_| protocol())?;
    let sent = child.stdin.take().ok_or_else(protocol)?.write_all(&frame);
    let response = child.wait_with_output().map_err(|_| protocol())?;
    if sent.is_err() || !response.status.success() || !response.stderr.is_empty()
        || !(1..=4096).contains(&response.stdout.len()) {
        return Err(protocol());
    }
    NATIVE_DELTA_ENCODE.with_borrow_mut(|t| {
        t.as_mut().unwrap().push((key.to_owned(), after, digest_delta_blob(&response.stdout)));
    });
    Ok(response.stdout)
}

fn scoped_admission_encode<T>(armed: bool, run: impl FnOnce() -> T) -> (T, Option<Vec<DeltaEncodeEvent>>) {
    NATIVE_DELTA_ENCODE.with_borrow_mut(|t| {
        assert!(t.is_none());
        *t = armed.then(Vec::new);
    });
    let result = run();
    let trace = NATIVE_DELTA_ENCODE.with_borrow_mut(|t| t.take());
    (result, trace)
}

#[test]
fn private_native_node_admission_delta_encode_matches_original_transaction() {
    let armed = std::env::var_os("TRNM_TEST_NODE_DELTA_ENCODE_IMAGE").is_some();
    let bad_pin = std::env::var_os("TRNM_TEST_NODE_DELTA_ENCODE_BAD_PIN").is_some();
    for auth in [false, true] {
        let profile = if auth { "authenticated" } else { "legacy" };
        let settings = Settings::development(Some(1)).unwrap();
        let open = |path: &Path| if auth {
            Node::open_with_authenticated_state_and_fault(path, settings.clone(), 1, None)
        } else {
            Node::open_with_fault(path, settings.clone(), 1, None)
        };
        let old_root = tempfile::tempdir().unwrap();
        let held_root = tempfile::tempdir().unwrap();
        let mut original = open(old_root.path()).unwrap();
        let mut held = open(held_root.path()).unwrap();
        let initial = original.read_active().unwrap();
        assert_eq!(held.read_active().unwrap(), initial);
        let packet = make(&original, initial.0, 1, 1, vec![transfer(&original)]);
        let id = packet.id().unwrap();
        let counts = |node: &Node| {
            ["blocks", "deltas", "ancestry_jump", "snapshots", "kv", "events", "steps", "reorg"]
                .map(|table| node.db.query_row::<u64, _, _>(
                    &format!("SELECT COUNT(*) FROM {table}"), [], |row| row.get(0)).unwrap())
        };
        let rows = |node: &Node| node.delta_rows(id).unwrap();
        let initial_counts = counts(&held);
        assert_eq!(counts(&original), initial_counts);
        assert_eq!(original.admit(&packet, 100_000).unwrap(), id);
        let old_rows = rows(&original);
        let old_state = original.state_at(id).unwrap();
        assert!(old_rows.iter().any(|(key, before, after)|
            key.starts_with("account:") && before.is_some() && after.is_some()));
        let (result, trace) = scoped_admission_encode(armed, || held.admit(&packet, 100_000));
        if bad_pin {
            assert_eq!(result.unwrap_err().to_string(), "PRIVATE_NATIVE_ADMISSION_DELTA_PROTOCOL");
            assert_eq!(trace, Some(Vec::new()));
            assert_eq!(counts(&held), initial_counts);
            assert!(held.record(id).is_err());
            assert_eq!(held.read_active().unwrap(), initial);
            drop(held);
            let reopened = open(held_root.path()).unwrap();
            assert_eq!(counts(&reopened), initial_counts);
            assert!(reopened.record(id).is_err());
            println!("HIA_NODE_DELTA_ENCODE_CASE {profile} pin-refused-rollback");
            continue;
        }
        assert_eq!(result.unwrap(), id);
        assert_eq!(counts(&original), counts(&held));
        assert_eq!(rows(&held), old_rows);
        assert_eq!(held.state_at(id).unwrap(), old_state);
        assert_eq!(held.read_active().unwrap(), initial);
        assert_eq!(original.read_active().unwrap(), initial);
        if let Some(trace) = trace {
            let witness = old_rows.iter().flat_map(|(key, before, after)| {
                [before, after].into_iter().enumerate().filter_map(|(side, value)|
                    value.as_ref().map(|bytes| (key.clone(), side == 1, digest_delta_blob(bytes))))
            }).collect::<Vec<_>>();
            assert_eq!(trace, witness, "every actual persisted before/after BLOB encoded once in SQL order");
        }
        let block = held.packet(id).unwrap().encode_for_settings(&settings).unwrap();
        assert_eq!(block, original.packet(id).unwrap().encode_for_settings(&settings).unwrap());
        drop(held);
        drop(original);
        let old_reopened = open(old_root.path()).unwrap();
        let reopened = open(held_root.path()).unwrap();
        assert_eq!(old_reopened.packet(id).unwrap().encode_for_settings(&settings).unwrap(), block);
        assert_eq!(reopened.packet(id).unwrap().encode_for_settings(&settings).unwrap(), block);
        assert_eq!(rows(&old_reopened), old_rows);
        assert_eq!(rows(&reopened), old_rows);
        assert_eq!(old_reopened.state_at(id).unwrap(), old_state);
        assert_eq!(reopened.state_at(id).unwrap(), old_state);
        // Cold open may reconcile an eligible committed tip. Preserve the
        // original independent cold outcome, not the prior hot tuple.
        assert_eq!(reopened.read_active().unwrap(), old_reopened.read_active().unwrap());
        println!("HIA_NODE_DELTA_ENCODE_CASE {profile} exact-before-after-cold");

        for trial in [false, armed] {
            let temp = tempfile::tempdir().unwrap();
            let mut node = open(temp.path()).unwrap();
            let prior_counts = counts(&node);
            let reached = std::sync::atomic::AtomicBool::new(false);
            let checked = WorkCheckedPacket::verify(packet.clone()).unwrap();
            let (result, trace) = scoped_admission_encode(trial, || {
                node.admit_work_checked_with_progress(checked, 100_000, &|point| {
                    if point == ExecutionProgress::BeforeDurableCommit {
                        reached.store(true, std::sync::atomic::Ordering::Relaxed);
                        Err("PUBLIC_REQUEST_CANCELLED".into())
                    } else {
                        Ok(())
                    }
                })
            });
            assert!(reached.load(std::sync::atomic::Ordering::Relaxed));
            assert_eq!(result.unwrap_err().to_string(), "PUBLIC_REQUEST_CANCELLED");
            if let Some(trace) = trace { assert!(!trace.is_empty()); }
            assert_eq!(counts(&node), prior_counts);
            assert!(node.record(id).is_err());
            assert!(rows(&node).is_empty());
            assert_eq!(node.read_active().unwrap(), initial);
            drop(node);
            let reopened = open(temp.path()).unwrap();
            assert_eq!(counts(&reopened), prior_counts);
            assert!(reopened.record(id).is_err());
            assert!(rows(&reopened).is_empty());
            assert_eq!(reopened.read_active().unwrap(), initial);
        }
        println!("HIA_NODE_DELTA_ENCODE_CASE {profile} original-staged-cancel-cold");
    }
    if bad_pin { return; }
    let cases = [
        (serde_json::json!({"":null,"a":[false,true,-9223372036854775808_i64,18446744073709551615_u64],"z":"x\n\\\""}), true),
        (serde_json::json!(1.5), false),
        (serde_json::json!({"é":1}), false),
        (serde_json::json!("é"), false),
        (serde_json::json!("\u{0000}".repeat(671)), true),
        (serde_json::json!("\u{0000}".repeat(672)), false),
        (serde_json::json!([[[[[[[[[0]]]]]]]]]), false),
    ];
    for (index, (value, supported)) in cases.into_iter().enumerate() {
        let original = canonical(&value).unwrap();
        let (candidate, trace) = scoped_admission_encode(armed, || native_admission_canonical(&value, "inert", false));
        assert_eq!(candidate.unwrap(), original);
        if let Some(trace) = trace {
            let expected = supported.then(|| ("inert".to_string(), false, digest_delta_blob(&original)));
            assert_eq!(trace, expected.into_iter().collect::<Vec<_>>());
        }
        println!("HIA_NODE_DELTA_ENCODE_CASE typed-{index}");
    }
}
