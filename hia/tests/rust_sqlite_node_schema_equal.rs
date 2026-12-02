// Private synthetic fixture adapter for the original Node schema comparison.
type NativeSchemaRows = std::collections::BTreeMap<String, String>;
type NativeSchemaCapture = (bool, [NativeSchemaRows; 2]);
thread_local! {
    static NATIVE_SCHEMA_CAPTURE: std::cell::RefCell<Option<NativeSchemaCapture>> =
        const { std::cell::RefCell::new(None) };
}

pub(super) fn native_schema_phase(actual: bool) {
    NATIVE_SCHEMA_CAPTURE.with_borrow_mut(|capture| {
        if let Some((phase, rows)) = capture {
            *phase = actual;
            rows[usize::from(actual)].clear();
        }
    });
}

pub(super) fn native_schema_raw_row(key: &str, sql: &str) {
    NATIVE_SCHEMA_CAPTURE.with_borrow_mut(|capture| {
        if let Some((actual, rows)) = capture {
            rows[usize::from(*actual)].insert(key.to_owned(), sql.to_owned());
        }
    });
}

pub(super) fn native_schema_compare(original: bool) -> bool {
    use std::io::Write;
    use std::process::{Command, Stdio};
    let rows = NATIVE_SCHEMA_CAPTURE.with_borrow(|capture| capture.as_ref().map(|(_, rows)| rows.clone()));
    let Some(rows) = rows else { return original };
    let lengths = [rows[0].len(), rows[1].len()];
    assert!(lengths.iter().all(|&n| n <= 32));
    let mut frame = vec![lengths[0] as u8, lengths[1] as u8];
    for map in &rows {
        for (key, sql) in map {
            assert!((1..=128).contains(&key.len()) && key.bytes().all(|b| (32..=126).contains(&b)));
            assert!(sql.len() <= 1024 && sql.bytes().all(|b| b == b' ' || (9..=13).contains(&b) || (33..=126).contains(&b)));
            frame.push(key.len() as u8);
            frame.extend_from_slice(&(sql.len() as u16).to_le_bytes());
            frame.extend_from_slice(key.as_bytes());
            frame.extend_from_slice(sql.as_bytes());
        }
    }
    assert!(frame.len() <= 16384);
    let field = |key| std::env::var_os(key).expect("bound fixture native schema tool");
    let mut child = Command::new(field("TRNM_TEST_NODE_SCHEMA_PYTHON"))
        .args(["-I", "-S", "-B"])
        .arg(field("TRNM_TEST_NODE_SCHEMA_WORKER"))
        .arg(field("TRNM_TEST_NODE_SCHEMA_IMAGE"))
        .arg(field("TRNM_TEST_NODE_SCHEMA_SHA"))
        .env_clear()
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    let sent = child.stdin.take().unwrap().write_all(&frame);
    let result = child.wait_with_output().unwrap();
    sent.unwrap();
    assert!(result.status.success() && result.stderr.is_empty(), "{result:?}");
    let verdict = match result.stdout.as_slice() {
        [verdict @ 0..=1] => *verdict,
        _ => panic!("wrong native schema verdict shape"),
    };
    let native = verdict == 1;
    assert_eq!(native, original, "independent original normalized BTree result differs");
    println!("HIA_NODE_SCHEMA {} {} {} {}", lengths[0], lengths[1], frame.len(), verdict);
    native
}

#[test]
fn private_native_node_schema_compare_preserves_original_open() {
    let settings = Settings::development(Some(1)).unwrap();
    let armed = std::env::var_os("TRNM_TEST_NODE_SCHEMA_IMAGE").is_some();
    for authenticated in [false, true] {
        for changed in [false, true] {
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
            let db = root.path().join("native.sqlite");
            if changed {
                let source = rusqlite::Connection::open(&db).unwrap();
                source.execute_batch("CREATE INDEX fixture_extra_blocks_height ON blocks(height);").unwrap();
            }
            let before = std::fs::read(&db).unwrap();
            NATIVE_SCHEMA_CAPTURE.with_borrow_mut(|tls| {
                assert!(tls.is_none());
                if armed { *tls = Some((false, Default::default())); }
            });
            let result = open();
            NATIVE_SCHEMA_CAPTURE.with_borrow_mut(|tls| { assert_eq!(tls.take().is_some(), armed); });
            if changed {
                assert_eq!(result.err().unwrap().to_string(), "SCHEMA");
                assert_eq!(std::fs::read(&db).unwrap(), before);
            } else {
                let cold = result.unwrap();
                assert_eq!(cold.read_active().unwrap(), active);
                drop(cold);
            }
            println!("HIA_NODE_SCHEMA_CASE {} {}", if authenticated { "authenticated" } else {"legacy"},
                     if changed { "SCHEMA" } else { "accepted" });
        }
    }
}
