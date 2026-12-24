// One Auth owner sequence with all prior held RCL1 substitutions simultaneously armed.
fn composed_rcl_drain(armed: bool) -> (Vec<bool>, Vec<u8>, TerminalNativeTrace) {
    (
        NATIVE_PENDING_RCL.with_borrow_mut(|t| {
            assert_eq!(t.is_some(), armed);
            t.as_mut().map(std::mem::take).unwrap_or_default()
        }),
        NATIVE_CANCELLED_RCL.with_borrow_mut(|t| {
            assert_eq!(t.is_some(), armed);
            t.as_mut().map(std::mem::take).unwrap_or_default()
        }),
        NATIVE_TERMINAL_RCL.with_borrow_mut(|t| {
            assert_eq!(t.is_some(), armed);
            t.as_mut().map(std::mem::take).unwrap_or_default()
        }),
    )
}

fn composed_rcl_shape(
    trace: &(Vec<bool>, Vec<u8>, TerminalNativeTrace), pending: usize, cancelled: bool, terminal: usize,
) {
    assert_eq!(trace.0, [false, true].repeat(pending));
    assert_eq!(trace.1.len() % 2, 0);
    assert_eq!(!trace.1.is_empty(), cancelled);
    assert!(trace.1.chunks_exact(2).all(|codes| codes == [255, 0]));
    assert_eq!(trace.2, (terminal, vec![0; terminal]));
}

#[test]
fn private_native_auth_all_rcl_cold_composition_matches_original() {
    let armed = std::env::var_os("TRNM_TEST_NODE_RCL_COMPOSED").is_some();
    let run = |dir: &Path, native: bool| {
        let (mut node, target, later_h2) = fixture(dir, true);
        let target = target.id().unwrap();
        let left = node.read_active().unwrap();
        let settings = node.settings().clone();
        NATIVE_PENDING_RCL.with_borrow_mut(|t| {
            assert!(t.is_none());
            *t = native.then(Vec::new);
        });
        let ((out, discarded), tail) = with_native_terminal(native, || {
            with_native_cancelled_rcl(native, || {
                let err = node.activate_with_fault_and_progress(
                    target,
                    Some(&mut |point| {
                        if point == "detach:0" {
                            Err(Error::new(crate::ErrorCode::LegacyRequestDeadline))
                        } else { Ok(()) }
                    }),
                    &mut || Ok(()), None,
                ).unwrap_err();
                assert!(err.is(crate::ErrorCode::LegacyRequestDeadline), "{err}");
                assert_eq!(row(&node), (2,2,Some(1),"REQUEST_DEADLINE".into()));
                assert_eq!(node.read_active().unwrap(), left);
                let cancelled = old_fingerprint(&node.db);
                // Ready triggers the unchanged current owner validation, still
                // on the naturally cancelled intent (one detach was committed).
                node.ready().unwrap();
                assert_eq!(old_fingerprint(&node.db), cancelled);
                let before_close = composed_rcl_drain(native);
                composed_rcl_shape(&before_close, usize::from(native), native, 0);
                drop(node);

                let passive = Connection::open_with_flags(
                    dir.join("native.sqlite"), OpenFlags::SQLITE_OPEN_READ_ONLY,
                ).unwrap();
                assert_eq!(old_fingerprint(&passive), cancelled);
                drop(passive);
                // Original Auth owner recovery legitimately revisits the
                // retained best branch after checking the cancelled intent.
                let mut node = Node::open_with_authenticated_state(dir, settings.clone(), 2).unwrap();
                let recovered = node.read_active().unwrap();
                assert_eq!(recovered.0, target);
                assert_eq!(row(&node), (1,1,None,String::new()));
                let cold_recovered = old_fingerprint(&node.db);
                let cold = composed_rcl_drain(native);
                composed_rcl_shape(&cold, usize::from(native), native, usize::from(native));

                // Later ordinary admissible competing branch extends the old
                // left child, retaining the original natural higher-work gate.
                let branch = node.admit(&later_h2, 1_700_000_100).unwrap();
                assert_ne!(branch, target);
                let next = node.make(
                    branch, vec![], development_public(2).unwrap(), 1_700_000_033, 4096,
                ).unwrap();
                let later = node.admit(&next, 1_700_000_100).unwrap();
                assert_eq!(node.read_active().unwrap(), recovered);
                assert_eq!(node.activate_observed(later, 1_700_000_100).unwrap(), later);
                let final_active = node.read_active().unwrap();
                assert_eq!(final_active.0, later);
                assert_eq!(row(&node), (1,1,None,String::new()));
                let mut history = node.db.prepare(
                    "SELECT outcome FROM reorg_lifecycle_v1 ORDER BY operation",
                ).unwrap();
                let outcomes = history.query_map([], |r| r.get::<_,u64>(0)).unwrap()
                    .collect::<rusqlite::Result<Vec<_>>>().unwrap();
                drop(history);
                assert_eq!(outcomes, [2,1,1]);
                let final_rows = old_fingerprint(&node.db);
                let late = composed_rcl_drain(native);
                composed_rcl_shape(&late, usize::from(native), false, usize::from(native));
                drop(node);

                let closed = Node::open_with_authenticated_state(dir, settings, 2).unwrap();
                assert_eq!(closed.read_active().unwrap(), final_active);
                assert_eq!(old_fingerprint(&closed.db), final_rows);
                composed_rcl_shape(&composed_rcl_drain(native), 0, false, 0);
                (left, cancelled, recovered, cold_recovered, final_active, final_rows, outcomes)
            })
        });
        assert_eq!(discarded, native.then(Vec::new));
        assert_eq!(tail, native.then(|| (0, Vec::new())));
        assert_eq!(NATIVE_PENDING_RCL.with_borrow_mut(|t| t.take()), native.then(Vec::new));
        out
    };
    let old = tempfile::tempdir().unwrap();
    let held = tempfile::tempdir().unwrap();
    assert_eq!(run(old.path(), false), run(held.path(), armed));
    println!("HIA_AUTH_RCL_COMPOSED cancelled-post-detach-original-cold-later-terminal");
}
