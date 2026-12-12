// Private fixture wrapper. Original snapshot ownership and exact Rust lookup remain the independent oracle.
thread_local! {
    static NATIVE_NONCE_PROJECTION: std::cell::RefCell<Option<Vec<Hash>>> =
        const { std::cell::RefCell::new(None) };
}

pub(super) fn native_nonce_from_checked_state(state: &State, sender: Hash) -> Result<u64> {
    use std::io::Write;
    use std::process::{Command, Stdio};
    let original = super::next_nonce_from_state(state, sender);
    let armed = NATIVE_NONCE_PROJECTION.with_borrow_mut(|trace| {
        if let Some(trace) = trace { trace.push(sender); true } else { false }
    });
    if !armed { return original; }
    let mut frame = sender.to_vec();
    frame.push(0);
    let mut count = 0usize;
    for (key, account) in state {
        let Some(suffix) = key.strip_prefix("account:") else { continue };
        if suffix.len() != 64 || !suffix.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)) {
            continue;
        }
        count += 1;
        assert!(count <= 128, "private nonce fixture projection exceeds its account-row bound");
        frame.extend_from_slice(key.as_bytes());
        let value = account.get("nonce").and_then(serde_json::Value::as_u64);
        frame.push(u8::from(value.is_some()));
        frame.extend_from_slice(&value.unwrap_or(0).to_le_bytes());
    }
    frame[32] = count as u8;
    assert_eq!(frame.len(), 33 + 81 * count);
    let get = |n| std::env::var_os(n).expect("bound nonce fixture carrier field");
    let mut child = Command::new(get("TRNM_TEST_NODE_NONCE_PYTHON"))
        .args(["-I", "-S", "-B"])
        .arg(get("TRNM_TEST_NODE_NONCE_WORKER"))
        .arg(get("TRNM_TEST_NODE_NONCE_IMAGE"))
        .arg(get("TRNM_TEST_NODE_NONCE_SHA"))
        .env_clear().stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
        .spawn().unwrap();
    let sent = child.stdin.take().unwrap().write_all(&frame);
    let observed = child.wait_with_output().unwrap();
    sent.unwrap();
    assert!(observed.status.success() && observed.stderr.is_empty(), "{observed:?}");
    assert_eq!(observed.stdout.len(), 9);
    let value = u64::from_le_bytes(observed.stdout[1..9].try_into().unwrap());
    let native = match (observed.stdout[0], value) {
        (0, v) => Ok(v),
        (1, 0) => Err(Error::from("STATE_NONCE")),
        (2, 0) => Err(Error::from("NONCE_OVERFLOW")),
        _ => panic!("wrong native nonce typed result"),
    };
    let comparable = |r: &Result<u64>| r.as_ref().copied().map_err(ToString::to_string);
    assert_eq!(comparable(&native), comparable(&original));
    native
}

#[test]
fn private_native_node_nonce_projection_preserves_original_reads() {
    use serde_json::json;
    let armed = std::env::var_os("TRNM_TEST_NODE_NONCE_IMAGE").is_some();
    let scoped = |f: &mut dyn FnMut()| {
        NATIVE_NONCE_PROJECTION.with_borrow_mut(|trace| {
            assert!(trace.is_none());
            if armed { *trace = Some(Vec::new()); }
        });
        f();
        NATIVE_NONCE_PROJECTION.with_borrow_mut(|trace| trace.take())
    };
    let settings = Settings::development(Some(1)).unwrap();
    let existing = crate::development_public(0).unwrap();
    let absent = [0xc9; 32];
    let key = |id| format!("account:{}", hex::encode(id));
    assert!(settings.initial.contains_key(&key(existing)) && !settings.initial.contains_key(&key(absent)));
    for auth in [false, true] {
        let root = tempfile::tempdir().unwrap();
        let node = if auth {
            Node::open_with_authenticated_state_and_fault(root.path(), settings.clone(), 1, None)
        } else {
            Node::open_with_fault(root.path(), settings.clone(), 1, None)
        }.unwrap();
        let before = node.read_active().unwrap();
        let trace = scoped(&mut || {
            assert_eq!(node.next_nonce(existing).unwrap(), 1);
            assert_eq!(node.next_nonce(absent).unwrap(), 1);
            assert_eq!(node.next_nonces(&[absent, existing]).unwrap(), [1, 1]);
            assert_eq!(node.next_nonces(&[existing, existing]).unwrap_err().to_string(), "DUPLICATE_NONCE_QUERY");
            assert_eq!(node.next_nonces(&[]).unwrap_err().to_string(), "NONCE_QUERY_LIMIT");
            assert_eq!(node.next_nonces(&[existing; 257]).unwrap_err().to_string(), "NONCE_QUERY_LIMIT");
        });
        if armed { assert_eq!(trace.unwrap(), [existing, absent, absent, existing]); }
        else { assert!(trace.is_none()); }
        assert_eq!(node.read_active().unwrap(), before);
        println!("HIA_NODE_NONCE_CASE {} reads-unchanged", if auth { "authenticated" } else { "legacy" });
    }
    let (valid, invalid, max, missing, empty, upper) = ([1u8; 32], [2; 32], [3; 32], [4; 32], [5; 32], [0xab; 32]);
    let mut synthetic = State::new();
    synthetic.insert(key(valid), json!({"nonce": 256}));
    synthetic.insert(key(invalid), json!({"nonce": "1"}));
    synthetic.insert(key(max), json!({"nonce": u64::MAX}));
    synthetic.insert(key(empty), json!({"not_nonce": 1}));
    synthetic.insert(format!("account:{}", hex::encode_upper(upper)), json!({"nonce": 100}));
    synthetic.insert("unrelated".into(), json!(true));
    let trace = scoped(&mut || {
        assert_eq!(native_nonce_from_checked_state(&synthetic, valid).unwrap(), 257);
        assert_eq!(native_nonce_from_checked_state(&synthetic, invalid).unwrap_err().to_string(), "STATE_NONCE");
        assert_eq!(native_nonce_from_checked_state(&synthetic, max).unwrap_err().to_string(), "NONCE_OVERFLOW");
        assert_eq!(native_nonce_from_checked_state(&synthetic, missing).unwrap(), 1);
        assert_eq!(native_nonce_from_checked_state(&synthetic, empty).unwrap_err().to_string(), "STATE_NONCE");
        assert_eq!(native_nonce_from_checked_state(&synthetic, upper).unwrap(), 1);
    });
    if armed { assert_eq!(trace.unwrap(), [valid, invalid, max, missing, empty, upper]); }
    else { assert!(trace.is_none()); }
    println!("HIA_NODE_NONCE_CASE synthetic typed-projection");
}
