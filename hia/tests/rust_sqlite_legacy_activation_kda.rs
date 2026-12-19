// Fixture-only KDA1 bridge. Original Node owns SQLite, root and lifecycle.
type ActivationProjection = (Hash, String, bool, Option<Hash>);
thread_local! {
    static NATIVE_LEGACY_ACTIVATION: std::cell::RefCell<Option<Vec<ActivationProjection>>> =
        const { std::cell::RefCell::new(None) };
}

fn activation_value_digest(bytes: &[u8]) -> Hash {
    hash(b"private-legacy-kv-native-posting", &[bytes])
}
thread_local! {
    static KDA_FIRST_ACTUAL_SQL: std::cell::Cell<bool> = const { std::cell::Cell::new(false) };
}
pub(super) fn legacy_kda_actual_sql_posted() {
    KDA_FIRST_ACTUAL_SQL.set(true);
}

pub(super) fn native_legacy_activation_value(
    legacy: bool, block: Hash, key: &str, detach: bool,
    actual: Option<Vec<u8>>, before: Option<Vec<u8>>, after: Option<Vec<u8>>,
) -> Result<Option<Vec<u8>>> {
    use std::io::Write;
    use std::process::{Command, Stdio};
    let candidate = legacy && NATIVE_LEGACY_ACTIVATION.with_borrow(|t| t.is_some())
        && [&actual, &before, &after].iter().all(|v| v.as_ref().is_none_or(|b| b.len() <= 4096));
    if !candidate {
        let (expected, new) = if detach { (after, before) } else { (before, after) };
        ensure(actual == expected, "UNDO_ROOT").map_err(Error::local_integrity)?;
        return Ok(new);
    }
    let mut frame = b"KDA1".to_vec();
    frame.push(u8::from(detach));
    for value in [&actual, &before, &after] {
        let size = value.as_ref().map_or(u16::MAX, |b| b.len() as u16);
        frame.extend(size.to_le_bytes());
    }
    for value in [&actual, &before, &after].into_iter().flatten() {
        frame.extend(value);
    }
    fn protocol() -> Error { Error::from("PRIVATE_NATIVE_LEGACY_ACTIVATION_PROTOCOL").local_integrity() }
    let get = |key| std::env::var_os(key).ok_or_else(protocol);
    let mut child = Command::new(get("TRNM_TEST_NODE_KDA_PYTHON")?)
        .args(["-I", "-S", "-B"])
        .arg(get("TRNM_TEST_NODE_KDA_WORKER")?)
        .arg(get("TRNM_TEST_NODE_KDA_IMAGE")?)
        .arg(get("TRNM_TEST_NODE_KDA_SHA")?)
        .env_clear().stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
        .spawn().map_err(|_| protocol())?;
    let sent = child.stdin.take().ok_or_else(protocol)?.write_all(&frame);
    let response = child.wait_with_output().map_err(|_| protocol())?;
    if sent.is_err() || !response.status.success() || !response.stderr.is_empty() {
        return Err(protocol());
    }
    let value = match response.stdout.as_slice() {
        [0] => None,
        [1, bits @ ..] if bits.len() <= 4096 => Some(bits.to_vec()),
        [2] => return Err(Error::from("UNDO_ROOT").local_integrity()),
        _ => return Err(protocol()),
    };
    NATIVE_LEGACY_ACTIVATION.with_borrow_mut(|t| t.as_mut().unwrap().push(
        (block, key.to_owned(), detach, value.as_deref().map(activation_value_digest))));
    Ok(value)
}

fn scoped_legacy_kda<T>(armed: bool, run: impl FnOnce() -> T)
    -> (T, Option<Vec<ActivationProjection>>)
{
    NATIVE_LEGACY_ACTIVATION.with_borrow_mut(|t| {
        assert!(t.is_none());
        *t = armed.then(Vec::new);
    });
    let result = run();
    (result, NATIVE_LEGACY_ACTIVATION.with_borrow_mut(|t| t.take()))
}

#[test]
fn private_native_node_legacy_kda_actual_activation_matches_original() {
    let armed = std::env::var_os("TRNM_TEST_NODE_KDA_IMAGE").is_some();
    let bad_pin = std::env::var_os("TRNM_TEST_NODE_KDA_BAD_PIN").is_some();
    let settings = Settings::development(Some(1)).unwrap();
    let open = |path: &Path| Node::open_with_fault(path, settings.clone(), 1, None);
    let old_root = tempfile::tempdir().unwrap();
    let new_root = tempfile::tempdir().unwrap();
    let mut old = open(old_root.path()).unwrap();
    let mut held = open(new_root.path()).unwrap();
    let initial = old.read_active().unwrap();
    assert_eq!(held.read_active().unwrap(), initial);
    let first = make(&old, initial.0, 1, 0, vec![transfer(&old)]);
    let left = old.admit(&first, 100_000).unwrap();
    assert_eq!(held.admit(&first, 100_000).unwrap(), left);
    let kvr = |node: &Node| -> Vec<(String, Vec<u8>)> {
        let mut stmt = node.db.prepare("SELECT key,value FROM kv WHERE slot=? ORDER BY key").unwrap();
        stmt.query_map([node.slot().unwrap()], |r| Ok((r.get(0)?, r.get(1)?))).unwrap()
            .collect::<rusqlite::Result<_>>().unwrap()
    };
    let events = |node: &Node| -> Vec<(u64, u64, u64, Vec<u8>)> {
        // Use table declaration order and sorted original event position.
        let mut stmt = node.db.prepare("SELECT * FROM events ORDER BY 1,2").unwrap();
        stmt.query_map([], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?))).unwrap()
            .collect::<rusqlite::Result<_>>().unwrap()
    };
    let whole = |node: &Node| (node.read_active().unwrap(), node.slot().unwrap(), kvr(node), events(node));
    let prior = whole(&old);
    assert_eq!(whole(&held), prior);
    let witness = |node: &Node, block: Hash, detach: bool| -> Vec<ActivationProjection> {
        node.delta_rows(block).unwrap().into_iter().map(|(key,before,after)| {
            let selected = if detach { before } else { after };
            (block,key,detach,selected.as_deref().map(activation_value_digest))
        }).collect()
    };
    assert!(!witness(&old, left, false).is_empty());

    if bad_pin {
        let (result, trace) = scoped_legacy_kda(armed, || held.activate_observed(left, 100_000));
        assert_eq!(result.unwrap_err().to_string(), "PRIVATE_NATIVE_LEGACY_ACTIVATION_PROTOCOL");
        assert_eq!(trace, Some(Vec::new()));
        assert_eq!(whole(&held), prior);
        println!("HIA_LEGACY_KDA_CASE incorrect-binding-no-publication");
        return;
    }

    // The separate test-only marker only observes the point after original SQL.
    // Both owners actually cancel on their next original progress callback.
    let mut cut_ordinals = Vec::new();
    for (node, use_native) in [(&mut old, false), (&mut held, armed)] {
        let mut ticks = 0usize;
        let mut cut_at = None;
        KDA_FIRST_ACTUAL_SQL.set(false);
        let (result, trace) = scoped_legacy_kda(use_native, || {
            node.activate_observed_with_progress(left, 100_000, &mut || {
                ticks += 1;
                if KDA_FIRST_ACTUAL_SQL.get() {
                    cut_at = Some(ticks);
                    return Err("PUBLIC_REQUEST_CANCELLED".into());
                }
                Ok(())
            })
        });
        assert_eq!(result.unwrap_err().to_string(), "PUBLIC_REQUEST_CANCELLED");
        cut_ordinals.push(cut_at.unwrap());
        if let Some(trace) = trace {
            assert_eq!(trace.len(), 1);
            assert!(trace[0].3.is_some());
        }
        assert_eq!(whole(node), prior);
    }
    assert_eq!(cut_ordinals[0], cut_ordinals[1]);
    // Reopening an admitted-but-inactive target may legitimately select it.
    // Check both independent originals across the same cold owner reconciliation.
    drop(held);
    drop(old);
    let mut old = open(old_root.path()).unwrap();
    let mut held = open(new_root.path()).unwrap();
    assert_eq!(whole(&held), whole(&old));
    println!("HIA_LEGACY_KDA_CASE fast-cancel-cold");
    if old.active().unwrap().0 != left {
        assert_eq!(old.activate_observed(left, 100_000).unwrap(), left);
        let (actual, trace) = scoped_legacy_kda(armed, || held.activate_observed(left, 100_000));
        assert_eq!(actual.unwrap(), left);
        if let Some(trace) = trace { assert_eq!(trace, witness(&old, left, false)); }
    }
    assert_eq!(whole(&held), whole(&old));
    // Genuine competing branch with greater retained work; no direct writes.
    let replacement = make(&old, initial.0, 1, 1, Vec::new());
    let right1 = old.admit(&replacement, 100_000).unwrap();
    assert_eq!(held.admit(&replacement, 100_000).unwrap(), right1);
    let successor = make(&old, right1, 2, 1, Vec::new());
    let right2 = old.admit(&successor, 100_000).unwrap();
    assert_eq!(held.admit(&successor, 100_000).unwrap(), right2);
    assert_ne!(left, right1);
    let mut expected = witness(&old, left, true);
    expected.extend(witness(&old, right1, false));
    expected.extend(witness(&old, right2, false));
    assert!(expected.iter().any(|row| row.2));
    assert!(expected.iter().any(|row| !row.2));
    assert_eq!(old.activate_observed(right2, 100_000).unwrap(), right2);
    let (actual, trace) = scoped_legacy_kda(armed, || held.activate_observed(right2, 100_000));
    assert_eq!(actual.unwrap(), right2);
    if let Some(trace) = trace { assert_eq!(trace, expected); }
    let final_state = whole(&old);
    assert_eq!(whole(&held), final_state);
    assert_eq!(final_state.0.0, right2);
    drop(old);
    drop(held);
    let old = open(old_root.path()).unwrap();
    let held = open(new_root.path()).unwrap();
    assert_eq!(whole(&old), final_state);
    assert_eq!(whole(&held), final_state);
    println!("HIA_LEGACY_KDA_CASE competing-fork-original-posting");
}
