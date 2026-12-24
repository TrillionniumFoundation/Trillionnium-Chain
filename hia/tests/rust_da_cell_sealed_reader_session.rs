// Frozen test module only. No loader path or raw descriptor is supplied by bytes.
struct HiaSealedReaderSession {
    child: std::process::Child,
    send: Option<io::PipeWriter>,
    recv: std::process::ChildStdout,
    trace: Vec<(u8,u64,u64)>,
    done: bool,
    command_boundary: bool,
}

impl HiaSealedReaderSession {
    fn start(file: &File, image: &std::ffi::OsStr) -> io::Result<Self> {
        let m = file.metadata()?;
        let cursor = rustix::fs::seek(file, rustix::fs::SeekFrom::Current(0)).map_err(io::Error::from)?;
        let mut frame = Vec::with_capacity(40);
        frame.extend_from_slice(b"CSR1\0\0\0\0");
        for v in [m.dev(), m.ino(), m.len(), cursor] {
            frame.extend_from_slice(&v.to_le_bytes());
        }
        let (read, send) = io::pipe()?;
        let mut command = Command::new(image);
        command.env_clear().stdin(Stdio::from(file.try_clone()?))
            .stdout(Stdio::piped()).stderr(Stdio::from(read));
        let mut child = command.spawn()?;
        drop(command);
        let recv = child.stdout.take().unwrap();
        let mut live = Self { child, send: Some(send), recv, trace: Vec::new(), done: false, command_boundary: false };
        live.send.as_mut().unwrap().write_all(&frame)?;
        let mut ack = [1];
        live.recv.read_exact(&mut ack)?;
        if ack != [0] {
            return Err(io::Error::other("private sealed reader admission"));
        }
        live.command_boundary = true;
        Ok(live)
    }

    fn send(&mut self, tag: u8, arg: u64) -> io::Result<()> {
        let mut record = [tag;9];
        record[1..].copy_from_slice(&arg.to_le_bytes());
        self.send.as_mut().unwrap().write_all(&record)
    }

    fn operation(&mut self, tag: u8, arg: u64) -> io::Result<u64> {
        self.command_boundary = false;
        self.send(tag,arg)?;
        let mut record = [0;9];
        self.recv.read_exact(&mut record)?;
        let got = u64::from_le_bytes(record[1..].try_into().unwrap());
        self.trace.push((tag,arg,got));
        match (record[0],got) {
            (0,n) => { self.command_boundary = tag <= 2; Ok(n) },
            (1,0) if tag <= 2 => { self.command_boundary = true; Err(io::Error::new(io::ErrorKind::InvalidInput, "sealed loader seek")) },
            (2,n) if tag == 3 && (1..=4095).contains(&n) =>
                { self.command_boundary = true; Err(io::Error::from_raw_os_error(n as i32)) },
            _ => Err(io::Error::other("private sealed reader response")),
        }
    }

    fn dispose(&mut self, explicit: bool) -> io::Result<()> {
        self.command_boundary = false;
        if explicit { self.send(4,0)?; }
        drop(self.send.take());
        let mut out = Vec::new();
        (&mut self.recv).take(2).read_to_end(&mut out)?;
        let status = self.child.wait()?;
        self.done = true;
        let expected: &[u8] = if explicit { &[3] } else { &[] };
        if !status.success() || out != expected {
            return Err(io::Error::other("private sealed reader disposition"));
        }
        Ok(())
    }
}

impl Read for HiaSealedReaderSession {
    fn read(&mut self, dst: &mut [u8]) -> io::Result<usize> {
        // One physical request per Read. Returning its actual partial count
        // lets the unchanged parser own its per-read deadline checkpoints.
        let bound = dst.len().min(65536);
        let got = self.operation(3,bound as u64)?;
        if got > bound as u64 {
            return Err(io::Error::other("private sealed reader response extent"));
        }
        let got = usize::try_from(got).map_err(io::Error::other)?;
        let chosen = dst.get_mut(..got).ok_or_else(|| io::Error::other("private sealed reader response extent"))?;
        self.recv.read_exact(chosen)?;
        self.command_boundary = true;
        if dst.len() > bound {
            println!("HIA_M09_CSR_PARTIAL {} {bound} {got}", dst.len());
        }
        Ok(got)
    }
}

impl Seek for HiaSealedReaderSession {
    fn seek(&mut self, how: SeekFrom) -> io::Result<u64> {
        match how {
            SeekFrom::Start(x) => self.operation(0,x),
            SeekFrom::Current(x) => self.operation(1,x as u64),
            SeekFrom::End(x) => self.operation(2,x as u64),
        }
    }
}

impl Drop for HiaSealedReaderSession {
    fn drop(&mut self) {
        if !self.done && self.command_boundary && self.dispose(false).is_ok() {
            println!("HIA_M09_CSR_DROP {}", self.trace.len());
        }
        if !self.done {
            drop(self.send.take());
            // Do not wait on a child that could still be sending a failed
            // transport response. Named healthy fixtures verify normal EOF.
            let _ = self.child.kill();
            let _ = self.child.wait();
        }
    }
}

fn csr_kernel_identity(file: &File) -> (u64,u64,u32,u64,u64,u32,u64) {
    let m = file.metadata().unwrap();
    (m.dev(),m.ino(),m.mode(),m.len(),m.nlink(),fcntl_get_seals(file).unwrap().bits(),
     rustix::fs::seek(file,rustix::fs::SeekFrom::Current(0)).unwrap())
}

fn observe_hia_sealed_parser_session(
    bundle: &CellSealedLoaderBundleV1<'_>, root: &CellModelReleaseRootV1,
    contract: &CellTensorContractV1, index: usize, readback: &CellTensorReadbackV1,
) {
    let Some(image) = std::env::var_os("TRNM_TEST_M09_CSR_IMAGE") else { return };
    let declared = &root.closure().files()[index];
    let borrowed = bundle.file(&declared.path,declared.role).unwrap();
    let file = File::from(borrowed.as_fd().try_clone_to_owned().unwrap());
    let before = csr_kernel_identity(&file);
    assert_eq!((before.2,before.3,before.4,before.5,before.6),
               (0o100400,declared.payload_bytes,0,47,0));
    assert_eq!(file.read_at(&mut [0],before.3).unwrap(),0);
    let mut accepted = HiaSealedReaderSession::start(&file,&image).unwrap();
    let got = contract.verify_reader(root,contract.id(),index as u16,&mut accepted,deadline()).unwrap();
    assert_eq!(&got,readback);
    let header = [61,67][index];
    let weights = before.3 - 8 - header;
    assert_eq!(accepted.trace,[(2,0,before.3),(0,0,0),(3,8,8),(3,header,header),
                               (3,weights,weights),(3,1,0),(2,0,before.3)]);
    accepted.dispose(true).unwrap();
    let mut files = contract.files().to_vec();
    files[index].tensors[0].shape[0] += 1;
    let mismatch = CellTensorContractV1::new(root.id(),files).unwrap();
    let mut original = bundle.file(&declared.path,declared.role).unwrap();
    let mut new = HiaSealedReaderSession::start(&file,&image).unwrap();
    let old = mismatch.verify_reader(root,mismatch.id(),index as u16,&mut original,deadline()).unwrap_err();
    let failed = mismatch.verify_reader(root,mismatch.id(),index as u16,&mut new,deadline()).unwrap_err();
    assert!(matches!((old,failed),(CellErrorV1::Invalid("tensor roster metadata"),
                                  CellErrorV1::Invalid("tensor roster metadata"))));
    assert_eq!(new.trace,[(2,0,before.3),(0,0,0),(3,8,8),(3,header,header)]);
    assert_eq!(original.stream_position().unwrap(),8+header);
    drop(new);
    assert_eq!(csr_kernel_identity(&file),before);
    println!("HIA_M09_CSR_PARSER {index} {} {} {}",before.3,weights,8+header);
}

#[test]
fn hia_native_sealed_reader_sessions_have_independent_original_positions() {
    let image = std::env::var_os("TRNM_TEST_M09_CSR_IMAGE").unwrap();
    let fixture = Fixture::new();
    let bundle = fixture.bundle();
    let row = &fixture.closure.files()[1];
    let mut left_old = bundle.file(&row.path,row.role).unwrap();
    let mut right_old = bundle.file(&row.path,row.role).unwrap();
    let file = File::from(left_old.as_fd().try_clone_to_owned().unwrap());
    let before = csr_kernel_identity(&file);
    let mut left = HiaSealedReaderSession::start(&file,&image).unwrap();
    let mut right = HiaSealedReaderSession::start(&file,&image).unwrap();
    let same_read = |new: &mut HiaSealedReaderSession, old: &mut CellSealedLoaderFileV1<'_>, n: usize| {
        let mut a = vec![0xa5;n];
        let mut b = a.clone();
        assert_eq!(new.read(&mut a).unwrap(),old.read(&mut b).unwrap());
        assert_eq!(a,b);
    };
    let same_seek = |new: &mut HiaSealedReaderSession, old: &mut CellSealedLoaderFileV1<'_>, how: SeekFrom| {
        match (new.seek(how),old.seek(how)) {
            (Ok(a),Ok(b)) => assert_eq!(a,b),
            (Err(a),Err(b)) => { assert_eq!(a.kind(),b.kind()); assert_eq!(a.to_string(),b.to_string()); }
            (a,b) => panic!("cursor outcome differs: {a:?} / {b:?}"),
        }
    };
    same_read(&mut left,&mut left_old,0);
    same_read(&mut left,&mut left_old,8);
    same_seek(&mut left,&mut left_old,SeekFrom::Current(-9));
    same_read(&mut right,&mut right_old,4);
    same_read(&mut left,&mut left_old,32769);
    same_seek(&mut left,&mut left_old,SeekFrom::End(-1));
    same_read(&mut left,&mut left_old,17);
    same_read(&mut left,&mut left_old,1);
    same_seek(&mut right,&mut right_old,SeekFrom::Start(u64::MAX));
    same_seek(&mut right,&mut right_old,SeekFrom::Current(1));
    same_read(&mut right,&mut right_old,1);
    same_seek(&mut right,&mut right_old,SeekFrom::Current(0));
    left.dispose(true).unwrap();
    let commands = right.trace.len();
    drop(right);
    assert_eq!(csr_kernel_identity(&file),before);
    assert_eq!(file.read_at(&mut [0],before.3).unwrap(),0);
    println!("HIA_M09_CSR_INDEPENDENT {} {} {}",left.trace.len(),commands,before.6);
}


thread_local! {
    static CSR_PAD_ORIGINAL_FIXTURE: std::cell::Cell<bool> = const { std::cell::Cell::new(false) };
}

fn hia_test_large_header_tensor(raw: Vec<u8>) -> Vec<u8> {
    if !CSR_PAD_ORIGINAL_FIXTURE.with(std::cell::Cell::get) {
        return raw;
    }
    let old = u64::from_le_bytes(raw[..8].try_into().unwrap()) as usize;
    let padded = 65_537u64;
    assert_eq!(old,67);
    let mut result = padded.to_le_bytes().to_vec();
    result.extend_from_slice(&raw[8..8+old]);
    result.resize(8+padded as usize,b' ');
    result.extend_from_slice(&raw[8+old..]);
    result
}

#[test]
fn hia_native_sealed_reader_returns_short_progress_for_original_large_header() {
    let image = std::env::var_os("TRNM_TEST_M09_CSR_IMAGE").unwrap();
    CSR_PAD_ORIGINAL_FIXTURE.with(|active| assert!(!active.replace(true)));
    let fixture = Fixture::new();
    CSR_PAD_ORIGINAL_FIXTURE.with(|active| assert!(active.replace(false)));
    const EXTENT: u64 = 98_317;
    let bundle = fixture.bundle();
    let root = CellModelReleaseRootV1::new(fixture.closure.clone(),vec![]).unwrap();
    let own = &fixture.closure.files()[1];
    let contract = CellTensorContractV1::new(
        root.id(),
        [(0,3),(1,ELEMENTS)].into_iter().map(|(index,count)| CellTensorFileV1 {
            file_index:index,
            tensors:vec![CellTensorSpecV1 { name:"weights".into(),dtype:CellTensorDTypeV1::F32,
                                            shape:vec![count as u64] }],
        }).collect(),
    ).unwrap();
    let mut original = bundle.file(&own.path,own.role).unwrap();
    let raw = File::from(original.as_fd().try_clone_to_owned().unwrap());
    let before = csr_kernel_identity(&raw);
    assert_eq!((before.2,before.3,before.4,before.5,before.6),(0o100400,EXTENT,0,47,0));
    assert_eq!(original.payload_bytes(),EXTENT);
    let values = contract.verify_reader(&root,contract.id(),1,&mut original,deadline()).unwrap();
    assert_eq!(values.payload_sha256, own.payload_sha256);
    assert_eq!(values.payload_bytes,EXTENT);
    let mut native = HiaSealedReaderSession::start(&raw,&image).unwrap();
    let transferred = contract.verify_reader(&root,contract.id(),1,&mut native,deadline()).unwrap();
    assert_eq!(transferred,values);
    assert_eq!(native.trace,[(2,0,EXTENT),(0,0,0),(3,8,8),(3,65536,65536),(3,1,1),
                             (3,32772,32772),(3,1,0),(2,0,EXTENT)]);
    native.dispose(true).unwrap();
    assert_eq!(csr_kernel_identity(&raw),before);
    assert_eq!(raw.read_at(&mut [0],EXTENT).unwrap(),0);
    println!("HIA_M09_CSR_LARGE_HEADER {EXTENT} 65536 1 {}",before.6);
}
