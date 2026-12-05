// Appended to disposable store/native_authenticated.rs only.
#[cfg(all(test,target_os="linux",target_arch="x86_64"))]
pub(super) mod borrowed_auth_rows {
    use super::*;
    // Opaque, short-lived: has no open, SQL selector, transaction, or handle operation.
    // A caller can only borrow one already-validated row in the call or observe DONE.
    #[derive(Clone, Copy)]
    pub(super) enum Event<'row> { Row(&'row Delta), Done(usize) }

    fn borrow_rows(
        tx: &Connection, block: Hash, progress: &mut dyn FnMut() -> Result<()>,
        mut sink: impl for<'row> FnMut(Event<'row>) -> Result<Option<usize>>,
    ) -> Result<Vec<Delta>> {
        fn fence() -> Error { Error::from("PRIVATE_AUTH_BORROWED_SCAN_SCOPE").local_integrity() }
        let scope = TransactionScope::capture(tx).map_err(|_| fence())?;
        if !scope.same_write_snapshot(tx).map_err(|_| fence())? { return Err(fence()); }
        let mut rows = Vec::new();
        let scanned = visit_deltas(tx, block, progress, |row| {
            if sink(Event::Row(&row))?.is_some() { return Err(protocol()); }
            rows.push(row); // Original owned rows continue into account application.
            Ok(())
        });
        // Preserve exact first original SQL/typed/cancellation error; never
        // publish DONE after a failure or crossed writer fence.
        let same_write = scope.same_write_snapshot(tx);
        let count = scanned?;
        if !same_write.map_err(|_| fence())? { return Err(fence()); }
        let confirmed = sink(Event::Done(count))?.ok_or_else(protocol)?;
        if confirmed != rows.len() { return Err(protocol()); }
        Ok(rows)
    }

    pub(super) const FRAME: usize = 20 + 160 + 2 * 4096;
    pub(super) fn frame(event: Event<'_>, out: &mut [u8; FRAME]) -> usize {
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

    // This Node test code stays within the original forbid(unsafe_code).
    type Mapping = trnm_sqlite_io_boundary::PrivateAuthAbr1Fixture;
    #[derive(Clone)]
    pub(in crate::store) struct Linked(std::rc::Rc<Mapping>);
    const SOURCE: &[u8] = include_bytes!("abr1_private_fixture_source.hepta");
    const SOURCE_PIN: &str = "a3fed2b83d684702c4a3a6478d4b2dde1870a0c181aa5ab15022001c5c296bef";
    const DIRECT_PIN: &str = "683f43d47faf397854ba47c5acc3d31304cc4412eba4ca9d1e4418bbbc56c659";
    const SELFHOST_PIN: &str = "bb20ba45b7d83f76221352436cbfe0e73dfe39237326b7dbaa2db76b3d54a5ef";
    fn protocol() -> Error { Error::from("PRIVATE_AUTH_BORROWED_SCAN_ABI").local_integrity() }
    fn pin() -> Error { Error::from("PRIVATE_AUTH_BORROWED_SCAN_ARTIFACT").local_integrity() }
    impl Linked {
        pub(in crate::store) fn open(path: &std::path::Path, expected: &str) -> Result<Self> {
            use sha2::{Digest,Sha256};
            use std::io::Read;
            use std::os::unix::fs::OpenOptionsExt;
            const MAX_IMAGE: u64 = 1 << 20;
            if !matches!(expected,DIRECT_PIN|SELFHOST_PIN)
               || format!("{:x}",Sha256::digest(SOURCE)) != SOURCE_PIN
               || path.file_name().and_then(|x| x.to_str()) != Some("module.so")
               || !path.is_absolute() || path.canonicalize().ok().as_deref() != Some(path) {
                return Err(pin());
            }
            let source = std::fs::OpenOptions::new().read(true)
                .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
                .open(path).map_err(|_| pin())?;
            let meta = source.metadata().map_err(|_| pin())?;
            if !meta.is_file() || !(64..=MAX_IMAGE).contains(&meta.len()) { return Err(pin()); }
            let mut raw = Vec::new();
            source.take(MAX_IMAGE+1).read_to_end(&mut raw).map_err(|_| pin())?;
            if raw.len() as u64 != meta.len() || !raw.starts_with(b"\x7fELF")
               || format!("{:x}",Sha256::digest(&raw)) != expected {
                return Err(pin());
            }
            Ok(Self(std::rc::Rc::new(Mapping::from_verified_image(SOURCE,&raw).map_err(|_| pin())?)))
        }
        fn layout(&self,input:&[u8])->Result<[u64;4]>{
            self.0.layout(input).map_err(|_| protocol())
        }
    }

    fn consume(event: Event<'_>, input: &[u8], layout: [u64;4]) -> Result<Option<usize>> {
        match event {
            Event::Row((key,before,after)) => {
                if layout[0] != 1 { return Err(protocol()); }
                let mut offset = 20usize;
                for (j,expected) in [Some(key.as_bytes()),before.as_deref(),after.as_deref()]
                    .into_iter().enumerate() {
                    let length = layout[j+1];
                    let actual = if length == u32::MAX as u64 {
                        if j == 0 { return Err(protocol()); }
                        None
                    } else {
                        let len = usize::try_from(length).map_err(|_| protocol())?;
                        let cap = if j == 0 {160} else {4096};
                        if len > cap { return Err(protocol()); }
                        let end = offset.checked_add(len).ok_or_else(protocol)?;
                        let bytes = input.get(offset..end).ok_or_else(protocol)?;
                        offset = end;
                        Some(bytes)
                    };
                    if actual != expected { return Err(protocol()); }
                }
                if offset != input.len() { return Err(protocol()); }
                Ok(None)
            }
            Event::Done(expected) => {
                let [kind,count,r2,r3] = layout;
                let count = usize::try_from(count).map_err(|_| protocol())?;
                if (kind,r2,r3,input.len()) != (2,0,0,20) || count != expected {
                    return Err(protocol());
                }
                Ok(Some(count))
            }
        }
    }

    #[derive(Default)]
    pub(in crate::store) struct Trace {
        pub callbacks: usize,
        pub rows: Vec<Delta>,
        pub done: Option<usize>,
        pub frames: usize,
        pub native_calls: usize,
        linked: Option<Linked>,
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
    pub(in crate::store) fn scoped<T>(linked: Option<&Linked>, apply: impl FnOnce() -> T) -> (T, Trace) {
        SEEN.with_borrow_mut(|x| {
            assert!(x.is_none());
            *x = Some(Trace { linked: linked.cloned(), ..Trace::default() });
        });
        struct Clear;
        impl Drop for Clear {
            fn drop(&mut self) { SEEN.with_borrow_mut(|s| { s.take(); }); }
        }
        let clear = Clear;
        let found = apply();
        let mut trace = SEEN.with_borrow_mut(|s| s.take().unwrap());
        trace.linked = None;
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
            let len = frame(event, &mut fixed);
            let linked = SEEN.with_borrow(|s| s.as_ref().unwrap().linked.clone());
            let confirmed = match linked {
                Some(linked) => {
                    SEEN.with_borrow_mut(|s| s.as_mut().unwrap().native_calls += 1);
                    consume(event, &fixed[..len], linked.layout(&fixed[..len])?)?
                }
                None => match event {
                    // Old baseline carries only the actual original checked numbers.
                    Event::Row(_) => None,
                    Event::Done(n) => Some(n),
                },
            };
            SEEN.with_borrow_mut(|s| {
                let t = s.as_mut().unwrap();
                t.frames += 1;
                match event {
                    Event::Row(row) => {
                        assert!(t.rows.len()<32, "ordinary bounded fixture observation only");
                        t.rows.push((*row).clone());
                    },
                    Event::Done(_) => t.done = confirmed,
                }
            });
            Ok(confirmed)
        })
    }
}
