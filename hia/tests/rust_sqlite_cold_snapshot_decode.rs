// State materialization from bounded, exact old snapshot SQLite BLOB.
thread_local! {
    static NATIVE_COLD_SNAPSHOT: std::cell::RefCell<Option<Vec<(usize, Hash)>>> =
        const { std::cell::RefCell::new(None) };
}

struct ColdStateTape<'a> { raw: &'a [u8], at: usize }
impl<'a> ColdStateTape<'a> {
    fn bytes(&mut self, n: usize, end: usize) -> Option<&'a [u8]> {
        let next = self.at.checked_add(n)?;
        if next > end { return None; }
        let data = self.raw.get(self.at..next)?;
        self.at = next;
        Some(data)
    }
    fn number(&mut self, end: usize) -> Option<usize> {
        Some(u32::from_le_bytes(self.bytes(4, end)?.try_into().ok()?) as usize)
    }
    fn header(&mut self, limit: usize) -> Option<(u8, usize)> {
        let tag = self.bytes(1, limit)?[0];
        let width = self.number(limit)?;
        let end = self.at.checked_add(width)?;
        (end <= limit).then_some((tag, end))
    }
    fn fields(&mut self, end: usize, depth: usize) -> Option<serde_json::Map<String, Value>> {
        let count = self.number(end)?;
        if count > (end - self.at) / 9 { return None; }
        let mut last: Option<&str> = None;
        let mut out = serde_json::Map::new();
        for _ in 0..count {
            let key_size = self.number(end)?;
            let key = std::str::from_utf8(self.bytes(key_size, end)?).ok()?;
            if !key.is_ascii() || last.is_some_and(|old| old >= key) { return None; }
            last = Some(key);
            out.insert(key.to_owned(), self.value(end, depth + 1)?);
        }
        (self.at == end).then_some(out)
    }
    fn value(&mut self, limit: usize, depth: usize) -> Option<Value> {
        if depth > 8 { return None; }
        let (tag, end) = self.header(limit)?;
        let width = end - self.at;
        let value = match (tag, width) {
            (0,0) => Value::Null,
            (1,0) => Value::Bool(false),
            (2,0) => Value::Bool(true),
            (3,8) => Value::from(u64::from_le_bytes(self.bytes(8,end)?.try_into().ok()?)),
            (4,8) => Value::from(i64::from_le_bytes(self.bytes(8,end)?.try_into().ok()?)),
            (6,_) => {
                let data = self.bytes(width,end)?;
                if !data.is_ascii() { return None; }
                Value::String(std::str::from_utf8(data).ok()?.to_owned())
            }
            (7,_) => {
                let count = self.number(end)?;
                if count > (end - self.at) / 5 { return None; }
                let mut out = Vec::with_capacity(count);
                for _ in 0..count { out.push(self.value(end, depth + 1)?); }
                Value::Array(out)
            }
            (8,_) => Value::Object(self.fields(end, depth)?),
            _ => return None,
        };
        (self.at == end).then_some(value)
    }
    fn state(raw: &'a [u8]) -> Option<State> {
        if !(13..=32768).contains(&raw.len()) || !raw.starts_with(b"JVT1") { return None; }
        let mut tape = Self { raw, at: 4 };
        let (tag, end) = tape.header(raw.len())?;
        if tag != 8 || end != raw.len() { return None; }
        Some(tape.fields(end, 0)?.into_iter().collect())
    }
}

fn cold_blob_digest(bytes: &[u8]) -> Hash { hash(b"private-original-cold-snapshot", &[bytes]) }
pub(super) fn native_cold_snapshot_state(bytes: &[u8], auth: bool) -> Result<State> {
    use std::io::Write;
    use std::process::{Command, Stdio};
    if auth && NATIVE_COLD_SNAPSHOT.with_borrow(|t| t.is_some())
        && (2..=8192).contains(&bytes.len()) && bytes.first() == Some(&b'{')
    {
        fn protocol() -> Error { Error::from("PRIVATE_NATIVE_COLD_SNAPSHOT_PROTOCOL").local_integrity() }
        let get = |key| std::env::var_os(key).ok_or_else(protocol);
        let mut child = Command::new(get("TRNM_TEST_NODE_COLD_SNAPSHOT_PYTHON")?)
            .args(["-I", "-S", "-B"])
            .arg(get("TRNM_TEST_NODE_COLD_SNAPSHOT_WORKER")?)
            .arg(get("TRNM_TEST_NODE_COLD_SNAPSHOT_PARSER")?)
            .arg(get("TRNM_TEST_NODE_COLD_SNAPSHOT_PARSER_SHA")?)
            .arg(get("TRNM_TEST_NODE_COLD_SNAPSHOT_ENCODER")?)
            .arg(get("TRNM_TEST_NODE_COLD_SNAPSHOT_ENCODER_SHA")?)
            .env_clear().stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
            .spawn().map_err(|_| protocol())?;
        let sent = child.stdin.take().ok_or_else(protocol)?.write_all(bytes);
        let response = child.wait_with_output().map_err(|_| protocol())?;
        if sent.is_err() || !response.status.success() || !response.stderr.is_empty() {
            return Err(protocol());
        }
        match response.stdout.as_slice() {
            [0] => {}
            [1, tape @ ..] => {
                if !(13..=32768).contains(&tape.len()) || !tape.starts_with(b"JVT1\x08") {
                    return Err(protocol());
                }
                if let Some(state) = ColdStateTape::state(tape) {
                    NATIVE_COLD_SNAPSHOT.with_borrow_mut(|t| {
                        t.as_mut().unwrap().push((bytes.len(), cold_blob_digest(bytes)));
                    });
                    return Ok(state);
                }
                // Only known independently equal and structurally roundtrippable
                // JVT1 can get here; Rust's narrower depth/type profile declines it.
            }
            _ => return Err(protocol()),
        }
    }
    let state: State = serde_json::from_slice(bytes)
        .map_err(|error| Error::from(error).local_integrity())?;
    ensure(canonical(&state)? == bytes, "STATE_BYTES").map_err(Error::local_integrity)?;
    Ok(state)
}

fn scoped_cold_snapshot<T>(armed: bool, run: impl FnOnce() -> T) -> (T, Option<Vec<(usize, Hash)>>) {
    NATIVE_COLD_SNAPSHOT.with_borrow_mut(|t| {
        assert!(t.is_none());
        *t = armed.then(Vec::new);
    });
    let result = run();
    let trace = NATIVE_COLD_SNAPSHOT.with_borrow_mut(|t| t.take());
    (result, trace)
}

#[test]
fn private_native_node_cold_snapshot_state_matches_original() {
    let armed = std::env::var_os("TRNM_TEST_NODE_COLD_SNAPSHOT_PARSER").is_some();
    let bad_pin = std::env::var_os("TRNM_TEST_NODE_COLD_SNAPSHOT_BAD_PIN").is_some();
    let settings = Settings::development(Some(1)).unwrap();
    let open = |dir: &Path| Node::open_with_authenticated_state_and_fault(dir, settings.clone(), 1, None);
    let old_root = tempfile::tempdir().unwrap();
    let new_root = tempfile::tempdir().unwrap();
    let mut old = open(old_root.path()).unwrap();
    let mut held = open(new_root.path()).unwrap();
    let genesis = old.read_active().unwrap().0;
    let packet = make(&old, genesis, 1, 1, vec![transfer(&old)]);
    let first = old.admit(&packet, 100_000).unwrap();
    assert_eq!(held.admit(&packet, 100_000).unwrap(), first);
    let old_first = old.state_at(first).unwrap();
    let mut tip = first;
    let mut older = first;
    for height in 2..=65 {
        let packet = make(&old, tip, height, 1, Vec::new());
        older = tip;
        tip = old.admit(&packet, 100_000).unwrap();
        assert_eq!(held.admit(&packet, 100_000).unwrap(), tip);
    }
    drop(old);
    drop(held);
    let old = open(old_root.path()).unwrap();
    let held = open(new_root.path()).unwrap();
    let active = old.read_active().unwrap();
    assert_eq!(held.read_active().unwrap(), active);
    let inactive = if active.0 == tip { older } else { tip };
    assert_ne!(inactive, active.0);
    assert_ne!(first, active.0);
    let snapshot = |node: &Node, id: Hash| -> Option<Vec<u8>> {
        node.db.query_row("SELECT state FROM snapshots WHERE block=?",
                          [id.as_slice()], |r| r.get(0)).optional().unwrap()
    };
    let retained = snapshot(&old, inactive).unwrap();
    assert_eq!(snapshot(&held, inactive).unwrap(), retained);
    assert_eq!(snapshot(&held, first), None);
    let baseline = old.state_at(inactive).unwrap();
    let (candidate, trace) = scoped_cold_snapshot(armed, || held.state_at(inactive));
    if bad_pin {
        assert_eq!(candidate.unwrap_err().to_string(), "PRIVATE_NATIVE_COLD_SNAPSHOT_PROTOCOL");
        assert_eq!(trace, Some(Vec::new()));
        assert_eq!(held.read_active().unwrap(), active);
        println!("HIA_COLD_SNAPSHOT_CASE pin-failed-without-state");
        return;
    }
    assert_eq!(candidate.unwrap(), baseline);
    if let Some(trace) = trace {
        assert_eq!(trace, [(retained.len(), cold_blob_digest(&retained))]);
        println!("HIA_COLD_SNAPSHOT_BYTES retained {} {}", retained.len(), hex::encode(trace[0].1));
    }
    println!("HIA_COLD_SNAPSHOT_CASE inactive-retained-full-state");
    let (candidate, trace) = scoped_cold_snapshot(armed, || held.state_at(active.0));
    assert_eq!(candidate.unwrap(), active.2);
    if let Some(trace) = trace { assert!(trace.is_empty()); }
    println!("HIA_COLD_SNAPSHOT_CASE active-no-snapshot-hook");
    let anchor = snapshot(&held, genesis).unwrap();
    let (candidate, trace) = scoped_cold_snapshot(armed, || held.state_at(first));
    assert_eq!(old.state_at(first).unwrap(), old_first);
    assert_eq!(candidate.unwrap(), old_first);
    if let Some(trace) = trace { assert_eq!(trace, [(anchor.len(), cold_blob_digest(&anchor))]); }
    println!("HIA_COLD_SNAPSHOT_CASE expired-first-original-replay");

    let edge = format!("{{\"a\":\"{}\"}}", "x".repeat(8184));
    let wide = format!("{{\"a\":\"{}\"}}", "x".repeat(8185));
    assert_eq!((edge.len(), wide.len()), (8192,8193));
    let inputs: [(&[u8], bool); 9] = [
        (br#"{"a":[{"":true,"z":"text"},-9223372036854775808,18446744073709551615]}"#, true),
        (edge.as_bytes(), true),
        (wide.as_bytes(), false),
        (br#"{"a":0.5}"#, false),
        ("{\"é\":true}".as_bytes(), false),
        (br#"{"b":1,"a":2}"#, false),
        (br#"{"a":1,"a":2}"#, false),
        (br#"{"a": "#, false),
        (b"[]", false),
    ];
    for (i, (bytes, supported)) in inputs.into_iter().enumerate() {
        let original = (|| -> Result<State> {
            let state: State = serde_json::from_slice(bytes)
                .map_err(|error| Error::from(error).local_integrity())?;
            ensure(canonical(&state)? == bytes, "STATE_BYTES").map_err(Error::local_integrity)?;
            Ok(state)
        })();
        let (candidate, trace) = scoped_cold_snapshot(armed, || native_cold_snapshot_state(bytes, true));
        match (candidate, original) {
            (Ok(a), Ok(b)) => assert_eq!(a,b),
            (Err(a), Err(b)) => {
                assert_eq!(a.to_string(), b.to_string());
                assert_eq!(a.requires_owner_stop(), b.requires_owner_stop());
            }
            _ => panic!("cold snapshot old outcome changed"),
        }
        if let Some(trace) = trace {
            let expected = supported.then(|| (bytes.len(),cold_blob_digest(bytes)));
            assert_eq!(trace, expected.into_iter().collect::<Vec<_>>());
        }
        println!("HIA_COLD_SNAPSHOT_CASE typed-{i}");
    }
}
