// Compiled only into the held original test overlay.
#[cfg(test)]
fn private_writer_delta_root(
    rows: &[Delta],
    progress: &mut dyn FnMut() -> Result<()>,
    run_adr: impl FnOnce(&[u8]) -> Result<Hash>,
) -> Result<Hash> {
    if rows.len() > 8 {
        return delta_root_with_progress(rows, progress);
    }
    progress()?;
    let mut frame = b"ADR1".to_vec();
    frame.extend_from_slice(&(rows.len() as u32).to_le_bytes());
    let mut offsets = Vec::with_capacity(rows.len());
    for (index, row) in rows.iter().enumerate() {
        let bytes = canonical(row)?;
        if bytes.len() > 4096 {
            let mut tree = DeltaRootBuilder::default();
            for (lo, hi) in offsets {
                let leaf = tree.leaf_encoded(&frame[lo..hi]);
                tree.push_leaf(leaf);
            }
            let leaf = tree.leaf_encoded(&bytes);
            tree.push_leaf(leaf);
            for pending in &rows[index + 1..] {
                tree.push(pending)?;
            }
            let root = tree.finish();
            progress()?;
            return Ok(root);
        }
        frame.extend_from_slice(&(bytes.len() as u32).to_le_bytes());
        let lo = frame.len();
        frame.extend_from_slice(&bytes);
        offsets.push((lo, frame.len()));
    }
    let root = run_adr(&frame)?;
    progress()?;
    Ok(root)
}

// Append inside native_authenticated.rs in disposable original held overlay.
#[cfg(test)]
mod adra_writer {
    use super::*;
    use std::io::Write;
    use std::process::{Command, Stdio};

    #[derive(Clone, Copy)]
    pub(in crate::store) enum AdraMode { Original, Native }
    #[derive(Default)]
    pub(in crate::store) struct AdraTrace {
        pub callbacks: usize,
        pub carrier_calls: usize,
        pub row_count: usize,
        pub root: Option<Hash>,
        in_callback: bool,
    }
    thread_local! {
        static SCOPE: std::cell::RefCell<Option<(AdraMode, AdraTrace)>> = const {
            std::cell::RefCell::new(None)
        };
    }
    impl AdraTrace {
        pub(in crate::store) fn at_stage(stage: usize) -> bool {
            SCOPE.with_borrow(|s| s.as_ref().is_some_and(|(_, t)| t.in_callback && t.callbacks == stage))
        }
    }
    pub(in crate::store) fn adra_scoped<T>(mode: AdraMode, apply: impl FnOnce() -> T) -> (T, AdraTrace) {
        SCOPE.with_borrow_mut(|s| {
            assert!(s.is_none());
            *s = Some((mode, AdraTrace::default()));
        });
        struct Reset;
        impl Drop for Reset {
            fn drop(&mut self) { SCOPE.with_borrow_mut(|s| { s.take(); }); }
        }
        let reset = Reset;
        let out = apply();
        let trace = SCOPE.with_borrow_mut(|s| s.take().unwrap().1);
        drop(reset);
        (out,trace)
    }
    pub(super) fn root(rows: &[Delta], progress: &mut dyn FnMut() -> Result<()>) -> Result<Hash> {
        let Some(mode) = SCOPE.with_borrow(|s| s.as_ref().map(|(mode,_)| *mode)) else {
            return delta_root_with_progress(rows, progress);
        };
        SCOPE.with_borrow_mut(|s| s.as_mut().unwrap().1.row_count = rows.len());
        let mut checkpoint = || {
            SCOPE.with_borrow_mut(|s| {
                let trace = &mut s.as_mut().unwrap().1;
                trace.callbacks += 1;
                trace.in_callback = true;
            });
            let result = progress();
            SCOPE.with_borrow_mut(|s| s.as_mut().unwrap().1.in_callback = false);
            result
        };
        match mode {
            AdraMode::Original => delta_root_with_progress(rows, &mut checkpoint),
            AdraMode::Native => private_writer_delta_root(rows, &mut checkpoint, carrier),
        }
    }
    fn carrier(frame: &[u8]) -> Result<Hash> {
        SCOPE.with_borrow_mut(|s| s.as_mut().unwrap().1.carrier_calls += 1);
        fn protocol() -> Error { Error::from("PRIVATE_NATIVE_AUTH_DELTA_ROOT_PROTOCOL").local_integrity() }
        let get = |key| std::env::var_os(key).ok_or_else(protocol);
        let mut child = Command::new(get("TRNM_TEST_NODE_ADR_WRITER_PYTHON")?)
            .args(["-I", "-S", "-B"])
            .arg(get("TRNM_TEST_NODE_ADR_WRITER_WORKER")?)
            .arg(get("TRNM_TEST_NODE_ADR_WRITER_IMAGE")?)
            .arg(get("TRNM_TEST_NODE_ADR_WRITER_SHA")?)
            .env_clear().stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
            .spawn().map_err(|_| protocol())?;
        let sent = child.stdin.take().ok_or_else(protocol)?.write_all(frame);
        let answer = child.wait_with_output().map_err(|_| protocol())?;
        if sent.is_err() || !answer.status.success() || !answer.stderr.is_empty() { return Err(protocol()); }
        let root: Hash = answer.stdout.try_into().map_err(|_| protocol())?;
        SCOPE.with_borrow_mut(|s| s.as_mut().unwrap().1.root = Some(root));
        Ok(root)
    }
}
#[cfg(test)]
pub(super) use adra_writer::{adra_scoped, AdraMode, AdraTrace};

#[test]
fn private_auth_writer_root_whole_original_fallback() {
    let row: Delta = ("account".into(), None, Some(b"1".to_vec()));
    let boundary = |target| {
        for n in 1900..2100 {
            for last in [0,10,100] {
                let mut value = vec![0; n];
                *value.last_mut().unwrap() = last;
                let row: Delta = ("boundary".into(), None, Some(value));
                if canonical(&row).unwrap().len() == target { return row; }
            }
        }
        panic!("missing exact original encoded extent");
    };
    for (rows, wanted_callbacks) in [(vec![row.clone(), boundary(4097), row.clone()], 2),
                                      (vec![row.clone(); 9], 2),
                                      (vec![row.clone(); 257], 3)] {
        let reference = delta_root_with_progress(&rows, &mut || Ok(())).unwrap();
        let mut callbacks = 0;
        let found = private_writer_delta_root(&rows, &mut || { callbacks += 1; Ok(()) },
                                              |_| panic!("out-of-profile row entered native path")).unwrap();
        assert_eq!((found,callbacks),(reference,wanted_callbacks));
    }
    let rows = [row, boundary(4096)];
    let mut callbacks = 0;
    let expected = delta_root_with_progress(&rows, &mut || Ok(())).unwrap();
    let root = private_writer_delta_root(&rows, &mut || { callbacks += 1; Ok(()) }, |frame| {
        let mut want = b"ADR1".to_vec();
        want.extend(2_u32.to_le_bytes());
        for row in &rows {
            let encoded = canonical(row).unwrap();
            want.extend((encoded.len() as u32).to_le_bytes());
            want.extend(encoded);
        }
        assert_eq!(frame,want);
        // Pure frame/callback guard only; actual stock arithmetic is separately
        // required in the existing typed oracle and attached writer fixture.
        Ok(expected)
    }).unwrap();
    assert_eq!((root,callbacks),(expected,2));
}
