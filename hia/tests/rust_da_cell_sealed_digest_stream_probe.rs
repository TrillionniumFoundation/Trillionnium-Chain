// Test-only one-child transfer: no subprocess or digest-mode capability in the original.
#[cfg(test)]
struct HiaSealedDigestStream {
    child: std::process::Child,
    writer: Option<std::process::ChildStdin>,
    reader: std::process::ChildStdout,
    blocks: usize,
    done: bool,
}

#[cfg(test)]
impl HiaSealedDigestStream {
    fn start(extent: u64) -> CellResultV1<Option<Self>> {
        use std::process::{Command,Stdio};
        let Some(worker) = std::env::var_os("TRNM_TEST_SEALED_STREAM_WORKER") else {
            return Ok(None);
        };
        require((1..=196608).contains(&extent), "test native sealed stream extent")?;
        let mut command=Command::new(std::env::var_os("TRNM_TEST_SEALED_DIGEST_PYTHON").unwrap());
        command.env_clear().args(["-I","-S","-B"]).arg(worker);
        for key in ["TRNM_TEST_SEALED_STREAM_RAW","TRNM_TEST_SEALED_STREAM_RAW_SHA",
                    "TRNM_TEST_SEALED_STREAM_CONTENT","TRNM_TEST_SEALED_STREAM_CONTENT_SHA"] {
            command.arg(std::env::var_os(key).unwrap());
        }
        let mut child=command.stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null()).spawn()?;
        let writer=Some(child.stdin.take().unwrap());
        let reader=child.stdout.take().unwrap();
        let mut live=Self { child,writer,reader,blocks:0,done:false };
        live.writer.as_mut().unwrap().write_all(&extent.to_le_bytes())?;
        Ok(Some(live))
    }

    fn push(&mut self, raw:&[u8], offset:u64, cancelled:&AtomicBool) -> CellResultV1<()> {
        require((1..=65_536).contains(&raw.len()),"test native sealed stream block")?;
        let writer=self.writer.as_mut().unwrap();
        writer.write_all(&offset.to_le_bytes())?;
        writer.write_all(&(raw.len() as u64).to_le_bytes())?;
        writer.write_all(raw)?;
        let mut ack=[1u8;1];
        self.reader.read_exact(&mut ack)?;
        require(ack==[0],"test native sealed stream block result")?;
        self.blocks+=1;
        println!("HIA_SEALED_STREAM_BLOCK {offset} {}",raw.len());
        if self.blocks==1 && std::env::var_os("TRNM_TEST_SEALED_STREAM_CANCEL").is_some() {
            cancelled.store(true,std::sync::atomic::Ordering::Relaxed);
        }
        Ok(())
    }

    fn finish(mut self, offset:u64) -> CellResultV1<([u8;32],[u8;64])> {
        let mut writer=self.writer.take().unwrap();
        writer.write_all(&offset.to_le_bytes())?;
        writer.write_all(&0u64.to_le_bytes())?;
        drop(writer);
        let mut raw=[0;96];
        self.reader.read_exact(&mut raw)?;
        let mut sentinel=[0];
        require(self.reader.read(&mut sentinel)?==0,"test native sealed stream trailing digest")?;
        require(self.child.wait()?.success(),"test native sealed stream child failure")?;
        self.done=true;
        println!("HIA_SEALED_STREAM_FINAL {}",self.blocks);
        Ok((raw[..32].try_into().unwrap(),raw[32..].try_into().unwrap()))
    }
}

#[cfg(test)]
impl Drop for HiaSealedDigestStream {
    fn drop(&mut self) {
        if !self.done {
            drop(self.writer.take());
            let _=self.child.kill();
            assert!(self.child.wait().is_ok());
            println!("HIA_SEALED_STREAM_REAP {}",self.blocks);
        }
    }
}

#[cfg(test)]
fn hia_sealed_stream_fixture() -> (File,CellClosureFileV1) {
    let file=File::from(memfd_create("trnm-cell-sealed-multiblock-controls",
        MemfdFlags::CLOEXEC|MemfdFlags::ALLOW_SEALING|MemfdFlags::NOEXEC_SEAL).unwrap());
    let mut block=[0u8;COPY_BYTES];
    let extent=2*COPY_BYTES+1;
    let mut oracle=Sha256::new();
    for offset in (0..extent).step_by(COPY_BYTES) {
        let n=(extent-offset).min(COPY_BYTES);
        for (i,b) in block[..n].iter_mut().enumerate() {
            let at=offset+i;
            *b=((at*17+at/65536*39+7)%251) as u8;
        }
        oracle.update(&block[..n]);
        file.write_all_at(&block[..n],offset as u64).unwrap();
    }
    fchmod(&file,Mode::RUSR).unwrap();
    fcntl_add_seals(&file,required_seals()).unwrap();
    let declared=CellClosureFileV1 { path:"fixture-multiblock.bin".into(),role:CellFileRoleV1::Base,
        manifest:[1;32],payload_sha256:oracle.finalize().into(),payload_bytes:extent as u64,dependencies:vec![] };
    (file,declared)
}

#[test]
fn hia_sealed_stream_same_descriptor() {
    use std::os::unix::fs::MetadataExt;
    let (file,declared)=hia_sealed_stream_fixture();
    let cancelled=AtomicBool::new(false);
    let witness=|| {
        let m=file.metadata().unwrap();
        (m.dev(),m.ino(),m.len(),m.mode(),fcntl_get_seals(&file).unwrap().bits(),
         rustix::fs::seek(&file,rustix::fs::SeekFrom::Current(0)).unwrap())
    };
    let before=witness();
    assert_eq!((before.2,before.3,before.4,before.5),(131073,0o100400,47,0));
    assert_eq!(file.read_at(&mut [0],declared.payload_bytes).unwrap(),0);
    let expiry=|| Instant::now()+std::time::Duration::from_secs(10);
    let reference=verify_sealed_member(&file,&declared,expiry(),&cancelled).unwrap();
    let parity=hia_sealed_digest_dispatch(&file,&declared,expiry(),&cancelled);
    if std::env::var_os("TRNM_TEST_SEALED_STREAM_CANCEL").is_some() {
        assert!(matches!(parity,Err(CellErrorV1::Invalid("resident operation cancelled"))));
        assert!(cancelled.load(std::sync::atomic::Ordering::Relaxed));
    } else {
        assert_eq!(parity.unwrap(),reference);
    }
    assert_eq!(witness(),before);
    assert_eq!(file.read_at(&mut [0],declared.payload_bytes).unwrap(),0);
    println!("HIA_SEALED_STREAM_DESCRIPTOR {} {} {}",before.2,before.5,
             reference.iter().map(|b|format!("{b:02x}")).collect::<String>());
}
