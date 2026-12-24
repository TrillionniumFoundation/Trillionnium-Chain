// Fixture-only writer; published kernel and original snapshot SQL stay unchanged.
thread_local! {
    static NATIVE_SNAPSHOT_ENCODE: std::cell::RefCell<Option<Vec<(usize, Hash)>>> =
        const { std::cell::RefCell::new(None) };
}
const SNAPSHOT_TAPE_LIMIT: usize = 8192;
const SNAPSHOT_JSON_LIMIT: usize = 49_152;

const SNAPSHOT_TAPE_DEPTH: usize = 8;
// Same typed leaf layout as the separate sealed delta fixture; independent profile.
fn snapshot_append(out: &mut Vec<u8>, bytes: &[u8]) -> Option<()> {
    if bytes.len() > SNAPSHOT_TAPE_LIMIT - out.len() { return None; }
    out.extend_from_slice(bytes);
    Some(())
}
fn snapshot_typed_node(value: &Value, out: &mut Vec<u8>, depth: usize) -> Option<()> {
    if depth > SNAPSHOT_TAPE_DEPTH { return None; }
    let tag = match value {
        Value::Null => 0, Value::Bool(false) => 1, Value::Bool(true) => 2,
        Value::Number(n) if n.is_u64() => 3,
        Value::Number(n) if n.is_i64() => 4,
        Value::Number(_) => return None,
        Value::String(_) => 6, Value::Array(_) => 7, Value::Object(_) => 8,
    };
    snapshot_append(out, &[tag, 0, 0, 0, 0])?;
    let start = out.len();
    match value {
        Value::Null | Value::Bool(_) => {},
        Value::Number(n) => {
            let bytes = if tag == 3 { n.as_u64()?.to_le_bytes() } else { n.as_i64()?.to_le_bytes() };
            snapshot_append(out, &bytes)?;
        }
        Value::String(s) => {
            if s.len() > SNAPSHOT_TAPE_LIMIT - out.len() || !s.is_ascii() { return None; }
            snapshot_append(out, s.as_bytes())?;
        }
        Value::Array(a) => {
            snapshot_append(out, &u32::try_from(a.len()).ok()?.to_le_bytes())?;
            for child in a { snapshot_typed_node(child, out, depth + 1)?; }
        }
        Value::Object(o) => {
            snapshot_append(out, &u32::try_from(o.len()).ok()?.to_le_bytes())?;
            for (key, child) in o {
                if key.len() > SNAPSHOT_TAPE_LIMIT - out.len() || !key.is_ascii() { return None; }
                snapshot_append(out, &u32::try_from(key.len()).ok()?.to_le_bytes())?;
                snapshot_append(out, key.as_bytes())?;
                snapshot_typed_node(child, out, depth + 1)?;
            }
        }
    }
    let length = u32::try_from(out.len() - start).ok()?;
    out[start - 4..start].copy_from_slice(&length.to_le_bytes());
    Some(())
}

fn snapshot_tape(state: &State) -> Option<Vec<u8>> {
    let mut tape = b"JVT1\x08\0\0\0\0".to_vec();
    snapshot_append(&mut tape, &u32::try_from(state.len()).ok()?.to_le_bytes())?;
    for (key, child) in state {
        if key.len() > SNAPSHOT_TAPE_LIMIT - tape.len() || !key.is_ascii() { return None; }
        snapshot_append(&mut tape, &u32::try_from(key.len()).ok()?.to_le_bytes())?;
        snapshot_append(&mut tape, key.as_bytes())?;
        snapshot_typed_node(child, &mut tape, 1)?;
    }
    let body = u32::try_from(tape.len() - 9).ok()?;
    tape[5..9].copy_from_slice(&body.to_le_bytes());
    Some(tape)
}
fn snapshot_blob_digest(bytes: &[u8]) -> Hash {
    hash(b"private-node-admission-snapshot-encoded", &[bytes])
}

pub(super) fn native_admission_snapshot(state: &State, auth: bool) -> Result<Vec<u8>> {
    use std::io::Write;
    use std::process::{Command, Stdio};
    if !auth || !NATIVE_SNAPSHOT_ENCODE.with_borrow(|t| t.is_some()) { return canonical(state); }
    let Some(frame) = snapshot_tape(state) else { return canonical(state); };
    fn protocol() -> Error { Error::from("PRIVATE_NATIVE_ADMISSION_SNAPSHOT_PROTOCOL").local_integrity() }
    let get = |key| std::env::var_os(key).ok_or_else(protocol);
    let mut child = Command::new(get("TRNM_TEST_NODE_SNAPSHOT_ENCODE_PYTHON")?)
        .args(["-I", "-S", "-B"])
        .arg(get("TRNM_TEST_NODE_SNAPSHOT_ENCODE_WORKER")?)
        .arg(get("TRNM_TEST_NODE_SNAPSHOT_ENCODE_IMAGE")?)
        .arg(get("TRNM_TEST_NODE_SNAPSHOT_ENCODE_SHA")?)
        .env_clear().stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
        .spawn().map_err(|_| protocol())?;
    let sent = child.stdin.take().ok_or_else(protocol)?.write_all(&frame);
    let response = child.wait_with_output().map_err(|_| protocol())?;
    if sent.is_err() || !response.status.success() || !response.stderr.is_empty()
        || !(2..=SNAPSHOT_JSON_LIMIT).contains(&response.stdout.len()) {
        return Err(protocol());
    }
    NATIVE_SNAPSHOT_ENCODE.with_borrow_mut(|t| {
        t.as_mut().unwrap().push((frame.len(), snapshot_blob_digest(&response.stdout)));
    });
    Ok(response.stdout)
}
fn scoped_snapshot_encode<T>(armed: bool, run: impl FnOnce() -> T) -> (T, Option<Vec<(usize, Hash)>>) {
    NATIVE_SNAPSHOT_ENCODE.with_borrow_mut(|t| {
        assert!(t.is_none());
        *t = armed.then(Vec::new);
    });
    let result = run();
    let trace = NATIVE_SNAPSHOT_ENCODE.with_borrow_mut(|t| t.take());
    (result, trace)
}

#[test]
fn private_native_node_admission_snapshot_encode_preserves_retention_and_cold_state() {
    let armed = std::env::var_os("TRNM_TEST_NODE_SNAPSHOT_ENCODE_IMAGE").is_some();
    let bad_pin = std::env::var_os("TRNM_TEST_NODE_SNAPSHOT_ENCODE_BAD_PIN").is_some();
    let settings = Settings::development(Some(1)).unwrap();
    let open = |path: &Path| Node::open_with_authenticated_state_and_fault(path, settings.clone(), 1, None);
    let old_root = tempfile::tempdir().unwrap();
    let held_root = tempfile::tempdir().unwrap();
    let mut original = open(old_root.path()).unwrap();
    let mut held = open(held_root.path()).unwrap();
    let initial = original.read_active().unwrap();
    assert_eq!(held.read_active().unwrap(), initial);
    let roster = |node: &Node| -> Vec<(Vec<u8>, Vec<u8>)> {
        let mut stmt = node.db.prepare("SELECT block,state FROM snapshots ORDER BY block").unwrap();
        let rows = stmt.query_map([], |row| Ok((row.get(0)?, row.get(1)?))).unwrap();
        rows.collect::<rusqlite::Result<_>>().unwrap()
    };
    let original_genesis_only = roster(&original);
    assert_eq!(roster(&held), original_genesis_only);
    assert_eq!(original_genesis_only.len(), 1);
    let read = |node: &Node, id: Hash| -> Vec<u8> {
        node.db.query_row("SELECT state FROM snapshots WHERE block=?",
                          [id.as_slice()], |r| r.get(0)).unwrap()
    };
    let commit = |node: &mut Node, packet: &Packet, armed: bool| {
        scoped_snapshot_encode(armed, || node.admit(packet, 100_000))
    };
    let packet = make(&original, initial.0, 1, 1, vec![transfer(&original)]);
    let first = packet.id().unwrap();
    assert_eq!(original.admit(&packet, 100_000).unwrap(), first);
    let (actual, trace) = commit(&mut held, &packet, armed);
    if bad_pin {
        assert_eq!(actual.unwrap_err().to_string(), "PRIVATE_NATIVE_ADMISSION_SNAPSHOT_PROTOCOL");
        assert_eq!(trace, Some(Vec::new()));
        assert_eq!(roster(&held), original_genesis_only);
        assert!(held.record(first).is_err());
        assert!(held.delta_rows(first).unwrap().is_empty());
        drop(held);
        let reopened = open(held_root.path()).unwrap();
        assert_eq!(roster(&reopened), original_genesis_only);
        assert_eq!(reopened.read_active().unwrap(), initial);
        assert!(reopened.record(first).is_err());
        println!("HIA_NODE_SNAPSHOT_ENCODE_CASE pin-refused-rollback");
        return;
    }
    assert_eq!(actual.unwrap(), first);
    let before_eviction_state = original.state_at(first).unwrap();
    assert_eq!(held.state_at(first).unwrap(), before_eviction_state);
    assert_eq!(roster(&held), roster(&original));
    if let Some(trace) = trace {
        let n = snapshot_tape(&before_eviction_state).unwrap().len();
        assert_eq!(trace, [(n, snapshot_blob_digest(&read(&held, first)))]);
        println!("HIA_NODE_SNAPSHOT_TAPE first {n} {}", hex::encode(trace[0].1));
    }
    println!("HIA_NODE_SNAPSHOT_ENCODE_CASE actual-inactive-transfer");
    let mut tip = first;
    for height in 2..=64 {
        let packet = make(&original, tip, height, 1, Vec::new());
        tip = original.admit(&packet, 100_000).unwrap();
        assert_eq!(held.admit(&packet, 100_000).unwrap(), tip);
    }
    let pre65 = roster(&original);
    assert_eq!(pre65, roster(&held));
    assert_eq!(pre65.len(), 65);
    assert!(pre65.iter().any(|(block, _)| block == first.as_slice()));
    let pending = make(&original, tip, 65, 1, Vec::new());
    let last = pending.id().unwrap();
    for (node, use_native) in [(&mut original, false), (&mut held, armed)] {
        let checked = WorkCheckedPacket::verify(pending.clone()).unwrap();
        let (result, trace) = scoped_snapshot_encode(use_native, || {
            node.admit_work_checked_with_progress(checked, 100_000, &|point| {
                if point == ExecutionProgress::BeforeDurableCommit {
                    Err("PUBLIC_REQUEST_CANCELLED".into())
                } else { Ok(()) }
            })
        });
        assert_eq!(result.unwrap_err().to_string(), "PUBLIC_REQUEST_CANCELLED");
        if let Some(trace) = trace { assert_eq!(trace.len(), 1); }
        assert_eq!(roster(node), pre65); // rolls back both staged insertion and eviction
        assert!(node.record(last).is_err());
        assert!(node.delta_rows(last).unwrap().is_empty());
        assert_eq!(node.read_active().unwrap(), initial);
    }
    drop(held);
    drop(original);
    let mut original = open(old_root.path()).unwrap();
    let mut held = open(held_root.path()).unwrap();
    for node in [&original, &held] {
        assert_eq!(roster(node), pre65);
        assert!(node.record(last).is_err());
        assert!(node.delta_rows(last).unwrap().is_empty());
    }
    // Both original cold opens may reconcile the earlier eligible tip.
    let cold_pre65 = original.read_active().unwrap();
    assert_eq!(held.read_active().unwrap(), cold_pre65);
    println!("HIA_NODE_SNAPSHOT_ENCODE_CASE staged-eviction-rollback-cold");
    assert_eq!(original.admit(&pending, 100_000).unwrap(), last);
    let (actual, trace) = commit(&mut held, &pending, armed);
    assert_eq!(actual.unwrap(), last);
    let actual_roster = roster(&held);
    assert_eq!(actual_roster, roster(&original));
    assert_eq!(actual_roster.len(), 65);
    assert!(actual_roster.contains(&original_genesis_only[0]));
    assert!(!actual_roster.iter().any(|(id, _)| id == first.as_slice()));
    let persisted = read(&held, last);
    let final_state = original.state_at(last).unwrap();
    if let Some(trace) = trace {
        let n = snapshot_tape(&final_state).unwrap().len();
        assert_eq!(trace, [(n, snapshot_blob_digest(&persisted))]);
        println!("HIA_NODE_SNAPSHOT_TAPE height65 {n} {}", hex::encode(trace[0].1));
    }
    assert_eq!(held.state_at(last).unwrap(), final_state);
    assert_eq!(held.state_at(first).unwrap(), before_eviction_state);
    assert_eq!(original.read_active().unwrap(), cold_pre65);
    assert_eq!(held.read_active().unwrap(), cold_pre65);
    drop(held);
    drop(original);
    let old_reopened = open(old_root.path()).unwrap();
    let reopened = open(held_root.path()).unwrap();
    for node in [&old_reopened, &reopened] {
        assert_eq!(roster(node), actual_roster);
        assert_eq!(read(node, last), persisted);
        assert_eq!(node.state_at(last).unwrap(), final_state);
        assert_eq!(node.state_at(first).unwrap(), before_eviction_state);
    }
    let cold_active = old_reopened.read_active().unwrap();
    assert_eq!(reopened.read_active().unwrap(), cold_active);
    // Choose a retained snapshot that is independently not active after
    // cold reconciliation, so original state_at cannot take its active shortcut.
    let cold_snapshot = if cold_active.0 == last { tip } else { last };
    assert_ne!(cold_snapshot, cold_active.0);
    assert_eq!(read(&reopened, cold_snapshot), read(&old_reopened, cold_snapshot));
    assert_eq!(reopened.state_at(cold_snapshot).unwrap(), old_reopened.state_at(cold_snapshot).unwrap());
    println!("HIA_NODE_SNAPSHOT_ENCODE_CASE natural-64-genesis-retained-and-cold");
    let cases = [
        (State::new(), true, None),
        (State::from([("".into(), Value::String("\u{0000}".repeat(8170)))]), true, Some(8192)),
        (State::from([("".into(), Value::String("\u{0000}".repeat(8171)))]), false, None),
        (State::from([("f".into(), serde_json::json!(0.5))]), false, None),
        (State::from([("é".into(), Value::Null)]), false, None),
    ];
    for (i, (state, supported, exact)) in cases.into_iter().enumerate() {
        let old = canonical(&state).unwrap();
        let frame = snapshot_tape(&state);
        assert_eq!(frame.is_some(), supported);
        if let Some(exact) = exact {
            assert_eq!(frame.unwrap().len(), exact);
            assert_eq!(old.len(), 49_027);
        }
        let (value, trace) = scoped_snapshot_encode(armed, || native_admission_snapshot(&state, true));
        assert_eq!(value.unwrap(), old);
        if let Some(trace) = trace {
            let expected = supported.then(|| (snapshot_tape(&state).unwrap().len(), snapshot_blob_digest(&old)));
            assert_eq!(trace, expected.into_iter().collect::<Vec<_>>());
        }
        println!("HIA_NODE_SNAPSHOT_ENCODE_CASE typed-{i}");
    }
}
