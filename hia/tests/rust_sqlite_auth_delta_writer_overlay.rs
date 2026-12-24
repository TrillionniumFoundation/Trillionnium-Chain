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
    // This Node test code stays within the original forbid(unsafe_code).
    type DtrMapping = trnm_sqlite_io_boundary::PrivateAuthDtrFixture;
    #[derive(Clone)]
    pub(in crate::store) struct DtrLinked(std::rc::Rc<DtrMapping>);
    const SOURCE: &[u8] = include_bytes!("dtr_private_fixture_source.hepta");
    const SOURCE_PIN: &str = "ebd0ca7d13f12919e71e83126beffa13b9ead20ecef0dde886080bce094cced4";
    const DIRECT_PIN: &str = "5ca38c82c2c987778ce05a49765d1fc3839111dfbf94ea05a36720b5a437b66b";
    const SELFHOST_PIN: &str = "934cb0165a1bc55837eaa36bda2efa69bc3d18224d3275d3656d0c7f07a37ce3";
    fn protocol() -> Error { Error::from("PRIVATE_AUTH_DTR_ABI").local_integrity() }
    fn pin() -> Error { Error::from("PRIVATE_AUTH_DTR_ARTIFACT").local_integrity() }
    impl DtrLinked {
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
            Ok(Self(std::rc::Rc::new(DtrMapping::from_verified_image(SOURCE,&raw).map_err(|_| pin())?)))
        }
        fn tuple(&self,input:&[u8])->Result<Option<Vec<u8>>>{
            self.0.canonical_tuple(input).map_err(|_| protocol())
        }
    }

    mod linked {
        use super::*;
    // This Node test code stays within the original forbid(unsafe_code).
    type AdrMapping = trnm_sqlite_io_boundary::PrivateAuthAdrFixture;
    #[derive(Clone)]
    pub(in crate::store) struct AdrLinked(std::rc::Rc<AdrMapping>);
    const SOURCE: &[u8] = include_bytes!("adr1_private_fixture_source.hepta");
    const SOURCE_PIN: &str = "47cddd4414c7996bbcf95d99a09c568eba9c30150a177b946a6885181623e0d7";
    const DIRECT_PIN: &str = "3dd6fee7f0ed19ce8720f6cc546823821dd3bf9ee84a78dc10117501722bd79e";
    const SELFHOST_PIN: &str = "1ab8b5badb969e94ab4fc3f5117aadd5a9f1e55efa3b837a3777673deafe4f76";
    fn protocol() -> Error { Error::from("PRIVATE_AUTH_ADR1_ABI").local_integrity() }
    fn pin() -> Error { Error::from("PRIVATE_AUTH_ADR1_ARTIFACT").local_integrity() }
    impl AdrLinked {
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
            Ok(Self(std::rc::Rc::new(AdrMapping::from_verified_image(SOURCE,&raw).map_err(|_| pin())?)))
        }
        pub(super) fn fold(&self,input:&[u8])->Result<Hash>{
            self.0.fold(input).map_err(|_| protocol())
        }
    }


    }
    mod wide_link {
        use super::*;
    // This Node test code stays within the original forbid(unsafe_code).
    type Dtr2Mapping = trnm_sqlite_io_boundary::PrivateAuthDtr2Fixture;
    #[derive(Clone)]
    pub(in crate::store) struct Dtr2Linked(std::rc::Rc<Dtr2Mapping>);
    const SOURCE: &[u8] = include_bytes!("dtr2_private_fixture_source.hepta");
    const SOURCE_PIN: &str = "05e3ea3ca1f207e495e576b492960e6a955c2070ec99890504a10c36adc46222";
    const DIRECT_PIN: &str = "e929cdb7fbbdf7ed22ba1943fd12a5285fccf836e93f42eb461fb8883f43faaf";
    const SELFHOST_PIN: &str = "247d31bbea59abb41b53f13c50d386288a3583d30344aba4929390c825c45132";
    fn protocol() -> Error { Error::from("PRIVATE_AUTH_DTR2_ABI").local_integrity() }
    fn pin() -> Error { Error::from("PRIVATE_AUTH_DTR2_ARTIFACT").local_integrity() }
    impl Dtr2Linked {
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
            Ok(Self(std::rc::Rc::new(Dtr2Mapping::from_verified_image(SOURCE,&raw).map_err(|_| pin())?)))
        }
        pub(super) fn tuple(&self,input:&[u8])->Result<Vec<u8>>{
            self.0.canonical_tuple(input).map_err(|_| protocol())
        }
    }


    }
    pub(in crate::store) use wide_link::Dtr2Linked;
    mod frontier_link {
        use super::*;
    // This Node test code stays within the original forbid(unsafe_code).
    type FrontierMapping = trnm_sqlite_io_boundary::PrivateAuthDeltaFrontierFixture;
    #[derive(Clone)]
    pub(in crate::store) struct FrontierLinked(std::rc::Rc<FrontierMapping>);
    const SOURCE: &[u8] = include_bytes!("frontier_private_fixture_source.hepta");
    const SOURCE_PIN: &str = "0c21dea76292677da20a1fac246a2dfaf7ae08e726d50e2827870e4778e501b4";
    const DIRECT_PIN: &str = "ba3bc7cf86f0a92bd3f6fb27f71bea6b894822eb9f9011d2e5b4462a6231277e";
    const SELFHOST_PIN: &str = "15c5e4c92ec20f2054993911ddc036bc8a366a750f587681f9d164b3c2fc8075";
    fn protocol() -> Error { Error::from("PRIVATE_AUTH_FRONTIER_ABI").local_integrity() }
    fn pin() -> Error { Error::from("PRIVATE_AUTH_FRONTIER_ARTIFACT").local_integrity() }
    impl FrontierLinked {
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
            Ok(Self(std::rc::Rc::new(FrontierMapping::from_verified_image(SOURCE,&raw).map_err(|_| pin())?)))
        }
        pub(super) fn stream(&self,rows:&[Delta],progress:&mut dyn FnMut()->Result<()>,
                                     wide:Option<&Dtr2Linked>,observed:&mut dyn FnMut(u8))->Result<Hash>{
            let mut run=self.0.begin().map_err(|_|protocol())?;
            observed(0);
            for (index,row) in rows.iter().enumerate(){
                // Original canonical serializer, exact bytes produced once and
                // dropped after the synchronous APPEND, never accumulated.
                let bytes=if let Some(wide)=wide {
                    let mut input=[0;borrowed_auth_rows::FRAME];
                    let len=borrowed_auth_rows::frame(borrowed_auth_rows::Event::Row(row),&mut input);
                    wide.tuple(&input[..len])?
                } else {canonical(row)?};
                let wide_row=wide.is_some() && bytes.len()>4096;
                run.append_original_tuple(&bytes).map_err(|_|protocol())?;
                observed(1);
                if wide_row { observed(3); }
                if (index+1).is_multiple_of(256){progress()?;}
            }
            let root=run.finish().map_err(|_|protocol())?;
            observed(2);
            progress()?;
            Ok(root)
        }

    }


    }
    pub(in crate::store) use frontier_link::FrontierLinked;
    #[derive(Default)]
    pub(in crate::store) struct FrontierTrace {
        pub callbacks:usize,
        pub calls:[usize;3],
        pub wide_rows:usize,
        wide:Option<Result<Dtr2Linked>>,
        in_callback:bool,
    }
    thread_local! {
        static FRONTIER:std::cell::RefCell<Option<(Result<FrontierLinked>,FrontierTrace)>> =
            const { std::cell::RefCell::new(None) };
    }
    impl FrontierTrace {
        pub(in crate::store) fn at_callback(index:usize)->bool {
            FRONTIER.with_borrow(|s|s.as_ref().is_some_and(|(_,t)|t.in_callback && t.callbacks==index))
        }
    }
    pub(in crate::store) fn frontier_scoped<T>(mapping:Result<FrontierLinked>,apply:impl FnOnce()->T)->(T,FrontierTrace){
        frontier_wide_scoped(mapping,None,apply)
    }
    pub(in crate::store) fn frontier_wide_scoped<T>(mapping:Result<FrontierLinked>,
            wide:Option<Result<Dtr2Linked>>,apply:impl FnOnce()->T)->(T,FrontierTrace){
        FRONTIER.with_borrow_mut(|s|{assert!(s.is_none());*s=Some((mapping,FrontierTrace {wide,..FrontierTrace::default()}));});
        struct Reset;
        impl Drop for Reset {fn drop(&mut self){FRONTIER.with_borrow_mut(|s|{s.take();});}}
        let reset=Reset;
        let result=apply();
        let trace=FRONTIER.with_borrow_mut(|s|s.take().unwrap().1);
        drop(reset);
        (result,trace)
    }
    pub(in crate::store) use linked::AdrLinked;
    fn adr_pin() -> Error { Error::from("PRIVATE_AUTH_ADR1_ARTIFACT").local_integrity() }
    use std::process::{Command, Stdio};

    #[derive(Clone, Copy)]
    pub(in crate::store) enum AdraMode { Original, Native }
    #[derive(Default)]
    pub(in crate::store) struct AdraTrace {
        pub callbacks: usize,
        pub carrier_calls: usize,
        pub row_count: usize,
        pub tuple_rows: Vec<Hash>,
        tuple: Option<Result<DtrLinked>>,
        adr: Option<Result<AdrLinked>>,
        pub linked_adr_calls: usize,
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
        adra_tuple_scoped(mode,None,None,apply)
    }
    pub(in crate::store) fn adra_tuple_scoped<T>(mode: AdraMode, tuple: Option<Result<DtrLinked>>,
                                                adr: Option<Result<AdrLinked>>,
                                                apply: impl FnOnce() -> T) -> (T, AdraTrace) {
        SCOPE.with_borrow_mut(|s| {
            assert!(s.is_none());
            *s = Some((mode, AdraTrace { tuple, adr, ..AdraTrace::default() }));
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
        let frontier=FRONTIER.with_borrow(|s|s.as_ref().map(|(mapping,_)|
            mapping.as_ref().cloned().map_err(|_|Error::from("PRIVATE_AUTH_FRONTIER_ARTIFACT").local_integrity())));
        if let Some(mapping)=frontier {
            let mut checkpoint=||{
                FRONTIER.with_borrow_mut(|s|{let t=&mut s.as_mut().unwrap().1;t.callbacks+=1;t.in_callback=true;});
                let result=progress();
                FRONTIER.with_borrow_mut(|s|s.as_mut().unwrap().1.in_callback=false);
                result
            };
            checkpoint()?;
            let wide=FRONTIER.with_borrow(|s|s.as_ref().unwrap().1.wide.as_ref()
                .map(|m|m.as_ref().cloned().map_err(|_|Error::from("PRIVATE_AUTH_DTR2_ARTIFACT").local_integrity()))).transpose()?;
            return mapping?.stream(rows,&mut checkpoint,wide.as_ref(),&mut |op|{
                FRONTIER.with_borrow_mut(|s|{let t=&mut s.as_mut().unwrap().1;
                    if op==3 {t.wide_rows+=1;} else {t.calls[usize::from(op)]+=1;}
                });
            });
        }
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
            AdraMode::Native => {
                if SCOPE.with_borrow(|s| s.as_ref().unwrap().1.tuple.is_some()) {
                    compose(rows,&mut checkpoint,|row| {
                        let module = SCOPE.with_borrow(|s| {
                            s.as_ref().unwrap().1.tuple.as_ref().unwrap().as_ref()
                                .map(Clone::clone).map_err(|_| pin())
                        })?;
                        let mut input = [0;borrowed_auth_rows::FRAME];
                        let len = borrowed_auth_rows::frame(borrowed_auth_rows::Event::Row(row),&mut input);
                        let output = module.tuple(&input[..len])?;
                        if let Some(bytes)=&output {
                            use sha2::{Digest,Sha256};
                            SCOPE.with_borrow_mut(|s| s.as_mut().unwrap().1.tuple_rows
                                .push(Sha256::digest(bytes).into()));
                        }
                        Ok(output)
                    },carrier)
                } else {
                    private_writer_delta_root(rows,&mut checkpoint,carrier)
                }
            },
        }
    }
    pub(super) fn compose(
        rows:&[Delta], progress:&mut dyn FnMut()->Result<()>,
        mut render:impl FnMut(&Delta)->Result<Option<Vec<u8>>>,
        run_adr:impl FnOnce(&[u8])->Result<Hash>,
    )->Result<Hash>{
        if rows.len()>8 {return delta_root_with_progress(rows,progress);}
        progress()?;
        let mut frame=b"ADR1".to_vec();
        frame.extend_from_slice(&(rows.len() as u32).to_le_bytes());
        for row in rows {
            let Some(bytes)=render(row)? else {
                // Discard the entire native prefix; original serializer and
                // frontier start at row zero. The first callback has run.
                let mut first=true;
                return delta_root_with_progress(rows,&mut || {
                    if std::mem::take(&mut first) {Ok(())} else {progress()}
                });
            };
            if !(10..=4096).contains(&bytes.len()) {return Err(protocol());}
            frame.extend_from_slice(&(bytes.len() as u32).to_le_bytes());
            frame.extend_from_slice(&bytes);
        }
        let root=run_adr(&frame)?;
        progress()?;
        Ok(root)
    }
    fn carrier(frame: &[u8]) -> Result<Hash> {
        SCOPE.with_borrow_mut(|s| s.as_mut().unwrap().1.carrier_calls += 1);
        let linked=SCOPE.with_borrow(|s| {
            s.as_ref().unwrap().1.adr.as_ref().map(|a| a.as_ref().cloned().map_err(|_|adr_pin()))
        });
        if let Some(mapped)=linked {
            let mapped=mapped?;
            SCOPE.with_borrow_mut(|s| s.as_mut().unwrap().1.linked_adr_calls += 1);
            let root=mapped.fold(frame)?;
            SCOPE.with_borrow_mut(|s| s.as_mut().unwrap().1.root = Some(root));
            return Ok(root);
        }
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
pub(super) use adra_writer::{adra_scoped, adra_tuple_scoped, AdraMode, AdraTrace, DtrLinked, AdrLinked, frontier_scoped, FrontierLinked, FrontierTrace, Dtr2Linked, frontier_wide_scoped};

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

// These controls qualify composition routing only; tuple and fold numerical
// parity are separately required from their actual held images.
#[test]
fn private_auth_composition_keeps_whole_original_fallback() {
    let one:Delta=("a".into(),None,Some(b"1".to_vec()));
    for (rows,count,expected_renders) in [
        (vec![one.clone();9],2,0),
        (vec![one.clone();257],3,0),
        (vec![one.clone(),("long".into(),Some(vec![255;1100]),None),one.clone()],2,2),
    ] {
        let reference=delta_root_with_progress(&rows,&mut ||Ok(())).unwrap();
        let (mut callbacks,mut renders)=(0,0);
        let found=adra_writer::compose(&rows,&mut ||{callbacks+=1;Ok(())}, |row|{
            renders+=1;
            let original=canonical(row)?;
            Ok((original.len()<=4096).then_some(original))
        }, |_|panic!("out-of-profile fold must never enter native ADR")).unwrap();
        assert_eq!((found,callbacks,renders),(reference,count,expected_renders));
    }
}
