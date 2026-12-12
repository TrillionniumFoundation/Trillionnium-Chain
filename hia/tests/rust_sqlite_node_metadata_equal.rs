// Private adapter for the actual non-PQ original typed lookup sequence.
thread_local! {
    static NATIVE_METADATA_TRACE: std::cell::RefCell<Option<Vec<String>>> =
        const { std::cell::RefCell::new(None) };
}

pub(super) fn native_metadata_witness_completed() {
    NATIVE_METADATA_TRACE.with_borrow_mut(|trace| {
        if let Some(trace) = trace {
            trace.push("witness".into());
        }
    });
}

pub(super) fn native_metadata_equal(key: &str, recorded: Option<&[u8]>, expected: Option<&[u8]>) -> bool {
    use std::io::Write;
    use std::process::{Command, Stdio};
    let armed = NATIVE_METADATA_TRACE.with_borrow_mut(|trace| {
        if let Some(trace) = trace {
            trace.push(key.to_owned());
            true
        } else {
            false
        }
    });
    let original = recorded == expected;
    if !armed {
        return original;
    }
    match key {
        "operator_task_policy" | "pq_network_owner_v2" => assert!(expected.is_none()),
        "schema" | "parameters" | "genesis" => assert_eq!(expected.unwrap().len(), 32),
        _ => panic!("unexpected private metadata comparator key"),
    }
    let a = recorded.unwrap_or_default();
    let b = expected.unwrap_or_default();
    assert!(a.len() <= 32 && b.len() <= 32);
    let mut frame = vec![u8::from(recorded.is_some()), u8::from(expected.is_some()), a.len() as u8, b.len() as u8];
    frame.extend_from_slice(a);
    frame.extend_from_slice(b);
    let field = |key| std::env::var_os(key).expect("bound private metadata fixture field");
    let mut child = Command::new(field("TRNM_TEST_NODE_METADATA_PYTHON"))
        .args(["-I", "-S", "-B"])
        .arg(field("TRNM_TEST_NODE_METADATA_WORKER"))
        .arg(field("TRNM_TEST_NODE_METADATA_IMAGE"))
        .arg(field("TRNM_TEST_NODE_METADATA_SHA"))
        .env_clear()
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn().unwrap();
    let sent = child.stdin.take().unwrap().write_all(&frame);
    let result = child.wait_with_output().unwrap();
    sent.unwrap();
    assert!(result.status.success() && result.stderr.is_empty(), "{result:?}");
    let native = match result.stdout.as_slice() {
        [0] => false,
        [1] => true,
        _ => panic!("wrong native metadata verdict shape"),
    };
    assert_eq!(native, original);
    native
}

#[test]
fn private_native_node_metadata_preserves_original_lookup_order() {
    let settings = Settings::development(Some(1)).unwrap();
    let armed = std::env::var_os("TRNM_TEST_NODE_METADATA_IMAGE").is_some();
    let slots = ["operator_task_policy", "pq_network_owner_v2", "witness", "schema", "parameters", "genesis"];
    let cases = [
        ("accepted", 6, ""),
        ("owner-empty", 1, "OWNER_TASK_POLICY_REQUIRED"),
        ("network-empty", 2, "PQ_NETWORK_POLICY_REQUIRED"),
        ("schema-wrong", 4, "STORAGE_CONTEXT"),
        ("parameters-wrong", 5, "STORAGE_CONTEXT"),
        ("genesis-empty", 6, "STORAGE_CONTEXT"),
        ("owner-and-genesis", 1, "OWNER_TASK_POLICY_REQUIRED"),
    ];
    for authenticated in [false, true] {
        for (name, trace_n, error) in cases {
            let root = tempfile::tempdir().unwrap();
            let open = || {
                if authenticated {
                    Node::open_with_authenticated_state_and_fault(root.path(), settings.clone(), 1, None)
                } else {
                    Node::open_with_fault(root.path(), settings.clone(), 1, None)
                }
            };
            let warm = open().unwrap();
            let active = warm.read_active().unwrap();
            drop(warm);
            let path = root.path().join("native.sqlite");
            if name != "accepted" {
                let db = rusqlite::Connection::open(&path).unwrap();
                let key = match name {
                    "owner-empty" | "owner-and-genesis" => "operator_task_policy",
                    "network-empty" => "pq_network_owner_v2",
                    "schema-wrong" => "schema",
                    "parameters-wrong" => "parameters",
                    "genesis-empty" => "genesis",
                    _ => unreachable!(),
                };
                let value = if name.ends_with("-wrong") {
                    let mut old: Vec<u8> = db.query_row("SELECT value FROM metadata WHERE key=?", [key], |r| r.get(0)).unwrap();
                    assert_eq!(old.len(), 32);
                    old[0] ^= 1;
                    old
                } else {
                    Vec::new()
                };
                db.execute("INSERT INTO metadata (key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                           rusqlite::params![key, value]).unwrap();
                if name == "owner-and-genesis" {
                    assert_eq!(db.execute("DELETE FROM metadata WHERE key='genesis'", []).unwrap(), 1);
                }
            }
            let before = std::fs::read(&path).unwrap();
            NATIVE_METADATA_TRACE.with_borrow_mut(|trace| { assert!(trace.is_none()); if armed { *trace = Some(Vec::new()); } });
            let result = open();
            let trace = NATIVE_METADATA_TRACE.with_borrow_mut(|trace| trace.take());
            if armed {
                let trace = trace.unwrap();
                assert_eq!(trace, slots[..trace_n]);
                println!("HIA_NODE_METADATA_TRACE {} {}", name, trace.join(","));
            } else {
                assert!(trace.is_none());
            }
            if error.is_empty() {
                let cold = result.unwrap();
                assert_eq!(cold.read_active().unwrap(), active);
            } else {
                assert_eq!(result.err().unwrap().to_string(), error);
                assert_eq!(std::fs::read(&path).unwrap(), before);
            }
            println!("HIA_NODE_METADATA_CASE {} {} {}", if authenticated { "authenticated" } else {"legacy" },
                     name, if error.is_empty() { "accepted" } else { error });
        }
    }
}
