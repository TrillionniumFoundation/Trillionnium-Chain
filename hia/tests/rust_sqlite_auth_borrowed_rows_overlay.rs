// Appended to disposable store/native_authenticated.rs only.
#[cfg(test)]
pub(super) mod borrowed_auth_rows {
    use super::*;
    // Opaque, short-lived: has no open, SQL selector, transaction, or handle operation.
    // A caller can only borrow one already-validated row in the call or observe DONE.
    #[derive(Clone, Copy)]
    pub(super) enum Event<'row> { Row(&'row Delta), Done(usize) }

    fn borrow_rows(
        tx: &Connection, block: Hash, progress: &mut dyn FnMut() -> Result<()>,
        mut sink: impl for<'row> FnMut(Event<'row>),
    ) -> Result<Vec<Delta>> {
        fn fence() -> Error { Error::from("PRIVATE_AUTH_BORROWED_SCAN_SCOPE").local_integrity() }
        let scope = TransactionScope::capture(tx).map_err(|_| fence())?;
        if !scope.same_write_snapshot(tx).map_err(|_| fence())? { return Err(fence()); }
        let mut rows = Vec::new();
        let scanned = visit_deltas(tx, block, progress, |row| {
            sink(Event::Row(&row));
            rows.push(row); // Original owned rows continue into account application.
            Ok(())
        });
        // Preserve exact first original SQL/typed/cancellation error; never
        // publish DONE after a failure or crossed writer fence.
        let same_write = scope.same_write_snapshot(tx);
        let count = scanned?;
        if !same_write.map_err(|_| fence())? { return Err(fence()); }
        sink(Event::Done(count));
        Ok(rows)
    }

    const FRAME: usize = 20 + 160 + 2 * 4096;
    fn frame(event: Event<'_>, out: &mut [u8; FRAME]) -> usize {
        out[..20].fill(0);
        out[..4].copy_from_slice(b"ABR1");
        match event {
            Event::Done(count) => {
                out[4] = 2;
                out[8..16].copy_from_slice(&(count as u64).to_le_bytes());
                20
            }
            Event::Row((key, before, after)) => {
                out[4] = 1;
                let mut end = 20;
                for (field, value) in [Some(key.as_bytes()), before.as_deref(), after.as_deref()]
                    .into_iter().enumerate() {
                    let at = 8 + 4 * field;
                    let size = value.map_or(u32::MAX, |b| b.len() as u32);
                    out[at..at + 4].copy_from_slice(&size.to_le_bytes());
                    if let Some(value) = value {
                        out[end..end + value.len()].copy_from_slice(value);
                        end += value.len();
                    }
                }
                end
            }
        }
    }

    #[derive(Default)]
    pub(in crate::store) struct Trace {
        pub callbacks: usize,
        pub rows: Vec<Delta>,
        pub done: Option<usize>,
        pub frames: usize,
        active_callback: bool,
    }
    thread_local! {
        static SEEN: std::cell::RefCell<Option<Trace>> = const { std::cell::RefCell::new(None) };
    }
    impl Trace {
        pub(in crate::store) fn point() -> Option<(usize, usize)> {
            SEEN.with_borrow(|s| s.as_ref().filter(|t| t.active_callback)
                .map(|t| (t.callbacks, t.rows.len())))
        }
    }
    pub(in crate::store) fn scoped<T>(apply: impl FnOnce() -> T) -> (T, Trace) {
        SEEN.with_borrow_mut(|x| {
            assert!(x.is_none());
            *x = Some(Trace::default());
        });
        struct Clear;
        impl Drop for Clear {
            fn drop(&mut self) { SEEN.with_borrow_mut(|s| { s.take(); }); }
        }
        let clear = Clear;
        let found = apply();
        let trace = SEEN.with_borrow_mut(|s| s.take().unwrap());
        drop(clear);
        (found, trace)
    }
    pub(super) fn publish_scan(
        tx: &Connection, block: Hash, progress: &mut dyn FnMut() -> Result<()>,
    ) -> Result<Vec<Delta>> {
        if !SEEN.with_borrow(|s| s.is_some()) {
            return deltas_with_progress(tx, block, progress);
        }
        let mut fixed = [0u8; FRAME];
        borrow_rows(tx, block, &mut || {
            SEEN.with_borrow_mut(|s| {
                let t = s.as_mut().unwrap();
                t.callbacks += 1;
                t.active_callback = true;
            });
            let result = progress();
            SEEN.with_borrow_mut(|s| s.as_mut().unwrap().active_callback = false);
            result
        }, |event| {
            // Source-only fixed frame boundary. No inferred native execution.
            let len = frame(event, &mut fixed);
            assert!((20..=FRAME).contains(&len));
            assert_eq!(&fixed[..4], b"ABR1");
            match event {
                Event::Row((key,before,after)) => {
                    assert_eq!(fixed[4],1);
                    let mut end = 20;
                    for (j,value) in [Some(key.as_bytes()),before.as_deref(),after.as_deref()].into_iter().enumerate() {
                        let at=8+4*j;
                        assert_eq!(u32::from_le_bytes(fixed[at..at+4].try_into().unwrap()),
                                   value.map_or(u32::MAX, |b| b.len() as u32));
                        if let Some(bytes)=value {
                            assert_eq!(&fixed[end..end+bytes.len()],bytes);
                            end += bytes.len();
                        }
                    }
                    assert_eq!(end,len);
                }
                Event::Done(count) => {
                    assert_eq!((fixed[4],len),(2,20));
                    assert_eq!(u64::from_le_bytes(fixed[8..16].try_into().unwrap()),count as u64);
                }
            }
            SEEN.with_borrow_mut(|s| {
                let t = s.as_mut().unwrap();
                t.frames += 1;
                match event {
                    Event::Row(row) => {
                        assert!(t.rows.len()<32, "ordinary bounded fixture observation only");
                        t.rows.push((*row).clone());
                    },
                    Event::Done(n) => t.done = Some(n),
                }
            });
        })
    }
}
